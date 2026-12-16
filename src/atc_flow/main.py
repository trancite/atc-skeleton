#!/usr/bin/env python
"""ATC Conflict Detection & Resolution flow.

    ingest_data ──► run_surveillance ──► route_after_surveillance (router)
                         ▲                 ├─ "no_conflicts" ───────────► generate_report
                         │                 ├─ "max_iterations_reached" ─► generate_report
                         │                 └─ "conflicts_found"
                         │                        ▼
                         └──── "recheck" ◄── resolve_conflicts (router)

Task 2: proposed coordination between the four crews.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Literal

from crewai.flow import Flow, listen, or_, router, start
from dotenv import load_dotenv
from pydantic import BaseModel

from atc_flow import workspace as ws
from atc_flow.engine.maneuvers import apply_maneuvers, is_feasible

DEFAULT_SCENARIO = "data/scenarios/multi_conflict"


class ATCState(BaseModel):
    scenario_dir: str = DEFAULT_SCENARIO
    max_iterations: int = 3
    iteration: int = 0
    conflict_count: int = 0
    termination_reason: str = ""
    report_path: str = ""


class ATCFlow(Flow[ATCState]):
    @start()
    def ingest_data(self):
        from atc_flow.crews.data_management.data_management_crew import DataManagementCrew

        out = DataManagementCrew().crew().kickoff(inputs={"scenario_dir": self.state.scenario_dir})
        ws.save(out.pydantic, ws.validation_path())
        scenario = ws.load_scenario()
        ws.save_plans(scenario.valid_flight_plans())

    @listen(or_(ingest_data, "recheck"))
    def run_surveillance(self):
        from atc_flow.crews.surveillance.surveillance_crew import SurveillanceCrew

        self.state.iteration += 1
        n = self.state.iteration
        out = SurveillanceCrew().crew().kickoff(inputs={"iteration": n})
        ws.save(out.pydantic, ws.conflicts_path(n))
        self.state.conflict_count = len(out.pydantic.conflicts)

    @router(run_surveillance)
    def route_after_surveillance(self) -> Literal["no_conflicts", "conflicts_found", "max_iterations_reached"]:
        # if no conflicts or iteration limit hit, we terminate with that reason
        if self.state.conflict_count == 0:
            self.state.termination_reason = "no conflicts remain"
            return "no_conflicts"
        if self.state.iteration > self.state.max_iterations:
            self.state.termination_reason = (
                f"resolution limit of {self.state.max_iterations} passes reached with "
                f"{self.state.conflict_count} conflict(s) unresolved"
            )
            return "max_iterations_reached"
        # conflicts remain and we haven't hit max_iterations, so keep going
        return "conflicts_found"

    @router("conflicts_found")
    def resolve_conflicts(self) -> Literal["recheck"]:
        from atc_flow.crews.tactical_resolution.tactical_resolution_crew import TacticalResolutionCrew

        n = self.state.iteration
        scenario, plans = ws.load_scenario(), ws.load_plans()
        conflicts = ws.load_conflicts(n).conflicts
        listing = "\n".join(f"{c.priority}. {c.id} ({c.severity})" for c in conflicts)
        out = TacticalResolutionCrew().crew().kickoff(inputs={"iteration": n, "conflicts": listing})
        plan = out.pydantic

        # Apply only manoeuvres for known aircraft that respect their limits.
        # Whether they actually remove the conflicts is decided by the
        # Surveillance crew on the next pass, not taken on trust.
        aircraft = scenario.aircraft_by_id()
        by_id = {p.aircraft_id: p for p in plans}
        applicable = [
            m for m in plan.chosen_maneuvers()
            if m.aircraft_id in by_id and is_feasible(m, by_id[m.aircraft_id], aircraft[m.aircraft_id])[0]
        ]
        ws.save(plan, ws.resolutions_path(n))
        ws.save_plans(apply_maneuvers(plans, applicable))
        return "recheck"

    @listen(or_("no_conflicts", "max_iterations_reached"))
    def generate_report(self):
        from atc_flow.crews.reporting.reporting_crew import ReportingCrew

        out = ReportingCrew().crew().kickoff(inputs={"termination_reason": self.state.termination_reason})
        ws.report_path().write_text(out.raw)
        self.state.report_path = str(ws.report_path())
        return self.state.report_path


def _clean_output_dir() -> None:
    for f in ws.output_dir().glob("0*_*"):
        f.unlink()
    ws.plans_path().unlink(missing_ok=True)


def kickoff():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the ATC conflict detection and resolution flow")
    parser.add_argument("scenario_dir", nargs="?", default=os.environ.get("ATC_SCENARIO", DEFAULT_SCENARIO))
    parser.add_argument("--max-iterations", type=int, default=3)
    args = parser.parse_args()
    if not Path(args.scenario_dir).is_dir():
        parser.error(f"scenario folder not found: {args.scenario_dir}")

    _clean_output_dir()
    ATCFlow().kickoff(
        inputs={"scenario_dir": args.scenario_dir, "max_iterations": args.max_iterations}
    )


def plot():
    """`crewai flow plot` calls this. CrewAI renders into a temp folder, so
    the page and its assets are copied to docs/flow_plot/ to ship with the code."""
    import shutil

    rendered = Path(ATCFlow().plot("crewai_flow.html", show=False))
    target = Path("docs/flow_plot")
    shutil.copytree(rendered.parent, target, dirs_exist_ok=True)
    print(f"Flow plot written to {target / rendered.name}")


if __name__ == "__main__":
    kickoff()
