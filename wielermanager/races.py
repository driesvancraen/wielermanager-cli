"""Race calendar and types."""

from dataclasses import dataclass

RACES = [
    {"date": "2026-02-28", "name": "Omloop Nieuwsblad", "type": "World Tour"},
    {"date": "2026-03-01", "name": "Kuurne-Brussel-Kuurne", "type": "Niet WorldTour"},
    {"date": "2026-03-03", "name": "Samyn Classic", "type": "Niet WorldTour"},
    {"date": "2026-03-07", "name": "Strade Bianche", "type": "World Tour"},
    {"date": "2026-03-18", "name": "Nokere Koerse", "type": "Niet WorldTour"},
    {"date": "2026-03-20", "name": "Bredene Koksijde Classic", "type": "Niet WorldTour"},
    {"date": "2026-03-21", "name": "Milaan-Sanremo", "type": "Monument"},
    {"date": "2026-03-25", "name": "Ronde van Brugge", "type": "World Tour"},
    {"date": "2026-03-27", "name": "E3 Saxo Classic", "type": "World Tour"},
    {"date": "2026-03-29", "name": "In Flanders Fields", "type": "World Tour"},
    {"date": "2026-04-01", "name": "Dwars door Vlaanderen", "type": "World Tour"},
    {"date": "2026-04-05", "name": "Ronde van Vlaanderen", "type": "Monument"},
    {"date": "2026-04-08", "name": "Scheldeprijs", "type": "Niet WorldTour"},
    {"date": "2026-04-12", "name": "Parijs-Roubaix", "type": "Monument"},
    {"date": "2026-04-15", "name": "Ronde van Limburg", "type": "Niet WorldTour"},
    {"date": "2026-04-17", "name": "Brabantse Pijl", "type": "Niet WorldTour"},
    {"date": "2026-04-19", "name": "Amstel Gold Race", "type": "World Tour"},
    {"date": "2026-04-22", "name": "Waalse Pijl", "type": "World Tour"},
    {"date": "2026-04-26", "name": "Luik-Bastenaken-Luik", "type": "Monument"},
]


def race_key(race: dict) -> str:
    """Generate a stable key for a race."""
    return race["date"] + "_" + race["name"].lower().replace(" ", "-").replace(".", "")


def get_race_by_key(key: str) -> dict | None:
    for r in RACES:
        if race_key(r) == key:
            return r
    return None


def get_race_by_name(query: str) -> dict | None:
    """Find race by (partial) name."""
    q = query.lower()
    for r in RACES:
        if q in r["name"].lower():
            return r
    return None


def get_next_race(today: str = "") -> dict | None:
    """Return the next upcoming race based on date string YYYY-MM-DD."""
    if not today:
        from datetime import date
        today = date.today().isoformat()
    for r in RACES:
        if r["date"] >= today:
            return r
    return None


def get_past_races(today: str = "") -> list[dict]:
    if not today:
        from datetime import date
        today = date.today().isoformat()
    return [r for r in RACES if r["date"] < today]


def get_upcoming_races(today: str = "") -> list[dict]:
    if not today:
        from datetime import date
        today = date.today().isoformat()
    return [r for r in RACES if r["date"] >= today]
