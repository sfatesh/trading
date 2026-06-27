import pytest
from unittest.mock import patch, MagicMock


class TestSendNormalMessage:
    """Tests for main.send_normal_message."""

    @patch("main.requests.post")
    def test_successful_send(self, mock_post, capsys):
        mock_response = MagicMock()
        mock_response.json.return_value = {"ok": True}
        mock_post.return_value = mock_response

        from main import send_normal_message

        send_normal_message("Hello world")

        mock_post.assert_called_once()
        call_kwargs = mock_post.call_args
        assert call_kwargs[1]["json"]["text"] == "Hello world"
        assert call_kwargs[1]["json"]["parse_mode"] == "Markdown"

        captured = capsys.readouterr()
        assert "Success" in captured.out

    @patch("main.requests.post")
    def test_telegram_rejects_message(self, mock_post, capsys):
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "ok": False,
            "description": "Bad Request: chat not found",
        }
        mock_post.return_value = mock_response

        from main import send_normal_message

        send_normal_message("test")

        captured = capsys.readouterr()
        assert "rejected" in captured.out.lower() or "Error" in captured.out
        assert "Bad Request: chat not found" in captured.out

    @patch("main.requests.post", side_effect=ConnectionError("DNS failure"))
    def test_network_error(self, mock_post, capsys):
        from main import send_normal_message

        send_normal_message("test")

        captured = capsys.readouterr()
        assert "Network Error" in captured.out or "DNS failure" in captured.out

    @patch("main.requests.post")
    def test_payload_includes_chat_id_and_token_in_url(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"ok": True}
        mock_post.return_value = mock_response

        from main import send_normal_message, TOKEN, CHAT_ID

        send_normal_message("payload check")

        url_arg = mock_post.call_args[0][0]
        assert TOKEN in url_arg
        payload = mock_post.call_args[1]["json"]
        assert payload["chat_id"] == CHAT_ID

    @patch("main.requests.post")
    def test_empty_message(self, mock_post, capsys):
        mock_response = MagicMock()
        mock_response.json.return_value = {"ok": True}
        mock_post.return_value = mock_response

        from main import send_normal_message

        send_normal_message("")

        payload = mock_post.call_args[1]["json"]
        assert payload["text"] == ""

        captured = capsys.readouterr()
        assert "Success" in captured.out

    @patch("main.requests.post")
    def test_markdown_formatting_preserved(self, mock_post):
        mock_response = MagicMock()
        mock_response.json.return_value = {"ok": True}
        mock_post.return_value = mock_response

        from main import send_normal_message

        md_text = "*bold* _italic_ `code`"
        send_normal_message(md_text)

        payload = mock_post.call_args[1]["json"]
        assert payload["text"] == md_text
        assert payload["parse_mode"] == "Markdown"
