#!/usr/bin/env python3
"""Wielermanager CLI – Sporza Wielermanager team management tool.

Usage:
    wielermanager renners [--zoek QUERY] [--ploeg TEAM] [--min-prijs N] [--max-prijs N] [--type TYPE] [--top N]
    wielermanager renner <id_of_naam>
    wielermanager team
    wielermanager team add <id> [--starter]
    wielermanager team remove <id>
    wielermanager team starter <id>
    wielermanager team bus <id>
    wielermanager team kopman <id> <koers>
    wielermanager team valideer
    wielermanager team reset
    wielermanager transfer <uit_id> <in_id>
    wielermanager koersen
    wielermanager koers <naam>
    wielermanager resultaat <koers> <positie:renner_id> ...
    wielermanager punten
    wielermanager budget
"""

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box

from wielermanager.data import (
    load_cyclists, search_cyclists, find_cyclist,
    load_my_team, save_my_team,
)
from wielermanager.races import RACES, race_key, get_race_by_name, get_next_race, get_past_races, get_upcoming_races
from wielermanager.scoring import (
    TOTAL_BUDGET, MAX_RIDERS, MAX_STARTERS, MAX_BUS, MAX_PER_TEAM,
    get_base_points, get_captain_bonus, calculate_race_points,
    transfer_cost, total_transfer_cost, TEAMMATE_BONUS,
)
from wielermanager.team import (
    TeamError, get_team_cyclists, team_budget_used, team_budget_remaining,
    validate_team, add_rider, remove_rider, move_rider, make_transfer, set_captain,
)

console = Console()


# ─── Root group ────────────────────────────────────────────────────────────────

@click.group()
@click.version_option("0.1.0", prog_name="wielermanager")
def cli():
    """🚴 Wielermanager CLI – beheer je Sporza Wielermanager ploeg."""
    pass


# ─── Renners (cyclists) ───────────────────────────────────────────────────────

@cli.command("renners")
@click.option("--zoek", "-z", default=None, help="Zoek op naam")
@click.option("--ploeg", "-p", default=None, help="Filter op ploeg (naam of afkorting)")
@click.option("--min-prijs", type=int, default=None, help="Minimumprijs (M)")
@click.option("--max-prijs", type=int, default=None, help="Maximumprijs (M)")
@click.option("--type", "-t", "rider_type", default=None, help="Type renner (Sprinter, Klimmer, Eendagsrenner, ...)")
@click.option("--top", "-n", type=int, default=50, help="Aantal renners tonen (standaard 50)")
@click.option("--sorteer", "-s", type=click.Choice(["prijs", "naam", "uci", "populariteit"]), default="prijs", help="Sorteer op")
def list_riders(zoek, ploeg, min_prijs, max_prijs, rider_type, top, sorteer):
    """Toon beschikbare renners."""
    results = search_cyclists(query=zoek, team=ploeg, min_price=min_prijs, max_price=max_prijs, rider_type=rider_type)

    sort_key = {
        "prijs": lambda c: (-c.get("price", 0), c.get("uciRanking", 9999)),
        "naam": lambda c: c.get("fullName", ""),
        "uci": lambda c: c.get("uciRanking", 9999),
        "populariteit": lambda c: -c.get("popularity", 0),
    }
    results.sort(key=sort_key.get(sorteer, sort_key["prijs"]))
    results = results[:top]

    table = Table(title=f"Renners ({len(results)} resultaten)", box=box.ROUNDED)
    table.add_column("ID", style="dim", width=5)
    table.add_column("Naam", style="bold cyan", min_width=25)
    table.add_column("Ploeg", min_width=15)
    table.add_column("Prijs", justify="right", style="green")
    table.add_column("UCI", justify="right")
    table.add_column("Type")
    table.add_column("Land")

    for c in results:
        types = ", ".join(c.get("riderTypes", []))
        team_name = c.get("team", {}).get("shortName", "?")
        uci = str(c.get("uciRanking", "-")) if c.get("uciRanking") else "-"
        table.add_row(
            str(c["id"]),
            c["fullName"],
            team_name,
            f"€{c['price']}M",
            uci,
            types,
            c.get("nationality", ""),
        )

    console.print(table)


