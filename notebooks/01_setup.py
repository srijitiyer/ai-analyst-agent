# Databricks notebook source
# MAGIC %md
# MAGIC # AGF FX Research Agent - Setup
# MAGIC Run this notebook once to create all Delta tables and seed the broker list.

# COMMAND ----------

# Cell 1: Create all Delta tables

import os

catalog = os.getenv("DATABRICKS_CATALOG", "agf_research")
schema = os.getenv("DATABRICKS_SCHEMA", "fx_research")

sql_path = os.path.join(os.path.dirname(os.getcwd()), "setup", "create_tables.sql")
# If running from the repo root in Databricks:
for path in [sql_path, "/Workspace/Repos/databricks-fx-research/setup/create_tables.sql", "setup/create_tables.sql"]:
    try:
        with open(path, "r") as f:
            raw_sql = f.read()
        break
    except FileNotFoundError:
        raw_sql = None

if raw_sql is None:
    raise FileNotFoundError("Could not find create_tables.sql - check repo path")

# Substitute placeholders
raw_sql = raw_sql.replace("${catalog}", catalog).replace("${schema}", schema)

# Execute each statement
for stmt in raw_sql.split(";"):
    stmt = stmt.strip()
    if stmt and not stmt.startswith("--"):
        print(f"Executing: {stmt[:80]}...")
        spark.sql(stmt)

print(f"\nAll tables created in {catalog}.{schema}")

# COMMAND ----------

# Cell 2: Seed broker list

import sys
sys.path.insert(0, "/Workspace/Repos/databricks-fx-research")

from setup.seed_brokers import seed_brokers
seed_brokers()

# COMMAND ----------

# Cell 3: Verify tables

display(spark.sql(f"SHOW TABLES IN {catalog}.{schema}"))

# COMMAND ----------

# Quick sanity check - count rows in each table
tables = [
    "bronze_emails",
    "silver_parsed_research",
    "gold_research_summaries",
    "theses",
    "fx_alerts",
    "morning_briefings",
    "broker_list",
    "config",
]

for t in tables:
    count = spark.sql(f"SELECT COUNT(*) as cnt FROM {catalog}.{schema}.{t}").collect()[0].cnt
    print(f"  {t}: {count} rows")
