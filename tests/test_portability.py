from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class PortabilityTests(unittest.TestCase):
    def test_runtime_has_no_personal_directory_dependency(self) -> None:
        roots = [
            ROOT / "src",
            ROOT / "frontend",
            ROOT / "prompts",
            ROOT / "skills",
        ]
        files = [ROOT / ".env.example"]
        for directory in roots:
            files.extend(
                path
                for path in directory.rglob("*")
                if path.is_file()
                and "__pycache__" not in path.parts
                and path.suffix.lower() != ".pyc"
            )

        forbidden = (
            ".codex/auth.json",
            "CODEX_AUTH_PATH",
            "C:\\Users\\",
            "C:/Users/",
            "Path.home(",
        )
        for path in files:
            text = path.read_text(encoding="utf-8", errors="ignore")
            for marker in forbidden:
                self.assertNotIn(
                    marker,
                    text,
                    f"Non-portable personal path marker {marker!r} in {path}",
                )


if __name__ == "__main__":
    unittest.main()
