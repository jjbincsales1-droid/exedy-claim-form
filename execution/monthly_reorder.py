"""
Monthly Reorder System
======================
Automated reorder recommendations based on:
  - ABC/D classification from 12-month sales history
  - Target stock multipliers (A=3mo, B=2mo, C/D=1mo)
  - Net reorder qty = target - (SOH + on_order) + backorders
  - BOM explosion for raw material requirements
  - MOQ rounding

Usage:
    python execution/monthly_reorder.py \
      --sales .tmp/reorder_inputs/sales_history.csv \
      --fg-soh .tmp/reorder_inputs/stock_on_hand_fg.csv \
      --rm-soh .tmp/reorder_inputs/stock_on_hand_rm.csv \
      --orders .tmp/reorder_inputs/stock_on_order.csv \
      --bom .tmp/reorder_inputs/bom.csv \
      --moq .tmp/reorder_inputs/supplier_price_list.csv \
      --output .tmp/reorder_outputs/
"""

import argparse
import math
import os
import sys
from datetime import date, datetime
from dateutil.relativedelta import relativedelta

import pandas as pd


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_csv(path: str, required_cols: list[str]) -> pd.DataFrame:
    """Load a CSV or Excel file and validate required columns exist."""
    if not os.path.exists(path):
        sys.exit(f"ERROR: File not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    df = pd.read_excel(path) if ext in (".xlsx", ".xls") else pd.read_csv(path)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        sys.exit(f"ERROR: {path} is missing columns: {missing}")
    return df


def apply_moq(qty: float, moq: float) -> float:
    """Round qty up to the nearest MOQ."""
    if moq <= 0 or pd.isna(moq):
        return qty
    return math.ceil(qty / moq) * moq


# ---------------------------------------------------------------------------
# Step 1: Average Monthly Demand
# ---------------------------------------------------------------------------

def calc_avg_monthly_demand(sales_df: pd.DataFrame, run_date: date) -> pd.DataFrame:
    """
    Filter to last 12 calendar months, calculate average monthly demand per item.
    Returns DataFrame with columns: item_id, total_qty_sold, months_of_data, avg_monthly_demand
    """
    # Parse month column to period
    sales_df["month"] = pd.to_datetime(sales_df["month"], format="%Y-%m")

    # Last 12 complete months (excludes current partial month)
    cutoff_start = (run_date.replace(day=1) - relativedelta(months=12))
    cutoff_end   = run_date.replace(day=1) - relativedelta(days=1)

    mask = (sales_df["month"].dt.date >= cutoff_start) & \
           (sales_df["month"].dt.date <= cutoff_end)
    filtered = sales_df[mask].copy()

    # Count distinct months present per item to handle sparse data
    months_per_item = (
        filtered.groupby("item_id")["month"]
        .nunique()
        .reset_index()
        .rename(columns={"month": "months_of_data"})
    )

    totals = (
        filtered.groupby("item_id")["qty_sold"]
        .sum()
        .reset_index()
        .rename(columns={"qty_sold": "total_qty_sold"})
    )

    demand = totals.merge(months_per_item, on="item_id", how="left")
    # Use actual months present (max 12); protects against using 12 when data is sparse
    demand["avg_monthly_demand"] = (
        demand["total_qty_sold"] / demand["months_of_data"].clip(upper=12)
    ).round(4)

    return demand


# ---------------------------------------------------------------------------
# Step 2: ABC/D Classification
# ---------------------------------------------------------------------------

def classify_abcd(demand_df: pd.DataFrame) -> pd.DataFrame:
    """
    Classify items into A/B/C/D movers based on cumulative % of total qty sold.
      A: 0–70%   (top movers)
      B: 70–85%
      C: 85–95%
      D: 95–100%
    Returns demand_df with added columns: pct_of_total, cumulative_pct, abc_class
    """
    df = demand_df.copy().sort_values("total_qty_sold", ascending=False).reset_index(drop=True)

    total_qty = df["total_qty_sold"].sum()
    df["pct_of_total"] = (df["total_qty_sold"] / total_qty * 100).round(4) if total_qty > 0 else 0
    df["cumulative_pct"] = df["pct_of_total"].cumsum().round(4)

    def _classify(cum_pct):
        if cum_pct <= 70:
            return "A"
        elif cum_pct <= 85:
            return "B"
        elif cum_pct <= 95:
            return "C"
        else:
            return "D"

    df["abc_class"] = df["cumulative_pct"].apply(_classify)
    return df


# ---------------------------------------------------------------------------
# Step 3 & 4: Target Stock and Net Reorder Qty (Finished Goods)
# ---------------------------------------------------------------------------

MULTIPLIERS = {"A": 3, "B": 2, "C": 1, "D": 1}


def calc_fg_reorder(
    demand_df: pd.DataFrame,
    fg_soh_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    moq_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Merge demand with SOH, orders, and MOQ.
    Compute target stock, net reorder qty, apply MOQ, assign status.
    """
    df = demand_df.copy()

    # Apply multiplier
    df["stock_multiplier"] = df["abc_class"].map(MULTIPLIERS)
    df["target_stock"] = (df["avg_monthly_demand"] * df["stock_multiplier"]).round(0)

    # Merge FG stock on hand
    df = df.merge(
        fg_soh_df[["item_id", "qty_on_hand"]].rename(columns={"qty_on_hand": "fg_qty_on_hand"}),
        on="item_id", how="left"
    )
    df["fg_qty_on_hand"] = df["fg_qty_on_hand"].fillna(0)

    # Merge orders (on_order + backordered)
    df = df.merge(
        orders_df[["item_id", "qty_on_order", "qty_backordered"]],
        on="item_id", how="left"
    )
    df["qty_on_order"]    = df["qty_on_order"].fillna(0)
    df["qty_backordered"] = df["qty_backordered"].fillna(0)

    # Merge MOQ (and country_of_origin / supplier_id if present)
    moq_merge_cols = ["item_id", "moq"]
    for col in ("country_of_origin", "supplier_id"):
        if col in moq_df.columns:
            moq_merge_cols.append(col)
    df = df.merge(moq_df[moq_merge_cols], on="item_id", how="left")

    # Net reorder: target - available + backorders
    df["available_stock"]  = df["fg_qty_on_hand"] + df["qty_on_order"]
    df["net_reorder_qty"]  = (df["target_stock"] - df["available_stock"] + df["qty_backordered"]).round(0)

    # Apply MOQ and determine status
    def _apply_moq_and_status(row):
        if row["net_reorder_qty"] <= 0:
            final_qty = 0
            excess    = abs(row["net_reorder_qty"])
            status    = "Excess Stock"
        elif pd.isna(row["moq"]):
            final_qty = row["net_reorder_qty"]
            excess    = 0
            status    = "Order Required - MOQ Missing"
        else:
            final_qty = apply_moq(row["net_reorder_qty"], row["moq"])
            excess    = 0
            status    = "Order Required"
        return pd.Series({"final_order_qty": final_qty, "excess_qty": excess, "status": status})

    moq_results = df.apply(_apply_moq_and_status, axis=1)
    df = pd.concat([df, moq_results], axis=1)

    # Items with zero demand
    no_demand_mask = df["total_qty_sold"] == 0
    df.loc[no_demand_mask, "status"] = "No Demand History"
    df.loc[no_demand_mask, "final_order_qty"] = 0

    return df


# ---------------------------------------------------------------------------
# Step 4b: Spike Detection
# ---------------------------------------------------------------------------

def calc_spike_flags(fg_df: pd.DataFrame, sales_df: pd.DataFrame, run_date: date) -> pd.DataFrame:
    """
    Identify months where sales exceeded the demand-based spike threshold
    (avg_monthly_demand × stock_multiplier) within the same 12-month window.

    Adds columns to fg_df:
      - max_monthly_sales : highest single-month qty_sold in the window
      - spike_count       : number of months that exceeded the threshold
      - spike_months      : comma-separated YYYY-MM strings of spike months

    Items with no sales history get 0 / empty string.
    """
    sales = sales_df.copy()
    # Handle month column whether it's already datetime or still a string
    sales["month"] = pd.to_datetime(sales["month"])

    # Same 12-month window used by calc_avg_monthly_demand
    cutoff_start = run_date.replace(day=1) - relativedelta(months=12)
    cutoff_end   = run_date.replace(day=1) - relativedelta(days=1)
    mask = (sales["month"].dt.date >= cutoff_start) & (sales["month"].dt.date <= cutoff_end)
    filtered = sales[mask].copy()

    if filtered.empty:
        fg_df = fg_df.copy()
        fg_df["max_monthly_sales"] = 0
        fg_df["spike_count"]       = 0
        fg_df["spike_months"]      = ""
        return fg_df

    # Merge spike threshold (avg × multiplier) from fg_df
    thresholds = fg_df[["item_id", "avg_monthly_demand", "stock_multiplier"]].copy()
    thresholds["spike_threshold"] = thresholds["avg_monthly_demand"] * thresholds["stock_multiplier"]
    merged = filtered.merge(thresholds[["item_id", "spike_threshold"]], on="item_id", how="left")
    merged["is_spike"]  = merged["qty_sold"] > merged["spike_threshold"]
    merged["month_str"] = merged["month"].dt.strftime("%Y-%m")

    # Aggregate: max sales and spike count per item
    spike_df = pd.DataFrame({
        "max_monthly_sales": merged.groupby("item_id")["qty_sold"].max(),
        "spike_count":       merged.groupby("item_id")["is_spike"].sum().astype(int),
    }).reset_index()

    # Spike month labels — only for items that had at least one spike
    spike_months = (
        merged[merged["is_spike"]]
        .groupby("item_id")["month_str"]
        .apply(lambda x: ", ".join(sorted(x.tolist())))
        .rename("spike_months")
        .reset_index()
    )
    spike_df = spike_df.merge(spike_months, on="item_id", how="left")
    spike_df["spike_months"] = spike_df["spike_months"].fillna("")

    # Left-join back onto fg_df
    result = fg_df.merge(spike_df, on="item_id", how="left")
    result["max_monthly_sales"] = result["max_monthly_sales"].fillna(0).round(0)
    result["spike_count"]       = result["spike_count"].fillna(0).astype(int)
    result["spike_months"]      = result["spike_months"].fillna("")
    return result


# ---------------------------------------------------------------------------
# Step 4c: Seasonal Analysis
# ---------------------------------------------------------------------------

def calc_seasonal_indices(sales_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute per-item seasonal indices by month-of-year using ALL available sales history
    (not windowed — more data = better seasonal signal).

    A seasonal_index of 1.5 for month 12 means December historically sells
    50% more than the item's average monthly sales.

    Returns DataFrame with columns: item_id, month_num (1-12), seasonal_index
    """
    s = sales_df.copy()
    s["month"] = pd.to_datetime(s["month"])
    s["month_num"] = s["month"].dt.month

    # Average sales per calendar month per item across all available years
    monthly_avg = (
        s.groupby(["item_id", "month_num"])["qty_sold"]
        .mean()
        .reset_index()
        .rename(columns={"qty_sold": "avg_sales_in_month"})
    )

    # Overall average per item across all months in history
    overall_avg = (
        s.groupby("item_id")["qty_sold"]
        .mean()
        .reset_index()
        .rename(columns={"qty_sold": "overall_avg"})
    )

    idx = monthly_avg.merge(overall_avg, on="item_id", how="left")
    idx["seasonal_index"] = (idx["avg_sales_in_month"] / idx["overall_avg"]).round(4)
    idx.loc[idx["overall_avg"] == 0, "seasonal_index"] = 1.0   # guard zero-avg items

    return idx[["item_id", "month_num", "seasonal_index"]]


def calc_seasonal_target(
    fg_df: pd.DataFrame,
    seasonal_idx_df: pd.DataFrame,
    run_date: date,
) -> pd.DataFrame:
    """
    Compute a seasonality-adjusted target stock by forecasting expected demand
    over the next stock_multiplier calendar months.

    Adds columns:
      - seasonal_target_stock : sum of expected demand for next N months
      - seasonal_factor       : seasonal_target / flat target_stock
                                (> 1 = upcoming peak period, < 1 = upcoming trough)

    When seasonal_target_stock > flat target_stock (peak ahead), updates
    net_reorder_qty, final_order_qty, and status to reflect the higher requirement.
    """
    # Build fast lookup: item_id -> {month_num: seasonal_index}
    si_lookup: dict = {}
    for _, row in seasonal_idx_df.iterrows():
        si_lookup.setdefault(row["item_id"], {})[int(row["month_num"])] = row["seasonal_index"]

    fg = fg_df.copy()

    def _seasonal_target(row):
        n   = int(row["stock_multiplier"])
        avg = row["avg_monthly_demand"]
        indices = si_lookup.get(row["item_id"], {})
        total = sum(
            avg * indices.get((run_date.replace(day=1) + relativedelta(months=k)).month, 1.0)
            for k in range(1, n + 1)
        )
        return round(total, 0)

    fg["seasonal_target_stock"] = fg.apply(_seasonal_target, axis=1)

    # Seasonal factor: how much the upcoming window deviates from the flat average
    fg["seasonal_factor"] = (
        fg["seasonal_target_stock"] / fg["target_stock"].replace(0, float("nan"))
    ).round(4).fillna(1.0)

    # Where seasonal target > flat target (peak period ahead), update reorder qty
    seasonal_net = (
        fg["seasonal_target_stock"] - fg["available_stock"] + fg["qty_backordered"]
    ).round(0)

    needs_update = (
        (seasonal_net > fg["net_reorder_qty"]) &
        (fg["status"] != "No Demand History")
    )
    fg.loc[needs_update, "net_reorder_qty"] = seasonal_net[needs_update]

    # Re-apply MOQ for rows that the seasonal target changed
    for i in fg[needs_update].index:
        row = fg.loc[i]
        net = row["net_reorder_qty"]
        if net <= 0:
            fg.at[i, "final_order_qty"] = 0
            fg.at[i, "status"]          = "Excess Stock"
        elif pd.isna(row["moq"]):
            fg.at[i, "final_order_qty"] = net
            fg.at[i, "status"]          = "Order Required - MOQ Missing"
        else:
            fg.at[i, "final_order_qty"] = apply_moq(net, row["moq"])
            fg.at[i, "status"]          = "Order Required"

    return fg


def classify_seasonal_spikes(
    fg_df: pd.DataFrame,
    seasonal_idx_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Split existing spike_count into seasonal vs random categories.

    A spike is SEASONAL if it occurs in a month where the historical seasonal
    index > 1.0 (that month typically sells above average — the spike was expected).
    A spike is RANDOM if it occurs in a month with index <= 1.0 (unexpected surge).

    Requires fg_df to already have spike_months (from calc_spike_flags).

    Adds columns:
      - seasonal_spike_count : spikes in historically above-average months
      - random_spike_count   : spikes in average / below-average months
    """
    si_lookup: dict = {}
    for _, row in seasonal_idx_df.iterrows():
        si_lookup.setdefault(row["item_id"], {})[int(row["month_num"])] = row["seasonal_index"]

    def _classify(row):
        months_str = row.get("spike_months", "")
        if not months_str:
            return pd.Series({"seasonal_spike_count": 0, "random_spike_count": 0})

        item_indices = si_lookup.get(row["item_id"], {})
        seasonal = random = 0
        for m_str in months_str.split(", "):
            m_str = m_str.strip()
            if not m_str:
                continue
            try:
                month_num = int(m_str.split("-")[1])
            except (IndexError, ValueError):
                random += 1
                continue
            if item_indices.get(month_num, 1.0) > 1.0:
                seasonal += 1
            else:
                random += 1

        return pd.Series({"seasonal_spike_count": seasonal, "random_spike_count": random})

    result = fg_df.copy()
    classified = result.apply(_classify, axis=1)
    result["seasonal_spike_count"] = classified["seasonal_spike_count"]
    result["random_spike_count"]   = classified["random_spike_count"]
    return result


# ---------------------------------------------------------------------------
# Step 5: BOM Explosion → Raw Material Reorder
# ---------------------------------------------------------------------------

def calc_rm_reorder(
    fg_df: pd.DataFrame,
    bom_df: pd.DataFrame,
    rm_soh_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    moq_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Determine RM purchase requirements by exploding FG DEMAND through the BOM.

    RM stock must support the full FG production target — not just an immediate
    production order.  We therefore use target_stock (avg × multiplier) as the
    gross FG demand quantity for each BOM explosion, taking the higher of the
    flat target or any seasonal adjustment when that data is present.

    Flow:
      1.  gross RM required  =  FG demand qty  ×  qty_per_unit  (summed across FGs)
      2.  net RM reorder     =  gross required  −  RM SOH  −  RM on-order
      3.  apply supplier MOQ  →  final_order_qty

    FGs with no demand history (target_stock = 0) contribute nothing to RM needs.
    """
    # Determine the FG demand quantity to use for BOM explosion.
    # Use max(target_stock, seasonal_target_stock) so upcoming seasonal peaks
    # are covered; fall back to target_stock alone when seasonal data is absent.
    fg = fg_df.copy()
    if "seasonal_target_stock" in fg.columns:
        fg["_fg_demand"] = fg[["target_stock", "seasonal_target_stock"]].max(axis=1)
    else:
        fg["_fg_demand"] = fg["target_stock"]

    # Only include FGs that have positive demand (excludes No Demand History)
    fg_demand = fg[fg["_fg_demand"] > 0][["item_id", "_fg_demand"]].copy()

    if fg_demand.empty:
        return pd.DataFrame(columns=[
            "rm_item_id", "total_rm_required", "rm_qty_on_hand", "rm_qty_on_order",
            "rm_net_reorder", "moq", "final_order_qty", "status", "source_fg_items"
        ])

    # Explode through BOM
    exploded = fg_demand.merge(
        bom_df.rename(columns={"fg_item_id": "item_id"}),
        on="item_id", how="left"
    )
    # Items with no BOM entry — skip (they have no RM component)
    exploded = exploded.dropna(subset=["rm_item_id"])
    exploded["rm_required_qty"] = exploded["_fg_demand"] * exploded["qty_per_unit"]

    # Aggregate RM requirements across all FGs that share this RM component
    rm_agg = (
        exploded.groupby("rm_item_id")
        .agg(
            total_rm_required=("rm_required_qty", "sum"),
            source_fg_items=("item_id", lambda x: ", ".join(sorted(x.unique())))
        )
        .reset_index()
    )

    # Merge RM stock on hand
    rm_agg = rm_agg.merge(
        rm_soh_df[["item_id", "qty_on_hand"]].rename(
            columns={"item_id": "rm_item_id", "qty_on_hand": "rm_qty_on_hand"}
        ),
        on="rm_item_id", how="left"
    )
    rm_agg["rm_qty_on_hand"] = rm_agg["rm_qty_on_hand"].fillna(0)

    # Merge RM on-order (use same orders file, joined on rm_item_id = item_id)
    rm_agg = rm_agg.merge(
        orders_df[["item_id", "qty_on_order"]].rename(
            columns={"item_id": "rm_item_id", "qty_on_order": "rm_qty_on_order"}
        ),
        on="rm_item_id", how="left"
    )
    rm_agg["rm_qty_on_order"] = rm_agg["rm_qty_on_order"].fillna(0)

    # Net RM reorder
    rm_agg["rm_net_reorder"] = (
        rm_agg["total_rm_required"] - rm_agg["rm_qty_on_hand"] - rm_agg["rm_qty_on_order"]
    ).round(0)

    # Merge RM MOQ (and country_of_origin / supplier_id if present)
    moq_merge_cols = ["item_id", "moq"]
    for col in ("country_of_origin", "supplier_id"):
        if col in moq_df.columns:
            moq_merge_cols.append(col)
    rm_agg = rm_agg.merge(
        moq_df[moq_merge_cols].rename(columns={"item_id": "rm_item_id"}),
        on="rm_item_id", how="left"
    )

    # Apply MOQ and status
    def _rm_moq_status(row):
        if row["rm_net_reorder"] <= 0:
            return pd.Series({"final_order_qty": 0, "status": "Excess Stock"})
        elif pd.isna(row["moq"]):
            return pd.Series({"final_order_qty": row["rm_net_reorder"], "status": "Order Required - MOQ Missing"})
        else:
            return pd.Series({"final_order_qty": apply_moq(row["rm_net_reorder"], row["moq"]), "status": "Order Required"})

    rm_agg = pd.concat([rm_agg, rm_agg.apply(_rm_moq_status, axis=1)], axis=1)

    return rm_agg


# ---------------------------------------------------------------------------
# Step 5b: Can-Build Quantity
# ---------------------------------------------------------------------------

def calc_can_build(
    fg_df: pd.DataFrame,
    bom_df: pd.DataFrame,
    rm_soh_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute the maximum FG quantity that can be built RIGHT NOW using only
    current RM stock on hand (no new purchases assumed).

    For each FG item:
      can_build_qty = min over ALL RM components of floor(rm_soh / qty_per_unit)

    The bottleneck component — the RM with the smallest coverage ratio —
    determines the ceiling.  FG items with no BOM entries get 0.

    Adds column:
      - can_build_qty : int, max units immediately buildable from RM SOH
    """
    # Build RM SOH lookup for fast access: rm_item_id → qty_on_hand
    rm_soh_lookup: dict = rm_soh_df.set_index("item_id")["qty_on_hand"].to_dict()

    bom = bom_df.copy()

    def _can_build(fg_item_id: str) -> int:
        components = bom[bom["fg_item_id"] == fg_item_id]
        if components.empty:
            return 0
        limits = []
        for _, row in components.iterrows():
            if row["qty_per_unit"] <= 0:
                continue  # guard against malformed BOM rows
            rm_soh = rm_soh_lookup.get(row["rm_item_id"], 0)
            limits.append(math.floor(rm_soh / row["qty_per_unit"]))
        return int(min(limits)) if limits else 0

    result = fg_df.copy()
    result["can_build_qty"] = result["item_id"].apply(_can_build)
    return result


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def _autofit_sheet(ws, df_out: pd.DataFrame) -> None:
    """Set column widths based on content."""
    for col_idx, col in enumerate(df_out.columns, 1):
        max_len = max(
            len(str(col)),
            df_out[col].astype(str).str.len().max() if not df_out.empty else 0,
        )
        ws.column_dimensions[ws.cell(1, col_idx).column_letter].width = min(max_len + 2, 40)


def _write_country_order_sheets(writer, rm_out: pd.DataFrame) -> list:
    """
    Write one purchase-order sheet per country-of-origin for Raw Materials only.

    FG items are manufactured in-house and are NOT included — only child parts
    purchased from external suppliers appear here.
    Items with no country are grouped under 'Unknown'.
    Returns list of country names written.
    """
    if rm_out.empty or "country_of_origin" not in rm_out.columns:
        return []

    rm_orders = rm_out[rm_out["final_order_qty"] > 0].copy()
    if rm_orders.empty:
        return []

    rm_orders = rm_orders.rename(columns={"rm_item_id": "item_id"})
    keep = ["item_id"]
    for c in ("supplier_id", "country_of_origin", "final_order_qty", "moq", "status"):
        if c in rm_orders.columns:
            keep.append(c)
    rm_orders = rm_orders[keep].copy()
    rm_orders["country_of_origin"] = rm_orders["country_of_origin"].fillna("Unknown")

    written = []
    for country in sorted(rm_orders["country_of_origin"].unique()):
        country_df = (
            rm_orders[rm_orders["country_of_origin"] == country]
            .drop(columns=["country_of_origin"])
            .sort_values("item_id")
            .reset_index(drop=True)
        )
        sheet_name = f"Orders - {country}"[:31]   # Excel sheet names max 31 chars
        country_df.to_excel(writer, sheet_name=sheet_name, index=False)
        _autofit_sheet(writer.sheets[sheet_name], country_df)
        written.append(country)
    return written


def write_output(fg_df: pd.DataFrame, rm_df: pd.DataFrame, output_dir: str, run_date: date):
    """
    Write FG and RM reorder sheets to a single Excel workbook.
    If country_of_origin is present, also writes per-country order sheets.
    """
    os.makedirs(output_dir, exist_ok=True)
    filename = os.path.join(output_dir, f"reorder_{run_date.strftime('%Y-%m-%d')}.xlsx")

    # Select and order output columns for FG sheet
    fg_cols = [
        "item_id", "country_of_origin", "abc_class", "avg_monthly_demand",
        "max_monthly_sales", "spike_count", "seasonal_spike_count", "random_spike_count",
        "spike_months", "seasonal_factor", "stock_multiplier",
        "target_stock", "seasonal_target_stock", "can_build_qty",
        "fg_qty_on_hand", "qty_on_order", "qty_backordered", "available_stock",
        "net_reorder_qty", "moq", "final_order_qty", "status", "excess_qty",
        "months_of_data", "pct_of_total", "cumulative_pct",
    ]
    fg_out = fg_df[[c for c in fg_cols if c in fg_df.columns]].copy()

    # Select and order output columns for RM sheet
    rm_cols = [
        "rm_item_id", "country_of_origin", "total_rm_required", "rm_qty_on_hand",
        "rm_qty_on_order", "rm_net_reorder", "moq", "final_order_qty",
        "status", "source_fg_items",
    ]
    rm_out = (
        rm_df[[c for c in rm_cols if c in rm_df.columns]].copy()
        if not rm_df.empty
        else pd.DataFrame(columns=rm_cols)
    )

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        # FG sheet = production plan (manufactured in-house, not purchased from suppliers)
        fg_out.to_excel(writer, sheet_name="FG Production Plan", index=False)
        _autofit_sheet(writer.sheets["FG Production Plan"], fg_out)

        # RM sheet = purchase orders (child parts bought from external suppliers)
        rm_out.to_excel(writer, sheet_name="RM Purchase Orders", index=False)
        _autofit_sheet(writer.sheets["RM Purchase Orders"], rm_out)

        # Per-country purchase order sheets — RM only (FG is manufactured in-house)
        country_sheets_written = []
        if not rm_df.empty and "country_of_origin" in rm_df.columns:
            country_sheets_written = _write_country_order_sheets(writer, rm_out)

    print(f"\nOutput written to: {filename}")
    print(f"  FG Production Plan: {len(fg_out)} items")
    print(f"    - Production Required: {len(fg_out[fg_out['status'].str.startswith('Order Required')])}")
    print(f"    - Excess Stock:        {len(fg_out[fg_out['status'] == 'Excess Stock'])}")
    print(f"    - No Demand History:   {len(fg_out[fg_out['status'] == 'No Demand History'])}")
    print(f"  RM Purchase Orders: {len(rm_out)} items")
    if country_sheets_written:
        print(f"  Purchase orders by country: {', '.join(country_sheets_written)}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Monthly Reorder System")
    parser.add_argument("--sales",  required=True, help="Sales history CSV/Excel")
    parser.add_argument("--fg-soh", required=True, help="Finished goods stock on hand CSV/Excel")
    parser.add_argument("--rm-soh", required=True, help="Raw material stock on hand CSV/Excel")
    parser.add_argument("--orders", required=True, help="Stock on order + backorders CSV/Excel")
    parser.add_argument("--bom",    required=True, help="Bill of materials CSV/Excel")
    parser.add_argument("--moq",    required=True, help="Supplier price list with MOQs CSV/Excel")
    parser.add_argument("--output", required=True, help="Output directory")
    parser.add_argument("--run-date", default=None, help="Override run date (YYYY-MM-DD)")
    args = parser.parse_args()

    run_date = date.today() if not args.run_date else datetime.strptime(args.run_date, "%Y-%m-%d").date()
    print(f"Monthly Reorder System — Run date: {run_date}")

    # Load inputs
    print("\nLoading input files...")
    sales_df   = load_csv(args.sales,   ["item_id", "month", "qty_sold"])
    fg_soh_df  = load_csv(args.fg_soh,  ["item_id", "qty_on_hand"])
    rm_soh_df  = load_csv(args.rm_soh,  ["item_id", "qty_on_hand"])
    orders_df  = load_csv(args.orders,  ["item_id", "qty_on_order", "qty_backordered"])
    bom_df     = load_csv(args.bom,     ["fg_item_id", "rm_item_id", "qty_per_unit"])
    moq_df     = load_csv(args.moq,     ["item_id", "moq", "country_of_origin"])

    # Step 1: Average monthly demand
    print("Calculating average monthly demand...")
    demand_df = calc_avg_monthly_demand(sales_df, run_date)

    # Step 2: ABC/D classification
    print("Running ABC/D classification...")
    demand_df = classify_abcd(demand_df)
    counts = demand_df["abc_class"].value_counts()
    for cls in ["A", "B", "C", "D"]:
        print(f"  Class {cls}: {counts.get(cls, 0)} items")

    # Steps 3 & 4: Target stock + net reorder for FG
    print("Calculating finished goods reorder quantities...")
    fg_df = calc_fg_reorder(demand_df, fg_soh_df, orders_df, moq_df)

    # Step 4b: Spike detection
    print("Flagging sales spikes...")
    fg_df = calc_spike_flags(fg_df, sales_df, run_date)
    spike_items = (fg_df["spike_count"] > 0).sum()
    print(f"  Items with at least one spike: {spike_items}")

    # Step 4c: Seasonal analysis
    print("Computing seasonal indices and adjusting targets...")
    seasonal_idx_df = calc_seasonal_indices(sales_df)
    fg_df = calc_seasonal_target(fg_df, seasonal_idx_df, run_date)
    fg_df = classify_seasonal_spikes(fg_df, seasonal_idx_df)
    seasonal_adj = (fg_df["seasonal_factor"] > 1.05).sum()
    print(f"  Items with upcoming seasonal uplift (>5%): {seasonal_adj}")

    # Step 5: BOM explosion → RM reorder
    print("Exploding BOM for raw material requirements...")
    rm_df = calc_rm_reorder(fg_df, bom_df, rm_soh_df, orders_df, moq_df)

    # Step 5b: Can-build quantity from current RM stock
    print("Calculating can-build quantities from RM stock on hand...")
    fg_df = calc_can_build(fg_df, bom_df, rm_soh_df)

    # Write output
    write_output(fg_df, rm_df, args.output, run_date)


if __name__ == "__main__":
    main()
