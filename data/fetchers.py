import yfinance as yf
import requests
from datetime import datetime, timedelta
import json
import finnhub

import yfinance as yf
yf.set_tz_cache_location("/tmp/yfinance_cache")

import socket
socket.setdefaulttimeout(15)  # 15 second timeout on all network calls

class MarketDataFetcher:
    """Pulls free market data from yfinance."""

    def get_quote(self, ticker):
        t = yf.Ticker(ticker)
        info = t.info
        return {
            "ticker": ticker,
            "price": info.get("currentPrice") or info.get("regularMarketPrice"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "forward_pe": info.get("forwardPE"),
            "dividend_yield": info.get("dividendYield"),
            "beta": info.get("beta"),
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "avg_volume": info.get("averageVolume"),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
        }

    def get_financials(self, ticker):
        t = yf.Ticker(ticker)
        return {
            "income_stmt": t.financials.to_dict() if t.financials is not None else {},
            "balance_sheet": t.balance_sheet.to_dict() if t.balance_sheet is not None else {},
            "cash_flow": t.cashflow.to_dict() if t.cashflow is not None else {},
            "quarterly_income": t.quarterly_financials.to_dict() if t.quarterly_financials is not None else {},
        }

    def get_price_history(self, ticker, period="1y"):
        t = yf.Ticker(ticker)
        hist = t.history(period=period)
        return hist

    def get_key_ratios(self, ticker):
        t = yf.Ticker(ticker)
        info = t.info
        return {
            "gross_margin": info.get("grossMargins"),
            "operating_margin": info.get("operatingMargins"),
            "profit_margin": info.get("profitMargins"),
            "roe": info.get("returnOnEquity"),
            "roa": info.get("returnOnAssets"),
            "debt_to_equity": info.get("debtToEquity"),
            "current_ratio": info.get("currentRatio"),
            "revenue_growth": info.get("revenueGrowth"),
            "earnings_growth": info.get("earningsGrowth"),
            "free_cash_flow": info.get("freeCashflow"),
            "revenue": info.get("totalRevenue"),
            "ebitda": info.get("ebitda"),
        }


class NewsFetcher:
    """Pulls recent news headlines (free sources)."""

    def get_news(self, ticker, num=5):
        """Use yfinance's built-in news feed."""
        t = yf.Ticker(ticker)
        news = t.news[:num] if t.news else []
        return [
            {
                "title": n.get("title", ""),
                "publisher": n.get("publisher", ""),
                "link": n.get("link", ""),
                "published": n.get("providerPublishTime", ""),
            }
            for n in news
        ]


class SECFetcher:
    """Pull SEC filings metadata via EDGAR API."""

    BASE_URL = "https://efts.sec.gov/LATEST/search-index"
    HEADERS = {"User-Agent": "PersonalResearch analyst@example.com"}

    def get_recent_filings(self, ticker, form_types=("10-K", "10-Q", "8-K"), num=5):
        url = f"https://efts.sec.gov/LATEST/search-index?q={ticker}&dateRange=custom&startdt={(datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')}&enddt={datetime.now().strftime('%Y-%m-%d')}&forms={','.join(form_types)}"
        try:
            resp = requests.get(url, headers=self.HEADERS, timeout=10)
            data = resp.json()
            return data.get("hits", {}).get("hits", [])[:num]
        except Exception:
            return []
class EarningsCalendar:
    """Track earnings dates for coverage universe."""

    def get_next_earnings(self, ticker):
        """Get next earnings date for a ticker."""
        try:
            t = yf.Ticker(ticker)
            cal = t.calendar
            if cal is not None:
                if isinstance(cal, dict):
                    dates = cal.get("Earnings Date", [])
                    return str(dates[0]) if dates else None
                elif hasattr(cal, 'iloc') and not cal.empty:
                    return str(cal.iloc[0, 0])
        except Exception:
            pass
        return None

    def get_all_upcoming(self, tickers, days_ahead=30):
        """Get upcoming earnings for all tickers within N days."""
        from pandas import Timestamp
        cutoff = datetime.now() + timedelta(days=days_ahead)
        upcoming = []

        for ticker in tickers:
            try:
                t = yf.Ticker(ticker)
                cal = t.calendar
                if cal is None:
                    continue

                if isinstance(cal, dict):
                    dates = cal.get("Earnings Date", [])
                elif hasattr(cal, 'iloc') and not cal.empty:
                    dates = [cal.iloc[0, 0]]
                else:
                    dates = []

                for d in dates:
                    if d is None:
                        continue
                    if isinstance(d, Timestamp):
                        d = d.to_pydatetime()
                    elif isinstance(d, str):
                        d = datetime.fromisoformat(d.replace("Z", ""))

                    if hasattr(d, 'tzinfo') and d.tzinfo is not None:
                        d = d.replace(tzinfo=None)

                    if datetime.now() <= d <= cutoff:
                        upcoming.append({
                            "ticker": ticker,
                            "date": d.strftime("%Y-%m-%d"),
                            "days_until": (d - datetime.now()).days,
                        })
            except Exception:
                continue

        upcoming.sort(key=lambda x: x["days_until"])
        return upcoming


class FinnhubNewsFetcher:
    """Better news using Finnhub API — returns dated, sourced headlines."""

    def __init__(self):
        from config import FINNHUB_API_KEY
        self.client = finnhub.Client(api_key=FINNHUB_API_KEY)

    def get_news(self, ticker, days_back=2):
        """Get recent company news with dates and sources."""
        from_date = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
        to_date = datetime.now().strftime("%Y-%m-%d")

        try:
            news = self.client.company_news(ticker, _from=from_date, to=to_date)
            results = []
            for n in news[:10]:
                results.append({
                    "title": n.get("headline", ""),
                    "summary": n.get("summary", "")[:200],
                    "source": n.get("source", ""),
                    "url": n.get("url", ""),
                    "date": datetime.fromtimestamp(n.get("datetime", 0)).strftime("%Y-%m-%d %H:%M"),
                    "category": n.get("category", ""),
                })
            return results
        except Exception:
            return []

    def get_market_news(self, category="general"):
        """Get general market news."""
        try:
            news = self.client.general_news(category, min_id=0)
            return [
                {
                    "title": n.get("headline", ""),
                    "source": n.get("source", ""),
                    "date": datetime.fromtimestamp(n.get("datetime", 0)).strftime("%Y-%m-%d %H:%M"),
                    "url": n.get("url", ""),
                }
                for n in news[:10]
            ]
        except Exception:
            return []

class WebNewsFetcher:
    """Use Claude web search for better news coverage."""

    def scan_headlines(self, ticker, company_name):
        """Get recent news via web search — much better than yfinance."""
        import anthropic
        from config import ANTHROPIC_API_KEY, MONITOR_MODEL

        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        response = client.messages.create(
            model=MONITOR_MODEL,
            max_tokens=500,
            messages=[{
                "role": "user",
                "content": f"What are the latest news headlines for {company_name} ({ticker}) from the past 48 hours? List the top 5 most important headlines with one-sentence summaries. If there are earnings results, sales data, or analyst actions, prioritize those."
            }],
            tools=[{"type": "web_search_20250305", "name": "web_search"}],
        )

        parts = []
        for block in response.content:
            if hasattr(block, "text"):
                parts.append(block.text)
        return "\n".join(parts) if parts else "No recent news found."
