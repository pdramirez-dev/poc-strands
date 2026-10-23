from src.agent.config import load_settings


def test_defaults():
    s = load_settings({})
    assert s.ollama_host == "http://localhost:11434"
    assert s.ollama_model == "muse-glimmer:30b"
    assert s.allowed_origin == "http://localhost:5173"
    assert s.ollama_timeout == 300.0


def test_env_overrides():
    s = load_settings({"OLLAMA_MODEL": "llama3.1", "OLLAMA_HOST": "http://x:1"})
    assert s.ollama_model == "llama3.1"
    assert s.ollama_host == "http://x:1"


def test_settings_is_frozen_pydantic_model():
    import pytest
    from pydantic import BaseModel, ValidationError
    s = load_settings({})
    assert isinstance(s, BaseModel)
    with pytest.raises(ValidationError):
        s.ollama_model = "otro"


def test_timeout_env_override():
    assert load_settings({"OLLAMA_TIMEOUT": "45"}).ollama_timeout == 45.0
