"""Servidor MCP (stdio) con herramientas de mercado basadas en yfinance."""

import functools

from mcp.server.mcpserver import MCPServer

from src.mcp_server import market
from src.mcp_server.market import MarketDataError

mcp = MCPServer("yfinance")


def _safe(fn):
    """Convierte el modelo Pydantic en dict y los errores de mercado en {"error": ...}."""

    @functools.wraps(fn)
    def inner(*args, **kwargs) -> dict:
        try:
            return fn(*args, **kwargs).model_dump()
        except MarketDataError as e:
            return {"error": str(e)}

    return inner


@mcp.tool()
@_safe
def get_quote(symbol: str):
    """Cotización actual de una acción o ETF de EE.UU. (precio, variación del día, capitalización).

    symbol: ticker en EE.UU., por ejemplo AAPL, MSFT o SPY.
    """
    return market.get_quote(symbol)


@mcp.tool()
@_safe
def get_history(symbol: str, period: str = "1y", interval: str = "1d"):
    """Histórico de precios de cierre de un ticker de EE.UU.

    symbol: ticker, por ejemplo NVDA.
    period: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd o max.
    interval: 1d, 1wk o 1mo.
    """
    return market.get_history(symbol, period, interval)


@mcp.tool()
@_safe
def get_fundamentals(symbol: str):
    """Fundamentales de una acción: P/E, P/E esperado, EPS, rendimiento por dividendo (en %), margen y sector.

    symbol: ticker de la acción.
    """
    return market.get_fundamentals(symbol)


@mcp.tool()
@_safe
def get_news(symbol: str, limit: int = 5):
    """Noticias recientes de un ticker. Puede devolver una lista vacía si no hay noticias.

    symbol: ticker.
    limit: máximo de noticias a devolver.
    """
    return market.get_news(symbol, limit)


@mcp.tool()
@_safe
def get_etf_info(symbol: str):
    """Información de un ETF: comisión anual (expense ratio), activos totales, categoría y principales posiciones.

    symbol: ticker del ETF, por ejemplo VOO o QQQ.
    """
    return market.get_etf_info(symbol)


@mcp.tool()
@_safe
def compare_tickers(symbols: list[str], period: str = "1y"):
    """Compara entre 2 y 5 tickers: cotización actual de cada uno y su serie histórica de cierre.

    symbols: lista de 2 a 5 tickers, por ejemplo ["AAPL", "MSFT"].
    period: periodo del histórico, por ejemplo 6mo, 1y o 5y.
    """
    return market.compare_tickers(symbols, period)


if __name__ == "__main__":
    mcp.run()
