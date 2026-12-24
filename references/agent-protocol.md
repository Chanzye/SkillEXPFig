# Autonomous Agent Execution & Delivery Protocol (v9.3)

This protocol captures the production discipline that achieved 100% camera-ready pass rates across multi-paper conference portfolios. Any agent invoked with `$paper-method-figures` follows this loop automatically without needing repetitive user prompt boilerplate.

## 1. Full-Portfolio Mode (Evidence-Driven Figure Count)

1. **Read & Inspect Before Designing:**
   - Read `SKILL.md` and `references/composition-workflow.md`.
   - Open all 4 high-resolution studio sheets under `references/sheets/` via image inspection:
     - `primitives_distinctive_studio.png`
     - `primitives_curves_matrix.png`
     - `primitives_attribution_breakdown.png`
     - `primitives_atlas_studio.png`
   - Open `references/sheets/color_cards_extended.png` if selecting a color card autonomously.

2. **Raw Data Mining First (Zero Fabrication):**
   - Check whether the user supplied or sits next to an `experiments/` folder (`.json`, `.jsonl`, `.csv`, `cases*.json`, `eval_summary.json`, `delivery/data/*`).
   - Mine real per-item, per-seed, per-episode, or multi-slice (`>= 8` slices/benchmarks) empirical arrays alongside all main and appendix `.tex` tables.
   - Write a deterministic `scripts/prepare_data.py` that extracts every plotted series into clean `data/*.csv` files (never fabricate synthetic distributions from bare summary means).

3. **Evidence-Driven Count, Anti-Boilerplate & Anti-TIE-Fighter Portfolio Design:**
   - **Autonomously decide the total figure count `N`** directly from the paper's genuinely distinct quantitative claims and raw `experiments/` evidence — never pad filler figures to reach a fixed number, and never artificially cap or merge unrelated findings when a paper's empirical scope naturally warrants more (or fewer) figures.
   - Every figure inside a paper MUST use a **distinct archetype (`N/N` unique, zero duplicates)**.
   - Never fall back to the legacy 4-template boilerplate (`radial_intervals` + `dual_track` + `budget_frontier` + `metric_matrix`).
   - Never reflexively map every confidence-interval table to `forest_ci` ("TIE-fighter" horizontal sticks):
     - Paired pre→post items/blocks → `draw_paired_estimation`
     - Before→after absolute levels + gains → `draw_shift_span` or `draw_editorial_slope`
     - Full empirical bootstrap / multi-seed posteriors → `draw_ridgeline` or `draw_distribution_stack`
     - Many slices/benchmarks (`>= 8`) with Δ and p-value → `draw_volcano`
     - Signed positive/negative ablations → `draw_tornado_delta`
     - Reserve `draw_forest_ci` for `<= 20%` of papers in a batch, and ALWAYS use capless `variant="slab"`, `variant="halfeye"`, or `variant="lollipop"`.

4. **Locked Publication Craft:**
   - Default to `PaperStyle.academic(theme=<card_id>, width_in=W, aspect="2:1"|"1:1", surface="auto")` (pure `STIXGeneral` serif + native `stix` math, exact print width such as `160 mm = 6.2992 in`, strict `1:1` or `2:1`, zero `FreeSans`, zero rotated `↑`/`↓` arrows inside vertical y-axis labels).
   - Lock composition choices (`checks/composition_choices.json`) via `figctl.py pick` and palette (`checks/palette.json`) via `figctl.py palette`.
   - Export `draft/`, `refined/`, and final `figures/*.{svg,pdf,png}` with full `Evidence` artist-readback and bilingual EN+ZH `FigureCaption`.

5. **One-Shot Host Delivery Gate & Visual Self-Repair Loop:**
   - Run:
     ```bash
     python3 scripts/figctl.py deliver \
       --paper-dir <out_dir> --paper-id <paper_id> --paper-title "<Title>" \
       --width-mm 160 [--zip-out <bundle.zip>]
     ```
   - `figctl.py deliver` automatically compiles captions, builds `captions/latex_figures_block.tex`, verifies 17 visual hazards + `Evidence` + live `<text>` SVGs + zero `Type 3`/`FreeSans` PDF fonts + intra-paper archetype uniqueness, renders uniform-print-scale `contact_sheet.png`, writes `figure_plan.json`, and validates the optional `.zip`.
   - **Visually inspect EVERY final 600 DPI PNG and `contact_sheet.png`** via image viewer. If ANY text overlap, clipping, awkward callout, or failed check appears, fix it inside `scripts/build_figures.py` and re-run `figctl.py deliver` until exit code `0` and visual inspection both pass cleanly.

## 2. Single-Figure Surgical Upgrade Mode

When replacing or polishing ONE figure in an existing portfolio:
1. Keep the locked palette, surface, print width, and the other `N-1` verified figures untouched.
2. Register the new figure via `figctl.py pick`, remove stale old-stem keys/files from `checks/composition_choices.json`, `figures/`, `draft/`, `refined/`, and `captions/`.
3. Regenerate the upgraded figure, re-run `figctl.py deliver --paper-dir <out_dir>`, and visually inspect both the new figure PNG and refreshed `contact_sheet.png`.

## 3. Multi-Paper Batch / Corpus Closure Mode

After completing multiple papers in a batch, run one command to audit cross-paper archetype concentration (`<= 35%` per non-`custom` archetype) and generate a 16:9 widescreen figure-only quick-preview PDF plus a unified editable vector zip:
```bash
python3 scripts/figctl.py corpus \
  --paper-dirs <dir1> <dir2> ... \
  --max-share 0.35 \
  --quick-preview-pdf <out_preview.pdf> \
  --zip-out <out_editable_all.zip>
```

## 4. Generating Standardized Subagent Prompts

To print a ready-to-paste prompt for spawning a fresh subagent or external coding agent (full portfolio or surgical single-figure edit):
```bash
python3 scripts/figctl.py prompt --paper-id my_paper --src-dir ./tex --exp-dir ./experiments --out-dir ./fig_out
python3 scripts/figctl.py prompt --mode surgical --paper-id my_paper --out-dir ./fig_out --old-stem fig3_old --new-stem fig3_ridgeline --target-arch ridgeline
```
