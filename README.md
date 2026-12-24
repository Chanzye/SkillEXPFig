# SkillEXPFig

**科研实验绘图 · Scientific figures from experimental data (v9.3 · 32 Primitives × 72 Charts × 16 Layouts · One-Shot Delivery)**

用 `$paper-method-figures` 从实验数据（含原始逐样本/逐种子日志与论文结果表）绘制顶会级论文实验图。**v9.2** 全面打通 **32 个一等数据原语 + `72` 种科研图型模板库（`assets/chart_library.json`）+ `16` 种多面板组合布局（`assets/layout_library.json`）+ `compose_panels` 自由拼装画布 + `13` 个精确统计核（`figkit.kernels`）**，覆盖小提琴/分裂小提琴/箱线蜂群/Boxen、二维 KDE 联合等高线、UpSet 交集矩阵、火山图、气泡矩阵、平行坐标、树图、山脊图、双层配对估计图、守恒双边弦图、无竖帽 `halfeye` / `slab` 置信区间、多面板曲线网格、WCAG 高对比热力图、诊断曲线（PR/ROC/校准/ECDF）、瀑布/龙卷风/占比环与系统 Roofline/Pipeline/Flamegraph，并内置 **跨论文防趋同审计（`audit_corpus_diversity`）**。默认统一锁定 **`academic` 学术衬线（`STIXGeneral` + 同源 `stix` 数学公式 + `0.72/0.48 pt` 细矢量线框）**，按实际栏宽与严格 **1:1 / 2:1** 画幅比例排版，内置 **12 套高定同色阶 10–12 色大色卡 + 6 套经典零绿三色组 + 自定义色卡接口**（`figctl.py colorcard` / `PaperStyle.from_color_card`）与 **6 套反色相清透极光渐变衬底**（`figctl.py surface`），强制配套产出规范的**标题与中英双语/LaTeX 图注**（`figctl.py caption`），检查 17 项文字与标记碰撞，并把绘图结果逐项对回源数据。支持 Type-42 PDF、可编辑 SVG 和 600 DPI PNG。

