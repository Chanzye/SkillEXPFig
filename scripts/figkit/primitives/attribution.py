"""Attribution, confidence interval, cumulative decomposition, and composition breakdown primitives."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import matplotlib as mpl
from matplotlib.colors import to_rgba
from matplotlib.patches import Wedge
import matplotlib.pyplot as plt
import numpy as np

from ..geometry import assess_distribution, dist_from_axes, resolve_figure_height
from ..kernels import gaussian_kde_1d
from ..palette import pair_contrast
from ..style import GLASS, INK, MUTED, PAPER, PaperStyle, blend, glass
from .canvas import RenderResult, _clamp_anchors, _txt, editorial_canvas, fmt_signed


def draw_forest_ci(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    reference: float = 0.0,
    variant: str = "slab",  # "slab" | "halfeye" | "lollipop" | "classic"
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Effect size (95% CI)",
    fmt: str = ".2f",
    show_table: bool = True,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Publication-grade grouped horizontal interval plot — modern capless editorial styles (zero TIE-fighter caps).

    Variants:
      - 'slab' (default): sleek two-tier translucent 95% confidence capsule + crisp 50% inner core + central dot
      - 'halfeye': ggdist/Nature half-eye density bell (from empirical `samples` or split-normal CI) over capless base
      - 'lollipop': zero-anchored translucent bar + slender capless 95% CI whisker
      - 'classic': ultra-clean capless horizontal whisker + point marker

    Use SPARINGLY across a multi-paper portfolio (<= 20% of papers) — prefer paired_estimation,
    shift_span, editorial_slope, volcano, tornado_delta, ridgeline, or bubble_matrix when raw pairs,
    before/after levels, or many slices exist.

    Each group dict:
      - label: group header (optional if single flat group)
      - items: list of {label, estimate, low, high, inner_low?, inner_high?, samples?, color?, focus?}
    """
    if variant not in ("slab", "halfeye", "lollipop", "classic"):
        raise ValueError("variant must be 'slab', 'halfeye', 'lollipop', or 'classic'")
    if not groups:
        raise ValueError("groups cannot be empty")
    rows: list[dict[str, Any]] = []
    for gi, g in enumerate(groups):
        items = g.get("items", [])
        if not items:
            raise ValueError("Empty group in draw_forest_ci")
        if len(groups) > 1 and g.get("label"):
            rows.append({"kind": "header", "label": str(g["label"]), "group_idx": gi})
        for it in items:
            lo, est, hi = float(it["low"]), float(it["estimate"]), float(it["high"])
            if not (np.isfinite([lo, est, hi]).all() and lo <= est <= hi):
                raise ValueError(f"Invalid CI for '{it.get('label')}': [{lo}, {est}, {hi}]")
            sig = (lo > reference) or (hi < reference)
            rows.append({
                "kind": "item",
                "label": str(it["label"]),
                "low": lo,
                "estimate": est,
                "high": hi,
                "inner_low": float(it["inner_low"]) if "inner_low" in it else (est - 0.344 * (est - lo)),
                "inner_high": float(it["inner_high"]) if "inner_high" in it else (est + 0.344 * (hi - est)),
                "samples": it.get("samples"),
                "sig": sig,
                "focus": bool(it.get("focus", False)),
                "color": it.get("color") or (style.colors[0] if est >= reference else style.colors[1]),
                "group_idx": gi,
            })

    n_rows = len(rows)
    default_aspect = "1:1" if (n_rows >= 10 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        max_lbl = max(len(r["label"]) for r in rows)
        left_m = min(max(62.0, max_lbl * 4.5 + 14.0), w_pt * 0.34)
        right_m = 94.0 if show_table else 16.0
        top_m = 34.0 if (title or right_note) else 24.0
        bot_m = 32.0

        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, bot_m, right_m, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="x", keep_left=False)

        item_rows = [r for r in rows if r["kind"] == "item"]
        x_lo = min(min(r["low"] for r in item_rows), reference)
        x_hi = max(max(r["high"] for r in item_rows), reference)
        span = max(x_hi - x_lo, 1e-6)
        pad_x = 0.14 if variant == "halfeye" else 0.12
        ax.set_xlim(x_lo - pad_x * span, x_hi + pad_x * span)
        ax.set_ylim(-0.7, n_rows - (0.08 if variant == "halfeye" else 0.3))

        ref_ln = ax.axvline(reference, color=INK, lw=0.82, linestyle=(0, (3.2, 2.2)), zorder=2)
        ref_ln._pmf_is_grid = True

        ys = np.arange(n_rows - 1, -1, -1, dtype=float)
        anchors: list[tuple[float, float]] = []
        tick_y, tick_lbl = [], []

        for y, r in zip(ys, rows):
            if r["kind"] == "header":
                ax.axhspan(y - 0.45, y + 0.45, facecolor=to_rgba(MUTED, 0.065), edgecolor="none", zorder=0.5)
                ax.text(-0.02, y, r["label"], transform=ax.get_yaxis_transform(), ha="right", va="center",
                        **_txt(style, "label", color=INK, bold=True))
                continue

            col = r["color"]
            sig = r["sig"]
            lo, est, hi = r["low"], r["estimate"], r["high"]
            ink_c = col if sig else MUTED

            if variant == "slab":
                # Two-tier capless translucent 95% capsule + crisp 50% inner core (zero TIE-fighter caps)
                ax.plot([lo, hi], [y, y], color=to_rgba(ink_c, 0.26 if sig else 0.18),
                        lw=6.0 if sig else 4.6, solid_capstyle="round", zorder=3)
                ax.plot([r["inner_low"], r["inner_high"]], [y, y], color=ink_c,
                        lw=2.15 if sig else 1.45, solid_capstyle="round", zorder=4.5)
            elif variant == "halfeye":
                # Smooth half-eye density dome above capless 95% confidence baseline
                w_ci = max(hi - lo, span * 0.008)
                samples = r.get("samples")
                if samples is not None and len(samples) >= 4:
                    arr_s = np.asarray(samples, dtype=float)
                    gx = np.linspace(float(arr_s.min()) - 0.08 * w_ci, float(arr_s.max()) + 0.08 * w_ci, 80)
                    dens = gaussian_kde_1d(gx, arr_s)
                else:
                    s_l = max((est - lo) / 1.96, w_ci * 0.08)
                    s_r = max((hi - est) / 1.96, w_ci * 0.08)
                    gx = np.linspace(lo - 0.10 * w_ci, hi + 0.10 * w_ci, 80)
                    z = np.where(gx < est, (gx - est) / s_l, (gx - est) / s_r)
                    dens = np.exp(-0.5 * (z ** 2))
                dy = 0.50 * dens / max(float(dens.max()), 1e-9)
                ax.fill_between(gx, y, y + dy, facecolor=to_rgba(ink_c, 0.34 if sig else 0.16),
                                edgecolor="none", zorder=3)
                ax.plot(gx, y + dy, color=ink_c, lw=0.82 if sig else 0.65, zorder=3.6)
                ax.plot([lo, hi], [y, y], color=ink_c, lw=1.45 if sig else 1.0, solid_capstyle="round", zorder=4.5)
            elif variant == "lollipop":
                # Zero-anchored translucent magnitude bar + sleek capless CI whisker
                ax.barh(y, est - reference, left=reference, height=0.46,
                        facecolor=to_rgba(ink_c, 0.28 if sig else 0.13), edgecolor="none", zorder=2.5)
                ax.plot([lo, hi], [y, y], color=ink_c, lw=1.55 if sig else 1.05, solid_capstyle="round", zorder=4.5)
            else:  # classic (still capless for crisp editorial silhouette)
                ax.plot([lo, hi], [y, y], color=ink_c, lw=1.65 if sig else 1.10, solid_capstyle="round", zorder=4)

            # Point estimate
            ax.scatter(
                [est], [y], s=36 if r["focus"] else 28,
                marker="D" if r["focus"] else "o",
                facecolor=col if sig else style.card_bg,
                edgecolor=style.seam_color if sig else col,
                linewidth=0.88, zorder=6,
            )
            anchors.append((est, y))
            tick_y.append(y)
            tick_lbl.append(r["label"])

            if show_table:
                txt_val = f"{fmt_signed(est, fmt)} [{fmt_signed(lo, fmt)}, {fmt_signed(hi, fmt)}]"
                ax.text(1.03, y, txt_val, transform=ax.get_yaxis_transform(), ha="left", va="center",
                        **_txt(style, "tick", color=col if sig else MUTED, bold=sig))

        ax.set_yticks(tick_y)
        ax.set_yticklabels(tick_lbl)
        ax.set_xlabel(x_label)

        if variant in ("slab", "halfeye"):
            leg_entries = [
                {"kind": "patch", "color": to_rgba(style.colors[0], 0.34), "label": "95% CI excludes ref."},
                {"kind": "patch", "color": to_rgba(MUTED, 0.22), "label": "Spans ref."},
            ]
        else:
            leg_entries = [
                {"kind": "line", "color": style.colors[0], "marker": "o", "label": "95% CI excludes ref."},
                {"kind": "line", "color": MUTED, "marker": "o", "mfc": style.card_bg, "label": "Spans ref."},
            ]
        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="forest_ci",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"forest": d_rep},
            meta={
                "variant": variant,
                "n_items": len(item_rows),
                "n_groups": len(groups),
                "aspect": matched_aspect,
                "aspect_ratio": round(style.width_in / h_in, 4),
            },
        )


