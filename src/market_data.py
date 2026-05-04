import logging
import yfinance as yf
from config.settings import MACRO_TICKERS, BING_SEARCH_API_KEY
from src.llm_client import search_web

log = logging.getLogger(__name__)


def get_fx_quote(pair: str = "USDCAD=X") -> dict:
    """Get current FX spot rate, daily change, and 52-week range."""
    try:
        ticker = yf.Ticker(pair)
        info = ticker.info
        hist = ticker.history(period="2d")

        current = hist["Close"].iloc[-1] if len(hist) > 0 else None
        prev = hist["Close"].iloc[-2] if len(hist) > 1 else None
        daily_change = ((current - prev) / prev * 100) if current and prev else None

        fast_info = ticker.fast_info
        low_52w = fast_info.get("fiftyTwoWeekLow")
        high_52w = fast_info.get("fiftyTwoWeekHigh")

        return {
            "pair": pair.replace("=X", ""),
            "spot": round(current, 5) if current else None,
            "daily_change_pct": round(daily_change, 3) if daily_change else None,
            "prev_close": round(prev, 5) if prev else None,
            "52w_low": low_52w,
            "52w_high": high_52w,
        }
    except Exception as e:
        log.error(f"Failed to fetch FX quote for {pair}: {e}")
        return {"pair": pair.replace("=X", ""), "error": str(e)}


def get_macro_snapshot() -> dict:
    """Get a snapshot of key macro indicators."""
    snapshot = {}
    for name, symbol in MACRO_TICKERS.items():
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="2d")
            if len(hist) == 0:
                snapshot[name] = {"symbol": symbol, "error": "no data"}
                continue

            current = hist["Close"].iloc[-1]
            prev = hist["Close"].iloc[-2] if len(hist) > 1 else None
            change_pct = ((current - prev) / prev * 100) if prev else None

            snapshot[name] = {
                "symbol": symbol,
                "value": round(current, 4),
                "daily_change_pct": round(change_pct, 3) if change_pct else None,
            }
        except Exception as e:
            log.error(f"Failed to fetch {name} ({symbol}): {e}")
            snapshot[name] = {"symbol": symbol, "error": str(e)}

    return snapshot


def get_fx_history(pair: str = "USDCAD=X", period: str = "1mo") -> list[dict]:
    """Get price history for an FX pair."""
    try:
        ticker = yf.Ticker(pair)
        hist = ticker.history(period=period)
        records = []
        for date, row in hist.iterrows():
            records.append({
                "date": date.strftime("%Y-%m-%d"),
                "open": round(row["Open"], 5),
                "high": round(row["High"], 5),
                "low": round(row["Low"], 5),
                "close": round(row["Close"], 5),
            })
        return records
    except Exception as e:
        log.error(f"Failed to fetch FX history for {pair}: {e}")
        return []


def get_fx_news(query: str = "USDCAD Bank of Canada Federal Reserve") -> list[dict]:
    """Search for FX-related news via Bing."""
    return search_web(query, count=10)
