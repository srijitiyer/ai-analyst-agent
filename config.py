import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
EMAIL_SMTP_HOST = os.getenv("EMAIL_SMTP_HOST", "smtp-mail.outlook.com")
EMAIL_SMTP_PORT = int(os.getenv("EMAIL_SMTP_PORT", "587"))
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "")
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY")

COVERAGE_UNIVERSE = {
    # Beverages
    "KO": "Coca-Cola",
    "PEP": "PepsiCo",
    "MNST": "Monster Beverage",
    "STZ": "Constellation Brands",
    "KDP": "Keurig Dr Pepper",
    "CELH": "Celsius Holdings",
    "SAM": "Boston Beer",
    # Household & Personal Care
    "PG": "Procter & Gamble",
    "CL": "Colgate-Palmolive",
    "KMB": "Kimberly-Clark",
    "CHD": "Church & Dwight",
    "CLX": "Clorox",
    "EL": "Estee Lauder",
    "EPC": "Edgewell Personal Care",
    "IPAR": "Inter Parfums",
    "SPB": "Spectrum Brands",
    # Food & Snacks
    "GIS": "General Mills",
    "KHC": "Kraft Heinz",
    "MDLZ": "Mondelez International",
    "HSY": "Hershey",
    "SJM": "J.M. Smucker",
    "CPB": "Campbell's",
    "CAG": "Conagra Brands",
    "HRL": "Hormel Foods",
    "MKC": "McCormick",
    "POST": "Post Holdings",
    "BRBR": "BellRing Brands",
    "SMPL": "Simply Good Foods",
    "LANC": "Lancaster Colony",
    # Tobacco
    "PM": "Philip Morris International",
    "MO": "Altria Group",
    "BTI": "British American Tobacco",
    # Retail
    "COST": "Costco",
    "WMT": "Walmart",
    "TGT": "Target",
    "DG": "Dollar General",
    "DLTR": "Dollar Tree",
    "BJ": "BJ's Wholesale Club",
    "GO": "Grocery Outlet",
    "SFM": "Sprouts Farmers Market",
    "KR": "Kroger",
    "ACI": "Albertsons",
    # Agriculture & Ingredients
    "ADM": "Archer-Daniels-Midland",
    "BG": "Bunge Global",
    "DAR": "Darling Ingredients",
    "INGR": "Ingredion",
    # Distribution
    "SYY": "Sysco",
    "USFD": "US Foods",
    "PFGC": "Performance Food Group",
}

RESEARCH_START_HOUR = 7
BRIEFING_HOUR = 7
BRIEFING_MINUTE = 40
DEEP_RESEARCH_HOUR=10
COMPANIES_PER_DAY = 3

# --- Model Tiers ---
# Deep tasks: research, trading decisions (quality matters)
RESEARCH_MODEL = "claude-haiku-4-5-20251001"
TRADING_MODEL = "claude-haiku-4-5-20251001"
# Light tasks: chat, monitoring, extraction (speed + cost matters)
CHAT_MODEL = "claude-haiku-4-5-20251001"
MONITOR_MODEL = "claude-haiku-4-5-20251001"

# --- Token Limits ---
# Deep research: needs room for full analysis with numbers
MAX_RESEARCH_TOKENS = 12000
# Trading decisions: complex reasoning about portfolio
MAX_TRADING_TOKENS = 4096
# Chat Q&A: detailed but not exhaustive
MAX_CHAT_TOKENS = 2048
# Monitoring: short alerts, JSON responses
MAX_MONITOR_TOKENS = 1024
# Structured extraction: brief JSON outputs
MAX_EXTRACT_TOKENS = 512


ADVISOR_MODEL = "claude-opus-4-6"
ADVISOR_ENABLED = False
# Market hours (Eastern Time)
MARKET_DAYS = [0, 1, 2, 3, 4]  # Mon-Fri (0=Monday)
MARKET_OPEN_HOUR = 9
MARKET_OPEN_MINUTE = 30
MARKET_CLOSE_HOUR = 16
