"""
Reorder service: wraps execution/monthly_reorder.py functions for use by the FastAPI app.

Key concerns handled here:
  1. sys.path manipulation so execution/ is importable from web/backend/
  2. SystemExit interception — load_csv() calls sys.exit() on error; we catch it
     and re-raise as ValueError so FastAPI returns HTTP 422 instead of dying
  3. NaN serialization — pandas NaN is not JSON-serializable; replaced with None
  4. Session directory management (upload staging + output retrieval)
"""

import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from services import db_service  # noqa: E402 (imported after sys.path is extended below)

# ---------------------------------------------------------------------------
# Path setup — add project root so `execution` package is importable
# ---------------------------------------------------------------------------
# File is at: CCVID/web/backend/services/reorder_service.py
#   parents[0] = services/
#   parents[1] = backend/
#   parents[2] = web/
#   parents[3] = CCVID/  ← project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from execution.monthly_reorder import (  # noqa: E402
    load_csv,
    calc_avg_monthly_demand,
    classify_abcd,
    calc_fg_reorder,
    calc_spike_flags,
    calc_seasonal_indices,
    calc_seasonal_target,
    classify_seasonal_spikes,
    calc_rm_reorder,
    calc_can_build,
    write_output,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SESSIONS_DIR = PROJECT_ROOT / ".tmp" / "reorder_sessions"

REQUIRED_COLS: Dict[str, List[str]] = {
    "sales":      ["item_id", "month", "qty_sold"],
    "fg_soh":     ["item_id", "qty_on_hand"],
    "rm_soh":     ["item_id", "qty_on_hand"],
    "on_order":   ["item_id", "qty_on_order"],
    "backorders": ["item_id", "qty_backordered"],
    "bom":        ["fg_item_id", "rm_item_id", "qty_per_unit"],
    "moq":        ["item_id", "moq", "country_of_origin"],
}


# ---------------------------------------------------------------------------
# Session helpers
# ---------------------------------------------------------------------------

async def save_uploads(session_id: str, files: Dict) -> None:
    """Save uploaded files to the session input directory and persist to DB."""
    input_dir = SESSIONS_DIR / session_id / "inputs"
    input_dir.mkdir(parents=True, exist_ok=True)

    # Register session in DB immediately
    db_service.create_session(session_id)

    loaded_dfs: Dict[str, pd.DataFrame] = {}
    for field_name, upload_file in files.items():
        ext = Path(upload_file.filename).suffix if upload_file.filename else ".csv"
        if ext not in (".csv", ".xlsx", ".xls"):
            ext = ".csv"
        dest = input_dir / f"{field_name}{ext}"
        content = await upload_file.read()
        dest.write_bytes(content)

        # Read back so we can persist to DB (file already validated on /run, so
        # we do a best-effort read here — failures are non-fatal)
        try:
            if ext == ".csv":
                loaded_dfs[field_name] = pd.read_csv(dest)
            else:
                loaded_dfs[field_name] = pd.read_excel(dest)
        except Exception:
            pass  # DB persistence is optional; file is still saved to disk

    db_service.save_input_tables(session_id, loaded_dfs)


def get_output_path(session_id: str) -> Optional[Path]:
    """Return the path to the generated Excel file for a session, or None."""
    output_dir = SESSIONS_DIR / session_id / "outputs"
    if not output_dir.exists():
        return None
    xlsx_files = sorted(output_dir.glob("reorder_*.xlsx"), key=lambda p: p.stat().st_mtime)
    return xlsx_files[-1] if xlsx_files else None


