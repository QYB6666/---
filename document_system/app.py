import os
import json
import logging
import tempfile
import shutil
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional, List
import unicodedata


def _sanitize_filename(filename: str) -> str:
    """Remove path traversal characters and normalize filename."""
    # Normalize unicode
    filename = unicodedata.normalize("NFC", filename)
    # Take only the basename, strip any directory components
    filename = Path(filename).name
    # Replace potentially dangerous characters
    for ch in ('<', '>', ':', '"', '/', '\\', '|', '?', '*', '\x00'):
        filename = filename.replace(ch, '_')
    # Prevent hidden files and relative path tricks
    filename = filename.lstrip('.')
    return filename or "uploaded_file"

from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete

from config import UPLOAD_DIR, ALLOWED_EXTENSIONS
from database import init_db, get_db, Document, ExtractionTask
from modules.document_processor import read_document
from modules.llm_extractor import LLMExtractor
from modules.table_filler import TableFiller
from modules.document_interaction import DocumentInteractor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("Database initialized")
    yield


app = FastAPI(title="Document Understanding System", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

extractor = LLMExtractor()
filler = TableFiller()
interactor = DocumentInteractor()


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    index_path = static_dir / "index.html"
    with open(index_path, "r", encoding="utf-8") as f:
        return f.read()


@app.post("/api/documents/upload")
async def upload_documents(
    files: List[UploadFile] = File(...),
    fields: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Upload multiple documents, extract content and store in DB."""
    requested_fields = None
    if fields and fields.strip():
        requested_fields = [f.strip() for f in fields.split(",") if f.strip()]

    results = []
    for upload in files:
        safe_name = _sanitize_filename(upload.filename or "unnamed")
        suffix = Path(safe_name).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            results.append({
                "filename": safe_name,
                "status": "error",
                "message": f"不支持的文件类型: {suffix}。支持的类型: {', '.join(ALLOWED_EXTENSIONS)}",
            })
            continue

        # Save uploaded file using sanitized name
        save_path = os.path.join(UPLOAD_DIR, safe_name)
        try:
            with open(save_path, "wb") as f:
                shutil.copyfileobj(upload.file, f)
        except Exception as e:
            results.append({"filename": safe_name, "status": "error", "message": str(e)})
            continue

        # Create DB record
        doc = Document(
            filename=safe_name,
            file_type=suffix.lstrip("."),
            status="processing",
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)

        try:
            # Read document content
            doc_data = read_document(save_path, suffix.lstrip("."))
            content = doc_data["content"]
            doc.content = content

            # Extract data with LLM
            extracted = await extractor.extract_fields(content, requested_fields)
            entities = await extractor.extract_entities(content)
            summary = await extractor.summarize(content)

            combined = {
                "extracted_fields": extracted,
                "entities": entities,
                "summary": summary,
                "metadata": doc_data.get("metadata", {}),
            }
            doc.extracted_data = json.dumps(combined, ensure_ascii=False)
            doc.status = "completed"
        except Exception as e:
            logger.error(f"Processing failed for {upload.filename}: {e}")
            doc.status = "error"
            doc.extracted_data = json.dumps({"error": str(e)}, ensure_ascii=False)

        await db.commit()
        await db.refresh(doc)

        results.append({
            "id": doc.id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "status": doc.status,
            "extracted_data": json.loads(doc.extracted_data) if doc.extracted_data else None,
        })

    return {"results": results, "total": len(results)}


@app.get("/api/documents")
async def list_documents(db: AsyncSession = Depends(get_db)):
    """List all stored documents."""
    result = await db.execute(select(Document).order_by(Document.upload_time.desc()))
    docs = result.scalars().all()
    return {
        "documents": [
            {
                "id": d.id,
                "filename": d.filename,
                "file_type": d.file_type,
                "upload_time": d.upload_time.isoformat() if d.upload_time else None,
                "status": d.status,
            }
            for d in docs
        ],
        "total": len(docs),
    }


@app.get("/api/documents/{doc_id}")
async def get_document(doc_id: int, db: AsyncSession = Depends(get_db)):
    """Get a document with its extracted data."""
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="文档未找到")

    extracted = None
    if doc.extracted_data:
        try:
            extracted = json.loads(doc.extracted_data)
        except json.JSONDecodeError:
            extracted = {"raw": doc.extracted_data}

    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "upload_time": doc.upload_time.isoformat() if doc.upload_time else None,
        "status": doc.status,
        "content_preview": (doc.content or "")[:500],
        "extracted_data": extracted,
    }


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: int, db: AsyncSession = Depends(get_db)):
    """Delete a document and its associated tasks."""
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="文档未找到")

    await db.execute(delete(ExtractionTask).where(ExtractionTask.document_id == doc_id))
    await db.delete(doc)
    await db.commit()

    # Remove file if exists (use sanitized name from DB, resolve within UPLOAD_DIR)
    safe_name = _sanitize_filename(doc.filename)
    file_path = os.path.realpath(os.path.join(UPLOAD_DIR, safe_name))
    upload_dir_real = os.path.realpath(UPLOAD_DIR)
    if file_path.startswith(upload_dir_real + os.sep) and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass

    return {"message": f"文档 {doc.filename} 已删除", "id": doc_id}


@app.post("/api/extract")
async def extract_from_upload(
    file: UploadFile = File(...),
    fields: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Extract specific fields from an uploaded document on-the-fly."""
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {suffix}")

    requested_fields = None
    if fields and fields.strip():
        requested_fields = [f.strip() for f in fields.split(",") if f.strip()]

    # Save to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        doc_data = read_document(tmp_path, suffix.lstrip("."))
        content = doc_data["content"]
        extracted = await extractor.extract_fields(content, requested_fields)
        entities = await extractor.extract_entities(content)
        return {
            "filename": file.filename,
            "extracted_fields": extracted,
            "entities": entities,
            "content_preview": content[:500],
        }
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/api/fill-template")
async def fill_template(
    template: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a template file and fill it with all stored extracted data."""
    suffix = Path(template.filename).suffix.lower()
    if suffix not in (".docx", ".xlsx"):
        raise HTTPException(status_code=400, detail="模板文件必须是 .docx 或 .xlsx 格式")

    # Aggregate all extracted data from DB
    result = await db.execute(
        select(Document).where(Document.status == "completed")
    )
    docs = result.scalars().all()

    if not docs:
        raise HTTPException(status_code=400, detail="数据库中没有已提取的文档数据，请先上传文档")

    # Merge all extracted data
    merged_data = {}
    for doc in docs:
        if doc.extracted_data:
            try:
                data = json.loads(doc.extracted_data)
                # Flatten into merged_data with document prefix and without
                doc_key = Path(doc.filename).stem
                merged_data[doc_key] = data
                # Also merge top-level fields for easier access
                if isinstance(data.get("extracted_fields"), dict):
                    for k, v in data["extracted_fields"].items():
                        if k not in merged_data:
                            merged_data[k] = v
                if isinstance(data.get("entities"), dict):
                    for k, v in data["entities"].items():
                        entity_key = f"entities.{k}"
                        if entity_key not in merged_data:
                            merged_data[entity_key] = v
            except (json.JSONDecodeError, AttributeError):
                pass

    # Save template to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_in:
        shutil.copyfileobj(template.file, tmp_in)
        template_path = tmp_in.name

    output_fd, output_path = tempfile.mkstemp(suffix=suffix)
    os.close(output_fd)

    try:
        if suffix == ".docx":
            filler.fill_word_template(template_path, merged_data, output_path)
        else:
            filler.fill_excel_template(template_path, merged_data, output_path)

        filled_filename = f"filled_{template.filename}"
        return FileResponse(
            path=output_path,
            filename=filled_filename,
            media_type="application/octet-stream",
        )
    except Exception as e:
        if os.path.exists(output_path):
            os.remove(output_path)
        raise HTTPException(status_code=500, detail=f"模板填写失败: {str(e)}")
    finally:
        if os.path.exists(template_path):
            os.remove(template_path)


@app.post("/api/interact")
async def interact(
    command: str = Form(...),
    document_id: Optional[int] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Process a natural language command on documents."""
    result = await db.execute(select(Document).order_by(Document.upload_time.desc()))
    docs = result.scalars().all()

    doc_list = []
    for d in docs:
        extracted = None
        if d.extracted_data:
            try:
                extracted = json.loads(d.extracted_data)
            except json.JSONDecodeError:
                pass
        doc_list.append({
            "id": d.id,
            "filename": d.filename,
            "file_type": d.file_type,
            "content": d.content or "",
            "extracted_data": extracted,
            "status": d.status,
        })

    response = await interactor.process_command(command, document_id, doc_list)
    return response


@app.get("/api/stats")
async def get_stats(db: AsyncSession = Depends(get_db)):
    """Get system statistics."""
    total_result = await db.execute(select(func.count(Document.id)))
    total = total_result.scalar() or 0

    completed_result = await db.execute(
        select(func.count(Document.id)).where(Document.status == "completed")
    )
    completed = completed_result.scalar() or 0

    error_result = await db.execute(
        select(func.count(Document.id)).where(Document.status == "error")
    )
    errors = error_result.scalar() or 0

    type_result = await db.execute(
        select(Document.file_type, func.count(Document.id)).group_by(Document.file_type)
    )
    type_counts = {row[0]: row[1] for row in type_result.fetchall()}

    return {
        "total_documents": total,
        "completed": completed,
        "errors": errors,
        "processing": total - completed - errors,
        "by_type": type_counts,
        "supported_types": list(ALLOWED_EXTENSIONS),
    }