@cli.command("renner")
@click.argument("identifier")
def show_rider(identifier):
    """Toon details van een renner (op ID of naam)."""
    c = find_cyclist(identifier)
    if c is None:
        console.print(f"[red]Renner '{identifier}' niet gevonden.[/red]")
        return

    team = c.get("team", {})
    types = ", ".join(c.get("riderTypes", []))
    uci = c.get("uciRanking", "-")

    panel_content = (
        f"[bold]{c['fullName']}[/bold]\n\n"
        f"ID:           {c['id']}\n"
        f"Ploeg:        {team.get('name', '?')} ({team.get('shortName', '?')})\n"
        f"Prijs:        €{c['price']}M\n"
        f"UCI Ranking:  {uci}\n"
        f"Nationaliteit:{c.get('nationality', '?')}\n"
        f"Geboortedatum:{c.get('dateOfBirth', '?')}\n"
        f"Type:         {types}\n"
        f"Populariteit: {c.get('popularity', 0):.0%}\n"
    )
    console.print(Panel(panel_content, title=f"🚴 {c['fullName']}", border_style="cyan"))


# ─── Team ──────────────────────────────────────────────────────────────────────

@cli.group("team")
def team_group():
    """Beheer je ploeg."""
    pass


@team_group.command("toon")
def show_team():
    """Toon je huidige ploeg."""
    team_data = load_my_team()
    tc = get_team_cyclists(team_data)
    used = team_budget_used(team_data)
    remaining = team_budget_remaining(team_data)
    num_transfers = len(team_data.get("transfers", []))
    transfer_costs = total_transfer_cost(num_transfers)

    # Starters table
    starter_table = Table(title="⭐ Starters", box=box.ROUNDED, title_style="bold yellow")
    starter_table.add_column("ID", style="dim", width=5)
    starter_table.add_column("Naam", style="bold cyan", min_width=25)
    starter_table.add_column("Ploeg", min_width=8)
    starter_table.add_column("Prijs", justify="right", style="green")
    starter_table.add_column("UCI", justify="right")
    starter_table.add_column("Type")

    for c in tc["starters"]:
        types = ", ".join(c.get("riderTypes", []))
        starter_table.add_row(
            str(c["id"]), c["fullName"],
            c.get("team", {}).get("shortName", "?"),
            f"€{c['price']}M",
            str(c.get("uciRanking", "-")),
            types,
        )

    # Bus table
    bus_table = Table(title="🚌 Bus", box=box.ROUNDED, title_style="bold blue")
    bus_table.add_column("ID", style="dim", width=5)
    bus_table.add_column("Naam", style="bold cyan", min_width=25)
    bus_table.add_column("Ploeg", min_width=8)
    bus_table.add_column("Prijs", justify="right", style="green")
    bus_table.add_column("UCI", justify="right")
    bus_table.add_column("Type")

    for c in tc["bus"]:
        types = ", ".join(c.get("riderTypes", []))
        bus_table.add_row(
            str(c["id"]), c["fullName"],
            c.get("team", {}).get("shortName", "?"),
            f"€{c['price']}M",
            str(c.get("uciRanking", "-")),
            types,
        )

    console.print(starter_table)
    console.print(bus_table)
    console.print()

    # Summary
    summary = (
        f"Starters: {len(tc['starters'])}/{MAX_STARTERS}  |  "
        f"Bus: {len(tc['bus'])}/{MAX_BUS}  |  "
        f"Totaal: {len(tc['starters']) + len(tc['bus'])}/{MAX_RIDERS}\n"
        f"Budget gebruikt: €{used}M  |  "
        f"Transfers: {num_transfers} (kost: €{transfer_costs}M)  |  "
        f"Resterend: €{remaining}M"
    )
    console.print(Panel(summary, title="📊 Overzicht", border_style="green"))

    # Validation
    errors = validate_team(team_data)
    if errors:
        console.print("\n[red bold]⚠ Validatiefouten:[/red bold]")
        for e in errors:
            console.print(f"  [red]• {e}[/red]")
    else:
        console.print("\n[green]✓ Ploeg is geldig![/green]")


