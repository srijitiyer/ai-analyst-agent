# Databricks notebook source
# MAGIC %md
# MAGIC # Test Email Ingestion Pipeline
# MAGIC Tests the full bronze -> silver -> gold pipeline with a sample broker email.

# COMMAND ----------

# Cell 1: Create a sample broker research email

import sys
sys.path.insert(0, "/Workspace/Repos/databricks-fx-research")

sample_email = {
    "sender": "fx.strategy@rbc.com",
    "subject": "RBC FX Strategy: USDCAD - BoC Rate Decision Preview",
    "body_html": """
    <html><body>
    <h1>RBC Capital Markets - FX Strategy Update</h1>
    <h2>USDCAD: Bank of Canada Rate Decision Preview</h2>
    <p>We expect the Bank of Canada to hold rates at the upcoming meeting, citing persistent
    core inflation above the 2% target. However, forward guidance is likely to turn more dovish
    as housing market weakness and slowing consumer spending weigh on the outlook.</p>

    <p><strong>USDCAD View: Moderately Bullish USD</strong></p>
    <p>We see USDCAD trading to 1.3850 over the next 3 months, driven by:</p>
    <ul>
        <li>Widening US-Canada 2Y rate differential (currently +85bps, expect +100bps)</li>
        <li>Oil prices stabilizing below $75/bbl, limiting CAD upside</li>
        <li>BoC likely to cut before the Fed, opening rate divergence</li>
        <li>US economic resilience vs Canadian housing-led slowdown</li>
    </ul>

    <p><strong>Fed View:</strong> We expect the Fed to remain on hold through Q2, with a first cut
    in September. Dot plot to show 2 cuts for 2024 vs 3 previously.</p>

    <p><strong>BoC View:</strong> April hold, but July cut increasingly likely. Governor Macklem's
    recent comments suggest the bar for cutting is lower than markets think.</p>

    <p><strong>Hedging Recommendation:</strong> For Canadian corporates with USD receivables,
    we recommend maintaining 60-70% hedge ratio. Consider extending tenor on existing hedges
    given the potential for prolonged USD strength.</p>

    <p>Risk to view: Surprise BoC hawkishness or sharp oil rally above $85.</p>
    </body></html>
    """,
    "body_text": "",
    "attachments": [],
    "received_at": "2024-03-15T14:30:00Z",
}

print("Sample email created")
print(f"  Sender: {sample_email['sender']}")
print(f"  Subject: {sample_email['subject']}")

# COMMAND ----------

# Cell 2: Ingest into bronze layer

from jobs.ingest_email import ingest

ingest_result = ingest(sample_email)
print("Ingest result:", ingest_result)

# COMMAND ----------

# Cell 3: Run parse and classify (bronze -> silver)

from jobs.parse_and_classify import process_unprocessed

parse_results = process_unprocessed()
for r in parse_results:
    print(r)

# COMMAND ----------

# Cell 4: Run summarize (silver -> gold)

from jobs.summarize import summarize_unsummarized

summary_results = summarize_unsummarized()
for r in summary_results:
    print(r)

# COMMAND ----------

# Cell 5: Query the gold table to see the result

import os
catalog = os.getenv("DATABRICKS_CATALOG", "agf_research")
schema = os.getenv("DATABRICKS_SCHEMA", "fx_research")

display(spark.sql(f"""
    SELECT broker, classification, usdcad_stance, usdcad_forecast,
           boc_view, fed_view, hedging_implications, summary_text
    FROM {catalog}.{schema}.gold_research_summaries
    ORDER BY created_at DESC
    LIMIT 5
"""))
