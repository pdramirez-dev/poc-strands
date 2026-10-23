"""Modelos Pydantic de los resultados de las herramientas de mercado."""

from pydantic import BaseModel


class Quote(BaseModel):
    symbol: str
    name: str | None = None
    price: float
    change: float | None = None
    change_pct: float | None = None
    currency: str | None = None
    market_cap: int | None = None


class HistoryPoint(BaseModel):
    date: str
    close: float


class History(BaseModel):
    symbol: str
    period: str
    points: list[HistoryPoint]


class Fundamentals(BaseModel):
    symbol: str
    name: str | None = None
    pe_ratio: float | None = None
    forward_pe: float | None = None
    eps: float | None = None
    dividend_yield: float | None = None  # en %, tal como lo entrega yfinance
    market_cap: int | None = None
    profit_margin: float | None = None
    sector: str | None = None


class NewsItem(BaseModel):
    title: str | None = None
    publisher: str | None = None
    link: str | None = None
    published: str | int | None = None


class News(BaseModel):
    symbol: str
    items: list[NewsItem]


class Holding(BaseModel):
    symbol: str
    name: str | None = None
    weight: float | None = None


class EtfInfo(BaseModel):
    symbol: str
    name: str | None = None
    expense_ratio: float | None = None
    total_assets: int | None = None
    category: str | None = None
    top_holdings: list[Holding]


class Comparison(BaseModel):
    period: str
    quotes: list[Quote]
    series: dict[str, list[HistoryPoint]]
