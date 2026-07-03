"""Tests for rest.py — uses recorded JSON fixtures, no network calls."""

import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _mock_get(filename: str):
    """Return a mock that makes opticodds.client.get return recorded JSON."""
    data = json.loads((FIXTURES_DIR / filename).read_text())

    def _get(path, params=None):
        return data

    return patch("opticodds.rest.get", side_effect=_get)


class TestGetSports:
    def test_returns_list(self):
        with _mock_get("sports.json"):
            from opticodds.rest import get_sports
            sports = get_sports()
        assert isinstance(sports, list)
        assert len(sports) == 3
        assert sports[0]["id"] == "football"


class TestGetActiveFixtures:
    def test_returns_fixture_objects(self):
        with _mock_get("active_fixtures.json"):
            from opticodds.rest import get_active_fixtures
            fixtures = get_active_fixtures("esports", league="cs2")
        assert len(fixtures) == 2
        f = fixtures[0]
        assert f.id == "fixture-abc123"
        assert f.home_team == "Team A"
        assert f.away_team == "Team B"
        assert f.is_live is False

    def test_live_fixture(self):
        with _mock_get("active_fixtures.json"):
            from opticodds.rest import get_active_fixtures
            fixtures = get_active_fixtures("esports")
        assert fixtures[1].is_live is True
        assert fixtures[1].status == "live"


class TestGetOdds:
    def test_returns_odd_objects(self):
        with _mock_get("odds.json"):
            from opticodds.rest import get_odds
            odds = get_odds(["fixture-abc123"], ["pinnacle", "bet365"])
        assert len(odds) == 3
        moneylines = [o for o in odds if o.market == "Moneyline"]
        assert len(moneylines) == 3

    def test_sportsbook_assigned(self):
        with _mock_get("odds.json"):
            from opticodds.rest import get_odds
            odds = get_odds(["fixture-abc123"], ["pinnacle", "bet365"])
        books = {o.sportsbook for o in odds}
        assert "pinnacle" in books
        assert "bet365" in books

    def test_validates_too_many_sportsbooks(self):
        from opticodds.rest import get_odds
        with pytest.raises(ValueError, match="1–5"):
            get_odds(["fix-1"], ["a", "b", "c", "d", "e", "f"])

    def test_validates_empty_fixture_ids(self):
        from opticodds.rest import get_odds
        with pytest.raises(ValueError, match="fixture_ids"):
            get_odds([], ["pinnacle"])


class TestGrade:
    def test_won(self):
        with _mock_get("grade.json"):
            from opticodds.rest import grade
            g = grade("fixture-abc123", "Moneyline", "Team A")
        assert g.result == "Won"
        assert g.error_code is None

    def test_error_code_still_live(self):
        with _mock_get("grade_pending.json"):
            from opticodds.rest import grade
            g = grade("fixture-abc123", "Moneyline", "Team A")
        assert g.error_code == 104
        assert g.error_message == "still live"


class TestGetFixturesPagination:
    def test_single_page(self):
        data = {
            "data": [{"id": "f1", "home_team": {"name": "A"}, "away_team": {"name": "B"},
                      "start_date": "", "status": "unplayed", "sport": "football", "league": "NFL"}],
            "total_pages": 1,
        }
        with patch("opticodds.rest.get", return_value=data):
            from opticodds.rest import get_fixtures
            fixtures, total = get_fixtures(sport="football", league="NFL")
        assert len(fixtures) == 1
        assert total == 1

    def test_get_all_fixtures_loops_pages(self):
        page1 = {
            "data": [{"id": "f1", "home_team": {"name": "A"}, "away_team": {"name": "B"},
                      "start_date": "", "status": "unplayed", "sport": "football", "league": "NFL"}],
            "total_pages": 2,
        }
        page2 = {
            "data": [{"id": "f2", "home_team": {"name": "C"}, "away_team": {"name": "D"},
                      "start_date": "", "status": "unplayed", "sport": "football", "league": "NFL"}],
            "total_pages": 2,
        }
        responses = [page1, page2]
        with patch("opticodds.rest.get", side_effect=responses):
            from opticodds.rest import get_all_fixtures
            fixtures = get_all_fixtures(sport="football")
        assert len(fixtures) == 2
        assert fixtures[0].id == "f1"
        assert fixtures[1].id == "f2"
