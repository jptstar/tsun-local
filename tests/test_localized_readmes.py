from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).parents[1]

FILES = (
    "README_FR.md",
    "README_DE.md",
    "README_ES.md",
    "README_IT.md",
    "README_NL.md",
    "README_PL.md",
    "README_ZH.md",
)

ROOT_README = (ROOT / "README.md").read_text(encoding="utf-8")
ROOT_VERSION_MATCH = re.search(r"\*\*TSUN Local (\d+\.\d+\.\d+)\*\*", ROOT_README)
if ROOT_VERSION_MATCH is None:
    raise RuntimeError("Public stable version not found in README.md")
PUBLIC_STABLE_VERSION = ROOT_VERSION_MATCH.group(1)
VERSION_PATTERN = re.compile(rf"\*\*TSUN Local {re.escape(PUBLIC_STABLE_VERSION)}\*\*")

ALL_PATHS = (ROOT / "README.md", *(ROOT / "docs" / name for name in FILES))
LANG_BLOCK = re.compile(r'<p align="center">\n(?:  <a href="[^"]*README[^"]*">[^<]+</a>[ ·]*\n){8}</p>')
ICON_LINE = '<img src="https://raw.githubusercontent.com/jptstar/tsun-local/main/custom_components/tsun_local/brand/icon%402x.png" width="140" alt="TSUN Local">'
LOCALIZED_BUTTON = re.compile(r'raw\.githubusercontent\.com/jptstar/tsun-local/main/docs/badges/[a-z-]+\.svg')


def table_rows(text: str) -> list[list[str]]:
    """Rows of the first (compatibility) table only."""
    rows: list[list[str]] = []
    started = False
    for line in text.splitlines():
        if line.startswith("|"):
            started = True
            if "---" not in line:
                rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif started:
            break
    return rows


def static_badges(text: str) -> list[str]:
    return [
        line for line in text.splitlines()
        if "img.shields.io" in line and not LOCALIZED_BUTTON.search(line)
    ]


class LocalizedReadmeTests(unittest.TestCase):
    def test_all_localized_readmes_follow_current_structure(self) -> None:
        for path in ALL_PATHS:
            text = path.read_text(encoding="utf-8")
            self.assertRegex(text, VERSION_PATTERN, path.name)
            self.assertIn(ICON_LINE, text, path.name)
            self.assertEqual(LANG_BLOCK.findall(text), LANG_BLOCK.findall(ROOT_README), path.name)
            self.assertEqual(text.count("README_"), 7, path.name)
            self.assertEqual(static_badges(text), static_badges(ROOT_README), path.name)
            self.assertEqual(len(LOCALIZED_BUTTON.findall(text)), 4, path.name)
            for badge in LOCALIZED_BUTTON.findall(text):
                self.assertTrue((ROOT / 'docs' / 'badges' / badge.rsplit('/', 1)[1]).is_file(), (path.name, badge))
            self.assertIn('src="https://my.home-assistant.io/badges/hacs_repository.svg"', text, path.name)
            self.assertIn('alt="Add TSUN Local to HACS"', text, path.name)
            self.assertIn("redirect/hacs_repository/", text, path.name)
            self.assertIn("https://jptstar.github.io/tsun-local/", text, path.name)
            for url in ("test-your-inverter.html", "entities.html", "contributors.html",
                        "/blob/main/LICENSE", "redirect/hacs_repository/"):
                self.assertEqual(text.count(url), 1, (path.name, url))
            self.assertIn("Jean-Philippe TESTART", text)
            self.assertEqual(len(re.findall(r"^## ", text, re.M)), 4, path.name)
            self.assertEqual(text.count("> ⚠️"), 1, path.name)
            self.assertIn("releases/download/diagnostic-latest/TSUN-Local-Diagnostic.exe", text, path.name)
            self.assertIn("releases/download/diagnostic-latest/tsun_dump.py", text, path.name)
            self.assertLess(text.index("| 1511"), text.index("test-your-inverter.html"))

    def test_localized_sections_keep_root_layout_and_emojis(self) -> None:
        def skeleton(text: str) -> list[str]:
            return [line.split(" ")[1] for line in text.splitlines() if line.startswith("## ")]

        for path in ALL_PATHS:
            text = path.read_text(encoding="utf-8")
            self.assertEqual(skeleton(text), skeleton(ROOT_README), path.name)
            self.assertEqual(text.count("\n---\n"), 1, path.name)
            self.assertIn("<h1 align=\"center\">TSUN Local</h1>", text, path.name)
            self.assertEqual(len(re.findall(r'<h3 align="center">', text)), 1, path.name)
            self.assertIn("⚡", text)
            self.assertIn("☁️", text)

    def test_protocol_rows_and_models_match_root_readme(self) -> None:
        root_rows = table_rows(ROOT_README)
        self.assertEqual(len(root_rows), 4)  # header + 3 protocols
        for path in ALL_PATHS:
            rows = table_rows(path.read_text(encoding="utf-8"))
            self.assertEqual(len(rows), 4, path.name)
            self.assertTrue(all(len(row) == 3 for row in rows), path.name)
            self.assertEqual(rows[0][1].split(" ", 1)[0], "✅", path.name)
            self.assertEqual(rows[0][2].split(" ", 1)[0], "🧪", path.name)
            self.assertEqual(rows[1:], root_rows[1:], path.name)
        self.assertEqual(
            [row[0] for row in root_rows[1:]],
            ["1511 · TITAN", "02B0 · GEN3 / GEN3 Plus", "1097 · GEN4"],
        )

    def test_unverified_models_are_not_in_compatibility_tables(self) -> None:
        for path in ALL_PATHS:
            text = path.read_text(encoding="utf-8")
            self.assertIn("8899", text, path.name)
            self.assertIn("Tuya", text, path.name)
            for line in text.splitlines():
                if line.startswith("| "):
                    for unverified in ("MS600", "MS400"):
                        self.assertNotIn(unverified, line, path.name)

    def test_verbose_play2_transport_details_live_outside_readmes(self) -> None:
        for filename in FILES:
            text = (ROOT / "docs" / filename).read_text(encoding="utf-8")
            self.assertNotIn("LSW5BLE_17_02B0_1.08-D1", text, filename)
            self.assertNotIn("sensor_list=0x02B0", text, filename)
            self.assertNotIn("0x4510", text, filename)

    def test_removed_1511_power_candidate_is_not_back_in_compact_compatibility(self) -> None:
        candidate_words = (
            "niveau de puissance candidat",
            "leistungsniveau (kandidat)",
            "nivel de potencia (candidato)",
            "livello di potenza (candidato)",
            "vermogensniveau (kandidaat)",
            "poziom mocy (kandydat)",
            "功率水平（候选）",
        )
        for filename in FILES:
            text = (ROOT / "docs" / filename).read_text(encoding="utf-8")
            compact = text.lower()
            for phrase in candidate_words:
                self.assertNotIn(phrase.lower(), compact, filename)


if __name__ == "__main__":
    unittest.main()
