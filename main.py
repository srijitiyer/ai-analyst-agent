import asyncio
import logging
from agent.researcher import ResearchEngine
import json
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from agent.portfolio_manager import PortfolioManager

from config import (
    COVERAGE_UNIVERSE, COMPANIES_PER_DAY, ANTHROPIC_API_KEY, MONITOR_MODEL, MAX_MONITOR_TOKENS,
    RESEARCH_START_HOUR, BRIEFING_HOUR, BRIEFING_MINUTE, DEEP_RESEARCH_HOUR, RESEARCH_MODEL,
)

from agent.memory import KnowledgeStore
from agent.researcher import ResearchEngine
from bot.telegram_bot import run_bot, send_telegram_message
from bot.email_sender import send_briefing_email

_seen_news = set()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


knowledge = KnowledgeStore()
researcher = ResearchEngine(knowledge)
portfolio_mgr = PortfolioManager(knowledge)

def is_market_day():
    """Check if today is a weekday (market day)."""
    return datetime.now().weekday() in [0, 1, 2, 3, 4]

def is_market_hours():
    """Check if we're within market hours."""
    now = datetime.now()
    if not is_market_day():
        return False
    market_open = now.replace(hour=9, minute=30, second=0)
    market_close = now.replace(hour=16, minute=0, second=0)
    return market_open <= now <= market_close

def get_todays_tickers():
    """Rotate through the universe so each company gets covered regularly."""
    tickers = list(COVERAGE_UNIVERSE.keys())
    day_of_year = datetime.now().timetuple().tm_yday
    start_idx = (day_of_year * COMPANIES_PER_DAY) % len(tickers)
    return tickers[start_idx:start_idx + COMPANIES_PER_DAY]


async def morning_intelligence():
    if not is_market_day():
        logger.info("Weekend — skipping morning intelligence.")
        return
    """Phase 1 & 2: Earnings reactions and material events scan."""
    import asyncio as aio
    import anthropic as anth
    from data.fetchers import MarketDataFetcher, NewsFetcher, EarningsCalendar
    global _seen_news
    _seen_news = set()  # Reset daily
    client = anth.Anthropic(api_key=ANTHROPIC_API_KEY)
    market = MarketDataFetcher()
    news_fetcher = NewsFetcher()
    ec = EarningsCalendar()

    await send_telegram_message("☀️ Good morning! Starting daily intelligence sweep...")

    # === PHASE 1: Earnings Check ===
    earnings_tickers = []
    for ticker, name in COVERAGE_UNIVERSE.items():
        try:
            earnings_date = ec.get_next_earnings(ticker)
            if earnings_date:
                from pandas import Timestamp
                if isinstance(earnings_date, str):
                    ed = datetime.fromisoformat(earnings_date.split(" ")[0])
                elif isinstance(earnings_date, Timestamp):
                    ed = earnings_date.to_pydatetime().replace(tzinfo=None)
                else:
                    continue

                days_diff = (datetime.now().replace(hour=0, minute=0, second=0) - ed.replace(hour=0, minute=0, second=0)).days
                if 0 <= days_diff <= 2:
                    earnings_tickers.append(ticker)
        except Exception:
            continue

    if earnings_tickers:
        await send_telegram_message(f"📢 Earnings detected: {', '.join(earnings_tickers)}")
        for ticker in earnings_tickers:
            try:
                name = COVERAGE_UNIVERSE.get(ticker, ticker)
                thesis = knowledge.get_thesis(ticker)
                quote = market.get_quote(ticker)
                price = quote.get("price", "N/A")
                news = news_fetcher.get_news(ticker, num=5)
                headlines = "\n".join([f"- {n['title']}" for n in news]) if news else "No headlines."
                prior = knowledge.build_context(ticker, mode="research")

                thesis_context = ""
                if thesis:
                    thesis_context = f"""
Your thesis: {thesis['stance'].upper()}
Bull: {thesis['bull_case']}
Bear: {thesis['bear_case']}
Key catalyst: {thesis.get('key_catalyst', 'N/A')}
Target: {"$" + f"{thesis['target_price']:.2f}" if thesis.get('target_price') else "N/A"}"""

                response = client.messages.create(
                    model=RESEARCH_MODEL,
                    max_tokens=4096,
                    messages=[{
                        "role": "user",
                        "content": f"""{name} ({ticker}, ${price}) just reported earnings.

Headlines:
{headlines}

Prior research:
{prior[:1000]}
{thesis_context}

Provide an EARNINGS REACTION analysis:
1. **What happened** — key numbers vs expectations
2. **Thesis impact** — does this support or challenge our thesis? Be specific.
3. **Conviction update** — should we increase, maintain, or decrease conviction? Why?
4. **Trading implication** — should we buy more, hold, trim, or sell? With reasoning.
5. **What to watch next** — key follow-up items
IMPORTANT: Do NOT use markdown tables. Present data as bullet points instead.
Be specific with numbers. This is HIGH PRIORITY."""
                    }],
                    tools=[{"type": "web_search_20250305", "name": "web_search"}],
                )

                analysis_parts = []
                for block in response.content:
                    if hasattr(block, "text"):
                        analysis_parts.append(block.text)
                analysis = "\n".join(analysis_parts)

                knowledge.add_note(ticker, "earnings_reaction", analysis, source="morning_routine", importance="high")
                await send_telegram_message(f"📢 EARNINGS UPDATE: {ticker}\n\n{analysis[:3500]}")
                await aio.sleep(5)

            except Exception as e:
                logger.error(f"Earnings analysis error for {ticker}: {e}")
                await send_telegram_message(f"❌ Earnings analysis error for {ticker}: {str(e)[:200]}")
    else:
        await send_telegram_message("📢 No earnings reports detected overnight.")

    # === PHASE 2: Material Events Check (full universe) ===
    material_events = []
    for ticker, name in COVERAGE_UNIVERSE.items():
        if ticker in earnings_tickers:
            continue
        try:
            news = news_fetcher.get_news(ticker, num=3)
            if not news:
                continue

            headlines = "\n".join([n["title"] for n in news])
            response = client.messages.create(
                model=MONITOR_MODEL,
                max_tokens=200,
                messages=[{
                    "role": "user",
                    "content": f"""Rate these overnight headlines for {name} ({ticker}).
Is anything material enough to warrant a morning update? (M&A, guidance change, CEO change, regulatory, major market move)

Headlines:
{headlines}

Reply ONLY JSON: {{"material": true/false, "summary": "one sentence if material"}}"""
                }]
            )

            import json as json_mod
            result = json_mod.loads(response.content[0].text)
            if result.get("material"):
                material_events.append({"ticker": ticker, "summary": result["summary"]})

        except Exception:
            continue

    if material_events:
        msg = "🔔 OVERNIGHT MATERIAL EVENTS:\n\n"
        for e in material_events:
            msg += f"• {e['ticker']}: {e['summary']}\n"
        await send_telegram_message(msg)

        for event in material_events[:3]:
            try:
                ticker = event["ticker"]
                name = COVERAGE_UNIVERSE.get(ticker, ticker)
                thesis = knowledge.get_thesis(ticker)
                quote = market.get_quote(ticker)
                price = quote.get("price", "N/A")
                prior = knowledge.build_context(ticker, mode="chat")

                thesis_context = ""
                if thesis:
                    thesis_context = f"Your thesis: {thesis['stance'].upper()} — Bull: {thesis['bull_case'][:100]} | Bear: {thesis['bear_case'][:100]}"

                response = client.messages.create(
                    model=RESEARCH_MODEL,
                    max_tokens=2048,
                    messages=[{
                        "role": "user",
                        "content": f"""Material event for {name} ({ticker}, ${price}):
{event['summary']}

{thesis_context}
Prior context: {prior[:500]}

Quick analysis:
1. What happened and why it matters
2. Impact on our thesis (supports/challenges/neutral)
3. Conviction change recommendation
4. Should we trade on this?

Be concise but specific."""
                    }],
                    tools=[{"type": "web_search_20250305", "name": "web_search"}],
                )

                analysis_parts = []
                for block in response.content:
                    if hasattr(block, "text"):
                        analysis_parts.append(block.text)
                analysis = "\n".join(analysis_parts)

                knowledge.add_note(ticker, "material_event", analysis, source="morning_routine", importance="high")
                await send_telegram_message(f"📋 {ticker} EVENT ANALYSIS:\n\n{analysis[:3500]}")
                await aio.sleep(5)

            except Exception as e:
                logger.error(f"Material event analysis error for {event['ticker']}: {e}")
    else:
        await send_telegram_message("✅ No material overnight events detected.")


