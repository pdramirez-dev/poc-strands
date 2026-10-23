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


def test_oldest_idle_session_is_evicted_when_over_the_cap():
    store = SessionStore(lambda: object(), max_sessions=2)
    a1, _ = store.get("s1")
    store.get("s2")
    store.get("s3")
    assert store.get("s1")[0] is not a1  # s1 fue expulsada y se recrea


def test_recently_used_session_survives_eviction():
    store = SessionStore(lambda: object(), max_sessions=2)
    a1, _ = store.get("s1")
    store.get("s2")
    store.get("s1")  # s1 pasa a ser la más reciente
    store.get("s3")  # expulsa a s2
    assert store.get("s1")[0] is a1


async def test_session_in_use_is_never_evicted():
    store = SessionStore(lambda: object(), max_sessions=1)
    a1, lock1 = store.get("s1")
    async with lock1:
        store.get("s2")  # s1 está ocupada: no se puede expulsar
        assert store.get("s1")[0] is a1


def test_build_agent_applies_ollama_timeout():
    agent = build_agent(load_settings({"OLLAMA_TIMEOUT": "77"}), tools=[])
    assert agent.model.client_args == {"timeout": 77.0}
