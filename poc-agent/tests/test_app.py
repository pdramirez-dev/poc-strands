import asyncio
import json

import httpx
import pytest
from fastapi.responses import StreamingResponse
from strands import Agent

from src.agent.sessions import SessionStore
from src.server.app import create_app
from tests.scripted_model import ScriptedModel, text_turn
from tests.test_streaming import BoomModel


def _store(*turns_per_session):
    return SessionStore(lambda: Agent(model=ScriptedModel(list(turns_per_session)), callback_handler=None))


def _client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def _parse(body: str) -> list[tuple[str, dict]]:
    out = []
    for frame in body.strip().split("\n\n"):
        ev, data = frame.split("\n")
        out.append((ev.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out


async def test_health():
    async with _client(create_app(_store())) as c:
        r = await c.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


async def test_stream_emits_events_in_order():
    app = create_app(_store(text_turn("Hola ", "mundo")))
    async with _client(app) as c:
        r = await c.post("/chat/stream", json={"session_id": "s1", "message": "hola"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.headers["cache-control"] == "no-cache"
    assert _parse(r.text) == [("token", {"text": "Hola "}), ("token", {"text": "mundo"}), ("done", {})]


@pytest.mark.parametrize(
    "body",
    [
        {"session_id": "s1", "message": ""},
        {"session_id": "s1", "message": "   \n "},
        {"session_id": "", "message": "hola"},
        {"session_id": "   ", "message": "hola"},
        {"session_id": "x" * 65, "message": "hola"},
        {"message": "hola"},
    ],
)
async def test_invalid_bodies_are_422(body):
    async with _client(create_app(_store())) as c:
        r = await c.post("/chat/stream", json=body)
    assert r.status_code == 422


async def test_error_event_when_agent_raises():
    store = SessionStore(lambda: Agent(model=BoomModel([]), callback_handler=None))
    async with _client(create_app(store)) as c:
        r = await c.post("/chat/stream", json={"session_id": "s1", "message": "hola"})
    assert r.status_code == 200
    events = _parse(r.text)
    assert events[-1][0] == "error" and "Ollama no responde" in events[-1][1]["message"]


async def test_cors_allows_vite_origin():
    async with _client(create_app(_store())) as c:
        r = await c.options(
            "/chat/stream",
            headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
                     "Access-Control-Request-Headers": "content-type"},
        )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


async def test_same_session_keeps_history():
    store = _store(text_turn("uno"), text_turn("dos"))
    app = create_app(store)
    async with _client(app) as c:
        for msg in ("a", "b"):
            await c.post("/chat/stream", json={"session_id": "s1", "message": msg})
    with store.reserve("s1") as session:
        assert [m["role"] for m in session.agent.messages] == ["user", "assistant", "user", "assistant"]


async def test_message_is_stripped_before_reaching_agent():
    store = _store(text_turn("ok"))
    async with _client(create_app(store)) as c:
        await c.post("/chat/stream", json={"session_id": "s1", "message": "  hola  "})
    with store.reserve("s1") as session:
        assert session.agent.messages[0]["content"][0]["text"] == "hola"


async def test_default_lifespan_loads_the_six_mcp_tools():
    app = create_app()
    async with app.router.lifespan_context(app):
        with app.state.store.reserve("s1") as session:
            assert set(session.agent.tool_names) == {
                "get_quote", "get_history", "get_fundamentals", "get_news", "get_etf_info", "compare_tickers"
            }


async def test_overlapping_requests_preserve_history_before_first_token(monkeypatch):
    store = SessionStore(lambda: Agent(model=ScriptedModel([text_turn("primero"), text_turn("segundo")]),
                                       callback_handler=None), max_sessions=1)
    ready, resume = asyncio.Event(), asyncio.Event()
    stream_response = StreamingResponse.stream_response

    async def delay_first_response(response, send):
        if not ready.is_set():
            ready.set()
            await resume.wait()
        await stream_response(response, send)

    monkeypatch.setattr(StreamingResponse, "stream_response", delay_first_response)
    async with asyncio.timeout(5), _client(create_app(store)) as client:
        async def post(session):
            response = await client.post("/chat/stream", json={"session_id": session, "message": "hola"})
            return _parse(response.text)[0]

        async with asyncio.TaskGroup() as tasks:
            first = tasks.create_task(post("s1"))
            await ready.wait()
            await post("s2")
            resume.set()
        assert first.result() == ("token", {"text": "primero"})
        assert await post("s1") == ("token", {"text": "segundo"})


async def test_cancel_after_first_token_closes_stream_and_releases_session(monkeypatch):
    store = _store(text_turn("texto"))
    ready = asyncio.Event()

    async def stall_after_token(response, send):
        await anext(response.body_iterator)
        ready.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(StreamingResponse, "stream_response", stall_after_token)
    async with asyncio.timeout(5), _client(create_app(store)) as client:
        task = asyncio.create_task(client.post("/chat/stream", json={"session_id": "s1", "message": "hola"}))
        try:
            await ready.wait()
            with store.reserve("s1") as session:
                assert session.lock.locked()
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert session.reservations == 0
        assert not session.lock.locked()


async def test_message_over_4000_chars_is_422_and_4000_is_ok():
    app = create_app(_store(text_turn("ok")))
    async with _client(app) as c:
        too_long = await c.post("/chat/stream", json={"session_id": "s1", "message": "x" * 4001})
        ok = await c.post("/chat/stream", json={"session_id": "s1", "message": "x" * 4000})
    assert too_long.status_code == 422
    assert ok.status_code == 200
