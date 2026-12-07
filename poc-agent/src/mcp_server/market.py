"""Funciones de mercado sobre yfinance. Devuelven modelos Pydantic."""

import functools
import math
import re

import yfinance

from src.mcp_server.schemas import (
    Comparison,
    EtfInfo,
    Fundamentals,
    History,
    HistoryPoint,
    Holding,
    News,
    NewsItem,
    Quote,
)

_TICKER_RE = re.compile(r"^[A-Z][A-Z0-9.\-]{0,9}$")
_PERIODS = ("1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max")
_INTERVALS = ("1d", "1wk", "1mo")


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
    return s.replace(".", "-")  # Yahoo usa BRK-B, no BRK.B


def _check_choice(name: str, value: str, allowed: tuple[str, ...]) -> None:
    if value not in allowed:
        raise MarketDataError(f"{name} no soportado: {value!r}. Valores soportados: {', '.join(allowed)}")


def _points(symbol: str, period: str, interval: str = "1d") -> list[HistoryPoint]:
    df = _ticker(symbol).history(period=period, interval=interval)
    if df is None or df.empty or "Close" not in df:
        raise MarketDataError(f"Sin datos históricos para {symbol}")
    return [
        HistoryPoint(date=idx.strftime("%Y-%m-%d"), close=float(close))
        for idx, close in df["Close"].dropna().items()
    ]


@_wrap
def get_quote(symbol: str) -> Quote:
    symbol = normalize_ticker(symbol)
    info = _ticker(symbol).info or {}
    price = _num(info.get("currentPrice") or info.get("regularMarketPrice"))
    if price is None:
        raise MarketDataError(f"Sin cotización para {symbol}")
    prev = _num(info.get("previousClose"))
    change = round(price - prev, 4) if prev else None
    change_pct = round(change / prev * 100, 4) if change is not None else None
    return Quote(
        symbol=symbol,
        name=info.get("shortName"),
        price=price,
        change=change,
        change_pct=change_pct,
        currency=info.get("currency"),
        market_cap=info.get("marketCap"),
    )


@_wrap
def get_history(symbol: str, period: str = "1y", interval: str = "1d") -> History:
    symbol = normalize_ticker(symbol)
    _check_choice("period", period, _PERIODS)
    _check_choice("interval", interval, _INTERVALS)
    return History(symbol=symbol, period=period, points=_points(symbol, period, interval))


@_wrap
def get_fundamentals(symbol: str) -> Fundamentals:
    symbol = normalize_ticker(symbol)
    info = _ticker(symbol).info or {}
    result = Fundamentals(
        symbol=symbol,
        name=info.get("shortName"),
        pe_ratio=_num(info.get("trailingPE")),
        forward_pe=_num(info.get("forwardPE")),
        eps=_num(info.get("trailingEps")),
        dividend_yield=_num(info.get("dividendYield")),
        market_cap=info.get("marketCap"),
        profit_margin=_num(info.get("profitMargins")),
        sector=info.get("sector"),
    )
    if all(v is None for k, v in result if k != "symbol"):
        raise MarketDataError(f"Sin fundamentales para {symbol}")
    return result


def _news_item(raw: dict) -> NewsItem:
    c = raw.get("content", raw)  # yfinance reciente anida bajo "content"
    return NewsItem(
        title=c.get("title"),
        publisher=(c.get("provider") or {}).get("displayName") or c.get("publisher"),
        link=(c.get("canonicalUrl") or {}).get("url") or c.get("link"),
        published=c.get("pubDate") or c.get("providerPublishTime"),
    )


@_wrap
def get_news(symbol: str, limit: int = 5) -> News:
    symbol = normalize_ticker(symbol)
    raw = _ticker(symbol).news or []
    return News(symbol=symbol, items=[_news_item(n) for n in raw[: max(limit, 0)]])


@_wrap
def get_etf_info(symbol: str) -> EtfInfo:
    symbol = normalize_ticker(symbol)
    t = _ticker(symbol)
    info = t.info or {}
    quote_type = info.get("quoteType")
    if quote_type == "EQUITY":
        raise MarketDataError(f"{symbol} es una acción. La ficha de ETF solo está disponible para fondos cotizados.")
    if quote_type != "ETF":
        raise MarketDataError(f"No se pudo confirmar que {symbol} sea un ETF (tipo: {quote_type or 'desconocido'}).")
    holdings = []
    try:
        th = t.funds_data.top_holdings
        holdings = [
            Holding(symbol=str(sym), name=row["Name"], weight=_num(row["Holding Percent"]))
            for sym, row in th.iterrows()
        ]
    except Exception:
        pass  # La composición puede faltar incluso cuando hay comisión o activos.
    expense_ratio = _num(info.get("netExpenseRatio"))
    if expense_ratio is None:
        expense_ratio = _num(info.get("annualReportExpenseRatio"))
    result = EtfInfo(
        symbol=symbol,
        name=info.get("shortName"),
        expense_ratio=expense_ratio,
        total_assets=info.get("totalAssets"),
        category=info.get("category"),
        top_holdings=holdings,
    )
    if result.expense_ratio is None and result.total_assets is None and not result.category and not holdings:
        raise MarketDataError(f"Sin datos de ETF para {symbol}")
    return result


@_wrap
def compare_tickers(symbols: list[str], period: str = "1y") -> Comparison:
    _check_choice("period", period, _PERIODS)
    norm = list(dict.fromkeys(normalize_ticker(s) for s in symbols))  # sin duplicados, en orden
    if not 2 <= len(norm) <= 5:
        raise MarketDataError("compare_tickers requiere entre 2 y 5 símbolos distintos")
    return Comparison(
        period=period,
        quotes=[get_quote(s) for s in norm],
        series={s: _points(s, period) for s in norm},
    )
