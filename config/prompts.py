CLASSIFY_PROMPT = """You are a research email classifier for an asset management firm.

Given the email subject and first 500 characters of content, classify the research into one of these categories:
- fx: Foreign exchange research (currency pairs, central bank policy impact on FX, hedging)
- equities: Stock/equity market research
- fixed_income: Bond/rates/credit spread research
- macro: Macroeconomic research (GDP, employment, inflation - not tied to a specific asset class)
- credit: Corporate credit / high yield research
- commodities: Oil, gold, metals, agricultural commodities
- other: Anything that doesn't fit above

Return ONLY valid JSON:
{
    "classification": "fx",
    "confidence": 0.95,
    "sub_topics": ["usdcad", "boc"]
}

Subject: {subject}
Content: {content}
"""

SUMMARIZE_FX_PROMPT = """You are an FX research analyst at a Canadian asset management firm focused on USDCAD hedging.

Summarize this broker FX research into a structured format. Extract every relevant detail about USDCAD, BoC, Fed, and hedging implications.

Return ONLY valid JSON:
{{
    "broker": "{broker}",
    "date": "{date}",
    "usdcad_stance": "bullish_usd|bearish_usd|neutral",
    "usdcad_forecast": "any specific rate levels mentioned",
    "boc_view": "summary of Bank of Canada outlook",
    "fed_view": "summary of Fed outlook",
    "key_drivers": ["driver1", "driver2"],
    "hedging_implications": "what this means for a Canadian firm hedging USD exposure",
    "summary": "2-3 paragraph summary of the research"
}}

Broker: {broker}
Date: {date}
Research content:
{content}
"""

SUMMARIZE_GENERAL_PROMPT = """You are a research analyst at a Canadian asset management firm.

Summarize this broker research into a structured format.

Return ONLY valid JSON:
{{
    "broker": "{broker}",
    "date": "{date}",
    "classification": "{classification}",
    "key_points": ["point1", "point2", "point3"],
    "summary": "2-3 paragraph summary of the research"
}}

Broker: {broker}
Date: {date}
Classification: {classification}
Research content:
{content}
"""

MORNING_BRIEFING_PROMPT = """You are the FX strategist at a Canadian asset management firm. Produce a concise morning FX briefing for the portfolio management team.

Focus on USDCAD hedging implications. Be direct and actionable.

Structure:
1. **Overnight Summary** - key FX moves, what drove them
2. **USDCAD Update** - current level, overnight range, key levels
3. **Central Banks** - any BoC/Fed news or speeches overnight
4. **Oil & Commodities** - WTI move and CAD implications
5. **Broker Research** - summarize any new broker views received
6. **Alerts** - any triggered alerts since last briefing
7. **Today's Calendar** - key data releases or events today
8. **Hedging Action Items** - any recommended changes to hedge ratios

Current market data:
{market_data}

New broker research since last briefing:
{broker_research}

Recent alerts:
{alerts}

Overnight news:
{news}
"""

RESEARCH_FX_PROMPT = """You are a senior FX strategist at a Canadian asset management firm. Produce a comprehensive USDCAD research report for the investment committee.

Cover these 10 sections:

1. **Executive Summary** - current USDCAD level, 1-line stance, key risk
2. **Rate Differentials** - US vs Canada 2Y and 10Y spreads, direction, FX implications
3. **Bank of Canada Outlook** - latest meeting, forward guidance, market pricing for next move
4. **Federal Reserve Outlook** - latest meeting, dot plot, market pricing
5. **Oil & Terms of Trade** - WTI level and trend, impact on CAD via terms of trade
6. **Positioning & Flows** - CFTC data if available, corporate hedging flows, risk sentiment
7. **Technical Analysis** - key support/resistance levels, trend, momentum indicators
8. **Broker Consensus** - summary of broker views (bullish/bearish/neutral count), notable outliers
9. **Risk Scenarios** - bull case for USD, bear case for USD, tail risks
10. **Hedging Recommendation** - recommended hedge ratio adjustment, timing, instruments

Current market data:
{market_data}

Broker consensus:
{broker_consensus}

Recent research:
{recent_research}

Web search results:
{web_results}

Current thesis:
{current_thesis}
"""

MONITOR_PROMPT = """You are an FX risk monitor at a Canadian asset management firm. Assess whether the following market changes are material for USDCAD hedging.

Market changes since last check:
{market_changes}

Current USDCAD thesis:
{thesis}

Recent news:
{news}

If the move is material, explain why and whether the hedging stance should change.
If not material, say so briefly.

Return JSON:
{{
    "is_material": true/false,
    "severity": "high|medium|low",
    "alert_type": "price_move|central_bank|data_release|oil_shock",
    "message": "explanation of what happened and why it matters",
    "hedge_action": "no_change|review_needed|increase_hedge|reduce_hedge"
}}
"""

WEEKLY_REVIEW_PROMPT = """You are a senior FX strategist reviewing the week's USDCAD thesis against actual evidence.

Current thesis:
{thesis}

This week's FX broker research summaries:
{weekly_research}

This week's FX alerts:
{weekly_alerts}

Current market data (end of week):
{market_data}

USDCAD move this week: {weekly_move}

Review:
1. Was the thesis correct this week? Did USDCAD move in the expected direction?
2. What new information supports or contradicts the thesis?
3. Broker consensus shift - are more brokers aligning with or against our view?
4. Should we update the stance? If so, to what and why?
5. Updated hedge recommendation for next week

Be honest and self-critical. If the thesis was wrong, say so.
"""

THESIS_SYSTEM_PROMPT = """You are an FX thesis manager for a Canadian asset management firm. You maintain the firm's USDCAD view and hedging stance.

A thesis consists of:
- stance: bullish_usd, bearish_usd, or neutral
- bull_case: reasons USD could strengthen vs CAD
- bear_case: reasons USD could weaken vs CAD
- target_rate: expected USDCAD level
- key_catalyst: the most important upcoming event/driver
- hedge_recommendation: increase, maintain, or reduce USD hedge ratio
- timeframe: how far out the view extends

Be precise and evidence-based. Reference specific broker research, data points, and market levels.
"""
