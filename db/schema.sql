-- vehicle_information database schema
-- Stores EXEDY warranty claim request form submissions

CREATE TABLE IF NOT EXISTS claim_requests (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Customer Details
    customer_distributor    TEXT,
    contact_person          TEXT,
    contact_number          TEXT,
    position                TEXT,
    customer                TEXT,
    customer_pod_no         TEXT,

    -- Vehicle Details
    vehicle_make            TEXT,
    model_and_year          TEXT,
    chassis_number          TEXT,
    clutch_kit_number       TEXT,
    total_mileage           TEXT,
    mileage_since_install   TEXT,

    -- Parts Returned: Clutch Cover
    cover_description       TEXT,
    cover_exedy_part_no     TEXT,
    cover_customer_part_no  TEXT,
    cover_notes             TEXT,

    -- Parts Returned: Clutch Disc
    disc_description        TEXT,
    disc_exedy_part_no      TEXT,
    disc_customer_part_no   TEXT,
    disc_notes              TEXT,

    -- Parts Returned: Clutch Releaser / CSC
    releaser_description    TEXT,
    releaser_exedy_part_no  TEXT,
    releaser_customer_part_no TEXT,
    releaser_notes          TEXT,

    -- Parts Returned: Flywheel
    flywheel_description    TEXT,
    flywheel_exedy_part_no  TEXT,
    flywheel_customer_part_no TEXT,
    flywheel_notes          TEXT,

    -- Parts Returned: Spigot Bearing / Bush
    spigot_description      TEXT,
    spigot_exedy_part_no    TEXT,
    spigot_customer_part_no TEXT,
    spigot_notes            TEXT,

    -- Customer Complaint
    customer_complaint      TEXT,

    -- Claim Requirement Documents (checkboxes)
    req_flywheel_skim_invoice   INTEGER DEFAULT 0,
    req_date_of_fitment         INTEGER DEFAULT 0,
    req_odometer_readings       INTEGER DEFAULT 0,
    req_flywheel_pictures       INTEGER DEFAULT 0,
    req_full_product_returned   INTEGER DEFAULT 0,

    -- Metadata
    created_at              DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at              DATETIME DEFAULT CURRENT_TIMESTAMP
);