async def deep_research_and_trade():
    """Phase 3: Deep research, then evaluate if trading is warranted."""
    import asyncio as aio

    if not is_market_day():
        logger.info("Weekend — skipping deep research.")
        return

    priorities = researcher.get_research_priority()
    priorities = priorities[:COMPANIES_PER_DAY]

    if priorities:
        await send_telegram_message(
            "🔬 Starting deep research session:\n" +
            "\n".join([f"• {p['ticker']} (score: {p['score']}) — {', '.join(p['reasons'])}" for p in priorities])
        )

        for p in priorities:
            try:
                logger.info(f"Researching {p['ticker']}...")
                researcher.research_company(p["ticker"], COVERAGE_UNIVERSE.get(p["ticker"], p["ticker"]))
                await send_telegram_message(f"✅ Completed research on {p['ticker']}")
                await aio.sleep(20)
            except Exception as e:
                logger.error(f"Error researching {p['ticker']}: {e}")
                await send_telegram_message(f"❌ Error researching {p['ticker']}: {e}")

    # Evaluate trade score
    from agent.portfolio_manager import PortfolioManager
    pm = PortfolioManager(knowledge)
    pm.refresh_prices()
    trade_signal = pm.calculate_trade_score()

    score_msg = (
        f"📊 TRADE SIGNAL SCORE: {trade_signal['score']}/100\n"
        f"Reasons: {', '.join(trade_signal['reasons']) if trade_signal['reasons'] else 'None'}\n"
    )

    if trade_signal['full_session']:
        score_msg += "🔔 Full trading session triggered!"
        await send_telegram_message(score_msg)
        await aio.sleep(5)
        await post_research_trade(f"trade score {trade_signal['score']} — {', '.join(trade_signal['reasons'])}")
    elif trade_signal['should_trade']:
        score_msg += f"⚡ Targeted review for: {', '.join(trade_signal['triggered_tickers'])}"
        await send_telegram_message(score_msg)
        await aio.sleep(5)
        await post_research_trade(f"targeted trade — {', '.join(trade_signal['reasons'])}")
    else:
        score_msg += "✅ No trading needed. Portfolio is well-positioned."
        await send_telegram_message(score_msg)

