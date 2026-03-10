import os
from pathlib import Path


def read_docx(path: str) -> str:
    from docx import Document
    doc = Document(path)
    parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells)
            if row_text.strip(" |"):
                parts.append(row_text)
    return "\n".join(parts)


def read_xlsx(path: str) -> str:
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    parts = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        parts.append(f"=== Sheet: {sheet_name} ===")
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        headers = [str(c) if c is not None else "" for c in rows[0]]
        parts.append("Headers: " + " | ".join(headers))
        for row in rows[1:]:
            row_vals = [str(c) if c is not None else "" for c in row]
            if any(v.strip() for v in row_vals):
                parts.append(" | ".join(row_vals))
    wb.close()
    return "\n".join(parts)


def read_md(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def read_txt(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def read_document(path: str, file_type: str) -> str:
    file_type = file_type.lower().lstrip(".")
    readers = {
        "docx": read_docx,
        "xlsx": read_xlsx,
        "md": read_md,
        "txt": read_txt,
    }
    reader = readers.get(file_type)
    if reader is None:
        raise ValueError(f"Unsupported file type: {file_type}")
    return reader(path)
