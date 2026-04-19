import streamlit as st
import sqlite3
import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent / "db" / "knowledge.db"

def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

st.set_page_config(
    page_title="Agent Activity Log",
    page_icon="🤖",
    layout="wide",
)

# --- Custom CSS ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap');

    .stApp {
        font-family: 'DM Sans', sans-serif;
    }

    .main-title {
        font-size: 2.4rem;
        font-weight: 700;
        color: #0F172A;
        margin-bottom: 0;
        letter-spacing: -0.02em;
    }
    .sub-title {
        font-size: 1.05rem;
        color: #64748B;
        margin-top: 0;
        margin-bottom: 1.5rem;
    }

    .activity-card {
        background: white;
        border-radius: 12px;
        padding: 20px 24px;
        margin-bottom: 12px;
        border: 1px solid #E2E8F0;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
        transition: box-shadow 0.2s ease;
    }
    .activity-card:hover {
        box-shadow: 0 4px 12px rgba(0,0,0,0.08);
    }

    .activity-time {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.8rem;
        color: #94A3B8;
        margin-bottom: 4px;
    }
    .activity-type {
        display: inline-block;
        font-size: 0.72rem;
        font-weight: 600;
        padding: 3px 10px;
        border-radius: 20px;
        margin-right: 8px;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }
    .type-research { background: #DBEAFE; color: #1E40AF; }
    .type-alert { background: #FEE2E2; color: #991B1B; }
    .type-trade { background: #D1FAE5; color: #065F46; }
    .type-thesis { background: #EDE9FE; color: #5B21B6; }
    .type-earnings { background: #FEF3C7; color: #92400E; }
    .type-news { background: #E0E7FF; color: #3730A3; }
    .type-briefing { background: #F0FDF4; color: #166534; }
    .type-material { background: #FFE4E6; color: #9F1239; }
    .type-predictions { background: #F0F9FF; color: #075985; }

    .ticker-badge {
        display: inline-block;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.85rem;
        font-weight: 700;
        color: #0F172A;
        background: #F1F5F9;
        padding: 2px 8px;
        border-radius: 6px;
        margin-right: 6px;
    }

    .stat-card {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        border-radius: 16px;
        padding: 24px;
        color: white;
    }
    .stat-number {
        font-size: 2.2rem;
        font-weight: 700;
        color: white;
        line-height: 1;
    }
    .stat-label {
        font-size: 0.85rem;
        color: #94A3B8;
        margin-top: 4px;
    }

    .timeline-line {
        border-left: 2px solid #E2E8F0;
        padding-left: 24px;
        margin-left: 12px;
    }

    div[data-testid="stExpander"] {
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        margin-bottom: 8px;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 8px 16px;
    }
</style>
""", unsafe_allow_html=True)

# --- Header ---
st.markdown('<p class="main-title">🤖 Agent Activity Log</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-title">Everything your AI analyst did today — research, alerts, trades, and thesis updates</p>', unsafe_allow_html=True)

conn = get_conn()

# --- Date Selector ---
col_date, col_spacer = st.columns([2, 6])
with col_date:
    selected_date = st.date_input("Select date", value=datetime.now().date(), max_value=datetime.now().date())

date_str = selected_date.strftime("%Y-%m-%d")

# --- Today's Stats ---
total_notes = conn.execute("SELECT COUNT(*) as cnt FROM research_notes WHERE date = ?", (date_str,)).fetchone()["cnt"]
total_trades = conn.execute("SELECT COUNT(*) as cnt FROM trades WHERE DATE(created_at) = ?", (date_str,)).fetchone()["cnt"]
total_alerts = conn.execute("SELECT COUNT(*) as cnt FROM research_notes WHERE date = ? AND topic = 'alert'", (date_str,)).fetchone()["cnt"]
total_research = conn.execute("SELECT COUNT(*) as cnt FROM research_notes WHERE date = ? AND topic = 'full_research'", (date_str,)).fetchone()["cnt"]
total_thesis_reviews = conn.execute("SELECT COUNT(*) as cnt FROM research_notes WHERE date = ? AND topic = 'thesis_review'", (date_str,)).fetchone()["cnt"]

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.markdown(f"""
    <div class="stat-card">
        <div class="stat-number">{total_notes}</div>
        <div class="stat-label">Total Actions</div>
    </div>
    """, unsafe_allow_html=True)
with col2:
    st.markdown(f"""
    <div class="stat-card" style="background: linear-gradient(135deg, #1E40AF 0%, #3B82F6 100%);">
        <div class="stat-number">{total_research}</div>
        <div class="stat-label">Deep Researches</div>
    </div>
    """, unsafe_allow_html=True)
with col3:
    st.markdown(f"""
    <div class="stat-card" style="background: linear-gradient(135deg, #991B1B 0%, #EF4444 100%);">
        <div class="stat-number">{total_alerts}</div>
        <div class="stat-label">Alerts Fired</div>
    </div>
    """, unsafe_allow_html=True)
with col4:
    st.markdown(f"""
    <div class="stat-card" style="background: linear-gradient(135deg, #065F46 0%, #10B981 100%);">
        <div class="stat-number">{total_trades}</div>
        <div class="stat-label">Trades Executed</div>
    </div>
    """, unsafe_allow_html=True)
with col5:
    st.markdown(f"""
    <div class="stat-card" style="background: linear-gradient(135deg, #5B21B6 0%, #8B5CF6 100%);">
        <div class="stat-number">{total_thesis_reviews}</div>
        <div class="stat-label">Thesis Reviews</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# --- Activity Tabs ---
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📋 Timeline", "🔬 Research", "🔔 Alerts & News", "💰 Trades", "📊 Thesis Reviews"])

# Type styling
type_styles = {
    "full_research": ("Research", "type-research", "🔬"),
    "alert": ("Alert", "type-alert", "🔔"),
    "thesis_review": ("Thesis Review", "type-thesis", "📋"),
    "earnings_reaction": ("Earnings", "type-earnings", "📢"),
    "material_event": ("Material Event", "type-material", "📰"),
    "news_digest": ("News", "type-news", "📡"),
    "predictions": ("Predictions", "type-predictions", "🔮"),
}

# --- Tab 1: Timeline ---
with tab1:
    all_activities = []

    # Research notes
    notes = [dict(r) for r in conn.execute(
        "SELECT * FROM research_notes WHERE date = ? ORDER BY created_at DESC", (date_str,)
    ).fetchall()]
    for n in notes:
        all_activities.append({
            "time": n["created_at"],
            "type": n["topic"],
            "ticker": n["ticker"],
            "content": n["content"],
            "importance": n.get("importance", "medium"),
            "source": "research_notes",
        })

    # Trades
    trades = [dict(r) for r in conn.execute(
        "SELECT * FROM trades WHERE DATE(created_at) = ? ORDER BY created_at DESC", (date_str,)
    ).fetchall()]
    for t in trades:
        all_activities.append({
            "time": t["created_at"],
            "type": "trade",
            "ticker": t["ticker"],
            "content": f"{'🟢 BUY' if t['action'] == 'BUY' else '🔴 SELL'} {t['shares']:.0f} shares @ ${t['price']:.2f} (${t['notional']:,.0f})\n\nRationale: {t['rationale']}",
            "importance": "high",
            "source": "trades",
        })

    # Sort by time descending
    all_activities.sort(key=lambda x: x["time"], reverse=True)

    if all_activities:
        for a in all_activities:
            style = type_styles.get(a["type"], ("Activity", "type-news", "📝"))
            label, css_class, icon = style
            if a["type"] == "trade":
                label, css_class, icon = "Trade", "type-trade", "💰"

            importance_dot = ""
            if a["importance"] == "high":
                importance_dot = "🔴"
            elif a["importance"] == "medium":
                importance_dot = "🟡"

            time_str = a["time"][:16] if a["time"] else "Unknown"

            st.markdown(f"""
            <div class="activity-card">
                <div class="activity-time">{time_str} {importance_dot}</div>
                <span class="activity-type {css_class}">{icon} {label}</span>
                <span class="ticker-badge">{a['ticker']}</span>
            </div>
            """, unsafe_allow_html=True)

            with st.expander("View details", expanded=False):
                st.markdown(a["content"])
    else:
        st.info(f"No activity recorded on {date_str}.")

# --- Tab 2: Research ---
with tab2:
    research_notes = [dict(r) for r in conn.execute(
        "SELECT * FROM research_notes WHERE date = ? AND topic = 'full_research' ORDER BY created_at DESC",
        (date_str,)
    ).fetchall()]

    if research_notes:
        for n in research_notes:
            with st.expander(f"🔬 {n['ticker']} — Researched at {n['created_at'][:16]}", expanded=False):
                st.markdown(n["content"])

                # Download button
                st.download_button(
                    label="📥 Download",
                    data=f"# {n['ticker']} Research — {n['date']}\n\n{n['content']}",
                    file_name=f"{n['ticker']}_research_{n['date']}.md",
                    mime="text/markdown",
                    key=f"dl_research_{n['id']}",
                )
    else:
        st.info(f"No deep research conducted on {date_str}.")

# --- Tab 3: Alerts & News ---
with tab3:
    alerts = [dict(r) for r in conn.execute(
        "SELECT * FROM research_notes WHERE date = ? AND topic IN ('alert', 'news_digest', 'material_event', 'earnings_reaction') ORDER BY created_at DESC",
        (date_str,)
    ).fetchall()]

    if alerts:
        for a in alerts:
            style = type_styles.get(a["topic"], ("Alert", "type-alert", "🔔"))
            label, css_class, icon = style

            importance_color = {"high": "#EF4444", "medium": "#F59E0B", "low": "#10B981"}.get(a.get("importance", "medium"), "#6B7280")

            st.markdown(f"""
            <div class="activity-card" style="border-left: 4px solid {importance_color};">
                <div class="activity-time">{a['created_at'][:16]}</div>
                <span class="activity-type {css_class}">{icon} {label}</span>
                <span class="ticker-badge">{a['ticker']}</span>
                <span style="font-size: 0.75rem; color: {importance_color}; font-weight: 600; text-transform: uppercase;">{a.get('importance', 'medium')}</span>
            </div>
            """, unsafe_allow_html=True)

            with st.expander("View details", expanded=False):
                st.markdown(a["content"])
    else:
        st.info(f"No alerts or news on {date_str}.")

# --- Tab 4: Trades ---
with tab4:
    day_trades = [dict(r) for r in conn.execute(
        "SELECT * FROM trades WHERE DATE(created_at) = ? ORDER BY created_at DESC", (date_str,)
    ).fetchall()]

    if day_trades:
        # Summary stats
        buys = [t for t in day_trades if t["action"] == "BUY"]
        sells = [t for t in day_trades if t["action"] == "SELL"]
        total_bought = sum(t["notional"] for t in buys)
        total_sold = sum(t["notional"] for t in sells)

        col1, col2, col3 = st.columns(3)
        col1.metric("Trades", len(day_trades))
        col2.metric("Total Bought", f"${total_bought:,.0f}", f"{len(buys)} buys")
        col3.metric("Total Sold", f"${total_sold:,.0f}", f"{len(sells)} sells")

        st.markdown("<br>", unsafe_allow_html=True)

        for t in day_trades:
            action_color = "#059669" if t["action"] == "BUY" else "#DC2626"
            action_icon = "🟢" if t["action"] == "BUY" else "🔴"
            action_bg = "#D1FAE5" if t["action"] == "BUY" else "#FEE2E2"

            st.markdown(f"""
            <div class="activity-card" style="border-left: 4px solid {action_color};">
                <div class="activity-time">{t['created_at'][:16]}</div>
                <span style="display: inline-block; background: {action_bg}; color: {action_color}; font-size: 0.8rem; font-weight: 700; padding: 4px 12px; border-radius: 20px; margin-right: 8px;">{action_icon} {t['action']}</span>
                <span class="ticker-badge">{t['ticker']}</span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.85rem; color: #475569;">
                    {t['shares']:.0f} shares @ ${t['price']:.2f} = ${t['notional']:,.0f}
                </span>
            </div>
            """, unsafe_allow_html=True)

            with st.expander("Trade rationale", expanded=False):
                st.markdown(t["rationale"])
    else:
        st.info(f"No trades on {date_str}.")

# --- Tab 5: Thesis Reviews ---
with tab5:
    reviews = [dict(r) for r in conn.execute(
        "SELECT * FROM research_notes WHERE date = ? AND topic = 'thesis_review' ORDER BY created_at DESC",
        (date_str,)
    ).fetchall()]

    if reviews:
        for r in reviews:
            # Get current thesis
            thesis = conn.execute("SELECT * FROM theses WHERE ticker = ?", (r["ticker"],)).fetchone()
            stance_icon = "⚪"
            stance_text = "N/A"
            if thesis:
                thesis = dict(thesis)
                stance_icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(thesis["stance"], "⚪")
                stance_text = thesis["stance"].upper()

            st.markdown(f"""
            <div class="activity-card">
                <div class="activity-time">{r['created_at'][:16]}</div>
                <span class="activity-type type-thesis">📋 Thesis Review</span>
                <span class="ticker-badge">{r['ticker']}</span>
                <span style="font-size: 0.85rem; color: #475569;">Current stance: {stance_icon} {stance_text}</span>
            </div>
            """, unsafe_allow_html=True)

            with st.expander("View review", expanded=False):
                st.markdown(r["content"])

                if thesis:
                    col1, col2 = st.columns(2)
                    with col1:
                        st.success(f"**Bull:** {thesis['bull_case']}")
                    with col2:
                        st.error(f"**Bear:** {thesis['bear_case']}")
    else:
        st.info(f"No thesis reviews on {date_str}.")

# --- Footer ---
st.markdown("<br>", unsafe_allow_html=True)
st.divider()
st.caption(f"Agent Activity Log | Last refreshed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

conn.close()
