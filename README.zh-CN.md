<h1 align="center">NotebookCellReceipt</h1>

<p align="center"><strong>按 ID 导出单元，无需运行笔记本就可以复核源码。</strong></p>

<p align="center"><img src="assets/banner.zh-CN.svg" alt="demo 单元里的两行代码导出为 cell-0000.py。" width="960"></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.11+ · 运行依赖 1 · 版本 0.1.0 · Ruff 0.17.8 · 许可 0BSD" width="531"></p>

**一分钟复核，需安装 `nbformat`** · 从[示例笔记本](examples/demo.ipynb)导出 `demo` 单元，再用第二条命令对照清单和当前笔记本复核脚本。

```bash
python notebookcellreceipt.py examples/demo.ipynb --cell-id demo --out handoff --summary
python notebookcellreceipt.py examples/demo.ipynb --verify handoff --summary
```

```text
exported code cells 1
PASS  cells=1  notebook_changed=False  issues=0
```

验证为只读操作，不执行单元。请保留可信来源的清单。即使导出的源码相同，笔记本其他部分发生变化也会使核验失败。

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

## 为什么使用 NotebookCellReceipt

示例笔记本有一个 ID 为 `demo` 的代码单元。导出后得到 `cell-0000.py` 和一份清单，记录源码字节与原笔记本、单元 ID、执行次数的对应关系。

- 插入单元后，按位置导出的脚本取错了代码。
- 笔记本输出含隐私信息，不适合随代码一起交付。
- 单独复制的代码片段无法追溯到原笔记本。

![原始位置为 0，执行次数为 1。笔记本和脚本分别记录摘要。](assets/concept.zh-CN.svg)

## 快速开始

在仓库根目录运行，使用 Python 3.11+ · `nbformat>=5.10,<6`。

图中的第二个示例请求一个不存在的单元，预期退出码为 `2`，不会创建输出目录。

```bash
python -m pip install .
notebookcellreceipt examples/demo.ipynb --cell-id demo --out exported --summary
```

![交付脚本核验通过，找不到指定单元时返回 2。](assets/demo.zh-CN.svg)

原始示例见[集成记录](examples/integration-receipt.json)。

## 集成方式

先验证 v4 笔记本，再创建输出目录。按文档顺序选取指定 ID，使用 UTF-8 编码源码。清单同时记录原始笔记本字节和每个导出文件的 SHA-256，全程不执行代码。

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

可通过 `--cell-id preprocess --cell-id evaluate` 选择多个单元。从源码运行请用 `python notebookcellreceipt.py examples/demo.ipynb --cell-id demo --out preview`。

安装完成后，可在工作流中加入这一步。

```yaml
- name: Export the selected source
  run: python -m notebookcellreceipt examples/demo.ipynb --cell-id demo --out source
```

### 判断哪里发生了变化

从 `notebookcellreceipt` 导入并调用 `verify("examples/demo.ipynb", "handoff")`。笔记本摘要覆盖原始字节，包括输出、元数据和格式。任何变化都会标记 `notebook_changed`。`issues` 按记录的 ID 分组，区分单元移动、源码更改、执行计数变化、单元缺失或变为非代码单元，以及脚本缺失或被改动。

仅核验清单内的脚本。文件名必须符合原序号，重复 ID 或乱序记录会被拒绝。工具无法证明作者身份或判断未列出的文件是否属于交付内容。

## 输入与输出

| 字段 | 约束与含义 |
|---|---|
| `notebook` | UTF-8 的 nbformat v4 文件，最多 20,000,000 字节。每个单元都须有明确且唯一的 ID。 |
| `ids` | 一个或多个不同的代码单元 ID。不存在或非代码单元会使导出失败。 |
| `out` | 使用新目录，文件名中的序号来自原笔记本，从零开始。 |
| `manifest.json` | 包含笔记本摘要和每个单元的 `id`、`ordinal`、`execution_count`、`path` 与 `sha256`。 |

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

## 命令行参考

| 参数 | 作用 |
|---|---|
| `notebook` | 源笔记本路径。 |
| `--cell-id ID` | 导出时每个目标单元指定一次。 |
| `--verify DIR` | 复核已有导出目录，省略 `--cell-id` 和 `--out`。 |
| `--out DIR` | 目标目录不得已存在。 |
| `--summary` | 输出简要计数。 |
| `--json` | 打印清单或核验报告，默认为该格式。 |
| `--version` | 显示版本号。 |
| `-h, --help` | 查看参数和用法。 |

| 退出码 | 含义 |
|---|---|
| `0` | 导出成功或复核通过。 |
| `1` | 笔记本或清单内的交付文件发生变化。 |
| `2` | 笔记本、选择或输出目录无效。 |

## 适用范围与限制

请检查源码中的敏感字面量、魔法命令以及对前序单元的依赖。`.py` 后缀不保证脚本能独立运行。执行次数是笔记本记录的元数据，无法证明真实执行顺序。

## 开发与验证

请在独立环境中运行，并确保 `dist/` 为空。[CI](.github/workflows/ci.yml) 覆盖 Linux、Windows 和 macOS 上的 Python 3.11、3.12。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

上面的 wheel 通配符适用于 Bash。在 PowerShell 中请填写生成的 wheel 文件完整路径。

[贡献说明](CONTRIBUTING.md) · [变更记录](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/NotebookCellReceipt/actions/workflows/ci.yml)

## 许可证

[0BSD](LICENSE)
