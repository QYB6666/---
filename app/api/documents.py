import os
import uuid
import logging
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Document
from app.services.doc_reader import read_document
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])

ALLOWED_EXTENSIONS = {"docx", "xlsx", "md", "txt"}


def _get_extension(filename: str) -> str:
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else ""


@router.post("/upload")
def upload_documents(
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    results = []
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024

    for upload in files:
        ext = _get_extension(upload.filename or "")
        if ext not in ALLOWED_EXTENSIONS:
            results.append({"filename": upload.filename, "error": f"不支持的文件类型: {ext}"})
            continue

        content = upload.file.read()
        if len(content) > max_bytes:
            results.append({"filename": upload.filename, "error": "文件超过大小限制"})
            continue

        unique_name = f"{uuid.uuid4().hex}.{ext}"
        file_path = os.path.join(settings.UPLOAD_DIR, unique_name)
        with open(file_path, "wb") as f:
            f.write(content)

        # Pre-read content to cache it
        try:
            content_text = read_document(file_path, ext)
        except Exception as e:
            logger.warning("Could not pre-read %s: %s", upload.filename, e)
            content_text = None

        doc = Document(
            filename=unique_name,
            original_name=upload.filename,
            file_type=ext,
            file_size=len(content),
            upload_time=datetime.utcnow(),
            content_text=content_text,
            status="uploaded",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        results.append({
            "id": doc.id,
            "filename": doc.original_name,
            "file_type": doc.file_type,
            "file_size": doc.file_size,
            "upload_time": doc.upload_time.isoformat(),
            "status": doc.status,
        })

    return {"results": results}


@router.get("")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.upload_time.desc()).all()
    return [
        {
            "id": d.id,
            "filename": d.original_name,
            "file_type": d.file_type,
            "file_size": d.file_size,
            "upload_time": d.upload_time.isoformat() if d.upload_time else None,
            "status": d.status,
        }
        for d in docs
    ]


@router.delete("/{doc_id}")
def delete_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    file_path = os.path.join(settings.UPLOAD_DIR, doc.filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    db.delete(doc)
    db.commit()
    return {"message": "删除成功"}


@router.get("/{doc_id}/content")
def get_document_content(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    if not doc.content_text:
        file_path = os.path.join(settings.UPLOAD_DIR, doc.filename)
        try:
            content = read_document(file_path, doc.file_type)
            doc.content_text = content
            db.commit()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"读取文件失败: {e}")
    return {"id": doc.id, "filename": doc.original_name, "content": doc.content_text}
