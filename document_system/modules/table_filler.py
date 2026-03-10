import re
import json
import logging
import difflib
from typing import Optional

logger = logging.getLogger(__name__)


def _fuzzy_match_key(target: str, candidates: list, threshold: float = 0.5) -> Optional[str]:
    """Find the closest matching key using fuzzy matching."""
    if not candidates:
        return None
    target_lower = target.lower().strip()
    for c in candidates:
        if c.lower().strip() == target_lower:
            return c
    for c in candidates:
        if target_lower in c.lower() or c.lower() in target_lower:
            return c
    matches = difflib.get_close_matches(target_lower, [c.lower() for c in candidates], n=1, cutoff=threshold)
    if matches:
        matched_lower = matches[0]
        for c in candidates:
            if c.lower() == matched_lower:
                return c
    return None


def _flatten_data(data: dict, prefix: str = "") -> dict:
    """Flatten nested JSON data into a flat key-value dict."""
    result = {}
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(_flatten_data(value, full_key))
        elif isinstance(value, list):
            if value and not isinstance(value[0], (dict, list)):
                result[full_key] = ", ".join(str(v) for v in value if v)
            else:
                for i, item in enumerate(value):
                    if isinstance(item, dict):
                        result.update(_flatten_data(item, f"{full_key}[{i}]"))
                    else:
                        result[f"{full_key}[{i}]"] = str(item)
        else:
            if value is not None and str(value).strip() not in ("", "null", "None"):
                result[full_key] = str(value)
    return result


class TableFiller:
    PLACEHOLDER_RE = re.compile(r"\{\{(.+?)\}\}")

    def fill_word_template(self, template_path: str, data: dict, output_path: str) -> str:
        """Fill a Word .docx template with data."""
        from docx import Document

        flat_data = _flatten_data(data)
        data_keys = list(flat_data.keys())
        doc = Document(template_path)

        def replace_in_text(text: str) -> str:
            def replacer(m):
                placeholder = m.group(1).strip()
                if placeholder in flat_data:
                    return str(flat_data[placeholder])
                matched = _fuzzy_match_key(placeholder, data_keys)
                if matched:
                    return str(flat_data[matched])
                return m.group(0)
            return self.PLACEHOLDER_RE.sub(replacer, text)

        def fill_paragraph(para):
            if not self.PLACEHOLDER_RE.search(para.text):
                return
            full_text = para.text
            new_text = replace_in_text(full_text)
            if new_text != full_text:
                for run in para.runs:
                    run.text = ""
                if para.runs:
                    para.runs[0].text = new_text

        for para in doc.paragraphs:
            fill_paragraph(para)

        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        fill_paragraph(para)

        doc.save(output_path)
        return output_path

    def fill_excel_template(self, template_path: str, data: dict, output_path: str) -> str:
        """Fill an Excel .xlsx template with data."""
        import openpyxl

        flat_data = _flatten_data(data)
        data_keys = list(flat_data.keys())
        wb = openpyxl.load_workbook(template_path)

        for ws in wb.worksheets:
            header_map = {}
            for row in ws.iter_rows():
                for cell in row:
                    if cell.value and isinstance(cell.value, str):
                        m = self.PLACEHOLDER_RE.search(cell.value)
                        if m:
                            placeholder = m.group(1).strip()
                            replacement = None
                            if placeholder in flat_data:
                                replacement = flat_data[placeholder]
                            else:
                                matched = _fuzzy_match_key(placeholder, data_keys)
                                if matched:
                                    replacement = flat_data[matched]
                            if replacement is not None:
                                cell.value = self.PLACEHOLDER_RE.sub(str(replacement), cell.value)
                        else:
                            # Check if this cell is a header and next cell is empty
                            matched = _fuzzy_match_key(cell.value, data_keys)
                            if matched:
                                header_map[(cell.row, cell.column)] = flat_data[matched]

            # Fill cells next to matched headers
            for (row_idx, col_idx), value in header_map.items():
                target_cell = ws.cell(row=row_idx, column=col_idx + 1)
                if target_cell.value is None or str(target_cell.value).strip() == "":
                    target_cell.value = value

        wb.save(output_path)
        return output_path