def draw_waterfall(
    steps: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    start_value: float = 0.0,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Value",
    fmt: str = ".1f",
    lower_is_better: bool = False,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Horizontal cumulative bridge / waterfall chart decomposing Baseline -> deltas -> Subtotals -> Final.

    Each step dict:
      - label: row name (e.g., 'Baseline', 'Cache', 'Pruning', 'Final')
      - delta: signed float step change, OR None / total=True for an anchor total bar from 0
      - value: optional explicit anchor value for first/total row (otherwise cumulative sum)
    """
    if not steps:
        raise ValueError("steps cannot be empty")
    n = len(steps)
    default_aspect = "1:1" if (n >= 9 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    # Compute exact cumulative levels
    cur = float(start_value)
    records = []
    for i, st in enumerate(steps):
        is_total = bool(st.get("total", False)) or (st.get("delta") is None)
        if is_total:
            if "value" in st and st["value"] is not None:
                cur = float(st["value"])
            records.append({"label": str(st["label"]), "kind": "total", "x0": 0.0, "x1": cur, "val": cur})
        else:
            d = float(st["delta"])
            nxt = cur + d
            records.append({"label": str(st["label"]), "kind": "delta", "x0": cur, "x1": nxt, "delta": d, "val": nxt})
            cur = nxt

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        max_lbl = max(len(r["label"]) for r in records)
        left_m = min(max(58.0, max_lbl * 4.8 + 14.0), w_pt * 0.30)
        top_m = 34.0 if (title or right_note) else 26.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, 32.0, 26.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="x", keep_left=False)

        all_x = [v for r in records for v in (r["x0"], r["x1"])]
        x_min = min(0.0, min(all_x))
        x_max = max(all_x)
        span = max(x_max - x_min, 1e-6)
        ax.set_xlim(x_min - (0.12 * span if x_min < 0 else 0.0), x_max + 0.16 * span)
        ax.set_ylim(-0.65, n - 0.35)

        good_col = style.colors[0]
        bad_col = style.colors[1]
        total_col = style.colors[2] if len(style.colors) > 2 else INK
        ys = np.arange(n - 1, -1, -1, dtype=float)
        anchors: list[tuple[float, float]] = []

        for idx, (y, r) in enumerate(zip(ys, records)):
            bar_h = 0.62
            if r["kind"] == "total":
                ax.barh(y, r["x1"], left=0.0, height=bar_h, facecolor=glass(total_col, "hero"),
                        edgecolor="none", zorder=3)
                txt = format(r["val"], fmt)
                if abs(r["x1"]) > span * 0.18:
                    ax.text(r["x1"] - span * 0.025, y, txt, ha="right", va="center",
                            **_txt(style, "tick", color="#FFFFFF", on=total_col, bold=True))
                else:
                    ax.text(r["x1"] + span * 0.02, y, txt, ha="left", va="center",
                            **_txt(style, "tick", color=total_col, bold=True))
            else:
                d = r["delta"]
                is_good = (d < 0) if lower_is_better else (d > 0)
                col = good_col if is_good else bad_col
                left_x = min(r["x0"], r["x1"])
                width_x = abs(r["x1"] - r["x0"])
                ax.barh(y, width_x, left=left_x, height=bar_h, facecolor=glass(col, "fill"),
                        edgecolor="none", zorder=3)
                txt = fmt_signed(d, fmt)
                if d >= 0:
                    ax.text(r["x1"] + span * 0.018, y, txt, ha="left", va="center",
                            **_txt(style, "tick", color=col, bold=True))
                else:
                    ax.text(r["x1"] - span * 0.018, y, txt, ha="right", va="center",
                            **_txt(style, "tick", color=col, bold=True))

            # Connector rule to next step
            if idx < n - 1:
                cx = r["x1"]
                conn = ax.plot([cx, cx], [y - bar_h / 2.0, ys[idx + 1] + bar_h / 2.0],
                               color=MUTED, lw=0.72, linestyle=(0, (2.0, 1.8)), zorder=2)[0]
                conn._pmf_is_grid = True
            anchors.append((r["x1"], y))

        ax.set_yticks(ys)
        ax.set_yticklabels([r["label"] for r in records])
        for tl, r in zip(ax.get_yticklabels(), records):
            if r["kind"] == "total":
                tl.set_fontweight("bold")
                tl.set_color(INK)
        ax.set_xlabel(x_label)

        leg_entries = [
            {"kind": "patch", "color": glass(total_col, "hero"), "label": "Baseline / Total"},
            {"kind": "patch", "color": glass(good_col, "fill"), "label": "Improvement" if lower_is_better else "Gain (+)"},
            {"kind": "patch", "color": glass(bad_col, "fill"), "label": "Overhead" if lower_is_better else "Drop (−)"},
        ]
        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="waterfall",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"waterfall": d_rep},
            meta={"n_steps": n, "final_value": cur, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_tornado_delta(
    items: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Signed change vs. baseline",
    fmt: str = ".2f",
    suffix: str = "",
    sort_by_delta: bool = False,
    lollipop: bool = False,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Diverging horizontal Tornado / Lollipop attribution chart centered cleanly on zero.

    Each item dict: {label, delta, low?, high?, focus?, color?}
    """
    if not items:
        raise ValueError("items cannot be empty")
    rows = [dict(it) for it in items]
    if sort_by_delta:
        rows.sort(key=lambda r: float(r["delta"]), reverse=True)
    n = len(rows)
    default_aspect = "1:1" if (n >= 10 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        max_lbl = max(len(str(r["label"])) for r in rows)
        left_m = min(max(60.0, max_lbl * 4.6 + 14.0), w_pt * 0.34)
        top_m = 34.0 if (title or right_note) else 26.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, 32.0, 24.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="x", keep_left=False)

        vals = [float(r["delta"]) for r in rows]
        lo_all = min([0.0] + vals + [float(r["low"]) for r in rows if "low" in r])
        hi_all = max([0.0] + vals + [float(r["high"]) for r in rows if "high" in r])
        span = max(hi_all - lo_all, 1e-6)
        ax.set_xlim(lo_all - 0.18 * span, hi_all + 0.18 * span)
        ax.set_ylim(-0.65, n - 0.35)

        zero_ln = ax.axvline(0.0, color=INK, lw=0.88, zorder=4)
        zero_ln._pmf_is_grid = True

        ys = np.arange(n - 1, -1, -1, dtype=float)
        pos_col, neg_col = style.colors[0], style.colors[1]
        anchors: list[tuple[float, float]] = []

        for y, r in zip(ys, rows):
            d = float(r["delta"])
            is_focus = bool(r.get("focus", False))
            col = r.get("color") or (pos_col if d >= 0 else neg_col)
            if lollipop:
                ax.plot([0.0, d], [y, y], color=col, lw=1.45 if is_focus else 1.10, zorder=3)
                ax.scatter([d], [y], s=42 if is_focus else 30, marker="D" if is_focus else "o",
                           facecolor=col, edgecolor=style.seam_color, lw=0.8, zorder=5)
            else:
                ax.barh(y, d, left=0.0, height=0.58,
                        facecolor=glass(col, "hero" if is_focus else "fill"),
                        edgecolor="none", zorder=3)
            if "low" in r and "high" in r:
                ax.plot([float(r["low"]), float(r["high"])], [y, y], color=INK, lw=1.0, zorder=6)

            txt = fmt_signed(d, fmt, suffix)
            tip = float(r["high"]) if (d >= 0 and "high" in r) else (float(r["low"]) if (d < 0 and "low" in r) else d)
            if d >= 0:
                ax.text(tip + span * 0.02, y, txt, ha="left", va="center",
                        **_txt(style, "tick", color=col, bold=is_focus or True))
            else:
                ax.text(tip - span * 0.02, y, txt, ha="right", va="center",
                        **_txt(style, "tick", color=col, bold=is_focus or True))
            anchors.append((d, y))

        ax.set_yticks(ys)
        ax.set_yticklabels([str(r["label"]) for r in rows])
        ax.set_xlabel(x_label)

        leg_entries = [
            {"kind": "patch", "color": glass(pos_col, "fill"), "label": "Positive (+)" },
            {"kind": "patch", "color": glass(neg_col, "fill"), "label": "Negative (−)" },
        ]
        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="tornado_delta",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"tornado": d_rep},
            meta={"n_items": n, "lollipop": lollipop, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_composition_ring(
    rings: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    mode: str = "donut",  # "donut" | "stacked_bar"
    aspect: str | None = None,
    height_in: float | None = None,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Publication-grade Variance / Error / Latency Breakdown Donut Ring(s) or 100% Stacked Composition.

    Each ring / row dict:
      - title: ring header (e.g., '(a) Variance Decomposition')
      - center_value: bold center KPI inside donut (e.g., '100%' or '42.8 ms')
      - center_subtitle: concise line below KPI (e.g., 'Total variance')
      - parts: list of {label, value, color?} (nonnegative values; percentages computed cleanly)
    """
    if mode not in ("donut", "stacked_bar"):
        raise ValueError("mode must be 'donut' or 'stacked_bar'")
    if not rings:
        raise ValueError("rings cannot be empty")

    # Build consistent label -> color mapping across all rings/rows
    part_colors: dict[str, str] = {}
    leg_entries: list[dict[str, Any]] = []
    for r in rings:
        for p in r.get("parts", []):
            lbl = str(p["label"])
            if lbl not in part_colors:
                col = p.get("color") or style.colors[len(part_colors) % len(style.colors)]
                part_colors[lbl] = col
                leg_entries.append({"kind": "patch", "color": glass(col, "hero"), "label": lbl})

    default_aspect = "1:1" if (style.width_in < 4.5 or (mode == "donut" and len(rings) == 1 and style.width_in < 5.0)) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        if mode == "donut":
            fig, ax = editorial_canvas(style, h_in, point_coords=True)
            W, H = style.width_in * 72.0, h_in * 72.0
            n_r = len(rings)
            bot_h = 26.0
            top_h = 26.0 if (title or right_note) else 18.0
            plate_y0 = bot_h + 2.0
            plate_y1 = H - top_h
            style.stage_plate(ax, 8.0, plate_y0, W - 16.0, plate_y1 - plate_y0, radius=7.0, gradient="radial")

            cell_w = (W - 24.0) / n_r
            avail_h = plate_y1 - plate_y0 - 24.0
            outer_r = min(cell_w * 0.33, avail_h * 0.41)
            ring_w = outer_r * 0.38
            cy = plate_y0 + (plate_y1 - plate_y0) * 0.47
            anchors: list[tuple[float, float]] = []

            for ri, r in enumerate(rings):
                cx = 12.0 + (ri + 0.5) * cell_w
                parts = r.get("parts", [])
                vals = [float(p["value"]) for p in parts]
                if not vals or any(v < 0 or not np.isfinite(v) for v in vals) or sum(vals) <= 0:
                    raise ValueError(f"Ring '{r.get('title', ri)}' requires nonnegative finite values summing > 0")
                tot = sum(vals)
                if r.get("title"):
                    ax.text(cx, plate_y1 - 10.0, str(r["title"]), ha="center", va="top",
                            **_txt(style, "panel", color=INK))

                cur_ang = 90.0
                for p, v in zip(parts, vals):
                    frac = v / tot
                    sweep = frac * 360.0
                    a1 = cur_ang - sweep
                    col = part_colors[str(p["label"])]
                    ax.add_patch(Wedge(
                        (cx, cy), outer_r, a1, cur_ang, width=ring_w,
                        facecolor=glass(col, "hero"), edgecolor=style.seam_color, linewidth=0.95, zorder=4,
                    ))
                    mid_rad = np.radians(0.5 * (cur_ang + a1))
                    r_mid = outer_r - 0.5 * ring_w
                    mx = cx + r_mid * np.cos(mid_rad)
                    my = cy + r_mid * np.sin(mid_rad)
                    anchors.append((mx, my))
                    if frac >= 0.085:
                        c_w = pair_contrast("#FFFFFF", col)["contrast"]
                        c_i = pair_contrast(INK, col)["contrast"]
                        t_col = "#FFFFFF" if c_w >= c_i else INK
                        ax.text(mx, my, f"{frac * 100:.0f}%", ha="center", va="center", zorder=6,
                                **_txt(style, "tick", color=t_col, on=col, bold=True))
                    cur_ang = a1

                if r.get("center_value"):
                    cv = ax.text(cx, cy + (4.5 if r.get("center_subtitle") else 0.0), str(r["center_value"]),
                                 ha="center", va="center", zorder=7, **_txt(style, "focus", color=style.colors[0]))
                    if r.get("center_subtitle"):
                        cs = ax.text(cx, cy - 8.5, str(r["center_subtitle"]), ha="center", va="top",
                                     zorder=7, **_txt(style, "tick", color=MUTED))
                        cv._pmf_pair_group = cs._pmf_pair_group = f"donut_{ri}"

            if title:
                ax.text(12.0, H - 9.0, title, ha="left", va="top", **_txt(style, "panel", color=INK))
            if right_note:
                ax.text(W - 12.0, H - 9.0, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
            style.top_key(fig, leg_entries, y=max(0.03, (bot_h * 0.76) / H))

            frame_pt = (12.0, plate_y0, W - 12.0, plate_y1)
            d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=6.0, axes="")
            return RenderResult(
                fig=fig,
                axes={"canvas": ax},
                archetype="composition_ring",
                width_in=style.width_in,
                height_in=h_in,
                panels_dist={"donut": d_rep},
                meta={"mode": "donut", "n_rings": n_r, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
            )

        # mode == "stacked_bar": 100% horizontal stacked composition bars
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        max_lbl = max(len(str(r.get("title", ""))) for r in rings)
        left_m = min(max(58.0, max_lbl * 4.8 + 14.0), w_pt * 0.30)
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, 32.0, 16.0, 36.0), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="x", keep_left=False)
        n = len(rings)
        ys = np.arange(n - 1, -1, -1, dtype=float)
        anchors = []
        for y, r in zip(ys, rings):
            parts = r["parts"]
            tot = sum(float(p["value"]) for p in parts)
            left = 0.0
            for p in parts:
                pct = float(p["value"]) / tot * 100.0
                col = part_colors[str(p["label"])]
                ax.barh(y, pct, left=left, height=0.58, facecolor=glass(col, "hero"),
                        edgecolor=style.seam_color, linewidth=0.9, zorder=3)
                if pct >= 10.0:
                    c_w = pair_contrast("#FFFFFF", col)["contrast"]
                    c_i = pair_contrast(INK, col)["contrast"]
                    t_col = "#FFFFFF" if c_w >= c_i else INK
                    ax.text(left + pct * 0.5, y, f"{pct:.0f}%", ha="center", va="center", zorder=5,
                            **_txt(style, "tick", color=t_col, on=col, bold=True))
                anchors.append((left + pct * 0.5, y))
                left += pct
        ax.set_xlim(0.0, 100.0)
        ax.set_ylim(-0.6, n - 0.4)
        ax.set_yticks(ys)
        ax.set_yticklabels([str(r.get("title", f"Row {i+1}")) for i, r in enumerate(rings)])
        ax.set_xlabel("Share (%)")
        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)
        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="composition_ring",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"stacked_bar": d_rep},
            meta={"mode": "stacked_bar", "n_rows": n, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