@team_group.command("add")
@click.argument("identifier")
@click.option("--starter", is_flag=True, default=False, help="Voeg toe als starter (anders bus)")
def add_to_team(identifier, starter):
    """Voeg een renner toe aan je ploeg."""
    c = find_cyclist(identifier)
    if c is None:
        console.print(f"[red]Renner '{identifier}' niet gevonden.[/red]")
        return

    role = "starters" if starter else "bus"
    try:
        msg = add_rider(c["id"], role)
        console.print(f"[green]✓ {msg}[/green]")
    except TeamError as e:
        console.print(f"[red]✗ {e}[/red]")


@team_group.command("remove")
@click.argument("identifier")
def remove_from_team(identifier):
    """Verwijder een renner uit je ploeg."""
    c = find_cyclist(identifier)
    if c is None:
        console.print(f"[red]Renner '{identifier}' niet gevonden.[/red]")
        return

    try:
        msg = remove_rider(c["id"])
        console.print(f"[green]✓ {msg}[/green]")
    except TeamError as e:
        console.print(f"[red]✗ {e}[/red]")


@team_group.command("starter")
@click.argument("identifier")
def to_starter(identifier):
    """Verplaats een renner van bus naar starters."""
    c = find_cyclist(identifier)
    if c is None:
        console.print(f"[red]Renner '{identifier}' niet gevonden.[/red]")
        return

    try:
        msg = move_rider(c["id"], "starters")
        console.print(f"[green]✓ {msg}[/green]")
    except TeamError as e:
        console.print(f"[red]✗ {e}[/red]")


@team_group.command("bus")
@click.argument("identifier")
def to_bus(identifier):
    """Verplaats een renner van starters naar bus."""
    c = find_cyclist(identifier)
    if c is None:
        console.print(f"[red]Renner '{identifier}' niet gevonden.[/red]")
        return

    try:
        msg = move_rider(c["id"], "bus")
        console.print(f"[green]✓ {msg}[/green]")
    except TeamError as e:
        console.print(f"[red]✗ {e}[/red]")


@team_group.command("kopman")
@click.argument("identifier")
@click.argument("koers")
def set_team_captain(identifier, koers):
    """Duid een kopman aan voor een koers."""
    c = find_cyclist(identifier)
    if c is None:
        console.print(f"[red]Renner '{identifier}' niet gevonden.[/red]")
        return

    race = get_race_by_name(koers)
    if race is None:
        console.print(f"[red]Koers '{koers}' niet gevonden.[/red]")
        return

    rk = race_key(race)
    try:
        msg = set_captain(c["id"], rk)
        console.print(f"[green]✓ {c['fullName']} is kopman voor {race['name']}[/green]")
    except TeamError as e:
        console.print(f"[red]✗ {e}[/red]")


@team_group.command("valideer")
def validate():
    """Valideer je ploeg tegen de spelregels."""
    team_data = load_my_team()
    errors = validate_team(team_data)
    if errors:
        console.print("[red bold]⚠ Validatiefouten:[/red bold]")
        for e in errors:
            console.print(f"  [red]• {e}[/red]")
    else:
        console.print("[green]✓ Ploeg is geldig![/green]")


@team_group.command("reset")
@click.confirmation_option(prompt="Weet je zeker dat je je ploeg wilt resetten?")
def reset_team():
    """Reset je volledige ploeg."""
    save_my_team({
        "name": "",
        "starters": [],
        "bus": [],
        "captains": {},
        "transfers": [],
        "results": {},
    })
    console.print("[yellow]Ploeg gereset.[/yellow]")


