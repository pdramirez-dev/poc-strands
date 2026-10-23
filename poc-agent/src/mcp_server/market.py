"""Funciones de mercado sobre yfinance. Devuelven dicts JSON-serializables."""

import functools
import math
import re

import yfinance

_TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")


class MarketDataError(ValueError):
    """Ticker inválido o datos de mercado no disponibles."""


def _ticker(symbol: str) -> yfinance.Ticker:
    return yfinance.Ticker(symbol)


def _wrap(fn):
    @functools.wraps(fn)
    def inner(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except MarketDataError:
            raise
        except Exception as e:
            raise MarketDataError(f"No se pudieron obtener datos de mercado: {e}") from e

    return inner


def _num(value):
    """float limpio, o None si falta o es NaN."""
    if value is None:
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def normalize_ticker(symbol: str) -> str:
    s = (symbol or "").strip().upper()
    if not _TICKER_RE.match(s):
        raise MarketDataError(f"Ticker inválido: {symbol!r}")
    return s


def _points(symbol: str, period: str, interval: str = "1d") -> list[dict]:
    df = _ticker(symbol).history(period=period, interval=interval)
    if df is None or df.empty or "Close" not in df:
        raise MarketDataError(f"Sin datos históricos para {symbol}")
    return [
        {"date": idx.strftime("%Y-%m-%d"), "close": float(close)}
        for idx, close in df["Close"].dropna().items()
    ]


@_wrap
def get_quote(symbol: str) -> dict:
    symbol = normalize_ticker(symbol)
    info = _ticker(symbol).info or {}
    price = _num(info.get("currentPrice") or info.get("regularMarketPrice"))
    if price is None:
        raise MarketDataError(f"Sin cotización para {symbol}")
    prev = _num(info.get("previousClose"))
    change = round(price - prev, 4) if prev else None
    change_pct = round(change / prev * 100, 4) if change is not None else None
    return {
        "symbol": symbol,
        "name": info.get("shortName"),
        "price": price,
        "change": change,
        "change_pct": change_pct,
        "currency": info.get("currency"),
        "market_cap": info.get("marketCap"),
    }


@_wrap
def get_history(symbol: str, period: str = "1y", interval: str = "1d") -> dict:
    symbol = normalize_ticker(symbol)
    return {"symbol": symbol, "period": period, "points": _points(symbol, period, interval)}


@_wrap
def get_fundamentals(symbol: str) -> dict:
    symbol = normalize_ticker(symbol)
    info = _ticker(symbol).info or {}
    if not info:
        raise MarketDataError(f"Sin fundamentales para {symbol}")
    return {
        "symbol": symbol,
        "name": info.get("shortName"),
        "pe_ratio": _num(info.get("trailingPE")),
        "forward_pe": _num(info.get("forwardPE")),
        "eps": _num(info.get("trailingEps")),
        "dividend_yield": _num(info.get("dividendYield")),  # en %, tal como lo entrega yfinance
        "market_cap": info.get("marketCap"),
        "profit_margin": _num(info.get("profitMargins")),
        "sector": info.get("sector"),
    }


def _news_item(raw: dict) -> dict:
    c = raw.get("content", raw)  # yfinance reciente anida bajo "content"
    return {
        "title": c.get("title"),
        "publisher": (c.get("provider") or {}).get("displayName") or c.get("publisher"),
        "link": (c.get("canonicalUrl") or {}).get("url") or c.get("link"),
        "published": c.get("pubDate") or c.get("providerPublishTime"),
    }


@_wrap
def get_news(symbol: str, limit: int = 5) -> dict:
    symbol = normalize_ticker(symbol)
    raw = _ticker(symbol).news or []
    return {"symbol": symbol, "items": [_news_item(n) for n in raw[: max(limit, 0)]]}


@_wrap
def get_etf_info(symbol: str) -> dict:
    symbol = normalize_ticker(symbol)
    t = _ticker(symbol)
    info = t.info or {}
    holdings = []
    try:
        th = t.funds_data.top_holdings
        holdings = [
            {"symbol": str(sym), "name": row["Name"], "weight": _num(row["Holding Percent"])}
            for sym, row in th.iterrows()
        ]
    except Exception:
        pass  # no es un ETF o yfinance no trae composición: se devuelve sin posiciones
    return {
        "symbol": symbol,
        "name": info.get("shortName"),
        "expense_ratio": _num(info.get("netExpenseRatio") or info.get("annualReportExpenseRatio")),
        "total_assets": info.get("totalAssets"),
        "category": info.get("category"),
        "top_holdings": holdings,
    }


@_wrap
def compare_tickers(symbols: list[str], period: str = "1y") -> dict:
    if not 2 <= len(symbols) <= 5:
        raise MarketDataError("compare_tickers requiere entre 2 y 5 símbolos")
    norm = [normalize_ticker(s) for s in symbols]
    return {
        "period": period,
        "quotes": [get_quote(s) for s in norm],
        "series": {s: _points(s, period) for s in norm},
    }
