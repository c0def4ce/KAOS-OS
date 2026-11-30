"""Keep the human-readable v1.0.0 progress report consistent with the records."""

from __future__ import annotations

import collections
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "release" / "v1-progress.md"
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}


def load(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class TestProgressReport(unittest.TestCase):
    def setUp(self) -> None:
        self.text = REPORT.read_text(encoding="utf-8")
        self.checklist = load("docs/release/checklist.json")
        self.plan = load("docs/release/stable-v1-plan.json")
        self.matrix = load("docs/validation/matrix.json")

    def test_matrix_summary_matches_the_matrix_and_checklist(self) -> None:
        counts = collections.Counter(case["status"] for case in self.matrix["cases"])
        summary = (
            f"{len(self.matrix['cases'])} cases, {counts['validated']} validated, "
            f"{counts['partial']} partial, {counts['planned']} planned"
        )
        self.assertIn(summary, self.text)
        self.assertEqual(self.checklist["stability"]["validation_matrix"], summary)

    def test_stable_plan_is_not_release_ready(self) -> None:
        self.assertIs(self.plan["release_ready"], False)
        self.assertIn("`release_ready: false`", self.text)

    def test_v1_plane_count_is_stated(self) -> None:
        planes = self.plan["planes"]
        v1 = [plane for plane in planes if plane["horizon"] == "v1.0.0"]
        self.assertTrue(all(plane["status"] == "planned" for plane in planes))
        self.assertIn(f"All {WORDS[len(v1)]} v1.0.0 capability planes", self.text)

    def test_blocker_counts_match_the_checklist(self) -> None:
        counts = collections.Counter(item["status"] for item in self.checklist["blockers"])
        self.assertEqual(counts["open"], 0)
        self.assertEqual(self.text.count("| closed |"), counts["closed"])
        self.assertEqual(self.text.count("| mitigated |"), counts["mitigated"])

    def test_gate_state_is_stated_as_reached(self) -> None:
        self.assertIs(self.checklist["release_ready"], True)
        self.assertIn("`release_ready: true`", self.text)


if __name__ == "__main__":
    unittest.main()
