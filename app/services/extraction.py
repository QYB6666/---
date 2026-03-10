import logging
import os
from typing import List, Optional
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Document, ExtractedData
from app.services.doc_reader import read_document
from app.services import llm_service

logger = logging.getLogger(__name__)


def extract_from_document(
    db: Session,
    doc_id: int,
    fields: Optional[List[str]] = None,
    user_prompt: Optional[str] = None,
) -> List[ExtractedData]:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise ValueError(f"Document {doc_id} not found")

    # Read content if not already cached
    content = doc.content_text
    if not content:
        from app.config import settings
        file_path = os.path.join(settings.UPLOAD_DIR, doc.filename)
        content = read_document(file_path, doc.file_type)
        doc.content_text = content
        db.commit()

    # Call LLM
    extracted = llm_service.extract_info(content, fields=fields, user_prompt=user_prompt)

    if "error" in extracted and len(extracted) == 1:
        logger.warning("Extraction returned error for doc %d: %s", doc_id, extracted["error"])
        return []

    # Delete old extracted data for this document (re-extract scenario)
    db.query(ExtractedData).filter(ExtractedData.document_id == doc_id).delete()

    records = []
    for field_name, field_value in extracted.items():
        record = ExtractedData(
            document_id=doc_id,
            field_name=str(field_name),
            field_value=str(field_value) if field_value is not None else "",
            confidence=1.0,
            extract_time=datetime.utcnow(),
        )
        db.add(record)
        records.append(record)

    doc.status = "extracted"
    db.commit()
    for r in records:
        db.refresh(r)

    return records
