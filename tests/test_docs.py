from __future__ import annotations

import base64
import binascii
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class MarkdownDiagramTests(unittest.TestCase):
    def test_markdown_contains_decodable_inline_png_and_mermaid_fallback(self) -> None:
        documents = {
            ROOT / "docs/architecture.md": ROOT / "docs/workflow.png",
            ROOT / "docs/agent-team-design.md": ROOT / "docs/team-workflow-annotated.png",
        }
        for document, image in documents.items():
            text = document.read_text(encoding="utf-8")
            self.assertIn("<!-- DIAGRAM_DATA:START -->", text)
            self.assertIn("<!-- DIAGRAM_DATA:END -->", text)
            match = re.search(
                r'<img src="data:image/png;base64,([A-Za-z0-9+/=]+)"',
                text,
            )
            self.assertIsNotNone(match, f"No embedded PNG data URI in {document}")
            try:
                embedded = base64.b64decode(match.group(1), validate=True)
            except binascii.Error as error:
                self.fail(f"Invalid embedded PNG data in {document}: {error}")
            self.assertEqual(embedded, image.read_bytes())
            self.assertIn("```mermaid", text)

    def test_self_contained_diagram_page_embeds_both_pngs(self) -> None:
        page = (ROOT / "docs/diagrams.html").read_text(encoding="utf-8")
        uris = re.findall(r"data:image/png;base64,([A-Za-z0-9+/=]+)", page)
        self.assertEqual(len(uris), 2)
        expected = [
            (ROOT / "docs/workflow.png").read_bytes(),
            (ROOT / "docs/team-workflow-annotated.png").read_bytes(),
        ]
        self.assertEqual([base64.b64decode(uri) for uri in uris], expected)


if __name__ == "__main__":
    unittest.main()
