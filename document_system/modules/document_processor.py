import os
import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


def read_document(file_path: str, file_type: str) -> dict:
    """Read a document and return its text content and metadata."""
    file_type = file_type.lower().lstrip(".")
    readers = {
        "docx": _read_docx,
        "xlsx": _read_xlsx,
        "md": _read_text,
        "txt": _read_text,
    }
    reader = readers.get(file_type)
    if not reader:
        raise ValueError(f"Unsupported file type: {file_type}")
    return reader(file_path)


def _read_docx(file_path: str) -> dict:
    from docx import Document
    from docx.oxml.ns import qn

    doc = Document(file_path)
    paragraphs = []
    headings = []
    tables_data = []

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        paragraphs.append(text)
        style_name = para.style.name if para.style else ""
        if "Heading" in style_name or style_name.startswith("标题"):
            headings.append({"level": style_name, "text": text})

    for table in doc.tables:
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(cells)
        if rows:
            tables_data.append(rows)

    full_text = "\n".join(paragraphs)
    tables_text = ""
    for i, table in enumerate(tables_data):
        tables_text += f"\n[Table {i+1}]\n"
        for row in table:
            tables_text += " | ".join(row) + "\n"

    return {
        "content": full_text + tables_text,
        "metadata": {
            "paragraphs_count": len(paragraphs),
            "headings": headings,
            "tables_count": len(tables_data),
            "tables": tables_data,
        },
    }


def _read_xlsx(file_path: str) -> dict:
    import openpyxl

    wb = openpyxl.load_workbook(file_path, data_only=True)
    sheets_data = []
    all_text_parts = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            cleaned = [str(cell) if cell is not None else "" for cell in row]
            if any(c.strip() for c in cleaned):
                rows.append(cleaned)
        if rows:
            sheets_data.append({"sheet_name": sheet_name, "rows": rows})
            all_text_parts.append(f"[Sheet: {sheet_name}]")
            for row in rows:
                all_text_parts.append(" | ".join(row))

    return {
        "content": "\n".join(all_text_parts),
        "metadata": {
            "sheets_count": len(sheets_data),
            "sheets": sheets_data,
        },
    }


def _read_text(file_path: str) -> dict:
    encodings = ["utf-8", "utf-8-sig", "gbk", "gb2312", "latin-1"]
    content = None
    for enc in encodings:
        try:
            with open(file_path, "r", encoding=enc) as f:
                content = f.read()
            break
        except (UnicodeDecodeError, LookupError):
            continue

    if content is None:
        with open(file_path, "rb") as f:
            content = f.read().decode("utf-8", errors="replace")

    lines = content.splitlines()
    headings = [line.strip() for line in lines if line.startswith("#")]

    return {
        "content": content,
        "metadata": {
            "line_count": len(lines),
            "headings": headings,
            "char_count": len(content),
        },
    }
