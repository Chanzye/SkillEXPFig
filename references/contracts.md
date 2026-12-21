# Scientific Fidelity, Domain Contracts & Mechanism Diagrams

## 1. Scientific Fidelity Non-Negotiables
- **Full-table selection audit (`figkit.selection_audit`):** Before plotting any benchmark ranking, Pareto frontier, or subset highlight, run `selection_audit(rows, shown, scope=..., claims=...)` against the complete comparable table in the paper. If the manuscript's original figure omitted a stronger competitor or minimum-cost frontier vertex, include it or disclose the exact scope restriction explicitly.
- **Zero fabricated data:** Never invent confidence intervals, error bars, sample distributions, Train/Val/Test sub-splits, or item-level transition counts not present in the source.
- **Explicit provenance:** Distinguish exact printed numbers, derived sums/ratios (`figkit.aggregate_ratio` = `sum(Y)/sum(X)`, never `mean(Y_i/X_i)`), and digitized curve estimates (`vector_digitized_estimate`) in data CSVs, axis notes, and separate caption files.
- **Missing runs & clipped ceilings:** Never silently zero-fill missing observations or extrapolate off-scale values. Show off-scale baselines in a dedicated shaded ceiling band (`> ceiling, unextrapolated`) with open upward markers.
- **True zero on length encodings:** Bars and floor-anchored magnitude lollipops MUST start at true zero `0`. Use floating dots, paired shift spans, or zero-centered `Δ` tracks when zooming onto a narrow upper range.

## 2. Domain-Specific Statistical Chart Contracts
- **ECDF / CCDF:** Plot exact empirical step functions (`where="post"`), preserving zeros, ties, and full tails; never smooth into KDE unless raw samples justify density estimation and multimodality is inspected.
- **Intervals & Forest / Radial Contrasts:** Plot only supplied bounds `[low, high]` and point estimates around an explicit null/reference (`0` for differences, `1` for ratios); visually distinguish intervals that exclude vs. cross the reference.
- **Paired Transitions (`draw_exchange_flow`):** Requires exact conserved 2×2 joint counts (`retained + lost + gained + failed_twice == N`). Never infer gross churn from marginal totals alone.
- **Unequal Denominators (`draw_marimekko`, `draw_nested_zoom`):** Always print exact subgroup `n` and keep parent vs. subset denominators visually and textually separate so subset percentages are never misread as overall shares.
- **ROC / Precision-Recall & Calibration:** Include baseline/random reference line (`y=x` for ROC/reliability; prevalence for PR) and state sample `N` and positive rate.
- **Survival / Kaplan-Meier:** Use exact right-continuous step curves with explicit censoring ticks and risk-table counts where available.
- **Multi-Factor Diagnostics (`draw_metric_matrix` vs. `draw_bump_ribbon`):** Never flatten two-factor `backbone × method` grids (`> 10` rows) into a bump ribbon or clipped multi-axis radar. Use `draw_metric_matrix` for two-factor unclipped comparison, and reserve `draw_bump_ribbon` strictly for `<= 8–10` single-factor entities across wide gaps.

## 3. Mechanism Diagrams (Non-Quantitative Architecture & Workflow Figures) {#mechanism-diagrams}
When asked for a **system architecture, method pipeline, or mechanism diagram** (not quantitative plots):
1. **Editable vector/slide primitives only:** Build with `python-pptx` (native shapes, connectors, text boxes) or clean layered SVG — never raster AI image generators for text/box diagrams.
2. **One visual grammar per diagram:** Establish a clear left-to-right or top-to-bottom reading spine, 2–3 visual tiers (outer stage container → module card → micro-badge), consistent corner radius, `>= 8 pt` text at print size, and our zero-green semantic palette (`#1D4E89` primary mechanism, `#B84A27` key novel intervention/loss, `#486176` frozen/baseline modules, `#F4F7FA` subtle stage containers).
3. **Zero crossing chaos:** Route orthogonal connectors cleanly around boxes with explicit gap clearance (`>= 6 pt`), check every connector endpoint and text containment with `figkit.audit_manifest` (registering objects and connector polylines), and inspect exported PDF/PNG at actual print width + 200% zoom (`figctl.py review init --diagram`).
4. **Separate captions:** Keep prose explanation out of diagram boxes; place concise operational labels inside nodes (`2–5 words`) and detailed narration in separate caption text.

## Data verification

