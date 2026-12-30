import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from notebookcellreceipt import export, main, verify


class Verify(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "out"
        self.nb = Path(tmp.name) / "nb"
        source = Path(__file__).resolve().parents[1] / "examples/demo.ipynb"
        self.nb.write_bytes(source.read_bytes())
        self.doc = json.loads(self.nb.read_bytes())
        self.original = export(self.nb, ["demo"], self.dir)
        self.script = self.dir / "cell-0000.py"
        self.manifest = self.dir / "manifest.json"

    def update(self):
        self.nb.write_text(json.dumps(self.doc), encoding="utf8")

    def test_no_writes_and_metadata_only_drift(self):
        before = self.manifest.read_bytes()
        self.assertTrue(verify(self.nb, self.dir)["pass"])
        self.doc["metadata"]["comment"] = "unrelated"
        self.update()
        report = verify(self.nb, self.dir)
        self.assertFalse(report["pass"])
        self.assertTrue(report["notebook_changed"])
        self.assertEqual(report["issues"], [])
        self.assertEqual(self.manifest.read_bytes(), before)

    def test_moved_cell_changed_source_and_execution(self):
        self.doc["cells"][0].update(source="raise Exception()", execution_count=None)
        self.doc["cells"].insert(
            0, dict(cell_type="markdown", id="intro", metadata={}, source="Intro")
        )
        self.update()
        self.assertEqual(
            verify(self.nb, self.dir)["issues"],
            [dict(id="demo", reasons=["cell_moved", "source_changed", "execution_count_changed"])],
        )

    def test_export_corruption_and_cli(self):
        self.script.write_bytes(b"modified")
        with redirect_stdout(io.StringIO()) as text:
            self.assertEqual(main([str(self.nb), "--verify", str(self.dir)]), 1)
        r = json.loads(text.getvalue())
        self.assertFalse(r["notebook_changed"])
        self.assertEqual(r["issues"][0]["reasons"], ["export_changed"])

    def test_missing_script_and_deleted_cell(self):
        self.script.unlink()
        self.doc["cells"] = []
        self.update()
        self.assertEqual(
            verify(self.nb, self.dir)["issues"][0]["reasons"],
            ["cell_missing", "export_unavailable"],
        )

    def test_markdown_replacement(self):
        self.doc["cells"] = [dict(cell_type="markdown", id="demo", metadata={}, source="note")]
        self.update()
        self.assertEqual(verify(self.nb, self.dir)["issues"][0]["reasons"], ["not_code"])

    def test_malformed_receipt_cannot_select_another_path(self):
        row = self.original["cells"][0]
        for patch in (
            dict(path="../nb"),
            dict(ordinal=True),
            dict(execution_count=False),
            dict(sha256="X" * 64),
        ):
            self.manifest.write_text(
                json.dumps(dict(self.original, cells=[{**row, **patch}])), encoding="utf8"
            )
            with self.assertRaises(ValueError):
                verify(self.nb, self.dir)
        for patch in (dict(version=True), dict(cells=[]), dict(cells=[row, row])):
            self.manifest.write_text(json.dumps({**self.original, **patch}), encoding="utf8")
            with self.assertRaises(ValueError):
                verify(self.nb, self.dir)
