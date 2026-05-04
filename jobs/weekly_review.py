"""Weekly USDCAD thesis review.

Scheduled: Friday afternoon (e.g. 4:30 PM ET).
Reviews the week's evidence against the current thesis and recommends updates.
"""

import json
import logging
import sys
import os
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.prompts import WEEKLY_REVIEW_PROMPT
from src.db import (
    read_table, execute_sql, full_table_name, update_rows,
    GOLD_SUMMARIES, FX_ALERTS, THESES,
)
from src.market_data import get_fx_quote, get_macro_snapshot, get_fx_history
from src.llm_client import generate

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def weekly_review() -> dict:
    """Review the USDCAD thesis against this week's evidence."""

    now = datetime.now(timezone.utc)
    week_start = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")

    # Current thesis
    theses = read_table(THESES, filters={"pair": "USDCAD"}, limit=1)
    thesis_text = json.dumps(theses[0], default=str) if theses else "No active thesis"

    # This week's FX research
    gold_fqn = full_table_name(GOLD_SUMMARIES)
    fx_sql = f"""
        SELECT broker, summary_text, usdcad_stance, usdcad_forecast, boc_view, fed_view
        FROM {gold_fqn}
        WHERE classification = 'fx' AND date >= '{week_start}'
        ORDER BY date DESC
    """
    weekly_research = execute_sql(fx_sql)
    research_text = "\n\n".join(
        f"[{r.get('broker')} | stance: {r.get('usdcad_stance')}] {r.get('summary_text', '')[:400]}"
        for r in weekly_research
    ) if weekly_research else "No FX research received this week."

    # This week's alerts
    alert_fqn = full_table_name(FX_ALERTS)
    alerts_sql = f"""
        SELECT alert_type, message, severity, created_at
        FROM {alert_fqn}
        WHERE created_at >= '{week_start}'
        ORDER BY created_at DESC
    """
    weekly_alerts = execute_sql(alerts_sql)
    alerts_text = "\n".join(
        f"[{a.get('severity', '').upper()} - {a.get('alert_type')}] {a.get('message', '')}"
        for a in weekly_alerts
    ) if weekly_alerts else "No alerts this week."

    # Market data
    usdcad = get_fx_quote("USDCAD=X")
    macro = get_macro_snapshot()
    market_data = json.dumps({"usdcad": usdcad, "macro": macro}, indent=2)

    # Weekly USDCAD move
    history = get_fx_history("USDCAD=X", period="5d")
    if len(history) >= 2:
        open_price = history[0]["open"]
        close_price = history[-1]["close"]
        weekly_move = f"{open_price:.4f} -> {close_price:.4f} ({((close_price - open_price) / open_price * 100):.2f}%)"
    else:
        weekly_move = "Insufficient data"

    # Generate review
    prompt = WEEKLY_REVIEW_PROMPT.format(
        thesis=thesis_text,
        weekly_research=research_text,
        weekly_alerts=alerts_text,
        market_data=market_data,
        weekly_move=weekly_move,
    )

    review_text = generate(prompt, tier="research")

    log.info(f"Weekly review complete. {len(weekly_research)} research notes, {len(weekly_alerts)} alerts this week.")

    return {
        "date": now.strftime("%Y-%m-%d"),
        "weekly_move": weekly_move,
        "research_count": len(weekly_research),
        "alert_count": len(weekly_alerts),
        "review": review_text,
    }


if __name__ == "__main__":
    result = weekly_review()
    print(json.dumps(result, indent=2))
