"""Servidor MCP de la aplicación con precios de prueba en lugar de Yahoo."""

from src.mcp_server import market
from src.mcp_server.server import mcp
from tests.test_market import FakeTicker


def fixture_ticker(symbol: str) -> FakeTicker:
    prices = {"AAPL": 137.42, "MSFT": 284.63}
    if symbol not in prices:
        return FakeTicker(symbol, info={}, empty=True, funds=False)
    price = prices[symbol]
    return FakeTicker(symbol, info={"currentPrice": price, "currency": "USD"}, closes=(price,))


if __name__ == "__main__":
    market._ticker = fixture_ticker
    mcp.run()
