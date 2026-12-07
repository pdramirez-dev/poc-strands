import pandas as pd
import pytest

from src.mcp_server import market
from src.mcp_server.market import MarketDataError


class FakeFunds:
    top_holdings = pd.DataFrame(
        {"Name": ["NVIDIA Corp", "Apple Inc"], "Holding Percent": [0.08, 0.07]},
        index=pd.Index(["NVDA", "AAPL"], name="Symbol"),
    )


class FakeTicker:
    def __init__(self, symbol, closes=(100.0, 110.0), info=None, news=None, empty=False, funds=True):
        self.symbol = symbol
        self._closes = closes
        self._empty = empty
        self.info = info if info is not None else {
            "shortName": f"{symbol} Inc.",
            "currentPrice": 110.0,
            "previousClose": 100.0,
            "currency": "USD",
            "marketCap": 1_000_000,
            "trailingPE": 20.0,
            "forwardPE": 18.0,
            "trailingEps": 5.5,
            "dividendYield": 0.5,
            "profitMargins": 0.25,
            "sector": "Technology",
            "netExpenseRatio": 0.09,
            "totalAssets": 5_000_000,
            "category": "Large Blend",
        }
        self.news = news if news is not None else []
        if funds:
            self.funds_data = FakeFunds()

    def history(self, period="1y", interval="1d"):
        if self._empty:
            return pd.DataFrame()
        idx = pd.date_range("2026-10-01", periods=len(self._closes), freq="D", tz="America/New_York")
        return pd.DataFrame({"Close": list(self._closes)}, index=idx)


@pytest.fixture
def fake(monkeypatch):
    def install(**kw):
        monkeypatch.setattr(market, "_ticker", lambda s: FakeTicker(s, **kw))
    return install


def test_normalize_ticker_cleans_case_and_spaces():
    assert market.normalize_ticker(" aapl ") == "AAPL"
    assert market.normalize_ticker("brk-b") == "BRK-B"


@pytest.mark.parametrize("bad", ["../x", "", "   ", "A" * 11, "AA PL", "1ABC"])
def test_normalize_ticker_rejects_garbage(bad):
    with pytest.raises(MarketDataError):
        market.normalize_ticker(bad)


def test_get_quote_shape_and_change_pct(fake):
    fake()
    q = market.get_quote(" aapl").model_dump()
    assert q == {
        "symbol": "AAPL",
        "name": "AAPL Inc.",
        "price": 110.0,
        "change": 10.0,
        "change_pct": 10.0,
        "currency": "USD",
        "market_cap": 1_000_000,
    }


def test_get_quote_without_price_raises(fake):
    fake(info={"shortName": "X"})
    with pytest.raises(MarketDataError):
        market.get_quote("ZZZZ")


def test_get_history_points_are_dates_and_floats(fake):
    fake(closes=(1.0, 2.5))
    h = market.get_history("AAPL", period="5d").model_dump()
    assert h["symbol"] == "AAPL" and h["period"] == "5d"
    assert h["points"] == [
        {"date": "2026-10-01", "close": 1.0},
        {"date": "2026-10-02", "close": 2.5},
    ]


def test_get_history_empty_raises(fake):
    fake(empty=True)
    with pytest.raises(MarketDataError):
        market.get_history("ZZZZ")


def test_get_fundamentals_fields(fake):
    fake()
    f = market.get_fundamentals("AAPL").model_dump()
    assert f["pe_ratio"] == 20.0 and f["forward_pe"] == 18.0
    assert f["eps"] == 5.5 and f["sector"] == "Technology"
    assert f["profit_margin"] == 0.25 and f["market_cap"] == 1_000_000


def test_get_news_respects_limit_and_nested_shape(fake):
    items = [
        {"content": {"title": f"t{i}", "provider": {"displayName": "P"},
                     "canonicalUrl": {"url": f"http://x/{i}"}, "pubDate": "2026-10-01T00:00:00Z"}}
        for i in range(8)
    ]
    fake(news=items)
    n = market.get_news("AAPL", limit=3).model_dump()
    assert len(n["items"]) == 3
    assert n["items"][0] == {"title": "t0", "publisher": "P", "link": "http://x/0",
                             "published": "2026-10-01T00:00:00Z"}


def test_get_news_empty_is_not_an_error(fake):
    fake(news=[])
    assert market.get_news("AAPL").model_dump() == {"symbol": "AAPL", "items": []}


