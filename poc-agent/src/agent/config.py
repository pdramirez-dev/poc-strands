import os
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ollama_host: str
    ollama_model: str
    allowed_origin: str


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    return Settings(
        ollama_host=env.get("OLLAMA_HOST", "http://localhost:11434"),
        ollama_model=env.get("OLLAMA_MODEL", "muse-glimmer:30b"),
        allowed_origin=env.get("ALLOWED_ORIGIN", "http://localhost:5173"),
    )
