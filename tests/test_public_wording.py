"""Guard the exact public minimum-rig and validation wording."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MINIMUM_RIG = (
    "CPU: AMD Ryzen 5700X",
    "GPU: AMD Raedon 9060 XT",
    "RAAM: 32 GB",
    "Storage: 50 GB",
)
MATRIX_SUMMARY = "48 matrix cases (33 validated, 5 partial, 10 planned)"


def normalized_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(text.split())


class TestPublicWording(unittest.TestCase):
    def test_readme_uses_exact_minimum_rig(self) -> None:
        text = normalized_text(ROOT / "README.md")
        for phrase in MINIMUM_RIG:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_site_notes_use_exact_minimum_rig(self) -> None:
        text = normalized_text(ROOT / "web" / "README.md")
        for phrase in MINIMUM_RIG:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_site_page_uses_exact_wording(self) -> None:
        text = normalized_text(ROOT / "web" / "index.html")
        for phrase in (*MINIMUM_RIG, MATRIX_SUMMARY):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
