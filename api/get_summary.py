"""Current USDCAD view endpoint for Copilot Studio."""

import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.db import execute_sql, full_table_name, read_table, THESES, MORNING_BRIEFINGS, FX_ALERTS, GOLD_SUMMARIES
from src.market_data import get_fx_quote, get_macro_snapshot
from api.query_research import get_broker_consensus, get_recent_alerts


def get_current_view() -> dict:
    """Return a comprehensive current USDCAD view.

    Includes: spot rate, macro snapshot, active thesis, broker consensus,
    latest briefing, and recent alerts.
    """

    # Spot rate
    usdcad = get_fx_quote("USDCAD=X")

    # Macro snapshot
    macro = get_macro_snapshot()

    # Active thesis
    theses = read_table(THESES, filters={"pair": "USDCAD"}, limit=1)
    thesis = theses[0] if theses else None

    # Broker consensus
    consensus = get_broker_consensus("fx")

    # Latest morning briefing
    briefing_fqn = full_table_name(MORNING_BRIEFINGS)
    briefing_sql = f"""
        SELECT date, briefing_text, broker_research_count
        FROM {briefing_fqn}
        ORDER BY created_at DESC
        LIMIT 1
    """
    briefing_rows = execute_sql(briefing_sql)
    latest_briefing = briefing_rows[0] if briefing_rows else None

    # Recent alerts (last 7 days)
    alerts = get_recent_alerts(days=7)

    return {
        "usdcad": usdcad,
        "macro_snapshot": macro,
        "thesis": thesis,
        "broker_consensus": consensus,
        "latest_briefing": latest_briefing,
        "recent_alerts": alerts[:10],
    }


if __name__ == "__main__":
    result = get_current_view()
    print(json.dumps(result, indent=2, default=str))
