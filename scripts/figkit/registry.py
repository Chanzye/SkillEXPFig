"""Single-source-of-truth registry of 13 editorial primitives, data relations, and choice receipts."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent

RELATIONS: dict[str, str] = {
    "budget_tradeoff":      "Cost, latency, payload, or sensor budget vs. performance / error frontier",
    "nested_subset":        "Parent population -> highlighted subset -> internal breakdown (two denominators)",
    "unequal_buckets":      "Groups with unequal sample sizes n and rates/accuracy (area = events)",
    "multi_metric_compare": "Methods compared across >=3 distinct metrics or two-factor (backbone x method) grids",
    "rank_evolution":       "Same single-factor methods (<=10) ranked across budgets, stages, or dimensions",
    "before_after_shift":   "Paired baseline vs. shifted/transformed/test measurements",
    "conserved_transition": "Paired item-level state transitions with exact retained/lost/gained/failed counts",
    "interval_contrast":    "Grouped point estimates + uncertainty intervals vs. zero or reference",
    "dual_scale_outcome":   "Same items measured on two distinct scales (e.g., score + cost/drop/overflow)",
    "perturbation_drop":    "Clean reference vs. multiple perturbations or independent ablations",
    "scaling_curve":        "Ordered rollout, sensor budget, or training-step trajectories (plateaus/reversals)",
    "distribution_compare": "Raw samples, quantiles, or multimodality across groups",
    "system_profile":       "Concurrency timelines, call stacks, rooflines, or precision-recall curves",
}

PRIMITIVE_REGISTRY: dict[str, dict[str, Any]] = {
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
        "title": "Mirrored / Semi-Circular Radial Intervals",
        "visual_sheets": [
            "references/sheets/primitives_uncertainty.png",
            "references/sheets/mirror.png",
            "references/sheets/atlas-radial.png",
        ],
        "requires": [],
        "min_width_in": 3.2,
        "why_not_boilerplate": (
            "Places matched groups symmetrically around a shared reference ring with a central summary statistic."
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
        "title": "Raincloud / Quantile Fan / System Stack",
        "visual_sheets": [
            "references/sheets/primitives_uncertainty.png",
            "references/sheets/atlas-distributions.png",
            "references/sheets/atlas-systems.png",
            "references/sheets/atlas-performance.png",
        ],
        "requires": [],
        "min_width_in": 3.3,
        "why_not_boilerplate": (
            "Exposes multimodality, tails, quantiles, concurrency peaks, or roofline ceilings from real samples/quantiles."
        ),
    },
}

RELATION_TO_PRIMITIVES: dict[str, list[str]] = {
    "budget_tradeoff":      ["budget_frontier", "dual_track", "editorial_slope"],
    "nested_subset":        ["nested_zoom", "marimekko", "dual_track"],
    "unequal_buckets":      ["marimekko", "nested_zoom", "editorial_slope"],
    "multi_metric_compare": ["metric_matrix", "bump_ribbon", "radial_intervals", "shift_span"],
    "rank_evolution":       ["bump_ribbon", "rank_arcs", "metric_matrix", "editorial_slope"],
    "before_after_shift":   ["editorial_slope", "shift_span", "rank_arcs", "radial_intervals"],
    "conserved_transition": ["exchange_flow", "nested_zoom"],
    "interval_contrast":    ["radial_intervals", "shift_span", "editorial_slope"],
    "dual_scale_outcome":   ["dual_track", "shift_span", "metric_matrix", "budget_frontier"],
    "perturbation_drop":    ["dual_track", "shift_span", "editorial_slope", "radial_intervals"],
    "scaling_curve":        ["editorial_slope", "dual_track", "budget_frontier", "distribution_stack"],
    "distribution_compare": ["distribution_stack", "marimekko", "radial_intervals"],
    "system_profile":       ["distribution_stack", "budget_frontier", "dual_track"],
}


def registry_sha256() -> str:
    payload = json.dumps(PRIMITIVE_REGISTRY, sort_keys=True, ensure_ascii=False).encode("utf-8")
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
    """Return 2-4 data-eligible primitives and exact high-res visual sheets to open."""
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
                    f"{pid} caps at {max_s} series (got n_series={n_series}) to prevent spaghetti crossings; "
                    "use metric_matrix for two-factor (backbone x method) designs or split into <=10 rows."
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

    return {
        "context": {
            "paper_id": paper_id, "fig_id": fig_id, "relation": relation,
            "n_groups": int(n_groups), "n_series": int(n_series),
            "slot_width_in": round(float(slot_width_in), 4),
            "has_ci": bool(has_ci), "has_paired_flow": bool(has_paired_flow), "has_denominators": bool(has_denominators),
        },
        "registry_sha256": registry_sha256(),
        "candidates": candidates,
        "rejected": rejected,
        "next_step": (
            "Open at least one PNG in candidates[*].visual_sheets, then run "
            "`figctl.py pick ... --select <id|custom> --inspected-sheets <png> --reason <why> --out checks/composition_choices.json`."
        ),
    }


def record_choice(
    query: dict[str, Any],
    selected_id: str,
    inspected_sheets: Sequence[str],
    reason: str,
    *,
    rejected_notes: str = "",
) -> dict[str, Any]:
    ctx = query["context"]
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        raise ValueError("Provide a substantive --reason (>=10 chars) tying geometry to the finding")
    sheets = validate_inspected_sheets(inspected_sheets)
    eligible_ids = [c["id"] for c in query["candidates"]]
    rejected_ids = {r["id"]: r["reason"] for r in query["rejected"]}

    if selected_id != "custom":
        if selected_id in rejected_ids:
            raise ValueError(f"Cannot select '{selected_id}': {rejected_ids[selected_id]}")
        if selected_id not in PRIMITIVE_REGISTRY:
            raise ValueError(f"Unknown primitive '{selected_id}'. Use one of {eligible_ids} or 'custom'.")
        shortlist_sheets = {s for c in query["candidates"] for s in c["visual_sheets"]}
        chosen_sheets = set(PRIMITIVE_REGISTRY[selected_id]["visual_sheets"])
        if not (set(sheets) & (chosen_sheets | shortlist_sheets)):
            raise ValueError(
                f"Inspected sheets {sheets} do not include any visual sheet for '{selected_id}' ({sorted(chosen_sheets)})."
            )
    elif not rejected_notes.strip() and eligible_ids:
        raise ValueError(f"When using --select custom, pass --rejected-notes explaining why {eligible_ids} were bypassed.")

    return {
        "paper_id": ctx["paper_id"], "fig_id": ctx["fig_id"], "context": ctx,
        "registry_sha256": query["registry_sha256"],
        "shortlisted_ids": eligible_ids, "selected": selected_id,
        "primitive": f"figkit.{PRIMITIVE_REGISTRY[selected_id]['function']}" if selected_id != "custom" else "custom_editorial_geometry",
        "inspected_sheets": sheets, "reason": reason.strip(), "rejected_notes": rejected_notes.strip(),
    }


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

    for fid, rec in figs.items():
        try:
            all_sheets.update(validate_inspected_sheets(rec.get("inspected_sheets", [])))
        except ValueError as exc:
            errors.append(f"{fid}: {exc}")
        sel = rec.get("selected")
        if sel != "custom" and sel not in PRIMITIVE_REGISTRY:
            errors.append(f"{fid}: unknown selected archetype '{sel}'")
        else:
            archetypes[str(sel)] += 1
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
