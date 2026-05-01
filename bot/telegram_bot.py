import asyncio
import anthropic
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from config import (
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
    ANTHROPIC_API_KEY, CHAT_MODEL, MAX_CHAT_TOKENS, COVERAGE_UNIVERSE,
)
from agent.memory import KnowledgeStore
from agent.researcher import ResearchEngine
from agent.portfolio_manager import PortfolioManager

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
knowledge = KnowledgeStore()
researcher = ResearchEngine(knowledge)
portfolio = PortfolioManager(knowledge)

CHAT_SYSTEM = """You are an AI equity research analyst covering Consumer Staples.
You have a knowledge base of your prior research. Use it to answer questions.
Be concise and direct — the user is reading on a phone.
If you don't have info on something, say so honestly.
When discussing stocks, always mention your conviction level and key risks.
If the user has an investment thesis on a stock, reference it and evaluate whether recent developments support or challenge it.
"""


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Consumer Staples Analyst Bot ready.\n\n"
        "Commands:\n"
        "/briefing — Today's market briefing\n"
        "/research TICKER — Deep dive on a stock\n"
        "/model TICKER — Latest valuation model\n"
        "/universe — Coverage list\n"
        "/thesis — View all theses\n"
        "/setthesis TICKER — Set thesis (interactive)\n"
        "/viewthesis TICKER — View thesis for a stock\n"
        "/deletethesis TICKER — Remove a thesis\n"
        "/alerts — Unacknowledged alerts\n\n"
	"/portfolio — View portfolio\n"
        "/trade — Run trading session\n"
        "/earnings — Upcoming earnings dates\n"
        "Or just ask me anything about consumer staples."
    )


async def universe_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = [f"• {t}: {n}" for t, n in COVERAGE_UNIVERSE.items()]
    await update.message.reply_text("Coverage Universe:\n" + "\n".join(lines))


async def research_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /research PG")
        return
    ticker = args[0].upper()
    if ticker not in COVERAGE_UNIVERSE:
        await update.message.reply_text(f"{ticker} not in coverage. Use /universe to see list.")
        return

    await update.message.reply_text(f"Researching {ticker}... (1-2 min)")
    try:
        import asyncio
        analysis = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, researcher.research_company, ticker, COVERAGE_UNIVERSE[ticker]),
            timeout=500
        )
        for i in range(0, len(analysis), 4000):
            await update.message.reply_text(analysis[i:i+4000])
    except asyncio.TimeoutError:
        await update.message.reply_text(f"⚠️ Research on {ticker} timed out. Try again.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error researching {ticker}: {str(e)[:300]}")

async def model_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /model PG")
        return
    ticker = args[0].upper()
    model = knowledge.get_latest_model(ticker)
    if model:
        msg = (
            f"Latest {model['model_type'].upper()} for {ticker}\n"
            f"Fair Value: ${model['fair_value']:.2f}\n"
            f"Current: ${model['current_price']:.2f}\n"
            f"Upside: {model['upside_pct']:.1f}%\n"
            f"Date: {model['created_at'][:10]}"
        )
    else:
        msg = f"No model found for {ticker}. Run /research {ticker} first."
    await update.message.reply_text(msg)


# --- Thesis Commands ---

