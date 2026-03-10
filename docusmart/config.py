import os

LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini")
DB_PATH = os.path.join(os.path.dirname(__file__), "data", "docusmart.db")
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "data", "uploads")
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {"docx", "xlsx", "md", "txt"}
EXTRACT_TRUNCATE_CHARS = 4000   # max document chars sent to LLM for extraction
FILL_TRUNCATE_CHARS = 3000      # max extracted-data chars sent to LLM for template filling
QUERY_MAX_RECORDS = 50          # max extracted-data records included in query context
