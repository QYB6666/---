import json
import logging
from typing import Optional
from openai import OpenAI
from app.config import settings

logger = logging.getLogger(__name__)

_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        if not settings.OPENAI_API_KEY:
            raise ValueError(
                "OPENAI_API_KEY is not configured. "
                "Please set it in your .env file or environment variables."
            )
        _client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE,
        )
    return _client


def _call_llm(system_prompt: str, user_prompt: str, max_tokens: int = 4096) -> str:
    client = _get_client()
    response = client.chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=max_tokens,
        temperature=0.1,
    )
    return response.choices[0].message.content or ""


def _parse_json_response(raw: str) -> dict:
    """Extract JSON from LLM response, stripping markdown fences if present."""
    text = raw.strip()
    # Strip ```json ... ``` or ``` ... ```
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2:
            # Remove first fence line and last fence line if present
            inner = lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]
            text = "\n".join(inner).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to locate first { and last }
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
    logger.warning("Could not parse LLM JSON response: %s", raw[:200])
    return {}


def extract_info(text: str, fields: list = None, user_prompt: str = None) -> dict:
    system = (
        "你是一个专业的文档分析助手，能够从文档中准确提取关键信息。"
        "请以JSON格式返回提取结果，不要包含其他说明文字。"
    )
    if user_prompt:
        prompt = f"{user_prompt}\n\n文档内容：\n{text[:8000]}"
    elif fields:
        fields_str = "、".join(fields)
        prompt = (
            f"请从以下文档中提取这些字段：{fields_str}。"
            f"以JSON格式返回，key为字段名，value为提取的值。"
            f"\n\n文档内容：\n{text[:8000]}"
        )
    else:
        prompt = (
            "请从以下文档中提取所有关键信息，包括但不限于："
            "人名、日期、金额、地址、联系方式、合同条款等重要信息。"
            "以JSON格式返回。"
            f"\n\n文档内容：\n{text[:8000]}"
        )
    try:
        raw = _call_llm(system, prompt)
        return _parse_json_response(raw)
    except Exception as e:
        logger.error("extract_info failed: %s", e)
        return {"error": str(e)}


def fill_table(template_fields: list, available_data: dict, user_instructions: str = None) -> dict:
    system = (
        "你是一个专业的文档填写助手。根据提供的数据，为模板字段匹配合适的值。"
        "请以JSON格式返回，key为字段名，value为填写的值。不要包含其他说明文字。"
    )
    data_str = json.dumps(available_data, ensure_ascii=False, indent=2)
    fields_str = json.dumps(template_fields, ensure_ascii=False)
    instructions_part = f"\n额外指示：{user_instructions}" if user_instructions else ""
    prompt = (
        f"模板字段列表：{fields_str}\n\n"
        f"可用数据：\n{data_str}{instructions_part}\n\n"
        "请为每个模板字段从可用数据中找到最匹配的值并填写。"
        "如果某字段没有对应数据，值设为空字符串。"
    )
    try:
        raw = _call_llm(system, prompt)
        return _parse_json_response(raw)
    except Exception as e:
        logger.error("fill_table failed: %s", e)
        return {"error": str(e)}


def process_instruction(instruction: str, document_text: str) -> str:
    system = (
        "你是一个专业的文档处理助手，能够根据用户的自然语言指令对文档进行编辑、"
        "格式化、信息提取等操作。请直接返回处理结果。"
    )
    prompt = (
        f"用户指令：{instruction}\n\n"
        f"文档内容：\n{document_text[:8000]}"
    )
    try:
        return _call_llm(system, prompt, max_tokens=4096)
    except Exception as e:
        logger.error("process_instruction failed: %s", e)
        return f"处理失败：{e}"
