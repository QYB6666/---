import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Document, ExtractedData
from app.services.extraction import extract_from_document
from app.services import llm_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/extract", tags=["extract"])


class ExtractRequest(BaseModel):
    fields: Optional[List[str]] = None
    prompt: Optional[str] = None


class BatchExtractRequest(BaseModel):
    doc_ids: List[int]
    fields: Optional[List[str]] = None
    prompt: Optional[str] = None


class QueryRequest(BaseModel):
    query: str
    doc_ids: Optional[List[int]] = None


@router.post("/{doc_id}")
def extract_document(doc_id: int, req: ExtractRequest, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    try:
        records = extract_from_document(db, doc_id, fields=req.fields, user_prompt=req.prompt)
        return {
            "doc_id": doc_id,
            "count": len(records),
            "data": [
                {
                    "id": r.id,
                    "field_name": r.field_name,
                    "field_value": r.field_value,
                    "confidence": r.confidence,
                }
                for r in records
            ],
        }
    except Exception as e:
        logger.error("Extraction failed for doc %d: %s", doc_id, e)
        raise HTTPException(status_code=500, detail=f"提取失败: {e}")


@router.get("/{doc_id}")
def get_extracted_data(doc_id: int, db: Session = Depends(get_db)):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    records = db.query(ExtractedData).filter(ExtractedData.document_id == doc_id).all()
    return {
        "doc_id": doc_id,
        "filename": doc.original_name,
        "data": [
            {
                "id": r.id,
                "field_name": r.field_name,
                "field_value": r.field_value,
                "confidence": r.confidence,
                "extract_time": r.extract_time.isoformat() if r.extract_time else None,
            }
            for r in records
        ],
    }


@router.post("/batch")
def batch_extract(req: BatchExtractRequest, db: Session = Depends(get_db)):
    results = []
    for doc_id in req.doc_ids:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            results.append({"doc_id": doc_id, "error": "文档不存在"})
            continue
        try:
            records = extract_from_document(db, doc_id, fields=req.fields, user_prompt=req.prompt)
            results.append({
                "doc_id": doc_id,
                "filename": doc.original_name,
                "count": len(records),
                "data": [{"field_name": r.field_name, "field_value": r.field_value} for r in records],
            })
        except Exception as e:
            logger.error("Batch extraction failed for doc %d: %s", doc_id, e)
            results.append({"doc_id": doc_id, "error": str(e)})
    return {"results": results}


@router.post("/query")
def query_extracted_data(req: QueryRequest, db: Session = Depends(get_db)):
    """Natural language query against extracted data."""
    if req.doc_ids:
        docs = db.query(Document).filter(Document.id.in_(req.doc_ids)).all()
    else:
        docs = db.query(Document).all()

    if not docs:
        raise HTTPException(status_code=404, detail="没有可用文档")

    # Build context from extracted data + content
    context_parts = []
    for doc in docs:
        records = db.query(ExtractedData).filter(ExtractedData.document_id == doc.id).all()
        if records:
            kv = "\n".join(f"  {r.field_name}: {r.field_value}" for r in records)
            context_parts.append(f"文档《{doc.original_name}》已提取信息：\n{kv}")
        elif doc.content_text:
            context_parts.append(f"文档《{doc.original_name}》内容：\n{doc.content_text[:3000]}")

    context = "\n\n".join(context_parts)
    answer = llm_service.process_instruction(req.query, context)
    return {"query": req.query, "answer": answer}
