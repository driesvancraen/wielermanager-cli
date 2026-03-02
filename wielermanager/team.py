"""Team management: validation, budget, constraints."""

from wielermanager.data import load_cyclists, load_my_team, save_my_team, find_cyclist
from wielermanager.scoring import TOTAL_BUDGET, MAX_RIDERS, MAX_STARTERS, MAX_BUS, MAX_PER_TEAM, transfer_cost, total_transfer_cost
from collections import Counter


class TeamError(Exception):
    pass


def get_team_cyclists(team_data: dict | None = None) -> dict:
    """Return full cyclist objects for the team, grouped by role."""
    if team_data is None:
        team_data = load_my_team()
    cyclists = load_cyclists()
    by_id = {c["id"]: c for c in cyclists}

    return {
        "starters": [by_id[cid] for cid in team_data.get("starters", []) if cid in by_id],
        "bus": [by_id[cid] for cid in team_data.get("bus", []) if cid in by_id],
    }


def team_budget_used(team_data: dict | None = None) -> int:
    """Total price of all riders in the team."""
    tc = get_team_cyclists(team_data)
    return sum(c["price"] for c in tc["starters"] + tc["bus"])


def team_budget_remaining(team_data: dict | None = None) -> int:
    if team_data is None:
        team_data = load_my_team()
    used = team_budget_used(team_data)
    transfers = len(team_data.get("transfers", []))
    cost = total_transfer_cost(transfers)
    return TOTAL_BUDGET - used - cost


def validate_team(team_data: dict | None = None) -> list[str]:
    """Validate team constraints. Returns list of error messages."""
    if team_data is None:
        team_data = load_my_team()

    errors = []
    starters = team_data.get("starters", [])
    bus = team_data.get("bus", [])
    all_ids = starters + bus

    # Check total riders
    if len(all_ids) > MAX_RIDERS:
        errors.append(f"Te veel renners: {len(all_ids)}/{MAX_RIDERS}")

    if len(starters) > MAX_STARTERS:
        errors.append(f"Te veel starters: {len(starters)}/{MAX_STARTERS}")

    if len(bus) > MAX_BUS:
        errors.append(f"Te veel busrenners: {len(bus)}/{MAX_BUS}")

    # Check duplicates
    if len(set(all_ids)) != len(all_ids):
        dupes = [cid for cid, cnt in Counter(all_ids).items() if cnt > 1]
        errors.append(f"Dubbele renners: {dupes}")

    # Check max per team
    cyclists = load_cyclists()
    by_id = {c["id"]: c for c in cyclists}
    team_counts = Counter()
    for cid in all_ids:
        if cid in by_id:
            team_name = by_id[cid].get("team", {}).get("name", "Onbekend")
            team_counts[team_name] += 1

    for team_name, count in team_counts.items():
        if count > MAX_PER_TEAM:
            errors.append(f"Te veel renners van {team_name}: {count}/{MAX_PER_TEAM}")

    # Check budget
    used = team_budget_used(team_data)
    transfers = len(team_data.get("transfers", []))
    cost = total_transfer_cost(transfers)
    if used + cost > TOTAL_BUDGET:
        errors.append(f"Budget overschreden: €{used + cost}M / €{TOTAL_BUDGET}M")

    return errors


def add_rider(cyclist_id: int, role: str = "bus") -> str:
    """Add a rider to the team. role = 'starters' or 'bus'."""
    team_data = load_my_team()
    starters = team_data.get("starters", [])
    bus = team_data.get("bus", [])
    all_ids = starters + bus

    if cyclist_id in all_ids:
        raise TeamError("Renner zit al in je ploeg")

    cyclist = find_cyclist(str(cyclist_id))
    if cyclist is None:
        raise TeamError(f"Renner met ID {cyclist_id} niet gevonden")

    if role == "starters":
        if len(starters) >= MAX_STARTERS:
            raise TeamError(f"Starters vol ({MAX_STARTERS}/{MAX_STARTERS})")
        starters.append(cyclist_id)
    else:
        if len(bus) >= MAX_BUS:
            raise TeamError(f"Bus vol ({MAX_BUS}/{MAX_BUS})")
        bus.append(cyclist_id)

    team_data["starters"] = starters
    team_data["bus"] = bus

    # Validate before saving
    errors = validate_team(team_data)
    if errors:
        raise TeamError("Validatiefouten: " + "; ".join(errors))

    save_my_team(team_data)
    return f"{cyclist['fullName']} toegevoegd aan {role}"


