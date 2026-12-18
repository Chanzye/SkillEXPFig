# Composition Workflow & 13-Primitive Catalog

Start from the **verb in the scientific finding** (plateaus, reverses, leads across all backbones, splits unequally by sample size, drills into a subset, churns symmetrically/asymmetrically) — never from a default bar or box-plot habit.

## 1. Data Relation → High-Res Visual Sheet → `figkit` Primitive

Query `scripts/figctl.py pick`, open at least one returned PNG under `references/sheets/`, and build from `figkit`:

| Primitive (`figkit.*`) | High-Res Visual Sheet(s) (`references/sheets/`) | Best For (Scientific Verb) | Hard Data Precondition |
| --- | --- | --- | --- |
| `draw_budget_frontier` | `primitives_frontier_dual.png`, `frontier.png`, `evidence-studies.png` | Cost / latency / payload / sensor budget vs. performance frontier + ratio bracket | Comparable protocol; never interpolate before first observed cost; dominated points hollow |
| `draw_dual_track` | `primitives_frontier_dual.png`, `atlas-radial.png` | Shared identity axis pairing two distinct units (upper primary score; lower shift/cost/overflow stem) | Separate labeled scales per unit; true zero on magnitude stems/bars |
| `draw_nested_zoom` | `primitives_hierarchy.png`, `nested.png` | Parent share → highlighted subset → internal breakdown via zoom trapezoid | Disjoint parts; **explicitly print both denominators** |
| `draw_marimekko` | `primitives_hierarchy.png`, `recomposition.png` | Unequal bucket sizes `n` + rates (`area = events`; optional method overlays at midpoints) | True positive denominators `n > 0` (`--has-denominators`) and true-zero rate axis |
| `draw_metric_matrix` | `primitives_matrix_ribbon.png`, `atlas-changes.png` | Two-factor multi-metric diagnostics (e.g., 4 backbones × 4 methods × 5 metrics) — replaces clipped radars & spaghetti ribbons | Aligned `right = better` unclipped scales per metric; highlight hero lead bar vs. #2 peer |
| `draw_bump_ribbon` | `primitives_matrix_ribbon.png`, `atlas-changes.png` | Single-factor rankings across `<= 8–10` entities and 2–5 wide columns (pill nodes for `<= 6` rows) | Never flatten 2-factor `4×4=16` into spaghetti; explicit metric direction |
| `draw_rank_arcs` | `primitives_matrix_ribbon.png`, `recomposition.png` | Two-round rank swaps folded onto one horizontal axis (gain arches above, loss below) | Matched items across two stages; arcs connect endpoints only |
| `draw_editorial_slope` | `primitives_change_flow.png`, `converge.png` | Paired before→after trajectories + external diamond anchor + centered `Δ` badge | Matched endpoints; explicit delta formula in top note; preserve reversals |
| `draw_shift_span` | `primitives_change_flow.png`, `converge.png` | Frameless horizontal baseline→shifted dumbbell + optional third-metric exception diamond | Same scale for start/end; never join unrelated categorical perturbations as time series |
| `draw_exchange_flow` | `primitives_change_flow.png`, `exchanges.png` | Gross gains vs. gross losses across conserved state transitions + net callout + bottom swatches | **Exact conserved joint counts** (`--has-paired-flow`); never infer flows from marginals |
| `draw_radial_intervals` | `primitives_uncertainty.png`, `mirror.png`, `atlas-radial.png` | Mirrored / semi-circular point estimates + CIs around a shared zero ring + central stat | Linear radius scale; solid fill = excludes reference, light fill = crosses reference |
| `draw_distribution_stack` | `primitives_uncertainty.png`, `atlas-distributions.png`, `atlas-systems.png` | Raw samples (`raincloud`), `quantile_fan`, concurrency peaks, or roofline ceilings | Actual samples or supplied quantiles only — never synthesize distributions from bare means |
| `editorial_canvas` | All sheets | Bespoke multi-panel / hybrid point-coordinate layouts when no single primitive fits | Record `--select custom --rejected-notes ...` and attach anchors via `assess_distribution` |

## 2. Top-Venue Composite Layering (`draft/` → `refined/` → `figures/`)

