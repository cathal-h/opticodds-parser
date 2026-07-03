# OpticOdds API — Reference for lhava integration

Base URL: `https://api.opticodds.com/api/v3`
Full docs index (for future lookups): https://developer.opticodds.com/llms.txt

## Auth

Two options, use whichever is more convenient per-call:

- Header: `X-Api-Key: <KEY>`
- Query param: `?key=<KEY>`

## Rate limits

| Tier | Limit | Applies to |
|---|---|---|
| Standard | 2,500 req / 15s | `/fixtures/odds`, `/fixtures/active`, discovery endpoints |
| Streaming | 250 connections / 15s | `/stream/odds`, `/stream/results` (opening a connection costs 1; staying open is free) |
| Historical | 10 req / 15s | `/fixtures/odds/historical` |

Cache discovery endpoints (`/sports`, `/leagues`, `/sportsbooks`, `/markets`) locally — they change rarely. Don't poll `/fixtures/odds` on a timer if sub-minute freshness matters; use the stream instead.

## Consensus line

OpticOdds has an AI-blended consensus/fair-value price exposed as a **virtual sportsbook** called `OpticOdds AI` — pass it wherever you'd normally pass a `sportsbook` value (e.g. `sportsbook=OpticOdds AI`). Confirmed usage pattern in the Parlay Pricer endpoint; same identifier convention is used across sportsbook-filtered endpoints. If it doesn't come back on `/fixtures/odds` or `/stream/odds` for your plan, ask your account rep — access to `OpticOdds AI` may be plan-gated. Worth verifying with a live call before building around it.

There is also a separate paid "Odds Screen" product with a configurable weighted consensus builder — that's a different UI-layer product, not this API.

## Discovery endpoints (cache these)

| Endpoint | Notes |
|---|---|
| `GET /sports` | All sports + each sport's main markets |
| `GET /sports/active` | Sports with currently active odds |
| `GET /leagues?sport=X` | Leagues per sport (region, gender) |
| `GET /sportsbooks` | All tracked sportsbooks (`is_active`, `is_onshore`) |
| `GET /sportsbooks/active` | Active only |
| `GET /sportsbooks/last-polled` | Last poll time per book |
| `GET /markets?sport=X&league=Y` | All markets, nested sport→league→sportsbook |
| `GET /markets/active` | Markets with live odds right now |
| `GET /market-types` | Market type taxonomy |

## Fixtures

| Endpoint | Notes |
|---|---|
| `GET /fixtures/active?sport=X&league=Y` | Recommended starting point — only fixtures that have ever had odds |
| `GET /fixtures?league=Y&start_date=...` | All fixtures incl. future/never-priced. Must pass ≥1 of `sport`, `league`, `id`, `team_id`. Defaults to "3 days ago" if no date filter. Paginated (`page`, `total_pages`) |
| `GET /fixtures/tournaments` | Tournament-level fixtures |

Key filters on `/fixtures`: `start_date`, `start_date_after`, `start_date_before`, `status` (`unplayed`/`live`/`completed`/`cancelled`), `is_live`, `season_year`, `season_week`, `season_type`, `updated_since` (new — for incremental sync), `include_starting_lineups`.

## Odds (snapshot / REST)

