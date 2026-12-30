from pathlib import Path

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):

    APP_NAME: str = "Project Elysium"
    APP_VERSION: str = "0.19.0"

    ENVIRONMENT: str = "development"

    DATABASE_URL: str = "sqlite:///./data/elysium.db"

    # Primary / OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Multi-provider OpenAI-compatible LLM options
    LLM_ENABLED: bool = True
    LLM_PROVIDER: str = "auto"  # auto | openai | gemini | groq | openrouter | ollama | custom
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = "meta-llama/llama-3.3-70b-instruct:free"

    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434/v1"
    OLLAMA_MODEL: str = ""

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore"
    )


settings = Settings()


def load_yaml(filename: str) -> dict:

    file_path = ROOT_DIR / "config" / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)
