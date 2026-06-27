"""Central configuration management for the Zentro Trading Assistant.

All tunable parameters are sourced from environment variables (see ``.env.example``)
with sensible production-grade defaults. Nothing in this module ever places a
trade -- Zentro is a research and education tool only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv

load_dotenv()

# Repository root (the directory that contains this ``config`` package).
BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"


def _get_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


# Supported markets and their human readable currency symbols / benchmark indices.
MARKETS: List[str] = ["INDIA", "USA", "CHINA"]

CURRENCY_SYMBOLS: Dict[str, str] = {
    "INDIA": "₹",
    "USA": "$",
    "CHINA": "¥",
}

# Benchmark index ticker per market, used for Relative Strength.
BENCHMARKS: Dict[str, str] = {
    "INDIA": "^NSEI",      # Nifty 50
    "USA": "^GSPC",        # S&P 500
    "CHINA": "000300.SS",  # CSI 300
}

# Local market hours (exchange local time) used to gate live alerts.
# Stored as (open_hour, open_minute, close_hour, close_minute) and a tz name.
MARKET_HOURS: Dict[str, Dict[str, object]] = {
    "INDIA": {"tz": "Asia/Kolkata", "open": (9, 15), "close": (15, 30)},
    "USA": {"tz": "America/New_York", "open": (9, 30), "close": (16, 0)},
    "CHINA": {"tz": "Asia/Shanghai", "open": (9, 30), "close": (15, 0)},
}

# CSV files holding the curated, liquid scan universe per market.
UNIVERSE_FILES: Dict[str, Path] = {
    "INDIA": DATA_DIR / "india.csv",
    "USA": DATA_DIR / "usa.csv",
    "CHINA": DATA_DIR / "china.csv",
}


@dataclass(frozen=True)
class Settings:
    """Immutable, validated runtime configuration."""

    # --- Database ---------------------------------------------------------
    # MySQL is the production target. A SQLite fallback keeps local dev
    # zero-config. Example MySQL URL:
    #   mysql+pymysql://user:pass@localhost:3306/zentro
    database_url: str = field(
        default_factory=lambda: os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'zentro.db'}")
    )
    db_echo: bool = field(default_factory=lambda: _get_bool("DB_ECHO", False))

    # --- Telegram ---------------------------------------------------------
    telegram_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_TOKEN", ""))
    telegram_chat_id: str = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID", ""))
    telegram_enabled: bool = field(default_factory=lambda: _get_bool("TELEGRAM_ENABLED", True))

    # --- Data download ----------------------------------------------------
    history_period: str = field(default_factory=lambda: os.getenv("HISTORY_PERIOD", "1y"))
    history_interval: str = field(default_factory=lambda: os.getenv("HISTORY_INTERVAL", "1d"))
    intraday_period: str = field(default_factory=lambda: os.getenv("INTRADAY_PERIOD", "5d"))
    intraday_interval: str = field(default_factory=lambda: os.getenv("INTRADAY_INTERVAL", "15m"))
    download_retries: int = field(default_factory=lambda: _get_int("DOWNLOAD_RETRIES", 3))
    cache_ttl_minutes: int = field(default_factory=lambda: _get_int("CACHE_TTL_MINUTES", 60))
    min_history_bars: int = field(default_factory=lambda: _get_int("MIN_HISTORY_BARS", 200))

    # --- Strategy thresholds ---------------------------------------------
    min_score_to_record: int = field(default_factory=lambda: _get_int("MIN_SCORE_TO_RECORD", 60))
    live_alert_min_score: int = field(default_factory=lambda: _get_int("LIVE_ALERT_MIN_SCORE", 80))
    min_risk_reward: float = field(default_factory=lambda: _get_float("MIN_RISK_REWARD", 2.0))

    # --- Scheduling -------------------------------------------------------
    scan_interval_minutes: int = field(default_factory=lambda: _get_int("SCAN_INTERVAL_MINUTES", 15))
    scheduler_timezone: str = field(default_factory=lambda: os.getenv("SCHEDULER_TIMEZONE", "Asia/Kolkata"))
    enable_scheduler: bool = field(default_factory=lambda: _get_bool("ENABLE_SCHEDULER", True))

    # --- Reporting --------------------------------------------------------
    report_top_n: int = field(default_factory=lambda: _get_int("REPORT_TOP_N", 10))

    # --- API --------------------------------------------------------------
    api_host: str = field(default_factory=lambda: os.getenv("API_HOST", "127.0.0.1"))
    api_port: int = field(default_factory=lambda: _get_int("API_PORT", 8000))
    api_key: str = field(default_factory=lambda: os.getenv("API_KEY", ""))

    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))

    # --- CORS -------------------------------------------------------------
    cors_origins: List[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv("CORS_ORIGINS", "").split(",")
            if o.strip()
        ]
    )

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_token and self.telegram_chat_id and self.telegram_enabled)


# Singleton settings instance imported across the application.
settings = Settings()
