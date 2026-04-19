import json
import anthropic
from datetime import datetime
from config import ANTHROPIC_API_KEY, CHAT_MODEL, COVERAGE_UNIVERSE
from agent.memory import KnowledgeStore
from data.fetchers import MarketDataFetcher
from config import ANTHROPIC_API_KEY, TRADING_MODEL, MAX_TRADING_TOKENS, COVERAGE_UNIVERSE

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
STARTING_CAPITAL = 1_000_000


class PortfolioManager:
    def __init__(self, knowledge: KnowledgeStore):
        self.knowledge = knowledge
        self.market = MarketDataFetcher()
        self._init_portfolio()

    def _init_portfolio(self):
        """Initialize portfolio with starting capital if new."""
        if not self.knowledge.get_portfolio_config("initialized"):
            self.knowledge.set_portfolio_config("initialized", "true")
            self.knowledge.set_portfolio_config("cash", str(STARTING_CAPITAL))
            self.knowledge.set_portfolio_config("starting_capital", str(STARTING_CAPITAL))
            self.knowledge.set_portfolio_config("inception_date", datetime.now().strftime("%Y-%m-%d"))

    def get_cash(self):
        return float(self.knowledge.get_portfolio_config("cash", "0"))

    def get_total_value(self):
        holdings = self.knowledge.get_holdings()
        cash = self.get_cash()
        invested = sum(h["market_value"] for h in holdings)
        return cash + invested

    def refresh_prices(self):
        """Update all holdings with current prices."""
        holdings = self.knowledge.get_holdings()
        for h in holdings:
            try:
                quote = self.market.get_quote(h["ticker"])
                price = quote.get("price")
                if price:
                    self.knowledge.upsert_holding(h["ticker"], h["shares"], h["avg_cost"], price)
            except Exception:
                pass
        self.knowledge.update_weights()

    def execute_trade(self, ticker, action, shares, price, rationale):
        """Execute a buy or sell trade."""
        cash = self.get_cash()

        if action == "BUY":
            cost = shares * price
            if cost > cash:
                return False, "Insufficient cash"

            existing = self.knowledge.get_holding(ticker)
            if existing:
                total_shares = existing["shares"] + shares
                avg_cost = ((existing["avg_cost"] * existing["shares"]) + (price * shares)) / total_shares
            else:
                total_shares = shares
                avg_cost = price

            self.knowledge.upsert_holding(ticker, total_shares, avg_cost, price)
            self.knowledge.set_portfolio_config("cash", str(cash - cost))

        elif action == "SELL":
            existing = self.knowledge.get_holding(ticker)
            if not existing or existing["shares"] < shares:
                return False, "Insufficient shares"

            remaining = existing["shares"] - shares
            proceeds = shares * price

            if remaining <= 0:
                self.knowledge.remove_holding(ticker)
            else:
                self.knowledge.upsert_holding(ticker, remaining, existing["avg_cost"], price)

            self.knowledge.set_portfolio_config("cash", str(cash + proceeds))

        self.knowledge.log_trade(ticker, action, shares, price, rationale)
        self.knowledge.update_weights()
        return True, "Trade executed"

    def generate_trade_decisions(self):
        """Ask Claude to analyze portfolio and recommend trades."""
        holdings = self.knowledge.get_holdings()
        cash = self.get_cash()
        total_value = self.get_total_value()
        recent_trades = self.knowledge.get_recent_trades(limit=10)

        # Build context for each holding
# Build rich context for each holding using memory system
        holdings_context = []
        for h in holdings:
            # Get full trading context from memory
            ctx = self.knowledge.build_context(h["ticker"], mode="trading")

            # Add position data on top
            position_line = (
                f"{h['ticker']}: {h['shares']:.0f} shares @ ${h['avg_cost']:.2f} avg → ${h['current_price']:.2f} now "
                f"(P&L: {h['unrealized_pnl_pct']:.1f}%, weight: {h['weight']:.1f}%)"
            )
            holdings_context.append(f"{position_line}\n{ctx}")
        # Get quotes for stocks not in portfolio that have theses
