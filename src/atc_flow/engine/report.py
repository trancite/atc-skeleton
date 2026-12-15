"""Collect intermediate files and clearance status for the Reporting Crew."""

from __future__ import annotations

from atc_flow import workspace as ws


def clearance_status() -> dict[str, str]:
    scenario = ws.load_scenario()
    original = {p.aircraft_id: p for p in scenario.flight_plans}
    final = {p.aircraft_id: p for p in ws.load_plans()}
    last = ws.load_conflicts() if ws.latest_iteration() else None
    in_conflict = {a for c in (last.conflicts if last else []) for a in (c.aircraft_1, c.aircraft_2)}

    status = {}
    for ac, plan in original.items():
        if ac not in final:
            status[ac] = "REJECTED (invalid input data)"
        elif ac in in_conflict:
            status[ac] = "NOT CLEARED (unresolved conflict)"
        elif final[ac] != plan:
            status[ac] = "CLEARED WITH AMENDMENT"
        else:
            status[ac] = "CLEARED AS FILED"
    return status


def collect_run() -> dict:
    scenario = ws.load_scenario()
    passes = []
    for n in range(1, ws.latest_iteration() + 1):
        entry = {"iteration": n, "conflicts": ws.load_conflicts(n).conflicts}
        if ws.resolutions_path(n).exists():
            entry["resolutions"] = ws.load_resolutions(n).resolutions
        passes.append(entry)
    return {
        "scenario": scenario.name,
        "waypoints": len(scenario.waypoints),
        "edges": len(scenario.edges),
        "aircraft": scenario.aircraft,
        "filed_flight_plans": scenario.flight_plans,
        "data_issues": scenario.issues,
        "passes": passes,
        "final_flight_plans": ws.load_plans(),
        "clearance": clearance_status(),
    }
