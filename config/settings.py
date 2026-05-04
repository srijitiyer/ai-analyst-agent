import os
from dotenv import load_dotenv

load_dotenv()

# FX pairs
FX_PAIRS = {
    "USDCAD": "US Dollar / Canadian Dollar",
}

# Macro tickers (yfinance symbols)
MACRO_TICKERS = {
    "DXY": "DX-Y.NYB",
    "US_2Y": "^IRX",       # 13-week T-bill as proxy; 2Y not on yfinance
    "US_10Y": "^TNX",
    "CA_2Y": "CA02Y=RR",
    "CA_10Y": "CA10Y=RR",
    "WTI": "CL=F",
    "GOLD": "GC=F",
    "SPX": "^GSPC",
    "TSX": "^GSPTSE",
}

# Broker domain -> name mapping
BROKER_DOMAINS = {
    "rbc.com": "RBC Capital Markets",
    "td.com": "TD Securities",
    "bmo.com": "BMO Capital Markets",
    "scotiabank.com": "Scotiabank GBM",
    "cibc.com": "CIBC Capital Markets",
    "nbf.ca": "National Bank Financial",
    "gs.com": "Goldman Sachs",
    "jpmorgan.com": "JP Morgan",
    "barclays.com": "Barclays",
    "citi.com": "Citi",
    "ms.com": "Morgan Stanley",
    "ubs.com": "UBS",
}

# Classification categories
CLASSIFICATIONS = [
    "fx",
    "equities",
    "fixed_income",
    "macro",
    "credit",
    "commodities",
    "other",
]

# Azure OpenAI
AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "")
AZURE_OPENAI_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "")
AZURE_OPENAI_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")

MODEL_RESEARCH = os.getenv("AZURE_OPENAI_DEPLOYMENT_RESEARCH", "gpt-4o")
MODEL_MONITOR = os.getenv("AZURE_OPENAI_DEPLOYMENT_MONITOR", "gpt-4o-mini")
MODEL_EXTRACT = os.getenv("AZURE_OPENAI_DEPLOYMENT_EXTRACT", "gpt-4o-mini")

TOKEN_LIMITS = {
    "research": 4096,
    "monitor": 2048,
    "extract": 2048,
}

# Bing Search
BING_SEARCH_API_KEY = os.getenv("BING_SEARCH_API_KEY", "")
BING_SEARCH_ENDPOINT = "https://api.bing.microsoft.com/v7.0/search"

# Databricks
DATABRICKS_CATALOG = os.getenv("DATABRICKS_CATALOG", "agf_research")
DATABRICKS_SCHEMA = os.getenv("DATABRICKS_SCHEMA", "fx_research")

DATABRICKS_HOST = os.getenv("DATABRICKS_HOST", "")
DATABRICKS_HTTP_PATH = os.getenv("DATABRICKS_HTTP_PATH", "")
DATABRICKS_TOKEN = os.getenv("DATABRICKS_TOKEN", "")

# Monitoring thresholds (fractional, e.g. 0.005 = 0.5%)
THRESHOLDS = {
    "USDCAD": 0.005,
    "DXY": 0.005,
    "WTI": 0.03,
}
