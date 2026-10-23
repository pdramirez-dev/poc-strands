import asyncio

from strands import Agent
from strands.models.ollama import OllamaModel

from src.agent.config import load_settings
from src.agent.factory import build_agent
from src.agent.prompt import SYSTEM_PROMPT
from src.agent.sessions import SessionStore


def _store():
    return SessionStore(lambda: object())


def test_same_session_returns_same_agent_and_lock():
    store = _store()
    a1, l1 = store.get("s1")
    a2, l2 = store.get("s1")
    assert a1 is a2 and l1 is l2
    assert isinstance(l1, asyncio.Lock)


def test_different_sessions_are_isolated():
    store = _store()
    a1, l1 = store.get("s1")
    a2, l2 = store.get("s2")
    assert a1 is not a2 and l1 is not l2


def test_build_agent_uses_ollama_settings_and_prompt():
    s = load_settings({"OLLAMA_HOST": "http://h:1", "OLLAMA_MODEL": "m:1"})
    agent = build_agent(s, tools=[])
    assert isinstance(agent, Agent)
    assert isinstance(agent.model, OllamaModel)
    assert agent.model.get_config()["model_id"] == "m:1"
    assert agent.system_prompt == SYSTEM_PROMPT
