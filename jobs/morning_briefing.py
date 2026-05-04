"""Morning FX briefing job.

Scheduled: 7:00 AM ET on weekdays.
Produces a comprehensive morning briefing for the portfolio management team.
"""

import json
import logging
import sys
import os
import uuid
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.prompts import MORNING_BRIEFING_PROMPT
from src.db import (
    read_table, write_row, execute_sql, full_table_name,
    GOLD_SUMMARIES, FX_ALERTS, MORNING_BRIEFINGS,
)
from src.market_data import get_fx_quote, get_macro_snapshot, get_fx_news
from src.llm_client import generate, search_web

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def create_morning_briefing() -> dict:
    """Generate and store the morning FX briefing."""

    # Market data
    usdcad = get_fx_quote("USDCAD=X")
    macro = get_macro_snapshot()
    market_data = json.dumps({"usdcad": usdcad, "macro": macro}, indent=2)

    # Recent broker research (last 24 hours)
    yesterday = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")
    fqn = full_table_name(GOLD_SUMMARIES)
    recent_sql = f"""
        SELECT broker, classification, summary_text, usdcad_stance
        FROM {fqn}
        WHERE created_at >= '{yesterday}'
        ORDER BY created_at DESC
    """
    recent_research = execute_sql(recent_sql)
    broker_research_text = "\n\n".join(
        f"[{r.get('broker')} - {r.get('classification')}] {r.get('summary_text', '')[:500]}"
        for r in recent_research
    ) if recent_research else "No new broker research in the last 24 hours."

    # Recent alerts
    alert_fqn = full_table_name(FX_ALERTS)
    alerts_sql = f"""
        SELECT alert_type, pair, message, severity
        FROM {alert_fqn}
        WHERE created_at >= '{yesterday}'
        ORDER BY created_at DESC
    """
    recent_alerts = execute_sql(alerts_sql)
    alerts_text = "\n".join(
        f"[{a.get('severity', '').upper()}] {a.get('message', '')}"
        for a in recent_alerts
    ) if recent_alerts else "No recent alerts."

    # Overnight news
    news_results = search_web("USDCAD Bank of Canada Federal Reserve overnight", count=5)
    news_text = "\n".join(
        f"- {n.get('title', '')}: {n.get('snippet', '')}"
        for n in news_results
    ) if news_results else "No significant overnight news found."

    # Generate briefing
    prompt = MORNING_BRIEFING_PROMPT.format(
        market_data=market_data,
        broker_research=broker_research_text,
        alerts=alerts_text,
        news=news_text,
    )

    briefing_text = generate(prompt, tier="research")

    # Store
    briefing_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc)

    row = {
        "id": briefing_id,
        "date": now.strftime("%Y-%m-%d"),
        "briefing_text": briefing_text,
        "market_snapshot_json": market_data,
        "broker_research_count": len(recent_research),
        "created_at": now.isoformat(),
    }

    write_row(MORNING_BRIEFINGS, row)
    log.info(f"Created morning briefing {briefing_id} with {len(recent_research)} broker notes")

    return {
        "id": briefing_id,
        "date": now.strftime("%Y-%m-%d"),
        "broker_research_count": len(recent_research),
        "briefing": briefing_text,
    }


if __name__ == "__main__":
    result = create_morning_briefing()
    print(json.dumps(result, indent=2))
