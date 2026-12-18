---
name: paper-method-figures
description: Design original, editorial-grade scientific plots from experimental data and editable research diagrams from mechanisms. Use for data-driven bespoke composition, frameless publication styling, visual review, redesign, or reproducible vector export.
---

# Scientific Charts & Paper Figures (v8 Zero-Collision Breathable Publication Pipeline)

**Build authentic, airy top-conference (*Nature / DeepMind / NeurIPS / ICLR / CVPR / OSDI / ACL*) research figures — never PPT slides, corporate KPI infographics, default Matplotlib boxes, or crowded dot/label clusters.** First expose the scientific relationship and its strongest counterexample in multi-layer spatial geometry with **35–45% clean breathing whitespace**; then refine with real publication typography (`FreeSans` Helvetica or `STIXGeneral` serif + STIX mathtext), crisp scientific axes, borderless silky glass fills, zero-green triads, and hard print-size + 16-check anti-crowding verification.

## Route the Request
- **Data → experimental chart:** Deterministic Python code only (never image-generation models). Use `scripts/figctl.py` (unified CLI) and `scripts/figkit/` (modular Python package) to deliver Type-42 `.pdf`, editable `.svg`, `600 DPI` `.png`, code, data, separate captions, and verification receipts.
- **Mechanism → diagram:** Editable PPTX/SVG primitives only; see [contracts.md](references/contracts.md#mechanism-diagrams).
- **Review / surgical edit:** Respect the requested scope; never modify frozen papers or approved geometry outside the requested change.

**配色硬偏好（No-Green Default）：** 新图禁止使用绿色及偏绿的青色（`green_or_teal = []`），使用 6 套认可三色组（海军蓝/锈红/梅紫、墨蓝/琥珀/玫红、普鲁士蓝/赭金/砖红、梅紫/珊瑚/雾蓝、钴蓝/橘橙/石墨、法拉利红/碳黑/灰）；仅当用户显式指定或存在不可替代的科学色标语义时传 `--allow-green`。

---

## Five-Stage Pipeline for Experimental Figures

Before coding any chart, read [composition-workflow.md](references/composition-workflow.md) and [editorial-style.md](references/editorial-style.md) (consult [contracts.md](references/contracts.md) for specialized domain statistics). Run every paper through these five stages using **one CLI (`scripts/figctl.py`)** and **one package (`scripts/figkit`)**:

### Stage 1 — Resolve Real Print Slot, Plan Quantitative Evidence & Audit Full Comparison Scope
1. **True slot width:** Measure column or full-width print insertion size from the manuscript via `figctl.py slot --width <dim>` (use `bp` for PDF points `1/72 in`, `pt` for TeX `1/72.27 in`, or `--log <tex.log>`). Design, space, and proof at 1:1 final print width.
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

### Stage 4 — Translucent Editorial Craft, Paper-Specific Zero-Green Palette & One-Shot Export
1. **Per-paper triad (query first, then lock one):** Choose from the 6 approved zero-green triads: `navy_rust_plum`, `indigo_amber_rose`, `prussian_ochre_brick`, `plum_coral_mist`, `cobalt_tangerine_graphite`, `rosso_corsa` (Ferrari red + carbon black + grays). Start from the paper-seeded `suggested_for_paper`:
   ```bash
   python3 scripts/figctl.py palette --paper-id <P> --role hero --series <S1 S2 ...> --hero <S1>
   python3 scripts/figctl.py palette --paper-id <P> --role hero --series <S1 S2 ...> --hero <S1> --select <triad_id> --out checks/palette.json
   ```
   Use the same triad and the same method→color mapping in every figure of the paper.
2. **Top-Venue Publication Craft (read [editorial-style.md](references/editorial-style.md)):** Pick ONE consistent publication preset for the paper (starting from `suggested_venue_style` returned by `figctl.py palette`):
   - **Modern Top-Venue (`PaperStyle.modern(theme=<triad>, width_in=W)`)** — *Nature / DeepMind / Anthropic* look: Helvetica-grade sans (`FreeSans` + `stixsans` math), crisp thin L-axes (`left + bottom` `0.72 pt` spines + short outward micro-ticks), faint dashed grid.
   - **Classic Academic (`PaperStyle.academic(theme=<triad>, width_in=W)`)** — *NeurIPS / ICLR / OSDI / CVPR* look: `STIXGeneral` Times-matching serif + `stix` math seamlessly fusing with LaTeX prose, crisp fine frame (dark `0.75 pt` left/bottom + subtle `#CBD5E1` `0.55 pt` top/right) + inward micro-ticks + faint dotted xy grid.
   - **NO PPT Slide Headlines inside figures:** Never stamp a full-sentence bold PowerPoint title across the top of a figure — the figure title belongs in LaTeX `\caption{}` (`captions/<fig>.txt`). Inside figures, use ONLY concise `(a) ...` / `(b) ...` subpanel headers and clean axis labels with LaTeX mathtext (`$\Delta$`, `$n = 1{,}114$`, `$10^6$`, `$\times$`).
   - **Borderless silky glass fills (NO harsh Excel box outlines!):** Keep bars, stacked capacity caps, radial CI wedges (`edgecolor="none"`, radial end-cap arcs only on null CIs), and crossing alluvial ribbons borderless — separate stacked/adjacent segments with whisper-thin white hairlines only (`glass(col, "hero")` 0.88 / `"fill"` 0.72 / `"soft"` 0.22 / `"wash"` 0.06).
   - **At most 3 chromatic hues per figure** (hero / contrast / third). The 4th+ category goes on neutrals `style.colors[3:]` with distinct markers or dashes. Check 10 `hue_overload` blocks violations.
   - **Restraint & Whitespace Discipline (35–45% Open Air — NEVER over-stuff a panel!):**
  - **Label budget on scatters & frontiers:** Plot all comparable data points from `selection_audit`, but **label only 5–7 landmarks** (hero `★`, Pareto vertices, 1–2 key rivals) — leave interior dominated clusters unlabeled or summarize with one short cluster tag. Never slap 15–20 floating callouts inside a single plot box.
  - **One auxiliary widget per panel max:** Use **either** a crisp `inset_card` **or** a concise `scope_badge` when an open quadrant truly invites it — NEVER cram both + `pareto_zone` + dense callouts into one frame. Put verbose protocol caveats (`±1–2 ms`, `excludes rollout gen.`, `N=1,000/split`) in `captions/<fig>.txt`.
  - **Generous vertical & horizontal breathing room:** Scale `height_in` comfortably with row count (`>= 0.38 in/row` for `shift_span`, `>= 0.56 in/row` for `metric_matrix`, `>= 0.42 in/row` for `bump_ribbon`; leaving `height_in=None` auto-sizes them!). Keep `<= 10` bars in `draw_dual_track`, `<= 2` vertical reference lines per coordinate axes, and thin markers (`ms<=4` or `markevery`) where curves converge.
  - **Collision boxes at print width.** Measure post-render text, scatter and line-marker footprints including strokes. First move only conflicting labels. Allow spacing along a purely categorical lane. For nearby quantitative values preserve both coordinates, use an inset or add space. Never substitute a representative point, mean, rounded tie, deletion or numeric jitter for separate observations. Only genuinely identical plotted values may share a glyph with explicit multiplicity and all contributor IDs retained. See [collision checks](references/editorial-style.md#collision-checks).
  - **No redundant star halos:** `style.hero_star` defaults to `halo=False` so a crisp dark-rimmed `★` pops unmistakably without a giant circle halo swallowing adjacent points.
3. **One-shot export (`res.export(...)` or `export_figure(...)`):**
   ```python
   # One Evidence per quantitative layer, including inset and reference data.
   rep = res.export(out_dir / fig_stem, dpi=600, evidence=checks)
   if not rep["ready_for_review"]:
       raise ValueError("Resolve data and collision findings before final review")
   ```
   Automatically enforces `pdf.fonttype=42` (zero Type 3 fonts), writes `.pdf`, `.svg`, `.png`, saves `.distribution.json`, runs geometry capture + all **16 `scan_visual_hazards` checks** (`text_low_contrast`, `text_on_hatch`, `text_line_crossing`, `text_patch_straddle`, `arrow_crosses_data`, `truncated_bar_zero`, `text_text_overlap`, `spaghetti_crossings`, `text_outside_canvas`, `hue_overload`, `text_crowding`, `marker_pileup`, `panel_overcrowded`, `text_spine_crossing`, `text_marker_overlap`, `leader_crosses_text`), and writes `*.geometry_report.json`. Put narrative and caveats in separate `captions/<fig>.txt` files.

### Stage 5 — One-Shot Verification Gate, Stage Proof & Visual Review
```bash
python3 scripts/figctl.py verify figures/*.svg --require-data --choices checks/composition_choices.json --palette checks/palette.json --paper-id <P> --out-dir checks
python3 scripts/figctl.py proof draft/*.svg --refined-dir refined --final-dir figures --choices checks/composition_choices.json --out checks/stages.html
```
- **Data verification is mandatory.** Read numeric marks back from the figure and compare by ID against the complete independent source. Recompute extrema, ties, denominators, intervals and derived labels at full precision. Check legends, labels and captions against the same evidence. Use `--visual-only` solely for draft layout. Missing data checks, changed artifacts and unresolved conflicts block delivery. A passing match covers only the declared fields. Review original sources and all remaining encodings before making scientific claims.
- `figctl.py verify` is a **hard gate** (non-zero exit on any error): it verifies choice coverage, inspected high-res sheets, portfolio diversity, palette integrity & zero green, `visual_hazard_count == 0`, zero PDF Type-3 fonts, and generates `checks/composition.json` + `checks/proof.html`.
- **Visually inspect every final 600 DPI PNG** (color and grayscale) and repair any remaining crowding, label awkwardness, or clipping before closing.
- **Bind visual review:** Run `figctl.py review init ...` → record real observations per figure → `figctl.py review verify checks/<fig>.review.json`. Record slot widths, audit results, palette, and choices in `figure_plan.json`.
