"""Scoring system based on Sporza Wielermanager rules."""

# Points per position for each race type
POINTS = {
    "Monument": [
        125, 100, 80, 70, 60, 55, 50, 45, 40, 37,
        34, 31, 28, 25, 22, 20, 18, 16, 14, 12,
        10, 9, 8, 7, 6, 5, 4, 3, 2, 1,
    ],
    "World Tour": [
        100, 80, 65, 55, 48, 44, 40, 36, 32, 30,
        27, 24, 22, 20, 18, 16, 14, 12, 10, 9,
        8, 7, 6, 5, 4, 3, 2, 2, 1, 1,
    ],
    "Niet WorldTour": [
        80, 64, 52, 44, 38, 35, 32, 29, 26, 24,
        22, 20, 18, 16, 14, 12, 11, 10, 9, 8,
        7, 6, 5, 4, 3, 3, 2, 2, 1, 1,
    ],
}

# Bonus points for captain finishing in top 6
CAPTAIN_BONUS = {
    1: 30,
    2: 25,
    3: 20,
    4: 15,
    5: 10,
    6: 5,
}

# Bonus for teammates of the winner
TEAMMATE_BONUS = 10

# Budget
TOTAL_BUDGET = 120  # million
MAX_RIDERS = 20
MAX_STARTERS = 12
MAX_BUS = 8
MAX_PER_TEAM = 4


def get_base_points(position: int, race_type: str) -> int:
    """Get base points for a finish position in a given race type."""
    pts = POINTS.get(race_type)
    if pts is None:
        return 0
    if 1 <= position <= len(pts):
        return pts[position - 1]
    return 0


def get_captain_bonus(position: int) -> int:
    """Get captain bonus points for a finish position."""
    return CAPTAIN_BONUS.get(position, 0)


def calculate_race_points(
    race_type: str,
    results: list[dict],
    captain_id: int | None = None,
    my_rider_ids: set[int] | None = None,
) -> dict[int, dict]:
    """
    Calculate points for a race.
    
    results: [{cyclist_id: int, position: int}, ...]
    captain_id: the captain's cyclist ID
    my_rider_ids: set of all my team's cyclist IDs (starters)
    
    Returns: {cyclist_id: {base: int, captain_bonus: int, teammate_bonus: int, total: int}}
    """
    if my_rider_ids is None:
        my_rider_ids = set()

    points = {}
    winner_id = None

    # Find winner among all results
    for r in results:
        if r["position"] == 1:
            winner_id = r["cyclist_id"]
            break

    for r in results:
        cid = r["cyclist_id"]
        pos = r["position"]

        if cid not in my_rider_ids:
            continue

        base = get_base_points(pos, race_type)
        cap_bonus = get_captain_bonus(pos) if cid == captain_id else 0
        tm_bonus = 0

        points[cid] = {
            "base": base,
            "captain_bonus": cap_bonus,
            "teammate_bonus": tm_bonus,
            "total": base + cap_bonus + tm_bonus,
        }

    # Teammate bonus: if the winner is in my team, all other starters get 10 pts
    if winner_id and winner_id in my_rider_ids:
        for cid in my_rider_ids:
            if cid == winner_id:
                continue
            if cid not in points:
                points[cid] = {"base": 0, "captain_bonus": 0, "teammate_bonus": 0, "total": 0}
            points[cid]["teammate_bonus"] = TEAMMATE_BONUS
            points[cid]["total"] += TEAMMATE_BONUS

    return points


def transfer_cost(transfer_number: int) -> int:
    """Cost of the Nth transfer (1-indexed). First 3 are free."""
    if transfer_number <= 3:
        return 0
    return transfer_number - 3


def total_transfer_cost(num_transfers: int) -> int:
    """Total cost of N transfers."""
    return sum(transfer_cost(i) for i in range(1, num_transfers + 1))
