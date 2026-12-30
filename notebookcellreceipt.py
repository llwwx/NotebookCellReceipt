import argparse
import hashlib
import json
import re
from pathlib import Path

import nbformat


def digest(x):
    return hashlib.sha256(x).hexdigest()


def _notebook(path):
    with path.open("rb") as source:
        raw = source.read(20_000_001)
    if len(raw) > 20_000_000:
        raise ValueError("notebook size")
    document = _read_json(raw.decode("utf8"))
    if (
        not isinstance(document, dict)
        or type(document.get("nbformat")) is not int
        or document["nbformat"] != 4
        or not isinstance(document.get("cells"), list)
        or any(
            not isinstance(c, dict) or not isinstance(c.get("id"), str) or not c["id"]
            for c in document["cells"]
        )
    ):
        raise ValueError("explicit v4 IDs required")
    seen = [c["id"] for c in document["cells"]]
    if len(set(seen)) != len(seen):
        raise ValueError("duplicate IDs")
    nb = nbformat.reads(raw.decode("utf8"), as_version=4)
    nbformat.validate(nb)
    return digest(raw), nb


def export(path, ids, out):
    path = Path(path)
    out = Path(out)
    if (
        not isinstance(ids, (tuple, list))
        or not ids
        or not all(isinstance(cell_id, str) and cell_id for cell_id in ids)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("unique requested IDs")
    notebook_digest, nb = _notebook(path)
    requested = set(ids)
    selected = []
    for i, c in enumerate(nb.cells):
        if c.id in requested:
            if c.cell_type != "code":
                raise ValueError("not a code cell: " + c.id)
            selected.append((i, c))
    if len(selected) != len(ids):
        raise ValueError("unknown cell ID")
    out.mkdir(parents=True, exist_ok=False)
    records = []
    for i, c in selected:
        name = f"cell-{i:04d}.py"
        data = c.source.encode("utf8")
        (out / name).write_bytes(data)
        records.append(
            {
                "id": c.id,
                "ordinal": i,
                "execution_count": c.execution_count,
                "path": name,
                "sha256": digest(data),
            }
        )
    receipt = {"version": 1, "notebook_sha256": notebook_digest, "cells": records}
    (out / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
    return receipt


def _is_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def _manifest(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular manifest required")
    with path.open("rb") as source:
        raw = source.read(64_000_001)
    if len(raw) > 64_000_000:
        raise ValueError("manifest too large")
    receipt = _read_json(raw.decode("utf8"))
    if (
        not isinstance(receipt, dict)
        or type(receipt.get("version")) is not int
        or receipt["version"] != 1
        or not _is_digest(receipt.get("notebook_sha256"))
        or not isinstance(receipt.get("cells"), list)
        or not receipt["cells"]
    ):
        raise ValueError("invalid version 1 manifest")
    seen = set()
    last = -1
    for row in receipt["cells"]:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or not row["id"]
            or row["id"] in seen
            or type(row.get("ordinal")) is not int
            or row["ordinal"] <= last
            or row.get("path") != f"cell-{row['ordinal']:04d}.py"
            or not _is_digest(row.get("sha256"))
            or "execution_count" not in row
            or (row["execution_count"] is not None and type(row["execution_count"]) is not int)
        ):
            raise ValueError("invalid cell record or order")
        last = row["ordinal"]
        seen.add(row["id"])
    return receipt


def verify(path, directory):
    """Compare recorded cells to notebook and exported bytes without executing code."""
    folder = Path(directory)
    receipt = _manifest(folder / "manifest.json")
    notebook_digest, nb = _notebook(Path(path))
    changed = notebook_digest != receipt["notebook_sha256"]
    current = {cell.id: (i, cell) for i, cell in enumerate(nb.cells)}
    issues = []
    for row in receipt["cells"]:
        cell_id = row["id"]
        reasons = []
        if cell_id not in current:
            reasons.append("cell_missing")
        else:
            i, cell = current[cell_id]
            if i != row["ordinal"]:
                reasons.append("cell_moved")
            if cell.cell_type != "code":
                reasons.append("not_code")
            else:
                if digest(cell.source.encode("utf8")) != row["sha256"]:
                    reasons.append("source_changed")
                if cell.execution_count != row["execution_count"]:
                    reasons.append("execution_count_changed")
        script = folder / row["path"]
        if script.is_symlink() or not script.is_file():
            reasons.append("export_unavailable")
        elif script.stat().st_size > 20_000_000:
            reasons.append("export_changed")
        else:
            with script.open("rb") as source:
                if digest(source.read(20_000_001)) != row["sha256"]:
                    reasons.append("export_changed")
        if reasons:
            issues.append({"id": cell_id, "reasons": reasons})
    return {
        "pass": not changed and not issues,
        "notebook_changed": changed,
        "checked": len(receipt["cells"]),
        "issues": issues,
    }


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _finite_number(token):
    import math

    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite JSON number")
    return value


def _read_json(text):
    import json

    return json.loads(
        text,
        object_pairs_hook=_unique_object,
        parse_constant=_finite_number,
        parse_float=_finite_number,
    )


def main(argv=None):
    a = argparse.ArgumentParser(
        description="Export explicitly selected notebook code cells with source and stable provenance."
    )
    a.add_argument("--version", action="version", version="notebookcellreceipt 0.1.0")
    a.add_argument("notebook", type=Path)
    mode = a.add_mutually_exclusive_group(required=True)
    mode.add_argument("--cell-id", action="append")
    mode.add_argument(
        "--verify",
        type=Path,
        metavar="DIR",
        help="Check a prior export against the source notebook and scripts, without writing",
    )
    a.add_argument("--out", type=Path)
    output = a.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Print full JSON (default)")
    output.add_argument("--summary", action="store_true", help="Print only a one-line summary")
    ns = a.parse_args(argv)
    try:
        if ns.verify is not None:
            if ns.out is not None:
                a.error("--verify cannot be combined with --out")
            report = verify(ns.notebook, ns.verify)
            if ns.summary:
                verdict = "PASS" if report["pass"] else "REVIEW"
                print(
                    f"{verdict}  cells={report['checked']}  notebook_changed={report['notebook_changed']}  issues={len(report['issues'])}"
                )
            else:
                print(json.dumps(report, indent=2))
            return int(not report["pass"])
        if ns.out is None:
            a.error("--out is required when exporting")
        receipt = export(ns.notebook, ns.cell_id, ns.out)
        if ns.summary:
            print("exported code cells", len(receipt["cells"]))
        else:
            print(json.dumps(receipt, indent=2))
        return 0
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        AttributeError,
        RecursionError,
        nbformat.ValidationError,
    ) as e:
        print("input error:", e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
