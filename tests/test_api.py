"""API tests using a temporary SQLite database and dependency override.

These tests do not touch the network: they seed the DB directly and exercise
the FastAPI routes via Starlette's TestClient (instantiated WITHOUT a context
manager so the app lifespan -- which would start the scheduler -- does not run).
"""

from __future__ import annotations

from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app as app_module
from database.models import Base, DailyReport, Signal
from database.session import get_db


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    # Seed a couple of signals and a report.
    with TestSession() as db:
        db.add_all([
            Signal(
                symbol="BEL.NS", market="INDIA", price=425.0, score=88, grade="A",
                confidence="High", entry=425.0, stop_loss=410.0, target_1=455.0,
                target_2=470.0, target_3=500.0, risk=15.0, reward=30.0,
                risk_reward=2.0, risk_reward_label="1:2.0", reasoning="EMA Bullish; RSI 63",
                is_live_alert=True,
            ),
            Signal(
                symbol="AAPL", market="USA", price=190.0, score=72, grade="B",
                confidence="Medium", entry=190.0, stop_loss=185.0, target_1=200.0,
                target_2=205.0, target_3=215.0, risk=5.0, reward=10.0,
                risk_reward=2.0, risk_reward_label="1:2.0", reasoning="EMA Bullish",
                is_live_alert=False,
            ),
        ])
        db.add(DailyReport(report_date=date.today(), payload={"INDIA": [], "USA": [], "CHINA": []}))
        db.commit()

    def override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app_module.app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app_module.app)
    app_module.app.dependency_overrides.clear()


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "disclaimer" in r.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_list_signals(client):
    r = client.get("/signals")
    assert r.status_code == 200
    assert len(r.json()) == 2


def test_list_signals_filtered(client):
    r = client.get("/signals", params={"market": "india"})
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1 and data[0]["symbol"] == "BEL.NS"


def test_top_signals(client):
    r = client.get("/signals/top")
    assert r.status_code == 200
    # Only the score>=80 signal created today qualifies.
    symbols = {s["symbol"] for s in r.json()}
    assert symbols == {"BEL.NS"}


def test_signals_for_symbol(client):
    r = client.get("/signals/AAPL")
    assert r.status_code == 200
    assert r.json()[0]["symbol"] == "AAPL"


def test_daily_reports(client):
    r = client.get("/reports/daily")
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_add_watchlist(client):
    r = client.post("/watchlist", json={"symbol": "tsla", "market": "usa"})
    assert r.status_code == 201
    assert r.json()["symbol"] == "TSLA"


def test_add_watchlist_invalid_market(client):
    r = client.post("/watchlist", json={"symbol": "TSLA", "market": "MARS"})
    assert r.status_code == 400


def test_add_watchlist_duplicate(client):
    client.post("/watchlist", json={"symbol": "NVDA", "market": "USA"})
    r = client.post("/watchlist", json={"symbol": "NVDA", "market": "USA"})
    assert r.status_code == 409
