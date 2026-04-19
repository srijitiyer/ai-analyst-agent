import anthropic
import json
from datetime import datetime
from config import ANTHROPIC_API_KEY, RESEARCH_MODEL, MONITOR_MODEL, MAX_RESEARCH_TOKENS, MAX_EXTRACT_TOKENS
from agent.memory import KnowledgeStore
from data.fetchers import MarketDataFetcher, NewsFetcher

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


RESEARCH_SYSTEM_PROMPT = """You are a senior fundamental equity analyst covering
Consumer Staples. You have deep expertise in:
- Revenue and margin analysis for CPG companies
- Brand portfolio valuation
- Distribution channel dynamics (retail, e-commerce, DTC)
- Commodity input cost analysis
- Consumer behavior trends
- DCF modeling, comps analysis, and sum-of-parts valuation

Your analysis style:
- Lead with the most important insight
- Be specific with numbers (margins, growth rates, multiples)
- Flag risks and catalysts with timeframes
- Compare against peers when relevant
- Think like a portfolio manager — what would change your mind?
- Always reflect on your prior research — what changed, what you got right/wrong

When given financial data, build your analysis on the actual numbers, not generalities.
Always state your conviction level: HIGH / MEDIUM / LOW.

You have access to an advisor tool — a more powerful AI model. Use it when you need:
- Complex valuation reasoning (DCF assumptions, WACC estimation)
- Challenging your own thesis — ask the advisor to argue the opposite side
- High-stakes conviction calls — when changing from bull to bear or vice versa
- Peer comparison nuance — when the relative value argument is close
Do NOT use the advisor for simple data lookups or formatting.
IMPORTANT: Do NOT use markdown tables. Present all comparisons and data as bullet points or inline text



"""