# ─── Transfer ─────────────────────────────────────────────────────────────────

@cli.command("transfer")
@click.argument("uit")
@click.argument("nieuw")
def do_transfer(uit, nieuw):
    """Maak een transfer: wissel een renner uit je ploeg.

    UIT = ID of naam van de renner die vertrekt
    NIEUW = ID of naam van de nieuwe renner
    """
    out_c = find_cyclist(uit)
    in_c = find_cyclist(nieuw)

    if out_c is None:
        console.print(f"[red]Renner '{uit}' niet gevonden.[/red]")
        return
    if in_c is None:
        console.print(f"[red]Renner '{nieuw}' niet gevonden.[/red]")
        return

    try:
        msg = make_transfer(out_c["id"], in_c["id"])
        console.print(f"[green]✓ {msg}[/green]")
    except TeamError as e:
        console.print(f"[red]✗ {e}[/red]")


# ─── Koersen (races) ──────────────────────────────────────────────────────────

@cli.command("koersen")
def list_races():
    """Toon de koerskalender."""
    from datetime import date
    today = date.today().isoformat()

    table = Table(title="🏁 Koerskalender Voorjaarsklassiekers 2026", box=box.ROUNDED)
    table.add_column("Datum", style="dim", width=12)
    table.add_column("Koers", style="bold", min_width=25)
    table.add_column("Type", min_width=15)
    table.add_column("Status", justify="center")

    team_data = load_my_team()
    captains = team_data.get("captains", {})

    for r in RACES:
        rk = race_key(r)
        if r["date"] < today:
            status = "[dim]✓ Gereden[/dim]"
        elif r["date"] == today:
            status = "[bold yellow]⚡ Vandaag[/bold yellow]"
        else:
            status = "[green]○ Gepland[/green]"

        # Type styling
        type_style = {
            "Monument": "[bold red]Monument[/bold red]",
            "World Tour": "[bold blue]World Tour[/bold blue]",
            "Niet WorldTour": "[dim]Niet WorldTour[/dim]",
        }

        captain_id = captains.get(rk)
        captain_name = ""
        if captain_id:
            c = find_cyclist(str(captain_id))
            if c:
                captain_name = f" 👑 {c['fullName']}"

        table.add_row(
            r["date"],
            r["name"] + captain_name,
            type_style.get(r["type"], r["type"]),
            status,
        )

    console.print(table)

    nxt = get_next_race(today)
    if nxt:
        console.print(f"\n[bold]Volgende koers:[/bold] {nxt['name']} ({nxt['date']}) – {nxt['type']}")


@cli.command("koers")
@click.argument("naam")
def show_race(naam):
    """Toon details van een koers."""
    race = get_race_by_name(naam)
    if race is None:
        console.print(f"[red]Koers '{naam}' niet gevonden.[/red]")
        return

    rk = race_key(race)
    team_data = load_my_team()

    # Points table for this race type
    from wielermanager.scoring import POINTS
    pts = POINTS.get(race["type"], [])

    panel = (
        f"[bold]{race['name']}[/bold]\n\n"
        f"Datum: {race['date']}\n"
        f"Type:  {race['type']}\n\n"
    )

    captain_id = team_data.get("captains", {}).get(rk)
    if captain_id:
        c = find_cyclist(str(captain_id))
        panel += f"Kopman: {c['fullName'] if c else captain_id}\n\n"

    panel += "Punten per positie:\n"
    for i, p in enumerate(pts[:10], 1):
        panel += f"  {i:2d}. {p} punten\n"
    if len(pts) > 10:
        panel += f"  ... (tot positie {len(pts)})\n"

    console.print(Panel(panel, title=f"🏁 {race['name']}", border_style="yellow"))


# ─── Resultaat (enter race results) ──────────────────────────────────────────

