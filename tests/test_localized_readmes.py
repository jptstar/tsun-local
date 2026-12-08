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
ROOT_VERSION_MATCH = re.search(r"<strong>(\d+\.\d+\.\d+)</strong>", ROOT_README)
if ROOT_VERSION_MATCH is None:
    raise RuntimeError("Public stable version not found in README.md")
PUBLIC_STABLE_VERSION = ROOT_VERSION_MATCH.group(1)
VERSION_PATTERN = re.compile(
    rf"<strong>{re.escape(PUBLIC_STABLE_VERSION)}</strong>"
)


class LocalizedReadmeTests(unittest.TestCase):
    def test_all_localized_readmes_follow_compact_current_structure(self) -> None:
        for path in (ROOT / "README.md", *(ROOT / "docs" / name for name in FILES)):
            text = path.read_text(encoding="utf-8")
            self.assertRegex(text, VERSION_PATTERN, path.name)
            for url in ("test-your-inverter.html", "entities.html", "contributors.html",
                        "/blob/main/LICENSE", "redirect/hacs_repository/"):
                self.assertEqual(text.count(url), 1, (path.name, url))
            self.assertIn("Jean-Philippe TESTART", text)
            self.assertLess(text.index("| 1511"), text.index("test-your-inverter.html"))

    def test_confirmed_and_diagnostic_models_by_protocol(self) -> None:
        expected = {
            "1511": (None, "—"),
            "02B0": ("Sunology PLAY2, TSOL-MS300, TSOL-MS800, TSOL-MS2000, TSOL-MX450",
                     "Sunology GO¹, TSOL-MS800 Balcony"),
            "1097": ("Sunology PLAY2 (GEN4), TSOL-MX3000D, TSOL-MX500", "—"),
        }
        for path in (ROOT / "README.md", *(ROOT / "docs" / name for name in FILES)):
            lines = path.read_text(encoding="utf-8").splitlines()
            for protocol, models in expected.items():
                rows = [line for line in lines if line.startswith(f"| {protocol} ·")]
                self.assertEqual(len(rows), 1, (path.name, protocol))
                cells = tuple(item.strip() for item in rows[0].split("|")[2:4])
                if models[0] is None:  # TITAN: localized "exact model to be confirmed"
                    self.assertTrue(cells[0].startswith("TITAN"), (path.name, cells))
                    self.assertEqual(cells[1], models[1], (path.name, protocol))
                else:
                    self.assertEqual(cells, models, (path.name, protocol))

    def test_unverified_models_tuya_and_logger_warning_in_every_language(self) -> None:
        for path in (ROOT / "README.md", *(ROOT / "docs" / name for name in FILES)):
            text = path.read_text(encoding="utf-8")
            for token in ("TSOL-MS600", "TSOL-MS400", "Tuya", "8899"):
                self.assertGreaterEqual(text.count(token), 1, (path.name, token))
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
