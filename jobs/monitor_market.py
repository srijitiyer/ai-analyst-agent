"""Market monitoring job.

Scheduled: every 30 minutes during market hours (8 AM - 5 PM ET).
Watches for significant moves in USDCAD, DXY, and oil.
"""

import json
import logging
import sys
import os
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.settings import THRESHOLDS
from config.prompts import MONITOR_PROMPT
from src.db import (
    read_table, write_row, execute_sql, full_table_name,
    FX_ALERTS, THESES, CONFIG,
)
from src.market_data import get_fx_quote, get_macro_snapshot
from src.llm_client import generate_json, search_web

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def _get_config(key: str) -> str | None:
    rows = read_table(CONFIG, filters={"key": key})
    return rows[0]["value"] if rows else None


def _set_config(key: str, value: str):
    fqn = full_table_name(CONFIG)
    existing = _get_config(key)
    if existing is not None:
        execute_sql(f"UPDATE {fqn} SET value = '{value}' WHERE key = '{key}'")
    else:
        write_row(CONFIG, {"key": key, "value": value})


def monitor() -> dict:
    """Check market data for significant moves and generate alerts."""

    # Current data
    usdcad = get_fx_quote("USDCAD=X")
    macro = get_macro_snapshot()

    current = {
        "USDCAD": usdcad.get("spot"),
        "DXY": macro.get("DXY", {}).get("value"),
        "WTI": macro.get("WTI", {}).get("value"),
    }

    # Last known values
    last_raw = _get_config("monitor_last_values")
    last = json.loads(last_raw) if last_raw else {}

    # Save current values for next check
    _set_config("monitor_last_values", json.dumps(current))

    if not last:
        log.info("First monitoring run - storing baseline values")
        return {"status": "baseline_set", "values": current}

    # Check thresholds
    triggered = {}
    for key, threshold in THRESHOLDS.items():
        cur = current.get(key)
        prev = last.get(key)
        if cur and prev and prev != 0:
            change = abs(cur - prev) / prev
            if change >= threshold:
                triggered[key] = {
                    "previous": prev,
                    "current": cur,
                    "change_pct": round(change * 100, 3),
                    "threshold_pct": round(threshold * 100, 3),
                }

    if not triggered:
        log.info("No significant moves detected")
        return {"status": "no_triggers", "values": current}

    log.info(f"Triggered on: {list(triggered.keys())}")

    # Get current thesis
    theses = read_table(THESES, filters={"pair": "USDCAD"}, limit=1)
    thesis_text = json.dumps(theses[0], default=str) if theses else "No active thesis"

    # Search for relevant news
    news = search_web("USDCAD CAD USD Bank of Canada Federal Reserve breaking", count=5)
    news_text = "\n".join(
        f"- {n.get('title', '')}: {n.get('snippet', '')}"
        for n in news
    ) if news else "No recent news found."

    # LLM assessment
    market_changes = json.dumps(triggered, indent=2)
    prompt = MONITOR_PROMPT.format(
        market_changes=market_changes,
        thesis=thesis_text,
        news=news_text,
    )

    assessment = generate_json(prompt, tier="monitor")

    # Store alert
    alert_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    alert_row = {
        "id": alert_id,
        "alert_type": assessment.get("alert_type", "price_move"),
        "pair": "USDCAD",
        "message": assessment.get("message", ""),
        "severity": assessment.get("severity", "medium"),
        "market_data_json": json.dumps({"triggered": triggered, "full": current}),
        "created_at": now,
    }

    write_row(FX_ALERTS, alert_row)
    log.info(f"Created alert {alert_id}: {assessment.get('severity')} - {assessment.get('alert_type')}")

    return {
        "status": "alert_created",
        "alert_id": alert_id,
        "triggered": triggered,
        "assessment": assessment,
    }


if __name__ == "__main__":
    result = monitor()
    print(json.dumps(result, indent=2))
