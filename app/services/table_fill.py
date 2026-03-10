import json
import logging
import os
import re
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models import Document, ExtractedData, FillTask
from app.services import llm_service
from app.config import settings

logger = logging.getLogger(__name__)


def _get_template_fields(path: str, file_type: str) -> List[str]:
    """Extract {{field_name}} placeholders from a template."""
    fields = set()
    pattern = re.compile(r"\{\{(\w+)\}\}")

    if file_type == "docx":
        from docx import Document as DocxDocument
        doc = DocxDocument(path)
        for para in doc.paragraphs:
            fields.update(pattern.findall(para.text))
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    fields.update(pattern.findall(cell.text))
    elif file_type == "xlsx":
        from openpyxl import load_workbook
        wb = load_workbook(path)
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if cell.value and isinstance(cell.value, str):
                        fields.update(pattern.findall(cell.value))
        wb.close()

    return list(fields)


def _fill_docx(template_path: str, output_path: str, fill_data: dict):
    from docx import Document as DocxDocument
    doc = DocxDocument(template_path)

    def replace_in_text(text: str) -> str:
        for key, value in fill_data.items():
            text = text.replace("{{" + key + "}}", str(value) if value else "")
        return text

    for para in doc.paragraphs:
        if "{{" in para.text:
            for run in para.runs:
                run.text = replace_in_text(run.text)
            # Fallback: if placeholders are split across runs, consolidate onto first run
            if "{{" in para.text and para.runs:
                new_text = replace_in_text(para.text)
                para.runs[0].text = new_text
                for run in para.runs[1:]:
                    run.text = ""

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    if "{{" in para.text:
                        new_text = replace_in_text(para.text)
                        if para.runs:
                            para.runs[0].text = new_text
                            for run in para.runs[1:]:
                                run.text = ""

    doc.save(output_path)


def _fill_xlsx(template_path: str, output_path: str, fill_data: dict):
    from openpyxl import load_workbook
    wb = load_workbook(template_path)
    pattern = re.compile(r"\{\{(\w+)\}\}")

    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.value and isinstance(cell.value, str) and "{{" in cell.value:
                    new_val = cell.value
                    for key, value in fill_data.items():
                        new_val = new_val.replace("{{" + key + "}}", str(value) if value else "")
                    cell.value = new_val

    wb.save(output_path)
    wb.close()


def fill_template(
    db: Session,
    task_id: int,
    template_path: str,
    document_ids: List[int],
    user_instructions: Optional[str] = None,
) -> str:
    task = db.query(FillTask).filter(FillTask.id == task_id).first()
    if not task:
        raise ValueError(f"Task {task_id} not found")

    # Gather all extracted data from selected documents
    available_data = {}
    for doc_id in document_ids:
        records = db.query(ExtractedData).filter(ExtractedData.document_id == doc_id).all()
        for rec in records:
            # Prefer non-empty values; only overwrite empty entries when new value is non-empty
            if rec.field_name not in available_data or (
                available_data[rec.field_name] == "" and rec.field_value
            ):
                available_data[rec.field_name] = rec.field_value

    # Determine template type
    ext = os.path.splitext(template_path)[1].lower().lstrip(".")
    if ext not in ("docx", "xlsx"):
        raise ValueError(f"Unsupported template type: {ext}")

    # Get placeholders from template
    template_fields = _get_template_fields(template_path, ext)

    # Use LLM to match available data to template fields
    fill_data = {}
    if template_fields:
        fill_data = llm_service.fill_table(template_fields, available_data, user_instructions)
        if "error" in fill_data and len(fill_data) == 1:
            # Fallback: direct field matching
            fill_data = {f: available_data.get(f, "") for f in template_fields}

    # Build output path
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    base_name = os.path.splitext(os.path.basename(template_path))[0]
    output_filename = f"filled_{task_id}_{base_name}.{ext}"
    output_path = os.path.join(settings.UPLOAD_DIR, output_filename)

    # Fill the template
    if ext == "docx":
        _fill_docx(template_path, output_path, fill_data)
    else:
        _fill_xlsx(template_path, output_path, fill_data)

    # Update task
    task.output_path = output_path
    task.status = "completed"
    task.completed_time = datetime.utcnow()
    task.result_data = json.dumps(fill_data, ensure_ascii=False)
    db.commit()

    return output_path
