-- =============================================================================
-- Exedy Reorder Tool — MySQL Schema
-- Run this against the Exedydev connection in Navicat
-- =============================================================================

CREATE DATABASE IF NOT EXISTS exedy_reorder
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE exedy_reorder;

-- -----------------------------------------------------------------------------
-- 1. Sessions — one row per upload/run
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sessions (
  session_id   VARCHAR(64)                                              NOT NULL,
  created_at   DATETIME     DEFAULT CURRENT_TIMESTAMP                  NOT NULL,
  run_date     DATE,
  status       ENUM('uploaded','running','complete','error')           DEFAULT 'uploaded',
  PRIMARY KEY (session_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 2. Input: Sales History
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sales_history (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  session_id   VARCHAR(64)  NOT NULL,
  item_id      VARCHAR(64),
  month        DATE,
  qty_sold     DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 3. Input: Finished Goods Stock on Hand
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fg_stock_on_hand (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  session_id   VARCHAR(64)  NOT NULL,
  item_id      VARCHAR(64),
  qty_on_hand  DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 4. Input: Raw Materials Stock on Hand
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rm_stock_on_hand (
  id           INT AUTO_INCREMENT PRIMARY KEY,
  session_id   VARCHAR(64)  NOT NULL,
  item_id      VARCHAR(64),
  qty_on_hand  DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 5. Input: Stock on Order
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stock_on_order (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  session_id     VARCHAR(64)  NOT NULL,
  item_id        VARCHAR(64),
  qty_on_order   DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 6. Input: Backorders
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS backorders (
  id                INT AUTO_INCREMENT PRIMARY KEY,
  session_id        VARCHAR(64)  NOT NULL,
  item_id           VARCHAR(64),
  qty_backordered   DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 7. Input: Bill of Materials
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bom (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  session_id     VARCHAR(64)  NOT NULL,
  fg_item_id     VARCHAR(64),
  rm_item_id     VARCHAR(64),
  qty_per_unit   DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 8. Input: Minimum Order Quantities / Supplier Price List
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS moq (
  id                  INT AUTO_INCREMENT PRIMARY KEY,
  session_id          VARCHAR(64)  NOT NULL,
  item_id             VARCHAR(64),
  moq                 DECIMAL(14,4),
  country_of_origin   VARCHAR(64),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 9. Output: FG Reorder Recommendations
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fg_reorder (
  id                    INT AUTO_INCREMENT PRIMARY KEY,
  session_id            VARCHAR(64)   NOT NULL,
  item_id               VARCHAR(64),
  avg_monthly_demand    DECIMAL(14,4),
  abc_class             VARCHAR(4),
  qty_on_hand           DECIMAL(14,4),
  qty_on_order          DECIMAL(14,4),
  reorder_qty           DECIMAL(14,4),
  status                VARCHAR(64),
  spike_count           INT,
  seasonal_factor       DECIMAL(10,4),
  can_build             DECIMAL(14,4),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 10. Output: RM Reorder Recommendations
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rm_reorder (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  session_id     VARCHAR(64)   NOT NULL,
  item_id        VARCHAR(64),
  qty_on_hand    DECIMAL(14,4),
  qty_on_order   DECIMAL(14,4),
  reorder_qty    DECIMAL(14,4),
  status         VARCHAR(64),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- -----------------------------------------------------------------------------
-- 11. Output: Run Summary
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS run_summary (
  session_id                VARCHAR(64)   NOT NULL,
  fg_total                  INT,
  fg_production_required    INT,
  fg_excess                 INT,
  fg_no_demand              INT,
  fg_spikes                 INT,
  fg_seasonal_adj           INT,
  rm_total                  INT,
  rm_order_required         INT,
  PRIMARY KEY (session_id),
  FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
