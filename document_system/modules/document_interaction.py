import json
import logging
from typing import Optional
from modules.llm_extractor import LLMExtractor

logger = logging.getLogger(__name__)


class DocumentInteractor:
    def __init__(self):
        self.extractor = LLMExtractor()

    async def process_command(self, command: str, document_id: Optional[int] = None,
                               documents: Optional[list] = None) -> dict:
        """
        Process a natural language command against one or all documents.

        Args:
            command: Natural language command (may be Chinese or English)
            document_id: Optional specific document ID to operate on
            documents: List of document dicts with 'id', 'filename', 'content', 'extracted_data'

        Returns:
            dict with 'result', 'action', 'description'
        """
        if not documents:
            return {
                "action": "error",
                "description": "没有可用的文档",
                "result": "数据库中没有文档，请先上传文档。",
            }

        # Filter to specific document if requested
        target_docs = documents
        if document_id is not None:
            target_docs = [d for d in documents if d.get("id") == document_id]
            if not target_docs:
                return {
                    "action": "error",
                    "description": f"未找到ID为 {document_id} 的文档",
                    "result": f"未找到文档 {document_id}。",
                }

        # Parse intent
        try:
            intent_data = await self.extractor.parse_command_intent(command)
        except Exception as e:
            logger.error(f"Intent parsing failed: {e}")
            intent_data = {"intent": "answer_question", "params": {"question": command}}

        intent = intent_data.get("intent", "answer_question")
        params = intent_data.get("params", {})
        description = intent_data.get("description", command)

        try:
            if intent == "summarize":
                result = await self._do_summarize(target_docs)
            elif intent == "extract_fields":
                fields = params.get("fields", [])
                if isinstance(fields, str):
                    fields = [f.strip() for f in fields.split(",") if f.strip()]
                result = await self._do_extract_fields(target_docs, fields)
            elif intent == "extract_entities":
                result = await self._do_extract_entities(target_docs)
            elif intent == "find_data":
                query = params.get("query", command)
                result = await self._do_find_data(target_docs, query)
            elif intent == "list_documents":
                result = self._do_list_documents(documents)
            else:
                # Default: answer question
                question = params.get("question", command)
                result = await self._do_answer_question(target_docs, question)
        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            result = f"执行命令时出错：{str(e)}"

        return {
            "action": intent,
            "description": description,
            "result": result,
            "documents_processed": len(target_docs),
        }

    async def _do_summarize(self, docs: list) -> str:
        if len(docs) == 1:
            content = docs[0].get("content", "")
            return await self.extractor.summarize(content)

        summaries = []
        for doc in docs[:5]:  # Limit to 5 docs
            content = doc.get("content", "")
            if content:
                summary = await self.extractor.summarize(content[:3000])
                summaries.append(f"**{doc.get('filename', '未知文档')}**: {summary}")
        return "\n\n".join(summaries) if summaries else "无法生成摘要"

    async def _do_extract_fields(self, docs: list, fields: list) -> dict:
        results = {}
        for doc in docs[:5]:
            content = doc.get("content", "")
            if content:
                extracted = await self.extractor.extract_fields(content, fields if fields else None)
                results[doc.get("filename", f"doc_{doc.get('id')}")] = extracted
        return results

    async def _do_extract_entities(self, docs: list) -> dict:
        results = {}
        for doc in docs[:5]:
            content = doc.get("content", "")
            if content:
                entities = await self.extractor.extract_entities(content)
                results[doc.get("filename", f"doc_{doc.get('id')}")] = entities
        return results

    async def _do_find_data(self, docs: list, query: str) -> dict:
        results = {}
        for doc in docs[:5]:
            content = doc.get("content", "")
            if content:
                answer = await self.extractor.answer_question(content, f"请找出文档中与以下内容相关的所有信息：{query}")
                results[doc.get("filename", f"doc_{doc.get('id')}")] = answer
        return results

    async def _do_answer_question(self, docs: list, question: str) -> str:
        if len(docs) == 1:
            content = docs[0].get("content", "")
            return await self.extractor.answer_question(content, question)

        # Combine content from multiple docs
        combined = ""
        for doc in docs[:3]:
            content = doc.get("content", "")
            if content:
                combined += f"\n\n[文档: {doc.get('filename', '未知')}]\n{content[:2000]}"

        return await self.extractor.answer_question(combined, question)

    def _do_list_documents(self, docs: list) -> list:
        return [
            {
                "id": d.get("id"),
                "filename": d.get("filename"),
                "file_type": d.get("file_type"),
                "status": d.get("status"),
            }
            for d in docs
        ]
