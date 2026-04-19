import sys
sys.path.insert(0, ".")
import yfinance as yf
from agent.memory import KnowledgeStore

knowledge = KnowledgeStore()

def get_price(ticker):
    try:
        t = yf.Ticker(ticker)
        p = t.info.get("currentPrice") or t.info.get("regularMarketPrice")
        return float(p) if p else None
    except:
        return None

theses = [
    # === Beverages ===
    {"ticker": "KO", "stance": "bull",
     "bull_case": "Pricing power holds globally, international recovery in emerging markets. Dividend aristocrat with 60+ years of increases.",
     "bear_case": "Health trends erode soda volume. Currency headwinds from strong USD. Premium valuation limits upside.",
     "key_catalyst": "Q2 organic growth above 4%", "timeframe": "12 months",
     "target_pct": 12, "stop_pct": -10},

    {"ticker": "PEP", "stance": "bull",
     "bull_case": "Frito-Lay snacks + beverages diversification is superior to pure beverage peers. 20+ billion-dollar brands.",
     "bear_case": "Snack volumes declining as consumers trade down. GLP-1 drugs reduce snacking long-term.",
     "key_catalyst": "Frito-Lay volume stabilization in North America", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -10},

    {"ticker": "MNST", "stance": "bull",
     "bull_case": "Energy drink category growing mid-single digits globally. International expansion in Asia/LatAm is early innings.",
     "bear_case": "Regulatory risk on energy drinks. Competition from Celsius and private label intensifying.",
     "key_catalyst": "International revenue crossing 40% of total", "timeframe": "12 months",
     "target_pct": 20, "stop_pct": -15},

    {"ticker": "STZ", "stance": "neutral",
     "bull_case": "Modelo is #1 beer in US, Hispanic demographic tailwind is structural. Wine/spirits divestiture could unlock value.",
     "bear_case": "Wine and spirits segment dragging margins. Beer-only valuation looks stretched at current multiples.",
     "key_catalyst": "Wine/spirits strategic review or divestiture announcement", "timeframe": "6 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "KDP", "stance": "neutral",
     "bull_case": "K-Cup ecosystem provides recurring revenue. Coffee + soda portfolio is unique. Debt paydown improving balance sheet.",
     "bear_case": "Pod competition intensifying. Dr Pepper growth normalizing. Coffee commodity price volatility.",
     "key_catalyst": "Debt-to-EBITDA below 3x", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "CELH", "stance": "bull",
     "bull_case": "Fastest growing energy drink brand. Pepsi distribution deal expanding reach. Health-conscious positioning resonates.",
     "bear_case": "Valuation premium extreme. Distribution growing pains with Pepsi. One-product risk.",
     "key_catalyst": "Market share exceeding 12% in measured channels", "timeframe": "12 months",
     "target_pct": 25, "stop_pct": -20},

    {"ticker": "SAM", "stance": "bear",
     "bull_case": "Truly brand stabilization could drive recovery. Innovation in beyond-beer categories.",
     "bear_case": "Hard seltzer category in structural decline. Premium beer competition fierce. Margins compressed.",
     "key_catalyst": "Truly volume declines moderating to single digits", "timeframe": "12 months",
     "target_pct": -15, "stop_pct": 15},

    # === Household & Personal Care ===
    {"ticker": "PG", "stance": "bull",
     "bull_case": "Premium portfolio wins share in downturn. Brands #1/#2 in every category. Productivity savings expanding margins.",
     "bear_case": "Private label gains share. Input cost spikes from commodities. Premium valuation.",
     "key_catalyst": "Volume growth turning positive in North America", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -10},

    {"ticker": "CL", "stance": "neutral",
     "bull_case": "Global oral care leader. Hill's Pet Nutrition is hidden gem with premium growth. EM exposure for growth.",
     "bear_case": "Mature categories with limited pricing power left. Forex headwinds from LatAm.",
     "key_catalyst": "Hill's Pet Nutrition growth sustaining above 8%", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "KMB", "stance": "bear",
     "bull_case": "Huggies and Kleenex are iconic. Cost savings could expand margins. Attractive dividend.",
     "bear_case": "Tissue and diaper categories commoditizing. Private label gaining share. Pulp prices volatile.",
     "key_catalyst": "Private label share stabilization in diapers", "timeframe": "12 months",
     "target_pct": -12, "stop_pct": 10},

    {"ticker": "CHD", "stance": "bull",
     "bull_case": "Arm & Hammer recession-resistant value portfolio. Consistent acquirer that integrates well.",
     "bear_case": "Valuation premium leaves no safety margin. Acquisition pipeline slowing.",
     "key_catalyst": "Next accretive acquisition announcement", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -12},

    {"ticker": "CLX", "stance": "neutral",
     "bull_case": "Post-COVID demand normalizing. IGNITE strategy driving innovation. Margin recovery underway.",
     "bear_case": "Cleaning category declining to pre-COVID levels. Cyber attack aftermath.",
     "key_catalyst": "Gross margin returning to 44%+", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "EL", "stance": "bear",
     "bull_case": "Prestige beauty leader. China recovery could drive massive earnings rebound. Deep value at current levels.",
     "bear_case": "Travel retail channel structurally impaired. China consumer confidence weak. Management credibility damaged.",
     "key_catalyst": "China travel retail showing sustained recovery", "timeframe": "18 months",
     "target_pct": -20, "stop_pct": 15},

    {"ticker": "EPC", "stance": "neutral",
     "bull_case": "Sun care and grooming brands stable. Potential acquisition target at current valuation.",
     "bear_case": "Low growth categories. Limited pricing power. Small scale vs PG/CL.",
     "key_catalyst": "M&A activity or strategic review", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "IPAR", "stance": "bull",
     "bull_case": "Luxury fragrance growth through licensed brands. Lacoste, Jimmy Choo, Montblanc licenses provide diversification.",
     "bear_case": "License renewal risk. Dependent on fashion house relationships. Discretionary spending sensitive.",
     "key_catalyst": "New major license agreement", "timeframe": "12 months",
     "target_pct": 20, "stop_pct": -15},

    {"ticker": "SPB", "stance": "neutral",
     "bull_case": "Pet, home & garden brands with stable demand. Simplification strategy post-divestitures.",
     "bear_case": "Leveraged balance sheet. Integration challenges. Competition from larger players.",
     "key_catalyst": "Debt reduction below 4x EBITDA", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    # === Food & Snacks ===
    {"ticker": "GIS", "stance": "neutral",
     "bull_case": "Blue Buffalo pet food is growth engine. Cereal stabilizing. Attractive 3.5%+ dividend yield.",
     "bear_case": "Core cereal and yogurt in secular decline. Volume declines from pricing actions.",
     "key_catalyst": "Blue Buffalo market share gains vs Hill's", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "KHC", "stance": "bear",
     "bull_case": "Deep value at low multiples. Brand portfolio has turnaround potential. Dividend covered.",
     "bear_case": "Legacy brands losing relevance. Debt elevated. Organic growth consistently negative.",
     "key_catalyst": "Two consecutive quarters of positive organic growth", "timeframe": "12 months",
     "target_pct": -15, "stop_pct": 12},

    {"ticker": "MDLZ", "stance": "bull",
     "bull_case": "Global snacking leader with Oreo and Cadbury. EM exposure for growth. Pricing power proven.",
     "bear_case": "Cocoa prices crushing chocolate margins. GLP-1 drugs long-term headwind.",
     "key_catalyst": "Cocoa price stabilization and volume recovery", "timeframe": "12 months",
     "target_pct": 18, "stop_pct": -12},

    {"ticker": "HSY", "stance": "bear",
     "bull_case": "Deep brand loyalty in US confectionery. Cocoa normalization = dramatic margin snapback.",
     "bear_case": "Cocoa at all-time highs crushing margins. US-centric. GLP-1 structural headwind.",
     "key_catalyst": "Cocoa futures curve shifting to contango", "timeframe": "6 months",
     "target_pct": -15, "stop_pct": 12},

    {"ticker": "SJM", "stance": "neutral",
     "bull_case": "Hostess acquisition adds growth. Uncrustables is rare growth brand. Coffee brands hold share.",
     "bear_case": "Integration risk from Hostess. Legacy brands declining. Elevated debt.",
     "key_catalyst": "Hostess revenue synergies exceeding guidance", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "CPB", "stance": "bear",
     "bull_case": "Sovos Brands adds premium growth. Rao's is strong brand. Goldfish snacking pivot.",
     "bear_case": "Soup in long-term decline. Premium valuation for low-growth. Debt from Sovos.",
     "key_catalyst": "Rao's distribution expansion hitting targets", "timeframe": "12 months",
     "target_pct": -12, "stop_pct": 10},

    {"ticker": "CAG", "stance": "neutral",
     "bull_case": "Frozen brands benefiting from convenience trend. Cost savings program on track.",
     "bear_case": "Frozen growth slowing post-COVID. Private label competition. Thin margins.",
     "key_catalyst": "Frozen segment volume growth turning positive", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "HRL", "stance": "bear",
     "bull_case": "Planters diversifies beyond meat. Foodservice recovery runway. Strong balance sheet.",
     "bear_case": "Turkey segment volatile and margin-destructive. Jennie-O struggling. Commodity exposure.",
     "key_catalyst": "Jennie-O margin recovery to 5%+", "timeframe": "12 months",
     "target_pct": -12, "stop_pct": 10},

    {"ticker": "MKC", "stance": "bull",
     "bull_case": "Spice category leader with no competitor at scale. Consumer + B2B revenue. Cooking trend sticky.",
     "bear_case": "Premium pricing challenged by store brands. China recovery slower than expected.",
     "key_catalyst": "China segment returning to growth", "timeframe": "12 months",
     "target_pct": 20, "stop_pct": -15},


    {"ticker": "POST", "stance": "bull",
     "bull_case": "Cereal leader post-spin. Weetabix international. BellRing stake provides growth exposure.",
     "bear_case": "Cereal category in secular decline. Leveraged balance sheet.",
     "key_catalyst": "Foodservice segment recovery to pre-COVID volumes", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -12},

    {"ticker": "BRBR", "stance": "bull",
     "bull_case": "Premier Protein and Dymatize riding protein/fitness trend. High growth in health-conscious consumer segment.",
     "bear_case": "Protein bar/shake category getting crowded. Input cost volatility. Single-category risk.",
     "key_catalyst": "Revenue growth sustaining 10%+ for consecutive quarters", "timeframe": "12 months",
     "target_pct": 20, "stop_pct": -15},

    {"ticker": "THS", "stance": "neutral",
     "bull_case": "Private label food manufacturer benefits from consumer trade-down. Restructuring improving margins.",
     "bear_case": "Commodity exposure. Low margins. Customer concentration risk.",
     "key_catalyst": "Adjusted EBITDA margin above 10%", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "SMPL", "stance": "bull",
     "bull_case": "Quest and Atkins brands riding low-carb/protein trend. Category growth tailwind. Lean operations.",
     "bear_case": "Competition from larger food companies entering protein space. Fad risk in diet trends.",
     "key_catalyst": "Quest brand maintaining 15%+ growth", "timeframe": "12 months",
     "target_pct": 18, "stop_pct": -12},

    {"ticker": "LANC", "stance": "neutral",
     "bull_case": "Premium dressing and frozen bread leader. Family-controlled with long-term focus. Consistent dividend.",
     "bear_case": "Small scale. Limited growth. Premium valuation for a niche player.",
     "key_catalyst": "Foodservice channel recovery sustaining growth", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    # === Tobacco ===
    {"ticker": "PM", "stance": "bull",
     "bull_case": "IQOS heated tobacco transition working. Reduced risk products 35%+ of revenue. Regulatory moat.",
     "bear_case": "Regulatory crackdown on heated tobacco. Currency risk from 100% international.",
     "key_catalyst": "IQOS FDA authorization in the US", "timeframe": "12 months",
     "target_pct": 12, "stop_pct": -10},

    {"ticker": "MO", "stance": "neutral",
     "bull_case": "8%+ dividend yield attractive. Marlboro dominant in US. NJOY gives vape exposure.",
     "bear_case": "US cigarette volume declining 4-5% annually. FDA menthol ban overhang.",
     "key_catalyst": "FDA menthol ban resolution", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "BTI", "stance": "neutral",
     "bull_case": "Deep value with 8%+ dividend yield. Vuse vaping leadership. Global diversification.",
     "bear_case": "US cigarette market declining. Regulatory pressure globally. Currency risk.",
     "key_catalyst": "New category revenue exceeding 20% of total", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    # === Retail ===
    {"ticker": "COST", "stance": "bull",
     "bull_case": "Membership model recession-proof, 92%+ renewal. E-commerce accelerating. International expansion in Asia.",
     "bear_case": "Valuation premium extreme. Membership fee hike risk. US warehouse saturation.",
     "key_catalyst": "Membership fee increase and post-hike renewal rate", "timeframe": "18 months",
     "target_pct": 12, "stop_pct": -10},

    {"ticker": "WMT", "stance": "bull",
     "bull_case": "Ad and marketplace growing 20%+ improving margin mix. Grocery dominance. $1T market cap justified.",
     "bear_case": "Thin retail margins. Wage inflation pressure. Tariff exposure on general merchandise.",
     "key_catalyst": "Walmart+ subscriber growth and ad revenue trajectory", "timeframe": "12 months",
     "target_pct": 12, "stop_pct": -8},

    {"ticker": "TGT", "stance": "bear",
     "bull_case": "Cheap valuation if discretionary recovers. Own-brand portfolio gaining traction.",
     "bear_case": "Traffic declining to WMT and AMZN. Inventory issues recurring. Discretionary mix is liability.",
     "key_catalyst": "Comparable sales turning positive for 2 consecutive quarters", "timeframe": "12 months",
     "target_pct": -12, "stop_pct": 10},

    {"ticker": "DG", "stance": "bull",
     "bull_case": "New CEO turnaround underway. Store reinvestment should reverse comps. Low-income consumer recession-resilient.",
     "bear_case": "Execution risk high. Shrink and labor headwinds. WMT competing fiercely.",
     "key_catalyst": "Same-store sales positive for 2 consecutive quarters", "timeframe": "18 months",
     "target_pct": 20, "stop_pct": -15},

    {"ticker": "DLTR", "stance": "neutral",
     "bull_case": "Multi-price point strategy expanding TAM. Family Dollar turnaround potential.",
     "bear_case": "Family Dollar dragging overall results. Execution challenges. Tariff exposure on imports.",
     "key_catalyst": "Family Dollar comp sales improvement", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "BJ", "stance": "bull",
     "bull_case": "Warehouse club model works. Smaller than COST with more growth runway. Membership growing.",
     "bear_case": "Competing against COST and WMT giants. Limited brand awareness outside East Coast.",
     "key_catalyst": "Membership count growth above 5% and renewal above 90%", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -12},

    {"ticker": "GO", "stance": "neutral",
     "bull_case": "Extreme value grocery resonates in recession. Opportunistic buying model is unique.",
     "bear_case": "Inconsistent product selection. Store growth slowing. Competition from Aldi/Lidl.",
     "key_catalyst": "Comp sales and new store growth both positive", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "SFM", "stance": "bull",
     "bull_case": "Natural/organic grocery riding health trend. Strong comps. Store expansion runway.",
     "bear_case": "Competition from WMT/COST organic offerings. Premium pricing vulnerable in recession.",
     "key_catalyst": "Comparable store sales sustaining 5%+", "timeframe": "12 months",
     "target_pct": 18, "stop_pct": -12},

    {"ticker": "KR", "stance": "neutral",
     "bull_case": "Alternative profit streams (media, data) improving margins. Grocery is defensive.",
     "bear_case": "Thin grocery margins. Merger uncertainty. Competition from WMT.",
     "key_catalyst": "Alternative profit businesses exceeding $1B revenue", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "ACI", "stance": "neutral",
     "bull_case": "Post-merger clarity could unlock value. Strong regional brands. Real estate value.",
     "bear_case": "Merger uncertainty with Kroger. Competitive grocery market. Thin margins.",
     "key_catalyst": "Merger resolution and standalone strategy clarity", "timeframe": "6 months",
     "target_pct": None, "stop_pct": None},

    # === Agriculture & Ingredients ===
    {"ticker": "ADM", "stance": "neutral",
     "bull_case": "Global agriculture infrastructure is essential. Biofuel demand growing. Diversified commodity exposure.",
     "bear_case": "Commodity margin volatility. Accounting concerns from 2024. Crush margins normalizing.",
     "key_catalyst": "Nutrition segment margins stabilizing above 5%", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "BG", "stance": "neutral",
     "bull_case": "Viterra acquisition creates global agriculture giant. Oilseed processing leader.",
     "bear_case": "Integration risk from Viterra. Commodity price dependent. Cyclical earnings.",
     "key_catalyst": "Viterra synergies exceeding $250M target", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "DAR", "stance": "neutral",
     "bull_case": "Renewable diesel from waste fats is secular growth. Diamond Green Diesel JV with Valero.",
     "bear_case": "Fat prices volatile. Renewable fuel policy uncertainty. Capital intensive.",
     "key_catalyst": "Renewable diesel margins stabilizing", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},

    {"ticker": "INGR", "stance": "bull",
     "bull_case": "Specialty ingredients for food industry have pricing power. Clean label trend driving reformulation demand.",
     "bear_case": "Commodity corn exposure. Customer concentration in food manufacturers.",
     "key_catalyst": "Specialty ingredients revenue exceeding 35% of total", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -12},

    # === Distribution ===
    {"ticker": "SYY", "stance": "bull",
     "bull_case": "Foodservice distribution leader. Restaurant industry recovery post-COVID. Scale advantages.",
     "bear_case": "Thin distribution margins. Restaurant traffic vulnerable to recession. Fuel cost exposure.",
     "key_catalyst": "Independent restaurant case growth above 3%", "timeframe": "12 months",
     "target_pct": 15, "stop_pct": -10},

    {"ticker": "USFD", "stance": "bull",
     "bull_case": "Taking market share from SYY in foodservice. Faster growing. Better technology platform.",
     "bear_case": "Leveraged balance sheet. Restaurant downturn risk. Integration of acquisitions.",
     "key_catalyst": "Market share gains sustaining 100bps+ annually", "timeframe": "12 months",
     "target_pct": 18, "stop_pct": -12},

    {"ticker": "PFGC", "stance": "neutral",
     "bull_case": "Convenience store and independent restaurant focus is differentiated. Acquisition-driven growth.",
     "bear_case": "Smallest of the big 3 distributors. Margin pressure from competition. Debt from acquisitions.",
     "key_catalyst": "Organic case growth above industry average", "timeframe": "12 months",
     "target_pct": None, "stop_pct": None},
]

print("Fetching current prices for realistic targets/stops...\n")

for t in theses:
    price = get_price(t["ticker"])
    if price and t.get("target_pct") is not None:
        t["target_price"] = round(price * (1 + t["target_pct"] / 100), 2)
        t["stop_loss"] = round(price * (1 + t["stop_pct"] / 100), 2)
    else:
        t["target_price"] = None
        t["stop_loss"] = None

    # Remove helper fields
    t.pop("target_pct", None)
    t.pop("stop_pct", None)

    knowledge.set_thesis(**t)
    stance_icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(t["stance"], "⚪")
    target_str = f"T:${t['target_price']:.0f}" if t.get("target_price") else "T:N/A"
    stop_str = f"S:${t['stop_loss']:.0f}" if t.get("stop_loss") else "S:N/A"
    price_str = f"@${price:.2f}" if price else "@N/A"
    print(f"  {stance_icon} {t['ticker']:6} {price_str:>10}  {target_str:>8}  {stop_str:>8}  {t['stance'].upper()}")

print(f"\nDone! {len(theses)} theses loaded with price-based targets.")
knowledge.close()
