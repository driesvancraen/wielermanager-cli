"""Data loading and cyclist/team lookups."""

import json
import os
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "docs"
CYCLISTS_FILE = DATA_DIR / "cyclists.json"
TEAM_FILE = Path(__file__).resolve().parent.parent / "data" / "my_team.json"


def _ensure_data_dir():
    TEAM_FILE.parent.mkdir(parents=True, exist_ok=True)


def load_all() -> dict:
    """Load the full cyclists.json dataset."""
    with open(CYCLISTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def load_cyclists() -> list[dict]:
    return load_all()["cyclists"]


def load_teams() -> list[dict]:
    return load_all()["teams"]


def load_budgets() -> list[dict]:
    return load_all()["budgets"]


def find_cyclist(identifier: str, cyclists: list[dict] | None = None) -> dict | None:
    """Find cyclist by id (int) or name (fuzzy substring match)."""
    if cyclists is None:
        cyclists = load_cyclists()

    # Try numeric ID first
    try:
        cid = int(identifier)
        for c in cyclists:
            if c["id"] == cid:
                return c
    except ValueError:
        pass

    # Fuzzy name search – return first match
    q = identifier.lower()
    for c in cyclists:
        if q in c.get("fullName", "").lower() or q in c.get("sanitizedFullName", "").lower():
            return c
    return None


def search_cyclists(
    query: str | None = None,
    team: str | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    rider_type: str | None = None,
    cyclists: list[dict] | None = None,
) -> list[dict]:
    """Search/filter cyclists."""
    if cyclists is None:
        cyclists = load_cyclists()
    results = cyclists

    if query:
        q = query.lower()
        results = [c for c in results if q in c.get("fullName", "").lower()]

    if team:
        t = team.lower()
        results = [
            c for c in results
            if t in c.get("team", {}).get("name", "").lower()
            or t in c.get("team", {}).get("shortName", "").lower()
        ]

    if min_price is not None:
        results = [c for c in results if c.get("price", 0) >= min_price]

    if max_price is not None:
        results = [c for c in results if c.get("price", 0) <= max_price]

    if rider_type:
        rt = rider_type.lower()
        results = [
            c for c in results
            if any(rt in r.lower() for r in c.get("riderTypes", []))
        ]

    return results


def load_my_team() -> dict:
    """Load saved team, or return empty template."""
    _ensure_data_dir()
    if TEAM_FILE.exists():
        with open(TEAM_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {
        "name": "",
        "starters": [],   # list of cyclist IDs (max 12)
        "bus": [],         # list of cyclist IDs (max 8)
        "captains": {},    # race_key -> cyclist_id
        "transfers": [],   # list of {out: id, in: id, race: str}
        "results": {},     # race_key -> [{cyclist_id, position}, ...]
    }


def save_my_team(team_data: dict):
    _ensure_data_dir()
    with open(TEAM_FILE, "w", encoding="utf-8") as f:
        json.dump(team_data, f, indent=2, ensure_ascii=False)
