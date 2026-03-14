-- =============================================================================
-- Monthly Reorder System — MySQL Schema
-- =============================================================================
-- Tables are grouped into three layers:
--   1. Reference data  — BOM and supplier price list (relatively static)
--   2. Snapshot inputs — stock levels captured at each run
--   3. Run outputs     — analysis results per run
-- =============================================================================

CREATE DATABASE IF NOT EXISTS reorder
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE reorder;


-- =============================================================================
-- 1. Reference Data
-- =============================================================================

-- Bill of Materials
-- Defines how many RM units are required to build one FG unit.
CREATE TABLE IF NOT EXISTS bom (
  id              INT UNSIGNED     NOT NULL AUTO_INCREMENT,
  fg_item_id      VARCHAR(100)     NOT NULL,
  rm_item_id      VARCHAR(100)     NOT NULL,
  qty_per_unit    DECIMAL(12, 4)   NOT NULL,
  updated_at      TIMESTAMP        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_bom_fg_rm (fg_item_id, rm_item_id),
  KEY idx_bom_fg  (fg_item_id),
  KEY idx_bom_rm  (rm_item_id)
) ENGINE=InnoDB;


-- Supplier Price List / MOQs
-- One row per item (FG or RM). Holds country of origin and minimum order qty.
CREATE TABLE IF NOT EXISTS supplier_price_list (
  id                 INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  item_id            VARCHAR(100)   NOT NULL,
  moq                DECIMAL(12, 2) NOT NULL DEFAULT 0,
  country_of_origin  VARCHAR(100)   NULL,
  supplier_id        VARCHAR(100)   NULL,
  updated_at         TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_spl_item (item_id)
) ENGINE=InnoDB;


-- =============================================================================
-- 2. Snapshot Inputs (captured fresh for each analysis run)
-- =============================================================================

-- Reorder Runs
-- One row per analysis execution. All snapshot and output tables reference this.
CREATE TABLE IF NOT EXISTS reorder_runs (
  id          INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  session_id  VARCHAR(36)   NOT NULL,          -- UUID from the web session
  run_date    DATE          NOT NULL,           -- analysis "as-of" date
  created_at  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_run_session (session_id),
  KEY idx_run_date (run_date)
) ENGINE=InnoDB;


-- Sales History
-- Historical monthly sales per FG item. Append-only; new rows added each month.
CREATE TABLE IF NOT EXISTS sales_history (
  id         INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  item_id    VARCHAR(100)   NOT NULL,
  month      DATE           NOT NULL,           -- first day of the month (YYYY-MM-01)
  qty_sold   DECIMAL(12, 4) NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uq_sales_item_month (item_id, month),
  KEY idx_sales_item  (item_id),
  KEY idx_sales_month (month)
) ENGINE=InnoDB;


-- Finished Goods — Stock on Hand Snapshot
-- Captured once per run.
CREATE TABLE IF NOT EXISTS fg_stock_on_hand (
  id          INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  run_id      INT UNSIGNED   NOT NULL,
  item_id     VARCHAR(100)   NOT NULL,
  qty_on_hand DECIMAL(12, 4) NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uq_fg_soh_run_item (run_id, item_id),
  KEY idx_fg_soh_run (run_id),
  CONSTRAINT fk_fg_soh_run FOREIGN KEY (run_id) REFERENCES reorder_runs (id) ON DELETE CASCADE
) ENGINE=InnoDB;


-- Raw Materials — Stock on Hand Snapshot
-- Captured once per run.
CREATE TABLE IF NOT EXISTS rm_stock_on_hand (
  id          INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  run_id      INT UNSIGNED   NOT NULL,
  item_id     VARCHAR(100)   NOT NULL,
  qty_on_hand DECIMAL(12, 4) NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uq_rm_soh_run_item (run_id, item_id),
  KEY idx_rm_soh_run (run_id),
  CONSTRAINT fk_rm_soh_run FOREIGN KEY (run_id) REFERENCES reorder_runs (id) ON DELETE CASCADE
) ENGINE=InnoDB;


-- Stock on Order Snapshot
-- Covers both FG and RM items. Captured once per run.
CREATE TABLE IF NOT EXISTS stock_on_order (
  id               INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  run_id           INT UNSIGNED   NOT NULL,
  item_id          VARCHAR(100)   NOT NULL,
  qty_on_order     DECIMAL(12, 4) NOT NULL DEFAULT 0,
  qty_backordered  DECIMAL(12, 4) NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uq_order_run_item (run_id, item_id),
  KEY idx_order_run (run_id),
  CONSTRAINT fk_order_run FOREIGN KEY (run_id) REFERENCES reorder_runs (id) ON DELETE CASCADE
) ENGINE=InnoDB;


