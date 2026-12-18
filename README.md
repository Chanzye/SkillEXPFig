# SkillEXPFig

**科研实验绘图 · Scientific figures from experimental data**

用 `$paper-method-figures` 从实验数据绘制论文插图。按实际栏宽排版，检查文字与标记碰撞，并把绘图结果逐项对回源数据。支持 PDF、可编辑 SVG 和高分辨率 PNG。

[使用指南](SKILL.md) · [数据核验](references/contracts.md#data-verification) · [防冲突](references/editorial-style.md#collision-checks) · [English](#english)

## 示例

下图是构图示范，数值仅用于演示。更多示范见[样图库](references/sheets/)。

| 成本与质量 · Cost and quality | 不确定性 · Uncertainty |
| --- | --- |
| ![预算前沿与双轨比较](references/sheets/primitives_frontier_dual.png) | ![置信区间与分布](references/sheets/primitives_uncertainty.png) |

## 安装

仓库根目录就是 Skill。以下命令适用于新的用户级安装。已有同名目录时，先保留原有版本并改用其他路径试用。

```bash
git clone https://github.com/Chanzye/SkillEXPFig.git "$HOME/.codex/skills/paper-method-figures"
cd "$HOME/.codex/skills/paper-method-figures"
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/figctl.py --help
```

在 Linux 和 Python 3.13 环境下测试。PDF 字体审查还需要系统提供 `pdffonts`。从装有上述依赖的环境运行绘图脚本。

## 使用

在新会话中提供原始数据、列含义和目标栏宽。例如

> 用 $paper-method-figures 读取实验 CSV，比较每个方法的平均时延与任务质量。按 85 mm 单栏设计，保留所有可比观测。给我 PDF、SVG、PNG、独立图注、绘图源码和核验报告。

正式交付需要核对所有定量图层。程序能发现已登记字段与图中数据的差异，原始数据的转录、统计口径和图注仍需独立复核。只做版面预览时可用 `--visual-only`。

## English

SkillEXPFig packages the `paper-method-figures` skill for research plots. It includes Matplotlib drawing primitives, composition examples, palette selection, print-size collision checks, and source-to-mark verification. The example sheets above use illustrative data.

Use the installation commands above to clone the repository directly into a new skill directory. The tested environment uses Python 3.13 on Linux. Install Poppler's `pdffonts` for PDF font inspection. Supply a dataset, its units, the comparison scope, and the paper's actual column width.

> Use $paper-method-figures to plot task quality against latency from my CSV at 85 mm. Keep all comparable observations. Export PDF, SVG, PNG, the drawing script, a separate caption and verification reports.

Read the [evidence contract](references/contracts.md#data-verification) before final export. Verification covers declared measurements. Independently check source transcription, label accuracy and the statistical analysis. Draft layout checks alone do not certify a figure.

## Tests

```bash
MPLBACKEND=Agg python tests/run_tests.py
MPLBACKEND=Agg python tests/test_safety.py
```

[Third-party notices](THIRD_PARTY_NOTICES.txt) · [Matplotlib attribution](references/licenses/matplotlib-copyright.txt)