async def setthesis_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set investment thesis. Usage: /setthesis KO bull|bear|neutral"""
    args = context.args
    if not args or len(args) < 2:
        await update.message.reply_text(
            "Usage: /setthesis TICKER STANCE\n\n"
            "Example:\n"
            '/setthesis KO bull\n\n'
            "Then I'll ask you for details.\n"
            "Stance options: bull, bear, neutral"
        )
        return

    ticker = args[0].upper()
    stance = args[1].lower()

    if ticker not in COVERAGE_UNIVERSE:
        await update.message.reply_text(f"{ticker} not in coverage. Use /universe to see list.")
        return

    if stance not in ("bull", "bear", "neutral"):
        await update.message.reply_text("Stance must be: bull, bear, or neutral")
        return

    # Store ticker and stance in user context for follow-up
    context.user_data["pending_thesis"] = {"ticker": ticker, "stance": stance, "step": "bull_case"}
    await update.message.reply_text(
        f"Setting {stance.upper()} thesis for {ticker}.\n\n"
        "What's your bull case? (one message)"
    )


async def viewthesis_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """View thesis for a specific ticker."""
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /viewthesis KO")
        return

    ticker = args[0].upper()
    thesis = knowledge.get_thesis(ticker)
    if not thesis:
        await update.message.reply_text(f"No thesis set for {ticker}. Use /setthesis {ticker} bull|bear|neutral")
        return

    msg = f"📋 Your Thesis for {ticker}\n\n"
    msg += f"Stance: {thesis['stance'].upper()}\n"
    msg += f"Bull: {thesis['bull_case']}\n"
    msg += f"Bear: {thesis['bear_case']}\n"
    if thesis['target_price']:
        msg += f"Target: ${thesis['target_price']:.2f}\n"
    if thesis['stop_loss']:
        msg += f"Stop Loss: ${thesis['stop_loss']:.2f}\n"
    if thesis['key_catalyst']:
        msg += f"Catalyst: {thesis['key_catalyst']}\n"
    if thesis['timeframe']:
        msg += f"Timeframe: {thesis['timeframe']}\n"
    msg += f"\nLast updated: {thesis['updated_at'][:10]}"

    await update.message.reply_text(msg)


async def alltheses_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """View all theses."""
    theses = knowledge.get_all_theses()
    if not theses:
        await update.message.reply_text("No theses set yet. Use /setthesis TICKER bull|bear|neutral")
        return

    msg = "📋 All Investment Theses:\n\n"
    for t in theses:
        icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(t["stance"], "⚪")
        target = f" → ${t['target_price']:.2f}" if t["target_price"] else ""
        msg += f"{icon} {t['ticker']} ({t['stance'].upper()}){target}\n"
        msg += f"   Bull: {t['bull_case'][:80]}\n"
        msg += f"   Bear: {t['bear_case'][:80]}\n\n"

    await update.message.reply_text(msg)


async def deletethesis_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Delete a thesis."""
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /deletethesis KO")
        return

    ticker = args[0].upper()
    thesis = knowledge.get_thesis(ticker)
    if not thesis:
        await update.message.reply_text(f"No thesis found for {ticker}.")
        return

    knowledge.delete_thesis(ticker)
    await update.message.reply_text(f"Deleted thesis for {ticker}.")


async def portfolio_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show portfolio summary."""
    portfolio.refresh_prices()
    summary = portfolio.get_portfolio_summary()
    for i in range(0, len(summary), 4000):
        await update.message.reply_text(summary[i:i+4000])


async def trade_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Run a trading session with timeout protection."""
    await update.message.reply_text("Running trading session... (1-2 min)")
    try:
        import asyncio
        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(None, portfolio.run_trading_session),
            timeout=180  # 3 minute timeout
        )

        msg_parts = []
        if result["market_outlook"]:
            msg_parts.append(f"📈 Market Outlook: {result['market_outlook']}")

        if result["executed"]:
            msg_parts.append(f"\n🔔 TRADES EXECUTED:")
            for t in result["executed"]:
                icon = "🟢" if t["action"] == "BUY" else "🔴"
                msg_parts.append(f"{icon} {t['action']} {t['shares']} {t['ticker']} @ ${t['price']:.2f}")
                msg_parts.append(f"   {t['rationale']}")
        else:
            msg_parts.append(f"\nNo trades executed.")
            if result.get("hold_rationale"):
                msg_parts.append(f"Reason: {result['hold_rationale'][:300]}")

        msg_parts.append(f"\n{portfolio.get_portfolio_summary()}")

        msg = "\n".join(msg_parts)
        for i in range(0, len(msg), 4000):
            await update.message.reply_text(msg[i:i+4000])

    except asyncio.TimeoutError:
        await update.message.reply_text("⚠️ Trading session timed out. Try again or check logs.")
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)[:300]}")


