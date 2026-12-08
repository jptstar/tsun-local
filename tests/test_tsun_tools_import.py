from __future__ import annotations

import importlib
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT))


class ToolsImportTests(unittest.TestCase):
    def test_every_tools_script_imports(self) -> None:
        for path in sorted(TOOLS.glob("*.py")):
            with self.subTest(script=path.name):
                importlib.import_module(path.stem)


if __name__ == "__main__":
    unittest.main()
