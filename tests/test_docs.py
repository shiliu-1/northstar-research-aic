from __future__ import annotations

import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class MarkdownDiagramTests(unittest.TestCase):
    def test_local_markdown_images_exist_and_have_mermaid_fallback(self) -> None:
        documents = [ROOT / "docs/architecture.md", ROOT / "docs/agent-team-design.md"]
        for document in documents:
            text = document.read_text(encoding="utf-8")
            references = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text)
            self.assertTrue(references, f"No diagram reference in {document}")
            self.assertIn("```mermaid", text)
            for reference in references:
                image = document.parent / reference
                self.assertTrue(image.is_file(), f"Missing diagram: {image}")
                self.assertEqual(image.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main()
