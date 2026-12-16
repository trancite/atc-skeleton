"""Collect intermediate files and clearance status for the Reporting Crew."""

from __future__ import annotations

from atc_flow import workspace as ws
from atc_flow.models import ClearanceStatus, ConflictAssessment, FlightPlan, Scenario


def clearance_status(
    # Gives per-aircraft clearance statuses
    scenario: Scenario, final_plans: list[FlightPlan], last: ConflictAssessment | None
) -> dict[str, ClearanceStatus]:
    original = {p.aircraft_id: p for p in scenario.flight_plans}
    final = {p.aircraft_id: p for p in final_plans}
    in_conflict = {a for c in (last.conflicts if last else []) for a in (c.aircraft_1, c.aircraft_2)}

    status: dict[str, ClearanceStatus] = {}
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
    final_plans = ws.load_plans()
    # fill list of iterations of conflict resolution
    passes = []
    last = None
    for n in range(1, ws.latest_iteration() + 1):
        last = ws.load_conflicts(n)
        entry = {"iteration": n, "conflicts": last.conflicts}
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
        "final_flight_plans": final_plans,
        "clearance": clearance_status(scenario, final_plans, last),
    }
