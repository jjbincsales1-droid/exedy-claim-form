"""
FastAPI router for the reorder API.

Routes:
  POST /upload          — Upload 7 input files, get back a session_id
  POST /upload-sample   — Pre-load built-in sample data into a session, get back a session_id
  POST /run             — Run reorder analysis for a session, get back FG+RM tables
  GET  /download/{session_id} — Download the generated Excel file
"""

import io
import shutil
import sys
import uuid
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from models.schemas import RunRequest, RunResponse
from services import reorder_service

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SAMPLE_DIR = PROJECT_ROOT / ".tmp" / "reorder_inputs"

SAMPLE_SHEETS = [
    ("sales",  "sales_history",              "Sales History",              ["item_id", "month", "qty_sold"]),
    ("fg_soh", "stock_on_hand_fg",           "FG Stock on Hand",           ["item_id", "qty_on_hand"]),
    ("rm_soh", "stock_on_hand_rm",           "RM Stock on Hand",           ["item_id", "qty_on_hand"]),
    ("on_order",   "on_order",   "Stock on Order", ["item_id", "qty_on_order"]),
    ("backorders", "backorders", "Backorders",     ["item_id", "qty_backordered"]),
    ("bom",    "bom",                        "Bill of Materials",          ["fg_item_id", "rm_item_id", "qty_per_unit"]),
    ("moq",    "supplier_price_list",        "Supplier Price List (MOQs)", ["item_id", "moq", "country_of_origin"]),
]

SAMPLE_INDEX = {field: (filename, sheet_name) for field, filename, sheet_name, _ in SAMPLE_SHEETS}

router = APIRouter()


def _load_sample_df(field: str, filename: str) -> pd.DataFrame:
    """Load the sample CSV/Excel for a given field. Raises HTTPException if not found."""
    for ext in (".csv", ".xlsx", ".xls"):
        for stem in (filename, field):
            path = SAMPLE_DIR / f"{stem}{ext}"
            if path.exists():
                return pd.read_csv(path) if ext == ".csv" else pd.read_excel(path)
    raise HTTPException(status_code=404, detail=f"Sample file for '{field}' not found.")


def _excel_response(df: pd.DataFrame, sheet_name: str, filename: str) -> StreamingResponse:
    """Write a DataFrame to a single-sheet Excel BytesIO and return as StreamingResponse."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=sheet_name, index=False)
        ws = writer.sheets[sheet_name]
        for col_idx, col in enumerate(df.columns, 1):
            max_len = max(len(str(col)), df[col].astype(str).str.len().max())
            ws.column_dimensions[ws.cell(1, col_idx).column_letter].width = min(max_len + 2, 40)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/sample-data")
def download_sample_data():
    """Download all 7 sample datasets as a multi-sheet Excel workbook."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for field, filename, sheet_name, _ in SAMPLE_SHEETS:
            df = _load_sample_df(field, filename)
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            ws = writer.sheets[sheet_name]
            for col_idx, col in enumerate(df.columns, 1):
                max_len = max(len(str(col)), df[col].astype(str).str.len().max())
                ws.column_dimensions[ws.cell(1, col_idx).column_letter].width = min(max_len + 2, 40)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="reorder_sample_data.xlsx"'},
    )


@router.get("/sample-data/{field}")
def download_sample_field(field: str):
    """Download the sample Excel for a single input field (e.g. /sample-data/sales)."""
    if field not in SAMPLE_INDEX:
        raise HTTPException(status_code=404, detail=f"Unknown field '{field}'. Valid fields: {list(SAMPLE_INDEX)}")
    filename, sheet_name = SAMPLE_INDEX[field]
    df = _load_sample_df(field, filename)
    return _excel_response(df, sheet_name, f"sample_{field}.xlsx")


