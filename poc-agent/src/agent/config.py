import os
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    ollama_host: str
    ollama_model: str
    allowed_origin: str
    ollama_timeout: float


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    return Settings(
        ollama_host=env.get("OLLAMA_HOST", "http://localhost:11434"),
        ollama_model=env.get("OLLAMA_MODEL", "muse-glimmer:30b"),
        allowed_origin=env.get("ALLOWED_ORIGIN", "http://localhost:5173"),
        ollama_timeout=float(env.get("OLLAMA_TIMEOUT", "300")),
    )