@cli.command("resultaat")
@click.argument("koers")
@click.argument("posities", nargs=-1, required=True)
def enter_result(koers, posities):
    """Voer koersresultaten in.

    Format: wielermanager resultaat <koers> <pos>:<renner_id> ...
    Voorbeeld: wielermanager resultaat "Omloop" 1:377 2:28 3:219
    """
    race = get_race_by_name(koers)
    if race is None:
        console.print(f"[red]Koers '{koers}' niet gevonden.[/red]")
        return

    rk = race_key(race)
    results = []

    for entry in posities:
        try:
            pos_str, cid_str = entry.split(":")
            pos = int(pos_str)
            cid = int(cid_str)
            results.append({"position": pos, "cyclist_id": cid})
        except ValueError:
            console.print(f"[red]Ongeldig formaat: '{entry}'. Gebruik positie:renner_id[/red]")
            return

    team_data = load_my_team()
    team_data.setdefault("results", {})[rk] = results
    save_my_team(team_data)

    # Calculate points
    starters = set(team_data.get("starters", []))
    captain_id = team_data.get("captains", {}).get(rk)
    points = calculate_race_points(race["type"], results, captain_id, starters)

    table = Table(title=f"Resultaat {race['name']}", box=box.ROUNDED)
    table.add_column("Pos", justify="right", width=4)
    table.add_column("Renner", min_width=25)
    table.add_column("Basis", justify="right")
    table.add_column("Kopman", justify="right")
    table.add_column("Ploegmaat", justify="right")
    table.add_column("Totaal", justify="right", style="bold green")

    for r in sorted(results, key=lambda x: x["position"]):
        cid = r["cyclist_id"]
        c = find_cyclist(str(cid))
        name = c["fullName"] if c else str(cid)
        in_team = cid in starters

        if cid in points:
            p = points[cid]
            name_display = f"[bold]{name}[/bold]" if in_team else name
            if cid == captain_id:
                name_display += " 👑"
            table.add_row(
                str(r["position"]),
                name_display,
                str(p["base"]),
                str(p["captain_bonus"]) if p["captain_bonus"] else "",
                str(p["teammate_bonus"]) if p["teammate_bonus"] else "",
                str(p["total"]),
            )
        else:
            table.add_row(str(r["position"]), f"[dim]{name}[/dim]", "", "", "", "")

    console.print(table)

    total = sum(p["total"] for p in points.values())
    console.print(f"\n[bold green]Totaal punten deze koers: {total}[/bold green]")


# ─── Punten (points overview) ────────────────────────────────────────────────

@cli.command("punten")
def show_points():
    """Toon puntenoverzicht over alle koersen."""
    team_data = load_my_team()
    all_results = team_data.get("results", {})
    captains = team_data.get("captains", {})
    starters = set(team_data.get("starters", []))
    bus = set(team_data.get("bus", []))
    all_ids = starters | bus

    if not all_results:
        console.print("[yellow]Nog geen resultaten ingevoerd.[/yellow]")
        return

    # Aggregate points per rider across all races
    rider_points: dict[int, dict] = {}
    race_totals: dict[str, int] = {}

    for rk, results in all_results.items():
        race = None
        for r in RACES:
            if race_key(r) == rk:
                race = r
                break
        if race is None:
            continue

        captain_id = captains.get(rk)
        points = calculate_race_points(race["type"], results, captain_id, starters)
        race_total = sum(p["total"] for p in points.values())
        race_totals[rk] = race_total

        for cid, p in points.items():
            if cid not in rider_points:
                rider_points[cid] = {"base": 0, "captain_bonus": 0, "teammate_bonus": 0, "total": 0, "races": 0}
            rider_points[cid]["base"] += p["base"]
            rider_points[cid]["captain_bonus"] += p["captain_bonus"]
            rider_points[cid]["teammate_bonus"] += p["teammate_bonus"]
            rider_points[cid]["total"] += p["total"]
            if p["total"] > 0:
                rider_points[cid]["races"] += 1

    # Race summary
    race_table = Table(title="📊 Punten per Koers", box=box.ROUNDED)
    race_table.add_column("Koers", min_width=25)
    race_table.add_column("Type")
    race_table.add_column("Punten", justify="right", style="bold green")

    for rk, total in race_totals.items():
        race = None
        for r in RACES:
            if race_key(r) == rk:
                race = r
                break
        if race:
            race_table.add_row(race["name"], race["type"], str(total))

    console.print(race_table)

    # Rider summary
    rider_table = Table(title="\n🚴 Punten per Renner", box=box.ROUNDED)
    rider_table.add_column("Naam", min_width=25, style="bold cyan")
    rider_table.add_column("Koersen", justify="right")
    rider_table.add_column("Basis", justify="right")
    rider_table.add_column("Kopman", justify="right")
    rider_table.add_column("Ploegmaat", justify="right")
    rider_table.add_column("Totaal", justify="right", style="bold green")

    sorted_riders = sorted(rider_points.items(), key=lambda x: -x[1]["total"])
    for cid, p in sorted_riders:
        c = find_cyclist(str(cid))
        name = c["fullName"] if c else str(cid)
        rider_table.add_row(
            name,
            str(p["races"]),
            str(p["base"]),
            str(p["captain_bonus"]) if p["captain_bonus"] else "",
            str(p["teammate_bonus"]) if p["teammate_bonus"] else "",
            str(p["total"]),
        )

    console.print(rider_table)

    grand_total = sum(p["total"] for p in rider_points.values())
    console.print(f"\n[bold green]🏆 Totaal punten: {grand_total}[/bold green]")


