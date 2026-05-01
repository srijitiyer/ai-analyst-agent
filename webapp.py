import streamlit as st
import sqlite3
import json
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "db" / "knowledge.db"


def render_research_content(content):
    """Render research content with clean formatting."""
    import re
    content = re.sub(r'(?i)let me (search|gather|look|find|check|synthesize).*?\n', '', content)
    content = re.sub(r'(?i)i\'ll (search|conduct|look|gather).*?\n', '', content)
    content = re.sub(r'(?i)now (I have|let me).*?\n', '', content)
    lines = content.split('\n')
    clean_lines = []
    for line in lines:
        if re.match(r'^[\s\|\-\+:]+$', line) and '|' in line:
            continue
        if line.strip().startswith('|') and line.strip().endswith('|'):
            cells = [c.strip() for c in line.strip('|').split('|') if c.strip()]
            clean_lines.append(' · '.join(cells))
        else:
            clean_lines.append(line)
    content = '\n'.join(clean_lines)
    content = re.sub(r'\n{3,}', '\n\n', content)
    content = content.strip()
# Escape dollar signs so Streamlit doesn't render them as LaTeX math
    content = content.replace('$', '\\$')
    st.markdown(content)

def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

st.set_page_config(
    page_title="AI Consumer Staples Analyst",
    page_icon="📊",
    layout="wide",
)

