"""Guard the public site's artwork and background invariants."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")
ACCENT = "assets/images/kaos_accent.png"
HERO_ICON = "assets/images/kaos_main_icon.png"


def tags(section: str) -> list[str]:
    return re.findall(r"<img\b[^>]*>", section, flags=re.IGNORECASE)


def section_between(start: str, end: str) -> str:
    return HTML.split(start, 1)[1].split(end, 1)[0]


def attribute(tag: str, name: str) -> str:
    match = re.search(rf'\b{name}="([^"]*)"', tag, flags=re.IGNORECASE)
    return match.group(1) if match else ""


class TestWebAssets(unittest.TestCase):
    def test_header_has_one_unlabeled_accent_image(self) -> None:
        header = section_between("<header", "</header>")
        images = tags(header)
        self.assertEqual(len(images), 1, header)
        self.assertEqual(attribute(images[0], "src"), ACCENT)
        self.assertEqual(attribute(images[0], "alt"), "")
        self.assertEqual(attribute(images[0], "title"), "")
        self.assertEqual(attribute(images[0], "aria-label"), "")

    def test_footer_has_one_unlabeled_accent_image(self) -> None:
        footer = section_between("<footer", "</footer>")
        images = tags(footer)
        self.assertEqual(len(images), 1, footer)
        self.assertEqual(attribute(images[0], "src"), ACCENT)
        self.assertEqual(attribute(images[0], "alt"), "")
        self.assertEqual(attribute(images[0], "title"), "")
        self.assertEqual(attribute(images[0], "aria-label"), "")

    def test_accent_image_appears_only_in_header_and_footer(self) -> None:
        self.assertEqual(HTML.count(ACCENT), 2)

    def test_hero_uses_main_icon_derivative_without_a_ring(self) -> None:
        hero = section_between(
            "<!-- CINEMATIC HERO SECTION -->", '<section id="architecture"'
        )
        self.assertNotIn(ACCENT, hero)
        emblem = [
            tag for tag in tags(hero) if attribute(tag, "src") == HERO_ICON
        ]
        self.assertEqual(len(emblem), 1, hero)
        css_class = attribute(emblem[0], "class")
        self.assertIsNone(
            re.search(r"\b(?:ring|border|rounded-full|orbital)\b", css_class),
            css_class,
        )

    def test_hero_icon_has_no_inline_or_stylesheet_ring(self) -> None:
        hero = section_between(
            "<!-- CINEMATIC HERO SECTION -->", '<section id="architecture"'
        )
        emblem = next(
            tag for tag in tags(hero) if attribute(tag, "src") == HERO_ICON
        )
        inline_style = attribute(emblem, "style")
        self.assertEqual(inline_style, "")
        related_css = "\n".join(
            re.findall(r"\.animate-emblem\s*\{([^}]*)\}", CSS)
        )
        self.assertIsNone(
            re.search(
                r"\b(?:ring|border|rounded|orbital|box-shadow|cyan)\b",
                inline_style + "\n" + related_css,
                flags=re.IGNORECASE,
            ),
            inline_style + "\n" + related_css,
        )

    def test_accent_is_not_labeled_as_mascot_or_ship(self) -> None:
        text = re.sub(r"<[^>]+>", " ", HTML)
        self.assertIsNone(re.search(r"\bmascot\b", text, flags=re.IGNORECASE))
        self.assertIsNone(re.search(r"\bship\b", text, flags=re.IGNORECASE))

    def test_page_background_matches_image_black(self) -> None:
        self.assertIn("bg: '#010101'", HTML)
        self.assertIn("--bg-primary: #010101;", CSS)
        self.assertIn("background-color: var(--bg-primary);", CSS)


if __name__ == "__main__":
    unittest.main()