def test_get_etf_info_top_holdings(fake):
    fake(info={"quoteType": "ETF", "netExpenseRatio": 0.09, "totalAssets": 5_000_000, "category": "Large Blend"})
    e = market.get_etf_info("SPY").model_dump()
    assert e["expense_ratio"] == 0.09 and e["total_assets"] == 5_000_000
    assert e["category"] == "Large Blend"
    assert e["top_holdings"][0] == {"symbol": "NVDA", "name": "NVIDIA Corp", "weight": 0.08}


@pytest.mark.parametrize("symbols", [["AAPL"], ["A", "B", "C", "D", "E", "F"]])
def test_compare_tickers_requires_2_to_5(symbols, fake):
    fake()
    with pytest.raises(MarketDataError):
        market.compare_tickers(symbols)


def test_compare_tickers_builds_series(fake):
    fake()
    c = market.compare_tickers(["aapl", "msft"], period="6mo").model_dump()
    assert c["period"] == "6mo"
    assert [q["symbol"] for q in c["quotes"]] == ["AAPL", "MSFT"]
    assert set(c["series"]) == {"AAPL", "MSFT"}
    assert c["series"]["AAPL"][0]["close"] == 100.0


def test_yfinance_exception_is_wrapped(monkeypatch):
    def boom(_):
        raise RuntimeError("429 Too Many Requests")
    monkeypatch.setattr(market, "_ticker", boom)
    with pytest.raises(MarketDataError, match="429"):
        market.get_quote("AAPL")


def test_results_are_pydantic_models(fake):
    from pydantic import BaseModel
    fake()
    assert isinstance(market.get_quote("AAPL"), BaseModel)
    assert isinstance(market.get_history("AAPL"), BaseModel)
    assert isinstance(market.compare_tickers(["A", "B"]), BaseModel)


def test_normalize_ticker_converts_dot_class_shares_to_yahoo_dash():
    assert market.normalize_ticker("brk.b") == "BRK-B"


def test_get_etf_info_without_any_data_raises(fake):
    fake(info={"quoteType": "NONE"}, funds=False)
    with pytest.raises(MarketDataError, match="ZZZZ"):
        market.get_etf_info("ZZZZ")


def test_get_etf_info_rejects_equity_even_with_fund_metadata(fake):
    fake(info={"quoteType": "EQUITY", "shortName": "Apple", "totalAssets": 100})
    with pytest.raises(MarketDataError, match="AAPL es una acción"):
        market.get_etf_info("AAPL")


def test_name_alone_is_not_etf_data(fake):
    fake(info={"shortName": "Un fondo", "quoteType": "ETF"}, funds=False)
    with pytest.raises(MarketDataError, match="Sin datos de ETF para SPY"):
        market.get_etf_info("SPY")


def test_holdings_without_instrument_type_cannot_identify_an_etf(fake):
    fake(info={"shortName": "Un fondo", "totalAssets": 100})
    with pytest.raises(MarketDataError, match="No se pudo confirmar"):
        market.get_etf_info("TEST")


def test_zero_expense_is_valid_partial_etf_data(fake):
    fake(info={"quoteType": "ETF", "netExpenseRatio": 0, "annualReportExpenseRatio": 1}, funds=False)
    assert market.get_etf_info("SPY").expense_ratio == 0


def test_get_fundamentals_with_only_empty_fields_raises(fake):
    fake(info={"quoteType": "NONE"})
    with pytest.raises(MarketDataError, match="ZZZZ"):
        market.get_fundamentals("ZZZZ")


@pytest.mark.parametrize("kwargs", [{"interval": "1h"}, {"interval": "5m"}, {"period": "50y"}, {"period": "../x"}])
def test_get_history_rejects_unsupported_period_or_interval(kwargs, fake):
    fake()
    with pytest.raises(MarketDataError, match="soportad"):
        market.get_history("AAPL", **kwargs)


def test_get_history_accepts_documented_values(fake):
    fake()
    for period in ("1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "ytd", "max"):
        for interval in ("1d", "1wk", "1mo"):
            assert market.get_history("AAPL", period=period, interval=interval).period == period


def test_compare_tickers_rejects_unsupported_period(fake):
    fake()
    with pytest.raises(MarketDataError, match="soportad"):
        market.compare_tickers(["AAPL", "MSFT"], period="50y")


def test_compare_tickers_dedupes_symbols(fake):
    fake()
    with pytest.raises(MarketDataError):
        market.compare_tickers(["AAPL", "aapl"])
