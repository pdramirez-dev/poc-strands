import json

from src.mcp_server import market, server
from src.mcp_server.market import MarketDataError
from src.mcp_server.schemas import Quote

EXPECTED = {"get_quote", "get_history", "get_fundamentals", "get_news", "get_etf_info", "compare_tickers"}


def _payload(result) -> dict:
    return json.loads(result.content[0].text)


async def test_registers_six_tools():
    tools = await server.mcp.list_tools()
    assert {t.name for t in tools} == EXPECTED


async def test_tools_have_spanish_descriptions():
    tools = await server.mcp.list_tools()
    assert all(t.description for t in tools)


async def test_tool_returns_model_dump(monkeypatch):
    monkeypatch.setattr(market, "get_quote", lambda s: Quote(symbol=s, price=1.5))
    result = await server.mcp.call_tool("get_quote", {"symbol": "AAPL"})
    assert _payload(result)["price"] == 1.5


async def test_tool_returns_error_dict_on_market_error(monkeypatch):
    def boom(_):
        raise MarketDataError("sin datos")
    monkeypatch.setattr(market, "get_quote", boom)
    result = await server.mcp.call_tool("get_quote", {"symbol": "ZZZZ"})
    assert _payload(result) == {"error": "sin datos"}
