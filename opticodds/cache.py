"""Thread-safe in-memory odds cache. Hydrate from REST snapshot, then apply stream events."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from .models import Odd
from . import rest


@dataclass
class _Entry:
    odd: Odd
    locked: bool = False


class OddsCache:
    def __init__(self) -> None:
        self._store: dict[str, _Entry] = {}
        self._lock = threading.RLock()

    def hydrate(
        self,
        fixture_ids: list[str],
        sportsbooks: list[str],
        **kwargs,
    ) -> None:
        """Populate cache from a REST snapshot. Call before opening the stream."""
        odds = rest.get_odds(fixture_ids, sportsbooks, **kwargs)
        with self._lock:
            for odd in odds:
                self._store[odd.cache_key()] = _Entry(odd=odd)

    def apply_event(self, event_type: str, odd: Odd) -> None:
        """Apply a stream event. event_type is 'odds' or 'locked-odds'."""
        key = odd.cache_key()
        with self._lock:
            if event_type == "odds":
                odd.is_locked = False
                self._store[key] = _Entry(odd=odd)
            elif event_type == "locked-odds":
                if key in self._store:
                    self._store[key].locked = True
                else:
                    # Never seen before — store it so callers can see it's locked
                    odd.is_locked = True
                    self._store[key] = _Entry(odd=odd, locked=True)

    def get(
        self,
        fixture_id: str,
        sportsbook: str,
        market: str,
        name: str,
        player_id: str = "",
    ) -> Odd | None:
        key = "||".join([fixture_id, sportsbook, market, name, player_id])
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            odd = entry.odd
            odd.is_locked = entry.locked
            return odd

    def all(self, include_locked: bool = True) -> list[Odd]:
        with self._lock:
            result = []
            for entry in self._store.values():
                if not include_locked and entry.locked:
                    continue
                odd = entry.odd
                odd.is_locked = entry.locked
                result.append(odd)
            return result

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)
