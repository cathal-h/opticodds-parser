# opticodds-parser

Python client for the [OpticOdds API](https://developer.opticodds.com), built for lhava's odds ingestion pipeline. Covers REST discovery, live SSE streaming, a thread-safe local cache, and settlement grading.

## Requirements

- Python 3.11+
- An OpticOdds API key

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```
OPTICODDS_API_KEY=your_key_here
```

## Modules

| Module | Purpose |
|---|---|
| `opticodds.rest` | Discovery, fixtures, odds snapshot, grader |
| `opticodds.stream` | SSE consumer with reconnection and backoff |
| `opticodds.cache` | Thread-safe in-memory odds cache |
| `opticodds.consensus` | OpticOdds AI fair-value wrapper (plan-gated) |
| `opticodds.models` | `Fixture`, `Odd`, `Grade` dataclasses |

## Testing locally

### 1. Verify REST connectivity

Calls discovery and fetches active fixtures and odds. Prints results to stdout.

```bash
python -m opticodds.rest
```

### 2. Run the live stream test

Streams soccer odds to both the terminal and `stream.log`. Edit the sportsbook and league lists at the bottom of `stream_test.py` before running.

```bash
python stream_test.py
```

`stream.log` contains two lines per event:

- `[ODDS]` — parsed summary (fixture, book, market, selection, price)
- `[ODDS:api]` — full raw dict from the API, before any parsing

This makes it straightforward to spot fields the model doesn't yet capture (they'll appear in `[ODDS:api]` but not in the parsed line).

### 3. Run the offline test suite

No API key or network access required — tests run against recorded JSON fixtures in `tests/fixtures/`.

```bash
python -m pytest tests/ -v
```

## Usage examples

**Odds snapshot:**

```python
from opticodds.rest import get_active_fixtures, get_odds

fixtures = get_active_fixtures("soccer", league="fifa_-_world_cup")
odds = get_odds(
    fixture_ids=[fixtures[0].id],
    sportsbooks=["pinnacle", "bet365"],
    market="Moneyline",
    is_main=True,
)
for o in odds:
    print(o.sportsbook, o.name, o.price_american)
```

**Live stream into cache:**

```python
import threading
from opticodds.cache import OddsCache
from opticodds.stream import stream_odds

cache = OddsCache()
cache.hydrate(fixture_ids=[...], sportsbooks=["pinnacle", "bet365"])

threading.Thread(
    target=stream_odds,
    kwargs={
        "sport": "soccer",
        "sportsbooks": ["pinnacle", "bet365"],
        "leagues": ["fifa_-_world_cup"],
        "on_odds":   lambda odd: cache.apply_event("odds", odd),
        "on_locked": lambda odd: cache.apply_event("locked-odds", odd),
    },
    daemon=True,
).start()
```

**Settlement grading:**

```python
from opticodds.rest import grade

g = grade("fixture-id", market="Moneyline", name="Brazil")
if g.error_code:
    print(g.error_message)   # e.g. "still live"
else:
    print(g.result)           # Won / Lost / Refunded / …
```

## Rate limits

| Tier | Limit | Applies to |
|---|---|---|
| Standard | 2,500 req / 15 s | REST endpoints |
| Streaming | 250 connections / 15 s | Opening a stream (staying open is free) |
| Historical | 10 req / 15 s | `/fixtures/odds/historical` |

Cache discovery endpoints (`get_sports`, `get_leagues`, `get_sportsbooks`, `get_markets`) in your app — they change rarely and count against the standard tier.

## Notes

- `OpticOdds AI` consensus pricing is plan-gated. Set `_PLAN_ENABLED = True` in `opticodds/consensus.py` once your account rep enables access.
- Sportsbook values are case-sensitive strings — use `get_sportsbooks()` to get the exact identifiers.
- Stream connections are capped at 1–5 sportsbooks each. Use `get_active_fixtures()` rather than `get_fixtures()` as the default starting point — it only returns fixtures that have ever had odds.
