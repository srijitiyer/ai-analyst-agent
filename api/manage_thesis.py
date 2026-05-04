"""CRUD operations for FX thesis management."""

import json
import sys
import os
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.db import read_table, write_row, execute_sql, full_table_name, THESES


def get_thesis(pair: str = "USDCAD") -> dict | None:
    """Get the current thesis for a pair."""
    rows = read_table(THESES, filters={"pair": pair}, limit=1)
    return rows[0] if rows else None


def set_thesis(
    pair: str,
    stance: str,
    bull_case: str,
    bear_case: str,
    target_rate: float,
    key_catalyst: str,
    hedge_recommendation: str,
    timeframe: str,
) -> dict:
    """Create or update the thesis for a pair.

    If a thesis already exists for this pair, it is replaced.
    """
    now = datetime.now(timezone.utc).isoformat()
    fqn = full_table_name(THESES)

    existing = get_thesis(pair)
    if existing:
        execute_sql(f"DELETE FROM {fqn} WHERE pair = '{pair}'")

    row = {
        "pair": pair,
        "stance": stance,
        "bull_case": bull_case,
        "bear_case": bear_case,
        "target_rate": target_rate,
        "key_catalyst": key_catalyst,
        "hedge_recommendation": hedge_recommendation,
        "timeframe": timeframe,
        "created_at": existing.get("created_at", now) if existing else now,
        "updated_at": now,
    }

    write_row(THESES, row)
    return row


def delete_thesis(pair: str = "USDCAD") -> bool:
    """Delete the thesis for a pair. Returns True if a thesis was deleted."""
    fqn = full_table_name(THESES)
    existing = get_thesis(pair)
    if not existing:
        return False
    execute_sql(f"DELETE FROM {fqn} WHERE pair = '{pair}'")
    return True


if __name__ == "__main__":
    thesis = get_thesis()
    if thesis:
        print(json.dumps(thesis, indent=2, default=str))
    else:
        print("No active USDCAD thesis")
