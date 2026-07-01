"""
Database service: persists session data, inputs, and outputs to MySQL.

Reads connection config from environment variables:
  DB_HOST     — default: localhost
  DB_PORT     — default: 3306
  DB_NAME     — default: exedy_reorder
  DB_USER     — required
  DB_PASSWORD — required

If DB_USER is not set the module degrades gracefully — all functions become
no-ops so the app still works without a database configured.
"""

import os
import logging
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

def _db_configured() -> bool:
    """Return True only if DB credentials are present in the environment."""
    return bool(os.getenv("DB_USER"))


@contextmanager
def _get_conn():
    """
    Yield a pymysql connection, committing on success or rolling back on error.
    Closes the connection when the context exits.
    """
    import pymysql  # imported lazily so missing package only errors when DB is configured

    conn = pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        db=os.getenv("DB_NAME", "exedy_reorder"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD", ""),
        charset="utf8mb4",
        autocommit=False,
    )
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _bulk_insert(cursor, table: str, rows: List[Dict[str, Any]]) -> None:
    """Insert a list of dicts into `table`. Skips if rows is empty."""
    if not rows:
        return
    cols = list(rows[0].keys())
    placeholders = ", ".join(["%s"] * len(cols))
    col_names = ", ".join(f"`{c}`" for c in cols)
    sql = f"INSERT INTO `{table}` ({col_names}) VALUES ({placeholders})"
    values = [tuple(row[c] for c in cols) for row in rows]
    cursor.executemany(sql, values)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def create_session(session_id: str) -> None:
    """Insert a new session row with status='uploaded'."""
    if not _db_configured():
        return
    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO sessions (session_id, status) VALUES (%s, 'uploaded')",
                    (session_id,),
                )
    except Exception as exc:
        logger.warning("DB: create_session failed — %s", exc)


def update_session_status(session_id: str, status: str, run_date: Optional[str] = None) -> None:
    """Update the status (and optionally run_date) of a session."""
    if not _db_configured():
        return
    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                if run_date:
                    cur.execute(
                        "UPDATE sessions SET status=%s, run_date=%s WHERE session_id=%s",
                        (status, run_date, session_id),
                    )
                else:
                    cur.execute(
                        "UPDATE sessions SET status=%s WHERE session_id=%s",
                        (status, session_id),
                    )
    except Exception as exc:
        logger.warning("DB: update_session_status failed — %s", exc)


def save_input_tables(session_id: str, inputs: Dict[str, pd.DataFrame]) -> None:
    """
    Persist all 7 input DataFrames to their respective tables.

    Expected keys in `inputs`:
      sales, fg_soh, rm_soh, on_order, backorders, bom, moq
    """
    if not _db_configured():
        return

    table_map = {
        "sales":      "sales_history",
        "fg_soh":     "fg_stock_on_hand",
        "rm_soh":     "rm_stock_on_hand",
        "on_order":   "stock_on_order",
        "backorders": "backorders",
        "bom":        "bom",
        "moq":        "moq",
    }

    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                for field, df in inputs.items():
                    table = table_map.get(field)
                    if table is None or df is None or df.empty:
                        continue
                    rows = df.where(df.notna(), other=None).to_dict(orient="records")
                    # Prepend session_id to every row
                    for row in rows:
                        row["session_id"] = session_id
                    _bulk_insert(cur, table, rows)
    except Exception as exc:
        logger.warning("DB: save_input_tables failed — %s", exc)


def save_output_tables(
    session_id: str,
    fg_df: pd.DataFrame,
    rm_df: pd.DataFrame,
    summary: Dict[str, Any],
    run_date: str,
) -> None:
    """
    Persist FG reorder results, RM reorder results, and run summary to the DB.
    Also updates the session status to 'complete' with the run_date.
    """
    if not _db_configured():
        return

    # Columns we want to store from fg_df (subset — schema-safe)
    fg_cols = [
        "item_id", "avg_monthly_demand", "abc_class",
        "qty_on_hand", "qty_on_order", "reorder_qty",
        "status", "spike_count", "seasonal_factor", "can_build",
    ]
    rm_cols = [
        "item_id", "qty_on_hand", "qty_on_order", "reorder_qty", "status",
    ]

    def _safe_rows(df: pd.DataFrame, wanted_cols: List[str]) -> List[Dict]:
        available = [c for c in wanted_cols if c in df.columns]
        return df[available].where(df[available].notna(), other=None).to_dict(orient="records")

    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                # FG reorder
                fg_rows = _safe_rows(fg_df, fg_cols)
                for row in fg_rows:
                    row["session_id"] = session_id
                _bulk_insert(cur, "fg_reorder", fg_rows)

                # RM reorder
                if not rm_df.empty:
                    rm_rows = _safe_rows(rm_df, rm_cols)
                    for row in rm_rows:
                        row["session_id"] = session_id
                    _bulk_insert(cur, "rm_reorder", rm_rows)

                # Run summary
                cur.execute(
                    """
                    INSERT INTO run_summary
                      (session_id, fg_total, fg_production_required, fg_excess,
                       fg_no_demand, fg_spikes, fg_seasonal_adj, rm_total, rm_order_required)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        session_id,
                        summary.get("fg_total", 0),
                        summary.get("fg_production_required", 0),
                        summary.get("fg_excess", 0),
                        summary.get("fg_no_demand", 0),
                        summary.get("fg_spikes", 0),
                        summary.get("fg_seasonal_adj", 0),
                        summary.get("rm_total", 0),
                        summary.get("rm_order_required", 0),
                    ),
                )

                # Mark session complete
                cur.execute(
                    "UPDATE sessions SET status='complete', run_date=%s WHERE session_id=%s",
                    (run_date, session_id),
                )
    except Exception as exc:
        logger.warning("DB: save_output_tables failed — %s", exc)