1. Freeze the independent source before plotting. For a paper, record page, table, row, column, units and extraction precision. Cross-check every transcribed number against the paper. For logs, retain the raw files and identifiers, inclusion rule, failures, denominator and estimator. Retain the transformation script and contributor IDs with any derived CSV. Use `inputs=` to bind those inputs too. Never generate the reference CSV from the drawing or rounded labels.
2. Specify one `Evidence` per measured panel or layer. The checked CSV needs unique string IDs and finite numeric fields in plotted units. Read values from actual artists after positioning. Give every point a stable ID before drawing. Missing or non-finite data require an explicit, documented scope or gap. A zero requires an observed zero. Do not truncate counts, interpolate missing observations, or round to determine a tie.
3. Verify against all comparable records. For a genuine subset, supply `shown` with the contributor IDs and named `claims` to replay the full-table selection audit. Restore missing records if a claim changes. A changed scope needs a separately justified population and an explicit caption. Reproduce tests requiring an analysis callback independently from the raw inputs and bind the script and results in `inputs`. The portable verifier only replays declarative claims.
4. Check every remaining statement independently, including axis units, printed values, colors, annotations, reference lines, inset statistics, and caption. Confirm percentages versus percentage points, paired totals, CI level, null value and all ties. An interval touching the reference includes it. Lack of statistical significance does not establish equivalence. A hash detects drift after export. It cannot certify transcription, scientific validity, an omitted layer or custom reader logic.

Example for an experimental frontier with columns `id,cost,score` and point dictionaries with `id,x,y`. Supply the original source and derivation script when the CSV is derived.

```python
from figkit.evidence import Evidence, frontier_rows, matrix_rows

checks = [Evidence(
    csv_path="data/full.csv", fields=("cost", "score"),
    readback=lambda fig: frontier_rows(res.axes["main"], "cost", "score"),
    scope="All comparable test runs, seconds and accuracy in percent",
    claims={"budget": dict(kind="frontier", cost="cost", metric="score", direction="max")},
    inputs=("data/source.csv", "scripts/derive.py"),
)]
report = res.export("figures/frontier", evidence=checks)
```

For a metric matrix supply a long CSV with columns `id,value`. IDs use `row_id|metric_key|series_name` with row label as fallback. Use `Evidence(path, ("value",), lambda fig: matrix_rows(res.axes), "All cells")`. For other primitives provide a reader of actual patches, paths or offsets. For example, for vertical bars with IDs assigned to each patch via `bar.set_gid(uid)` at construction, a reader can return `[dict(id=b.get_gid(), value=b.get_height()) for b in bars]`. Check baseline and transformations separately. For radial intervals invert the rendered radii with the recorded reference and scale. Never echo the source records as readback. If a faithful reader is unavailable, deliver only an explicitly unverified draft.

The export receipt `*.data.json` records the compared fields, IDs, source hashes, readback, inclusion audit and export hashes. Keep it together with the geometry files and hashed inputs. A draft without evidence records `unverified`. Export `ok` describes rendering alone. Require `ready_for_review`, the default strict `figctl.py verify` and visual inspection for final delivery. `--visual-only` is a layout preview only. Missing, malformed or stale reports block final verification.

## 4. Figure Titles & Captions Contract {#titles-and-captions}

Every delivered figure MUST ship with a publication-ready **Title + Caption** package (never bare charts without titles/captions):

1. **Format & Deliverables (`captions/`):**
   - Per-figure drop-in LaTeX snippet `captions/<fig>.tex`: `\caption{\textbf{<Title>.} <Caption>}` + `\label{fig:<id>}` (using `figkit.FigureCaption` / `figctl.py caption write`, which automatically escapes bare `%` and `&` outside math mode).
   - Per-figure structured JSON `captions/<fig>.json` and plain-text `captions/<fig>.txt`.
   - Portfolio bundles via `figctl.py caption compile`: `captions/all_captions.tex` (for copy-paste into manuscripts) and `captions/captions_bilingual.md` (English submission text + Chinese review text when `title_zh`/`caption_zh` are provided).
2. **Writing Rules (Top-Conference / Nature-Grade Style):**
   - **Bold Lead-In Title (`title`):** Crisp, factual 4–12 word declarative noun phrase (e.g., `Communication cost and in-domain performance.`). No hype adjectives, no PPT banners stamped inside the artwork.
   - **Visual Grammar First:** State explicitly what bars, open vs. filled markers, dashed reference lines, rings, brackets, shaded areas, or insets encode.
   - **Exact Key Comparisons & Counterexamples:** Report focal values and main rival / failure / tie cases at exact source precision matching `*.data.json` (never claim equivalence when a CI includes zero; state exact tie or aggregation rules honestly).
   - **Scope, Denominators & Protocol:** Always state sample size `N`, subgroup denominators, units (`%` vs. percentage points `pp`), hardware/budget, and resampling/statistical method (e.g., `5,000 paired bootstrap resamples`).
3. **Verification Gate:** `figctl.py verify` (strict mode, default) verifies that every figure has a non-empty title (`2–28` words), substantive caption (`>= 15` words), no placeholders (`TODO`/`TBD`), balanced LaTeX braces, and unique `\label{fig:...}` across the portfolio, and renders each title + caption directly beneath its figure in `checks/proof.html`.
