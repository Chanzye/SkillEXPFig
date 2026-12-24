"""Unified catalog interface over the full 72-chart & 16-layout template libraries."""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent
ASSETS_DIR = SKILL_ROOT / "assets"
CHART_LIBRARY_PATH = ASSETS_DIR / "chart_library.json"
LAYOUT_LIBRARY_PATH = ASSETS_DIR / "layout_library.json"

# Direct mapping from 72-chart catalog IDs to first-class figkit primitives.
# Any catalog chart ID not in this map is directly supported via `figkit.compose_panels(...)` + `figkit.kernels`.
CATALOG_TO_PRIMITIVE: dict[str, str] = {
    # Curves, scaling & diagnostics
    "line_budget": "curve_grid",
    "scaling": "curve_grid",
    "area": "curve_grid",
    "step": "curve_grid",
    "roc": "diagnostic_curves",
    "precision_recall": "diagnostic_curves",
    "calibration": "diagnostic_curves",
    "ecdf": "diagnostic_curves",
    "ccdf": "diagnostic_curves",
    "performance_profile": "diagnostic_curves",
    "survival": "diagnostic_curves",
    "decision_curve": "diagnostic_curves",
    # Matrices, heatmaps & small multiples
    "heatmap": "annotated_heatmap",
    "metric_tile": "annotated_heatmap",
    "small_multiples": "small_multiples",
    "grouped_bar": "small_multiples",
    "bar_line_combo": "dual_track",
    # Frontiers & tradeoffs
    "tradeoff_scatter": "budget_frontier",
    "bandwidth_latency": "budget_frontier",
    # Intervals, attribution & change
    "dot_interval": "forest_ci",
    "delta_plot": "tornado_delta",
    "stem": "tornado_delta",
    "waterfall": "waterfall",
    "paired_dumbbell": "shift_span",
    "estimation_plot": "paired_estimation",
    "rank_trajectory": "bump_ribbon",
    "rank_cd": "rank_arcs",
    # Composition, hierarchy & flow
    "pie": "composition_ring",
    "stacked_outcomes": "composition_ring",
    "sunburst": "composition_ring",
    "treemap": "treemap",
    "upset": "upset",
    "funnel": "nested_zoom",
    "mosaic": "marimekko",
    "sankey": "exchange_flow",
    "participant_flow": "exchange_flow",
    # Radial, distribution & distinctive studios
    "radar": "radar_profile",
    "polar": "radar_profile",
    "parallel_coordinates": "parallel_profile",
    "bubble": "bubble_matrix",
    "volcano": "volcano",
    "violin": "violin_box",
    "boxen": "violin_box",
    "strip": "violin_box",
    "distribution": "violin_box",
    "ridgeline": "ridgeline",
    "raincloud": "distribution_stack",
    "tail_quantile": "distribution_stack",
    "joint_plot": "joint_contour",
    "binned_density": "joint_contour",
    "contour": "joint_contour",
    "roofline": "system_profile",
    "timeline": "system_profile",
}