async def morning_briefing():
    if not is_market_day():
        return
    """Scheduled: Send daily briefing via Telegram + email."""
    priorities = researcher.get_research_priority()
    tickers = [p["ticker"] for p in priorities]
    all_tickers = list(COVERAGE_UNIVERSE.keys())

    # Build briefing content
    briefing_parts = [f"☀️ Good morning! Here's your Consumer Staples briefing for {datetime.now().strftime('%B %d, %Y')}.\n"]

    # Today's deep dives
    briefing_parts.append("📊 TODAY'S DEEP DIVES:")
    for t in tickers:
        company = knowledge.get_company(t)
        if company:
            briefing_parts.append(f"\n{t} — {company.get('name', '')}")
            briefing_parts.append(f"  {company.get('summary', 'Research in progress...')[:300]}")
            model = knowledge.get_latest_model(t)
            if model:
                briefing_parts.append(f"  Fair Value: ${model['fair_value']:.2f} | Upside: {model['upside_pct']:.1f}%")

    # Show theses for today's tickers
    thesis_parts = []
    for t in tickers:
        thesis = knowledge.get_thesis(t)
        if thesis:
            icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(thesis["stance"], "⚪")
            thesis_parts.append(f"{icon} {t}: {thesis['stance'].upper()} — watching: {thesis.get('key_catalyst', 'N/A')}")
    if thesis_parts:
        briefing_parts.append("\n📋 ACTIVE THESES:")
        briefing_parts.extend(thesis_parts)

    # Quick price check on full universe
    briefing_parts.append("\n📈 UNIVERSE SNAPSHOT:")
    for t in all_tickers:  # Top 10 to keep it concise
        try:
            update = researcher.quick_update(t)
            price = update["quote"].get("price", "N/A")
            pe = update["quote"].get("pe_ratio", "N/A")
            pe_str = f"{pe:.1f}" if isinstance(pe, (int, float)) else str(pe)
            briefing_parts.append(f"  {t}: ${price} (P/E: {pe_str})")
        except Exception:
            pass

    briefing = "\n".join(briefing_parts)

    # Send via Telegram
    await send_telegram_message(briefing)

    # Send via email
    try:
        send_briefing_email(
            subject=f"Consumer Staples Briefing — {datetime.now().strftime('%b %d')}",
            body_html=f"<pre>{briefing}</pre>",
        )
    except Exception as e:
        logger.error(f"Email error: {e}")


