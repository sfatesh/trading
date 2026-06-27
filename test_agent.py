import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
from datetime import datetime


# ---------------------------------------------------------------------------
# Tests for send_alert
# ---------------------------------------------------------------------------
class TestSendAlert:
    """Tests for agent.send_alert."""

    @patch("agent.requests.post")
    def test_sends_post_request(self, mock_post):
        mock_post.return_value = MagicMock()

        from agent import send_alert, TOKEN, CHAT_ID

        send_alert("test alert")

        mock_post.assert_called_once()
        url = mock_post.call_args[0][0]
        assert TOKEN in url
        payload = mock_post.call_args[1]["json"]
        assert payload["chat_id"] == CHAT_ID
        assert payload["text"] == "test alert"
        assert payload["parse_mode"] == "Markdown"

    @patch("agent.requests.post", side_effect=ConnectionError("timeout"))
    def test_network_error_handled(self, mock_post, capsys):
        from agent import send_alert

        send_alert("will fail")

        captured = capsys.readouterr()
        assert "Network error" in captured.out or "timeout" in captured.out

    @patch("agent.requests.post")
    def test_empty_text(self, mock_post):
        mock_post.return_value = MagicMock()
        from agent import send_alert

        send_alert("")

        payload = mock_post.call_args[1]["json"]
        assert payload["text"] == ""


# ---------------------------------------------------------------------------
# Helpers to build fake OHLCV DataFrames for get_signal
# ---------------------------------------------------------------------------
def _make_df(close_prices):
    """Build a minimal DataFrame with a 'Close' column matching yfinance output."""
    n = len(close_prices)
    dates = pd.date_range("2026-06-01", periods=n, freq="15min")
    df = pd.DataFrame(
        {
            "Open": close_prices,
            "High": close_prices,
            "Low": close_prices,
            "Close": close_prices,
            "Volume": [1000] * n,
        },
        index=dates,
    )
    return df


# ---------------------------------------------------------------------------
# Tests for get_signal
# ---------------------------------------------------------------------------
class TestGetSignal:
    """Tests for agent.get_signal."""

    @patch("agent.yf.download")
    def test_buy_signal(self, mock_download):
        """Price crosses above MA20 -> BUY."""
        prices = [100.0] * 20 + [99.0, 101.0]
        mock_download.return_value = _make_df(prices)

        from agent import get_signal

        result = get_signal("TEST.NS")

        assert result is not None
        signal, price = result
        assert signal == "BUY"
        assert isinstance(price, (float, np.floating))

    @patch("agent.yf.download")
    def test_sell_signal(self, mock_download):
        """Price crosses below MA20 -> SELL."""
        prices = [100.0] * 20 + [101.0, 99.0]
        mock_download.return_value = _make_df(prices)

        from agent import get_signal

        result = get_signal("TEST.NS")

        assert result is not None
        signal, price = result
        assert signal == "SELL"
        assert isinstance(price, (float, np.floating))

    @patch("agent.yf.download")
    def test_no_signal_when_price_stays_above(self, mock_download):
        """No crossover -> no signal."""
        prices = [100.0] * 20 + [105.0, 106.0]
        mock_download.return_value = _make_df(prices)

        from agent import get_signal

        result = get_signal("TEST.NS")
        assert result == (None, None)

    @patch("agent.yf.download")
    def test_no_signal_when_price_stays_below(self, mock_download):
        """Price consistently below MA -> no signal."""
        prices = [100.0] * 20 + [95.0, 94.0]
        mock_download.return_value = _make_df(prices)

        from agent import get_signal

        result = get_signal("TEST.NS")
        assert result == (None, None)

    @patch("agent.yf.download")
    def test_empty_dataframe(self, mock_download):
        """Empty DataFrame from yfinance -> None."""
        mock_download.return_value = pd.DataFrame()

        from agent import get_signal

        result = get_signal("TEST.NS")
        assert result is None

    @patch("agent.yf.download")
    def test_insufficient_data(self, mock_download):
        """Fewer than 20 rows -> None."""
        prices = [100.0] * 10
        mock_download.return_value = _make_df(prices)

        from agent import get_signal

        result = get_signal("TEST.NS")
        assert result is None

    @patch("agent.yf.download", side_effect=Exception("API down"))
    def test_exception_returns_none_none(self, mock_download, capsys):
        from agent import get_signal

        result = get_signal("TEST.NS")
        assert result == (None, None)

        captured = capsys.readouterr()
        assert "Error" in captured.out or "API down" in captured.out

    @patch("agent.yf.download")
    def test_download_called_with_correct_params(self, mock_download):
        mock_download.return_value = pd.DataFrame()

        from agent import get_signal

        get_signal("ITC.NS")

        mock_download.assert_called_once_with(
            "ITC.NS", period="2d", interval="15m", progress=False
        )


# ---------------------------------------------------------------------------
# Tests for module-level constants
# ---------------------------------------------------------------------------
class TestModuleConstants:

    def test_stocks_watchlist(self):
        from agent import STOCKS

        assert isinstance(STOCKS, list)
        assert len(STOCKS) > 0
        for ticker in STOCKS:
            assert ticker.endswith(".NS")