# ─── Budget ──────────────────────────────────────────────────────────────────

@cli.command("budget")
def show_budget():
    """Toon budgetoverzicht."""
    team_data = load_my_team()
    used = team_budget_used(team_data)
    remaining = team_budget_remaining(team_data)
    num_transfers = len(team_data.get("transfers", []))
    transfer_costs = total_transfer_cost(num_transfers)
    next_cost = transfer_cost(num_transfers + 1)

    table = Table(title="💰 Budget", box=box.ROUNDED)
    table.add_column("", min_width=25)
    table.add_column("Bedrag", justify="right", style="bold")

    table.add_row("Totaal budget", f"€{TOTAL_BUDGET}M")
    table.add_row("Renners", f"€{used}M")
    table.add_row(f"Transfers ({num_transfers}x)", f"€{transfer_costs}M")
    table.add_row("─" * 25, "─" * 8)
    table.add_row("[bold]Resterend[/bold]", f"[{'green' if remaining >= 0 else 'red'}]€{remaining}M[/]")
    table.add_row("", "")
    table.add_row("[dim]Volgende transfer kost[/dim]", f"[dim]€{next_cost}M[/dim]")

    console.print(table)

    if num_transfers > 0:
        console.print("\n[bold]Transferhistoriek:[/bold]")
        for t in team_data.get("transfers", []):
            cost_str = f"€{t['cost']}M" if t.get("cost", 0) > 0 else "gratis"
            console.print(f"  {t['number']}. {t.get('out_name', t['out'])} → {t.get('in_name', t['in'])} ({cost_str})")


# ─── Ploegen (team overview from data) ───────────────────────────────────────

@cli.command("ploegen")
def list_teams():
    """Toon alle wielerploegen en hun renners."""
    from wielermanager.data import load_teams
    cyclists = load_cyclists()
    teams = load_teams()

    # Group cyclists by team
    by_team: dict[int, list] = {}
    for c in cyclists:
        tid = c.get("teamId")
        if tid:
            by_team.setdefault(tid, []).append(c)

    table = Table(title="🏢 Wielerploegen", box=box.ROUNDED)
    table.add_column("Ploeg", style="bold", min_width=30)
    table.add_column("Afk.", width=5)
    table.add_column("Renners", justify="right")
    table.add_column("Gem. prijs", justify="right")

    for t in sorted(teams, key=lambda x: x.get("name", "")):
        riders = by_team.get(t["id"], [])
        avg_price = sum(r["price"] for r in riders) / len(riders) if riders else 0
        table.add_row(
            t["name"], t["shortName"],
            str(len(riders)),
            f"€{avg_price:.1f}M",
        )

    console.print(table)