async def monitor_focus_companies():
    """Two-tier monitoring: free pre-filter, then Claude only when needed."""
    import asyncio as aio
    import anthropic as anth

    if not is_market_hours():
        logger.info("Outside market hours — skipping monitor.")
        return

    client = anth.Anthropic(api_key=ANTHROPIC_API_KEY)

    from data.fetchers import FinnhubNewsFetcher, MarketDataFetcher
    finnhub_news = FinnhubNewsFetcher()
    market = MarketDataFetcher()

    global _seen_news
    alerts = []
    tier2_queue = []  # Stocks that need Claude analysis

    # === TIER 1: Free pre-filter for ALL stocks ===
    logger.info("Tier 1: Scanning all stocks for news...")

    # Keywords for scoring
    high_keywords = ["earnings", "revenue", "profit", "eps", "guidance", "results",
                     "upgrade", "downgrade", "price target", "analyst", "raised", "lowered",
                     "beat", "miss", "surprise", "exceeded", "fell short"]
    medium_keywords = ["ceo", "acquisition", "merger", "buyout", "fda", "dividend",
                       "buyback", "restructuring", "activist", "settlement",
                       "sales data", "same-store", "comparable", "comp sales"]
    low_keywords = ["lawsuit", "recall", "investigation", "warning", "layoff",
                    "closes", "shutting", "bankruptcy"]
    quality_sources = ["reuters", "bloomberg", "cnbc", "wsj", "wall street journal",
                       "barrons", "financial times", "benzinga", "marketwatch"]

    for ticker, name in COVERAGE_UNIVERSE.items():
        try:
            news_items = finnhub_news.get_news(ticker, days_back=1)
            if not news_items:
                continue

            # Filter already seen
            new_items = [n for n in news_items if n['title'] not in _seen_news]
            if not new_items:
                continue

            for n in new_items:
                _seen_news.add(n['title'])

            # Score each headline
            best_score = 0
            best_headline = None
            for n in new_items:
                score = 0
                title_lower = n['title'].lower()
                source_lower = n.get('source', '').lower()

                if any(kw in title_lower for kw in high_keywords):
                    score += 10
                if any(kw in title_lower for kw in medium_keywords):
                    score += 8
                if any(kw in title_lower for kw in low_keywords):
                    score += 3

                for src in quality_sources:
                    if src in source_lower:
                        score += 3
                        break

                if score > best_score:
                    best_score = score
                    best_headline = n

            # Check price moves
            try:
                import yfinance as yf
                t = yf.Ticker(ticker)
                hist = t.history(period="2d")
                if len(hist) >= 2:
                    daily_move = ((hist["Close"].iloc[-1] / hist["Close"].iloc[-2]) - 1) * 100
                    if abs(daily_move) >= 3:
                        best_score += 10
                        if not best_headline:
                            best_headline = {"title": f"{ticker} moved {daily_move:+.1f}% today", "source": "price", "date": "today"}
            except Exception:
                pass

            # Check target/stop hit
            thesis = knowledge.get_thesis(ticker)
            holding = knowledge.get_holding(ticker)
            if thesis and holding:
                price = holding.get("current_price", 0)
                if thesis.get("target_price") and price >= thesis["target_price"]:
                    best_score += 15
                if thesis.get("stop_loss") and price <= thesis["stop_loss"]:
                    best_score += 15

            # Check if earnings day
            from data.fetchers import EarningsCalendar
            ec = EarningsCalendar()
            earnings_date = ec.get_next_earnings(ticker)
            if earnings_date:
                try:
                    from pandas import Timestamp
                    if isinstance(earnings_date, str):
                        ed = datetime.fromisoformat(earnings_date.split(" ")[0])
                    elif isinstance(earnings_date, Timestamp):
                        ed = earnings_date.to_pydatetime().replace(tzinfo=None)
                    else:
                        ed = None
                    if ed:
                        days_diff = abs((datetime.now().replace(hour=0, minute=0, second=0) - ed.replace(hour=0, minute=0, second=0)).days)
                        if days_diff <= 1:
                            best_score += 15
                            logger.info(f"Earnings day for {ticker}")
                except Exception:
                    pass

            # Queue for Tier 2 if score is high enough
            if best_score >= 15  and best_headline:
                tier2_queue.append({
                    "ticker": ticker,
                    "name": name,
                    "score": best_score,
                    "headline": best_headline,
                })
                logger.info(f"Tier 1: {ticker} scored {best_score} — queued for analysis")

        except Exception as e:
            logger.error(f"Tier 1 error for {ticker}: {e}")

    logger.info(f"Tier 1 complete: {len(tier2_queue)} stocks queued for Tier 2 analysis")

    if not tier2_queue:
        logger.info("No material news detected. Skipping Tier 2.")
        return

    # Sort by score descending — analyze most important first
    tier2_queue.sort(key=lambda x: x["score"], reverse=True)

    # === TIER 2: Claude analysis only for triggered stocks ===
    digest_parts = [f"📡 NEWS DIGEST — {datetime.now().strftime('%I:%M %p')} ({len(tier2_queue)} stocks with news)\n"]

    for item in tier2_queue[:10]:  # Cap at 10 to manage costs
        ticker = item["ticker"]
        name = item["name"]
        headline = item["headline"]

        try:
            quote = market.get_quote(ticker)
            price = quote.get("price", "N/A")

            thesis = knowledge.get_thesis(ticker)
            thesis_context = ""
            if thesis:
                thesis_context = f"Thesis: {thesis['stance'].upper()} | Catalyst: {thesis.get('key_catalyst', 'N/A')}"

            # Check if this is earnings day — skip regular analysis, do earnings reaction
            is_earnings_day = False
            try:
                ec_check = EarningsCalendar()
                ed_check = ec_check.get_next_earnings(ticker)
                if ed_check:
                    from pandas import Timestamp
                    if isinstance(ed_check, str):
                        ed_dt = datetime.fromisoformat(ed_check.split(" ")[0])
                    elif isinstance(ed_check, Timestamp):
                        ed_dt = ed_check.to_pydatetime().replace(tzinfo=None)
                    else:
                        ed_dt = None
                    if ed_dt:
                        days_diff = abs((datetime.now().replace(hour=0,minute=0,second=0) - ed_dt.replace(hour=0,minute=0,second=0)).days)
                        if days_diff <= 1:
                            is_earnings_day = True
            except Exception:
                pass

            if is_earnings_day:
                # Go straight to earnings reaction with web search
                await send_telegram_message(f"📢 EARNINGS DAY: {ticker} — running full analysis...")
                try:
                    earnings_response = client.messages.create(
                        model=RESEARCH_MODEL,
                        max_tokens=4096,
                        messages=[{
                            "role": "user",
                            "content": f"""{name} ({ticker}, ${price}) reported earnings today or yesterday. Search for the actual results.

{thesis_context}

Prior context: {knowledge.build_context(ticker, mode='chat')[:500]}

Provide an EARNINGS REACTION analysis:
1. What happened — actual EPS vs estimate, revenue vs estimate, key metrics
2. Management guidance — any changes?
3. Thesis impact — does this support or challenge our thesis?
4. Conviction update — increase, maintain, or decrease?
5. Trading implication — buy more, hold, trim, or sell?
6. What to watch next"""
                        }],
                        tools=[{"type": "web_search_20250305", "name": "web_search"}],
                    )

                    earnings_parts = []
                    for block in earnings_response.content:
                        if hasattr(block, "text") and block.text is not None:
                            earnings_parts.append(block.text)
                    earnings_analysis = "\n".join(earnings_parts)

                    import re
                    earnings_analysis = re.sub(r'(?i)let me (search|gather|look|find|check|synthesize).*?\n', '', earnings_analysis)
                    earnings_analysis = re.sub(r'(?i)i\'ll (search|conduct|look|gather).*?\n', '', earnings_analysis)
                    earnings_analysis = re.sub(r'\n{3,}', '\n\n', earnings_analysis)

                    knowledge.add_note(ticker, "earnings_reaction", earnings_analysis, source="monitor", importance="high")

                    digest_parts.append(f"📢 {ticker} (${price}) EARNINGS REACTION")
                    digest_parts.append(earnings_analysis[:1500])
                    digest_parts.append("")

                    alerts.append({"ticker": ticker, "summary": f"Earnings for {ticker}", "severity": "high"})
                    await send_telegram_message(f"📢 EARNINGS REACTION: {ticker}\n\n{earnings_analysis[:3500]}")
                except Exception as e:
                    logger.error(f"Earnings reaction error for {ticker}: {e}")

                await aio.sleep(3)
                continue  # Skip regular analysis for this ticker

            prompt = f"""Analyze this news for {name} ({ticker}, ${price}):
Headline: {headline['title']}
Source: {headline.get('source', 'Unknown')} | Date: {headline.get('date', 'today')}
News score: {item['score']} (higher = more important)

{thesis_context}

Provide:
- One sentence analysis of what this means
- Importance: 🔴 high / 🟡 medium / 🟢 low
- Thesis impact: supports / challenges / neutral
- Is this an EARNINGS RESULT? (yes/no)
End with: MATERIAL: true/false
EARNINGS: true/false"""

            response = client.messages.create(
                model=MONITOR_MODEL,
                max_tokens=MAX_MONITOR_TOKENS,
                messages=[{"role": "user", "content": prompt}],
            )

            news_text = response.content[0].text

            digest_parts.append(f"📌 {ticker} (${price}) [score: {item['score']}]")
            digest_parts.append(news_text)
            digest_parts.append("")

            # Check for earnings
            is_earnings = "earnings: true" in news_text.lower()
            is_material = "material: true" in news_text.lower()

            if is_earnings:
                await send_telegram_message(f"📢 EARNINGS DETECTED: {ticker}")
                try:
                    earnings_response = client.messages.create(
                        model=RESEARCH_MODEL,
                        max_tokens=4096,
                        messages=[{
                            "role": "user",
                            "content": f"""{name} ({ticker}, ${price}) just reported earnings.

{thesis_context}

Prior context: {knowledge.build_context(ticker, mode='chat')[:500]}

Provide an EARNINGS REACTION analysis:
1. What happened — key numbers vs expectations
2. Thesis impact — does this support or challenge our thesis?
3. Conviction update — increase, maintain, or decrease?
4. Trading implication — buy more, hold, trim, or sell?
5. What to watch next"""
                        }],
                        tools=[{"type": "web_search_20250305", "name": "web_search"}],
                    )

                    earnings_parts = []
                    for block in earnings_response.content:
                        if hasattr(block, "text") and block.text is not None:
                            earnings_parts.append(block.text)
                    earnings_analysis = "\n".join(earnings_parts)

                    import re
                    earnings_analysis = re.sub(r'(?i)let me (search|gather|look|find|check|synthesize).*?\n', '', earnings_analysis)
                    earnings_analysis = re.sub(r'(?i)i\'ll (search|conduct|look|gather).*?\n', '', earnings_analysis)
                    earnings_analysis = re.sub(r'\n{3,}', '\n\n', earnings_analysis)

                    knowledge.add_note(ticker, "earnings_reaction", earnings_analysis, source="monitor", importance="high")
                    await send_telegram_message(f"📢 EARNINGS REACTION: {ticker}\n\n{earnings_analysis[:3500]}")
                    alerts.append({"ticker": ticker, "summary": f"Earnings for {ticker}", "severity": "high"})

                except Exception as e:
                    logger.error(f"Earnings reaction error for {ticker}: {e}")

            elif is_material:
                alerts.append({"ticker": ticker, "summary": news_text[:200], "severity": "high"})
                knowledge.add_note(ticker, "alert", news_text[:500], source="monitor", importance="high")
            else:
                knowledge.add_note(ticker, "news_digest", news_text[:500], source="monitor", importance="low")

            await aio.sleep(2)

        except Exception as e:
            logger.error(f"Tier 2 error for {ticker}: {e}")

    # Send digest
    if len(digest_parts) > 1:
        digest = "\n".join(digest_parts)
        for i in range(0, len(digest), 4000):
            await send_telegram_message(digest[i:i+4000])

    # Event-driven trades for high severity
    for alert in alerts:
        if alert.get("severity") == "high":
            await event_driven_trade(alert["ticker"], alert.get("summary", ""))