async def earnings_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show upcoming earnings for coverage universe."""
    from data.fetchers import EarningsCalendar
    ec = EarningsCalendar()
    upcoming = ec.get_all_upcoming(list(COVERAGE_UNIVERSE.keys()), days_ahead=30)

    if upcoming:
        msg = "📅 UPCOMING EARNINGS (next 30 days):\n\n"
        for e in upcoming:
            urgency = "🔴" if e["days_until"] <= 3 else "🟡" if e["days_until"] <= 7 else "🟢"
            msg += f"{urgency} {e['ticker']}: {e['date']} ({e['days_until']} days)\n"
    else:
        msg = "No earnings scheduled in the next 30 days for your coverage universe."

    await update.message.reply_text(msg)

async def chat_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Free-form Q&A — also handles thesis setup flow."""
    user_msg = update.message.text

    # Check if we're in a thesis setup flow
    pending = context.user_data.get("pending_thesis")
    if pending:
        step = pending["step"]
        ticker = pending["ticker"]

        if step == "bull_case":
            pending["bull_case"] = user_msg
            pending["step"] = "bear_case"
            await update.message.reply_text("Got it. Now what's your bear case?")
            return

        elif step == "bear_case":
            pending["bear_case"] = user_msg
            pending["step"] = "target"
            await update.message.reply_text("Target price? (just the number, or 'skip')")
            return

        elif step == "target":
            if user_msg.lower() == "skip":
                pending["target_price"] = None
            else:
                try:
                    pending["target_price"] = float(user_msg.replace("$", ""))
                except ValueError:
                    pending["target_price"] = None
            pending["step"] = "stop_loss"
            await update.message.reply_text("Stop loss price? (number or 'skip')")
            return

        elif step == "stop_loss":
            if user_msg.lower() == "skip":
                pending["stop_loss"] = None
            else:
                try:
                    pending["stop_loss"] = float(user_msg.replace("$", ""))
                except ValueError:
                    pending["stop_loss"] = None
            pending["step"] = "catalyst"
            await update.message.reply_text("Key catalyst to watch? (or 'skip')")
            return

        elif step == "catalyst":
            if user_msg.lower() == "skip":
                pending["key_catalyst"] = None
            else:
                pending["key_catalyst"] = user_msg
            pending["step"] = "timeframe"
            await update.message.reply_text("Investment timeframe? (e.g. '6 months', '1 year', or 'skip')")
            return

        elif step == "timeframe":
            if user_msg.lower() == "skip":
                pending["timeframe"] = None
            else:
                pending["timeframe"] = user_msg

            # Save the thesis
            knowledge.set_thesis(
                ticker=ticker,
                stance=pending["stance"],
                bull_case=pending["bull_case"],
                bear_case=pending["bear_case"],
                target_price=pending.get("target_price"),
                key_catalyst=pending.get("key_catalyst"),
                stop_loss=pending.get("stop_loss"),
                timeframe=pending.get("timeframe"),
            )

            # Clear pending state
            del context.user_data["pending_thesis"]

            icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(pending["stance"], "⚪")
            msg = f"{icon} Thesis saved for {ticker}!\n\n"
            msg += f"Stance: {pending['stance'].upper()}\n"
            msg += f"Bull: {pending['bull_case']}\n"
            msg += f"Bear: {pending['bear_case']}\n"
            if pending.get("target_price"):
                msg += f"Target: ${pending['target_price']:.2f}\n"
            if pending.get("stop_loss"):
                msg += f"Stop: ${pending['stop_loss']:.2f}\n"
            if pending.get("key_catalyst"):
                msg += f"Catalyst: {pending['key_catalyst']}\n"
            if pending.get("timeframe"):
                msg += f"Timeframe: {pending['timeframe']}\n"
            msg += "\nI'll monitor news against this thesis daily."

            await update.message.reply_text(msg)
            return

    # Normal Q&A flow
    # Detect if user is asking about a specific ticker
    mentioned_tickers = [t for t in COVERAGE_UNIVERSE if t in user_msg.upper()]
    ticker_context = ""
    for t in mentioned_tickers[:2]:  # Max 2 tickers for context
        ticker_context += knowledge.build_context(t) + "\n\n"

    if not ticker_context:
        ticker_context = knowledge.build_context()  # General overview

    response = client.messages.create(
        model=CHAT_MODEL,
        max_tokens=MAX_CHAT_TOKENS,
        system=CHAT_SYSTEM + f"\n\n## Your Research Knowledge Base\n{ticker_context}",
        messages=[{"role": "user", "content": user_msg}],
        tools=[{"type": "web_search_20250305", "name": "web_search"}],
    )

    # Extract text from response (may have multiple content blocks with web search)
    reply_parts = []
    for block in response.content:
        if hasattr(block, "text"):
            reply_parts.append(block.text)
    reply = "\n".join(reply_parts) if reply_parts else "Sorry, I couldn't generate a response."
    for i in range(0, len(reply), 4000):
        await update.message.reply_text(reply[i:i+4000])

