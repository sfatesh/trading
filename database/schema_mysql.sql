-- =====================================================================
-- Zentro Trading Assistant -- MySQL 8.0+ schema
-- =====================================================================
-- This DDL mirrors the SQLAlchemy models in database/models.py.
-- The application can also auto-create tables via init_db(); this file
-- is provided for explicit / managed deployments.
--
-- Create the database and a dedicated user, e.g.:
--   CREATE DATABASE zentro CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
--   CREATE USER 'zentro'@'%' IDENTIFIED BY 'change-me';
--   GRANT ALL PRIVILEGES ON zentro.* TO 'zentro'@'%';
--   FLUSH PRIVILEGES;
-- Then set:
--   DATABASE_URL=mysql+pymysql://zentro:change-me@localhost:3306/zentro
-- =====================================================================

CREATE TABLE IF NOT EXISTS signals (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    symbol          VARCHAR(50)  NOT NULL,
    market          VARCHAR(20)  NOT NULL,
    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    price           DOUBLE       NOT NULL,
    score           INT          NOT NULL,
    grade           VARCHAR(5)   NOT NULL,
    confidence      VARCHAR(10)  NOT NULL,
    entry           DOUBLE       NOT NULL,
    stop_loss       DOUBLE       NOT NULL,
    target_1        DOUBLE       NOT NULL,
    target_2        DOUBLE       NOT NULL,
    target_3        DOUBLE       NOT NULL,
    risk            DOUBLE       NOT NULL,
    reward          DOUBLE       NOT NULL,
    risk_reward     DOUBLE       NOT NULL,
    risk_reward_label VARCHAR(20) NOT NULL,
    reasoning       TEXT         NOT NULL,
    is_live_alert   TINYINT(1)   NOT NULL DEFAULT 0,
    INDEX idx_signals_symbol (symbol),
    INDEX idx_signals_market (market),
    INDEX idx_signals_created_at (created_at),
    INDEX idx_signals_score (score)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS trades (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    symbol          VARCHAR(50)  NOT NULL,
    market          VARCHAR(20)  NOT NULL,
    entry_timestamp DATETIME     NOT NULL,
    entry_price     DOUBLE       NOT NULL,
    stop_loss       DOUBLE       NOT NULL,
    target_1        DOUBLE       NOT NULL,
    exit_timestamp  DATETIME     NULL,
    exit_price      DOUBLE       NULL,
    pnl_pct         DOUBLE       NULL,
    holding_days    INT          NULL,
    status          VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
    INDEX idx_trades_symbol (symbol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS daily_reports (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    report_date  DATE       NOT NULL UNIQUE,
    created_at   DATETIME   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload      JSON       NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS watchlists (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    symbol     VARCHAR(50) NOT NULL UNIQUE,
    market     VARCHAR(20) NOT NULL,
    added_at   DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS market_data (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    symbol        VARCHAR(50) NOT NULL,
    market        VARCHAR(20) NOT NULL,
    bar_timestamp DATETIME    NOT NULL,
    open          DOUBLE      NOT NULL,
    high          DOUBLE      NOT NULL,
    low           DOUBLE      NOT NULL,
    close         DOUBLE      NOT NULL,
    volume        DOUBLE      NOT NULL,
    cached_at     DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_market_data_symbol_time (symbol, bar_timestamp),
    INDEX idx_market_data_symbol (symbol)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
