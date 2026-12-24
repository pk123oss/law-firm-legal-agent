from pathlib import Path
from pydantic_settings import BaseSettings


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "律所法律服务智能体系统"
    APP_VERSION: str = "1.0.0"
    SECRET_KEY: str = "law-firm-agent-local-secret-key-2026"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # Default SQLite for zero-config local dev; switch to mysql+pymysql://user:pwd@localhost:3306/law_firm_db
    DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'backend' / 'law_firm.db').as_posix()}"

    # Ollama local LLM endpoint (sensitive data never leaves localhost)
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"

    # Local knowledge base & Chroma persistence
    KB_DIR: Path = ROOT_DIR / "data" / "knowledge_base"
    CHROMA_DIR: Path = ROOT_DIR / "backend" / "chroma_db"

    class Config:
        env_file = str(ROOT_DIR / "backend" / ".env")
        extra = "ignore"


settings = Settings()
