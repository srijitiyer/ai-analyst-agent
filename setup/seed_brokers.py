"""Seed the broker_list table with known broker domains."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.settings import BROKER_DOMAINS
from src.db import write_rows, BROKER_LIST, execute_sql, full_table_name


def seed_brokers():
    # Clear existing rows
    execute_sql(f"DELETE FROM {full_table_name(BROKER_LIST)} WHERE 1=1")

    rows = [
        {"domain": domain, "broker_name": name, "active": True}
        for domain, name in BROKER_DOMAINS.items()
    ]
    write_rows(BROKER_LIST, rows)
    print(f"Seeded {len(rows)} brokers into {full_table_name(BROKER_LIST)}")


if __name__ == "__main__":
    seed_brokers()
