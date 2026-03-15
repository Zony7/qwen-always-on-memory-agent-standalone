from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "qwen-always-on-memory-agent"
    api_key: str = Field(default="", alias="MEMORY_API_KEY")
    base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        alias="MEMORY_BASE_URL",
    )
    model_name: str = Field(default="qwen-plus", alias="MEMORY_MODEL")
    vision_model_name: str = Field(default="qwen3-vl-plus", alias="MEMORY_VISION_MODEL")
    db_path: Path = Field(default=Path("./data/memory.db"), alias="MEMORY_DB_PATH")
    inbox_dir: Path = Field(default=Path("./inbox"), alias="MEMORY_INBOX_DIR")
    consolidate_interval_minutes: int = Field(default=30, alias="MEMORY_CONSOLIDATE_INTERVAL_MINUTES")
    watcher_poll_seconds: int = Field(default=5, alias="MEMORY_WATCHER_POLL_SECONDS")
    host: str = Field(default="0.0.0.0", alias="MEMORY_HOST")
    port: int = Field(default=8890, alias="MEMORY_PORT")
    max_text_chars: int = Field(default=20000, alias="MEMORY_MAX_TEXT_CHARS")
    max_query_memories: int = Field(default=60, alias="MEMORY_MAX_QUERY_MEMORIES")
    max_consolidation_batch: int = Field(default=12, alias="MEMORY_MAX_CONSOLIDATION_BATCH")


settings = Settings()
