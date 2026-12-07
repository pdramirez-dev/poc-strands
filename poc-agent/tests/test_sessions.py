import asyncio

from strands import Agent
from strands.models.ollama import OllamaModel

from src.agent.config import load_settings
from src.agent.factory import build_agent
from src.agent.prompt import SYSTEM_PROMPT
from src.agent.sessions import SessionStore


def _store():
    return SessionStore(lambda: object())


def _visit(store, session_id):
    with store.reserve(session_id) as session:
        return session.agent, session.lock


def test_same_session_returns_same_agent_and_lock():
    store = _store()
    a1, l1 = _visit(store, "s1")
    a2, l2 = _visit(store, "s1")
    assert a1 is a2 and l1 is l2
    assert isinstance(l1, asyncio.Lock)


def test_different_sessions_are_isolated():
    store = _store()
    a1, l1 = _visit(store, "s1")
    a2, l2 = _visit(store, "s2")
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
    a1, _ = _visit(store, "s1")
    _visit(store, "s2")
    _visit(store, "s3")
    assert _visit(store, "s1")[0] is not a1  # s1 fue expulsada y se recrea


def test_recently_used_session_survives_eviction():
    store = SessionStore(lambda: object(), max_sessions=2)
    a1, _ = _visit(store, "s1")
    _visit(store, "s2")
    _visit(store, "s1")  # s1 pasa a ser la más reciente
    _visit(store, "s3")  # expulsa a s2
    assert _visit(store, "s1")[0] is a1


def test_active_and_queued_reservations_survive_eviction():
    store = SessionStore(object, max_sessions=1)
    with store.reserve("s1") as first:
        with store.reserve("s2"):
            with store.reserve("s1") as waiting:
                assert waiting is first
            assert len(store._sessions) == 2
        assert list(store._sessions) == ["s1"]


def test_build_agent_applies_ollama_timeout():
    agent = build_agent(load_settings({"OLLAMA_TIMEOUT": "77"}), tools=[])
    assert agent.model.client_args == {"timeout": 77.0}
