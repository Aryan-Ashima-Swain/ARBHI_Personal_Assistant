"""Stock market quote tool using yfinance."""

from __future__ import annotations

import logging
import yfinance as yf

logger = logging.getLogger("arbhi.tools.stocks")

TICKER_MAP: dict[str, str] = {
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "INFOSYS": "INFY.NS",
    "HDFC": "HDFCBANK.NS",
    "TATA": "TATAMOTORS.NS",
    "APPLE": "AAPL",
    "GOOGLE": "GOOGL",
    "ALPHABET": "GOOGL",
    "MICROSOFT": "MSFT",
    "TESLA": "TSLA",
    "NVIDIA": "NVDA",
    "AMAZON": "AMZN",
    "META": "META",
}


def get_stock_price(symbol_or_company: str) -> str:
    """Fetch the latest stock price and daily change for a ticker symbol or company name.

    Args:
        symbol_or_company: Stock ticker (e.g. 'AAPL', 'RELIANCE.NS') or company name (e.g. 'Apple', 'NVIDIA').
    """
    raw = symbol_or_company.strip().upper()
    if not raw:
        return "Please provide a stock ticker symbol or company name."

    ticker_symbol = TICKER_MAP.get(raw, raw)
    if (
        not ticker_symbol.endswith(".NS")
        and not ticker_symbol.endswith(".BO")
        and "." not in ticker_symbol
        and len(ticker_symbol) > 5
    ):
        ticker_symbol = f"{ticker_symbol}.NS"

    try:
        ticker = yf.Ticker(ticker_symbol)
        fast_info = ticker.fast_info
        last_price = fast_info.get("lastPrice")
        prev_close = fast_info.get("previousClose")
        currency = fast_info.get("currency", "USD")

        if last_price is None:
            info = ticker.info
            last_price = info.get("currentPrice") or info.get("regularMarketPrice")
            prev_close = info.get("previousClose")
            currency = info.get("currency", "USD")

        if last_price is None:
            return f"Could not retrieve live price for '{symbol_or_company}' ({ticker_symbol})."

        change = (last_price - prev_close) if prev_close else 0.0
        change_pct = (change / prev_close * 100.0) if prev_close else 0.0
        sign = "+" if change >= 0 else "-"
        prev_str = f"{prev_close:.2f} {currency}" if prev_close else "N/A"
        return (
            f"{ticker_symbol}: {last_price:.2f} {currency} "
            f"({sign}{abs(change):.2f}, {change_pct:+.2f}% vs previous close {prev_str})."
        )
    except Exception as exc:
        logger.warning("Stock lookup failed for %r: %s", ticker_symbol, exc)
        return f"Failed to fetch stock data for '{ticker_symbol}': {exc}"