-- =============================================================================
-- 3. Run Outputs
-- =============================================================================

-- FG Production Plan
-- One row per FG item per run. Stores all computed fields from the analysis.
CREATE TABLE IF NOT EXISTS fg_production_plan (
  id                    INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  run_id                INT UNSIGNED      NOT NULL,

  -- Item identity & classification
  item_id               VARCHAR(100)      NOT NULL,
  country_of_origin     VARCHAR(100)      NULL,
  abc_class             CHAR(1)           NOT NULL,     -- A / B / C / D

  -- Demand stats
  avg_monthly_demand    DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  max_monthly_sales     DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  months_of_data        TINYINT UNSIGNED  NOT NULL DEFAULT 0,
  pct_of_total          DECIMAL(8, 4)     NOT NULL DEFAULT 0,
  cumulative_pct        DECIMAL(8, 4)     NOT NULL DEFAULT 0,

  -- Spike detection
  spike_count           SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  seasonal_spike_count  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  random_spike_count    SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  spike_months          TEXT              NULL,          -- comma-separated YYYY-MM list

  -- Seasonal adjustment
  seasonal_factor       DECIMAL(8, 4)     NOT NULL DEFAULT 1,
  seasonal_target_stock DECIMAL(14, 4)    NOT NULL DEFAULT 0,

  -- Reorder calculation
  stock_multiplier      TINYINT UNSIGNED  NOT NULL,
  target_stock          DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  fg_qty_on_hand        DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  qty_on_order          DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  qty_backordered       DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  available_stock       DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  net_reorder_qty       DECIMAL(14, 4)    NOT NULL DEFAULT 0,
  moq                   DECIMAL(12, 2)    NULL,
  final_order_qty       DECIMAL(14, 4)    NOT NULL DEFAULT 0,   -- "Production Qty"
  excess_qty            DECIMAL(14, 4)    NOT NULL DEFAULT 0,

  -- Can-build from current RM stock
  can_build_qty         INT UNSIGNED      NOT NULL DEFAULT 0,

  -- Status
  status                VARCHAR(60)       NOT NULL,

  PRIMARY KEY (id),
  UNIQUE KEY uq_fg_plan_run_item (run_id, item_id),
  KEY idx_fg_plan_run    (run_id),
  KEY idx_fg_plan_status (status),
  CONSTRAINT fk_fg_plan_run FOREIGN KEY (run_id) REFERENCES reorder_runs (id) ON DELETE CASCADE
) ENGINE=InnoDB;


-- RM Purchase Orders
-- One row per RM item per run. Stores BOM-exploded purchase requirements.
CREATE TABLE IF NOT EXISTS rm_purchase_orders (
  id               INT UNSIGNED   NOT NULL AUTO_INCREMENT,
  run_id           INT UNSIGNED   NOT NULL,

  -- Item identity
  rm_item_id       VARCHAR(100)   NOT NULL,
  country_of_origin VARCHAR(100)  NULL,
  supplier_id      VARCHAR(100)   NULL,

  -- Demand & stock
  total_rm_required DECIMAL(14, 4) NOT NULL DEFAULT 0,
  rm_qty_on_hand    DECIMAL(14, 4) NOT NULL DEFAULT 0,
  rm_qty_on_order   DECIMAL(14, 4) NOT NULL DEFAULT 0,
  rm_net_reorder    DECIMAL(14, 4) NOT NULL DEFAULT 0,

  -- Order
  moq              DECIMAL(12, 2) NULL,
  final_order_qty  DECIMAL(14, 4) NOT NULL DEFAULT 0,

  -- Traceability
  source_fg_items  TEXT           NULL,    -- comma-separated FG item IDs that drive this RM need

  -- Status
  status           VARCHAR(60)    NOT NULL,

  PRIMARY KEY (id),
  UNIQUE KEY uq_rm_po_run_item (run_id, rm_item_id),
  KEY idx_rm_po_run     (run_id),
  KEY idx_rm_po_country (country_of_origin),
  KEY idx_rm_po_status  (status),
  CONSTRAINT fk_rm_po_run FOREIGN KEY (run_id) REFERENCES reorder_runs (id) ON DELETE CASCADE
) ENGINE=InnoDB;
