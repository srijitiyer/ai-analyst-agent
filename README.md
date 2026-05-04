# AGF FX Research Agent - Databricks

Ingests broker research emails about FX (primarily USDCAD for hedging), stores them in a medallion architecture on Databricks, and makes the research queryable via Copilot Studio in Teams.

## Architecture

- **Bronze**: Raw email data from Power Automate
- **Silver**: Parsed + classified research (LLM classification)
- **Gold**: Summarized + queryable (structured summaries, FX stances, forecasts)

## Setup

1. Add this repo to Databricks via **Repos** (Settings > Git integration > Add repo)
2. Open and run `notebooks/01_setup.py` to create all Delta tables
3. Configure environment variables in your Databricks cluster or job:
   - `AZURE_OPENAI_ENDPOINT` - Azure OpenAI endpoint URL
   - `AZURE_OPENAI_API_KEY` - Azure OpenAI API key
   - `AZURE_OPENAI_API_VERSION` - API version (default: 2024-02-01)
   - `AZURE_OPENAI_DEPLOYMENT_RESEARCH` - GPT-4o deployment name
   - `AZURE_OPENAI_DEPLOYMENT_MONITOR` - GPT-4o-mini deployment name
   - `BING_SEARCH_API_KEY` - Bing Search API key
   - `DATABRICKS_CATALOG` - Unity Catalog name (default: agf_research)
   - `DATABRICKS_SCHEMA` - Schema name (default: fx_research)
4. Set up Databricks Jobs:
   - `jobs/parse_and_classify.py` - every 15 min
   - `jobs/summarize.py` - every 15 min (after parse)
   - `jobs/morning_briefing.py` - 7:00 AM ET weekdays
   - `jobs/monitor_market.py` - every 30 min during market hours (8 AM - 5 PM ET)
   - `jobs/weekly_review.py` - Friday 4:30 PM ET
5. Connect Copilot Studio to the API layer via Databricks SQL endpoint or wrapper API

## Email Ingestion

Power Automate sends emails to `jobs/ingest_email.py` via Databricks REST API or a webhook wrapper. The job accepts JSON with: sender, subject, body_html, body_text, attachments, received_at.

## Querying

Copilot Studio calls functions in `api/` to:
- Query broker research by broker, classification, date range
- Get current USDCAD view (spot, thesis, broker consensus)
- Search research notes
- Manage FX thesis (stance, targets, hedge recommendation)
