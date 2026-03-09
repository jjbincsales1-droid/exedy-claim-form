"""
FastAPI backend for the EXEDY Claim Request Form.
Stores form submissions in the vehicle_information MySQL database.
"""

import mysql.connector
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "Exedy101@#",
    "database": "vehicle_information",
}

app = FastAPI(title="EXEDY Claim Form API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ClaimRequest(BaseModel):
    # Customer Details
    customer_distributor: Optional[str] = None
    contact_person: Optional[str] = None
    contact_number: Optional[str] = None
    position: Optional[str] = None
    customer: Optional[str] = None
    customer_pod_no: Optional[str] = None

    # Vehicle Details
    vehicle_make: Optional[str] = None
    model_and_year: Optional[str] = None
    chassis_number: Optional[str] = None
    clutch_kit_number: Optional[str] = None
    total_mileage: Optional[str] = None
    mileage_since_install: Optional[str] = None

    # Parts Returned
    cover_description: Optional[str] = None
    cover_exedy_part_no: Optional[str] = None
    cover_customer_part_no: Optional[str] = None
    cover_notes: Optional[str] = None

    disc_description: Optional[str] = None
    disc_exedy_part_no: Optional[str] = None
    disc_customer_part_no: Optional[str] = None
    disc_notes: Optional[str] = None

    releaser_description: Optional[str] = None
    releaser_exedy_part_no: Optional[str] = None
    releaser_customer_part_no: Optional[str] = None
    releaser_notes: Optional[str] = None

    flywheel_description: Optional[str] = None
    flywheel_exedy_part_no: Optional[str] = None
    flywheel_customer_part_no: Optional[str] = None
    flywheel_notes: Optional[str] = None

    spigot_description: Optional[str] = None
    spigot_exedy_part_no: Optional[str] = None
    spigot_customer_part_no: Optional[str] = None
    spigot_notes: Optional[str] = None

    # Customer Complaint
    customer_complaint: Optional[str] = None

    # Claim Requirements (checkboxes)
    req_flywheel_skim_invoice: bool = False
    req_date_of_fitment: bool = False
    req_odometer_readings: bool = False
    req_flywheel_pictures: bool = False
    req_full_product_returned: bool = False


def get_db():
    conn = mysql.connector.connect(**DB_CONFIG)
    return conn


@app.post("/api/claims", status_code=201)
def create_claim(claim: ClaimRequest):
    """Submit a new warranty claim request."""
    data = claim.dict()
    for key in data:
        if isinstance(data[key], bool):
            data[key] = 1 if data[key] else 0

    columns = ', '.join(data.keys())
    placeholders = ', '.join(['%s'] * len(data))
    values = list(data.values())

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"INSERT INTO claim_requests ({columns}) VALUES ({placeholders})",
            values
        )
        conn.commit()
        claim_id = cursor.lastrowid
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=500, detail=str(e))

    cursor.execute("SELECT * FROM claim_requests WHERE id = %s", (claim_id,))
    row = cursor.fetchone()
    conn.close()

    # Convert datetime objects to strings for JSON serialization
    for k, v in row.items():
        if hasattr(v, 'isoformat'):
            row[k] = v.isoformat()

    return {"id": claim_id, "message": "Claim submitted successfully", "claim": row}


@app.get("/api/claims")
def list_claims():
    """List all warranty claim requests."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM claim_requests ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()

    for row in rows:
        for k, v in row.items():
            if hasattr(v, 'isoformat'):
                row[k] = v.isoformat()

    return {"claims": rows}


@app.get("/api/claims/{claim_id}")
def get_claim(claim_id: int):
    """Get a single warranty claim request by ID."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM claim_requests WHERE id = %s", (claim_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Claim not found")

    for k, v in row.items():
        if hasattr(v, 'isoformat'):
            row[k] = v.isoformat()

    return {"claim": row}
