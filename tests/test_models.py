"""Tests for models.py — no network calls."""

import pytest
from opticodds.models import Fixture, Odd, Grade, GRADER_ERRORS


class TestFixture:
    def test_from_dict_full(self):
        d = {
            "id": "fix-1",
            "home_team": {"name": "Home"},
            "away_team": {"name": "Away"},
            "start_date": "2026-07-02T18:00:00Z",
            "status": "unplayed",
            "sport": "esports",
            "league": "cs2",
            "is_live": False,
        }
        f = Fixture.from_dict(d)
        assert f.id == "fix-1"
        assert f.home_team == "Home"
        assert f.away_team == "Away"
        assert f.is_live is False

    def test_from_dict_missing_teams(self):
        f = Fixture.from_dict({"id": "fix-2", "status": "unplayed", "sport": "football", "league": "NFL"})
        assert f.home_team == ""
        assert f.away_team == ""

    def test_from_dict_none_teams(self):
        f = Fixture.from_dict({"id": "x", "home_team": None, "away_team": None, "status": "", "sport": "", "league": ""})
        assert f.home_team == ""
        assert f.away_team == ""


class TestOdd:
    def test_from_dict_basic(self):
        d = {
            "fixture_id": "fix-1",
            "sportsbook": "pinnacle",
            "market": "Moneyline",
            "name": "Team A",
            "selection": "Team A",
            "price": 1.85,
            "price_american": -118,
            "is_main": True,
            "grouping_key": "gk-1",
            "player_id": "",
            "entry_id": 1001,
        }
        o = Odd.from_dict(d)
        assert o.fixture_id == "fix-1"
        assert o.price_american == -118
        assert o.entry_id == "1001"
        assert o.is_locked is False

    def test_cache_key(self):
        o = Odd(fixture_id="f1", sportsbook="pinnacle", market="Moneyline", name="Team A", player_id="")
        assert o.cache_key() == "f1||pinnacle||Moneyline||Team A||"

    def test_cache_key_with_player(self):
        o = Odd(fixture_id="f1", sportsbook="bet365", market="Player Props", name="J. Smith", player_id="p99")
        assert o.cache_key() == "f1||bet365||Player Props||J. Smith||p99"

    def test_fixture_id_sportsbook_overrides(self):
        d = {"market": "Moneyline", "name": "X"}
        o = Odd.from_dict(d, fixture_id="override-fid", sportsbook="override-book")
        assert o.fixture_id == "override-fid"
        assert o.sportsbook == "override-book"

    def test_source_ids_captured(self):
        d = {
            "market": "Moneyline", "name": "Ivory Coast Draw",
            "source_ids": {"market_id": "KXSOCCER-25JUNCIV-DRAW", "selection_id": "yes"},
        }
        o = Odd.from_dict(d)
        assert o.source_ids == {"market_id": "KXSOCCER-25JUNCIV-DRAW", "selection_id": "yes"}

    def test_source_ids_defaults_empty(self):
        o = Odd.from_dict({"market": "Moneyline", "name": "X"})
        assert o.source_ids == {}


class TestGrade:
    def test_won(self):
        g = Grade.from_dict("fix-1", "Moneyline", "Team A", {"result": "Won"})
        assert g.result == "Won"
        assert g.error_code is None
        assert g.error_message == ""

    def test_error_code_104(self):
        g = Grade.from_dict("fix-1", "Moneyline", "Team A", {"result": "", "error_code": 104})
        assert g.error_code == 104
        assert g.error_message == "still live"

    def test_all_known_error_codes(self):
        for code, msg in GRADER_ERRORS.items():
            g = Grade.from_dict("x", "m", "n", {"error_code": code})
            assert g.error_message == msg