`GET /fixtures/odds` — requires ≥1 of `fixture_id`/`team_id`/`player_id`, plus 1–5 `sportsbook` values (repeat the param, don't comma-join: `sportsbook=DraftKings&sportsbook=BetMGM`).

Optional: `market`, `is_main` (`true`=main line only, `false`=alternates only, unset=both), `odds_format`, `exclude_fees`.

`GET /fixtures/odds/historical?id=ODDS_ID&sportsbook=X` — full price history for a specific odd id. 10 req/15s limit — batch by fixture, queue with ~1.5s delay between calls for backtests.

**Odds formats:** `AMERICAN` (default), `DECIMAL`, `PROBABILITY`, `MALAY`, `HONG_KONG`, `INDONESIAN`.

**Best practice — sportsbook redundancy:** always query 2–3+ books per fixture/market. Any single book can go down; don't build risk logic around one source.

**Recommended cache key** for tracking odds locally:
- multi-book: `fixture_id || sportsbook || market || name || player_id`
- single-book: `fixture_id || market || name || player_id`
- main-line-only tracking: `fixture_id || sportsbook || market || selection || selection_line || player_id`

`grouping_key` ties related selections together (e.g. an Over/Under pair, or main+alternate line families).

## Streaming (SSE — no WebSockets, they don't offer those)

Two endpoints:

- `GET /stream/odds/{sport}` — odds changes, suspensions, optional fixture status
- `GET /stream/results/{sport}` — live scores / player results

### `/stream/odds/{sport}` params

Required: `sportsbook` (1–5, repeated param). Path: `{sport}`.
Optional: `league` (up to 10 recommended per connection), `fixture_id`, `market`, `is_main`, `is_live`, `odds_format`, `exclude_fees`, `last_entry_id` (resume point), `include_fixture_updates` (adds `fixture-status` events), `include_deep_link`.

### Event types

| Event | Meaning |
|---|---|
| `connected` | stream is live |
| `ping` | keepalive, carries server timestamp |
| `odds` | new/updated price — has `entry_id` |
| `locked-odds` | suspended/pulled — same shape as `odds`, mark selection unavailable, don't trade on it |
| `fixture-status` | status/start-time change (only if `include_fixture_updates=true`) |
| `fixture-results` (results stream only) | score/player-result update |

### Reconnection pattern (important — do this properly, it's the main source of both bugs and wasted rate-limit budget)

- Track `last_entry_id` from every event; on reconnect pass it as a query param — server replays missed events, giving exactly-once delivery.
- Exponential backoff on reconnect: 1s → 2s → 4s → ... capped at 60s. Reset to 1s on successful connect.
- A fresh connection costs 1 streaming-tier request; a stable open connection costs nothing further. Reconnect churn is what burns the 250/15s budget — this is the #1 thing to get right.
- Hydrate your local odds cache via a `/fixtures/odds` snapshot call *before* opening the stream (stream only pushes forward from connect time).
- On startup with many streams, stagger connection opens over a few seconds rather than firing them all at once.

### `is_main` and main-line movement — read this before writing cache-invalidation logic

Behavior differs depending on whether alternates exist for that market:

- **No alternates exist:** line moves → you get `locked-odds` for the old main + `odds` for the new main. Simple.
- **Alternates exist and get promoted to main:** if you filter `is_main=true`, you get `odds` for the newly-promoted line but **no** `locked-odds` for the old main — it just vanishes from your `is_main=true` view. Symmetric problem if you filter `is_main=false`.
- **`is_main` unset:** you get `odds` events for all lines with updated `is_main` flags, no `locked-odds` at all (nothing was actually suspended, roles just changed).

Recommendation: leave `is_main` unset and track the flag per-selection in your own state if you need a complete picture of main-line movement.

### Rate-limit specifics

Streaming: 250 connections/15s. One stream with 10 leagues > ten streams with 1 league each. Separate streams by sport (path requirement) and keep results streams separate from odds streams.

### Python deps

```
pip install requests sseclient-py
```
(`sseclient-py`, not `sseclient` — different package.)

## Results / scores

| Endpoint | Notes |
|---|---|
| `GET /fixtures/results?fixture_id=X` | Scores, period breakdown, `in_play` state (clock, down/distance, balls/strikes/outs, runners, etc — sport-specific), team `stats` |
| `GET /fixtures/player-results?fixture_id=X` | Player stat lines |
| `GET /fixtures/player-results/last-x` | Rolling last-N player results |
| `GET /fixtures/results/head-to-head` | H2H history |
| `GET /fixtures/results/queue/start\|stop\|status` | Queue-based results ingestion (alternative to polling/streaming) |

## Settlement / grading

`GET /grader/odds?fixture_id=X&market=Moneyline&name=Buffalo%20Bills`

- `market` and `name` must be **display names** exactly as returned in odds responses (`Point Spread`, not `point_spread`).
- Optional: `player_id` (disambiguate players across books), `show_live_results` (in-progress grading, use cautiously), `void_substitutes`.

Result values: `Won`, `Lost`, `Refunded`, `Pending`, `Half Won`, `Half Lost` (Asian markets).

Error codes worth handling explicitly: `100` game not found, `104` still live, `107` not started, `108` not completed, `109` cancelled, `201` score data not found, `212` unknown player.

`GET /grader/futures?league=X&market=Y&name=Z` — same idea for futures bets.

## Futures / outrights

- `GET /futures?sport=X&league=Y` — available futures markets
- `GET /futures/odds?sportsbook=X&league=Y&market=Y` — futures pricing

## Other useful endpoints

- `GET /injuries?sport=X&league=Y` / `/injuries/predictions`
- `GET /players?sport=X&league=Y` — player directory
- `GET /squads?team_id=X` — rosters
- `GET /teams` — team directory
- `GET /conferences`, `/divisions`, `/tournaments`
- `POST /parlay/odds` — SGP pricer; supports `OpticOdds AI` as a special sportsbook for AI consensus + correlation handling (must be the *only* sportsbook in that request, and requires `price_american`/`price_decimal` per entry)

## Copilot (separate product — automated odds generation, not needed for your read-only integration unless you're publishing your own prices back out)

RabbitMQ/poll/stream based. Endpoints exist under `/copilot/*` (fixtures, odds, grader, snapshot, queue management) — skip this section unless lhava plans to publish odds through OpticOdds rather than just consume.

## Glossary

| Term | Meaning |
|---|---|
| Main line | The primary/given line for a market |
| Alternate line | Non-primary line for the same market |
| Grouping key | Ties related selections together (e.g. Over/Under pair) |
| is_onshore | Whether a sportsbook is licensed/regulated |
| Entry ID | Stream checkpoint, used for reconnection |

## What NOT to re-fetch

This file was built from: Getting Started, Authentication, SSE Streaming Guide, Odds API Getting Started Guide, `/reference/odds.md`, `/reference/get_fixtures-odds.md` (embedded OpenAPI schema), plus one web search confirming the `OpticOdds AI` consensus mechanism. If something's missing, check https://developer.opticodds.com/llms.txt for the exact page rather than re-crawling — it lists every doc and reference page with a direct `.md` URL.
