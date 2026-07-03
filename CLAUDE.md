# Project: OpticOdds integration service

## Context
lhava (prediction markets / sports betting market-making) needs a Python service that:
1. Streams live odds + consensus line from OpticOdds via SSE
2. Queries fixtures, sports, sportsbooks, markets (discovery)
3. Handles settlement/grading

## Ground rules for Claude Code

- **Reference doc lives at `docs/opticodds_api_reference.md` — read it, don't re-search the web for OpticOdds API behavior.** It already covers auth, rate limits, all relevant endpoints, streaming event types, reconnection patterns, and the consensus-line mechanism.
- If something genuinely isn't in that file, check https://developer.opticodds.com/llms.txt for the specific page before guessing — don't crawl broadly.
- API key comes from env var `OPTICODDS_API_KEY` — never hardcode it.
- Base URL: `https://api.opticodds.com/api/v3`

## Suggested build order (do one phase at a time, review before moving on)

1. `client/rest.py` — thin REST wrapper: discovery (sports/leagues/sportsbooks/markets), fixtures, odds snapshot, grader
2. `client/stream.py` — SSE consumer for `/stream/odds/{sport}` with `last_entry_id` tracking + exponential backoff reconnect
3. `client/cache.py` — local odds cache (hydrate from REST snapshot, then apply stream events; handle `locked-odds`)
4. `client/consensus.py` — wrapper for querying `OpticOdds AI` sportsbook values specifically — verify with a live call that it's available on our plan for `/fixtures/odds` and `/stream/odds` before building logic around it
5. CLI or test harness to validate against live data

## Conventions

- Python 3.11+, `httpx` (async) or `requests` — pick one, stay consistent
- `sseclient-py` for streaming (not `sseclient`)
- Type hints throughout, dataclasses or pydantic models for Odd/Fixture objects
- Tests use recorded fixtures, not live API calls
