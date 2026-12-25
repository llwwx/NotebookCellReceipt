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
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("unique requested IDs")
    raw = path.read_bytes()
    if len(raw) > 20_000_000:
        raise ValueError("notebook size")
    document = json.loads(raw)
    if document.get("nbformat") != 4 or any(
        not isinstance(c.get("id"), str) for c in document.get("cells", [])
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


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("notebook", type=Path)
    a.add_argument("--cell-id", action="append", required=True)
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    try:
        print(json.dumps(export(ns.notebook, ns.cell_id, ns.out), indent=2))
        return 0
    except (ValueError, OSError, nbformat.ValidationError) as e:
        print("input error:", e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
