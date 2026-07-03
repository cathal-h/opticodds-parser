"""SSE consumer for /stream/odds/{sport} with last_entry_id tracking and exponential backoff."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable

import requests
import sseclient

from .client import API_KEY, BASE_URL
from .models import Odd

log = logging.getLogger(__name__)

_STREAM_HEADERS = {
    "Accept": "text/event-stream",
    "User-Agent": "opticodds-parser/1.0",
}

_BACKOFF_INITIAL = 1
_BACKOFF_MAX = 60


def stream_odds(
    sport: str,
    sportsbooks: list[str],
    leagues: list[str] | None = None,
    markets: list[str] | None = None,
    is_main: bool | None = None,
    include_fixture_updates: bool = False,
    on_odds: Callable[[Odd], None] | None = None,
    on_locked: Callable[[Odd], None] | None = None,
    on_status: Callable[[dict], None] | None = None,
) -> None:
    """
    Blocks indefinitely. Run in a thread.

    Reconnects automatically with last_entry_id so no events are missed.
    Exponential backoff on errors: 1s → 2s → 4s → … capped at 60s.
    """
    if not sportsbooks or len(sportsbooks) > 5:
        raise ValueError("sportsbooks must have 1–5 entries")

    url = f"{BASE_URL}/stream/odds/{sport}"
    last_entry_id: str | None = None
    backoff = _BACKOFF_INITIAL

    while True:
        params: list[tuple[str, str]] = [("key", API_KEY)]
        for book in sportsbooks:
            params.append(("sportsbook", book))
        if leagues:
            for league in leagues:
                params.append(("league", league))
        if markets:
            for market in markets:
                params.append(("market", market))
        if is_main is not None:
            params.append(("is_main", str(is_main).lower()))
        if include_fixture_updates:
            params.append(("include_fixture_updates", "true"))
        if last_entry_id is not None:
            params.append(("last_entry_id", last_entry_id))

        try:
            log.info("Connecting to %s (last_entry_id=%s)", url, last_entry_id)
            resp = requests.get(
                url,
                params=params,
                headers=_STREAM_HEADERS,
                stream=True,
                timeout=60,
            )
            resp.raise_for_status()
            log.info("Connected — streaming %s odds", sport)
            backoff = _BACKOFF_INITIAL  # reset on successful connect

            for event in sseclient.SSEClient(resp).events():
                if not event.data or event.data == ":":
                    continue

                event_type = event.event or "message"

                if event_type == "ping":
                    continue

                try:
                    raw = json.loads(event.data)
                except json.JSONDecodeError:
                    continue

                _dispatch(event_type, raw, last_entry_id, on_odds, on_locked, on_status)

                # Track resume point from any event that carries entry_id
                eid = str(raw.get("entry_id", ""))
                if eid:
                    last_entry_id = eid

        except KeyboardInterrupt:
            log.info("Stream stopped")
            return
        except Exception as exc:
            log.error("Stream error: %s — reconnecting in %ds", exc, backoff)
            time.sleep(backoff)
            backoff = min(backoff * 2, _BACKOFF_MAX)


def _dispatch(
    event_type: str,
    raw: dict,
    last_entry_id: str | None,
    on_odds: Callable[[Odd], None] | None,
    on_locked: Callable[[Odd], None] | None,
    on_status: Callable[[dict], None] | None,
) -> None:
    fixture_id = raw.get("fixture_id", "")
    sportsbook = raw.get("sportsbook", "")

    if event_type == "odds":
        if on_odds is None:
            return
        entries = raw.get("data") if isinstance(raw.get("data"), list) else None
        if entries:
            for entry in entries:
                log.debug("[ODDS:api] %s", entry)
                on_odds(Odd.from_dict(entry, fixture_id=fixture_id, sportsbook=sportsbook))
        else:
            log.debug("[ODDS:api] %s", raw)
            on_odds(Odd.from_dict(raw))

    elif event_type == "locked-odds":
        if on_locked is None:
            return
        log.debug("[LOCKED:api] %s", raw)
        odd = Odd.from_dict(raw)
        odd.is_locked = True
        on_locked(odd)

    elif event_type == "fixture-status":
        if on_status:
            on_status(raw)

    elif event_type not in ("connected",):
        log.debug("[%s] %s", event_type.upper(), fixture_id or raw)


# ---------------------------------------------------------------------------
# Quick smoke test — 30s CS2 stream
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import threading

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    stop = threading.Event()

    def on_odds(odd: Odd) -> None:
        print(f"[ODDS]   {odd.fixture_id} | {odd.sportsbook} | {odd.market} | {odd.name} | {odd.price_american}")

    def on_locked(odd: Odd) -> None:
        print(f"[LOCKED] {odd.fixture_id} | {odd.sportsbook}")

    t = threading.Thread(
        target=stream_odds,
        kwargs={
            "sport": "esports",
            "sportsbooks": ["betfair", "pinnacle", "1xbet", "kalshi", "polymarket"],
            "leagues": ["cs2"],
            "markets": ["moneyline"],
            "include_fixture_updates": True,
            "on_odds": on_odds,
            "on_locked": on_locked,
        },
        daemon=True,
    )
    t.start()
    time.sleep(30)
    print("Done.")
