import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "historical-fault-diagnosis-agent"
    db_path: Path = Field(default=Path("./data/historical_diagnosis.db"), alias="DIAGNOSIS_DB_PATH")
    host: str = Field(default="0.0.0.0", alias="DIAGNOSIS_HOST")
    port: int = Field(default=8890, alias="DIAGNOSIS_PORT")
    api_key: str = Field(default="", alias="DIAGNOSIS_API_KEY")
    base_url: str = Field(default="https://dashscope.aliyuncs.com/compatible-mode/v1", alias="DIAGNOSIS_BASE_URL")
    model_name: str = Field(default="qwen-plus", alias="DIAGNOSIS_MODEL")
    llm_enabled: bool = Field(default=False, alias="DIAGNOSIS_LLM_ENABLED")
    rag_enabled: bool = Field(default=False, alias="DIAGNOSIS_RAG_ENABLED")
    rag_endpoint: str = Field(default="", alias="DIAGNOSIS_RAG_ENDPOINT")

    def model_post_init(self, __context) -> None:
        if not self.api_key:
            self.api_key = os.getenv("MEMORY_API_KEY", "")
        if not self.base_url or self.base_url == "https://dashscope.aliyuncs.com/compatible-mode/v1":
            self.base_url = os.getenv("MEMORY_BASE_URL", self.base_url)
        if not self.model_name or self.model_name == "qwen-plus":
            self.model_name = os.getenv("MEMORY_MODEL", self.model_name)
        if not self.llm_enabled and self.api_key:
            memory_llm_flag = os.getenv("MEMORY_API_KEY")
            if memory_llm_flag:
                self.llm_enabled = True


settings = Settings()
