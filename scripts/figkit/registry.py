"""Single-source-of-truth registry of 32 first-class primitives, 72-chart x 16-layout catalog routing, and choice receipts."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

from .catalog import (
    CATALOG_TO_PRIMITIVE,
    chart_index,
    get_chart,
    get_layout,
    layout_index,
    list_layouts,
    recommend_catalog_charts,
    sheets_for_chart,
)

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent

RELATIONS: dict[str, str] = {
    "budget_tradeoff":      "Cost, latency, payload, or sensor budget vs. performance / error frontier",
    "nested_subset":        "Parent population -> highlighted subset -> internal breakdown (two denominators)",
    "unequal_buckets":      "Groups with unequal sample sizes n and rates/accuracy (area = events)",
    "multi_metric_compare": "Methods compared across >=3 distinct metrics or two-factor (backbone x method) grids",
    "rank_evolution":       "Same single-factor methods (<=10) ranked across budgets, stages, or dimensions",
    "before_after_shift":   "Paired baseline vs. shifted/transformed/test measurements",
    "conserved_transition": "Paired item-level state transitions or lossless bipartite source->target flows",
    "interval_contrast":    "Grouped point estimates + uncertainty intervals vs. zero or reference",
    "dual_scale_outcome":   "Same items measured on two distinct scales (e.g., score + cost/drop/overflow)",
    "perturbation_drop":    "Clean reference vs. multiple perturbations, cumulative bridge, or independent ablations",
    "scaling_curve":        "Ordered rollout, layer, hyperparameter, or training-step trajectories (plateaus/reversals)",
    "distribution_compare": "Raw samples, densities, ridges, quantiles, or multimodality across groups",
    "system_profile":       "Concurrency timelines, call stacks, rooflines, or latency breakdowns",
    "matrix_grid":          "2D hyperparameter sweep, transfer matrix, confusion matrix, or correlation grid",
    "diagnostic_curve":     "ROC, Precision-Recall (with iso-F1), Calibration reliability, ECDF/CCDF, or performance profile",
    "composition_share":    "Variance, latency, token, or error share decomposition summing to 100%",
}

PRIMITIVE_REGISTRY: dict[str, dict[str, Any]] = {
    # --- 12 core original primitives ---
    "budget_frontier": {
        "function": "draw_budget_frontier",
        "title": "Stepwise Budget / Pareto Frontier",
        "visual_sheets": [
            "references/sheets/primitives_frontier_dual.png",
            "references/sheets/frontier.png",
            "references/sheets/evidence-studies.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Explicit stepwise Pareto envelope, hollow dominated points, optional 0-cost reference gutter, "
            "and top ratio span bracket."
        ),
    },
    "nested_zoom": {
        "function": "draw_nested_zoom",
        "title": "Nested Proportion Funnel / Subset Zoom",
        "visual_sheets": [
            "references/sheets/primitives_hierarchy.png",
            "references/sheets/nested.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Connects a highlighted parent segment via a translucent zoom trapezoid into its internal breakdown "
            "while keeping both denominators explicit."
        ),
    },
    "marimekko": {
        "function": "draw_marimekko",
        "title": "Population-Scaled Area Mosaic (Marimekko)",
        "visual_sheets": [
            "references/sheets/primitives_hierarchy.png",
            "references/sheets/recomposition.png",
        ],
        "requires": ["denominators"],
        "min_width_in": 3.1,
        "why_not_boilerplate": (
            "Encodes group sample size n in column width and rate in height so area = true event count, "
            "exposing when highest rate != largest contributor."
        ),
    },
    "metric_matrix": {
        "function": "draw_metric_matrix",
        "title": "Faceted Multi-Metric Dot-Lead Matrix (Unclipped, Zero-Spaghetti)",
        "visual_sheets": [
            "references/sheets/primitives_matrix_ribbon.png",
            "references/sheets/atlas-changes.png",
        ],
        "requires": [],
        "min_width_in": 4.8,
        "why_not_boilerplate": (
            "Unfolds two-factor multi-metric profiles (e.g., 4 backbones x 4 methods x 5 metrics) into aligned "
            "right=better unclipped tracks with highlighted hero lead bars and zero spaghetti crossings."
        ),
    },
    "bump_ribbon": {
        "function": "draw_bump_ribbon",
        "title": "Multi-Metric Pill/Bezier Rank Ribbon (<=10 single-factor entities)",
        "visual_sheets": [
            "references/sheets/primitives_matrix_ribbon.png",
            "references/sheets/atlas-changes.png",
        ],
        "requires": [],
        "max_series": 10,
        "min_width_in": 5.2,
        "why_not_boilerplate": (
            "Editorial pill + Bezier rank ribbons for <=10 single-factor entities across 2-5 wide columns; "
            "never flatten >10 two-factor (backbone x method) pairs into spaghetti — use metric_matrix instead."
        ),
    },
    "rank_arcs": {
        "function": "draw_rank_arcs",
        "title": "Paired Two-Round Rank-Shift Arcs",
        "visual_sheets": [
            "references/sheets/primitives_matrix_ribbon.png",
            "references/sheets/recomposition.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Folds two ranking stages onto one axis: gain arches above, loss arches below, unchanged centered."
        ),
    },
    "exchange_flow": {
        "function": "draw_exchange_flow",
        "title": "Conserved Alluvial Crossing Exchange Flow",
        "visual_sheets": [
            "references/sheets/primitives_change_flow.png",
            "references/sheets/exchanges.png",
        ],
        "requires": ["paired_flow"],
        "min_width_in": 4.6,
        "why_not_boilerplate": (
            "Exposes gross gains and gross losses simultaneously rather than hiding churn behind one net bar; "
            "strictly requires conserved joint transition counts."
        ),
    },
    "radial_intervals": {
        "function": "draw_radial_intervals",
        "title": "Mirrored / Semi-Circular Radial Intervals (best for 12-24 symmetric pairs)",
        "visual_sheets": [
            "references/sheets/primitives_uncertainty.png",
            "references/sheets/mirror.png",
            "references/sheets/atlas-radial.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Places matched groups symmetrically around a shared reference ring with a central summary statistic; "
            "use sparingly (~10-15% of papers) alongside paired_estimation, volcano, shift_span, tornado_delta, and ridgeline."
        ),
    },
    "dual_track": {
        "function": "draw_dual_track",
        "title": "Aligned Mirrored Dual-Track Outcome & Cost/Drop",
        "visual_sheets": [
            "references/sheets/primitives_frontier_dual.png",
            "references/sheets/atlas-radial.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Couples two distinct units on a shared identity axis (upper primary score; lower shift/cost/overflow stem)."
        ),
    },
    "editorial_slope": {
        "function": "draw_editorial_slope",
        "title": "Frameless Paired Slope & Convergence Trajectory",
        "visual_sheets": [
            "references/sheets/primitives_change_flow.png",
            "references/sheets/converge.png",
        ],
        "requires": [],
        "min_width_in": 3.1,
        "why_not_boilerplate": (
            "Zero-left-spine paired slope with explicit delta badges and optional reference diamond anchor."
        ),
    },
    "shift_span": {
        "function": "draw_shift_span",
        "title": "Frameless Horizontal Shift Span & Exception Track",
        "visual_sheets": [
            "references/sheets/primitives_change_flow.png",
            "references/sheets/converge.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Open->filled spans trace baseline to shifted condition with optional overlaid third-metric exception diamonds."
        ),
    },
    "distribution_stack": {
        "function": "draw_distribution_stack",
        "title": "Raincloud / Quantile Fan Distribution Stack",
        "visual_sheets": [
            "references/sheets/primitives_uncertainty.png",
            "references/sheets/atlas-distributions.png",
        ],
        "requires": [],
        "min_width_in": 3.3,
        "why_not_boilerplate": (
            "Exposes multimodality, tails, and empirical quantiles from real samples/quantiles."
        ),
    },
    # --- 13 new v9 primitives bridging the full 72-chart & atlas libraries ---
    "curve_grid": {
        "function": "draw_curve_grid",
        "title": "Multi-Panel Scientific Curves & Uncertainty Bands (Scaling / Layer / Hyperparameter)",
        "visual_sheets": [
            "references/sheets/primitives_curves_matrix.png",
            "references/sheets/atlas-performance.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Synchronized 1x2/1x3/2x2 scientific curves with shaded uncertainty bands, phase-transition vlines, "
            "and 1-Hero stroke hierarchy for scaling laws, logit-lens, sensitivity, and training dynamics."
        ),
    },
    "annotated_heatmap": {
        "function": "draw_annotated_heatmap",
        "title": "Annotated 2D Matrix Heatmap (+ Optional Row-Mean Marginal Strip)",
        "visual_sheets": [
            "references/sheets/primitives_curves_matrix.png",
            "references/sheets/atlas-performance.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Tonal-luxe style-derived colormap with WCAG-verified cell readouts, best-cell framing, "
            "and optional marginal means for 2D hyperparameter sweeps, transfer matrices, and confusion grids."
        ),
    },
    "diagnostic_curves": {
        "function": "draw_diagnostic_curves",
        "title": "Diagnostic Curves (PR + Iso-F1 / ROC / Calibration + Counts / ECDF / Performance Profile)",
        "visual_sheets": [
            "references/sheets/primitives_curves_matrix.png",
            "references/sheets/atlas-performance.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Exact kernel-computed PR (with iso-F1 contours), ROC, Calibration with histogram strip, "
            "ECDF/CCDF, or Dolan-More performance profiles."
        ),
    },
    "small_multiples": {
        "function": "draw_small_multiples",
        "title": "Faceted Small-Multiples Grid (Bar / Lollipop / Line across Datasets or Modalities)",
        "visual_sheets": [
            "references/sheets/primitives_curves_matrix.png",
            "references/sheets/atlas-changes.png",
        ],
        "requires": [],
        "min_width_in": 4.2,
        "why_not_boilerplate": (
            "Clean 1x3/1x4/2x2/2x3 small multiples sharing one top legend and 1-Hero tonal contrast "
            "without overloading a single cluttered bar chart."
        ),
    },
    "forest_ci": {
        "function": "draw_forest_ci",
        "title": "Grouped Horizontal CI Slab / Half-Eye / Lollipop (Capless — Use Sparingly <=20% of Papers)",
        "visual_sheets": [
            "references/sheets/primitives_attribution_breakdown.png",
            "references/sheets/primitives_uncertainty.png",
        ],
        "requires": [],
        "min_width_in": 3.8,
        "why_not_boilerplate": (
            "Modern capless two-tier glass CI slab, half-eye density bell, or zero-anchored lollipop (zero TIE-fighter "
            "end-caps). NEVER default every CI table to forest_ci (cap at <=20% of papers in a batch); prefer "
            "paired_estimation, shift_span, editorial_slope, tornado_delta, volcano, ridgeline, or bubble_matrix first."
        ),
    },
    "waterfall": {
        "function": "draw_waterfall",
        "title": "Horizontal Cumulative Waterfall / Bridge Decomposition",
        "visual_sheets": [
            "references/sheets/primitives_attribution_breakdown.png",
            "references/sheets/atlas-changes.png",
        ],
        "requires": [],
        "min_width_in": 3.6,
        "why_not_boilerplate": (
            "Decomposes cumulative accuracy gains or latency savings step-by-step from Baseline through each "
            "component to Final with exact bridge connectors."
        ),
    },
    "tornado_delta": {
        "function": "draw_tornado_delta",
        "title": "Diverging Tornado / Lollipop Attribution Chart",
        "visual_sheets": [
            "references/sheets/primitives_attribution_breakdown.png",
            "references/sheets/primitives_change_flow.png",
        ],
        "requires": [],
        "min_width_in": 3.3,
        "why_not_boilerplate": (
            "Zero-centered diverging horizontal bars or lollipops with optional CI whiskers for clean ablation "
            "drops, feature attributions, or per-slice delta contrasts."
        ),
    },
    "composition_ring": {
        "function": "draw_composition_ring",
        "title": "Variance / Error / Cost Breakdown Donut Ring(s) or 100% Stacked Bars",
        "visual_sheets": [
            "references/sheets/primitives_attribution_breakdown.png",
            "references/sheets/primitives_hierarchy.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Sleek glass donut breakdown rings (1-3 panels with central KPI) or 100% horizontal stacked shares "
            "with WCAG-safe percentage readouts for variance, error taxonomy, or latency share."
        ),
    },
    "radar_profile": {
        "function": "draw_radar_profile",
        "title": "Multi-Dimension Concentric Polar Radar Profile (2-5 series, 3-12 spokes)",
        "visual_sheets": [
            "references/sheets/primitives_atlas_studio.png",
            "references/sheets/atlas-radial.png",
        ],
        "requires": [],
        "max_series": 5,
        "min_width_in": 3.6,
        "why_not_boilerplate": (
            "Concentric glass-banded polar profile with straight polygon edges (zero spline overshoot) and "
            "paired spoke value readouts for multi-capability or robustness profiles."
        ),
    },
    "paired_estimation": {
        "function": "draw_paired_estimation",
        "title": "Two-Tier Paired Estimation Plot (Swarmed Pre->Post + Bootstrap Δ KDE)",
        "visual_sheets": [
            "references/sheets/primitives_atlas_studio.png",
            "references/sheets/atlas-changes.png",
        ],
        "requires": [],
        "min_width_in": 3.8,
        "why_not_boilerplate": (
            "Gardner-Altman / Cumming paired estimation plot showing individual swarmed paired shifts above "
            "and aligned bootstrap mean-difference KDE + 95% CI below."
        ),
    },
    "ridgeline": {
        "function": "draw_ridgeline",
        "title": "Overlapping Tonal-Luxe KDE Ridgeline Stack",
        "visual_sheets": [
            "references/sheets/primitives_atlas_studio.png",
            "references/sheets/atlas-distributions.png",
        ],
        "requires": [],
        "min_width_in": 3.4,
        "why_not_boilerplate": (
            "Exposes density drift, bimodality, and tail evolution across ordered layers, steps, or budgets "
            "with crisp white upper contour separation."
        ),
    },
    "bipartite_chord": {
        "function": "draw_bipartite_chord",
        "title": "Lossless Circular Bipartite Chord Allocation Diagram",
        "visual_sheets": [
            "references/sheets/primitives_atlas_studio.png",
            "references/sheets/atlas-radial.png",
        ],
        "requires": ["paired_flow"],
        "min_width_in": 4.2,
        "why_not_boilerplate": (
            "Conserved cubic-Bezier circular chord diagram mapping source categories to destination/outcome "
            "categories with exact conserved arc widths."
        ),
    },
    "system_profile": {
        "function": "draw_system_profile",
        "title": "Systems Performance Profile (Roofline / Pipeline Swimlane / Flamegraph)",
        "visual_sheets": [
            "references/sheets/primitives_atlas_studio.png",
            "references/sheets/atlas-systems.png",
            "references/sheets/atlas-performance.png",
        ],
        "requires": [],
        "min_width_in": 4.0,
        "why_not_boilerplate": (
            "Purpose-built systems hardware/runtime charts: log-log Roofline ceiling, multi-stage Pipeline "
            "swimlane with concurrency occupancy, or hierarchical Flamegraph."
        ),
    },
    # --- 7 liberated distinctive primitives (violin/split-violin/box/boxen, contour, upset, parallel, bubble, volcano, treemap) ---
    "violin_box": {
        "function": "draw_violin_box",
        "title": "Violin + Boxplot / Split-Violin / Box+Beeswarm / Letter-Value Boxen",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/primitives_uncertainty.png",
            "references/sheets/atlas-distributions.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Exposes full empirical distributions across groups (per-item logs, multi-seed runs, or cross-benchmark/slice "
            "spreads) via smooth KDE violins, paired split-violins, beeswarm boxplots, or letter-value boxen plots."
        ),
    },
    "joint_contour": {
        "function": "draw_joint_contour",
        "title": "2D Iso-Mass KDE Contour with Top & Right Marginal Densities",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/atlas-distributions.png",
        ],
        "requires": [],
        "min_width_in": 3.6,
        "why_not_boilerplate": (
            "Pairs 2D bivariate KDE mass contours with synchronized top and right marginal densities for joint "
            "score/confidence, latency/accuracy, or latent-cluster separation."
        ),
    },
    "upset": {
        "function": "draw_upset",
        "title": "UpSet Multi-Set Intersection Matrix (Set Sizes + Connected Intersection Bars)",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/primitives_hierarchy.png",
        ],
        "requires": [],
        "min_width_in": 4.0,
        "why_not_boilerplate": (
            "Cleanly replaces unreadable multi-way Venn diagrams for multi-model failure overlap, shared refusal "
            "blindness, or feature-set intersections."
        ),
    },
    "parallel_profile": {
        "function": "draw_parallel_profile",
        "title": "Normalized Multi-Axis Parallel Coordinates Profile (<=8 series)",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/primitives_atlas_studio.png",
        ],
        "requires": [],
        "max_series": 8,
        "min_width_in": 4.2,
        "why_not_boilerplate": (
            "Traces multi-metric trade-offs across 3-8 normalized axes with bold Hero profile vs. dashed peers."
        ),
    },
    "bubble_matrix": {
        "function": "draw_bubble_matrix",
        "title": "2D Balloon / Bubble Matrix (Dual Size + Tonal Color Encoding)",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/primitives_curves_matrix.png",
        ],
        "requires": [],
        "min_width_in": 3.6,
        "why_not_boilerplate": (
            "Encodes two continuous metrics per (row, col) cell simultaneously via bubble area and tonal color ramp."
        ),
    },
    "volcano": {
        "function": "draw_volcano",
        "title": "Effect-Size vs. Statistical Significance Volcano Plot",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/primitives_attribution_breakdown.png",
        ],
        "requires": [],
        "min_width_in": 3.4,
        "why_not_boilerplate": (
            "Jointly plots effect magnitude against -log10(p) significance thresholds to spotlight genuine discoveries "
            "across many slices, genes, drugs, or perturbations."
        ),
    },
    "treemap": {
        "function": "draw_treemap",
        "title": "Squarified Glass Treemap (Proportional Hierarchical Area Partition)",
        "visual_sheets": [
            "references/sheets/primitives_distinctive_studio.png",
            "references/sheets/primitives_hierarchy.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Proportional area tiles with WCAG-verified labels for corpus composition, error taxonomies, or cost shares."
        ),
    },
}

# Balanced, non-boilerplate candidate routing: every relation offers 4-7 distinct visual grammars.
RELATION_TO_PRIMITIVES: dict[str, list[str]] = {
    "budget_tradeoff":      ["budget_frontier", "curve_grid", "waterfall", "bubble_matrix", "dual_track", "editorial_slope"],
    "nested_subset":        ["nested_zoom", "upset", "treemap", "composition_ring", "marimekko"],
    "unequal_buckets":      ["marimekko", "treemap", "composition_ring", "nested_zoom", "small_multiples"],
    "multi_metric_compare": ["metric_matrix", "radar_profile", "parallel_profile", "small_multiples", "annotated_heatmap", "bubble_matrix", "bump_ribbon"],
    "rank_evolution":       ["bump_ribbon", "rank_arcs", "parallel_profile", "metric_matrix", "curve_grid"],
    "before_after_shift":   ["paired_estimation", "violin_box", "editorial_slope", "shift_span", "tornado_delta", "rank_arcs"],
    "conserved_transition": ["exchange_flow", "bipartite_chord", "upset", "nested_zoom"],
    "interval_contrast":    ["paired_estimation", "tornado_delta", "volcano", "shift_span", "ridgeline", "editorial_slope", "forest_ci", "radial_intervals"],
    "dual_scale_outcome":   ["dual_track", "bubble_matrix", "waterfall", "curve_grid", "budget_frontier", "metric_matrix"],
    "perturbation_drop":    ["waterfall", "tornado_delta", "volcano", "violin_box", "shift_span", "paired_estimation", "dual_track"],
    "scaling_curve":        ["curve_grid", "diagnostic_curves", "distribution_stack", "budget_frontier", "small_multiples"],
    "distribution_compare": ["violin_box", "ridgeline", "distribution_stack", "joint_contour", "paired_estimation", "diagnostic_curves"],
    "system_profile":       ["system_profile", "waterfall", "violin_box", "diagnostic_curves", "budget_frontier"],
    "matrix_grid":          ["annotated_heatmap", "bubble_matrix", "upset", "small_multiples", "metric_matrix"],
    "diagnostic_curve":     ["diagnostic_curves", "joint_contour", "volcano", "curve_grid", "violin_box"],
    "composition_share":    ["composition_ring", "treemap", "upset", "nested_zoom", "marimekko", "waterfall"],
}


def registry_sha256() -> str:
    payload = json.dumps(
        {"primitives": PRIMITIVE_REGISTRY, "n_catalog_charts": len(chart_index()), "n_layouts": len(layout_index())},
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _normalize_sheet(path_str: str) -> str:
    p = Path(path_str)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(SKILL_ROOT.resolve()).as_posix()
        except ValueError:
            return p.as_posix()
    return Path(path_str).as_posix().lstrip("./")


def validate_inspected_sheets(sheets: Sequence[str]) -> list[str]:
    """Require at least one real high-resolution PNG sheet inside references/sheets/."""
    if not sheets:
        raise ValueError("Supply at least one inspected high-res visual sheet via --inspected-sheets")
    cleaned = []
    for raw in sheets:
        rel = _normalize_sheet(raw)
        if Path(rel).name == "overview.png":
            raise ValueError(f"overview.png ({rel}) is disallowed; inspect a full-resolution PNG under references/sheets/.")
        full = SKILL_ROOT / rel
        if not full.exists() or full.suffix.lower() != ".png":
            raise ValueError(f"Inspected visual sheet does not exist as a PNG inside skill: {rel}")
        cleaned.append(rel)
    return sorted(set(cleaned))


def query_compositions(
    paper_id: str,
    fig_id: str,
    relation: str,
    *,
    n_groups: int = 3,
    n_series: int = 3,
    slot_width_in: float = 6.875,
    has_ci: bool = False,
    has_paired_flow: bool = False,
    has_denominators: bool = False,
) -> dict[str, Any]:
    """Return data-eligible first-class primitives, matching 72-chart catalog entries, and multi-panel layouts."""
    if not isinstance(paper_id, str) or not paper_id.strip():
        raise ValueError("Supply a non-empty paper_id")
    if not isinstance(fig_id, str) or not fig_id.strip():
        raise ValueError("Supply a non-empty fig_id")
    if relation not in RELATIONS:
        raise ValueError(f"Unknown relation '{relation}'. Choose one of: {', '.join(sorted(RELATIONS))}")
    if slot_width_in <= 0:
        raise ValueError("slot_width_in must be positive")

    flags = {"ci": bool(has_ci), "paired_flow": bool(has_paired_flow), "denominators": bool(has_denominators)}
    candidates, rejected = [], []
    for pid in RELATION_TO_PRIMITIVES[relation]:
        spec = PRIMITIVE_REGISTRY[pid]
        missing = [req for req in spec["requires"] if not flags.get(req, False)]
        if missing:
            rejected.append({"id": pid, "reason": f"Missing required data evidence: {', '.join(missing)} (never fabricate)."})
            continue
        max_s = spec.get("max_series")
        if max_s is not None and n_series > max_s:
            rejected.append({
                "id": pid,
                "reason": (
                    f"{pid} caps at {max_s} series (got n_series={n_series}) to prevent crowding/spaghetti; "
                    "use metric_matrix, annotated_heatmap, or small_multiples instead."
                ),
            })
            continue
        if pid == "bump_ribbon" and slot_width_in < 5.6 and n_series > 8:
            rejected.append({
                "id": pid,
                "reason": (
                    f"bump_ribbon with {n_series} rows at {slot_width_in:.2f} in slot leaves narrow crossing gaps; "
                    "use metric_matrix or limit to <=6-8 rows."
                ),
            })
            continue
        width_note = (
            f"Tight for slot {slot_width_in:.2f} in (recommended >= {spec['min_width_in']:.2f} in)."
            if slot_width_in < spec["min_width_in"] else None
        )
        candidates.append({
            "id": pid,
            "title": spec["title"],
            "primitive": f"figkit.{spec['function']}",
            "visual_sheets": list(spec["visual_sheets"]),
            "why_not_boilerplate": spec["why_not_boilerplate"],
            "width_note": width_note,
        })

    catalog_hits = recommend_catalog_charts(relation, limit=8)
    layouts = list_layouts()[:6]

    return {
        "context": {
            "paper_id": paper_id, "fig_id": fig_id, "relation": relation,
            "n_groups": int(n_groups), "n_series": int(n_series),
            "slot_width_in": round(float(slot_width_in), 4),
            "has_ci": bool(has_ci), "has_paired_flow": bool(has_paired_flow), "has_denominators": bool(has_denominators),
        },
        "registry_sha256": registry_sha256(),
        "candidates": candidates,
        "catalog_charts": catalog_hits,
        "suggested_layouts": [l["id"] for l in layouts],
        "rejected": rejected,
        "next_step": (
            "Inspect at least one high-res PNG in candidates[*].visual_sheets (or references/sheets/atlas-*.png), "
            "then run `figctl.py pick ... --select <primitive_id|catalog_chart_id|custom> [--layout <layout_id>] "
            "--inspected-sheets <png> --reason <why> --out checks/composition_choices.json`. "
            "Use `figctl.py catalog --list-charts` to browse all 72 chart recipes and 16 multi-panel layouts."
        ),
    }


def record_choice(
    query: dict[str, Any],
    selected_id: str,
    inspected_sheets: Sequence[str],
    reason: str,
    *,
    rejected_notes: str = "",
    layout: str | None = None,
) -> dict[str, Any]:
    ctx = query["context"]
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        raise ValueError("Provide a substantive --reason (>=10 chars) tying geometry to the finding")
    sheets = validate_inspected_sheets(inspected_sheets)
    eligible_ids = [c["id"] for c in query["candidates"]]
    rejected_ids = {r["id"]: r["reason"] for r in query["rejected"]}
    c_idx = chart_index()

    if layout is not None and layout.strip():
        get_layout(layout.strip())  # validates against 16 layout_library.json IDs

    if selected_id in PRIMITIVE_REGISTRY:
        if selected_id in rejected_ids:
            raise ValueError(f"Cannot select '{selected_id}': {rejected_ids[selected_id]}")
        shortlist_sheets = {s for c in query["candidates"] for s in c["visual_sheets"]}
        chosen_sheets = set(PRIMITIVE_REGISTRY[selected_id]["visual_sheets"])
        if not (set(sheets) & (chosen_sheets | shortlist_sheets)):
            raise ValueError(
                f"Inspected sheets {sheets} do not include any visual sheet for '{selected_id}' ({sorted(chosen_sheets)})."
            )
        prim_ref = f"figkit.{PRIMITIVE_REGISTRY[selected_id]['function']}"
        source_kind = "primitive"
    elif selected_id in c_idx:
        # First-class acceptance of ANY of the 72 chart_library.json recipes!
        mapped = CATALOG_TO_PRIMITIVE.get(selected_id)
        if mapped and mapped in rejected_ids:
            raise ValueError(f"Cannot select catalog chart '{selected_id}' (maps to '{mapped}'): {rejected_ids[mapped]}")
        prim_ref = f"figkit.{PRIMITIVE_REGISTRY[mapped]['function']}" if (mapped and mapped in PRIMITIVE_REGISTRY) else "figkit.compose_panels"
        source_kind = "catalog_chart"
    elif selected_id == "custom":
        # Zero penalty for bespoke multi-panel compositions built via figkit.compose_panels!
        prim_ref = "figkit.compose_panels"
        source_kind = "custom"
    else:
        raise ValueError(
            f"Unknown chart/primitive '{selected_id}'. Choose from {len(PRIMITIVE_REGISTRY)} primitives ({eligible_ids}), "
            f"any of the {len(c_idx)} chart_library.json IDs (figctl.py catalog --list-charts), or 'custom'."
        )

    rec: dict[str, Any] = {
        "paper_id": ctx["paper_id"], "fig_id": ctx["fig_id"], "context": ctx,
        "registry_sha256": query["registry_sha256"],
        "shortlisted_ids": eligible_ids, "selected": selected_id,
        "selection_source": source_kind,
        "primitive": prim_ref,
        "inspected_sheets": sheets, "reason": reason.strip(), "rejected_notes": rejected_notes.strip(),
    }
    if layout and layout.strip():
        rec["layout"] = layout.strip()
    return rec


def save_choice(record: dict[str, Any], out_path: Path) -> dict[str, Any]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        data = json.loads(out_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "figures" not in data:
            data = {"paper_id": record["paper_id"], "registry_sha256": registry_sha256(), "figures": {}}
    else:
        data = {"paper_id": record["paper_id"], "registry_sha256": registry_sha256(), "figures": {}}
    data["paper_id"] = record["paper_id"]
    data["registry_sha256"] = registry_sha256()
    data["figures"][record["fig_id"]] = record
    out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data


def check_choices(choices_path: Path, figure_paths: Sequence[Path] = ()) -> dict[str, Any]:
    if not choices_path.exists():
        raise FileNotFoundError(f"Missing composition choices receipt: {choices_path}")
    data = json.loads(choices_path.read_text(encoding="utf-8"))
    figs = data.get("figures", {})
    if not isinstance(figs, dict) or not figs:
        raise ValueError("composition_choices.json contains no figure records")

    errors: list[str] = []
    advisories: list[str] = []
    all_sheets: set[str] = set()
    archetypes: Counter[str] = Counter()
    c_idx = chart_index()
    l_idx = layout_index()

    for fid, rec in figs.items():
        try:
            all_sheets.update(validate_inspected_sheets(rec.get("inspected_sheets", [])))
        except ValueError as exc:
            errors.append(f"{fid}: {exc}")
        sel = rec.get("selected")
        if sel != "custom" and sel not in PRIMITIVE_REGISTRY and sel not in c_idx:
            errors.append(f"{fid}: unknown selected archetype or catalog chart '{sel}'")
        else:
            archetypes[str(sel)] += 1
        lay = rec.get("layout")
        if lay and lay not in l_idx:
            errors.append(f"{fid}: unknown layout '{lay}'")
        if not rec.get("reason") or len(str(rec["reason"]).strip()) < 10:
            errors.append(f"{fid}: missing substantive reason")

    if figure_paths:
        expected = {p.stem for p in figure_paths}
        missing = sorted(expected - set(figs.keys()))
        if missing:
            errors.append(f"Figures missing pick receipt: {', '.join(missing)}")

    n_total = sum(archetypes.values())
    if n_total >= 3:
        top_arch, top_cnt = archetypes.most_common(1)[0]
        if top_cnt / n_total >= 0.60 and top_cnt >= 3:
            advisories.append(
                f"Archetype concentration: {top_cnt}/{n_total} figures use '{top_arch}'. "
                "Verify whether distinct scientific questions would read more clearly with distinct structures."
            )
    legacy_quad = {"radial_intervals", "dual_track", "budget_frontier", "metric_matrix"}
    if n_total >= 5 and legacy_quad.issubset(set(archetypes.keys())):
        advisories.append(
            "Portfolio uses all 4 legacy defaults (radial_intervals + dual_track + budget_frontier + metric_matrix). "
            "Check whether curve_grid, annotated_heatmap, forest_ci, waterfall, composition_ring, diagnostic_curves, "
            "or a compose_panels bespoke layout tells one or more of these claims more directly."
        )

    return {
        "ok": len(errors) == 0,
        "paper_id": data.get("paper_id"),
        "n_figures": n_total,
        "unique_archetypes": len(archetypes),
        "archetype_counts": dict(archetypes),
        "inspected_highres_sheets": sorted(all_sheets),
        "errors": errors,
        "advisories": advisories,
    }


def audit_corpus_diversity(
    choice_files: Sequence[Path],
    *,
    max_paper_share: float = 0.35,
    ignore_archetypes: Sequence[str] = ("custom",),
) -> dict[str, Any]:
    """Audit cross-paper archetype diversity across a multi-paper batch so no single chart (e.g., forest_ci) dominates."""
    paper_counts: Counter[str] = Counter()
    fig_counts: Counter[str] = Counter()
    n_papers = 0
    ignore_set = set(ignore_archetypes)

    for cf in choice_files:
        p = Path(cf)
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        figs = data.get("figures", {})
        if not figs:
            continue
        n_papers += 1
        seen: set[str] = set()
        for rec in figs.values():
            sel = str(rec.get("selected", ""))
            if sel:
                fig_counts[sel] += 1
                seen.add(sel)
        for sel in seen:
            paper_counts[sel] += 1

    overused: list[dict[str, Any]] = []
    if n_papers >= 4:
        for arch, cnt in paper_counts.most_common():
            if arch in ignore_set:
                continue
            share = cnt / n_papers
            if share > max_paper_share:
                overused.append({
                    "archetype": arch,
                    "papers": cnt,
                    "n_papers": n_papers,
                    "share": round(share, 3),
                    "advice": (
                        f"'{arch}' appears in {cnt}/{n_papers} papers ({share * 100:.0f}% > {max_paper_share * 100:.0f}% cap). "
                        "Swap excess occurrences into diverse alternatives (paired_estimation, shift_span, editorial_slope, "
                        "volcano, tornado_delta, ridgeline, distribution_stack, bubble_matrix, radar_profile, treemap)."
                    ),
                })

    return {
        "ok": len(overused) == 0,
        "n_papers": n_papers,
        "unique_archetypes": len(fig_counts),
        "paper_counts": dict(paper_counts),
        "figure_counts": dict(fig_counts),
        "overused": overused,
    }