async def end_of_day_thesis_review():
    """EOD: Review ALL stocks with theses. Deep for focus, medium for rest."""
    import anthropic as anth
    import asyncio as aio
    if not is_market_day():
        return
    client = anth.Anthropic(api_key=ANTHROPIC_API_KEY)

    # Get today's focus stocks
    priorities = researcher.get_research_priority()
    focus_tickers = [p["ticker"] for p in priorities[:COMPANIES_PER_DAY]]

    all_theses = knowledge.get_all_theses()
    if not all_theses:
        await send_telegram_message("📝 No theses set. Use /setthesis to add one.")
        return

    reviews = []

    for thesis in all_theses:
        ticker = thesis["ticker"]
        is_focus = ticker in focus_tickers

        try:
            from data.fetchers import MarketDataFetcher
            market = MarketDataFetcher()
            quote = market.get_quote(ticker)
            price = quote.get("price", "N/A")

            # Get today's notes for this ticker
            today_notes = [n for n in knowledge.get_recent_notes(ticker, days=1) if n["topic"] in ("alert", "material_event", "earnings_reaction")]
            today_context = "\n".join([f"- {n['topic']}: {n['content'][:150]}" for n in today_notes]) if today_notes else "No alerts today."

            if is_focus:
                # DEEP thesis review for focus stocks
                prior = knowledge.build_context(ticker, mode="chat")
                response = client.messages.create(
                    model=RESEARCH_MODEL,
                    max_tokens=2048,
                    messages=[{
                        "role": "user",
                        "content": f"""End of day DEEP thesis review for {COVERAGE_UNIVERSE.get(ticker, ticker)} ({ticker}, ${price}).

Thesis: {thesis['stance'].upper()}
Bull: {thesis['bull_case']}
Bear: {thesis['bear_case']}
Target: {"$" + f"{thesis['target_price']:.2f}" if thesis.get('target_price') else "N/A"}
Stop: {"$" + f"{thesis['stop_loss']:.2f}" if thesis.get('stop_loss') else "N/A"}
Catalyst: {thesis.get('key_catalyst', 'N/A')}

Today's events:
{today_context}

Research context:
{prior[:800]}

Provide:
1. Did anything today support or challenge the thesis?
2. Price vs target and stop loss — how close?
3. Catalyst update — any progress?
4. Conviction change: maintain/increase/decrease?
5. Any thesis wording that should be updated?"""
                    }],
                    tools=[{"type": "web_search_20250305", "name": "web_search"}],
                )

                review_parts = []
                for block in response.content:
                    if hasattr(block, "text"):
                        review_parts.append(block.text)
                review = "\n".join(review_parts)

            else:
                # MEDIUM thesis review for non-focus stocks
                response = client.messages.create(
                    model=MONITOR_MODEL,
                    max_tokens=MAX_MONITOR_TOKENS,
                    messages=[{
                        "role": "user",
                        "content": f"""Quick EOD thesis check for {COVERAGE_UNIVERSE.get(ticker, ticker)} ({ticker}, ${price}).
Thesis: {thesis['stance'].upper()} — Bull: {thesis['bull_case'][:100]} | Bear: {thesis['bear_case'][:100]}
Target: {"$" + f"{thesis['target_price']:.2f}" if thesis.get('target_price') else "N/A"}
Today's events: {today_context[:300]}

Brief check: anything change today? Conviction update? 2-3 sentences max."""
                    }]
                )
                review = response.content[0].text

            icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(thesis["stance"], "⚪")
            depth = "🔬" if is_focus else "📋"
            reviews.append(f"{depth}{icon} {ticker} ({thesis['stance'].upper()}) — ${price}\n{review}")
            knowledge.add_note(ticker, "thesis_review", review, source="eod_review", importance="high" if is_focus else "medium")

            # Auto-update thesis
            if is_focus:
                try:
                    update_response = client.messages.create(
                        model=MONITOR_MODEL,
                        max_tokens=200,
                        messages=[{
                            "role": "user",
                            "content": f"""Based on this review, should the thesis stance change?
Current: {thesis['stance'].upper()}
Review: {review[:500]}
Reply ONLY JSON: {{"update": true/false, "new_stance": "bull/bear/neutral", "reason": "one sentence"}}"""
                        }]
                    )
                    import json
                    update = json.loads(update_response.content[0].text)
                    if update.get("update") and update.get("new_stance") != thesis["stance"]:
                        knowledge.set_thesis(
                            ticker, update["new_stance"], thesis["bull_case"], thesis["bear_case"],
                            thesis.get("target_price"), thesis.get("key_catalyst"),
                            thesis.get("stop_loss"), thesis.get("timeframe"),
                        )
                        reviews.append(f"📋 THESIS UPDATED: {ticker} {thesis['stance'].upper()} → {update['new_stance'].upper()} — {update.get('reason', '')}")
                except Exception:
                    pass

            await aio.sleep(2)

        except Exception as e:
            logger.error(f"Thesis review error for {ticker}: {e}")

