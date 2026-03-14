"""
FastAPI application entry point for the Monthly Reorder UI.

Start with:
    uvicorn main:app --reload --port 8000

(Run from the web/backend/ directory)
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Add project root to path (needed when uvicorn is run from web/backend/)
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # CCVID/
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from routers import reorder  # noqa: E402
from services.reorder_service import cleanup_old_sessions  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Clean up sessions older than 24 hours on startup."""
    cleanup_old_sessions(max_age_hours=24)
    yield


app = FastAPI(
    title="Monthly Reorder UI",
    description="Upload inventory data, run ABC/D reorder analysis, download Excel output.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite dev server
        "http://127.0.0.1:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reorder.router, prefix="/api/reorder", tags=["Reorder"])


@app.get("/health")
def health():
    """Simple health check."""
    return {"status": "ok"}
