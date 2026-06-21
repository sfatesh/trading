# Zentro Trading Assistant

A production-grade **market analysis** system for India (Nifty), USA (S&P 500) and
China (CSI 300 / major liquid Chinese stocks).

> ⚠️ **Zentro is NOT a trading bot. It NEVER places trades.**
> It analyses markets and produces *probability-based recommendations* — with
> reasoning, a confidence score, entry, stop loss and targets — for **personal
> research and education only**. Nothing here is financial advice.

---

## What it does

- **Scans** curated, liquid universes across three markets daily.
- **Analyses** every symbol with manually-implemented indicators (no `pandas-ta`).
- **Scores** each setup 0–100 and grades it (A+ / A / B / C).
- **Computes** ATR-based stop loss + 3 targets and a risk/reward ratio, only
  surfacing setups with **RR ≥ 1:2**.
- **Notifies** via Telegram — a daily report before close, plus live high-conviction alerts during market hours.
- **Backtests** the strategy on historical data (win rate, profit factor, max drawdown, Sharpe, avg holding).
- **Serves** a FastAPI REST API and runs on an APScheduler schedule.

---

## Project structure

```
TradingAgent/
├── app.py                  # FastAPI app + CLI entry point
├── config/                 # settings (env-driven) + logging
├── scanner/                # India/USA/China scanners, retry + cache, universe loader
├── indicators/             # EMA, RSI, ATR, volume, relative strength, support/resistance (pure pandas)
├── engine/                 # scoring, probability, ATR targets, recommender
├── notifier/               # Telegram integration
├── database/               # SQLAlchemy models, session, MySQL schema DDL
├── reports/                # daily report builder
├── backtesting/            # historical strategy simulator
├── services/               # scan, alert, persistence, market hours, scheduler
├── data/                   # india.csv / usa.csv / china.csv universes
├── tests/                  # pytest unit + API tests
├── requirements.txt
├── .env.example
└── database/schema_mysql.sql
```

---

## Setup

### 1. Install

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# edit .env: set DATABASE_URL, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID
```

**Database.** MySQL is the production target; SQLite is the zero-config dev default.

```ini
# MySQL (production)
DATABASE_URL=mysql+pymysql://zentro:password@localhost:3306/zentro
# SQLite (local dev — used automatically if DATABASE_URL is unset)
# DATABASE_URL=sqlite:///./zentro.db
```

Create the MySQL schema either by running the app once (`--init-db` auto-creates
tables) or by applying the DDL explicitly:

```bash
mysql -u zentro -p zentro < database/schema_mysql.sql
```

**Telegram.** Create a bot with [@BotFather](https://t.me/BotFather) for the token,
and get your chat id from [@userinfobot](https://t.me/userinfobot). If credentials
are absent, notifications are simply skipped (logged as a warning).

### 3. Initialise the database

```bash
python app.py --init-db
```

---

## Usage (CLI)

```bash
python app.py --scan                  # daily scan of all markets, prints + persists
python app.py --scan --intraday       # use intraday (15m) data
python app.py --alerts                # live high-conviction sweep (gated by market hours)
python app.py --alerts --force-alerts # ignore market hours (testing)
python app.py --report                # build + send the daily report
python app.py --backtest AAPL --market USA --period 2y
python app.py --server                # run the FastAPI server + scheduler
```

---

## REST API

Run `python app.py --server`, then browse interactive docs at
`http://localhost:8000/docs`.

| Method | Path                | Description                                   |
|--------|---------------------|-----------------------------------------------|
| GET    | `/signals`          | Recent signals (filter `?market=`, `?limit=`) |
| GET    | `/signals/top`      | Today's high-conviction setups (score ≥ 80)   |
| GET    | `/signals/{symbol}` | All signals for a symbol                       |
| GET    | `/reports/daily`    | Recent daily reports                           |
| POST   | `/watchlist`        | Add a symbol `{ "symbol": "...", "market": "..." }` |

---

## How scoring works

| Component         | Points | Condition                          |
|-------------------|:------:|------------------------------------|
| Trend             | +30    | EMA20 > EMA50 > EMA200              |
| Momentum          | +20    | RSI in [55, 70]                    |
| Volume            | +20    | Volume > 1.5× its 20-bar average   |
| Relative Strength | +20    | Outperforming the benchmark index  |
| Breakout          | +10    | Close above prior resistance       |

**Grade:** 90–100 → A+, 80–89 → A, 70–79 → B, 60–69 → C, below 60 → ignored.
**Confidence:** ≥80 High, ≥70 Medium, else Low.

**Targets (ATR-based):** SL = entry − 1 ATR, T1 = +2 ATR, T2 = +3 ATR, T3 = +5 ATR.
Only setups with **risk/reward ≥ 1:2** are recommended (configurable via `MIN_RISK_REWARD`).

---

## Scheduler

When the server runs (and `ENABLE_SCHEDULER=true`):

- **Live-alert sweep** every `SCAN_INTERVAL_MINUTES` on weekdays. Each market is
  gated by its own local exchange hours, so alerts only fire while a market is open.
- **Daily report** at 15:15 in `SCHEDULER_TIMEZONE` (default Asia/Kolkata, just
  before the NSE close). Re-anchor by changing the timezone / trigger in
  `services/scheduler.py`.

---

## Example outputs

### Live Telegram alert

```
🚨 LIVE ALERT — BUY SETUP
━━━━━━━━━━━━━━━
Stock: BEL.NS  (INDIA)
Price: ₹425.00

Entry: ₹425.00
Stop Loss: ₹410.00

Target 1: ₹455.00
Target 2: ₹470.00
Target 3: ₹500.00

Risk Reward: 1:2.0
Confidence: High  (Score 90/100, Grade A+)

Reason:
• EMA Bullish (EMA20 > EMA50 > EMA200)
• RSI 63
• Volume 2.5x
• Outperforming index (RS +4.2%)
• Breakout Confirmed

Research & education only. Not financial advice. Zentro never places trades.
```

### Backtest summary

```
Backtest AAPL (USA) over 251 bars
  Trades            : 18
  Win rate          : 50.0%
  Profit factor     : 1.69
  Max drawdown      : -10.31%
  Sharpe ratio      : 3.63
  Avg holding (days): 5.9
  Total return      : 11.93%
```

---

## Tests

```bash
pytest                      # 37 unit + API tests, fully offline (no network)
```

Indicator math, scoring/probability thresholds, ATR target ratios and every API
route are covered. API tests use a temporary SQLite DB via dependency override.

---

## Extending the universe

Each market reads a CSV in `data/` with `symbol,name` columns. Add rows to scan
more names — Indian symbols use the yfinance `.NS` suffix, Chinese A-shares use
`.SS` / `.SZ`, Hong Kong uses `.HK`. To move to full index constituents, replace
these CSVs with the full Nifty 500 / S&P 500 / CSI 300 lists (expect slower scans
and yfinance rate-limiting).

---

## Disclaimer

Zentro is an educational research tool. It does **not** execute orders, hold
funds, or constitute investment advice. Markets carry risk; do your own research.
