"""Tests for cache.py — no network calls."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from opticodds.models import Odd
from opticodds.cache import OddsCache

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _make_odd(fixture_id="fix-1", sportsbook="pinnacle", market="Moneyline",
              name="Team A", price_american=-118, entry_id="1001"):
    return Odd(
        fixture_id=fixture_id,
        sportsbook=sportsbook,
        market=market,
        name=name,
        selection=name,
        price_american=price_american,
        entry_id=entry_id,
    )


class TestOddsCacheBasic:
    def test_apply_odds_and_get(self):
        cache = OddsCache()
        odd = _make_odd()
        cache.apply_event("odds", odd)
        result = cache.get("fix-1", "pinnacle", "Moneyline", "Team A")
        assert result is not None
        assert result.price_american == -118
        assert result.is_locked is False

    def test_apply_locked_odds(self):
        cache = OddsCache()
        odd = _make_odd()
        cache.apply_event("odds", odd)
        cache.apply_event("locked-odds", odd)
        result = cache.get("fix-1", "pinnacle", "Moneyline", "Team A")
        assert result.is_locked is True

    def test_locked_then_updated(self):
        cache = OddsCache()
        odd = _make_odd()
        cache.apply_event("odds", odd)
        cache.apply_event("locked-odds", odd)
        updated = _make_odd(price_american=-115, entry_id="1002")
        cache.apply_event("odds", updated)
        result = cache.get("fix-1", "pinnacle", "Moneyline", "Team A")
        assert result.is_locked is False
        assert result.price_american == -115

    def test_get_missing_returns_none(self):
        cache = OddsCache()
        assert cache.get("nope", "nope", "nope", "nope") is None

    def test_all_returns_all_entries(self):
        cache = OddsCache()
        cache.apply_event("odds", _make_odd(name="Team A"))
        cache.apply_event("odds", _make_odd(name="Team B", price_american=110))
        assert len(cache.all()) == 2

    def test_all_exclude_locked(self):
        cache = OddsCache()
        cache.apply_event("odds", _make_odd(name="Team A"))
        odd_b = _make_odd(name="Team B", price_american=110)
        cache.apply_event("odds", odd_b)
        cache.apply_event("locked-odds", odd_b)
        unlocked = cache.all(include_locked=False)
        assert len(unlocked) == 1
        assert unlocked[0].name == "Team A"

    def test_len(self):
        cache = OddsCache()
        cache.apply_event("odds", _make_odd(name="Team A"))
        cache.apply_event("odds", _make_odd(name="Team B", price_american=110))
        assert len(cache) == 2

    def test_locked_never_seen_is_stored(self):
        cache = OddsCache()
        odd = _make_odd()
        cache.apply_event("locked-odds", odd)
        result = cache.get("fix-1", "pinnacle", "Moneyline", "Team A")
        assert result is not None
        assert result.is_locked is True


class TestOddsCacheHydrate:
    def test_hydrate_populates_cache(self):
        odds_data = json.loads((FIXTURES_DIR / "odds.json").read_text())

        def fake_get_odds(fixture_ids, sportsbooks, **kwargs):
            from opticodds.models import Odd
            result = []
            for entry in odds_data["data"]:
                fid = entry["fixture_id"]
                book = entry["sportsbook"]
                for o in entry["odds"]:
                    result.append(Odd.from_dict(o, fixture_id=fid, sportsbook=book))
            return result

        with patch("opticodds.cache.rest.get_odds", side_effect=fake_get_odds):
            cache = OddsCache()
            cache.hydrate(["fixture-abc123"], ["pinnacle", "bet365"])

        assert len(cache) == 3
        o = cache.get("fixture-abc123", "pinnacle", "Moneyline", "Team A")
        assert o is not None
        assert o.price_american == -118
