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
        last = messages[-1]["content"] if messages else ""
        if "JSON" in last or "提取" in last:
            return '{"entities": [{"type": "示例", "value": "演示数据（未配置API密钥）"}], "key_fields": {"备注": "请配置LLM_API_KEY环境变量以启用真实提取"}, "summary": "演示模式：未配置API密钥，返回模拟数据。"}'
        return "演示模式：未配置 LLM_API_KEY 环境变量，无法调用真实AI接口。请设置 LLM_API_KEY 后重试。"
