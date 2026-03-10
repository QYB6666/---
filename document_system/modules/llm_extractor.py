import json
import logging
from typing import Optional
from openai import AsyncOpenAI
from config import OPENAI_API_KEY, OPENAI_BASE_URL, MODEL_NAME

logger = logging.getLogger(__name__)

MAX_PROMPT_LENGTH = 6000
MAX_SUMMARY_LENGTH = 8000

_client: Optional[AsyncOpenAI] = None


def get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        if not OPENAI_API_KEY:
            logger.warning(
                "OPENAI_API_KEY is not set. LLM calls will fail. "
                "Set the OPENAI_API_KEY environment variable before using extraction features."
            )
        _client = AsyncOpenAI(api_key=OPENAI_API_KEY or "not-configured", base_url=OPENAI_BASE_URL)
    return _client


def _safe_parse_json(text: str) -> dict:
    """Attempt to parse JSON from LLM response, with fallback."""
    text = text.strip()
    # Strip markdown code fences if present
    for fence in ["```json", "```"]:
        if text.startswith(fence):
            text = text[len(fence):]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
    return {"raw_response": text}


class LLMExtractor:
    def __init__(self):
        self.model = MODEL_NAME

    async def _call_llm(self, system_prompt: str, user_prompt: str, max_tokens: int = 2000) -> str:
        try:
            client = get_client()
            response = await client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tokens,
                temperature=0.1,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise

    async def extract_fields(self, text: str, fields: Optional[list] = None) -> dict:
        """Extract specified fields from text, or auto-detect important entities."""
        if fields:
            fields_desc = "、".join(fields)
            system_prompt = (
                "你是一个专业的信息提取助手。请从给定文本中提取指定字段的值。"
                "以JSON格式返回结果，键为字段名，值为提取到的内容。"
                "如果某个字段在文本中不存在，将其值设为null。"
                "只返回JSON，不要有任何额外说明。"
            )
            user_prompt = (
                f"请从以下文本中提取这些字段：{fields_desc}\n\n文本内容：\n{text[:MAX_PROMPT_LENGTH]}"
            )
        else:
            system_prompt = (
                "你是一个专业的信息提取助手。请从给定文本中自动识别并提取重要实体和信息。"
                "提取类型包括：人名、组织机构、日期时间、地点、金额数字、联系方式、"
                "关键词、产品名称等。以JSON格式返回，结构为 {实体类型: [值列表]} 或 {字段名: 值}。"
                "只返回JSON，不要有任何额外说明。"
            )
            user_prompt = f"请从以下文本中提取所有重要信息：\n\n{text[:MAX_PROMPT_LENGTH]}"

        try:
            raw = await self._call_llm(system_prompt, user_prompt)
            return _safe_parse_json(raw)
        except Exception as e:
            logger.error(f"extract_fields failed: {e}")
            return {"error": str(e)}

    async def extract_entities(self, text: str) -> dict:
        """Extract named entities and structured data from text."""
        system_prompt = (
            "你是一个命名实体识别专家。请从文本中识别并提取以下类型的实体：\n"
            "- 人名(persons)\n- 组织机构(organizations)\n- 地点(locations)\n"
            "- 日期时间(dates)\n- 金额(amounts)\n- 联系方式(contacts)\n"
            "- 产品服务(products)\n- 其他关键信息(others)\n"
            "以JSON格式返回，每种类型对应一个数组。只返回JSON。"
        )
        user_prompt = f"文本内容：\n{text[:MAX_PROMPT_LENGTH]}"

        try:
            raw = await self._call_llm(system_prompt, user_prompt)
            return _safe_parse_json(raw)
        except Exception as e:
            logger.error(f"extract_entities failed: {e}")
            return {"error": str(e)}

    async def answer_question(self, text: str, question: str) -> str:
        """Answer a question about the document content."""
        system_prompt = (
            "你是一个文档分析助手。请根据提供的文档内容回答用户的问题。"
            "回答要准确、简洁，如果文档中没有相关信息，请明确说明。"
        )
        user_prompt = f"文档内容：\n{text[:MAX_PROMPT_LENGTH]}\n\n问题：{question}"

        try:
            return await self._call_llm(system_prompt, user_prompt, max_tokens=1000)
        except Exception as e:
            logger.error(f"answer_question failed: {e}")
            return f"无法回答问题：{str(e)}"

    async def summarize(self, text: str) -> str:
        """Summarize the document content."""
        system_prompt = (
            "你是一个文档摘要专家。请对提供的文档内容进行简洁、准确的摘要。"
            "摘要应包含文档的主要主题、关键信息和重要结论，长度控制在200-500字。"
        )
        user_prompt = f"请对以下文档进行摘要：\n\n{text[:MAX_SUMMARY_LENGTH]}"

        try:
            return await self._call_llm(system_prompt, user_prompt, max_tokens=800)
        except Exception as e:
            logger.error(f"summarize failed: {e}")
            return f"摘要生成失败：{str(e)}"

    async def parse_command_intent(self, command: str) -> dict:
        """Parse a natural language command to determine intent and parameters."""
        system_prompt = (
            "你是一个意图识别助手。分析用户的自然语言指令，识别其意图。\n"
            "可能的意图类型：\n"
            "- extract_fields: 提取特定字段\n"
            "- extract_entities: 提取实体\n"
            "- summarize: 摘要文档\n"
            "- answer_question: 回答问题\n"
            "- find_data: 查找特定数据\n"
            "- list_documents: 列出文档\n"
            "返回JSON格式：{\"intent\": \"类型\", \"params\": {参数字典}, \"description\": \"操作描述\"}\n"
            "只返回JSON。"
        )
        user_prompt = f"用户指令：{command}"

        try:
            raw = await self._call_llm(system_prompt, user_prompt, max_tokens=500)
            return _safe_parse_json(raw)
        except Exception as e:
            logger.error(f"parse_command_intent failed: {e}")
            return {"intent": "answer_question", "params": {"question": command}, "description": command}
