"""Local stream test — logs both raw JSON and parsed fields to stream.log."""

import json
import logging
import threading

from opticodds.models import Odd
from opticodds.stream import stream_odds

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(message)s",
    handlers=[
        logging.FileHandler("stream.log"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("stream_test")

# opticodds.stream reconnect/error messages also go to the file
logging.getLogger("opticodds.stream").setLevel(logging.DEBUG)


def on_odds(odd: Odd) -> None:
    log.info("[ODDS]   fixture=%-24s book=%-12s market=%-12s name=%-20s price=%s",
             odd.fixture_id, odd.sportsbook, odd.market, odd.name, odd.price_american)
    log.debug("[ODDS:raw] %s", json.dumps(vars(odd)))


def on_locked(odd: Odd) -> None:
    log.info("[LOCKED] fixture=%-24s book=%s", odd.fixture_id, odd.sportsbook)
    log.debug("[LOCKED:raw] %s", json.dumps(vars(odd)))


def on_status(raw: dict) -> None:
    log.info("[STATUS] fixture=%-24s status=%s", raw.get("fixture_id"), raw.get("status"))
    log.debug("[STATUS:raw] %s", json.dumps(raw))


threading.Thread(
    target=stream_odds,
    kwargs={
        "sport": "soccer",
        "sportsbooks": ["pinnacle", "kalshi", "polymarket", "1xbet", "betonline"],
        "leagues": ["fifa_-_world_cup"],
        # "markets": ["moneyline"],
        "include_fixture_updates": True,
        "on_odds": on_odds,
        "on_locked": on_locked,
        "on_status": on_status,
    },
    daemon=True,
).start()

input("Streaming soccer — press Enter to stop\n")
