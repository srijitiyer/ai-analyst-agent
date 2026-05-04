# Databricks notebook source
# MAGIC %md
# MAGIC # Explore Research Data
# MAGIC Query and explore stored research across the medallion layers.

# COMMAND ----------

import os
catalog = os.getenv("DATABRICKS_CATALOG", "agf_research")
schema = os.getenv("DATABRICKS_SCHEMA", "fx_research")

# Cell 1: Count records per medallion layer

counts = {}
for table in ["bronze_emails", "silver_parsed_research", "gold_research_summaries"]:
    cnt = spark.sql(f"SELECT COUNT(*) as cnt FROM {catalog}.{schema}.{table}").collect()[0].cnt
    counts[table] = cnt
    print(f"{table}: {cnt} records")

print(f"\nAlso: {spark.sql(f'SELECT COUNT(*) as cnt FROM {catalog}.{schema}.fx_alerts').collect()[0].cnt} alerts")
print(f"      {spark.sql(f'SELECT COUNT(*) as cnt FROM {catalog}.{schema}.morning_briefings').collect()[0].cnt} briefings")

# COMMAND ----------

# Cell 2: Latest gold summaries

display(spark.sql(f"""
    SELECT broker, classification, date, usdcad_stance,
           usdcad_forecast, summary_text
    FROM {catalog}.{schema}.gold_research_summaries
    ORDER BY created_at DESC
    LIMIT 20
"""))

# COMMAND ----------

# Cell 3: Broker consensus - latest stance per broker

display(spark.sql(f"""
    SELECT broker, usdcad_stance, usdcad_forecast, date, boc_view, fed_view
    FROM {catalog}.{schema}.gold_research_summaries
    WHERE classification = 'fx' AND usdcad_stance IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY broker ORDER BY date DESC) = 1
    ORDER BY broker
"""))

# COMMAND ----------

# Cell 4: FX alerts

display(spark.sql(f"""
    SELECT alert_type, pair, severity, message, created_at
    FROM {catalog}.{schema}.fx_alerts
    ORDER BY created_at DESC
    LIMIT 20
"""))

# COMMAND ----------

# Bonus: Classification distribution

display(spark.sql(f"""
    SELECT classification, COUNT(*) as count,
           ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 1) as pct
    FROM {catalog}.{schema}.silver_parsed_research
    WHERE is_broker = TRUE
    GROUP BY classification
    ORDER BY count DESC
"""))
