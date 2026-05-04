import logging
from config.settings import DATABRICKS_CATALOG, DATABRICKS_SCHEMA, DATABRICKS_HOST, DATABRICKS_HTTP_PATH, DATABRICKS_TOKEN

log = logging.getLogger(__name__)

# Table name constants
BRONZE_EMAILS = "bronze_emails"
SILVER_PARSED = "silver_parsed_research"
GOLD_SUMMARIES = "gold_research_summaries"
THESES = "theses"
FX_ALERTS = "fx_alerts"
MORNING_BRIEFINGS = "morning_briefings"
BROKER_LIST = "broker_list"
CONFIG = "config"


def full_table_name(table: str) -> str:
    """Return fully qualified table name: catalog.schema.table."""
    return f"{DATABRICKS_CATALOG}.{DATABRICKS_SCHEMA}.{table}"


def get_spark():
    """Try to get SparkSession from Databricks runtime. Returns None if not available."""
    try:
        from pyspark.sql import SparkSession
        spark = SparkSession.builder.getOrCreate()
        spark.sql("SELECT 1")
        return spark
    except Exception:
        return None


def _get_connector_connection():
    """Get a databricks-sql-connector connection for use outside Databricks."""
    from databricks import sql as dbsql
    return dbsql.connect(
        server_hostname=DATABRICKS_HOST,
        http_path=DATABRICKS_HTTP_PATH,
        access_token=DATABRICKS_TOKEN,
    )


def execute_sql(sql_str: str, params: dict = None) -> list[dict]:
    """Execute SQL and return results as list of dicts.

    Uses Spark when inside Databricks, databricks-sql-connector otherwise.
    """
    spark = get_spark()

    if spark is not None:
        try:
            if params:
                for key, val in params.items():
                    placeholder = f":{key}"
                    if isinstance(val, str):
                        sql_str = sql_str.replace(placeholder, f"'{val}'")
                    elif val is None:
                        sql_str = sql_str.replace(placeholder, "NULL")
                    else:
                        sql_str = sql_str.replace(placeholder, str(val))
            df = spark.sql(sql_str)
            return [row.asDict() for row in df.collect()]
        except Exception as e:
            log.error(f"Spark SQL failed: {e}")
            raise
    else:
        conn = _get_connector_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(sql_str, params)
            if cursor.description:
                columns = [col[0] for col in cursor.description]
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
            return []
        finally:
            conn.close()


def read_table(table_name: str, filters: dict = None, limit: int = None) -> list[dict]:
    """Read rows from a Delta table with optional filters."""
    fqn = full_table_name(table_name)
    sql = f"SELECT * FROM {fqn}"

    where_clauses = []
    if filters:
        for col, val in filters.items():
            if isinstance(val, bool):
                where_clauses.append(f"{col} = {str(val).upper()}")
            elif val is None:
                where_clauses.append(f"{col} IS NULL")
            elif isinstance(val, (int, float)):
                where_clauses.append(f"{col} = {val}")
            else:
                escaped = str(val).replace("'", "''")
                where_clauses.append(f"{col} = '{escaped}'")

    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)

    if limit:
        sql += f" LIMIT {limit}"

    return execute_sql(sql)


def write_row(table_name: str, data: dict):
    """Insert a single row into a Delta table."""
    write_rows(table_name, [data])


def write_rows(table_name: str, rows: list[dict]):
    """Insert multiple rows into a Delta table."""
    if not rows:
        return

    fqn = full_table_name(table_name)
    columns = list(rows[0].keys())
    col_str = ", ".join(columns)

    value_rows = []
    for row in rows:
        vals = []
        for col in columns:
            v = row.get(col)
            if v is None:
                vals.append("NULL")
            elif isinstance(v, bool):
                vals.append(str(v).upper())
            elif isinstance(v, (int, float)):
                vals.append(str(v))
            elif isinstance(v, list):
                elements = ", ".join(f"'{str(e).replace(chr(39), chr(39)+chr(39))}'" for e in v)
                vals.append(f"ARRAY({elements})")
            else:
                escaped = str(v).replace("'", "''")
                vals.append(f"'{escaped}'")
        value_rows.append(f"({', '.join(vals)})")

    sql = f"INSERT INTO {fqn} ({col_str}) VALUES {', '.join(value_rows)}"
    execute_sql(sql)


def update_rows(table_name: str, updates: dict, filters: dict):
    """Update rows matching filters with the given values."""
    fqn = full_table_name(table_name)

    set_parts = []
    for col, val in updates.items():
        if val is None:
            set_parts.append(f"{col} = NULL")
        elif isinstance(val, bool):
            set_parts.append(f"{col} = {str(val).upper()}")
        elif isinstance(val, (int, float)):
            set_parts.append(f"{col} = {val}")
        else:
            escaped = str(val).replace("'", "''")
            set_parts.append(f"{col} = '{escaped}'")

    where_parts = []
    for col, val in filters.items():
        if isinstance(val, bool):
            where_parts.append(f"{col} = {str(val).upper()}")
        elif isinstance(val, (int, float)):
            where_parts.append(f"{col} = {val}")
        else:
            escaped = str(val).replace("'", "''")
            where_parts.append(f"{col} = '{escaped}'")

    sql = f"UPDATE {fqn} SET {', '.join(set_parts)} WHERE {' AND '.join(where_parts)}"
    execute_sql(sql)
