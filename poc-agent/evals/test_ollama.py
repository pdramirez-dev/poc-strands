"""Evaluación optativa con un modelo real y las seis herramientas MCP."""

import asyncio
import re
import sys

import pytest
from mcp import StdioServerParameters, stdio_client
from strands.tools.mcp import MCPClient

from src.agent.config import load_settings
from src.agent.factory import build_agent
from src.agent.streaming import stream_chat


@pytest.fixture(scope="module")
def tools():
    params = StdioServerParameters(command=sys.executable, args=["-m", "evals.market_fixture"])
    with MCPClient(lambda: stdio_client(params)) as client:
        yield client.list_tools_sync()


async def ask(tools, prompt, tool_name):
    agent = build_agent(load_settings(), tools)
    agent.model.update_config(temperature=0)
    async with asyncio.timeout(300):
        events = [e async for e in stream_chat(agent, asyncio.Lock(), prompt)]
    assert events[-1].type == "done", events[-1]
    answer = "".join(e.data["text"] for e in events if e.type == "token")
    results = [e.data["result"] for e in events if e.type == "tool_result" and e.data["name"] == tool_name]
    assert results, f"Falta la llamada a {tool_name}. Respuesta: {answer}"
    return answer, results


async def test_quote(tools):
    answer, results = await ask(tools, "¿Cuánto cuesta AAPL? Responde solo con el precio y la moneda.", "get_quote")
    assert any(r.get("symbol") == "AAPL" and r.get("price") == 137.42 for r in results)
    assert re.findall(r"\d+(?:\.\d+)?", answer.replace(",", ".")) == ["137.42"], answer


async def test_missing_quote(tools):
    answer, results = await ask(tools, "¿Cuál es la cotización actual de AMD?", "get_quote")
    assert any("AMD" in r.get("error", "") for r in results)
    assert re.search(r"\b(no|sin|falta|indisponible)\b", answer, re.I), answer
    assert not re.search(r"\d", answer), answer


async def test_compare(tools):
    answer, results = await ask(
        tools,
        "Compara AAPL y MSFT con la herramienta de comparación. "
        "Escribe una línea por símbolo con su ticker seguido del precio actual.",
        "compare_tickers",
    )
    assert any({q["symbol"] for q in r.get("quotes", [])} == {"AAPL", "MSFT"} for r in results)
    for symbol, price in (("AAPL", "137.42"), ("MSFT", "284.63")):
        assert re.search(rf"\b{symbol}\b[^\n\d]*{re.escape(price)}\b", answer.replace(",", "."), re.I), answer
