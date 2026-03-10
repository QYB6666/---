import config


class LLMClient:
    def __init__(self):
        self.api_key = config.LLM_API_KEY
        self.base_url = config.LLM_BASE_URL
        self.model = config.LLM_MODEL

    def chat(self, messages: list, max_tokens: int = 2000) -> str:
        if not self.api_key:
            return self._mock_response(messages)
        try:
            from openai import OpenAI
            client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"[LLM错误] {str(e)}"

    def _mock_response(self, messages: list) -> str:
        """Return a mock response when no API key is configured."""
        system_content = messages[0]["content"] if messages else ""
        if "提取结构化信息" in system_content or "文档信息提取助手" in system_content:
            return '{"entities": [{"type": "示例", "value": "演示数据（未配置API密钥）"}], "key_fields": {"备注": "请配置LLM_API_KEY环境变量以启用真实提取"}, "summary": "演示模式：未配置API密钥，返回模拟数据。"}'
        if "表格填写助手" in system_content or "精准的表格填写助手" in system_content:
            return '{}'
        return "【演示模式】未配置 LLM_API_KEY 环境变量，无法调用真实AI接口。\n\n请通过以下方式启用真实AI功能：\n1. 设置环境变量 LLM_API_KEY=您的API密钥\n2. 可选：设置 LLM_BASE_URL（默认使用 OpenAI 接口）\n3. 可选：设置 LLM_MODEL（默认使用 gpt-4o-mini）\n\n重新启动应用后即可使用真实AI提取与问答功能。"
