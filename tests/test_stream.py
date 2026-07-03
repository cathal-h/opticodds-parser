"""Tests for stream.py — no network calls."""

import json
from unittest.mock import MagicMock, patch

import pytest

from opticodds.models import Odd
from opticodds import stream as stream_module
from opticodds.stream import _dispatch


def _make_raw_odds(fixture_id="fix-1", sportsbook="pinnacle", entry_id=1001):
    return {
        "fixture_id": fixture_id,
        "sportsbook": sportsbook,
        "entry_id": entry_id,
        "data": [
            {
                "market": "Moneyline",
                "name": "Team A",
                "selection": "Team A",
                "price_american": -118,
                "is_main": True,
                "entry_id": entry_id,
            }
        ],
    }


class TestDispatch:
    def test_on_odds_called(self):
        received = []
        _dispatch("odds", _make_raw_odds(), None, on_odds=received.append, on_locked=None, on_status=None)
        assert len(received) == 1
        assert received[0].market == "Moneyline"

    def test_on_locked_called(self):
        locked = []
        raw = {"fixture_id": "fix-1", "sportsbook": "bet365", "entry_id": 99,
               "market": "Moneyline", "name": "Team A", "selection": "Team A"}
        _dispatch("locked-odds", raw, None, on_odds=None, on_locked=locked.append, on_status=None)
        assert len(locked) == 1
        assert locked[0].is_locked is True

    def test_on_status_called(self):
        statuses = []
        raw = {"fixture_id": "fix-1", "status": "live"}
        _dispatch("fixture-status", raw, None, on_odds=None, on_locked=None, on_status=statuses.append)
        assert len(statuses) == 1
        assert statuses[0]["status"] == "live"

    def test_no_callback_no_error(self):
        _dispatch("odds", _make_raw_odds(), None, on_odds=None, on_locked=None, on_status=None)
        _dispatch("locked-odds", {"fixture_id": "f", "sportsbook": "b"}, None,
                  on_odds=None, on_locked=None, on_status=None)


class TestStreamOddsValidation:
    def test_too_many_sportsbooks(self):
        from opticodds.stream import stream_odds
        with pytest.raises(ValueError, match="1–5"):
            stream_odds("esports", ["a", "b", "c", "d", "e", "f"])

    def test_empty_sportsbooks(self):
        from opticodds.stream import stream_odds
        with pytest.raises(ValueError, match="1–5"):
            stream_odds("esports", [])


class TestBackoff:
    def test_backoff_doubles_up_to_max(self):
        backoff = stream_module._BACKOFF_INITIAL
        cap = stream_module._BACKOFF_MAX
        values = []
        for _ in range(10):
            values.append(backoff)
            backoff = min(backoff * 2, cap)
        assert values == [1, 2, 4, 8, 16, 32, 60, 60, 60, 60]
