import hashlib
import tempfile
import unittest
from pathlib import Path

import nbformat

from notebookcellreceipt import export


class TestNotebook(unittest.TestCase):
    def test_actual_nbformat(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            nb = nbformat.v4.new_notebook(
                cells=[
                    nbformat.v4.new_markdown_cell("Note", id="note"),
                    nbformat.v4.new_code_cell(
                        "print(1)",
                        id="run",
                        execution_count=3,
                        outputs=[
                            nbformat.v4.new_output("stream", name="stdout", text="PRIVATE OUTPUT")
                        ],
                    ),
                ]
            )
            nbformat.write(nb, p / "demo.ipynb")
            r = export(p / "demo.ipynb", ["run"], p / "out")
            content = (p / "out/cell-0001.py").read_bytes()
            self.assertEqual(content, b"print(1)")
            self.assertEqual(r["cells"][0]["sha256"], hashlib.sha256(content).hexdigest())
            self.assertEqual(r["cells"][0]["execution_count"], 3)
            self.assertNotIn("PRIVATE OUTPUT", (p / "out/manifest.json").read_text())
            with self.assertRaises(FileExistsError):
                export(p / "demo.ipynb", ["run"], p / "out")
            with self.assertRaises(ValueError):
                export(p / "demo.ipynb", ["note"], p / "bad")
            self.assertFalse((p / "bad").exists())