def remove_rider(cyclist_id: int) -> str:
    """Remove a rider from the team."""
    team_data = load_my_team()
    starters = team_data.get("starters", [])
    bus = team_data.get("bus", [])

    if cyclist_id in starters:
        starters.remove(cyclist_id)
        team_data["starters"] = starters
    elif cyclist_id in bus:
        bus.remove(cyclist_id)
        team_data["bus"] = bus
    else:
        raise TeamError(f"Renner {cyclist_id} zit niet in je ploeg")

    cyclist = find_cyclist(str(cyclist_id))
    save_my_team(team_data)
    name = cyclist["fullName"] if cyclist else str(cyclist_id)
    return f"{name} verwijderd uit je ploeg"


def move_rider(cyclist_id: int, to_role: str) -> str:
    """Move rider between starters and bus."""
    team_data = load_my_team()
    starters = team_data.get("starters", [])
    bus = team_data.get("bus", [])

    if to_role == "starters":
        if cyclist_id not in bus:
            raise TeamError("Renner zit niet in de bus")
        if len(starters) >= MAX_STARTERS:
            raise TeamError(f"Starters vol ({MAX_STARTERS}/{MAX_STARTERS})")
        bus.remove(cyclist_id)
        starters.append(cyclist_id)
    elif to_role == "bus":
        if cyclist_id not in starters:
            raise TeamError("Renner zit niet in de starters")
        if len(bus) >= MAX_BUS:
            raise TeamError(f"Bus vol ({MAX_BUS}/{MAX_BUS})")
        starters.remove(cyclist_id)
        bus.append(cyclist_id)
    else:
        raise TeamError(f"Onbekende rol: {to_role}")

    team_data["starters"] = starters
    team_data["bus"] = bus
    save_my_team(team_data)

    cyclist = find_cyclist(str(cyclist_id))
    name = cyclist["fullName"] if cyclist else str(cyclist_id)
    return f"{name} verplaatst naar {to_role}"


def make_transfer(out_id: int, in_id: int, race_key: str = "") -> str:
    """Transfer: swap one rider out for another."""
    team_data = load_my_team()
    starters = team_data.get("starters", [])
    bus = team_data.get("bus", [])
    all_ids = starters + bus

    if out_id not in all_ids:
        raise TeamError(f"Renner {out_id} zit niet in je ploeg")
    if in_id in all_ids:
        raise TeamError(f"Renner {in_id} zit al in je ploeg")

    in_cyclist = find_cyclist(str(in_id))
    if in_cyclist is None:
        raise TeamError(f"Renner {in_id} niet gevonden")

    out_cyclist = find_cyclist(str(out_id))

    # Determine role
    if out_id in starters:
        role = "starters"
        idx = starters.index(out_id)
        starters[idx] = in_id
    else:
        role = "bus"
        idx = bus.index(out_id)
        bus[idx] = in_id

    team_data["starters"] = starters
    team_data["bus"] = bus

    transfers = team_data.get("transfers", [])
    transfer_num = len(transfers) + 1
    cost = transfer_cost(transfer_num)

    transfers.append({
        "number": transfer_num,
        "out": out_id,
        "out_name": out_cyclist["fullName"] if out_cyclist else str(out_id),
        "in": in_id,
        "in_name": in_cyclist["fullName"],
        "race": race_key,
        "cost": cost,
    })
    team_data["transfers"] = transfers

    errors = validate_team(team_data)
    if errors:
        raise TeamError("Validatiefouten na transfer: " + "; ".join(errors))

    save_my_team(team_data)

    out_name = out_cyclist["fullName"] if out_cyclist else str(out_id)
    cost_str = f" (kost: €{cost}M)" if cost > 0 else " (gratis)"
    return f"Transfer {transfer_num}: {out_name} → {in_cyclist['fullName']}{cost_str}"


def set_captain(cyclist_id: int, race_key: str) -> str:
    """Set captain for a specific race."""
    team_data = load_my_team()
    starters = team_data.get("starters", [])

    if cyclist_id not in starters:
        raise TeamError("Kopman moet een starter zijn")

    captains = team_data.get("captains", {})
    captains[race_key] = cyclist_id
    team_data["captains"] = captains
    save_my_team(team_data)

    cyclist = find_cyclist(str(cyclist_id))
    name = cyclist["fullName"] if cyclist else str(cyclist_id)
    return f"{name} is kopman voor {race_key}"
