import asyncio
import json

import pytest
from strands import Agent, tool

from src.agent.streaming import ChatEvent, stream_chat, to_sse
from tests.scripted_model import ScriptedModel, text_turn, tool_turn


@tool
def get_quote(symbol: str) -> dict:
    """Cotización de prueba."""
    return {"symbol": symbol, "price": 1.5}


@tool
def get_plain(symbol: str) -> str:
    """Devuelve texto que no es JSON."""
    return "texto plano"


def _agent(turns, tools=()):
    return Agent(model=ScriptedModel(turns), tools=list(tools), callback_handler=None)


async def _collect(agent, lock=None, msg="hola"):
    return [e async for e in stream_chat(agent, lock or asyncio.Lock(), msg)]


async def test_tokens_become_token_events_and_end_with_done():
    events = await _collect(_agent([text_turn("Hola ", "mundo")]))
    assert [e.type for e in events] == ["token", "token", "done"]
    assert [e.data["text"] for e in events[:2]] == ["Hola ", "mundo"]
    assert events[-1].data == {}


async def test_tool_use_emits_single_tool_start_even_if_input_streams():
    agent = _agent([tool_turn("tu1", "get_quote", '{"symbol": "AAPL"}'), text_turn("ok")], [get_quote])
    events = await _collect(agent)
    starts = [e for e in events if e.type == "tool_start"]
    assert len(starts) == 1
    assert starts[0].data == {"id": "tu1", "name": "get_quote"}


async def test_tool_result_json_is_parsed_with_name_and_id():
    agent = _agent([tool_turn("tu1", "get_quote", '{"symbol": "AAPL"}'), text_turn("ok")], [get_quote])
    events = await _collect(agent)
    results = [e for e in events if e.type == "tool_result"]
    assert results[0].data == {
        "id": "tu1",
        "name": "get_quote",
        "result": {"symbol": "AAPL", "price": 1.5},
    }
    types = [e.type for e in events]
    assert types.index("tool_start") < types.index("tool_result") < types.index("token")


async def test_tool_result_plain_text_is_wrapped():
    agent = _agent([tool_turn("tu2", "get_plain", '{"symbol": "X"}'), text_turn("ok")], [get_plain])
    result = [e for e in await _collect(agent) if e.type == "tool_result"][0]
    assert result.data["result"] == {"text": "texto plano"}


class BoomModel(ScriptedModel):
    async def stream(self, *a, **k):
        raise ConnectionError("Ollama no responde")
        yield  # pragma: no cover


async def test_exception_becomes_error_event_not_raise():
    agent = Agent(model=BoomModel([]), callback_handler=None)
    events = await _collect(agent)
    assert events[-1].type == "error"
    assert "Ollama no responde" in events[-1].data["message"]
    assert "done" not in [e.type for e in events]


async def test_lock_released_after_error():
    lock = asyncio.Lock()
    await _collect(Agent(model=BoomModel([]), callback_handler=None), lock)
    assert not lock.locked()


async def test_lock_released_when_consumer_cancels():
    lock = asyncio.Lock()
    gen = stream_chat(_agent([text_turn("a", "b", "c")]), lock, "hola")
    await gen.__anext__()
    assert lock.locked()
    await gen.aclose()
    assert not lock.locked()


async def test_concurrent_streams_on_same_lock_are_serialized():
    lock = asyncio.Lock()
    a1, a2 = _agent([text_turn("1a", "1b")]), _agent([text_turn("2a", "2b")])
    order: list[str] = []

    async def run(agent, tag):
        async for e in stream_chat(agent, lock, "x"):
            order.append(f"{tag}:{e.type}")
            await asyncio.sleep(0)

    await asyncio.gather(run(a1, "A"), run(a2, "B"))
    first = order[0][0]
    assert [o[0] for o in order] == [first] * 3 + [("B" if first == "A" else "A")] * 3


def test_to_sse_format_is_single_data_line_with_unicode():
    out = to_sse(ChatEvent(type="token", data={"text": "línea1\nlínea2 ñ"}))
    assert out.endswith("\n\n")
    lines = out.rstrip("\n").split("\n")
    assert lines[0] == "event: token"
    assert len(lines) == 2 and lines[1].startswith("data: ")
    assert json.loads(lines[1][6:]) == {"text": "línea1\nlínea2 ñ"}
    assert "ñ" in out


def test_chat_event_rejects_unknown_type():
    with pytest.raises(Exception):
        ChatEvent(type="otro", data={})


async def test_empty_text_chunks_are_not_emitted():
    events = await _collect(_agent([text_turn("", "Hola", "")]))
    assert [e.type for e in events] == ["token", "done"]
    assert events[0].data == {"text": "Hola"}


@tool
def get_broken(symbol: str) -> dict:
    """Herramienta que falla."""
    raise ValueError("argumentos inválidos")


async def test_failed_tool_result_becomes_error_dict():
    agent = _agent([tool_turn("tu9", "get_broken", '{"symbol": "X"}'), text_turn("ok")], [get_broken])
    result = [e for e in await _collect(agent) if e.type == "tool_result"][0]
    assert result.data["name"] == "get_broken"
    assert set(result.data["result"]) == {"error"}
    assert "argumentos inválidos" in result.data["result"]["error"]
