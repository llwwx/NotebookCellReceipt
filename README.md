# NotebookCellReceipt

> Export explicitly selected notebook code cells with source and stable provenance.

![Actual verification receipt](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Tests](tests/) · [License](LICENSE)

## Install

Python 3.11+.

```sh
python -m pip install .
```

## Use

Run `notebookcellreceipt analysis.ipynb --cell-id preprocess --cell-id evaluate --out exported`. Creates a Python text file per selected code cell and manifest.json with notebook SHA256, cell ID, original ordinal, execution count, text hash. Does not execute code or include outputs.

## Scope and limits

Only valid nbformat v4 notebooks with explicit unique cell IDs; outputs not copied. Notebook execution_count is metadata, not proof of execution chronology. Output directory must be new; no overwrites.

## Verification

```sh
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```



License: 0BSD.

See [actual local integration receipt](examples/integration-receipt.json).
