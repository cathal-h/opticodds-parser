"""REST wrappers for all OpticOdds endpoints."""

from __future__ import annotations

from .client import get
from .models import Fixture, Grade, Odd


# ---------------------------------------------------------------------------
# Discovery (cache these caller-side — they change rarely)
# ---------------------------------------------------------------------------

def get_sports() -> list[dict]:
    return get("/sports").get("data", [])


def get_leagues(sport: str) -> list[dict]:
    return get("/leagues", {"sport": sport}).get("data", [])


def get_sportsbooks(active_only: bool = False) -> list[dict]:
    path = "/sportsbooks/active" if active_only else "/sportsbooks"
    return get(path).get("data", [])


def get_markets(sport: str, league: str | None = None) -> list[dict]:
    params: dict = {"sport": sport}
    if league:
        params["league"] = league
    return get("/markets", params).get("data", [])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def get_active_fixtures(sport: str, league: str | None = None) -> list[Fixture]:
    """Recommended starting point — only fixtures that have ever had odds."""
    params: dict = {"sport": sport}
    if league:
        params["league"] = league
    data = get("/fixtures/active", params).get("data", [])
    return [Fixture.from_dict(d) for d in data]


def get_fixtures(
    sport: str | None = None,
    league: str | None = None,
    start_date: str | None = None,
    start_date_after: str | None = None,
    start_date_before: str | None = None,
    status: str | None = None,        # unplayed / live / completed / cancelled
    updated_since: str | None = None,
    is_live: bool | None = None,
    page: int = 1,
) -> tuple[list[Fixture], int]:
    """Returns (fixtures, total_pages)."""
    params: dict = {"page": str(page)}
    if sport:
        params["sport"] = sport
    if league:
        params["league"] = league
    if start_date:
        params["start_date"] = start_date
    if start_date_after:
        params["start_date_after"] = start_date_after
    if start_date_before:
        params["start_date_before"] = start_date_before
    if status:
        params["status"] = status
    if updated_since:
        params["updated_since"] = updated_since
    if is_live is not None:
        params["is_live"] = str(is_live).lower()

    resp = get("/fixtures", params)
    fixtures = [Fixture.from_dict(d) for d in resp.get("data", [])]
    total_pages = resp.get("total_pages", 1)
    return fixtures, total_pages


def get_all_fixtures(**kwargs) -> list[Fixture]:
    """Fetches all pages. Passes kwargs straight to get_fixtures()."""
    all_fixtures: list[Fixture] = []
    page = 1
    while True:
        batch, total = get_fixtures(page=page, **kwargs)
        all_fixtures.extend(batch)
        if page >= total:
            break
        page += 1
    return all_fixtures


# ---------------------------------------------------------------------------
# Odds snapshot
# ---------------------------------------------------------------------------

def get_odds(
    fixture_ids: list[str],
    sportsbooks: list[str],
    market: str | None = None,
    is_main: bool | None = None,
    odds_format: str = "AMERICAN",
) -> list[Odd]:
    if not fixture_ids:
        raise ValueError("fixture_ids must not be empty")
    if not sportsbooks or len(sportsbooks) > 5:
        raise ValueError("sportsbooks must have 1–5 entries")

    params: dict = {
        "fixture_id": fixture_ids,
        "sportsbook": sportsbooks,
        "odds_format": odds_format,
    }
    if market:
        params["market"] = market
    if is_main is not None:
        params["is_main"] = str(is_main).lower()

    data = get("/fixtures/odds", params).get("data", [])

    odds: list[Odd] = []
    for entry in data:
        fixture_id = entry.get("fixture_id", "")
        sportsbook = entry.get("sportsbook", "")
        for odd_dict in entry.get("odds", [entry]):
            odds.append(Odd.from_dict(odd_dict, fixture_id=fixture_id, sportsbook=sportsbook))
    return odds


# ---------------------------------------------------------------------------
# Grader / settlement
# ---------------------------------------------------------------------------

def grade(
    fixture_id: str,
    market: str,
    name: str,
    player_id: str | None = None,
    show_live_results: bool = False,
) -> Grade:
    """
    market and name must be display names exactly as returned in odds responses
    (e.g. "Point Spread", not "point_spread").
    """
    params: dict = {
        "fixture_id": fixture_id,
        "market": market,
        "name": name,
    }
    if player_id:
        params["player_id"] = player_id
    if show_live_results:
        params["show_live_results"] = "true"

    data = get("/grader/odds", params)
    return Grade.from_dict(fixture_id, market, name, data)


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json

    print("=== Sports ===")
    sports = get_sports()
    for s in sports[:5]:
        print(" ", s.get("name") or s.get("id", s))

    print("\n=== Active esports fixtures ===")
    fixtures = get_active_fixtures("esports", league="cs2")
    for f in fixtures[:5]:
        print(f"  {f.id}  {f.away_team} @ {f.home_team}  {f.start_date}  [{f.status}]")

    if fixtures:
        fid = fixtures[0].id
        print(f"\n=== Odds for {fid} (pinnacle + bet365) ===")
        odds = get_odds([fid], ["pinnacle", "bet365"])
        for o in odds[:10]:
            print(f"  {o.sportsbook} | {o.market} | {o.name} | {o.selection} | {o.price_american}")
