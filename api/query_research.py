"""Query research API for Copilot Studio.

Functions that Copilot Studio calls via Databricks SQL endpoint or a wrapper API.
"""

import sys
import os
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.db import execute_sql, full_table_name, GOLD_SUMMARIES


def query_broker_research(
    broker: str = None,
    classification: str = None,
    days: int = 30,
) -> list[dict]:
    """Query gold research summaries with optional filters."""
    fqn = full_table_name(GOLD_SUMMARIES)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

    conditions = [f"date >= '{cutoff}'"]
    if broker:
        conditions.append(f"broker = '{broker}'")
    if classification:
        conditions.append(f"classification = '{classification}'")

    where = " AND ".join(conditions)
    sql = f"""
        SELECT id, broker, classification, date, summary_text,
               usdcad_stance, usdcad_forecast, key_points, created_at
        FROM {fqn}
        WHERE {where}
        ORDER BY date DESC
        LIMIT 50
    """
    return execute_sql(sql)


def get_broker_consensus(classification: str = "fx") -> dict:
    """Get aggregated view of latest stance per broker for a classification."""
    fqn = full_table_name(GOLD_SUMMARIES)

    # Get latest entry per broker
    sql = f"""
        SELECT broker, usdcad_stance, usdcad_forecast, date, summary_text
        FROM {fqn}
        WHERE classification = '{classification}'
          AND usdcad_stance IS NOT NULL
        QUALIFY ROW_NUMBER() OVER (PARTITION BY broker ORDER BY date DESC) = 1
        ORDER BY date DESC
    """
    rows = execute_sql(sql)

    stances = {"bullish_usd": [], "bearish_usd": [], "neutral": []}
    for r in rows:
        stance = r.get("usdcad_stance", "neutral")
        if stance in stances:
            stances[stance].append({
                "broker": r.get("broker"),
                "date": str(r.get("date")),
                "forecast": r.get("usdcad_forecast"),
            })

    total = len(rows)
    return {
        "total_brokers": total,
        "bullish_usd_count": len(stances["bullish_usd"]),
        "bearish_usd_count": len(stances["bearish_usd"]),
        "neutral_count": len(stances["neutral"]),
        "details": stances,
    }


def search_research(query: str) -> list[dict]:
    """Keyword search on summary_text in gold summaries."""
    fqn = full_table_name(GOLD_SUMMARIES)
    escaped = query.replace("'", "''")
    sql = f"""
        SELECT id, broker, classification, date, summary_text, usdcad_stance
        FROM {fqn}
        WHERE LOWER(summary_text) LIKE LOWER('%{escaped}%')
        ORDER BY date DESC
        LIMIT 20
    """
    return execute_sql(sql)


def get_recent_alerts(days: int = 7) -> list[dict]:
    """Get recent FX alerts."""
    from src.db import FX_ALERTS
    fqn = full_table_name(FX_ALERTS)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")

    sql = f"""
        SELECT id, alert_type, pair, message, severity, market_data_json, created_at
        FROM {fqn}
        WHERE created_at >= '{cutoff}'
        ORDER BY created_at DESC
        LIMIT 50
    """
    return execute_sql(sql)