# Split reviews into contradictions/changes and routine checks
    contradiction_reviews = []
    routine_reviews = []

    for review_text in reviews:
        review_lower = review_text.lower()
        is_contradiction = any(word in review_lower for word in [
            "challenges", "contradicts", "decrease conviction", "downgrade",
            "updated", "changed", "hit stop", "hit target", "breach",
            "warns", "negative", "miss", "disappointing", "concern",
            "risks", "deteriorat"
        ])
        if is_contradiction:
            contradiction_reviews.append(review_text)
        else:
            routine_reviews.append(review_text)

    # Always send contradictions
    if contradiction_reviews:
        msg = f"⚠️ THESIS ALERTS — {datetime.now().strftime('%B %d, %Y')}\n"
        msg += f"Found {len(contradiction_reviews)} thesis contradiction(s):\n\n"
        msg += "\n\n---\n\n".join(contradiction_reviews)
        for i in range(0, len(msg), 4000):
            await send_telegram_message(msg[i:i+4000])

    # Only send routine summary as a one-liner
    if routine_reviews and not contradiction_reviews:
        await send_telegram_message(f"✅ EOD Thesis Review: All {len(routine_reviews)} theses unchanged. No contradictions detected.")
    elif routine_reviews:
        await send_telegram_message(f"✅ {len(routine_reviews)} other theses unchanged.")

# Check if thesis reviews triggered a trade signal
    from agent.portfolio_manager import PortfolioManager
    pm = PortfolioManager(knowledge)
    pm.refresh_prices()
    trade_signal = pm.calculate_trade_score()

    if trade_signal['should_trade']:
        await send_telegram_message(
            f"📊 EOD TRADE SIGNAL: {trade_signal['score']}/100\n"
            f"Reasons: {', '.join(trade_signal['reasons'])}\n"
            f"Evaluating trades..."
        )
        await post_research_trade(f"EOD signal {trade_signal['score']} — {', '.join(trade_signal['reasons'])}")
async def daily_trading_session():
    """Run the daily trading session after market open."""
    logger.info("Running daily trading session...")
    result = portfolio_mgr.run_trading_session()

    msg_parts = ["🔔 DAILY TRADING SESSION\n"]
    if result["market_outlook"]:
        msg_parts.append(f"Market: {result['market_outlook']}\n")

    if result["executed"]:
        for t in result["executed"]:
            icon = "🟢" if t["action"] == "BUY" else "🔴"
            msg_parts.append(f"{icon} {t['action']} {t['shares']} {t['ticker']} @ ${t['price']:.2f}")
            msg_parts.append(f"   {t['rationale']}")
    else:
        msg_parts.append("No trades today.")
        if result.get("hold_rationale"):
            msg_parts.append(result["hold_rationale"][:300])

    await send_telegram_message("\n".join(msg_parts))