@router.post("/upload")
async def upload_files(
    sales:      UploadFile = File(..., description="Sales history (item_id, month, qty_sold)"),
    fg_soh:     UploadFile = File(..., description="FG stock on hand (item_id, qty_on_hand)"),
    rm_soh:     UploadFile = File(..., description="RM stock on hand (item_id, qty_on_hand)"),
    on_order:   UploadFile = File(..., description="Stock on order (item_id, qty_on_order)"),
    backorders: UploadFile = File(..., description="Backorders (item_id, qty_backordered)"),
    bom:        UploadFile = File(..., description="Bill of materials (fg_item_id, rm_item_id, qty_per_unit)"),
    moq:        UploadFile = File(..., description="Supplier price list (item_id, moq)"),
):
    """
    Accept all 7 input files and save them to a session directory.
    Returns a session_id to use for subsequent /run and /download calls.
    """
    session_id = str(uuid.uuid4())
    files = {
        "sales":      sales,
        "fg_soh":     fg_soh,
        "rm_soh":     rm_soh,
        "on_order":   on_order,
        "backorders": backorders,
        "bom":        bom,
        "moq":        moq,
    }
    try:
        await reorder_service.save_uploads(session_id, files)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save uploads: {exc}") from exc

    return {"session_id": session_id}


@router.post("/upload-sample")
def upload_sample():
    """
    Create a new session pre-loaded with the built-in sample data files.
    Returns a session_id that can be passed directly to /run — no file upload needed.
    Useful for testing and demos.
    """
    session_id = str(uuid.uuid4())
    input_dir = reorder_service.SESSIONS_DIR / session_id / "inputs"
    input_dir.mkdir(parents=True, exist_ok=True)

    for field, filename, _, _ in SAMPLE_SHEETS:
        # Try to find sample file by stem name then field name, csv or excel
        copied = False
        for stem in (filename, field):
            for ext in (".csv", ".xlsx", ".xls"):
                src = SAMPLE_DIR / f"{stem}{ext}"
                if src.exists():
                    shutil.copy(src, input_dir / f"{field}{ext}")
                    copied = True
                    break
            if copied:
                break
        if not copied:
            raise HTTPException(
                status_code=500,
                detail=f"Sample file for field '{field}' not found in {SAMPLE_DIR}",
            )

    return {"session_id": session_id}


@router.post("/run", response_model=RunResponse)
async def run_analysis(request: RunRequest):
    """
    Run the full reorder pipeline for an uploaded session.
    Returns finished goods and raw material reorder tables as JSON,
    plus a summary and the output filename for download.
    """
    try:
        result = reorder_service.run_analysis(request.session_id, request.run_date)
        return result
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc


@router.get("/download/{session_id}")
def download_output(session_id: str):
    """
    Download the full Excel workbook (FG Production Plan + RM Purchase Orders + country sheets)
    for a completed session.  Triggers a browser file download dialog.
    """
    path = reorder_service.get_output_path(session_id)
    if not path or not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Output file not found. Run the analysis first.",
        )
    return FileResponse(
        path=str(path),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=path.name,
        headers={"Content-Disposition": f'attachment; filename="{path.name}"'},
    )


@router.get("/download-fg/{session_id}")
def download_fg_output(session_id: str):
    """
    Download just the FG Production Plan sheet as a standalone Excel file.
    Useful when only the production schedule (not RM purchase orders) is needed.
    """
    path = reorder_service.get_output_path(session_id)
    if not path or not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Output file not found. Run the analysis first.",
        )
    try:
        fg_df = pd.read_excel(path, sheet_name="FG Production Plan")
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read FG Production Plan sheet: {exc}",
        ) from exc

    run_date = path.stem.replace("reorder_", "")   # e.g. "2026-02-23"
    filename = f"fg_production_plan_{run_date}.xlsx"
    return _excel_response(fg_df, "FG Production Plan", filename)


@router.get("/download-rm/{session_id}")
def download_rm_output(session_id: str):
    """
    Download just the RM Purchase Orders sheet as a standalone Excel file.
    Useful when only the purchasing list (not the FG production schedule) is needed.
    """
    path = reorder_service.get_output_path(session_id)
    if not path or not path.exists():
        raise HTTPException(
            status_code=404,
            detail="Output file not found. Run the analysis first.",
        )
    try:
        rm_df = pd.read_excel(path, sheet_name="RM Purchase Orders")
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read RM Purchase Orders sheet: {exc}",
        ) from exc

    run_date = path.stem.replace("reorder_", "")   # e.g. "2026-02-23"
    filename = f"rm_purchase_orders_{run_date}.xlsx"
    return _excel_response(rm_df, "RM Purchase Orders", filename)
