"""Gold layer: summarize classified research with LLM.

Scheduled job - runs after parse_and_classify.
Reads unsummarized silver records, generates structured summaries, writes to gold.
"""

import json
import logging
import sys
import os
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.prompts import SUMMARIZE_FX_PROMPT, SUMMARIZE_GENERAL_PROMPT
from src.db import (
    read_table, write_row, update_rows,
    SILVER_PARSED, GOLD_SUMMARIES,
)
from src.llm_client import generate_json

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def summarize_unsummarized():
    """Find unsummarized silver records and generate gold summaries."""
    unsummarized = read_table(SILVER_PARSED, filters={"summarized": False})
    log.info(f"Found {len(unsummarized)} unsummarized records")

    results = []
    for record in unsummarized:
        try:
            result = summarize_one(record)
            results.append(result)
        except Exception as e:
            log.error(f"Failed to summarize {record.get('id')}: {e}")
            results.append({"id": record.get("id"), "status": "error", "error": str(e)})

    return results


def summarize_one(record: dict) -> dict:
    """Generate a structured summary for a single silver record."""
    silver_id = record["id"]
    broker = record.get("broker", "Unknown")
    classification = record.get("classification", "other")
    text = record.get("extracted_text", "")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if classification == "fx":
        prompt = SUMMARIZE_FX_PROMPT.format(
            broker=broker, date=today, content=text[:8000],
        )
    else:
        prompt = SUMMARIZE_GENERAL_PROMPT.format(
            broker=broker, date=today,
            classification=classification, content=text[:8000],
        )

    summary = generate_json(prompt, tier="research")

    gold_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    gold_row = {
        "id": gold_id,
        "silver_id": silver_id,
        "broker": broker,
        "classification": classification,
        "date": today,
        "summary_json": json.dumps(summary),
        "usdcad_stance": summary.get("usdcad_stance") if classification == "fx" else None,
        "usdcad_forecast": summary.get("usdcad_forecast") if classification == "fx" else None,
        "boc_view": summary.get("boc_view") if classification == "fx" else None,
        "fed_view": summary.get("fed_view") if classification == "fx" else None,
        "hedging_implications": summary.get("hedging_implications") if classification == "fx" else None,
        "key_points": summary.get("key_points") or summary.get("key_drivers", []),
        "summary_text": summary.get("summary", ""),
        "created_at": now,
    }

    write_row(GOLD_SUMMARIES, gold_row)
    update_rows(SILVER_PARSED, {"summarized": True}, {"id": silver_id})

    log.info(f"Summarized {silver_id} ({broker} / {classification}) -> {gold_id}")

    return {
        "silver_id": silver_id,
        "gold_id": gold_id,
        "status": "summarized",
        "classification": classification,
        "broker": broker,
    }


if __name__ == "__main__":
    results = summarize_unsummarized()
    for r in results:
        print(r)
