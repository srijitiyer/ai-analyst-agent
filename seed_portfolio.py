import sys
sys.path.insert(0, ".")
import yfinance as yf
from agent.memory import KnowledgeStore
from agent.portfolio_manager import PortfolioManager

knowledge = KnowledgeStore()
pm = PortfolioManager(knowledge)

STARTING_CAPITAL = 1_000_000
CASH_RESERVE = 0.10
INVESTABLE = STARTING_CAPITAL * (1 - CASH_RESERVE)

# Top 15 by market cap + conviction
initial_holdings = [
    "WMT", "COST", "PG", "KO", "PEP",
    "PM", "MDLZ", "CL", "MKC", "CHD",
    "STZ", "MNST", "DG", "GIS", "KDP",
]

print("Fetching market caps...")
market_caps = {}
prices = {}
for ticker in initial_holdings:
    try:
        t = yf.Ticker(ticker)
        info = t.info
        mc = info.get("marketCap", 0)
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        market_caps[ticker] = mc
        prices[ticker] = price
        print(f"  {ticker:6} ${mc/1e9:>8.1f}B  @ ${price:.2f}")
    except Exception as e:
        print(f"  {ticker:6} Error - {e}")
        market_caps[ticker] = 1e9
        prices[ticker] = None

total_mc = sum(market_caps.values())

print(f"\nInvestable: ${INVESTABLE:,.0f}")
print(f"\n{'Ticker':6} {'Weight':>7} {'Shares':>7} {'Price':>8} {'Allocation':>12}")
print(f"{'='*50}")

for ticker in initial_holdings:
    try:
        price = prices[ticker]
        if not price:
            continue
        weight = market_caps[ticker] / total_mc
        allocation = INVESTABLE * weight
        shares = int(allocation / price)
        if shares <= 0:
            shares = 1
        actual_cost = shares * price
        success, msg = pm.execute_trade(ticker, "BUY", shares, price,
            f"Initial portfolio: {weight*100:.1f}% target weight, market-cap weighted")
        if success:
            print(f"  {ticker:6} {weight*100:>6.1f}% {shares:>7} ${price:>7.2f} ${actual_cost:>11,.0f}")
        else:
            print(f"  {ticker:6} FAILED: {msg}")
    except Exception as e:
        print(f"  {ticker:6} Error - {e}")

cash = pm.get_cash()
total = pm.get_total_value()
holdings = knowledge.get_holdings()
print(f"\n{'='*50}")
print(f"Portfolio: {len(holdings)} positions")
print(f"Invested:  ${total - cash:>12,.0f}")
print(f"Cash:      ${cash:>12,.0f} ({cash/total*100:.1f}%)")
print(f"Total:     ${total:>12,.0f}")

knowledge.close()