async def post_research_trade(trigger_reason):
    """Run trading session after research or material event."""
    if not is_market_day():
        logger.info("Weekend — skipping trading.")
        return
    logger.info(f"Trading triggered by: {trigger_reason}")
    try:
        from agent.portfolio_manager import PortfolioManager
        pm = PortfolioManager(knowledge)
        result = pm.run_trading_session()

        msg_parts = [f"🔔 TRADING SESSION (trigger: {trigger_reason})\n"]
        if result["market_outlook"]:
            msg_parts.append(f"Market: {result['market_outlook']}\n")

        if result["executed"]:
            for t in result["executed"]:
                icon = "🟢" if t["action"] == "BUY" else "🔴"
                msg_parts.append(f"{icon} {t['action']} {t['shares']} {t['ticker']} @ ${t['price']:.2f}")
                msg_parts.append(f"   {t['rationale']}")
        else:
            msg_parts.append("No trades warranted.")
            if result.get("hold_rationale"):
                msg_parts.append(result["hold_rationale"][:300])

        await send_telegram_message("\n".join(msg_parts))
    except Exception as e:
        logger.error(f"Trading error: {e}")
        await send_telegram_message(f"❌ Trading error: {str(e)[:300]}")


async def event_driven_trade(ticker, alert_summary):
    """Triggered when monitoring detects a material event."""
    logger.info(f"Material event trade check for {ticker}: {alert_summary}")
    try:
        import anthropic as anth
        client = anth.Anthropic(api_key=ANTHROPIC_API_KEY)

        holding = knowledge.get_holding(ticker)
        thesis = knowledge.get_thesis(ticker)
        company = knowledge.get_company(ticker)

        from data.fetchers import MarketDataFetcher
        market = MarketDataFetcher()
        quote = market.get_quote(ticker)
        price = quote.get("price", "N/A")

        prompt = f"""A material event just occurred for {COVERAGE_UNIVERSE.get(ticker, ticker)} ({ticker}, ${price}).

EVENT: {alert_summary}

CURRENT POSITION: {"Holding " + str(holding['shares']) + " shares @ $" + f"{holding['avg_cost']:.2f}" if holding else "No position"}
THESIS: {thesis['stance'].upper() + " — " + thesis['bull_case'][:100] if thesis else "No thesis set"}
LAST RESEARCH: {company['summary'][:300] if company and company.get('summary') else "Not yet researched"}

Given this material event, should we take immediate action?
- Is this event significant enough to trade on?
- Does it change the thesis?
- What's the risk of waiting vs acting now?

Respond ONLY in JSON:
{{
    "should_trade": true/false,
    "action": "BUY/SELL/HOLD",
    "urgency": "high/medium/low",
    "shares": 0,
    "rationale": "why",
    "thesis_update": "new thesis stance if changed, or null"
}}"""

        response = client.messages.create(
            model=MONITOR_MODEL,
            max_tokens=MAX_MONITOR_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
        import json as json_mod
        import re
        raw = response.content[0].text
        # Try to extract JSON from response
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if not json_match:
            logger.info(f"No trade action needed for {ticker}")
            return
        result = json_mod.loads(json_match.group())


        if result.get("should_trade") and result.get("action") in ("BUY", "SELL"):
            from agent.portfolio_manager import PortfolioManager
            pm = PortfolioManager(knowledge)
            shares = result.get("shares", 0)
            if shares > 0:
                success, msg = pm.execute_trade(ticker, result["action"], shares, float(price), result["rationale"])
                if success:
                    icon = "🟢" if result["action"] == "BUY" else "🔴"
                    await send_telegram_message(
                        f"⚡ EVENT-DRIVEN TRADE\n\n"
                        f"Event: {alert_summary}\n"
                        f"{icon} {result['action']} {shares} {ticker} @ ${price}\n"
                        f"Urgency: {result['urgency'].upper()}\n"
                        f"Rationale: {result['rationale']}"
                    )

        # Auto-update thesis if recommended
        if result.get("thesis_update") and thesis:
            new_stance = result["thesis_update"].lower()
            if new_stance in ("bull", "bear", "neutral") and new_stance != thesis["stance"]:
                knowledge.set_thesis(
                    ticker, new_stance, thesis["bull_case"], thesis["bear_case"],
                    thesis.get("target_price"), thesis.get("key_catalyst"),
                    thesis.get("stop_loss"), thesis.get("timeframe"),
                )
                await send_telegram_message(
                    f"📋 THESIS AUTO-UPDATED: {ticker}\n"
                    f"Changed from {thesis['stance'].upper()} → {new_stance.upper()}\n"
                    f"Reason: {result['rationale']}"
                )

    except Exception as e:
        logger.error(f"Event-driven trade error for {ticker}: {e}")


async def review_past_trades():
    """Review trades from 14 and 30 days ago to learn from outcomes."""
    import anthropic as anth
    from data.fetchers import MarketDataFetcher

    client = anth.Anthropic(api_key=ANTHROPIC_API_KEY)
    market = MarketDataFetcher()

    for days_ago, review_type in [(14, "2_week"), (30, "1_month")]:
        trades = knowledge.get_unreviewed_trades(days_ago, review_type)
        if not trades:
            continue

        reviews = []
        for trade in trades:
            try:
                quote = market.get_quote(trade["ticker"])
                current_price = quote.get("price")
                if not current_price:
                    continue

                if trade["action"] == "BUY":
                    pnl_pct = ((current_price / trade["price"]) - 1) * 100
                else:
                    pnl_pct = ((trade["price"] / current_price) - 1) * 100

                response = client.messages.create(
                    model=MONITOR_MODEL,
                    max_tokens=300,
                    messages=[{
                        "role": "user",
                        "content": f"""Review this trade after {days_ago} days:

Action: {trade['action']} {trade['shares']:.0f} shares of {trade['ticker']}
Entry price: ${trade['price']:.2f}
Current price: ${current_price:.2f}
P&L: {pnl_pct:+.1f}%
Original rationale: {trade['rationale'][:200]}

Rate the trade:
- "great" if P&L > +5%
- "good" if P&L between 0% and +5%
- "okay" if P&L between -3% and 0%
- "bad" if P&L between -3% and -10%
- "terrible" if P&L worse than -10%

Reply ONLY JSON:
{{"verdict": "great/good/okay/bad/terrible", "lesson": "one sentence lesson learned"}}"""
                    }]
                )

                import json
                result = json.loads(response.content[0].text)
                verdict = result.get("verdict", "okay")
                lesson = result.get("lesson", "")

                knowledge.save_trade_review(
                    trade["id"], trade["ticker"], trade["action"],
                    trade["price"], current_price, pnl_pct,
                    review_type, verdict, lesson
                )

                icon = {"great": "🌟", "good": "✅", "okay": "😐", "bad": "⚠️", "terrible": "❌"}.get(verdict, "📝")
                reviews.append(f"{icon} {trade['ticker']} {trade['action']} @ ${trade['price']:.2f} → ${current_price:.2f} ({pnl_pct:+.1f}%) — {verdict.upper()}\n   Lesson: {lesson}")

                import asyncio as aio
                await aio.sleep(2)

            except Exception as e:
                logger.error(f"Trade review error for {trade['ticker']}: {e}")

        if reviews:
            period = "2-WEEK" if days_ago == 14 else "1-MONTH"
            msg = f"📊 {period} TRADE REVIEW\n\n" + "\n\n".join(reviews)
            for i in range(0, len(msg), 4000):
                await send_telegram_message(msg[i:i+4000])


async def update_benchmark():
    """Save daily benchmark comparison vs XLP."""
    try:
        import yfinance as yf
        from agent.portfolio_manager import PortfolioManager

        pm = PortfolioManager(knowledge)
        pm.refresh_prices()

        # Get XLP price
        xlp = yf.Ticker("XLP")
        xlp_info = xlp.info
        xlp_price = xlp_info.get("currentPrice") or xlp_info.get("regularMarketPrice")

        # Get XLP inception return (from our portfolio start date)
        inception = knowledge.get_portfolio_config("inception_date")
        if inception:
            xlp_hist = xlp.history(start=inception)
            if len(xlp_hist) >= 2:
                xlp_start = xlp_hist["Close"].iloc[0]
                xlp_return = ((xlp_price / xlp_start) - 1) * 100
            else:
                xlp_return = 0
        else:
            xlp_return = 0

        # Portfolio return
        total_value = pm.get_total_value()
        starting = float(knowledge.get_portfolio_config("starting_capital", "1000000"))
        portfolio_return = ((total_value / starting) - 1) * 100

        today = datetime.now().strftime("%Y-%m-%d")
        knowledge.save_benchmark(today, xlp_price, xlp_return, total_value, portfolio_return)

        logger.info(f"Benchmark saved: Portfolio {portfolio_return:+.2f}% vs XLP {xlp_return:+.2f}%")

    except Exception as e:
        logger.error(f"Benchmark update error: {e}")


async def main():
    # Set up scheduler
    scheduler = AsyncIOScheduler()

    # 7:00 AM — Morning intelligence (earnings + material events)
    scheduler.add_job(
        morning_intelligence,
        CronTrigger(hour=RESEARCH_START_HOUR, minute=0),
        id="morning_intelligence",
    )

    # 7:40 AM — Morning briefing
    scheduler.add_job(
        morning_briefing,
        CronTrigger(hour=BRIEFING_HOUR, minute=BRIEFING_MINUTE),
        id="morning_briefing",
    )

    # 10:00 AM — Deep research + auto trade
    scheduler.add_job(
        deep_research_and_trade,
        CronTrigger(hour=DEEP_RESEARCH_HOUR, minute=0),
        id="deep_research",
    )

    # Market monitoring: full universe every 60 min from 9:30 AM to 4:00 PM
    scheduler.add_job(
        monitor_focus_companies,
        CronTrigger(hour="9-15", minute="30"),
        id="market_monitor",
    )
    scheduler.add_job(
        monitor_focus_companies,
        CronTrigger(hour=16, minute=0),
        id="market_monitor_close",
    )

    # 4:30 PM — End of day thesis review
    scheduler.add_job(
        end_of_day_thesis_review,
        CronTrigger(hour=16, minute=30),
        id="eod_thesis_review",
    )

# Trade review: daily at 5 PM, checks trades from 14 and 30 days ago
    scheduler.add_job(
        review_past_trades,
        CronTrigger(hour=17, minute=0),
        id="trade_review",
    )

    # Benchmark: daily at 4:35 PM after market close
    scheduler.add_job(
        update_benchmark,
        CronTrigger(hour=16, minute=35),
        id="benchmark_update",
    )

    scheduler.start()
    logger.info("Scheduler started.")
    logger.info(f"Jobs: intelligence@7:00, briefing@7:40, deep_research@10:00, monitor@9:30-16:00/30min, thesis_review@16:30")

    # Run telegram bot (this blocks and listens for messages)
    app = run_bot()
    logger.info("Telegram bot starting...")
    await app.initialize()
    await app.start()
    await app.updater.start_polling()

    # Keep running
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down...")
        await app.updater.stop()
        await app.stop()
        await app.shutdown()
        scheduler.shutdown()
        knowledge.close()


if __name__ == "__main__":
    asyncio.run(main())
