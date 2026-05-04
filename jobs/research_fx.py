"""On-demand USDCAD research report.

Triggered by Copilot Studio via API. Produces a comprehensive 10-section
USDCAD research report combining market data, broker consensus, and web search.
"""

import json
import logging
import sys
import os
import uuid
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.prompts import RESEARCH_FX_PROMPT
from src.db import (
    read_table, write_row, execute_sql, full_table_name,
    GOLD_SUMMARIES, THESES,
)
from src.market_data import get_fx_quote, get_macro_snapshot
from src.llm_client import generate, search_web

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def research_usdcad() -> dict:
    """Generate a comprehensive USDCAD research report."""

    now = datetime.now(timezone.utc)
    thirty_days_ago = (now - timedelta(days=30)).strftime("%Y-%m-%d")

    # Market data
    usdcad = get_fx_quote("USDCAD=X")
    macro = get_macro_snapshot()
    market_data = json.dumps({"usdcad": usdcad, "macro": macro}, indent=2)

    # Broker consensus from gold table
    gold_fqn = full_table_name(GOLD_SUMMARIES)
    consensus_sql = f"""
        SELECT broker, usdcad_stance, usdcad_forecast, summary_text, date
        FROM {gold_fqn}
        WHERE classification = 'fx' AND date >= '{thirty_days_ago}'
        ORDER BY date DESC
    """
    broker_data = execute_sql(consensus_sql)

    # Build consensus summary
    stances = {"bullish_usd": [], "bearish_usd": [], "neutral": []}
    for b in broker_data:
        stance = b.get("usdcad_stance", "neutral")
        if stance in stances:
            stances[stance].append(b.get("broker", "Unknown"))
    consensus_text = (
        f"Bullish USD ({len(stances['bullish_usd'])}): {', '.join(stances['bullish_usd']) or 'none'}\n"
        f"Bearish USD ({len(stances['bearish_usd'])}): {', '.join(stances['bearish_usd']) or 'none'}\n"
        f"Neutral ({len(stances['neutral'])}): {', '.join(stances['neutral']) or 'none'}"
    )

    # Recent research text
    recent_text = "\n\n".join(
        f"[{b.get('broker')} - {b.get('date')}] {b.get('summary_text', '')[:300]}"
        for b in broker_data[:10]
    ) if broker_data else "No recent broker research available."

    # Web search
    searches = [
        "USDCAD outlook forecast",
        "Bank of Canada interest rate decision",
        "Federal Reserve monetary policy",
        "Canada terms of trade oil CAD",
    ]
    web_results = []
    for q in searches:
        results = search_web(q, count=3)
        web_results.extend(results)
    web_text = "\n".join(
        f"- [{r.get('title', '')}] {r.get('snippet', '')}"
        for r in web_results
    ) if web_results else "No web results available."

    # Current thesis
    theses = read_table(THESES, filters={"pair": "USDCAD"}, limit=1)
    thesis_text = json.dumps(theses[0], default=str) if theses else "No active thesis"

    # Generate report
    prompt = RESEARCH_FX_PROMPT.format(
        market_data=market_data,
        broker_consensus=consensus_text,
        recent_research=recent_text,
        web_results=web_text,
        current_thesis=thesis_text,
    )

    report = generate(prompt, tier="research")

    # Store in gold as independent research
    gold_id = str(uuid.uuid4())
    gold_row = {
        "id": gold_id,
        "silver_id": None,
        "broker": "AGF Internal",
        "classification": "fx_independent",
        "date": now.strftime("%Y-%m-%d"),
        "summary_json": json.dumps({
            "type": "independent_research",
            "market_data": {"usdcad": usdcad},
            "broker_consensus": stances,
        }),
        "usdcad_stance": None,
        "usdcad_forecast": None,
        "boc_view": None,
        "fed_view": None,
        "hedging_implications": None,
        "key_points": [],
        "summary_text": report,
        "created_at": now.isoformat(),
    }

    write_row(GOLD_SUMMARIES, gold_row)
    log.info(f"Created independent USDCAD research report {gold_id}")

    return {
        "id": gold_id,
        "date": now.strftime("%Y-%m-%d"),
        "report": report,
        "broker_count": len(broker_data),
        "consensus": stances,
    }


if __name__ == "__main__":
    result = research_usdcad()
    print(json.dumps(result, indent=2))
