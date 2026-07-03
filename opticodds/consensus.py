"""Wrapper for the OpticOdds AI consensus/fair-value line.

OpticOdds AI is exposed as a virtual sportsbook. Access is plan-gated —
confirmed 403 on this account as of 2026-07-02. Contact your account rep
to enable it. Until then, get_consensus_odds() returns [] and logs a warning.
"""

from __future__ import annotations

import logging

from .models import Odd
from . import rest

log = logging.getLogger(__name__)

CONSENSUS_BOOK = "OpticOdds AI"

# Set to True once account rep confirms OpticOdds AI is enabled on the plan.
_PLAN_ENABLED: bool = False


def get_consensus_odds(
    fixture_ids: list[str],
    market: str | None = None,
    is_main: bool | None = None,
    odds_format: str = "AMERICAN",
) -> list[Odd]:
    """
    Returns AI consensus prices for the given fixtures.

    Returns [] if OpticOdds AI is not enabled on this plan (HTTP 403).
    Flip _PLAN_ENABLED = True once your account rep enables access.
    """
    if not _PLAN_ENABLED:
        log.warning(
            "OpticOdds AI is not enabled on this plan — skipping consensus call. "
            "Contact your account rep to enable it."
        )
        return []

    try:
        odds = rest.get_odds(
            fixture_ids,
            [CONSENSUS_BOOK],
            market=market,
            is_main=is_main,
            odds_format=odds_format,
        )
    except RuntimeError as exc:
        if "403" in str(exc):
            log.error(
                "OpticOdds AI returned 403 — not enabled on this plan. "
                "Set _PLAN_ENABLED = False or contact your account rep."
            )
            return []
        raise

    if not odds:
        log.warning("OpticOdds AI returned no odds for fixtures %s", fixture_ids)
    return odds


# ---------------------------------------------------------------------------
# Smoke test — verify plan access
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    import logging as _logging

    _logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    from . import rest as _rest

    fixtures = _rest.get_active_fixtures("esports", league="cs2")
    if not fixtures:
        print("No active CS2 fixtures — try a different sport/league.")
        sys.exit(0)

    fid = fixtures[0].id
    print(f"Checking OpticOdds AI consensus for fixture {fid} ...")
    if not _PLAN_ENABLED:
        print("OpticOdds AI is not enabled on this plan (_PLAN_ENABLED = False).")
        print("Contact your account rep, then set _PLAN_ENABLED = True in consensus.py.")
        sys.exit(0)
    odds = get_consensus_odds([fid])
    if odds:
        for o in odds:
            print(f"  {o.market} | {o.name} | {o.selection} | {o.price_american}")
    else:
        print("No data returned.")
