from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.state import StateStore


class StatePersistenceTests(unittest.TestCase):
    def test_state_save_retries_transient_windows_permission_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = StateStore(root, "retry-test")
            real_replace = os.replace
            attempts = 0

            def flaky_replace(source: Path, destination: Path) -> None:
                nonlocal attempts
                attempts += 1
                if attempts <= 2:
                    raise PermissionError("simulated sharing violation")
                real_replace(source, destination)

            with patch("northstar.state.os.replace", side_effect=flaky_replace):
                store.create({"company": "Aurora Semiconductor"})

            self.assertGreaterEqual(attempts, 3)
            self.assertTrue(store.state_path.is_file())
            self.assertFalse(store.state_path.with_suffix(".json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
