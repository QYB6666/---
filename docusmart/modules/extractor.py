import json
import os
import config
from modules.document_parser import parse_document

EXTRACT_PROMPT = (
    "请从以下文档内容中提取关键信息，包括：人名、日期、金额、地址、机构名称、关键数值、以及文档的核心主题。"
    "请以JSON格式返回，格式为："
    '{"entities": [{"type": "类型", "value": "值"}], '
    '"key_fields": {"字段名": "字段值"}, '
    '"summary": "摘要"}'
    "\n\n文档内容：\n"
)


class DocumentExtractor:
    def extract_and_store(self, file_path: str, filename: str, db_manager, llm_client) -> dict:
        # 1. Parse document
        content = parse_document(file_path)
        file_type = os.path.splitext(filename)[1].lstrip(".").lower()

        # 2. Save document to DB
        doc_id = db_manager.save_document(filename, file_type, content)

        # 3. LLM extraction
        truncated = content[:config.EXTRACT_TRUNCATE_CHARS]  # avoid token limits
        messages = [
            {"role": "system", "content": "你是一个专业的文档信息提取助手，擅长从各类文档中准确提取结构化信息。"},
            {"role": "user", "content": EXTRACT_PROMPT + truncated}
        ]
        raw = llm_client.chat(messages, max_tokens=2000)

        # 4. Parse LLM response
        result = _parse_llm_json(raw)

        # 5. Store extracted data
        for entity in result.get("entities", []):
            db_manager.save_extracted_data(doc_id, entity.get("type", "实体"), entity.get("value", ""))
        for k, v in result.get("key_fields", {}).items():
            db_manager.save_extracted_data(doc_id, k, str(v))
        if result.get("summary"):
            db_manager.save_extracted_data(doc_id, "摘要", result["summary"])

        result["document_id"] = doc_id
        result["filename"] = filename
        return result


def _parse_llm_json(raw: str) -> dict:
    """Try to extract JSON from LLM response."""
    try:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(raw[start:end])
    except Exception:
        pass
    return {"entities": [], "key_fields": {}, "summary": raw[:500]}
