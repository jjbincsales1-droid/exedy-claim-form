# Web Reorder UI

## Purpose
Local browser-based UI that wraps `execution/monthly_reorder.py` so users can upload
CSV/Excel files, run the reorder analysis, view results on-screen, and download the
Excel output — without using the terminal.

## Architecture

| Layer | Location | Purpose |
|-------|----------|---------|
| Backend | `web/backend/` | FastAPI app (port 8000) — imports reorder functions directly |
| Frontend | `web/frontend/` | React/Vite app (port 5173) — file upload + results display |
| Analysis | `execution/monthly_reorder.py` | Core logic — NOT modified, imported as-is |

## Running the App

**Terminal 1 — Backend:**
```bash
cd web/backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
cd web/frontend
npm install
npm run dev
```

**Open:** http://localhost:5173

## API Routes

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/reorder/upload` | Upload 6 input files → returns `session_id` |
| POST | `/api/reorder/run` | Run analysis → returns FG+RM tables as JSON |
| GET | `/api/reorder/download/{session_id}` | Download Excel output |
| GET | `/health` | Backend health check |

FastAPI auto-docs: http://localhost:8000/docs

## Input Files (in order on the form)

| Field | Required Columns |
|-------|-----------------|
| Sales History | `item_id`, `month` (YYYY-MM), `qty_sold` |
| FG Stock on Hand | `item_id`, `qty_on_hand` |
| RM Stock on Hand | `item_id`, `qty_on_hand` |
| Stock on Order | `item_id`, `qty_on_order`, `qty_backordered` |
| Bill of Materials | `fg_item_id`, `rm_item_id`, `qty_per_unit` |
| Supplier Price List | `item_id`, `moq` |

Accepted formats: `.csv`, `.xlsx`, `.xls`

## Session / Temp File Management

Each run creates a UUID session:
```
.tmp/reorder_sessions/{uuid}/
  inputs/   — uploaded files
  outputs/  — reorder_YYYY-MM-DD.xlsx
```
Sessions older than 24 hours are auto-deleted on backend startup.

## UI Flow

1. Upload form: 6 file pickers with column hints
2. Optional run-date override (defaults to today)
3. "Run Reorder Analysis" button — disabled until all 6 files selected
4. Loading states: "Uploading files..." → "Running analysis..."
5. Results page: summary counts → FG table → RM table → Download button
6. Tables are sortable by clicking any column header
7. Status column shows colored badges (red=order, green=excess, gray=no demand)
8. "Start Over" button resets to upload form

## Known Constraints & Implementation Notes

- `load_csv()` in monthly_reorder.py calls `sys.exit()` on validation errors.
  This raises `SystemExit` — caught in `reorder_service.py` and re-raised as `ValueError`
  so FastAPI returns HTTP 422 instead of killing the worker.
- Pandas `NaN` values are replaced with `None` before JSON serialization
  (`df.where(df.notna(), None)`) to avoid invalid JSON.
- `openpyxl` is required by monthly_reorder.py but missing from root requirements.txt.
  It is explicitly included in `web/backend/requirements.txt`.
- Vite proxies `/api/*` to port 8000 — configured in `web/frontend/vite.config.js`.
  CORS middleware on the backend covers production/non-proxied deployments.
- Path resolution in `reorder_service.py` uses `Path(__file__).resolve().parents[3]`
  to get the CCVID project root, making `execution/monthly_reorder.py` importable.

## File Structure

```
web/
├── backend/
│   ├── main.py                    # FastAPI app + CORS + startup cleanup
│   ├── requirements.txt           # fastapi, uvicorn, pandas, openpyxl, etc.
│   ├── models/schemas.py          # Pydantic request/response models
│   ├── routers/reorder.py         # /api/reorder/* route handlers
│   └── services/reorder_service.py # Import wrapper + session management
└── frontend/
    ├── vite.config.js             # Proxy /api → port 8000
    ├── package.json
    └── src/
        ├── App.jsx                # Root component + layout
        ├── App.css                # Global styles
        ├── api/reorderApi.js      # fetch wrappers for all 3 endpoints
        ├── hooks/useReorderAnalysis.js  # Upload→run state machine
        └── components/
            ├── FileUploadForm.jsx       # 6 file pickers + run button
            ├── FileUploadField.jsx      # Individual file input
            ├── ResultsPanel.jsx         # Summary + tables + download
            ├── ReorderTable.jsx         # Sortable data table
            ├── StatusBadge.jsx          # Colored status indicator
            ├── DownloadButton.jsx       # Excel download trigger
            └── ErrorAlert.jsx           # Backend error display
```

## Learnings
_(Updated as issues are discovered)_

- None yet — initial version
