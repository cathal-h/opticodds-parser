"""Shared HTTP session and config for the OpticOdds REST API."""

import os
from pathlib import Path

import requests

# Load .env from project root
_env = Path(__file__).parent.parent / ".env"
if _env.exists():
    for _line in _env.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

API_KEY = os.environ["OPTICODDS_API_KEY"]
BASE_URL = "https://api.opticodds.com/api/v3"

_session = requests.Session()
_session.headers.update({
    "X-Api-Key": API_KEY,
    "Accept": "application/json",
    "User-Agent": "opticodds-parser/1.0",
})


def get(path: str, params: dict | None = None) -> dict:
    params = params or {}
    # Expand list values into repeated params
    flat: list[tuple[str, str]] = []
    for k, v in params.items():
        if isinstance(v, list):
            flat.extend((k, item) for item in v)
        else:
            flat.append((k, v))

    resp = _session.get(BASE_URL + path, params=flat)
    if not resp.ok:
        raise RuntimeError(f"HTTP {resp.status_code} {resp.url} — {resp.text}")
    return resp.json()