# --- Header ---
st.markdown("""
<style>
    .main-header { font-size: 2.2rem; font-weight: 700; color: #1E2761; margin-bottom: 0; }
    .sub-header { font-size: 1.1rem; color: #6B7280; margin-top: 0; }
    .metric-card { background: #F8FAFC; border-radius: 10px; padding: 20px; border-left: 4px solid #408EC6; }
    .trade-buy { color: #059669; font-weight: 600; }
    .trade-sell { color: #DC2626; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

st.markdown('<p class="main-header">📊 AI Consumer Staples Analyst</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Autonomous Research & Portfolio Management Agent</p>', unsafe_allow_html=True)
st.divider()

conn = get_conn()

# --- Portfolio Config ---
def get_config(key, default="0"):
    row = conn.execute("SELECT value FROM portfolio_config WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default

starting_capital = float(get_config("starting_capital", "1000000"))
cash = float(get_config("cash", "1000000"))
inception = get_config("inception_date", "N/A")

# --- Holdings ---
holdings = [dict(r) for r in conn.execute("SELECT * FROM portfolio ORDER BY market_value DESC").fetchall()]
invested = sum(h["market_value"] for h in holdings) if holdings else 0
total_value = cash + invested
total_pnl = total_value - starting_capital
total_pnl_pct = ((total_value / starting_capital) - 1) * 100 if starting_capital else 0

# --- Top Metrics ---
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Value", f"${total_value:,.0f}", f"{total_pnl_pct:+.2f}%")
col2.metric("Cash", f"${cash:,.0f}", f"{(cash/total_value*100):.1f}%")
col3.metric("Invested", f"${invested:,.0f}", f"{len(holdings)} positions")
col4.metric("Total P&L", f"${total_pnl:,.0f}", f"{total_pnl_pct:+.2f}%")
col5.metric("Inception", inception)

st.divider()

# --- Tabs ---
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["📊 Holdings", "📈 Performance", "💰 Trades", "📋 Theses", "🔬 Research", "📢 Earnings"])

# --- Tab 1: Holdings ---
with tab1:
    if holdings:
        df = pd.DataFrame(holdings)
        df = df[["ticker", "shares", "avg_cost", "current_price", "market_value", "weight", "unrealized_pnl", "unrealized_pnl_pct"]]
        df.columns = ["Ticker", "Shares", "Avg Cost", "Price", "Market Value", "Weight %", "P&L $", "P&L %"]
        df["Shares"] = df["Shares"].apply(lambda x: f"{x:.0f}")
        df["Avg Cost"] = df["Avg Cost"].apply(lambda x: f"${x:.2f}")
        df["Price"] = df["Price"].apply(lambda x: f"${x:.2f}")
        df["Market Value"] = df["Market Value"].apply(lambda x: f"${x:,.0f}")
        df["Weight %"] = df["Weight %"].apply(lambda x: f"{x:.1f}%")
        df["P&L $"] = df["P&L $"].apply(lambda x: f"${x:,.0f}")
        df["P&L %"] = df["P&L %"].apply(lambda x: f"{x:+.1f}%")

        st.dataframe(df, use_container_width=True, hide_index=True)

        # Weight pie chart
        col_chart1, col_chart2 = st.columns(2)
        with col_chart1:
            raw_df = pd.DataFrame(holdings)
            cash_row = pd.DataFrame([{"ticker": "Cash", "market_value": cash}])
            pie_df = pd.concat([raw_df[["ticker", "market_value"]], cash_row], ignore_index=True)
            fig = px.pie(pie_df, values="market_value", names="ticker", title="Portfolio Allocation",
                        color_discrete_sequence=px.colors.qualitative.Set2)
            fig.update_traces(textposition="inside", textinfo="label+percent")
            st.plotly_chart(fig, use_container_width=True)

        with col_chart2:
            raw_df = pd.DataFrame(holdings)
            colors = ["#059669" if x >= 0 else "#DC2626" for x in raw_df["unrealized_pnl_pct"]]
            fig = go.Figure(go.Bar(
                x=raw_df["ticker"], y=raw_df["unrealized_pnl_pct"],
                marker_color=colors,
                text=[f"{x:+.1f}%" for x in raw_df["unrealized_pnl_pct"]],
                textposition="outside",
            ))
            fig.update_layout(title="P&L by Position (%)", yaxis_title="Unrealized P&L %",
                            xaxis_title="", plot_bgcolor="white")
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No holdings yet. Run /trade on Telegram to start building the portfolio.")

# --- Tab 2: Performance ---
with tab2:
    # Benchmark comparison
    bench_data = [dict(r) for r in conn.execute("SELECT * FROM benchmark ORDER BY date ASC").fetchall()]
    if bench_data:
        bench_df = pd.DataFrame(bench_data)
        bench_df["date"] = pd.to_datetime(bench_df["date"])

        fig_bench = go.Figure()
        fig_bench.add_trace(go.Scatter(
            x=bench_df["date"], y=bench_df["portfolio_return_pct"],
            mode="lines", name="AI  Portfolio",
            line=dict(color="#408EC6", width=2.5),
        ))
        fig_bench.add_trace(go.Scatter(
            x=bench_df["date"], y=bench_df["xlp_return_pct"],
            mode="lines", name="XLP (Benchmark)",
            line=dict(color="#94A3B8", width=2, dash="dash"),
        ))
        fig_bench.add_hline(y=0, line_color="#E2E8F0")
        fig_bench.update_layout(
            title="Portfolio vs XLP Consumer Staples ETF",
            yaxis_title="Return (%)",
            xaxis_title="",
            plot_bgcolor="white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0.5, xanchor="center"),
        )
        st.plotly_chart(fig_bench, use_container_width=True)

        # Alpha metric
        latest = bench_data[-1]
        alpha = latest["portfolio_return_pct"] - latest["xlp_return_pct"]
        col1, col2, col3 = st.columns(3)
        col1.metric("Portfolio Return", f"{latest['portfolio_return_pct']:+.2f}%")
        col2.metric("XLP Return", f"{latest['xlp_return_pct']:+.2f}%")
        col3.metric("Alpha", f"{alpha:+.2f}%", delta_color="normal")

        st.divider()
    snapshots = [dict(r) for r in conn.execute("SELECT * FROM portfolio_snapshots ORDER BY date ASC").fetchall()]
    if snapshots:
        snap_df = pd.DataFrame(snapshots)
        snap_df["date"] = pd.to_datetime(snap_df["date"])

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=snap_df["date"], y=snap_df["total_value"],
            mode="lines+markers", name="Portfolio Value",
            line=dict(color="#408EC6", width=2),
            fill="tozeroy", fillcolor="rgba(64,142,198,0.1)",
        ))
        fig.add_hline(y=starting_capital, line_dash="dash", line_color="#6B7280",
                      annotation_text=f"Starting: ${starting_capital:,.0f}")
        fig.update_layout(title="Portfolio Value Over Time", yaxis_title="Value ($)",
                         xaxis_title="", plot_bgcolor="white", yaxis_tickformat="$,.0f")
        st.plotly_chart(fig, use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            fig2 = go.Figure()
            colors = ["#059669" if x >= 0 else "#DC2626" for x in snap_df["daily_pnl"]]
            fig2.add_trace(go.Bar(x=snap_df["date"], y=snap_df["daily_pnl"], marker_color=colors))
            fig2.update_layout(title="Daily P&L", yaxis_title="P&L ($)",
                             plot_bgcolor="white", yaxis_tickformat="$,.0f")
            st.plotly_chart(fig2, use_container_width=True)

        with col2:
            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(
                x=snap_df["date"], y=snap_df["total_pnl_pct"],
                mode="lines+markers", name="Total Return %",
                line=dict(color="#7A2048", width=2),
            ))
            fig3.add_hline(y=0, line_color="#6B7280")
            fig3.update_layout(title="Cumulative Return (%)", yaxis_title="Return %",
                             plot_bgcolor="white", yaxis_tickformat=".2f")
            st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("No performance data yet. Portfolio snapshots are taken after each trading session.")

# --- Tab 3: Trades ---
with tab3:
    trades = [dict(r) for r in conn.execute("SELECT * FROM trades ORDER BY created_at DESC LIMIT 50").fetchall()]
    if trades:
        for t in trades:
            icon = "🟢" if t["action"] == "BUY" else "🔴"
            with st.container():
                col1, col2, col3 = st.columns([1, 3, 1])
                with col1:
                    st.markdown(f"### {icon} {t['action']}")
                    st.caption(t["created_at"][:16])
                with col2:
                    st.markdown(f"**{t['ticker']}** — {t['shares']:.0f} shares @ ${t['price']:.2f}")
                    st.markdown(f"*{t['rationale']}*")
                with col3:
                    st.metric("Notional", f"${t['notional']:,.0f}")
                st.divider()
    else:
        st.info("No trades yet.")

# --- Tab 4: Theses ---
with tab4:
    theses = [dict(r) for r in conn.execute("SELECT * FROM theses ORDER BY ticker").fetchall()]
    if theses:
        for t in theses:
            icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(t["stance"], "⚪")
            with st.expander(f"{icon} {t['ticker']} — {t['stance'].upper()}", expanded=False):
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**Bull Case:** {t['bull_case']}")
                    if t["target_price"]:
                        st.markdown(f"**Target:** ${t['target_price']:.2f}")
                with col2:
                    st.markdown(f"**Bear Case:** {t['bear_case']}")
                    if t["stop_loss"]:
                        st.markdown(f"**Stop Loss:** ${t['stop_loss']:.2f}")
                if t["key_catalyst"]:
                    st.markdown(f"**Key Catalyst:** {t['key_catalyst']}")
                if t["timeframe"]:
                    st.markdown(f"**Timeframe:** {t['timeframe']}")
                st.caption(f"Last updated: {t['updated_at'][:10]}")
    else:
        st.info("No theses set yet.")

# --- Tab 5: Research ---

# --- Tab 5: Research ---
with tab5:
    companies = [dict(r) for r in conn.execute(
        "SELECT * FROM companies WHERE last_researched IS NOT NULL ORDER BY last_researched DESC"
    ).fetchall()]
    if companies:
        for c in companies:
            with st.expander(f"📄 {c['ticker']} — {c.get('name', '')} (Researched: {(c.get('last_researched') or '')[:10]})", expanded=False):
                # Get full research note
                notes = [dict(r) for r in conn.execute(
                    "SELECT * FROM research_notes WHERE ticker = ? AND topic = 'full_research' ORDER BY created_at DESC LIMIT 1",
                    (c["ticker"],)
                ).fetchall()]

                research_content = notes[0]["content"] if notes else c.get("summary", "No research available.")
                research_date = notes[0]["date"] if notes else "N/A"

                # Download button
                download_content = f"# {c.get('name', c['ticker'])} ({c['ticker']}) — Research Report\n"
                download_content += f"Date: {research_date}\n\n"
                download_content += research_content
                if c.get("bull_case"):
                    download_content += f"\n\n---\n## Bull Case\n{c['bull_case']}"
                if c.get("bear_case"):
                    download_content += f"\n\n## Bear Case\n{c['bear_case']}"

                # Get thesis
                thesis = conn.execute("SELECT * FROM theses WHERE ticker = ?", (c["ticker"],)).fetchone()
                if thesis:
                    thesis = dict(thesis)
                    download_content += f"\n\n---\n## Investment Thesis\n"
                    download_content += f"Stance: {thesis['stance'].upper()}\n"
                    download_content += f"Bull: {thesis['bull_case']}\n"
                    download_content += f"Bear: {thesis['bear_case']}\n"
                    if thesis.get("target_price"):
                        download_content += f"Target: ${thesis['target_price']:.2f}\n"
                    if thesis.get("key_catalyst"):
                        download_content += f"Catalyst: {thesis['key_catalyst']}\n"

                col1, col2 = st.columns([3, 1])
                with col1:
                    st.caption(f"Researched: {research_date}")
                with col2:
                    st.download_button(
                        label="📥 Download Report",
                        data=download_content,
                        file_name=f"{c['ticker']}_research_{research_date}.md",
                        mime="text/markdown",
                        key=f"dl_{c['ticker']}",
                    )

                # Show preview (first 2000 chars)
# Clean up research content for better display
                import re
                clean_content = research_content
                # Remove web search artifacts
                clean_content = re.sub(r'Let me search.*?\n', '', clean_content)
                clean_content = re.sub(r'Let me gather.*?\n', '', clean_content)
                clean_content = re.sub(r'Let me look.*?\n', '', clean_content)
                clean_content = re.sub(r'I\'ll search.*?\n', '', clean_content)
                clean_content = re.sub(r'I\'ll conduct.*?\n', '', clean_content)
                clean_content = re.sub(r'Let me synthesize.*?\n', '', clean_content)
                clean_content = re.sub(r'Now I have.*?\n', '', clean_content)
                clean_content = re.sub(r'Now let me.*?\n', '', clean_content)
                # Remove multiple blank lines
                clean_content = re.sub(r'\n{3,}', '\n\n', clean_content)
                clean_content = clean_content.strip()

                render_research_content(clean_content)
                col1, col2 = st.columns(2)
                with col1:
                    if c.get("bull_case"):
                        st.success(f"**Bull:** {c['bull_case']}")
                with col2:
                    if c.get("bear_case"):
                        st.error(f"**Bear:** {c['bear_case']}")

                # Other notes
                other_notes = [dict(r) for r in conn.execute(
                    "SELECT * FROM research_notes WHERE ticker = ? AND topic != 'full_research' ORDER BY created_at DESC LIMIT 10",
                    (c["ticker"],)
                ).fetchall()]
                if other_notes:
                    st.divider()
                    st.markdown("**Other Notes:**")
                    for n in other_notes:
                        icon = {"alert": "🔔", "thesis_review": "📋", "earnings_reaction": "📢", "material_event": "📰", "predictions": "🔮"}.get(n["topic"], "📝")
                        with st.expander(f"{icon} [{n['date']}] {n['topic']}", expanded=False):
                            render_research_content(n["content"])
    else:
        st.info("No research completed yet.")

# --- Tab 6: Earnings ---
with tab6:
    earnings_notes = [dict(r) for r in conn.execute(
        "SELECT * FROM research_notes WHERE topic = 'earnings_reaction' ORDER BY created_at DESC"
    ).fetchall()]

    if earnings_notes:
        for n in earnings_notes:
            company = conn.execute("SELECT name FROM companies WHERE ticker = ?", (n["ticker"],)).fetchone()
            company_name = dict(company)["name"] if company else n["ticker"]

            thesis = conn.execute("SELECT * FROM theses WHERE ticker = ?", (n["ticker"],)).fetchone()

            with st.expander(f"📢 {n['ticker']} — {company_name} ({n['date']})", expanded=False):
                # Clean content
                import re
                clean = re.sub(r'(?i)let me (search|gather|look|find|check|synthesize).*?\n', '', n["content"])
                clean = re.sub(r'(?i)i\'ll (search|conduct|look|gather).*?\n', '', clean)
                clean = re.sub(r'\n{3,}', '\n\n', clean)

                render_research_content(clean)
                if thesis:
                    thesis = dict(thesis)
                    st.divider()
                    stance_icon = {"bull": "🟢", "bear": "🔴", "neutral": "🟡"}.get(thesis["stance"], "⚪")
                    st.markdown(f"**Current Thesis:** {stance_icon} {thesis['stance'].upper()}")
                    col1, col2 = st.columns(2)
                    with col1:
                        st.success(f"**Bull:** {thesis['bull_case']}")
                    with col2:
                        st.error(f"**Bear:** {thesis['bear_case']}")

                # Download button
                st.download_button(
                    label="📥 Download",
                    data=f"# {n['ticker']} Earnings Reaction — {n['date']}\n\n{clean}",
                    file_name=f"{n['ticker']}_earnings_{n['date']}.md",
                    mime="text/markdown",
                    key=f"dl_earnings_{n['id']}",
                )
    else:
        st.info("No earnings reactions recorded yet.")

# --- Footer ---
st.divider()
st.caption(f"Last refreshed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | AI Consumer Staples Analyst Agent")

conn.close()