# Get quotes for stocks not in portfolio that have theses
# Get context for stocks not in portfolio that have theses
        opportunities = []
        all_theses = self.knowledge.get_all_theses()
        held_tickers = [h["ticker"] for h in holdings]
        for t in all_theses:
            if t["ticker"] not in held_tickers:
                try:
                    quote = self.market.get_quote(t["ticker"])
                    price = quote.get("price", "N/A")
                    ctx = self.knowledge.build_context(t["ticker"], mode="monitor")
                    opportunities.append(f"{t['ticker']} (${price}):\n{ctx}")
                except Exception:
                    pass
        recent_trades_str = "\n".join([
            f"  {t['created_at'][:10]} {t['action']} {t['shares']:.0f} {t['ticker']} @ ${t['price']:.2f} — {t['rationale'][:100]}"
            for t in recent_trades
        ]) if recent_trades else "  No trades yet."

        prompt = f"""You are a portfolio manager for a Consumer Staples paper portfolio.

PORTFOLIO STATUS:
- Total value: ${total_value:,.2f}
- Cash: ${cash:,.2f} ({(cash/total_value*100):.1f}%)
- Holdings: {len(holdings)}

CURRENT HOLDINGS:
{chr(10).join(holdings_context) if holdings_context else "  No holdings yet — portfolio is 100% cash."}

STOCKS WITH THESES (not currently held):
{chr(10).join(opportunities) if opportunities else "  None."}

RECENT TRADES:
{recent_trades_str}
TODAY'S INTELLIGENCE:
{self._get_today_intelligence()}

LESSONS FROM PAST TRADES:
{self._get_lessons()}

RULES:
- Consumer Staples only
- Max 20  positions
- Max 15% weight per position
- Min 5% cash buffer at all times
- Consider thesis conviction, valuation, and risk management
- You can BUY, SELL, or HOLD
- USE today's intelligence above — if there's a material event or earnings reaction, factor it into your decisions
- If today's intelligence supports a thesis, consider increasing the position
- If today's intelligence challenges a thesis, consider trimming or exiting


Based on your research and theses, recommend trades. For each trade:
1. Action (BUY/SELL)
2. Ticker
3. Number of shares (round to whole numbers)
4. Rationale (2-3 sentences)

If no trades are warranted, say HOLD and explain why.

Respond ONLY in JSON:
{{
  "decisions": [
    {{"action": "BUY", "ticker": "XX", "shares": 100, "rationale": "..."}},
    {{"action": "SELL", "ticker": "YY", "shares": 50, "rationale": "..."}}
  ],
  "market_outlook": "1-2 sentence overall view",
  "hold_rationale": "if no trades, explain why"
}}"""

        tools = [{"type": "web_search_20250305", "name": "web_search"}]

        from config import ADVISOR_ENABLED
        if ADVISOR_ENABLED:
            from config import ADVISOR_MODEL
            tools.append({
                "type": "advisor_20260301",
                "name": "advisor",
                "model": ADVISOR_MODEL,
            })

        response = client.messages.create(
            model=TRADING_MODEL,
            max_tokens=MAX_TRADING_TOKENS,
            tools=tools,
            messages=[{"role": "user", "content": prompt}],
            extra_headers={"anthropic-beta": "advisor-tool-2026-03-01"},
        )
        # Extract text response
        reply_text = ""
        for block in response.content:
            if hasattr(block, "text") and block.text is not None :
                reply_text += block.text

        try:
            decisions = json.loads(reply_text)
            return decisions
        except json.JSONDecodeError:
            # Try to extract JSON from response
            import re
            match = re.search(r'\{.*\}', reply_text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            return {"decisions": [], "market_outlook": "Error parsing response", "hold_rationale": reply_text[:500]}

    def run_trading_session(self):
        """Full trading session: refresh prices, get decisions, execute trades."""
        # 1. Refresh prices
        self.refresh_prices()

        # 2. Get AI trade decisions
        decisions = self.generate_trade_decisions()

        # 3. Execute trades
        executed = []
        for d in decisions.get("decisions", []):
            ticker = d.get("ticker", "").upper()
            action = d.get("action", "").upper()
            shares = d.get("shares", 0)
            rationale = d.get("rationale", "")

            if ticker not in COVERAGE_UNIVERSE:
                continue
            if action not in ("BUY", "SELL") or shares <= 0:
                continue

            try:
                quote = self.market.get_quote(ticker)
                price = quote.get("price")
                if not price:
                    continue

                success, msg = self.execute_trade(ticker, action, shares, price, rationale)
                if success:
                    executed.append({
                        "action": action,
                        "ticker": ticker,
                        "shares": shares,
                        "price": price,
                        "rationale": rationale,
                    })
            except Exception:
                pass

        # 4. Take daily snapshot
        self._take_snapshot()

        return {
            "executed": executed,
            "market_outlook": decisions.get("market_outlook", ""),
            "hold_rationale": decisions.get("hold_rationale", ""),
        }

    def _take_snapshot(self):
        """Save daily portfolio snapshot."""
        holdings = self.knowledge.get_holdings()
        cash = self.get_cash()
        invested = sum(h["market_value"] for h in holdings)
        total_value = cash + invested
        starting = float(self.knowledge.get_portfolio_config("starting_capital", str(STARTING_CAPITAL)))
        total_pnl = total_value - starting
        total_pnl_pct = ((total_value / starting) - 1) * 100

        # Daily P&L from last snapshot
        snapshots = self.knowledge.get_snapshots(days=1)
        if snapshots:
            last = snapshots[0]
            daily_pnl = total_value - last["total_value"]
            daily_pnl_pct = (daily_pnl / last["total_value"]) * 100
        else:
            daily_pnl = 0
            daily_pnl_pct = 0

        holdings_json = json.dumps([{
            "ticker": h["ticker"],
            "shares": h["shares"],
            "weight": h["weight"],
            "pnl_pct": h["unrealized_pnl_pct"],
        } for h in holdings])

        self.knowledge.save_snapshot(
            date=datetime.now().strftime("%Y-%m-%d"),
            total_value=total_value,
            cash=cash,
            invested=invested,
            daily_pnl=daily_pnl,
            daily_pnl_pct=daily_pnl_pct,
            total_pnl=total_pnl,
            total_pnl_pct=total_pnl_pct,
            num_holdings=len(holdings),
            holdings_json=holdings_json,
        )

    def get_portfolio_summary(self):
        """Generate a text summary of the portfolio."""
        holdings = self.knowledge.get_holdings()
        cash = self.get_cash()
        total_value = self.get_total_value()
        starting = float(self.knowledge.get_portfolio_config("starting_capital", str(STARTING_CAPITAL)))
        total_pnl = total_value - starting
        total_pnl_pct = ((total_value / starting) - 1) * 100
        inception = self.knowledge.get_portfolio_config("inception_date", "N/A")

        lines = [
            f"📊 PORTFOLIO SUMMARY",
            f"Inception: {inception}",
            f"Total Value: ${total_value:,.2f}",
            f"Cash: ${cash:,.2f} ({(cash/total_value*100):.1f}%)",
            f"Total P&L: ${total_pnl:,.2f} ({total_pnl_pct:+.2f}%)",
            f"Holdings: {len(holdings)}",
            "",
        ]

        if holdings:
            lines.append("POSITIONS:")
            for h in holdings:
                icon = "🟢" if h["unrealized_pnl_pct"] >= 0 else "🔴"
                lines.append(
                    f"{icon} {h['ticker']}: {h['shares']:.0f} sh @ ${h['avg_cost']:.2f} → ${h['current_price']:.2f} "
                    f"({h['unrealized_pnl_pct']:+.1f}%) | {h['weight']:.1f}%"
                )

        recent = self.knowledge.get_recent_trades(limit=5)
        if recent:
            lines.append("")
            lines.append("RECENT TRADES:")
            for t in recent:
                icon = "🟢" if t["action"] == "BUY" else "🔴"
                lines.append(f"{icon} {t['created_at'][:10]} {t['action']} {t['shares']:.0f} {t['ticker']} @ ${t['price']:.2f}")
                lines.append(f"   {t['rationale'][:120]}")

        return "\n".join(lines)
    def _get_today_intelligence(self):
        """Get today's alerts, earnings reactions, and material events."""
        today = datetime.now().strftime("%Y-%m-%d")
        notes = self.knowledge.conn.execute("""
            SELECT ticker, topic, content FROM research_notes
            WHERE date = ? AND topic IN ('alert', 'earnings_reaction', 'material_event', 'thesis_review')
            AND importance IN ('high', 'medium')
            ORDER BY CASE importance WHEN 'high' THEN 1 ELSE 2 END, created_at DESC
            LIMIT 10
        """, (today,)).fetchall()

        if not notes:
            return "No significant events today."

        parts = []
        for n in notes:
            parts.append(f"- [{n['ticker']}] {n['topic']}: {n['content'][:200]}")
        return "\n".join(parts)

    def _get_lessons(self):
        """Get lessons from bad past trades."""
        lessons = self.knowledge.get_lessons_learned(limit=5)
        if not lessons:
            return "No trade reviews yet."
        parts = []
        for l in lessons:
            parts.append(f"- {l['action']} {l['ticker']} was {l['verdict']} ({l['pnl_pct']:+.1f}%): {l['lesson']}")
        return "\n".join(parts)

    def calculate_trade_score(self):
        """Calculate whether trading is warranted based on events and conditions."""
        score = 0
        reasons = []
        triggered_tickers = []
        today = datetime.now().strftime("%Y-%m-%d")

        # 1. Thesis changes today
        thesis_changes = self.knowledge.conn.execute("""
            SELECT content FROM research_notes
            WHERE topic = 'thesis_review' AND date = ?
            AND (content LIKE '%UPDATED%' OR content LIKE '%changed%' OR content LIKE '%decrease%conviction%')
        """, (today,)).fetchall()
        if thesis_changes:
            score += 30
            reasons.append(f"thesis changed ({len(thesis_changes)} stocks)")

        # 2. High severity alerts today
        high_alerts = self.knowledge.conn.execute("""
            SELECT ticker, content FROM research_notes
            WHERE topic = 'alert' AND date = ? AND importance = 'high'
        """, (today,)).fetchall()
        if high_alerts:
            score += 25
            reasons.append(f"high severity alerts ({len(high_alerts)})")
            for a in high_alerts:
                triggered_tickers.append(a["ticker"])

        # 3. Earnings reactions today
        earnings = self.knowledge.conn.execute("""
            SELECT ticker FROM research_notes
            WHERE topic = 'earnings_reaction' AND date = ?
        """, (today,)).fetchall()
        if earnings:
            score += 25
            reasons.append(f"earnings reported ({len(earnings)} stocks)")
            for e in earnings:
                triggered_tickers.append(e["ticker"])

        # 4. Price hit target or stop loss
        holdings = self.knowledge.get_holdings()
        for h in holdings:
            thesis = self.knowledge.get_thesis(h["ticker"])
            if thesis:
                price = h.get("current_price", 0)
                if thesis.get("target_price") and price >= thesis["target_price"]:
                    score += 20
                    reasons.append(f"{h['ticker']} hit target ${thesis['target_price']:.0f}")
                    triggered_tickers.append(h["ticker"])
                if thesis.get("stop_loss") and price <= thesis["stop_loss"]:
                    score += 20
                    reasons.append(f"{h['ticker']} hit stop ${thesis['stop_loss']:.0f}")
                    triggered_tickers.append(h["ticker"])

        # 5. Large price moves in portfolio (5%+)
        for h in holdings:
            if abs(h.get("unrealized_pnl_pct", 0)) > 10:
                try:
                    import yfinance as yf
                    t = yf.Ticker(h["ticker"])
                    hist = t.history(period="2d")
                    if len(hist) >= 2:
                        daily_move = ((hist["Close"].iloc[-1] / hist["Close"].iloc[-2]) - 1) * 100
                        if abs(daily_move) > 5:
                            score += 15
                            reasons.append(f"{h['ticker']} moved {daily_move:+.1f}% today")
                            triggered_tickers.append(h["ticker"])
                except Exception:
                    pass

        # 6. Stale portfolio — haven't traded in 2+ weeks
        last_trade = self.knowledge.conn.execute(
            "SELECT created_at FROM trades ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if last_trade:
            from datetime import timedelta
            last_date = datetime.fromisoformat(last_trade["created_at"])
            days_since = (datetime.now() - last_date).days
            if days_since >= 14:
                score += 10
                reasons.append(f"no trades in {days_since} days")
        else:
            score += 10
            reasons.append("no trade history")

        # 7. Cash outside target range
        cash = self.get_cash()
        total = self.get_total_value()
        cash_pct = (cash / total * 100) if total > 0 else 100
        if cash_pct > 25 or cash_pct < 5:
            score += 10
            reasons.append(f"cash at {cash_pct:.1f}% (target 10-20%)")

        return {
            "score": min(score, 100),
            "reasons": reasons,
            "triggered_tickers": list(set(triggered_tickers)),
            "should_trade": score >= 50,
            "full_session": score >= 75,
        }
