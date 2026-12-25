import argparse
import hashlib
import json
from pathlib import Path

import nbformat


def digest(x):
    return hashlib.sha256(x).hexdigest()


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
    selected = []
    for i, c in enumerate(nb.cells):
        if c.id in ids:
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
    receipt = {"version": 1, "notebook_sha256": digest(raw), "cells": records}
    (out / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
    return receipt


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
    a.add_argument("--cell-id", action="append", required=True)
    a.add_argument("--out", type=Path, required=True)
    output = a.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Print full JSON (default)")
    output.add_argument("--summary", action="store_true", help="Print only a one-line summary")
    ns = a.parse_args(argv)
    try:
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