# Exact family -> visual sheet mapping aligned with assets/chart_library.json family keys.
FAMILY_SHEETS: dict[str, list[str]] = {
    "spread": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/primitives_uncertainty.png", "references/sheets/atlas-distributions.png"],
    "distribution_comparison": ["references/sheets/primitives_atlas_studio.png", "references/sheets/primitives_distinctive_studio.png", "references/sheets/atlas-distributions.png"],
    "distribution_shape": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/atlas-distributions.png"],
    "distribution_tail": ["references/sheets/primitives_curves_matrix.png", "references/sheets/primitives_uncertainty.png"],
    "dense_relationship": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/atlas-distributions.png"],
    "field": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/atlas-performance.png"],
    "set_overlap": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/primitives_hierarchy.png"],
    "effect_significance": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/primitives_attribution_breakdown.png"],
    "hierarchical_composition": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/primitives_hierarchy.png"],
    "composition": ["references/sheets/primitives_attribution_breakdown.png", "references/sheets/primitives_hierarchy.png"],
    "contingency": ["references/sheets/primitives_hierarchy.png", "references/sheets/atlas-changes.png"],
    "multivariate_profile": ["references/sheets/primitives_atlas_studio.png", "references/sheets/primitives_distinctive_studio.png"],
    "multivariate_relationship": ["references/sheets/primitives_distinctive_studio.png", "references/sheets/primitives_curves_matrix.png"],
    "matrix": ["references/sheets/primitives_curves_matrix.png", "references/sheets/atlas-performance.png"],
    "classifier_evaluation": ["references/sheets/primitives_curves_matrix.png", "references/sheets/atlas-performance.png"],
    "decision_evaluation": ["references/sheets/primitives_curves_matrix.png", "references/sheets/atlas-performance.png"],
    "multi_task_performance": ["references/sheets/primitives_curves_matrix.png", "references/sheets/atlas-performance.png"],
    "additive_change": ["references/sheets/primitives_attribution_breakdown.png", "references/sheets/atlas-changes.png"],
    "reference_change": ["references/sheets/primitives_attribution_breakdown.png", "references/sheets/primitives_change_flow.png"],
    "paired_change": ["references/sheets/primitives_atlas_studio.png", "references/sheets/primitives_change_flow.png"],
    "ranking": ["references/sheets/primitives_attribution_breakdown.png", "references/sheets/primitives_matrix_ribbon.png"],
    "rank_change": ["references/sheets/primitives_matrix_ribbon.png", "references/sheets/atlas-changes.png"],
    "multi_task_rank": ["references/sheets/primitives_matrix_ribbon.png", "references/sheets/atlas-changes.png"],
    "tradeoff": ["references/sheets/primitives_frontier_dual.png", "references/sheets/primitives_curves_matrix.png"],
    "trend": ["references/sheets/primitives_curves_matrix.png", "references/sheets/primitives_frontier_dual.png"],
    "trend_composition": ["references/sheets/primitives_curves_matrix.png", "references/sheets/atlas-systems.png"],
    "within_group": ["references/sheets/primitives_curves_matrix.png", "references/sheets/primitives_matrix_ribbon.png"],
    "group_comparison": ["references/sheets/primitives_curves_matrix.png", "references/sheets/primitives_distinctive_studio.png"],
    "flow": ["references/sheets/primitives_change_flow.png", "references/sheets/primitives_atlas_studio.png"],
    "directional": ["references/sheets/primitives_atlas_studio.png", "references/sheets/atlas-radial.png"],
    "system_bound": ["references/sheets/primitives_atlas_studio.png", "references/sheets/atlas-performance.png"],
    "system_scaling": ["references/sheets/primitives_curves_matrix.png", "references/sheets/atlas-performance.png"],
    "temporal_execution": ["references/sheets/primitives_atlas_studio.png", "references/sheets/atlas-systems.png"],
}

RELATION_TO_INTENTS: dict[str, tuple[str, ...]] = {
    "budget_tradeoff": ("tradeoff", "budget", "pareto", "frontier", "cost", "scaling"),
    "nested_subset": ("composition", "part-to-whole", "funnel", "hierarchy", "flow"),
    "unequal_buckets": ("composition", "proportion", "mosaic", "bucket"),
    "multi_metric_compare": ("comparison", "multi-metric", "profile", "matrix", "heatmap", "radar"),
    "rank_evolution": ("ranking", "rank", "trajectory", "order"),
    "before_after_shift": ("change", "paired", "difference", "shift", "before-after"),
    "conserved_transition": ("flow", "transition", "allocation", "sankey", "chord"),
    "interval_contrast": ("uncertainty", "interval", "effect", "confidence", "forest"),
    "dual_scale_outcome": ("tradeoff", "comparison", "waterfall", "ablation", "dual"),
    "perturbation_drop": ("change", "delta", "waterfall", "ablation", "sensitivity"),
    "scaling_curve": ("trend", "scaling", "budget", "curve", "trajectory", "sensitivity"),
    "distribution_compare": ("distribution", "density", "quantile", "tail", "spread"),
    "system_profile": ("systems", "latency", "roofline", "timeline", "profile", "diagnostic"),
    "matrix_grid": ("matrix", "heatmap", "grid", "correlation", "confusion", "contour"),
    "diagnostic_curve": ("roc", "precision", "calibration", "ecdf", "diagnostic", "classification"),
    "composition_share": ("composition", "part-to-whole", "share", "breakdown", "variance", "proportion"),
}