def cleanup_old_sessions(max_age_hours: int = 24) -> None:
    """Delete session directories older than max_age_hours."""
    if not SESSIONS_DIR.exists():
        return
    cutoff = datetime.now().timestamp() - (max_age_hours * 3600)
    for session_dir in SESSIONS_DIR.iterdir():
        if session_dir.is_dir() and session_dir.stat().st_mtime < cutoff:
            shutil.rmtree(session_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Core analysis
# ---------------------------------------------------------------------------

def _find_file(input_dir: Path, field: str) -> str:
    """Find uploaded file for a given field, trying all supported extensions."""
    for ext in (".csv", ".xlsx", ".xls"):
        p = input_dir / f"{field}{ext}"
        if p.exists():
            return str(p)
    raise FileNotFoundError(
        f"Upload for '{field}' not found in session. "
        f"Please re-upload and ensure all 7 files are included."
    )


def _safe_load(field: str, input_dir: Path) -> pd.DataFrame:
    """
    Load and validate a CSV/Excel input file.
    Converts SystemExit (from load_csv's sys.exit calls) into ValueError
    so FastAPI returns HTTP 422 rather than killing the worker process.
    """
    path = _find_file(input_dir, field)
    try:
        return load_csv(path, REQUIRED_COLS[field])
    except SystemExit as exc:
        raise ValueError(str(exc)) from exc


def _serialize(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Serialize a DataFrame to a JSON-safe list of dicts. NaN → None."""
    return df.where(df.notna(), other=None).to_dict(orient="records")


def run_analysis(session_id: str, run_date_str: Optional[str] = None) -> Dict[str, Any]:
    """
    Run the full reorder pipeline for a session.
    Returns a dict matching RunResponse schema.
    """
    input_dir = SESSIONS_DIR / session_id / "inputs"
    output_dir = SESSIONS_DIR / session_id / "outputs"

    if not input_dir.exists():
        raise FileNotFoundError(f"Session '{session_id}' not found. Please upload files first.")

    output_dir.mkdir(exist_ok=True)

    # Parse run date
    run_date = (
        date.today()
        if not run_date_str
        else datetime.strptime(run_date_str, "%Y-%m-%d").date()
    )

    # Load all inputs (raises ValueError on bad data)
    sales_df      = _safe_load("sales",      input_dir)
    fg_soh_df     = _safe_load("fg_soh",     input_dir)
    rm_soh_df     = _safe_load("rm_soh",     input_dir)
    on_order_df   = _safe_load("on_order",   input_dir)
    backorders_df = _safe_load("backorders", input_dir)
    bom_df        = _safe_load("bom",        input_dir)
    moq_df        = _safe_load("moq",        input_dir)

    # Merge on_order + backorders into the combined orders_df expected by the pipeline
    orders_df = pd.merge(
        on_order_df[["item_id", "qty_on_order"]],
        backorders_df[["item_id", "qty_backordered"]],
        on="item_id", how="outer"
    ).fillna(0)

    # Run pipeline (same sequence as monthly_reorder.main())
    demand_df = calc_avg_monthly_demand(sales_df, run_date)
    demand_df = classify_abcd(demand_df)
    fg_df     = calc_fg_reorder(demand_df, fg_soh_df, orders_df, moq_df)
    fg_df          = calc_spike_flags(fg_df, sales_df, run_date)
    seasonal_idx   = calc_seasonal_indices(sales_df)
    fg_df          = calc_seasonal_target(fg_df, seasonal_idx, run_date)
    fg_df          = classify_seasonal_spikes(fg_df, seasonal_idx)
    rm_df          = calc_rm_reorder(fg_df, bom_df, rm_soh_df, orders_df, moq_df)
    fg_df          = calc_can_build(fg_df, bom_df, rm_soh_df)

    # Write Excel output to session output dir
    write_output(fg_df, rm_df, str(output_dir), run_date)

    # Build summary counts
    run_date_str = run_date.strftime("%Y-%m-%d")
    summary = {
        "fg_total":               len(fg_df),
        "fg_production_required": int(fg_df["status"].str.startswith("Order Required").sum()),
        "fg_excess":              int((fg_df["status"] == "Excess Stock").sum()),
        "fg_no_demand":           int((fg_df["status"] == "No Demand History").sum()),
        "fg_spikes":              int((fg_df["spike_count"] > 0).sum()) if "spike_count" in fg_df.columns else 0,
        "fg_seasonal_adj":        int((fg_df["seasonal_factor"] > 1.05).sum()) if "seasonal_factor" in fg_df.columns else 0,
        "rm_total":               len(rm_df),
        "rm_order_required":      int(rm_df["status"].str.startswith("Order Required").sum()) if not rm_df.empty else 0,
    }

    # Persist outputs to DB (non-fatal if DB is not configured)
    db_service.save_output_tables(session_id, fg_df, rm_df, summary, run_date_str)

    return {
        "session_id":      session_id,
        "run_date":        run_date_str,
        "fg_data":         _serialize(fg_df),
        "rm_data":         _serialize(rm_df) if not rm_df.empty else [],
        "summary":         summary,
        "output_filename": f"reorder_{run_date_str}.xlsx",
    }
