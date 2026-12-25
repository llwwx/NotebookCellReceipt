"""End-to-end CLI checks and edge cases for notebookcellreceipt."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import nbformat

from notebookcellreceipt import export, main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def cli(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(ROOT / "notebookcellreceipt.py"), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


class TestCLI(unittest.TestCase):
    def test_version_and_module_entry(self):
        direct = cli("--version")
        module = subprocess.run(
            [sys.executable, "-m", "notebookcellreceipt", "--version"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf8",
            timeout=60,
        )
        for result in (direct, module):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "notebookcellreceipt 0.1.0")

    def test_usage_error(self):
        result = cli("--invalid-option")
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", result.stderr.lower())

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_golden_receipt(self):
        dest = self.root / "output"
        expected = json.loads((EXAMPLES / "integration-receipt.json").read_text(encoding="utf8"))[
            "details"
        ]
        args = [str(EXAMPLES / "demo.ipynb"), "--cell-id", "demo", "--out", str(dest)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(args + ["--json"]), 0)
        self.assertEqual(json.loads(out.getvalue()), expected)
        self.assertEqual(json.loads((dest / "manifest.json").read_text(encoding="utf8")), expected)
        self.assertEqual((dest / "cell-0000.py").read_bytes(), b"x = 1 + 2\nprint(x)")

    def test_output_follows_notebook_order(self):
        notebook = nbformat.v4.new_notebook(
            cells=[
                nbformat.v4.new_code_cell("raise RuntimeError('never execute')", id="first"),
                nbformat.v4.new_markdown_cell("ignored", id="note"),
                nbformat.v4.new_code_cell("print('树')", id="last"),
            ]
        )
        source = self.root / "source.ipynb"
        nbformat.write(notebook, source)
        r = export(source, ["last", "first"], self.root / "out")
        self.assertEqual([x["ordinal"] for x in r["cells"]], [0, 2])
        self.assertEqual([x["id"] for x in r["cells"]], ["first", "last"])
        self.assertEqual((self.root / "out/cell-0002.py").read_text(encoding="utf8"), "print('树')")
        args = [
            str(source),
            "--cell-id",
            "last",
            "--cell-id",
            "first",
            "--out",
            str(self.root / "other"),
        ]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([*args, "--summary"]), 0)
        self.assertEqual(out.getvalue().strip(), "exported code cells 2")

    def test_unknown_or_duplicate_requests_leave_no_directory(self):
        for ids in ([], ["missing"], ["demo", "demo"], [None], ["demo", "missing"]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                export(EXAMPLES / "demo.ipynb", ids, self.root / "out")
        self.assertFalse((self.root / "out").exists())

    def test_reject_invalid_shape_and_raw_json(self):
        p = self.root / "source"
        bad = [
            "{",
            "[]",
            '{"nbformat":4,"nbformat":4}',
            '{"nbformat":4,"cells":[null]}',
            '{"nbformat":4,"cells":[{}]}',
            '{"nbformat":4,"cells":[{"id":"a"},{"id":"a"}]}',
            "NaN",
            "-Infinity",
            "1e999",
        ]
        for data in bad:
            p.write_text(data, encoding="utf8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    main([str(p), "--cell-id", "a", "--out", str(self.root / "bad")]), 2
                )
        with p.open("wb") as f:
            f.truncate(20_000_001)
        with self.assertRaisesRegex(ValueError, "size"):
            export(p, ["a"], self.root / "bad")
        self.assertFalse((self.root / "bad").exists())
