"""Run a smoke check against the installed distribution from a clean directory."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
COMMAND = shutil.which("notebookcellreceipt")
if not COMMAND:
    raise SystemExit("Install this project's wheel before running the smoke check.")


def run(root, argv, expected=0):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        argv, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    if result.returncode != expected:
        raise SystemExit(
            f"{argv[0]} returned {result.returncode}: {result.stderr or result.stdout}"
        )
    return result.stdout


def check(root):
    run(root, [COMMAND, "--version"])
    args = [COMMAND, EXAMPLES / "demo.ipynb", "--cell-id", "demo", "--out", "export"]
    receipt = json.loads(run(root, args))
    reference = json.loads((EXAMPLES / "integration-receipt.json").read_text(encoding="utf8"))[
        "details"
    ]
    if receipt != reference or receipt != json.loads(
        (root / "export/manifest.json").read_text(encoding="utf8")
    ):
        raise SystemExit("unexpected source hashes or manifest")
    run(root, args, 2)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
    print("Installed CLI matched the recorded notebook receipt and refused an overwrite.")
