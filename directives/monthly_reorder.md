# Monthly Reorder System

## Purpose
Automated monthly reorder recommendation system based on ABC/D demand classification,
current inventory position, BOM explosion, and supplier MOQs.

## Inputs

All input files are CSV or Excel, placed in `.tmp/reorder_inputs/`:

| File | Required Columns | Notes |
|------|-----------------|-------|
| `sales_history.csv` | `item_id`, `month` (YYYY-MM), `qty_sold` | 12 months of aggregated monthly sales |
| `stock_on_hand_fg.csv` | `item_id`, `qty_on_hand` | Finished goods stock on hand |
| `stock_on_hand_rm.csv` | `item_id`, `qty_on_hand` | Raw material stock on hand |
| `stock_on_order.csv` | `item_id`, `qty_on_order`, `qty_backordered` | Open POs + unfulfillable backorders |
| `bom.csv` | `fg_item_id`, `rm_item_id`, `qty_per_unit` | Single-level BOM |
| `supplier_price_list.csv` | `item_id`, `moq`, `supplier_id` (optional) | Minimum order quantities |

## Processing Logic

### Step 1: Average Monthly Demand
- Filter sales history to last 12 months from run date
- Group by `item_id`, sum `qty_sold`, divide by 12
- Result: `avg_monthly_demand` per item

### Step 2: ABC/D Classification
- Calculate each item's share of total qty sold: `item_qty / total_qty`
- Sort items descending by qty sold
- Calculate cumulative % (running sum of individual shares)
- Classify:
  - **A**: cumulative % ≤ 70% (top movers)
  - **B**: 70% < cumulative % ≤ 85%
  - **C**: 85% < cumulative % ≤ 95%
  - **D**: 95% < cumulative % ≤ 100%

### Step 3: Target Stock Calculation
Apply multiplier based on classification:
- A movers: `avg_monthly_demand × 3`
- B movers: `avg_monthly_demand × 2`
- C movers: `avg_monthly_demand × 1`
- D movers: `avg_monthly_demand × 1`

### Step 4: Net Reorder Quantity (Finished Goods)
```
available_stock = qty_on_hand (FG) + qty_on_order
net_reorder_qty = target_stock - available_stock + qty_backordered
```
- If `net_reorder_qty > 0`: item needs ordering
- If `net_reorder_qty ≤ 0`: flag as excess stock

### Step 5: Apply MOQ
- For items needing ordering: round up to nearest MOQ
  - `final_order_qty = ceil(net_reorder_qty / moq) × moq`
- If item has no MOQ on file: use raw `net_reorder_qty`, flag as "MOQ missing"

### Step 6: BOM Explosion (Raw Materials)
- For each FG item with `final_order_qty > 0`:
  - Join to BOM on `fg_item_id`
  - `rm_required_qty = final_order_qty × qty_per_unit`
- Aggregate across all FGs: sum `rm_required_qty` per `rm_item_id`
- Calculate net RM reorder:
  ```
  rm_net_reorder = rm_required_qty - rm_qty_on_hand - rm_qty_on_order
  ```
- Apply RM MOQs (same rounding logic as FG)

## Outputs

All outputs written to `.tmp/reorder_outputs/reorder_YYYY-MM-DD.xlsx` with two sheets:

### Sheet 1: Finished Goods Reorder
| Column | Description |
|--------|-------------|
| item_id | Item identifier |
| avg_monthly_demand | Average monthly qty sold |
| abc_class | A / B / C / D |
| target_stock | Months of cover × avg demand |
| qty_on_hand | Current FG stock |
| qty_on_order | Open PO quantity |
| qty_backordered | Unfulfillable backorders |
| net_reorder_qty | Raw qty needed |
| moq | Minimum order quantity |
| final_order_qty | Rounded up to MOQ |
| status | "Order Required" / "Excess Stock" / "MOQ Missing" |
| excess_qty | If overstocked: how much over target |

### Sheet 2: Raw Materials Reorder
| Column | Description |
|--------|-------------|
| rm_item_id | Raw material identifier |
| total_rm_required | Total RM needed for all FG orders |
| rm_qty_on_hand | Current RM stock |
| rm_qty_on_order | Open RM PO quantity |
| rm_net_reorder | Raw qty needed |
| moq | Minimum order quantity |
| final_order_qty | Rounded up to MOQ |
| status | "Order Required" / "Excess Stock" / "MOQ Missing" |
| source_fg_items | Comma-separated list of FG items driving this RM demand |

## Execution

```bash
python execution/monthly_reorder.py \
  --sales .tmp/reorder_inputs/sales_history.csv \
  --fg-soh .tmp/reorder_inputs/stock_on_hand_fg.csv \
  --rm-soh .tmp/reorder_inputs/stock_on_hand_rm.csv \
  --orders .tmp/reorder_inputs/stock_on_order.csv \
  --bom .tmp/reorder_inputs/bom.csv \
  --moq .tmp/reorder_inputs/supplier_price_list.csv \
  --output .tmp/reorder_outputs/
```

## Edge Cases & Rules

- Items with zero sales in all 12 months: classified as D, avg demand = 0, flag as "No Demand History"
- Items on order that exceed target stock: still flag as excess (do not cancel orders — flag for review)
- BOM items with no RM SOH on file: assume 0, flag as "RM SOH Missing"
- BOM items with no MOQ: output raw qty, flag as "MOQ Missing"
- Run date is always today; script filters last 12 calendar months automatically
- If fewer than 12 months of data exist: use available months, note in output header

## Known Constraints / Learnings
_(Updated as issues are discovered during production runs)_

- None yet — initial version
