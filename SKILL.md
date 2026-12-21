---
name: paper-method-figures
description: Design original, editorial-grade scientific plots from experimental data and editable research diagrams from mechanisms. Use for data-driven bespoke composition, frameless publication styling, visual review, redesign, or reproducible vector export.
---

# Scientific Charts & Paper Figures (v8 Zero-Collision Breathable Publication Pipeline)

**Build authentic, airy top-conference (*Nature / DeepMind / NeurIPS / ICLR / CVPR / OSDI / ACL*) research figures — never PPT slides, corporate KPI infographics, default Matplotlib boxes, or crowded dot/label clusters.** First expose the scientific relationship and its strongest counterexample in multi-layer spatial geometry with **35–45% clean breathing whitespace** on strict **`1:1` or `2:1` aspect ratios**; then refine with real publication typography (`FreeSans` Helvetica or `STIXGeneral` serif + STIX mathtext), crisp scientific axes, borderless silky glass fills, zero-green triads or custom validated color cards, and hard print-size + 17-check anti-crowding verification.

## Route the Request
- **Data → experimental chart:** Deterministic Python code only (never image-generation models). Use `scripts/figctl.py` (unified CLI) and `scripts/figkit/` (modular Python package) to deliver Type-42 `.pdf`, editable `.svg`, `600 DPI` `.png`, code, data, separate captions, and verification receipts.
- **Mechanism → diagram:** Editable PPTX/SVG primitives only; see [contracts.md](references/contracts.md#mechanism-diagrams).
- **Review / surgical edit:** Respect the requested scope; never modify frozen papers or approved geometry outside the requested change.

**自主色卡选择（Autonomous 10–12 Tonal-Luxe Color Card Selection）与出版级清透渐变衬底（Luminous Aurora Substrates）：** 内置 **12 套高定同色阶科研与博物 10–12 色大色卡**（`references/sheets/color_cards_extended.png`：含 `burgundy_slate` 勃艮第灰、`indigo_lilac` 靛蓝丁香、`glacier_teal` 冰川蓝绿、`dusk_purple_rose` 暮紫玫瑰、`sage_violet` 鼠尾草紫、`smoked_lilac_garden` 熏紫春庭、`burgundy_indigo_luxe` 勃艮第×靛蓝、`glacier_dusk_horizon` 冰川×暮紫、`cns_coral_slate` 珊瑚海岩、`cns_vintage_editorial` 复古雅致、`met_hiroshige`、`met_demuth`——核心配方为 **丝绒 AA/AAA 深锚（slots 0–2）→ 丝滑同阶过渡（slots 3–7）→ 空气雾面/香槟填充（slots 8–11）**，其中 9 套天然零绿！）以及 **6 套经典高对比零绿三色组**（`references/sheets/color_cards.png`），同时支持 `--color-card <card.json>` / `--colors` 自定义色卡。**Agent 不得盲从哈希推荐，必须在 Stage 4 亲自查看 `references/sheets/color_cards_extended.png` 与 `color_cards.png`，结合论文领域气质与序列数量自主挑选一套大色卡并通过 `--select <card_id> --reason "..."` 锁定到 `checks/palette.json`**；同时自动配对 **反向色相、零发灰、零混色的清透极光渐变衬底 + 纯白外缘**（`surface="auto"` 自动配对 `crystal_sky` / `rose_petal` / `sky_blush_aurora` / `lilac_aurora` / `peach_sunrise` / `champagne_rose`）。使用 10–12 色大色卡时仍必须严守 **1-Hero 主角层级**：单指标消融柱图严禁每根柱子涂不同颜色变彩虹，非焦点基线应退居同色系浅阶或柔和中性灰，且浅雾面槽位（slots 8–11）仅用于面填充/柔带，不得用于细折线或孤立散点！

**画幅比例硬约束（Strict Aspect Ratio — 1:1 & 2:1 Only）：** 所有实验图与色卡的物理宽高比（`width : height`）必须严格为 **`1:1`**（方图，`height = width`，适合单栏图、多行密集对比、带子图条的复合转换流或 360° 全环区间图）或 **`2:1`**（双栏宽图，`height = width / 2`，适合绝大多数双栏主图与半圆区间图）。`PaperStyle`、全部 12 个 `draw_*` 原语、`figctl.py slot`、Check 17 (`aspect_ratio_violation`) 与 `figctl.py verify` 均强校验该比例，拒绝任意自定义长宽比。

**标题与图注硬要求（Mandatory Titles & Captions）：** 严禁只出裸图。每张图必须同步交付规范的**短标题（Bold Lead-In Title）+ 完整学术图注（Caption）+ LaTeX `\label{fig:...}`**（以及中英双语审阅稿）：写进 `captions/<fig>.tex`、`captions/<fig>.txt`、`captions/<fig>.json`，并用 `figctl.py caption compile` 汇总 `captions/all_captions.tex` 与 `captions/captions_bilingual.md`。图内画布保持干净（仅用简洁 `(a)/(b)` 子图标题与坐标轴标签，不把整句 PPT 标题压在图上）；最终交付时 `figctl.py verify` 默认强制校验每张图的标题、图注、标签唯一性与 LaTeX 语法（详见 [titles & captions contract](references/contracts.md#titles-and-captions)）。

---

## Five-Stage Pipeline for Experimental Figures

Before coding any chart, read [composition-workflow.md](references/composition-workflow.md) and [editorial-style.md](references/editorial-style.md) (consult [contracts.md](references/contracts.md) for specialized domain statistics). Run every paper through these five stages using **one CLI (`scripts/figctl.py`)** and **one package (`scripts/figkit`)**:

### Stage 1 — Resolve Real Print Slot, Plan Quantitative Evidence & Audit Full Comparison Scope
1. **True slot width & canonical aspect (`1:1` or `2:1`):** Measure column or full-width print insertion size from the manuscript via `figctl.py slot --width <dim> --aspect <1:1|2:1>` (use `bp` for PDF points `1/72 in`, `pt` for TeX `1/72.27 in`, or `--log <tex.log>`). Every figure MUST use exact **`1:1`** (`height = width`) or **`2:1`** (`height = width / 2`) physical dimensions at 1:1 final print width.
2. **Inventory all quantitative evidence (figures + tables):** Scan both main text and appendix tables — do NOT stop at pre-existing numbered figures when the manuscript is figureless or holds high-value statistical evidence in tables only. In particular, check for paired 95% CI / significance / multi-seed variance tables (`interval_contrast`, `--has-ci` → `draw_radial_intervals`), conserved item-level 2×2 transitions (`conserved_transition`, `--has-paired-flow` → `draw_exchange_flow`), cost/latency tradeoffs (`budget_tradeoff`), unequal subgroup denominators (`unequal_buckets`, `--has-denominators`), and multi-arm/multi-metric tables (`multi_metric_compare`). For a figureless paper, design a cohesive, diverse portfolio (typically 3–6 distinct figures) covering its core quantitative claims.
3. **Full-table selection audit:** Before filtering baselines or plotting rankings/frontiers, run `figkit.selection_audit(rows, shown, scope=..., claims=...)` against the **complete** comparable table in the paper. Restore omitted top competitors, Pareto breakpoints, or counterexamples, and document every scope limit honestly.

4. **Source of record.** Keep an immutable source snapshot and a stable ID per observation. Trace each field to a file and row, or a page, table and cell. Preserve units, denominators, relevant failures, missing values, run IDs and the exact derivation. Reconcile extracted CSVs with the original material independently. If a value or comparison is ambiguous, stop that claim and mark the figure pending. See [data verification](references/contracts.md#data-verification).

### Stage 2 — Pick Non-Boilerplate Composition & Inspect High-Res Visual Sheets (Mandatory)
1. **Query by scientific data relation:**
   ```bash
   python3 scripts/figctl.py pick --paper <P> --fig <F> --relation <R> --n-groups <G> --n-series <S> --slot-width-in <W> [--has-denominators --has-paired-flow --has-ci]
   ```
   (`--list-relations` prints all 13 supported relations.)
2. **Open the high-resolution sheets:** Directly open at least one PNG returned in `candidates[*].visual_sheets` under `references/sheets/` (e.g., `primitives_matrix_ribbon.png`, `primitives_frontier_dual.png`, `primitives_hierarchy.png`, `primitives_change_flow.png`, `primitives_uncertainty.png`, `frontier.png`, `nested.png`, `mirror.png`).
3. **Lock the receipt:** Record the chosen primitive (or `custom` with `--rejected-notes`) into `checks/composition_choices.json`:
   ```bash
   python3 scripts/figctl.py pick --paper <P> --fig <F> --relation <R> ... \
     --select <primitive_id|custom> --inspected-sheets references/sheets/<sheet>.png \
     --reason "<why geometry fits finding>" --out checks/composition_choices.json
   ```

### Stage 3 — Build Top-Venue Layered Geometry via `figkit` (`draft/` → `refined/` → `figures/`)
- Import from `scripts/figkit` (`sys.path.insert(0, "<skill>/scripts")`) and compose from the **13 real-data primitives** — **never leave a figure as a pale, low-contrast, 1-layer bare template** (see [composition-workflow.md §2](references/composition-workflow.md)):
  - Frontier & dual scale: `draw_budget_frontier` (hero `★` star dominance via `highlight=True`, `pareto_zone=`, `scope_note=` corner badge, 2-tier `sublabel=`, selective hairline `leader=True`, custom `legend_entries=`), `draw_dual_track` (`groups=` top brackets + `top_totals=` stacked glass capacity + `top_ref=` + optional `hatch_peers=True` micro-hatching on neutral bars)
  - Hierarchy & unequal denominators: `draw_nested_zoom` (multi-tier / side-by-side 2-backbone cascading `panels=[...]`), `draw_marimekko` (borderless stepped glass mosaic + crisp top cap rules)
  - Multi-metric & ranking: `draw_metric_matrix` (tight per-column zoom, glass lead-span bars, crisp row `group` dividers), `draw_bump_ribbon` (`pill_style=False` sleek editorial curves + family `marker` + `tie_bracket=`), `draw_rank_arcs`
  - Change & conserved flow: `draw_editorial_slope`, `draw_shift_span` (hero `★` focus endpoint), `draw_exchange_flow` (borderless glass crossing ribbons with smart `compress_fail=True` break + composite `subgroups=[...]` diverging bars underneath!)
  - Uncertainty & distribution: `draw_radial_intervals` (dramatic 180° arch `semicircle=True` even for 12–18 CIs, borderless strong wedges + radial-cap null wedges, `side_labels=`, outer `code` letters, `grammar_legend=True`, selective `callout` on counterexamples), `draw_distribution_stack`
  - Best-Paper architectural widgets (`style.*`): `style.hero_star`, `style.pareto_zone`, `style.scope_badge`, `style.inset_card` (rounded framed sub-chart inside an open quadrant), `style.group_bracket`, `style.callout_card`, `style.span_bracket`
- Render neutral-gray base drafts (`draft/`), enrich with the **second narrative layer & focal hierarchy** (`refined/`: subgroup strip, Pareto zone, corner scope badge or inset mini-chart, group brackets, bold `↑`/`↓` axis labels, decluttered dominated labels), then apply the locked triad & glass craft (`figures/`).
- **Strict data fidelity:** Never fabricate CIs, paired transitions, unobserved splits, or extrapolate clipped points. Keep exact vs. derived vs. digitized provenance explicit in captions and axis notes.

### Stage 4 — Translucent Editorial Craft, Autonomous 10–12 Color Card Selection & One-Shot Export
1. **Autonomous per-paper color card selection (ALWAYS visually inspect before locking — do NOT blindly copy a hash default!):**
   - Open **`references/sheets/color_cards_extended.png`** (12 tonal-luxe, CNS & museum 10–12 color cards: `burgundy_slate`, `indigo_lilac`, `glacier_teal`, `dusk_purple_rose`, `sage_violet`, `smoked_lilac_garden`, `burgundy_indigo_luxe`, `glacier_dusk_horizon`, `cns_coral_slate`, `cns_vintage_editorial`, `met_hiroshige`, `met_demuth`), **`references/sheets/color_cards.png`** (6 classic high-contrast triads), and **`references/sheets/surfaces.png`** (6 luminous aurora substrates).
   - Inspect metadata and choose the tonal-luxe card whose deep velvety anchor and hue family best fit the paper's domain and maximum series count (9 of the 12 cards are strictly zero-green with `5.3–8.5:1` AA/AAA hero anchors!). Record your rationale via `--reason`:
   ```bash
   python3 scripts/figctl.py colorcard --list --extended
   python3 scripts/figctl.py palette --paper-id <P> --role hero --series <S1 S2 ...> --hero <S1>
   python3 scripts/figctl.py palette --paper-id <P> --role hero --series <S1 S2 ...> --hero <S1> \
     --select <chosen_card_id> --reason "<why this tonal-luxe palette fits the paper>" --out checks/palette.json
   ```
   In Python, instantiate `PaperStyle.academic(theme=<chosen_card_id>, width_in=W, aspect="2:1", surface="auto")` (the **locked global default** across all papers — unified `STIXGeneral` serif + `stix` math) or `PaperStyle.from_color_card(<chosen_card_id_or_json>, width_in=W, aspect="2:1", chrome="academic")`. Only use `PaperStyle.modern(...)` when the user explicitly requests sans-serif. Every extended card automatically pairs with an opposite-hue luminous aurora substrate (e.g., `crystal_sky` or `rose_petal`) so warm accents never muddy into warm substrates. Use the same locked color card and consistent method→color mapping across every figure of the paper:
   - **Slots `0–2` (Anchors):** `0` = deep velvety Hero anchor (`AA/AAA`), `1` = contrasting family anchor, `2` = restrained third accent.
   - **Slots `3–7` (Rich mid-tones):** Ordered distinct peers for multi-series frontiers/matrices/ribbons.
   - **Slots `8–11` (Soft fills & mist):** Reserve pale mist/champagne tints for area fills, stacked remainders, and subtle bands — NEVER thin un-outlined lines or isolated scatter dots.
   - **1-Hero Hierarchy Discipline (CRITICAL):** Having 12 swatches does **NOT** mean painting every bar of a single-metric ablation (`draw_dual_track`, `draw_shift_span`) a different color! Keep Hero (`colors[0]`) at `0.90` glass dominance, primary rival at `colors[1]`, and non-focus ablation peers in soft tonal recession (monochrome or `GLASS["soft"]`) so the focal winner pops in 0.1 seconds!
2. **Top-Venue Publication Craft (read [editorial-style.md](references/editorial-style.md)) — Locked Default = `PaperStyle.academic`:**
   - **Default Classic Academic (`PaperStyle.academic(theme=<card_id>, width_in=W, aspect="2:1", surface="auto")`) — *ACL / NeurIPS / ICLR / OSDI / CVPR*:** ALWAYS use `academic` by default so every figure uses one unified, native publication typeface (`STIXGeneral` serif + `stix` math — zero mixed-font clashes between prose, bold headers, and math symbols), paired with a delicate fine frame (`0.72 pt` left/bottom + `0.48 pt` top/right), inward micro-ticks (`2.8 pt`, `0.62 pt` width), **fine-vector stroke discipline** (`1.25–1.55 pt` primary curves/ribbons, `0.95–1.05 pt` peer traces/stems, `0.72–0.78 pt` zero/ref/brackets, `0.85–0.92 pt` hollow marker rims), and paired aurora plot substrate.
   - **Optional Modern Sans (`PaperStyle.modern(...)`):** Use ONLY when the user explicitly requests sans-serif (resolves to `Liberation Sans` / `Nimbus Sans` + `0.72 pt` L-axis). Never mix `academic` and `modern` across figures of the same paper or comparison suite.
   - **NO PPT Slide Headlines & NO Rotated Y-Axis Arrows:** Never stamp a full-sentence bold PowerPoint title across the top of a figure — the figure title belongs in LaTeX `\caption{}` (`captions/<fig>.txt`). Inside figures, use ONLY concise `(a) ...` / `(b) ...` subpanel headers and clean axis labels with LaTeX mathtext (`$\Delta$`, `$n = 1{,}114$`, `$10^6$`, `$\times$`). **Do NOT put inline `↑`/`↓` arrows inside 90°-rotated vertical y-axis labels** (rotating `↑` turns it sideways into `←`); reserve `↑`/`↓` for horizontal x-axis labels or column headers.
   - **Borderless silky glass fills (NO harsh Excel box outlines!):** Keep bars, stacked capacity caps, radial CI wedges (`edgecolor="none"`, radial end-cap arcs only on null CIs), and crossing alluvial ribbons borderless — separate stacked/adjacent segments with whisper-thin white hairlines only (`glass(col, "hero")` 0.90 / `"fill"` 0.72 / `"soft"` 0.24 / `"wash"` 0.06).
   - **Disciplined chromatic hierarchy:** On classic triads, use at most 3 chromatic hues per figure (Check 10 `hue_overload`). On curated tonal-luxe 10–12 color cards, always preserve **1-Hero visual hierarchy**: reserve `colors[0]` (`AA/AAA` deep anchor) for Hero, `colors[1]` for the primary contrast rival, `colors[2–7]` for distinct multi-series peers, and `colors[8–11]` strictly for soft fills/bands. Never rainbow-paint every bar in a single-metric ablation (`draw_dual_track` / `draw_shift_span`), and keep minor dominated scatter clouds calm/neutral so the hero pops immediately.
   - **Restraint & Whitespace Discipline (35–45% Open Air — NEVER over-stuff a panel!):**
  - **Label budget on scatters & frontiers:** Plot all comparable data points from `selection_audit`, but **label only 5–7 landmarks** (hero `★`, Pareto vertices, 1–2 key rivals) — leave interior dominated clusters unlabeled or summarize with one short cluster tag. Never slap 15–20 floating callouts inside a single plot box.
  - **One auxiliary widget per panel max:** Use **either** a crisp `inset_card` **or** a concise `scope_badge` when an open quadrant truly invites it — NEVER cram both + `pareto_zone` + dense callouts into one frame. Put verbose protocol caveats (`±1–2 ms`, `excludes rollout gen.`, `N=1,000/split`) in `captions/<fig>.txt`.
  - **Canonical `1:1` / `2:1` breathing room:** Choose `aspect="2:1"` for standard wide figures (`budget_frontier`, `dual_track`, `marimekko`, `nested_zoom`, `editorial_slope`, `radial_intervals(semicircle=True)`, compact `metric_matrix`/`bump_ribbon`/`shift_span`), and switch to `aspect="1:1"` whenever a figure is single-column (`width_in < 4.5`), tall/multi-row (`>= 6–7` rows), full-ring radial (`semicircle=False`), or composite two-tier (`draw_exchange_flow` with `subgroups`). Never pass arbitrary `height_in` that breaks `1:1` or `2:1`.
  - **Collision boxes at print width.** Measure post-render text, scatter and line-marker footprints including strokes. First move only conflicting labels. Allow spacing along a purely categorical lane. For nearby quantitative values preserve both coordinates, use an inset or add space. Never substitute a representative point, mean, rounded tie, deletion or numeric jitter for separate observations. Only genuinely identical plotted values may share a glyph with explicit multiplicity and all contributor IDs retained. See [collision checks](references/editorial-style.md#collision-checks).
  - **No redundant star halos:** `style.hero_star` defaults to `halo=False` so a crisp dark-rimmed `★` pops unmistakably without a giant circle halo swallowing adjacent points.
3. **One-shot export with Title & Caption (`res.export(...)` or `figctl.py caption`):**
   ```python
   # One Evidence per quantitative layer + mandatory Title & Caption bundle.
   cap = FigureCaption(
       figure=fig_stem,
       label=f"fig:{fig_stem}",
       title="Paired accuracy and model calls",
       caption="Markers show pooled paired accuracy across 5,856 test pairs versus total model calls...",
       title_zh="成对准确率与模型调用次数",
       caption_zh="每个点表示在 5,856 对测试请求上的汇总成对准确率与模型总调用次数……",
   )
   rep = res.export(out_dir / fig_stem, dpi=600, evidence=checks, caption=cap)
   if not rep["ready_for_review"]:
       raise ValueError("Resolve data and collision findings before final review")
   ```
   Automatically enforces `pdf.fonttype=42` (zero Type 3 fonts), writes `.pdf`, `.svg`, `.png`, saves `.distribution.json`, writes `captions/<fig>.{tex,txt,json}`, runs geometry capture + all **17 `scan_visual_hazards` checks** (`text_low_contrast`, `text_on_hatch`, `text_line_crossing`, `text_patch_straddle`, `arrow_crosses_data`, `truncated_bar_zero`, `text_text_overlap`, `spaghetti_crossings`, `text_outside_canvas`, `hue_overload`, `text_crowding`, `marker_pileup`, `panel_overcrowded`, `text_spine_crossing`, `text_marker_overlap`, `leader_crosses_text`, `aspect_ratio_violation`), and writes `*.geometry_report.json`. Bundle all captions via `figctl.py caption compile --captions-dir captions`.

### Stage 5 — One-Shot Verification Gate, Stage Proof & Visual Review
```bash
python3 scripts/figctl.py caption compile --captions-dir captions --paper-title "<Paper>"
python3 scripts/figctl.py verify figures/*.svg --require-data --captions-dir captions --choices checks/composition_choices.json --palette checks/palette.json --paper-id <P> --out-dir checks
python3 scripts/figctl.py proof draft/*.svg --refined-dir refined --final-dir figures --choices checks/composition_choices.json --out checks/stages.html
```
- **Data, aspect-ratio & caption verification are mandatory.** Read numeric marks back from the figure and compare by ID against the complete independent source. Verify every figure obeys strict `1:1` or `2:1` aspect ratio and ships a complete bold lead-in title + scientific caption (`captions/<fig>.tex`, `.txt`, `.json`, plus compiled `captions/all_captions.tex` and `captions/captions_bilingual.md`). Recompute extrema, ties, denominators, intervals and derived labels at full precision. Check legends, labels and captions against the same evidence. Use `--visual-only` solely for draft layout. Missing data checks, missing/placeholder captions, non-canonical aspect ratios, changed artifacts and unresolved conflicts block delivery. A passing match covers only the declared fields. Review original sources and all remaining encodings before making scientific claims.
- `figctl.py verify` is a **hard gate** (non-zero exit on any error): it verifies choice coverage, inspected high-res sheets, portfolio diversity, palette integrity & zero green, strict `1:1`/`2:1` aspect ratio, complete & unique titles/captions, `visual_hazard_count == 0`, zero PDF Type-3 fonts, and generates `checks/composition.json` + `checks/proof.html` (showing each figure together with its bold title and caption).
- **Visually inspect every final 600 DPI PNG** (color and grayscale) and repair any remaining crowding, label awkwardness, or clipping before closing.
- **Bind visual review:** Run `figctl.py review init ...` → record real observations per figure → `figctl.py review verify checks/<fig>.review.json`. Record slot widths, audit results, palette, and choices in `figure_plan.json`.
