"""
Pydantic request/response models for the reorder API.
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class RunRequest(BaseModel):
    session_id: str
    run_date: Optional[str] = None  # "YYYY-MM-DD" — defaults to today if omitted


class ReorderSummary(BaseModel):
    fg_total: int
    fg_production_required: int
    fg_excess: int
    fg_no_demand: int
    fg_spikes: int = 0
    fg_seasonal_adj: int = 0
    rm_total: int
    rm_order_required: int


class RunResponse(BaseModel):
    session_id: str
    run_date: str
    fg_data: List[Dict[str, Any]]
    rm_data: List[Dict[str, Any]]
    summary: ReorderSummary
    output_filename: str
