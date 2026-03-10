import os
import re
import json
from datetime import datetime
import config
from modules.document_parser import parse_document

FILL_PROMPT = """你是一个表格填写助手。以下是从数据库中提取的数据：

{data}

以下是模板中需要填写的字段：
{fields}

请为每个字段匹配最合适的值，以JSON格式返回：{{"字段名": "填写值", ...}}
如果没有合适的值，填写空字符串。"""


class TemplateFiller:
    def fill_template(self, template_path: str, extracted_data_list: list, llm_client) -> str:
        ext = os.path.splitext(template_path)[1].lower()
        filled_dir = os.path.join(config.UPLOAD_FOLDER, "filled")
        os.makedirs(filled_dir, exist_ok=True)

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_name = f"filled_{ts}{ext}"
        out_path = os.path.join(filled_dir, out_name)

        if ext == ".docx":
            return self._fill_docx(template_path, out_path, extracted_data_list, llm_client)
        elif ext == ".xlsx":
            return self._fill_xlsx(template_path, out_path, extracted_data_list, llm_client)
        else:
            raise ValueError(f"Unsupported template type: {ext}")

    def _get_field_values(self, fields: list, extracted_data_list: list, llm_client) -> dict:
        """Use LLM to match extracted data to template fields."""
        if not fields:
            return {}
        data_str = json.dumps(extracted_data_list, ensure_ascii=False, indent=2)
        fields_str = "\n".join(f"- {f}" for f in fields)
        prompt = FILL_PROMPT.format(data=data_str[:config.FILL_TRUNCATE_CHARS], fields=fields_str)
        messages = [
            {"role": "system", "content": "你是一个精准的表格填写助手。"},
            {"role": "user", "content": prompt}
        ]
        raw = llm_client.chat(messages, max_tokens=1000)
        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(raw[start:end])
        except Exception:
            pass
        return {}

    def _fill_docx(self, template_path, out_path, extracted_data_list, llm_client) -> str:
        from docx import Document
        doc = Document(template_path)

        # Find placeholders like {{field}}
        placeholders = set()
        for para in doc.paragraphs:
            for m in re.finditer(r"\{\{(.+?)\}\}", para.text):
                placeholders.add(m.group(1))
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for m in re.finditer(r"\{\{(.+?)\}\}", cell.text):
                        placeholders.add(m.group(1))

        fill_map = self._get_field_values(list(placeholders), extracted_data_list, llm_client)

        def replace_in_para(para):
            for run in para.runs:
                for k, v in fill_map.items():
                    run.text = run.text.replace(f"{{{{{k}}}}}", str(v))
            # also handle case where placeholder spans the full paragraph text
            full = para.text
            for k, v in fill_map.items():
                full = full.replace(f"{{{{{k}}}}}", str(v))

        for para in doc.paragraphs:
            replace_in_para(para)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        replace_in_para(para)

        doc.save(out_path)
        return out_path

    def _fill_xlsx(self, template_path, out_path, extracted_data_list, llm_client) -> str:
        import openpyxl
        wb = openpyxl.load_workbook(template_path)

        # Collect placeholder cells
        placeholders = []
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if cell.value and isinstance(cell.value, str):
                        m = re.search(r"\{\{(.+?)\}\}", cell.value)
                        if m:
                            placeholders.append(m.group(1))

        fill_map = self._get_field_values(placeholders, extracted_data_list, llm_client)

        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if cell.value and isinstance(cell.value, str):
                        new_val = cell.value
                        for k, v in fill_map.items():
                            new_val = new_val.replace(f"{{{{{k}}}}}", str(v))
                        if new_val != cell.value:
                            cell.value = new_val

        wb.save(out_path)
        return out_path
