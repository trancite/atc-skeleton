"""Run from the project root:  PYTHONPATH=src python -m unittest discover tests"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "data" / "scenarios"

from atc_flow.engine.data import load_scenario  # noqa: E402
from atc_flow.engine.detection import detect_conflicts  # noqa: E402
from atc_flow.engine.maneuvers import apply_maneuvers, evaluate_candidate  # noqa: E402
from atc_flow.models import Maneuver  # noqa: E402


class DetectionMatchesNotebook(unittest.TestCase):
    """The provided notebook's three examples must give the same results."""

    def test_no_conflict(self):
        s = load_scenario(SCENARIOS / "sample_no_conflict")
        self.assertEqual(detect_conflicts(s), [])

    def test_one_conflict(self):
        c = detect_conflicts(load_scenario(SCENARIOS / "sample_conflict"))
        self.assertEqual([(x.time_s, x.horizontal_distance_nm) for x in c], [(112.5, 0.0)])

    def test_two_conflicts(self):
        c = detect_conflicts(load_scenario(SCENARIOS / "sample_conflict_2"))
        self.assertEqual([x.time_s for x in c], [112.5, 337.5])


class SeparationRule(unittest.TestCase):
    def test_exactly_1000_ft_is_separated(self):
        s = load_scenario(SCENARIOS / "sample_conflict")
        climbed = apply_maneuvers(s.flight_plans, [Maneuver(aircraft_id="AC1", type="altitude_change", value=31000)])
        self.assertEqual(detect_conflicts(s, climbed), [])

    def test_validator_accepts_safe_and_rejects_infeasible(self):
        s = load_scenario(SCENARIOS / "multi_conflict")
        target = next(c for c in detect_conflicts(s) if c.aircraft_1 == "IBE101")
        check = evaluate_candidate(s, s.flight_plans, target,
                                   Maneuver(aircraft_id="IBE101", type="altitude_change", value=36000))
        self.assertTrue(check.feasible and check.resolves_target)
        infeasible = evaluate_candidate(s, s.flight_plans, target,
                                        Maneuver(aircraft_id="VLG202", type="altitude_change", value=45000))
        self.assertFalse(infeasible.feasible)


class DataValidation(unittest.TestCase):
    def test_invalid_plans_are_rejected(self):
        s = load_scenario(SCENARIOS / "invalid_data")
        rejected = {i.aircraft_id for i in s.issues if i.severity == "error"}
        self.assertEqual(rejected, {"XXX999", "RYR303", "DLH505"})
        self.assertEqual({p.aircraft_id for p in s.valid_flight_plans()}, {"IBE101", "VLG202"})


if __name__ == "__main__":
    unittest.main()