# ─── Regels ──────────────────────────────────────────────────────────────────

@cli.command("regels")
def show_rules():
    """Toon een samenvatting van de spelregels."""
    from wielermanager.scoring import POINTS, CAPTAIN_BONUS

    rules = f"""[bold]🚴 Sporza Wielermanager – Spelregels[/bold]

[bold yellow]Ploeg:[/bold yellow]
  • 20 renners: {MAX_STARTERS} starters + {MAX_BUS} in de bus
  • Max {MAX_PER_TEAM} renners per ploeg
  • Budget: €{TOTAL_BUDGET}M

[bold yellow]Puntentelling (top 5):[/bold yellow]
  Monument:      {', '.join(str(p) for p in POINTS['Monument'][:5])}...
  World Tour:    {', '.join(str(p) for p in POINTS['World Tour'][:5])}...
  Niet WT:       {', '.join(str(p) for p in POINTS['Niet WorldTour'][:5])}...

[bold yellow]Kopman bonus (top 6):[/bold yellow]
  1e: +{CAPTAIN_BONUS[1]}  2e: +{CAPTAIN_BONUS[2]}  3e: +{CAPTAIN_BONUS[3]}  4e: +{CAPTAIN_BONUS[4]}  5e: +{CAPTAIN_BONUS[5]}  6e: +{CAPTAIN_BONUS[6]}

[bold yellow]Ploegmaatbonus:[/bold yellow]
  Ploegmaats van de winnaar: +{TEAMMATE_BONUS} punten

[bold yellow]Transfers:[/bold yellow]
  Eerste 3 gratis, daarna: 4e = €1M, 5e = €2M, 6e = €3M, ...
"""
    console.print(Panel(rules, border_style="cyan"))


# ─── Auto-suggest team ───────────────────────────────────────────────────────

@cli.command("suggest")
@click.option("--budget", "-b", type=int, default=TOTAL_BUDGET, help="Beschikbaar budget")
@click.option("--top", "-n", type=int, default=20, help="Aantal renners te selecteren")
def suggest_team(budget, top):
    """Stel een ploeg voor op basis van prijs/kwaliteit."""
    cyclists = load_cyclists()
    # Sort by UCI ranking (lower = better) as proxy for quality
    ranked = [c for c in cyclists if c.get("uciRanking")]
    ranked.sort(key=lambda c: c.get("uciRanking", 9999))

    selected = []
    team_counts: dict[str, int] = {}
    total_cost = 0

    for c in ranked:
        if len(selected) >= top:
            break

        team_name = c.get("team", {}).get("name", "?")
        if team_counts.get(team_name, 0) >= MAX_PER_TEAM:
            continue

        if total_cost + c["price"] > budget:
            continue

        selected.append(c)
        team_counts[team_name] = team_counts.get(team_name, 0) + 1
        total_cost += c["price"]

    table = Table(title=f"💡 Voorgestelde ploeg (€{total_cost}M / €{budget}M)", box=box.ROUNDED)
    table.add_column("#", width=3)
    table.add_column("Naam", style="bold cyan", min_width=25)
    table.add_column("Ploeg")
    table.add_column("Prijs", justify="right", style="green")
    table.add_column("UCI", justify="right")
    table.add_column("Rol")

    for i, c in enumerate(selected, 1):
        rol = "⭐ Starter" if i <= 12 else "🚌 Bus"
        table.add_row(
            str(i),
            c["fullName"],
            c.get("team", {}).get("shortName", "?"),
            f"€{c['price']}M",
            str(c.get("uciRanking", "-")),
            rol,
        )

    console.print(table)
    console.print(f"\n[dim]Gebruik 'wielermanager team add <id> [--starter]' om renners toe te voegen.[/dim]")


def main():
    cli()


if __name__ == "__main__":
    main()
