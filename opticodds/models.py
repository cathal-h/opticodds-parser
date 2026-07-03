"""Shared data models for the OpticOdds API."""

from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Fixture:
    id: str
    home_team: str
    away_team: str
    start_date: str
    status: str
    sport: str
    league: str
    is_live: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> Fixture:
        return cls(
            id=d.get("id", ""),
            home_team=(d.get("home_team") or {}).get("name", ""),
            away_team=(d.get("away_team") or {}).get("name", ""),
            start_date=d.get("start_date", ""),
            status=d.get("status", ""),
            sport=d.get("sport", ""),
            league=d.get("league", ""),
            is_live=bool(d.get("is_live", False)),
        )


@dataclass
class Odd:
    fixture_id: str
    sportsbook: str
    market: str
    name: str
    selection: str = ""
    price: float | None = None
    price_american: int | None = None
    is_main: bool | None = None
    grouping_key: str = ""
    player_id: str = ""
    entry_id: str = ""
    is_locked: bool = False
    source_ids: dict = field(default_factory=dict)  # native exchange identifiers (e.g. Kalshi market_id/selection_id)
    extra: dict = field(default_factory=dict)        # catch-all for any fields not explicitly mapped

    _KNOWN_KEYS = frozenset({
        "fixture_id", "sportsbook", "market", "name", "selection",
        "price", "price_american", "is_main", "grouping_key",
        "player_id", "entry_id", "source_ids",
    })

    @classmethod
    def from_dict(cls, d: dict, fixture_id: str = "", sportsbook: str = "") -> Odd:
        return cls(
            fixture_id=d.get("fixture_id", fixture_id),
            sportsbook=d.get("sportsbook", sportsbook),
            market=d.get("market", ""),
            name=d.get("name", ""),
            selection=d.get("selection", ""),
            price=d.get("price"),
            price_american=d.get("price_american"),
            is_main=d.get("is_main"),
            grouping_key=d.get("grouping_key", ""),
            player_id=d.get("player_id", ""),
            entry_id=str(d.get("entry_id", "")),
            source_ids=d.get("source_ids") or {},
            extra={k: v for k, v in d.items() if k not in cls._KNOWN_KEYS},
        )

    def cache_key(self) -> str:
        return "||".join([
            self.fixture_id,
            self.sportsbook,
            self.market,
            self.name,
            self.player_id,
        ])


GRADER_ERRORS: dict[int, str] = {
    100: "game not found",
    104: "still live",
    107: "not started",
    108: "not completed",
    109: "cancelled",
    201: "score data not found",
    212: "unknown player",
}


@dataclass
class Grade:
    fixture_id: str
    market: str
    name: str
    result: str = ""          # Won / Lost / Refunded / Pending / Half Won / Half Lost
    error_code: int | None = None
    error_message: str = ""

    @classmethod
    def from_dict(cls, fixture_id: str, market: str, name: str, d: dict) -> Grade:
        code = d.get("error_code")
        return cls(
            fixture_id=fixture_id,
            market=market,
            name=name,
            result=d.get("result", ""),
            error_code=code,
            error_message=GRADER_ERRORS.get(code, d.get("error_message", "")) if code else "",
        )