[使用指南](SKILL.md) · [Agent 作业协议](references/agent-protocol.md) · [构图与72图型工作流](references/composition-workflow.md) · [数据核验](references/contracts.md#data-verification) · [标题与图注](references/contracts.md#titles-and-captions) · [防冲突](references/editorial-style.md#collision-checks) · [English](#english)

## 示例

下图是构图示范，数值仅用于演示。全部 12 组高分辨率图鉴见[样图库](references/sheets/)。

| 独特分布与集合 · Distinctive Studio | 曲线与矩阵 · Curves & Matrix | 无帽区间与归因 · Attribution (v9.2) |
| --- | --- | --- |
| ![小提琴箱线/等高线/UpSet/火山/气泡/平行/树图](references/sheets/primitives_distinctive_studio.png) | ![曲线网格/标注热力图/诊断曲线/小倍图](references/sheets/primitives_curves_matrix.png) | ![无竖帽半眼/胶囊CI/瀑布/龙卷风/占比环](references/sheets/primitives_attribution_breakdown.png) |

| Atlas 进阶图谱 · Atlas Studio | 成本与质量 · Cost & Quality | 10–12 色高定色卡 · Extended Color Cards |
| --- | --- | --- |
| ![雷达/配对估计/山脊/弦图/系统剖析](references/sheets/primitives_atlas_studio.png) | ![预算前沿与双轨比较](references/sheets/primitives_frontier_dual.png) | ![12套高定同阶大色卡](references/sheets/color_cards_extended.png) |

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

### 32 原语 × 72 图型模板库与 16 布局浏览器（Catalog & Anti-Monotony）

```bash
# 浏览全部 72 种科研图型与 16 种多面板组合布局
python scripts/figctl.py catalog --list-charts
python scripts/figctl.py catalog --list-layouts
python scripts/figctl.py catalog --chart violin_box

# 按科学关系检索候选原语（共 16 种关系，自动避免单图型垄断）
python scripts/figctl.py pick --list-relations

# 单篇一键收尾验收（图注编译 + latex_figures_block.tex + 17项/字体/活字SVG/去重门禁 + 等比例 contact_sheet.png + zip）
python scripts/figctl.py deliver --paper-dir ./fig_out --paper-id my_paper --width-mm 160 --zip-out ./my_paper_editable.zip

# 多篇批跑收口（跨论文防趋同审计 + 16:9 宽屏纯图速览 PDF + 全集可编辑压缩包）
python scripts/figctl.py corpus --paper-dirs ./paper1 ./paper2 ... --quick-preview-pdf ./quick_preview.pdf --zip-out ./all_editable.zip

# 需要开子代理时，直接生成标准全篇或单图精修提示词
python scripts/figctl.py prompt --paper-id my_paper --src-dir ./tex --exp-dir ./experiments --out-dir ./fig_out
```

- **彻底告别“千篇一律”与“TIE 战机”误差棒**：`draw_forest_ci` 在 v9.2 中默认移除两端竖向翼帽，改为无竖帽双层玻璃胶囊（`variant="slab"`）、半眼核密度钟罩（`variant="halfeye"`）与零锚玻璃条（`variant="lollipop"`）；并在路由层将 `paired_estimation`、`tornado_delta`、`volcano`、`shift_span`、`ridgeline`、`editorial_slope` 置于 `interval_contrast` 前排，同时通过 `figkit.audit_corpus_diversity(...)` 监控跨论文图型集中度。

### 色卡接口、画幅比例与标题图注（Color Cards, Strict 1:1 / 2:1 & Titles/Captions）

- **画幅比例硬约束：** 所有图的物理宽高比强制为 **`1:1`**（单栏方图 / 密集多行 / 复合双层）或 **`2:1`**（双栏宽图）。可通过 `aspect="1:1"` 或 `aspect="2:1"` 指定，`figctl.py slot`、`hazards` Check 17 与 `figctl.py verify` 统一强制校验。
- **高定大色卡与自定义色卡接口：**
  ```bash
  # 查看内置 12 套高定 10–12 色大色卡（小红书科研配色/CNS/博物）或 6 套经典零绿三色组
  python scripts/figctl.py colorcard --list --extended
  python scripts/figctl.py colorcard --extended --out color_cards_extended.png
  python scripts/figctl.py colorcard --all --out color_cards.png

  # 导出可编辑 JSON 模板并校验自定义色卡
  python scripts/figctl.py colorcard --template my_card.json --card-id lab_triad
  python scripts/figctl.py colorcard --color-card my_card.json --validate

  # 自主选卡或自定义色卡锁定论文配色（记录 --reason，支持 1-Hero 主角层级）
  python scripts/figctl.py palette --paper-id demo --role hero --series Ours Base --hero Ours \
    --select glacier_dusk_horizon --reason "Nordic marine + misty iris zero-green tonal card" --out checks/palette.json
  ```
  Python 中默认直接调用 `PaperStyle.academic(theme="glacier_dusk_horizon", width_in=6.875, aspect="2:1", surface="auto")` 或 `PaperStyle.from_color_card("my_card.json", width_in=6.875, aspect="2:1")`。
- **出版级清透微光渐变衬底（零发灰、零泛黄、零混色）：** 默认采用 `surface="auto"`（纯白外缘无缝融入 LaTeX 页面 + 6 套反色温清透双角/单色渐变：`sky_blush_aurora` / `rose_petal` / `peach_sunrise` / `crystal_sky` / `lilac_aurora` / `champagne_rose`，顶部柔光渐融至纯白 `#FFFFFF` + 无框图圆角渐变底板），亦可切换 `editorial_aurora` / `editorial_blush`、自定义浅色 `#RRGGBB` 或 `white`：
  ```bash
  python scripts/figctl.py surface --list
  python scripts/figctl.py surface --out surfaces.png
  ```
  Python 中可直接调用 `PaperStyle.academic(theme="glacier_teal", surface="rose_petal")` 或 `style.with_surface("crystal_sky")`。
- **标题与图注交付（强制门禁）：** 每张图均需产出短标题（`\textbf{...}`）+ 完整图注 + 唯一 `\label{fig:...}`，可在 `res.export(..., caption=FigureCaption(...))` 一并写出，或通过命令行生成与汇总：
  ```bash
  python scripts/figctl.py caption write --fig fig1_pareto \
    --title "Paired accuracy and model calls" \
    --caption "Markers show pooled paired accuracy across 5,856 test pairs versus total model calls..." \
    --title-zh "成对准确率与模型调用次数" --caption-zh "……" --out-dir captions
  python scripts/figctl.py caption compile --captions-dir captions --paper-title "Paper"
  ```
  汇总输出 `captions/all_captions.tex`（可直接 `\input` 或复制进论文）与 `captions/captions_bilingual.md`（中英对照审阅稿），并在 `figctl.py verify` 与 `checks/proof.html` 中强校验与图文联审。

## English

SkillEXPFig packages the `paper-method-figures` skill (v9.2) for publication-grade research plots. It ships **32 first-class data primitives** (including violin/split-violin/box-swarm/boxen, 2D KDE joint contour, UpSet intersection matrix, volcano, bubble matrix, parallel coordinates, treemap, ridgeline, Gardner-Altman paired estimation, bipartite chord, capless half-eye/slab/lollipop intervals, multi-panel curve grids, WCAG-checked annotated heatmaps, PR/ROC/calibration/ECDF diagnostic curves, waterfalls, tornados, composition rings, and roofline/pipeline/flamegraph system profiles), bridges the full **72-chart × 16-layout** catalog (`figctl.py catalog`, `compose_panels`, `figkit.kernels`), and adds **cross-paper corpus diversity auditing (`audit_corpus_diversity`)** to prevent single-template monotony. It defaults to unified **`academic` serif typography (`STIXGeneral` + native `stix` math) and fine-vector strokes (`0.72/0.48 pt` frames, `1.00–1.55 pt` curves/ribbons)**, enforces strict **1:1** and **2:1** figure aspect ratios, provides 12 curated **tonal-luxe / CNS / museum 10–12 color cards** plus a programmable & CLI **color-card & luminous aurora substrate interface** (`figctl.py colorcard`, `figctl.py surface`, `PaperStyle.from_color_card`), mandates **figure title & LaTeX/bilingual caption generation and verification** (`figctl.py caption`, `FigureCaption`), runs 17 automated print-size visual hazard checks, and verifies every mark against source data. The example sheets above use illustrative data.

Use the installation commands above to clone the repository directly into a new skill directory. The tested environment uses Python 3.13 on Linux. Install Poppler's `pdffonts` for PDF font inspection. Supply a dataset, its units, the comparison scope, and the paper's actual column width.

> Use $paper-method-figures to plot task quality against latency from my CSV at 85 mm. Keep all comparable observations. Export PDF, SVG, PNG, the drawing script, a separate caption and verification reports.

Read the [evidence contract](references/contracts.md#data-verification) before final export. Verification covers declared measurements. Independently check source transcription, label accuracy and the statistical analysis. Draft layout checks alone do not certify a figure.

## Tests

```bash
MPLBACKEND=Agg python tests/run_tests.py
MPLBACKEND=Agg python tests/test_safety.py
```

[Third-party notices](THIRD_PARTY_NOTICES.txt) · [Matplotlib attribution](references/licenses/matplotlib-copyright.txt)
