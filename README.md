<h1 align="center">NotebookCellReceipt</h1>

<p align="center"><strong>Export a cell by ID, then verify its source without running the notebook.</strong></p>

<p align="center"><img src="assets/banner.svg" alt="The two lines in the demo cell become cell-0000.py." width="960"></p>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/badges.svg" alt="Python 3.11+ · Dependencies 1 · Version 0.1.0 · Ruff 0.17.8 · License 0BSD" width="635"></p>

**One minute with `nbformat` installed** · Export `demo` from [this notebook](examples/demo.ipynb). The second command compares the script with the saved receipt and the current notebook.

```bash
python notebookcellreceipt.py examples/demo.ipynb --cell-id demo --out handoff --summary
python notebookcellreceipt.py examples/demo.ipynb --verify handoff --summary
```

```text
exported code cells 1
PASS  cells=1  notebook_changed=False  issues=0
```

Verification is read-only and never executes a cell. Keep the manifest from a trusted source. A changed notebook can fail even if the exported cell is identical.

[Quick start](#quick-start) · [Integration](#integration) · [Data contract](#data-contract) · [CLI reference](#cli-reference) · [Scope and limits](#scope-and-limits) · [Development and verification](#development-and-verification)

## Why NotebookCellReceipt?

The example notebook has a code cell named `demo`. Export it and you get `cell-0000.py` plus a manifest linking those bytes to the original notebook, cell ID and execution count.

- A cell moves and a position-based export picks the wrong code.
- A notebook contains private outputs that should stay out of a code handoff.
- A copied snippet no longer identifies its source notebook.

![Ordinal 0 and execution count 1 accompany separate digests for the notebook and script.](assets/concept.svg)

## Quick start

From the repository root, use Python 3.11+ · `nbformat>=5.10,<6`.

The second example requests a missing cell. It deliberately exits `2` and creates no export directory.

```bash
python -m pip install .
notebookcellreceipt examples/demo.ipynb --cell-id demo --out exported --summary
```

![The handoff passes verification. A missing cell ID exits 2.](assets/demo.svg)

See the [integration receipt](examples/integration-receipt.json) for the original example.

## Integration

Validate a v4 notebook before creating a destination. Resolve the requested IDs in document order and encode each selected source as UTF-8. The manifest records the SHA-256 of the original notebook bytes and each emitted source file. Code is never executed.

```python
from notebookcellreceipt import export
from pathlib import Path
from tempfile import TemporaryDirectory
import json

with TemporaryDirectory() as tmp:
    receipt = export("examples/demo.ipynb", ["demo"], Path(tmp) / "out")
    fixture = Path("examples/integration-receipt.json")
    assert receipt == json.loads(fixture.read_text(encoding="utf-8"))["details"]
```

To select multiple cells use `--cell-id preprocess --cell-id evaluate`. For direct execution use `python notebookcellreceipt.py examples/demo.ipynb --cell-id demo --out preview`.

After installation, add this step to your workflow.

```yaml
- name: Export the selected source
  run: python -m notebookcellreceipt examples/demo.ipynb --cell-id demo --out source
```

### Interpret drift

Call `verify("examples/demo.ipynb", "handoff")` from `notebookcellreceipt`. The raw notebook hash includes outputs, metadata and formatting. A change anywhere sets `notebook_changed`. The separate `issues` list groups reasons by recorded ID, distinguishing a moved cell, edited source, changed execution count, a missing or non-code cell, and a missing or edited script.

Only recorded scripts are checked. The verifier requires canonical ordinal filenames and rejects duplicate IDs or out-of-order records. It cannot establish authorship or tell whether an unlisted file belongs to the handoff.

## Data contract

| Field | Contract |
|---|---|
| `notebook` | UTF-8 nbformat v4 file, maximum 20,000,000 bytes, explicit unique IDs on every cell. |
| `ids` | One or more distinct code cell IDs. Missing or non-code cells abort the export. |
| `out` | A new directory. Filenames use the original zero-based ordinal. |
| `manifest.json` | Notebook digest and records for `id`, `ordinal`, `execution_count`, `path` and `sha256`. |

```json
{
  "version": 1,
  "notebook_sha256": "e6bef1fa59cacb76ae511abdb87a2c9d52af1610e3a8c605aa8c1d6435c4990f",
  "cells": [
    {
      "id": "demo",
      "ordinal": 0,
      "execution_count": 1,
      "path": "cell-0000.py",
      "sha256": "a3e6b763dbbb80ddb40dcbf00eeb1e6a1add4b90a0c7c2c75ad7387a06f63610"
    }
  ]
}
```

## CLI reference

| Argument | Behavior |
|---|---|
| `notebook` | Source notebook path. |
| `--cell-id ID` | Repeat once per selected cell when exporting. |
| `--verify DIR` | Check a prior export. Omit `--cell-id` and `--out`. |
| `--out DIR` | Destination must be new. |
| `--summary` | Print a short count. |
| `--json` | Print the manifest or verification report. This is the default. |
| `--version` | Show the release version. |
| `-h, --help` | List options and usage. |

| Exit | Meaning |
|---|---|
| `0` | Export or verification succeeded. |
| `1` | Notebook or recorded export changed. |
| `2` | Invalid notebook, selection or destination. |

## Scope and limits

Review the source for private literals, notebook magics and dependencies on earlier cells. A `.py` suffix makes no guarantee that a cell runs independently. Execution counts are recorded metadata and cannot establish the original run order.

## Development and verification

Use a fresh environment and a clean `dist/` directory. [CI](.github/workflows/ci.yml) covers Python 3.11 and 3.12 on Linux, Windows and macOS.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

The wheel wildcard above uses Bash. In PowerShell pass the full path to the built wheel.

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/NotebookCellReceipt/actions/workflows/ci.yml)

## License

[0BSD](LICENSE)
