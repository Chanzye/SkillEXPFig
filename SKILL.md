---
name: paper-method-figures
description: Design original, editorial-grade scientific plots from experimental data and editable research diagrams from mechanisms. Use for data-driven bespoke composition, frameless publication styling, visual review, redesign, or reproducible vector export.
---

# Scientific Charts & Paper Figures (v9.3 Full 72-Chart × 16-Layout · 32-Primitive · One-Shot Delivery Pipeline)

**Build authentic, airy top-conference (*Nature / DeepMind / NeurIPS / ICLR / CVPR / KDD / OSDI / ACL*) research figures — never PPT slides, corporate KPI infographics, default Matplotlib boxes, or repetitive cookie-cutter portfolios.** First expose the paper's true scientific geometry from the full **32 first-class data primitives + 72-chart recipe catalog + 16 multi-panel composition layouts + `compose_panels` EditorialCanvas** with **35–45% clean breathing whitespace** on strict **`1:1` or `2:1` aspect ratios**; then refine with unified publication typography (`STIXGeneral` serif + STIX mathtext), fine scientific axes, borderless silky glass fills, autonomous tonal-luxe 10–12 color cards + opposite-hue luminous aurora substrates, and hard print-size + 17-check anti-crowding verification.

## Route the Request
- **Data → experimental chart:** Deterministic Python code only (never image-generation models). Use `scripts/figctl.py` (unified CLI) and `scripts/figkit/` (modular Python package) to deliver Type-42 `.pdf`, editable live-text `.svg`, `600 DPI` `.png`, code, data, separate EN+ZH captions, and verification receipts.
- **Mechanism → diagram:** Editable PPTX/SVG primitives only; see [contracts.md](references/contracts.md#mechanism-diagrams).
- **Review / surgical edit:** Respect the requested scope; never modify frozen papers or approved geometry outside the requested change.

**核心原则一 — 全面解放 32 原语 × 72 图型 × 16 布局（严禁千篇一律套“四大金刚”）：**
在 **v9.1** 中，`SkillEXPFig` 已彻底清除了旧版保守偏置，全面打通 **32 个一等可调数据原语 + `assets/chart_library.json`（72 种完整科研图型）+ `assets/layout_library.json`（16 种多面板组合布局）+ `figkit.compose_panels()` 自由拼装画布 + `figkit.kernels` 精确统计核**：
- **优先挖掘逐样本与多切片真实分布数据：** 只要工作目录或伴随的 `experiments/` 文件夹中存在逐样本 / 逐题 / 逐种子 `.json` / `.jsonl` / `.csv` 原始结果，**或者**论文表格本身包含跨 `>= 8` 个数据集/切片/任务/种子的多点分布，**务必用真实数据解放最独特的统计图型**（零造假）：
  - **小提琴图 / 左右对半小提琴 / 箱线+蜂群图 / Letter-Value Boxen** → **`draw_violin_box`**（`variant="violin" | "split_violin" | "box_swarm" | "boxen"`）！
  - **二维密度等高线 + 上/右边缘分布** → **`draw_joint_contour`**！
  - **多模型共同失败 / 拒答 / 集合交集矩阵** → **`draw_upset`**！
  - **多切片 / 生物 / 消融效应量 vs. 显著性火山图** → **`draw_volcano`**！
  - **层间/阶段密度演化山脊图 / 雨云图 / 配对估计图** → **`draw_ridgeline`**、**`draw_distribution_stack`**、**`draw_paired_estimation`**！
  - **三变量二维气泡矩阵 / 平行坐标轮廓 / 面积树图** → **`draw_bubble_matrix`**、**`draw_parallel_profile`**、**`draw_treemap`**！
- **其余科研关系各归其位：**
  - **连续曲线 / Scaling Law / Logit-Lens / 超参扫描** → **`draw_curve_grid`**；**PR(+等F1) / ROC / 校准+直方图 / ECDF** → **`draw_diagnostic_curves`**！
  - **二维热力图 + 边际均值** → **`draw_annotated_heatmap`**；**多数据集分面小倍图 / 双系列雷达** → **`draw_small_multiples`** / **`draw_radar_profile`**！
  - **置信区间 / 配对显著性对照（严禁把每篇 CI 表都一律画成“TIE 战机”式 `forest_ci`！）**：按真实数据结构主动分流：
    - 有逐样本/逐切片前后成对分数 → **`draw_paired_estimation`**（Gardner-Altman 蜂群连线 + Bootstrap Δ 核密度）或 **`draw_editorial_slope`** / **`draw_shift_span`**（`○──▶●` 哑铃跨度，同时暴露绝对水平与增幅）！
    - 有 `>= 8` 个切片/数据集的效应量与 p 值 → **`draw_volcano`**（效应量 vs `-log10(p)` 火山图）或 **`draw_bubble_matrix`**（气泡面积编码显著性、色阶编码 Δ）！
    - 正负消融/归因对照 → **`draw_tornado_delta`**（零轴发散玻璃条 + 无帽细误差线）；完整分布演化 → **`draw_ridgeline`** / **`draw_distribution_stack`**（山脊图 / 雨云图）！
    - **`draw_forest_ci` 仅作小众选项（多篇批跑控制在 ≤ 20% 篇目），且默认使用无竖帽的 `variant="slab"`（双层玻璃胶囊）或 `variant="halfeye"`（半眼密度钟罩）/ `variant="lollipop"`（零锚条），彻底消除 `|---●---|` TIE 战机观感！**
  - **逐步累加/延迟拆解** → **`draw_waterfall`**；**方差/误差/延迟占比环** → **`draw_composition_ring`**；**守恒转移 / 分配弦图** → **`draw_exchange_flow`** / **`draw_bipartite_chord`**；**硬件/系统剖析** → **`draw_system_profile`**（`roofline`/`pipeline`/`flamegraph`）！
  - **论文最独特的复合证据及 72 库其余长尾图型** → 直接用 **`figkit.compose_panels(style, layout=...)`** 自由拼装（零门槛、零流程惩罚！）。

**核心原则二 — 自主色卡选择（10–12 色高定大色卡）与出版级极光衬底：**
内置 **12 套高定同色阶科研与博物 10–12 色大色卡**（`references/sheets/color_cards_extended.png`，含 `glacier_teal`、`dusk_purple_rose`、`smoked_lilac_garden`、`burgundy_indigo_luxe`、`glacier_dusk_horizon`、`burgundy_slate`、`indigo_lilac`、`sage_violet`、`cns_coral_slate`、`cns_vintage_editorial`、`met_hiroshige`、`met_demuth`）以及 **6 套经典高对比零绿三色组**（`references/sheets/color_cards.png`），支持 `--color-card <card.json>` / `--colors` 自定义。必须在 Stage 4 亲自查看色卡图鉴自主选择并通过 `--select <card_id> --reason "..."` 锁定到 `checks/palette.json`；`surface="auto"` 自动配对反向色相、零发灰的清透极光渐变衬底；严格遵守 **1-Hero 主角层级**。

**核心原则三 — 画幅比例硬约束（1:1 & 2:1 Only）与强制标题图注：**
- 所有实验图的物理宽高比（`width : height`）必须严格为 **`1:1`** 或 **`2:1`**，全局默认锁定 **`PaperStyle.academic`**（纯 `STIXGeneral` 衬线 + 原生 `stix` 数学 + `0.72/0.48 pt` 精框 + `1.00–1.55 pt` 细矢量线 + 零旋转 y 轴箭头）。
- 每张图必须同步输出完整短标题 + 学术图注 + 唯一 `\label{fig:...}` + 中英双语审阅稿（`captions/<fig>.{tex,txt,json}`，`figctl.py caption compile` 汇总 `all_captions.tex` 与 `captions_bilingual.md`）。

---

## Five-Stage Pipeline for Experimental Figures

Before coding any chart, read [agent-protocol.md](references/agent-protocol.md), [composition-workflow.md](references/composition-workflow.md), and [editorial-style.md](references/editorial-style.md) (consult [contracts.md](references/contracts.md) for specialized domain statistics). **Zero-prompt-boilerplate default:** even when the user only gives a paper folder (and optional `experiments/` folder), automatically execute this full 5-stage loop — including mining raw per-item logs, enforcing `N/N` unique non-boilerplate archetypes, running the one-shot `figctl.py deliver` gate, visually inspecting all 600 DPI PNGs and `contact_sheet.png`, and self-repairing until zero hazards remain. Run every paper through these five stages using **one CLI (`scripts/figctl.py`)** and **one package (`scripts/figkit`)**:

### Stage 1 — Resolve Real Print Slot, Inventory Evidence & Audit Scope
1. **True slot width & canonical aspect (`1:1` or `2:1`):** Measure exact print insertion width via `figctl.py slot --width <dim> --aspect <1:1|2:1>` (or `--log <tex.log>`).
2. **Inventory ALL quantitative evidence (main text + appendix tables + raw `experiments/` logs):** Catalog every distinct scientific claim type present in the paper — scaling/layer/hyperparameter curves, 2D grids/matrices, paired CIs, step-by-step ablations/waterfalls, error/variance/cost shares, ROC/PR/calibration/ECDF diagnostics, conserved 2×2 or bipartite flows, distributions, systems timelines/rooflines, and cost-accuracy frontiers. **Autonomously decide the exact number of experimental figures `N` warranted by the paper's real evidence** (never pad filler figures to hit an arbitrary quota, and never cram unrelated claims into one overcrowded chart), making sure every figure uses the **most direct visual grammar for its own data structure** (never force every paper into the same 4 primitives!).
3. **Full-table selection audit & source of record:** Run `figkit.selection_audit(...)` against the complete comparable table before filtering baselines; reconcile extracted CSVs directly against manuscript sources.

### Stage 2 — Browse the Full 72-Chart × 16-Layout Catalog & Inspect High-Res Sheets
1. **Browse the full template library anytime:**
   ```bash
   python3 scripts/figctl.py catalog --list-charts [--family <F>] [--query <kw>]
   python3 scripts/figctl.py catalog --list-layouts
   python3 scripts/figctl.py catalog --chart <chart_id>
   ```
2. **Query data-eligible primitives + catalog matches by relation (`--list-relations` prints all 16 relations):**
   ```bash
   python3 scripts/figctl.py pick --paper <P> --fig <F> --relation <R> --n-groups <G> --n-series <S> --slot-width-in <W> [--has-ci --has-paired-flow --has-denominators]
   ```
3. **Open the high-resolution reference sheets** under `references/sheets/` (now 12 sheets + 12 atlas/study sheets):
   - **New v9.1 Studios:** `primitives_distinctive_studio.png` (Violin/Split-Violin/Box+Swarm/Boxen, Joint Contour, UpSet, Volcano, Bubble Matrix, Parallel Profile, Treemap), `primitives_curves_matrix.png`, `primitives_attribution_breakdown.png`, `primitives_atlas_studio.png`
   - **Core Primitives:** `primitives_matrix_ribbon.png`, `primitives_frontier_dual.png`, `primitives_hierarchy.png`, `primitives_change_flow.png`, `primitives_uncertainty.png`
   - **Full Atlas Inspirations:** `atlas-changes.png`, `atlas-distributions.png`, `atlas-performance.png`, `atlas-radial.png`, `atlas-systems.png`
4. **Lock the receipt (accepts ANY of the 32 primitives, ANY of the 72 catalog chart IDs, OR `custom`, plus optional `--layout <16 layouts>`):**
   ```bash
   python3 scripts/figctl.py pick --paper <P> --fig <F> --relation <R> ... \
     --select <primitive_id|catalog_chart_id|custom> [--layout <layout_id>] \
     --inspected-sheets references/sheets/<sheet>.png \
     --reason "<why this exact geometry best reveals the finding>" --out checks/composition_choices.json
   ```

### Stage 3 — Compose via 32 First-Class Primitives, `compose_panels`, & `figkit.kernels` (`draft/` → `refined/` → `figures/`)
Import from `scripts/figkit` (`sys.path.insert(0, "<skill>/scripts")`):
- **Liberated Distinctive Studios (`primitives/distinctive.py`):** `draw_violin_box` (`violin` / `split_violin` / `box_swarm` / `boxen`), `draw_joint_contour` (2D iso-mass KDE contour + top/right marginals), `draw_upset` (UpSet intersection matrix), `draw_parallel_profile` (multi-axis parallel coordinates), `draw_bubble_matrix` (size+color 2D matrix), `draw_volcano` (effect vs. `-log10(p)`), `draw_treemap` (squarified glass treemap).
- **Curves, Matrices & Diagnostics (`primitives/curves.py`):** `draw_curve_grid` (multi-panel curves + uncertainty bands + phase vlines), `draw_annotated_heatmap` (2D tonal-luxe heatmap + WCAG cell numbers + optional marginal means), `draw_diagnostic_curves` (`pr` + iso-F1 / `roc` / `calibration` + counts / `ecdf` / `ccdf` / `performance_profile`), `draw_small_multiples` (`bar` / `lollipop` / `line` faceted grids).
- **Attribution, CIs & Breakdowns (`primitives/attribution.py`):** `draw_waterfall` (cumulative horizontal bridge), `draw_tornado_delta` (diverging positive/negative attribution bars or lollipops), `draw_composition_ring` (1–3 glass donut rings with center KPI or 100% stacked composition bars), `draw_forest_ci` (capless `variant="slab"` / `"halfeye"` / `"lollipop"` horizontal interval plot — use sparingly `<= 20%` across multi-paper batches, never as a reflex default for every CI table).
- **Atlas Studios (`primitives/atlas_ext.py`):** `draw_radar_profile` (concentric polar profile), `draw_paired_estimation` (Gardner-Altman swarmed pre→post + bootstrap Δ KDE), `draw_ridgeline` (overlapping tonal-luxe KDE ridges), `draw_bipartite_chord` (lossless conserved circular chord diagram), `draw_system_profile` (`roofline` / `pipeline` / `flamegraph`).
- **Core Specialized Primitives:** `draw_budget_frontier`, `draw_dual_track`, `draw_nested_zoom`, `draw_marimekko`, `draw_metric_matrix`, `draw_bump_ribbon`, `draw_rank_arcs`, `draw_editorial_slope`, `draw_shift_span`, `draw_exchange_flow`, `draw_radial_intervals`, `draw_distribution_stack`.
- **Bespoke & Long-Tail 72-Chart Composer (`compose_panels`):** For ANY bespoke multi-panel layout from `layout_library.json` (`shared_axes`, `facets`, `marginals`, `overview_detail`, `aligned_tracks`, `mixed_evidence`, `parameter_grid`, etc.) or any remaining chart in `chart_library.json` (UpSet, Treemap, Ternary, Volcano, Contour, Bland-Altman, Survival KM), call `res = compose_panels(style, layout=..., nrows=..., ncols=..., panel_titles=..., legend_entries=...)`, draw directly on `res.axes[...]`, use exact helpers from `figkit.kernels` (`empirical_curve`, `binary_curves`, `calibration_bins`, `kaplan_meier`, `performance_profile`, `ternary_coordinates`, `waterfall_positions`, `roofline_bound`, `gaussian_kde_1d`), and export with `res.export(...)`!

### Stage 4 — Locked Academic Craft, Autonomous Color Cards & One-Shot Export
1. **Autonomous Color Card Selection:** Inspect `references/sheets/color_cards_extended.png`, `color_cards.png`, and `surfaces.png`; lock via `figctl.py palette --paper-id <P> --role hero --series ... --select <card_id> --reason "..." --out checks/palette.json`.
2. **Locked Default = `PaperStyle.academic`:** Always use `PaperStyle.academic(theme=<card_id>, width_in=W, aspect="2:1"|"1:1", surface="auto")` (unified `STIXGeneral` serif + `stix` math + fine `0.72/0.48 pt` frame + `1.00–1.55 pt` curves + paired luminous aurora substrate + zero rotated y-axis `↑`/`↓` arrows + 35–45% whitespace + 1-Hero hierarchy). Only use `PaperStyle.modern(...)` if explicitly requested.
3. **One-Shot Export with `Evidence` + `FigureCaption`:**
   ```python
   cap = FigureCaption(figure=stem, label=f"fig:{stem}", title="...", caption="...", title_zh="...", caption_zh="...")
   rep = res.export(out_dir / stem, dpi=600, evidence=checks, caption=cap)
   ```
   Automatically enforces Type-42 PDF (`0` Type-3 fonts), live-text SVG (`svg.fonttype=none`), 600 DPI PNG, `.distribution.json`, captions, and all **17 `scan_visual_hazards` checks**.

### Stage 5 — One-Shot Delivery Gate (`figctl.py deliver`), Corpus Closure & Visual Self-Repair
```bash
# Single paper: compiles captions + latex_figures_block.tex, runs verify + pdffonts/SVG/diversity gate, builds uniform contact_sheet.png + figure_plan.json + optional zip
python3 scripts/figctl.py deliver --paper-dir <out_dir> --paper-id <P> --paper-title "<Paper>" --width-mm 160 [--zip-out <bundle.zip>]

# Multi-paper batch: cross-paper diversity audit (<=35% share cap) + 16:9 widescreen figure-only quick-preview PDF + unified editable zip
python3 scripts/figctl.py corpus --paper-dirs <dir1> <dir2> ... --quick-preview-pdf <preview.pdf> --zip-out <all_editable.zip>

# Need a ready-to-paste prompt for spawning a subagent (full portfolio or single-figure surgical edit)?
python3 scripts/figctl.py prompt --paper-id <P> --src-dir <tex> --exp-dir <exp> --out-dir <out>
```
After `figctl.py deliver` exits `0`, visually inspect **every 600 DPI PNG and `contact_sheet.png`** (color + grayscale); if any visual defect remains, fix inside `scripts/build_figures.py` and re-run `figctl.py deliver` until clean, then optionally bind SHA-256 visual reviews via `figctl.py review init` → `figctl.py review verify`.