**Never settle for a stripped-down, one-layer template figure.** A *Nature / NeurIPS / ICLR / ACL Best Paper* figure pairs its primary geometry with a **second evidentiary or structural layer** so the reader absorbs both the macro pattern and the mechanism in one glance. Use `draft/` for neutral-gray base geometry, and deliberately add these second-layer enrichments in `refined/`:

- **`draw_exchange_flow` → Composite flow + subgroup breakdown:** Whenever a per-backbone / per-dataset breakdown table exists alongside the conserved 2×2 transitions, pass `subgroups=[{"label": ..., "sublabel": ..., "fixed": [...], "lost": [...]}]` + `subgroup_title` + `subgroup_labels` to render the aligned diverging bar strip right underneath the glass alluvial ribbons.
- **`draw_radial_intervals` → Dramatic 180° sweeping arch (`semicircle=True`):** Prefer `semicircle=True` even for 12–18 paired CIs so wedges remain bold and sculptural rather than tiny beads around an empty ring. Always supply `side_labels=(left_backbone, right_backbone)`, outer letter `code` (`"A"`, `"B"`, `"C"`) per wedge, `grammar_legend=True`, and use `callout` **selectively** for standout counterexamples (e.g., `"−3.0"`) rather than cluttering every wedge.
- **`draw_dual_track` → Architectural group brackets + stacked glass capacity:** When bars belong to regimes or pools, pass `groups=[{"start": i, "end": j, "label": ..., "sublabel": ...}]` for top bracket rails and subtle alternating backdrop washes. When bars represent retained counts out of a known pool capacity, pass `top_totals=[...]` (renders soft same-hue upper remainder + bold dual-line interior count/percentage) and `top_ref=(val, label)` for reference ceilings.
- **`draw_budget_frontier` → Regimes + selective 5–7 landmark callouts:** Plot all comparable points from `selection_audit`, but **label only 5–7 key landmarks** (hero `★`, Pareto vertices, 1–2 named rivals) so the canvas keeps 35–45% open air! Use `regimes=[...]` sparingly (`<= 3` bands), `sublabel` on hero/frontier points only, `leader=True` only where needed, and **at most ONE** auxiliary box (`inset_card` OR `scope_badge`, never both + crowded callouts). When `pareto_zone` is set, the hero star stays clean without a redundant circle halo.
- **`draw_nested_zoom` → Multi-stage or side-by-side cascading funnels:** When comparing two backbones or tracing 3 filtering stages (`All → Stage 1 → Stage 2 → Final outcomes`), pass `panels=[{"header": ..., "subheader": ..., "levels": [...]}]` instead of a single flat 2-bar box.
- **`draw_bump_ribbon` → Sleek editorial curves (`pill_style=False` default):** Leave `height_in=None` so vertical pitch scales cleanly with entity count (`>= 0.42 in/row`). Use smooth curves with white crossing halos, per-entity family `marker`, and `tie_bracket=(col_idx, start_rank, end_rank)` for tied tails instead of clunky rectangular boxes.
- **`draw_metric_matrix` & `draw_marimekko` → Auto-dodged dots & generous row rhythm:** Leave `height_in=None` (`>= 0.46 in/row`) and keep `auto_dodge=True` (default) so colliding peer markers fan gently off the horizontal rail instead of piling on top of each other. Tighten per-column `xlim` honestly and pass `"group"` on rows to separate backbones with fine dashed dividers.
- **Custom micro-widgets (`style.*`) & anti-crowding:** When extending any figure or building on `editorial_canvas`, keep `<= 2` vertical reference lines per axes, `<= 10` bars in `draw_dual_track`, thin markers (`ms<=4` or `markevery`) where `>= 4` curves converge, and move verbose methodological caveats to `captions/*.txt`.
- **Clipped off-scale points:** Place an explicit shaded ceiling strip (`> plot ceiling, unextrapolated`) with open upward triangles; **never zero-fill or extrapolate**.

## 3. Anti-Boilerplate Portfolio Diversity

Match each figure's primary geometry to its distinct scientific question. If `figctl.py verify` reports archetype concentration (`>= 60%` of figures sharing one archetype with `>= 3` figures), inspect `checks/proof.html` in **All text off + Grayscale** mode and recompose whichever figure reads flattest.