class ResearchEngine:
    def __init__(self, knowledge: KnowledgeStore):
        self.knowledge = knowledge
        self.market = MarketDataFetcher()
        self.news = NewsFetcher()

    def research_company(self, ticker, company_name):
        """Run a deep research session on a single company."""
        # 1. Gather data
        quote = self.market.get_quote(ticker)
        ratios = self.market.get_key_ratios(ticker)
        financials = self.market.get_financials(ticker)
        news = self.news.get_news(ticker)
        prior_context = self.knowledge.build_context(ticker)

        # 2. Get previous research for continuity
        previous_notes = self.knowledge.get_recent_notes(ticker, days=30)
        last_research = ""
        for note in previous_notes:
            if note["topic"] == "full_research":
                last_research = note["content"][:2000]
                break

        # Get alerts and thesis reviews since last research
        recent_alerts = [n for n in previous_notes if n["topic"] in ("alert", "thesis_review")]
        alerts_context = ""
        if recent_alerts:
            alerts_context = "\n## Events Since Last Research\n"
            for a in recent_alerts[:5]:
                alerts_context += f"- [{a['date']}] {a['content'][:200]}\n"

        # 3. Build the research prompt
        data_block = json.dumps({
            "quote": quote,
            "key_ratios": ratios,
            "recent_news": news,
        }, indent=2, default=str)

        income = financials.get("income_stmt", {})
        if income:
            latest_year = list(income.keys())[0]
            income_latest = {str(k): str(v.get(latest_year, "N/A")) for k, v in income.items()}
        else:
            income_latest = {}

        continuity_section = ""
        if last_research:
            continuity_section = f"""
## Your Previous Research (review this carefully)
{last_research}
{alerts_context}

IMPORTANT: Start your analysis by reflecting on your previous research:
- What has changed since your last analysis?
- Were your predictions/expectations correct?
- What did you miss or get wrong?
- How should your conviction change based on new information?
"""

        prompt = f"""Conduct a thorough fundamental research update for {company_name} ({ticker}).

## Current Market Data
{data_block}

## Latest Annual Income Statement
{json.dumps(income_latest, indent=2, default=str)}

## Prior Research Context
{prior_context}
{continuity_section}

Provide a comprehensive deep dive covering:

1. **What Changed** (if prior research exists — what's different now? What did you get right/wrong?)

2. **Executive Summary** (3-4 sentences — where does this business stand today?)

3. **Business Quality Assessment**
   - Revenue quality: recurring vs one-time, organic vs acquisition-driven
   - Competitive moat: brand strength, switching costs, distribution advantages
   - Management track record: capital allocation, guidance accuracy

4. **Financial Deep Dive**
   - Revenue trends: growth rate, mix shift, pricing vs volume
   - Margin analysis: gross, operating, net — expanding or contracting? Why?
   - Balance sheet: leverage ratios, debt maturity, interest coverage
   - Cash flow: FCF generation, conversion ratio, capex intensity
   - Return on capital: ROE, ROIC trends

5. **Peer Comparison**
   - How does this compare to closest 2-3 consumer staples peers?
   - Relative valuation: P/E, EV/EBITDA vs peers
   - Relative growth and margin profile

6. **Key Risks (ranked by probability and impact)**

7. **Catalysts & Upcoming Events**

8. **Valuation**
   - Current multiples vs 5-year average
   - Fair value range (bear/base/bull with specific prices)

9. **Bull Case** (target price and key drivers)

10. **Bear Case** (downside price and key risks)

11. **Predictions to Track**
    - List 2-3 specific, measurable predictions for the next research cycle
    - Example: "Expect organic revenue growth of 3-4% in next quarter"

12. **Conviction: HIGH / MEDIUM / LOW** (and what would change it)

Be specific with numbers throughout. No generic statements."""

        # 4. Call Claude with web search


        tools = [{"type": "web_search_20250305", "name": "web_search"}]

        from config import ADVISOR_ENABLED
        if ADVISOR_ENABLED:
            from config import ADVISOR_MODEL
            tools.append({
                "type": "advisor_20260301",
                "name": "advisor",
                "model": ADVISOR_MODEL,
            })
        import time
        time.sleep(5)

        response = client.messages.create(
            model=RESEARCH_MODEL,
            max_tokens=MAX_RESEARCH_TOKENS,
            system=RESEARCH_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            tools=tools,
            extra_headers={"anthropic-beta": "advisor-tool-2026-03-01"},
        )
        import re
        analysis_parts = []
        for block in response.content:
            if hasattr(block, "text") and block.text is not None:
                analysis_parts.append(block.text)
        analysis = "\n".join(analysis_parts) if analysis_parts else "Research failed to generate."

        # Clean up web search artifacts
        analysis = re.sub(r'(?i)let me (search|gather|look|find|check|synthesize|pull|get|review).*?\n', '', analysis)
        analysis = re.sub(r'(?i)i\'ll (search|conduct|look|gather|now|check).*?\n', '', analysis)
        analysis = re.sub(r'(?i)now (I have|let me|that I).*?\n', '', analysis)
        analysis = re.sub(r'(?i)searching for.*?\n', '', analysis)
        analysis = re.sub(r'\n{3,}', '\n\n', analysis)
        analysis = analysis.strip()

        # 5. Save to knowledge store
        self.knowledge.upsert_company(
            ticker,
            name=company_name,
            last_researched=datetime.now().isoformat(),
            summary=analysis[:500],
            key_metrics=json.dumps(ratios),
        )
        self.knowledge.add_note(
            ticker, "full_research", analysis, source="research_engine", importance="high"
        )

        # 6. Extract structured data
        self._extract_structured(ticker, analysis)

        # 7. Extract and save predictions
        self._extract_predictions(ticker, analysis)

        return analysis

    def _extract_structured(self, ticker, analysis):
        """Use a cheaper model to extract structured data from the research."""
        import time
        time.sleep(3)
        response = client.messages.create(
            model=MONITOR_MODEL,
            max_tokens=MAX_EXTRACT_TOKENS,
            messages=[{
                "role": "user",
                "content": f"""From this analysis, extract:
1. One-sentence bull case
2. One-sentence bear case
3. Fair value estimate (just the number, or "N/A")

Analysis:
{analysis[:3000]}

Respond in JSON: {{"bull_case": "...", "bear_case": "...", "fair_value": "..."}}""",
            }],
        )
        try:
            data = json.loads(response.content[0].text)
            self.knowledge.upsert_company(
                ticker,
                bull_case=data.get("bull_case"),
                bear_case=data.get("bear_case"),
            )
        except json.JSONDecodeError:
            pass

    def _extract_predictions(self, ticker, analysis):
        """Extract measurable predictions to track accuracy over time."""
        import time
        time.sleep(3)
        response = client.messages.create(
            model=MONITOR_MODEL,
            max_tokens=MAX_EXTRACT_TOKENS,
            messages=[{
                "role": "user",
                "content": f"""From this analysis, extract 2-3 specific measurable predictions.

Analysis:
{analysis[:3000]}

Respond in JSON: {{"predictions": ["prediction 1", "prediction 2", "prediction 3"]}}""",
            }],
        )
        try:
            data = json.loads(response.content[0].text)
            predictions = data.get("predictions", [])
            if predictions:
                self.knowledge.add_note(
                    ticker,
                    "predictions",
                    json.dumps(predictions),
                    source="research_engine",
                    importance="medium",
                )
        except json.JSONDecodeError:
            pass

    def get_research_priority(self):
        """Smart rotation: prioritize companies that need research most."""
        import yfinance as yf
        from config import COVERAGE_UNIVERSE, COMPANIES_PER_DAY

        scores = []
        for ticker, name in COVERAGE_UNIVERSE.items():
            score = 0
            reasons = []

            # 1. Never researched = highest priority
            company = self.knowledge.get_company(ticker)
            if not company or not company.get("last_researched"):
                score += 100
                reasons.append("never researched")
            else:
                # Days since last research
                last = datetime.fromisoformat(company["last_researched"])
                days_ago = (datetime.now() - last).days
                score += min(days_ago * 5, 50)  # Max 50 points for staleness
                if days_ago > 14:
                    reasons.append(f"stale ({days_ago}d ago)")

            # 2. Has thesis = higher priority (you care about it)
            thesis = self.knowledge.get_thesis(ticker)
            if thesis:
                score += 20
                reasons.append("has thesis")

            # 3. In portfolio = higher priority
            holding = self.knowledge.get_holding(ticker)
            if holding:
                score += 25
                reasons.append("in portfolio")

            # 4. Recent alerts = something is happening
            recent_notes = self.knowledge.get_recent_notes(ticker, days=3)
            alert_count = len([n for n in recent_notes if n["topic"] == "alert"])
            if alert_count > 0:
                score += alert_count * 15
                reasons.append(f"{alert_count} recent alerts")

            # 5. Big price move = needs attention
            try:
                t = yf.Ticker(ticker)
                hist = t.history(period="5d")
                if len(hist) >= 2:
                    pct_change = ((hist["Close"].iloc[-1] / hist["Close"].iloc[0]) - 1) * 100
                    if abs(pct_change) > 3:
                        score += int(abs(pct_change) * 5)
                        reasons.append(f"moved {pct_change:+.1f}%")
            except Exception:
                pass

	   # 6. Earnings coming soon = needs fresh research
            try:
                from data.fetchers import EarningsCalendar
                ec = EarningsCalendar()
                earnings_date = ec.get_next_earnings(ticker)
                if earnings_date:
                    from datetime import datetime as dt2
                    try:
                        ed = dt2.fromisoformat(str(earnings_date).replace("Z", "").split(" ")[0])
                        days_to_earnings = (ed - dt2.now()).days
                        if 0 <= days_to_earnings <= 14:
                            score += max(0, (15 - days_to_earnings) * 5)
                            reasons.append(f"earnings in {days_to_earnings}d")
                    except Exception:
                        pass
            except Exception:
                pass

            scores.append({
                "ticker": ticker,
                "name": name,
                "score": score,
                "reasons": reasons,
            })

        # Sort by score descending, return top N
        scores.sort(key=lambda x: x["score"], reverse=True)
        return scores[:COMPANIES_PER_DAY]

    def quick_update(self, ticker):
        """Lightweight check — just price moves and news."""
        quote = self.market.get_quote(ticker)
        news = self.news.get_news(ticker, num=3)
        return {"quote": quote, "news": news}