@lru_cache(maxsize=1)
def load_chart_library() -> dict[str, Any]:
    if not CHART_LIBRARY_PATH.exists():
        return {"charts": []}
    return json.loads(CHART_LIBRARY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_layout_library() -> dict[str, Any]:
    if not LAYOUT_LIBRARY_PATH.exists():
        return {"layouts": []}
    return json.loads(LAYOUT_LIBRARY_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def chart_index() -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in load_chart_library().get("charts", []) if isinstance(c, dict) and c.get("id")}


@lru_cache(maxsize=1)
def layout_index() -> dict[str, dict[str, Any]]:
    return {l["id"]: l for l in load_layout_library().get("layouts", []) if isinstance(l, dict) and l.get("id")}


def sheets_for_chart(chart_id: str) -> list[str]:
    entry = chart_index().get(chart_id)
    fam = str(entry.get("family", "")).lower() if entry else ""
    sheets = list(FAMILY_SHEETS.get(fam, []))
    # Filter to sheets that actually exist on disk
    valid = [s for s in sheets if (SKILL_ROOT / s).exists()]
    if not valid:
        for fallback in (
            "references/sheets/primitives_curves_matrix.png",
            "references/sheets/primitives_attribution_breakdown.png",
            "references/sheets/primitives_atlas_studio.png",
            "references/sheets/atlas-changes.png",
        ):
            if (SKILL_ROOT / fallback).exists():
                valid.append(fallback)
                break
    return valid


def get_chart(chart_id: str) -> dict[str, Any]:
    idx = chart_index()
    if chart_id not in idx:
        raise ValueError(f"Unknown catalog chart '{chart_id}'. Use figctl.py catalog --list-charts to inspect all {len(idx)} charts.")
    entry = dict(idx[chart_id])
    mapped = CATALOG_TO_PRIMITIVE.get(chart_id)
    entry["figkit_primitive"] = f"figkit.draw_{mapped}" if mapped else "figkit.compose_panels"
    entry["mapped_primitive_id"] = mapped
    entry["visual_sheets"] = sheets_for_chart(chart_id)
    return entry


def get_layout(layout_id: str) -> dict[str, Any]:
    idx = layout_index()
    if layout_id not in idx:
        raise ValueError(f"Unknown layout '{layout_id}'. Available layouts: {', '.join(sorted(idx))}")
    return dict(idx[layout_id])


def list_charts(*, family: str | None = None, query: str | None = None, direct_only: bool = False) -> list[dict[str, Any]]:
    q = (query or "").strip().lower()
    fam = (family or "").strip().lower()
    out = []
    for cid, c in chart_index().items():
        if fam and str(c.get("family", "")).lower() != fam:
            continue
        mapped = CATALOG_TO_PRIMITIVE.get(cid)
        if direct_only and not mapped:
            continue
        if q:
            hay = " ".join(
                [
                    cid,
                    str(c.get("name", "")),
                    str(c.get("family", "")),
                    str(c.get("question", "")),
                    " ".join(str(x) for x in c.get("intents", [])),
                    " ".join(str(x) for x in c.get("aliases", [])),
                ]
            ).lower()
            if q not in hay:
                continue
        out.append(
            {
                "id": cid,
                "name": c.get("name", cid),
                "family": c.get("family", ""),
                "question": c.get("question", ""),
                "intents": c.get("intents", []),
                "renderer": f"figkit.draw_{mapped}" if mapped else "figkit.compose_panels",
                "mapped_primitive_id": mapped,
            }
        )
    return out


def list_layouts(*, query: str | None = None) -> list[dict[str, Any]]:
    q = (query or "").strip().lower()
    out = []
    for lid, l in layout_index().items():
        if q:
            hay = " ".join([lid, str(l.get("name", "")), str(l.get("reader_question", "")), str(l.get("construction", ""))]).lower()
            if q not in hay:
                continue
        out.append(
            {
                "id": lid,
                "name": l.get("name", lid),
                "reader_question": l.get("reader_question", ""),
                "axis_policy": l.get("axis_policy", ""),
                "compatible_chart_roles": l.get("compatible_chart_roles", []),
            }
        )
    return out


def recommend_catalog_charts(relation: str, *, limit: int = 8) -> list[dict[str, Any]]:
    """Return matching entries from the full 72-chart catalog for a scientific relation."""
    keywords = RELATION_TO_INTENTS.get(relation, (relation.replace("_", " "),))
    scored: list[tuple[int, str, dict[str, Any]]] = []
    for cid, c in chart_index().items():
        hay = " ".join(
            [
                cid,
                str(c.get("name", "")),
                str(c.get("family", "")),
                str(c.get("question", "")),
                " ".join(str(x) for x in c.get("intents", [])),
                " ".join(str(x) for x in c.get("aliases", [])),
            ]
        ).lower()
        score = sum(2 if kw in cid or kw in str(c.get("family", "")).lower() else 1 for kw in keywords if kw in hay)
        if score > 0:
            mapped = CATALOG_TO_PRIMITIVE.get(cid)
            scored.append(
                (
                    score + (1 if mapped else 0),
                    cid,
                    {
                        "id": cid,
                        "name": c.get("name", cid),
                        "family": c.get("family", ""),
                        "question": c.get("question", ""),
                        "renderer": f"figkit.draw_{mapped}" if mapped else "figkit.compose_panels",
                        "mapped_primitive_id": mapped,
                    },
                )
            )
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [item for _, _, item in scored[:limit]]
