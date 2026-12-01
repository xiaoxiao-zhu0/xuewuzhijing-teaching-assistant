"""Portable, local-first configuration. No automatic model downloads or calls."""
import os
import secrets
from pathlib import Path
from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parent.parent
# Supplemental credentials must not discard the existing signing key or data settings.
_base_env = os.getenv('APP_BASE_ENV_FILE', str(BASE_DIR / '.env') if 'APP_ENV_FILE' not in os.environ else '')
_env_values = dotenv_values(_base_env) if _base_env else {}
_env_file = os.getenv('APP_ENV_FILE')
if _env_file:
    _env_values.update(dotenv_values(_env_file))
for _name, _value in _env_values.items():
    if _value is not None:
        os.environ.setdefault(_name, _value)
APP_ENV = os.getenv("APP_ENV", "demo").strip().lower()
DATA_DIR = Path(os.getenv("APP_DATA_DIR", str(BASE_DIR / "data"))).expanduser().resolve()
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8004"))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'database' / 'test.db').as_posix()}")
if DATABASE_URL.startswith("sqlite:///") and DATABASE_URL != "sqlite:///:memory:":
    db_path = Path(DATABASE_URL[len("sqlite:///"):])
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    DATABASE_URL = f"sqlite:///{db_path.resolve().as_posix()}"
UPLOAD_DIR = str(DATA_DIR / "uploads")
COURSEWARE_DIR = str(DATA_DIR / "courseware")
COURSEWARE_MANIFEST_DIR = str(Path(COURSEWARE_DIR) / "manifests")
COURSEWARE_PREVIEW_DIR = str(Path(COURSEWARE_DIR) / "previews")
KNOWLEDGE_BASE_DIR = str(DATA_DIR / "knowledge_base")
TASKS_DIR = str(DATA_DIR / "tasks")
SESSIONS_DIR = str(DATA_DIR / "sessions")
LOG_DIR = str(DATA_DIR / "logs")
for directory in (UPLOAD_DIR, COURSEWARE_DIR, COURSEWARE_MANIFEST_DIR,
                  COURSEWARE_PREVIEW_DIR, KNOWLEDGE_BASE_DIR, TASKS_DIR, SESSIONS_DIR, LOG_DIR):
    Path(directory).mkdir(parents=True, exist_ok=True)


def _signing_key() -> str:
    value = os.getenv("JWT_SECRET_KEY", "").strip()
    if value and len(value) >= 32 and value != "your-secret-key-change-in-production":
        return value
    if APP_ENV == "production":
        raise RuntimeError("Production requires a private JWT_SECRET_KEY of at least 32 characters")
    key_path = DATA_DIR / ".secrets" / "jwt.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(key_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        key = key_path.read_text(encoding="utf-8").strip()
    else:
        key = secrets.token_urlsafe(48)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(key)
    if len(key) < 32:
        raise RuntimeError("Local signing key is invalid; restore the private configuration")
    return key


JWT_SECRET_KEY = _signing_key()
SESSION_COOKIE = "teaching_session"
COOKIE_SECURE = APP_ENV == "production"
CORS_ORIGINS = [v.strip() for v in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8004,http://127.0.0.1:8004").split(",") if v.strip()]
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "20")) * 1024 * 1024
MAX_DOCUMENT_CHARS = int(os.getenv("MAX_DOCUMENT_CHARS", "2000000"))
MAX_USER_STORAGE_BYTES = int(os.getenv("MAX_USER_STORAGE_MB", "200")) * 1024 * 1024
MAX_TOTAL_STORAGE_BYTES = int(os.getenv('MAX_TOTAL_STORAGE_MB', '2048')) * 1024 * 1024
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 5000
LLM_MODE = os.getenv("LLM_MODE", "offline").strip().lower()
if LLM_MODE not in {"offline", "local", "api"}:
    raise RuntimeError("LLM_MODE must be offline, local or api")
API_PROFILE = os.getenv('API_PROFILE', 'legacy').strip().lower()
if API_PROFILE not in {'legacy', 'free'}:
    raise RuntimeError('API_PROFILE must be legacy or free')
FREE_API_PROVIDER = os.getenv('FREE_API_PROVIDER', 'modelscope').strip().lower()
FREE_API_MODEL = os.getenv('FREE_API_MODEL', 'openrouter/free' if FREE_API_PROVIDER == 'openrouter' else 'Qwen/Qwen3-8B').strip()
FREE_API_KEY = os.getenv('FREE_API_KEY', '').strip()
FREE_API_TIMEOUT_SECONDS = int(os.getenv('FREE_API_TIMEOUT_SECONDS', '90'))
LOCAL_LLM_BASE_URL = os.getenv("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
LOCAL_LLM_MODEL = os.getenv("LOCAL_LLM_MODEL", "qwen2.5:3b")
QWEN_API_KEY = os.getenv("QWEN_API_KEY", "").strip()
QWEN_MODEL = os.getenv("QWEN_MODEL", os.getenv("MODEL_NAME", "qwen-plus")).strip()
QWEN_API_URL = os.getenv("QWEN_API_URL", "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation").strip()
FALLBACK_API_KEY = os.getenv("FALLBACK_API_KEY", "").strip()
FALLBACK_BASE_URL = os.getenv("FALLBACK_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1").rstrip("/")
FALLBACK_CHAT_MODEL = os.getenv("FALLBACK_CHAT_MODEL", "qwen-plus").strip()
ALLOW_EXTERNAL_FALLBACK = os.getenv("ALLOW_EXTERNAL_FALLBACK", "false").lower() == "true"
MODEL_TIMEOUT_SECONDS = int(os.getenv("MODEL_TIMEOUT_SECONDS", "45"))
LOCAL_MODEL_TIMEOUT_SECONDS = int(os.getenv("LOCAL_MODEL_TIMEOUT_SECONDS", "180"))
EMBEDDING_BACKEND = os.getenv("EMBEDDING_BACKEND", "lexical").lower()
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "1536"))
EMBEDDING_MODEL_PATH = os.getenv("EMBEDDING_MODEL_PATH", "")
EMBEDDING_MODEL_VERSION = os.getenv("EMBEDDING_MODEL_VERSION", "1")
EMBEDDING_QUERY_PREFIX = os.getenv("EMBEDDING_QUERY_PREFIX", "")
RAG_SEMANTIC_MIN_SCORE = float(os.getenv("RAG_SEMANTIC_MIN_SCORE", "0.15"))
RAG_CHUNKER = os.getenv("RAG_CHUNKER", "structural").strip().lower()
if RAG_CHUNKER not in {"structural", "paragraph"}:
    raise RuntimeError("RAG_CHUNKER must be structural or paragraph")
if not 0 <= RAG_SEMANTIC_MIN_SCORE <= 1:
    raise RuntimeError("RAG_SEMANTIC_MIN_SCORE must be between 0 and 1")
