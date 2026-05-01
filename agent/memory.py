
import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "db" / "knowledge.db"

class KnowledgeStore:
    def __init__(self):
        DB_PATH.parent.mkdir(exist_ok=True)
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS companies (
                ticker TEXT PRIMARY KEY,
                name TEXT,
                sector TEXT DEFAULT 'Consumer Staples',
                last_researched TEXT,
                summary TEXT,
                bull_case TEXT,
                bear_case TEXT,
                key_metrics JSON,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS research_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                date TEXT,
                topic TEXT,
                content TEXT,
                source TEXT,
                importance TEXT DEFAULT 'medium',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS financial_models (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                model_type TEXT,
                assumptions JSON,
                outputs JSON,
                fair_value REAL,
                current_price REAL,
                upside_pct REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS daily_briefings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                content TEXT,
                tickers_covered JSON,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                alert_type TEXT,
                message TEXT,
                triggered_at TEXT DEFAULT CURRENT_TIMESTAMP,
                acknowledged INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT,
                content TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS theses (
                ticker TEXT PRIMARY KEY,
                stance TEXT,
                bull_case TEXT,
                bear_case TEXT,
                target_price REAL,
                key_catalyst TEXT,
                stop_loss REAL,
                timeframe TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

           CREATE TABLE IF NOT EXISTS portfolio (
                ticker TEXT PRIMARY KEY,
                shares REAL,
                avg_cost REAL,
                current_price REAL,
                market_value REAL,
                weight REAL,
                unrealized_pnl REAL,
                unrealized_pnl_pct REAL,
                last_updated TEXT
            );

            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT,
                action TEXT,
                shares REAL,
                price REAL,
                notional REAL,
                rationale TEXT,
                signal_source TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS portfolio_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT,
                total_value REAL,
                cash REAL,
                invested REAL,
                daily_pnl REAL,
                daily_pnl_pct REAL,
                total_pnl REAL,
                total_pnl_pct REAL,
                num_holdings INTEGER,
                holdings_json JSON,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS portfolio_config (
                key TEXT PRIMARY KEY,
                value TEXT
            );
CREATE TABLE IF NOT EXISTS trade_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trade_id INTEGER,
                ticker TEXT,
                action TEXT,
                entry_price REAL,
                review_price REAL,
                pnl_pct REAL,
                review_type TEXT,
                verdict TEXT,
                lesson TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS benchmark (
                date TEXT PRIMARY KEY,
                xlp_price REAL,
                xlp_return_pct REAL,
                portfolio_value REAL,
                portfolio_return_pct REAL
            );

        """)
        self.conn.commit()

    # --- Company Operations ---
    def get_company(self, ticker):
        row = self.conn.execute(
            "SELECT * FROM companies WHERE ticker = ?", (ticker,)
        ).fetchone()
        return dict(row) if row else None

    def upsert_company(self, ticker, **kwargs):
        kwargs["updated_at"] = datetime.now().isoformat()
        existing = self.get_company(ticker)
        if existing:
            sets = ", ".join(f"{k} = ?" for k in kwargs)
            vals = list(kwargs.values()) + [ticker]
            self.conn.execute(
                f"UPDATE companies SET {sets} WHERE ticker = ?", vals
            )
        else:
            kwargs["ticker"] = ticker
            cols = ", ".join(kwargs.keys())
            placeholders = ", ".join("?" for _ in kwargs)
            self.conn.execute(
                f"INSERT INTO companies ({cols}) VALUES ({placeholders})",
                list(kwargs.values()),
            )
        self.conn.commit()


    def add_note(self, ticker, topic, content, source="claude", importance="medium"):
        self.conn.execute(
            """INSERT INTO research_notes (ticker, date, topic, content, source, importance, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (ticker, datetime.now().strftime("%Y-%m-%d"), topic, content, source, importance, datetime.now().isoformat()),
        )
        self.conn.commit()
    # --- Research Notes ---

    def get_recent_notes(self, ticker, days=30):
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        rows = self.conn.execute(
            """SELECT * FROM research_notes
               WHERE ticker = ? AND created_at > ?
               ORDER BY created_at DESC""",
            (ticker, cutoff),
        ).fetchall()
        return [dict(r) for r in rows]

    # --- Financial Models ---
    def save_model(self, ticker, model_type, assumptions, outputs, fair_value, current_price):
        upside = ((fair_value / current_price) - 1) * 100 if current_price else 0
        self.conn.execute(
            """INSERT INTO financial_models
               (ticker, model_type, assumptions, outputs, fair_value, current_price, upside_pct)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (ticker, model_type, json.dumps(assumptions), json.dumps(outputs),
             fair_value, current_price, upside),
        )
        self.conn.commit()

    def get_latest_model(self, ticker, model_type="dcf"):
        row = self.conn.execute(
            """SELECT * FROM financial_models
               WHERE ticker = ? AND model_type = ?
               ORDER BY created_at DESC LIMIT 1""",
            (ticker, model_type),
        ).fetchone()
        return dict(row) if row else None

    # --- Thesis Operations ---
    def set_thesis(self, ticker, stance, bull_case, bear_case, target_price=None, key_catalyst=None, stop_loss=None, timeframe=None):
        self.conn.execute("""
            INSERT INTO theses (ticker, stance, bull_case, bear_case, target_price, key_catalyst, stop_loss, timeframe, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ticker) DO UPDATE SET
                stance=excluded.stance, bull_case=excluded.bull_case, bear_case=excluded.bear_case,
                target_price=excluded.target_price, key_catalyst=excluded.key_catalyst,
                stop_loss=excluded.stop_loss, timeframe=excluded.timeframe,
                updated_at=excluded.updated_at
        """, (ticker, stance, bull_case, bear_case, target_price, key_catalyst, stop_loss, timeframe, datetime.now().isoformat()))
        self.conn.commit()

    def get_thesis(self, ticker):
        row = self.conn.execute("SELECT * FROM theses WHERE ticker = ?", (ticker,)).fetchone()
        return dict(row) if row else None

    def get_all_theses(self):
        rows = self.conn.execute("SELECT * FROM theses ORDER BY ticker").fetchall()
        return [dict(r) for r in rows]

    def delete_thesis(self, ticker):
        self.conn.execute("DELETE FROM theses WHERE ticker = ?", (ticker,))
        self.conn.commit()

    def build_context(self, ticker=None, max_notes=5, query=None, mode="chat"):
        """Build context with token budget. Prioritizes most relevant info."""
        # Token budgets per mode (rough estimate: 1 token ≈ 4 chars)
        budgets = {"chat": 8000, "research": 16000, "monitor": 2000, "trading": 12000}
        max_chars = budgets.get(mode, 8000)
        parts = []
        char_count = 0

        def add(text):
            nonlocal char_count
            if char_count + len(text) > max_chars:
                return False
            parts.append(text)
            char_count += len(text)
            return True

        if ticker:
            company = self.get_company(ticker)
            if company:
                add(f"## {company.get('name', ticker)} ({ticker})")
                add(f"Summary: {company.get('summary', 'No summary yet')[:300]}")
                if mode in ("chat", "research", "trading"):
                    if company.get('bull_case'):
                        add(f"Bull: {company['bull_case']}")
                    if company.get('bear_case'):
                        add(f"Bear: {company['bear_case']}")

            # Thesis — always include
            thesis = self.get_thesis(ticker)
            if thesis:
                add(f"Thesis: {thesis['stance'].upper()} — Bull: {thesis['bull_case'][:100]} | Bear: {thesis['bear_case'][:100]}")
                if thesis.get('key_catalyst'):
                    add(f"Catalyst: {thesis['key_catalyst']}")

            # Research notes — prioritize by importance and recency
            if mode == "research":
                notes = self.get_recent_notes(ticker, days=30)[:max_notes]
            elif mode == "trading":
                notes = self.get_recent_notes(ticker, days=7)[:3]
            elif mode == "chat":
                notes = self.get_recent_notes(ticker, days=7)[:3]
            else:
                notes = self.get_recent_notes(ticker, days=3)[:2]

            # Sort by importance: high first
            importance_order = {"high": 0, "medium": 1, "low": 2}
            notes.sort(key=lambda n: importance_order.get(n.get("importance", "low"), 2))

            if notes:
                add("\nRecent notes:")
                for n in notes:
                    max_len = 500 if mode == "research" else 200 if mode == "trading" else 150
                    if not add(f"- [{n['date']}] {n['topic']}: {n['content'][:max_len]}"):
                        break

            # Model
            if mode in ("chat", "research", "trading"):
                model = self.get_latest_model(ticker)
                if model:
                    add(f"Model: FV ${model['fair_value']:.2f}, Current ${model['current_price']:.2f}, Upside {model['upside_pct']:.1f}%")

        else:
            # No specific ticker — overview
            companies = self.conn.execute(
                "SELECT ticker, name, summary FROM companies WHERE summary IS NOT NULL ORDER BY ticker"
            ).fetchall()
            if companies:
                add("## Coverage (researched):")
                for c in companies:
                    if not add(f"- {c['ticker']}: {(c['summary'] or '')[:80]}"):
                        break

        # Cross-company search
        if query and mode in ("chat", "trading"):
            relevant = self.search_notes(query, limit=3)
            if relevant:
                add("\nRelevant notes:")
                for r in relevant:
                    if not add(f"- [{r['ticker']}] {r['content'][:150]}"):
                        break

        # Portfolio context
        if mode in ("chat", "trading"):
            holdings = self.get_holdings()
            if holdings:
                top = holdings[:10] if mode == "trading" else holdings[:5]
                add(f"\nPortfolio ({len(holdings)} positions):")
                for h in top:
                    if not add(f"- {h['ticker']}: {h['unrealized_pnl_pct']:+.1f}%, {h['weight']:.1f}%"):
                        break

        # Today's intelligence — critical for trading
        if mode == "trading":
            today = datetime.now().strftime("%Y-%m-%d")
            today_intel = self.conn.execute("""
                SELECT ticker, topic, content FROM research_notes
                WHERE date = ? AND importance IN ('high', 'medium')
                ORDER BY CASE importance WHEN 'high' THEN 1 ELSE 2 END, created_at DESC
                LIMIT 10
            """, (today,)).fetchall()
            if today_intel:
                add("\n## Today's Intelligence:")
                for n in today_intel:
                    if not add(f"- [{n['ticker']}] {n['topic']}: {n['content'][:200]}"):
                        break

        return "\n".join(parts) if parts else "No prior research available."

    # --- Portfolio Operations ---
    def get_portfolio_config(self, key, default=None):
        row = self.conn.execute("SELECT value FROM portfolio_config WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_portfolio_config(self, key, value):
        self.conn.execute("""
            INSERT INTO portfolio_config (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
        """, (key, str(value)))
        self.conn.commit()

    def get_holdings(self):
        rows = self.conn.execute("SELECT * FROM portfolio ORDER BY market_value DESC").fetchall()
        return [dict(r) for r in rows]

    def get_holding(self, ticker):
        row = self.conn.execute("SELECT * FROM portfolio WHERE ticker = ?", (ticker,)).fetchone()
        return dict(row) if row else None

    def upsert_holding(self, ticker, shares, avg_cost, current_price):
        market_value = shares * current_price
        unrealized_pnl = (current_price - avg_cost) * shares
        unrealized_pnl_pct = ((current_price / avg_cost) - 1) * 100 if avg_cost else 0
        self.conn.execute("""
            INSERT INTO portfolio (ticker, shares, avg_cost, current_price, market_value, weight, unrealized_pnl, unrealized_pnl_pct, last_updated)
            VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?)
            ON CONFLICT(ticker) DO UPDATE SET
                shares=excluded.shares, avg_cost=excluded.avg_cost, current_price=excluded.current_price,
                market_value=excluded.market_value, unrealized_pnl=excluded.unrealized_pnl,
                unrealized_pnl_pct=excluded.unrealized_pnl_pct, last_updated=excluded.last_updated
        """, (ticker, shares, avg_cost, current_price, market_value, unrealized_pnl, unrealized_pnl_pct, datetime.now().isoformat()))
        self.conn.commit()

    def remove_holding(self, ticker):
        self.conn.execute("DELETE FROM portfolio WHERE ticker = ?", (ticker,))
        self.conn.commit()

    def update_weights(self):
        holdings = self.get_holdings()
        cash = float(self.get_portfolio_config("cash", "0"))
        total = sum(h["market_value"] for h in holdings) + cash
        if total > 0:
            for h in holdings:
                weight = (h["market_value"] / total) * 100
                self.conn.execute("UPDATE portfolio SET weight = ? WHERE ticker = ?", (weight, h["ticker"]))
        self.conn.commit()

    def log_trade(self, ticker, action, shares, price, rationale, signal_source="agent"):
        notional = shares * price
        self.conn.execute("""
            INSERT INTO trades (ticker, action, shares, price, notional, rationale, signal_source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (ticker, action, shares, price, notional, rationale, signal_source))
        self.conn.commit()

    def get_recent_trades(self, limit=20):
        rows = self.conn.execute("SELECT * FROM trades ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def save_snapshot(self, date, total_value, cash, invested, daily_pnl, daily_pnl_pct, total_pnl, total_pnl_pct, num_holdings, holdings_json):
        self.conn.execute("""
            INSERT INTO portfolio_snapshots (date, total_value, cash, invested, daily_pnl, daily_pnl_pct, total_pnl, total_pnl_pct, num_holdings, holdings_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (date, total_value, cash, invested, daily_pnl, daily_pnl_pct, total_pnl, total_pnl_pct, num_holdings, holdings_json))
        self.conn.commit()

    def get_snapshots(self, days=30):
        rows = self.conn.execute("""
            SELECT * FROM portfolio_snapshots ORDER BY date DESC LIMIT ?
        """, (days,)).fetchall()
        return [dict(r) for r in rows]

   # --- Trade Reviews ---
    def save_trade_review(self, trade_id, ticker, action, entry_price, review_price, pnl_pct, review_type, verdict, lesson):
        self.conn.execute("""
            INSERT INTO trades (ticker, action, shares, price, notional, rationale, signal_source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticker, action, shares, price, notional, rationale, signal_source, datetime.now().isoformat()))
        self.conn.commit()
    def get_trade_reviews(self, limit=20):
        rows = self.conn.execute("SELECT * FROM trade_reviews ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_lessons_learned(self, limit=10):
        rows = self.conn.execute("""
            SELECT ticker, action, verdict, lesson, pnl_pct FROM trade_reviews
            WHERE verdict IN ('bad', 'terrible')
            ORDER BY created_at DESC LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_unreviewed_trades(self, days_ago, review_type):
        """Get trades from N days ago that haven't been reviewed yet."""
        from datetime import timedelta
        target_date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
        rows = self.conn.execute("""
            SELECT t.* FROM trades t
            WHERE DATE(t.created_at) = ?
            AND t.id NOT IN (
                SELECT trade_id FROM trade_reviews WHERE review_type = ?
            )
        """, (target_date, review_type)).fetchall()
        return [dict(r) for r in rows]

    # --- Benchmark ---
    def save_benchmark(self, date, xlp_price, xlp_return_pct, portfolio_value, portfolio_return_pct):
        self.conn.execute("""
            INSERT INTO benchmark (date, xlp_price, xlp_return_pct, portfolio_value, portfolio_return_pct)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                xlp_price=excluded.xlp_price, xlp_return_pct=excluded.xlp_return_pct,
                portfolio_value=excluded.portfolio_value, portfolio_return_pct=excluded.portfolio_return_pct
        """, (date, xlp_price, xlp_return_pct, portfolio_value, portfolio_return_pct))
        self.conn.commit()

    def get_benchmark_history(self, days=90):
        rows = self.conn.execute("""
            SELECT * FROM benchmark ORDER BY date DESC LIMIT ?
        """, (days,)).fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.conn.close()