async def handle_news(update, context):
    """Force a news check for a specific ticker."""
    if str(update.effective_chat.id) != TELEGRAM_CHAT_ID:
        return
    if not context.args:
        await update.message.reply_text("Usage: /news TICKER")
        return
    ticker = context.args[0].upper()
    if ticker not in COVERAGE_UNIVERSE:
        await update.message.reply_text(f"{ticker} is not in coverage universe.")
        return
    await update.message.reply_text(f"Checking news for {ticker}...")
    try:
        import anthropic
        from agent.memory import KnowledgeStore
        knowledge = KnowledgeStore()
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        thesis = knowledge.get_thesis(ticker)
        thesis_text = ""
        if thesis:
            thesis_text = f"\nCurrent thesis: {thesis.get('stance', 'N/A')} - Bull: {thesis.get('bull_case', 'N/A')} | Bear: {thesis.get('bear_case', 'N/A')}"
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=2048,
            tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}],
            messages=[{
                "role": "user",
                "content": f"""Search for the latest news on {ticker} ({COVERAGE_UNIVERSE[ticker]}) from today and the past 24 hours.
{thesis_text}

Report:
1. Any earnings results or guidance updates
2. Analyst upgrades/downgrades or price target changes
3. Material events (M&A, CEO changes, product news)
4. How any news impacts the investment thesis

If nothing material, say so. Be concise. No tables."""
            }],
        )
        result = ""
        for block in response.content:
            if hasattr(block, "text") and block.text:
                result += block.text
        if result:
            result = f"📰 News check for {ticker}:\n\n{result}"
            await update.message.reply_text(result[:4000])
            knowledge.add_note(ticker, "news_digest", result[:2000], source="manual_news_check", importance="medium")
        else:
            await update.message.reply_text(f"No news found for {ticker}.")
    except Exception as e:
        await update.message.reply_text(f"Error: {str(e)}")

# --- Proactive messaging (called by scheduler) ---
async def send_telegram_message(text):
    """Send a message to you proactively (briefings, alerts)."""
    from telegram import Bot
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    for i in range(0, len(text), 4000):
        await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=text[i:i+4000])


def run_bot():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("universe", universe_cmd))
    app.add_handler(CommandHandler("research", research_cmd))
    app.add_handler(CommandHandler("model", model_cmd))
    app.add_handler(CommandHandler("setthesis", setthesis_cmd))
    app.add_handler(CommandHandler("viewthesis", viewthesis_cmd))
    app.add_handler(CommandHandler("thesis", alltheses_cmd))
    app.add_handler(CommandHandler("deletethesis", deletethesis_cmd))
    app.add_handler(CommandHandler("portfolio", portfolio_cmd))
    app.add_handler(CommandHandler("trade", trade_cmd))
    app.add_handler(CommandHandler("earnings", earnings_cmd))
    app.add_handler(CommandHandler("news", handle_news))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_handler))
    return app
