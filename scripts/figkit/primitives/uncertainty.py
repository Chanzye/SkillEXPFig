"""Uncertainty & distribution primitives: draw_radial_intervals and draw_distribution_stack."""
from __future__ import annotations

from typing import Any, Mapping, Sequence
import matplotlib as mpl
from matplotlib.colors import to_rgba
import matplotlib.pyplot as plt
import numpy as np

from ..geometry import RadialScale, assess_distribution, dist_from_axes, resolve_figure_height
from ..style import GLASS, GRID, INK, MUTED, PAPER, PaperStyle, blend, glass
from .canvas import RenderResult, _clamp_anchors, _txt, editorial_canvas, fmt_signed


def draw_radial_intervals(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    vmin: float = -6.0,
    vmax: float = 9.0,
    reference: float = 0.0,
    ticks: Sequence[float] = (-3.0, 0.0, 3.0, 6.0, 9.0),
    semicircle: bool = True,
    center_value: str | None = None,
    center_subtitle: str | None = None,
    metric_label: str = "",
    side_labels: tuple[str, str] | None = None,
    legend_entries: Sequence[Mapping[str, Any]] = (),
    grammar_legend: bool = False,
) -> RenderResult:
    """Semi-circular or full-circle radial interval/bar chart around a shared reference ring.

    Supports sweeping 180-deg arches (even for 12-18 paired CIs, recommended for dramatic wedge size),
    per-side top headers (`side_labels`), outer letter codes (`item['code']`), targeted counterexample
    callouts (`item['callout']`), radial spoke dividers, and an optional two-row visual-grammar key.
    """
    if not groups:
        raise ValueError("groups cannot be empty")
    if any(not g.get("items") for g in groups):
        raise ValueError("Empty interval group")
    if any("side" in g for g in groups) and any(g.get("side") not in ("left", "right") for g in groups):
        raise ValueError("Specify sides for all groups or omit them throughout")
    if not np.isfinite([reference, vmin, vmax]).all() or not vmin <= reference <= vmax or vmax <= vmin:
        raise ValueError("vmax must exceed vmin")

    default_aspect = "1:1" if (not semicircle or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        bot_space = 44.0 if (legend_entries and grammar_legend) else (28.0 if (legend_entries or grammar_legend) else 14.0)
        top_space = 34.0
        has_multiline_grp = any("\n" in str(g.get("label", "")) for g in groups)
        if semicircle:
            cx, cy = W * 0.5, bot_space + 12.0
            avail_r = min(W * 0.40, H - bot_space - top_space - (38.0 if has_multiline_grp else 28.0))
        else:
            cx, cy = W * 0.5, bot_space + (H - bot_space - top_space) * 0.5
            avail_r = min(W * 0.36, (H - bot_space - top_space) * (0.37 if has_multiline_grp else 0.40))

        inner_r, outer_r = avail_r * 0.30, avail_r * 0.96
        step = (outer_r - inner_r) / (vmax - vmin)
        r_ref = inner_r + (reference - vmin) * step
        scale = RadialScale((cx, cy), r_ref, step, reference=reference)

        # Subtle rounded architectural stage framing the radial arch with whisper-light dome gradient
        has_top_hdr = bool(metric_label or side_labels)
        plate_y0 = bot_space + 2.0
        plate_y1 = H - (22.0 if has_top_hdr else 6.0)
        if plate_y1 > plate_y0 + 36.0:
            style.stage_plate(ax, 8.0, plate_y0, W - 16.0, plate_y1 - plate_y0, radius=8.0, gradient="radial")

        def _plate_at(px: float, py: float) -> str:
            u = (px - 8.0) / max(W - 16.0, 1.0)
            v = (plate_y1 - py) / max(plate_y1 - plate_y0, 1.0)
            return style.surface_color_at(u, v, plate=True)

        # Subtle neutral slate annulus inside the reference ring (never shares chromatic hero hue with CI wedges!)
        if vmin < reference:
            from matplotlib.patches import Wedge as _Wedge
            t1, t2 = (4.0, 176.0) if semicircle else (0.0, 360.0)
            ax.add_patch(_Wedge(
                (cx, cy), r_ref, t1, t2, width=r_ref - inner_r,
                facecolor=to_rgba(MUTED, 0.052), edgecolor="none", zorder=0.5,
            ))

        arc_grid_col = style.grid_color
        arc_grid_ls = (0, (1.8, 2.2))
        arc_grid_lw = 0.45
        for tv in ticks:
            if vmin <= tv <= vmax:
                is_zero = abs(tv - reference) < 1e-9
                lbl_txt = fmt_signed(tv, ".0f") if not is_zero else "0"
                if semicircle:
                    a1 = scale.arc(ax, 4.0, 82.0, tv, color=INK if is_zero else arc_grid_col,
                                   lw=0.90 if is_zero else arc_grid_lw, linestyle="-" if is_zero else arc_grid_ls)
                    a2 = scale.arc(ax, 98.0, 176.0, tv, color=INK if is_zero else arc_grid_col,
                                   lw=0.90 if is_zero else arc_grid_lw, linestyle="-" if is_zero else arc_grid_ls)
                    if not is_zero:
                        a1._pmf_is_grid = a2._pmf_is_grid = True
                    ty_0 = scale.xy(90.0, tv)[1]
                    if is_zero:
                        bg0 = _plate_at(cx, ty_0)
                        ax.text(cx, ty_0, "0", ha="center", va="center", zorder=9,
                                bbox=dict(facecolor=bg0, edgecolor="none", pad=1.2, alpha=0.92),
                                **_txt(style, "tick", color=INK, on=bg0, bold=True))
                    else:
                        ax.text(cx, ty_0, lbl_txt, ha="center", va="center", zorder=8,
                                **_txt(style, "tick", color=MUTED))
                else:
                    a1 = scale.arc(ax, 100.0, 260.0, tv, color=INK if is_zero else arc_grid_col,
                                   lw=0.78 if is_zero else arc_grid_lw, linestyle="-" if is_zero else arc_grid_ls)
                    a2 = scale.arc(ax, 280.0, 440.0, tv, color=INK if is_zero else arc_grid_col,
                                   lw=0.78 if is_zero else arc_grid_lw, linestyle="-" if is_zero else arc_grid_ls)
                    if not is_zero:
                        a1._pmf_is_grid = a2._pmf_is_grid = True
                    for ang_t in (90.0, 270.0):
                        tx_t, ty_t = scale.xy(ang_t, tv)
                        if is_zero:
                            bg0 = _plate_at(tx_t, ty_t)
                            ax.text(tx_t, ty_t, "0", ha="center", va="center", zorder=9,
                                    bbox=dict(facecolor=bg0, edgecolor="none", pad=1.2, alpha=0.92),
                                    **_txt(style, "tick", color=INK, on=bg0, bold=True))
                        else:
                            ax.text(tx_t, ty_t, lbl_txt, ha="center", va="center", zorder=8,
                                    **_txt(style, "tick", color=MUTED))

        if metric_label:
            ax.text(cx, H - 11.0, metric_label, ha="center", va="center", **_txt(style, "panel", color=INK, on=style.canvas_bg))
        if side_labels:
            ax.text(14.0, H - 11.0, side_labels[0], ha="left", va="center", **_txt(style, "panel", color=INK, on=style.canvas_bg))
            ax.text(W - 14.0, H - 11.0, side_labels[1], ha="right", va="center", **_txt(style, "panel", color=INK, on=style.canvas_bg))

        n_g = len(groups)
        anchors = []
        left_gs = [g for g in groups if g.get("side") == "left"]
        right_gs = [g for g in groups if g.get("side") == "right"]
        if not left_gs and not right_gs:
            mid_i = n_g // 2
            left_gs, right_gs = list(groups[:mid_i]), list(groups[mid_i:])
        spans = []
        spoke_angles = []
        if semicircle:
            # Allocate angular span proportionally to len(group["items"]) with uniform inter-group gaps
            def _alloc_side(gs, a_start: float, a_end: float):
                if not gs:
                    return
                total_deg = abs(a_start - a_end)
                sgn = -1.0 if a_end < a_start else 1.0
                n_gaps = max(len(gs) - 1, 0)
                gap_deg = min(6.5, total_deg * 0.14 / max(n_gaps, 1)) if n_gaps else 0.0
                avail_deg = max(total_deg - n_gaps * gap_deg, 10.0)
                weights = [max(len(g.get("items", [])), 1) for g in gs]
                w_sum = float(sum(weights))
                cur = a_start
                for gi, (g, wt) in enumerate(zip(gs, weights)):
                    span_deg = avail_deg * (wt / w_sum)
                    nxt = cur + sgn * span_deg
                    a_lo_g, a_hi_g = min(cur, nxt), max(cur, nxt)
                    spans.append((g, a_lo_g, a_hi_g))
                    if gi < len(gs) - 1:
                        spoke_angles.append(nxt + sgn * 0.5 * gap_deg)
                        cur = nxt + sgn * gap_deg
            _alloc_side(left_gs, 175.0, 99.0)
            _alloc_side(right_gs, 81.0, 5.0)
        else:
            if left_gs:
                edges = np.linspace(102.0, 258.0, len(left_gs) + 1)
                spoke_angles.extend(edges[1:-1])
                for g, a0, a1 in zip(left_gs, edges[:-1], edges[1:]):
                    spans.append((g, a0 + 3.5, a1 - 3.5))
            if right_gs:
                edges = np.linspace(78.0, -78.0, len(right_gs) + 1)
                spoke_angles.extend(edges[1:-1])
                for g, a0, a1 in zip(right_gs, edges[:-1], edges[1:]):
                    spans.append((g, a1 + 3.5, a0 - 3.5))

        for sa in spoke_angles:
            rad = np.radians(sa)
            ax.plot([cx + inner_r * np.cos(rad), cx + (outer_r + 12.0) * np.cos(rad)],
                    [cy + inner_r * np.sin(rad), cy + (outer_r + 12.0) * np.sin(rad)],
                    color=arc_grid_col, lw=0.45, linestyle=(0, (2, 2.4)), zorder=1)

        r_item_lbl = outer_r + 11.5
        r_grp_arc = outer_r + 22.0
        grp_arc_val = reference + (r_grp_arc - r_ref) / step
        for g, a_lo, a_hi in spans:
            items = g["items"]
            scale.arc(ax, a_lo, a_hi, grp_arc_val, color=INK, lw=0.72)
            mid_a = 0.5 * (a_lo + a_hi)
            r_lbl = r_grp_arc + 11.5
            lx = cx + r_lbl * np.cos(np.radians(mid_a))
            ly = cy + r_lbl * np.sin(np.radians(mid_a))
            ma_norm = mid_a % 360.0
            ha_g = "right" if 102.0 < ma_norm < 258.0 else ("left" if (ma_norm < 78.0 or ma_norm > 282.0) else "center")
            va_g = "bottom" if 20.0 <= ma_norm <= 160.0 else ("top" if 200.0 <= ma_norm <= 340.0 else "center")
            ax.text(lx, ly, g["label"], ha=ha_g, va=va_g,
                    **_txt(style, "label", color=INK, bold=True))

            sub_edges = np.linspace(a_hi, a_lo, len(items) + 1)
            for idx, it in enumerate(items):
                s1, s0 = sub_edges[idx], sub_edges[idx + 1]
                pad_a = min(2.2, (s1 - s0) * 0.18)
                lo, est, hi = float(it["low"]), float(it["estimate"]), float(it["high"])
                col = it.get("color") or style.colors[idx % len(style.colors)]
                if not (vmin <= lo <= hi <= vmax and vmin <= est <= vmax):
                    raise ValueError("Invalid or clipped interval/estimate")
                strong = lo > reference or hi < reference
                if "strong" in it and it["strong"] != strong:
                    raise ValueError("Interval emphasis contradicts reference inclusion")
                fill = glass(col, "hero" if strong else "soft")
                if hi > lo:
                    scale.interval(ax, s0 + pad_a, s1 - pad_a, lo, hi,
                                   facecolor=fill, edgecolor="none", linewidth=0.0, zorder=4)
                    if not strong:
                        scale.arc(ax, s0 + pad_a, s1 - pad_a, lo, color=col, lw=0.68, zorder=4.5)
                        scale.arc(ax, s0 + pad_a, s1 - pad_a, hi, color=col, lw=0.68, zorder=4.5)
                scale.arc(ax, s0 + pad_a, s1 - pad_a, est, color=style.seam_color if strong else col, lw=1.25 if strong else 1.05, zorder=5)
                mid_sub = 0.5 * (s0 + s1)
                anchors.append(scale.xy(mid_sub, est))
                lbl_item = it.get("code") or it.get("label")
                if lbl_item:
                    tx = cx + r_item_lbl * np.cos(np.radians(mid_sub))
                    ty = cy + r_item_lbl * np.sin(np.radians(mid_sub))
                    bg_l = _plate_at(tx, ty)
                    ax.text(tx, ty, lbl_item, ha="center", va="center", zorder=8,
                            bbox=dict(facecolor=bg_l, edgecolor="none", pad=0.7, alpha=0.90),
                            **_txt(style, "tick", color=col, bold=True))
                if it.get("callout"):
                    if est < reference:
                        r_call = max(inner_r * 0.92, r_ref + (lo - reference) * step - 14.0)
                    else:
                        r_call = r_ref + (hi - reference) * step + 13.0
                    ccx = cx + r_call * np.cos(np.radians(mid_sub))
                    ccy = cy + r_call * np.sin(np.radians(mid_sub))
                    bg_c = _plate_at(ccx, ccy)
                    ax.text(ccx, ccy, str(it["callout"]), ha="center", va="center", zorder=9,
                            bbox=dict(facecolor=bg_c, edgecolor="none", pad=0.7, alpha=0.90),
                            **_txt(style, "tick", color=col, bold=True))

        if center_value:
            cy_txt = cy + (inner_r * 0.52 if semicircle else 4.0)
            cv_art = ax.text(cx, cy_txt, center_value, ha="center", va="center", zorder=9,
                             **_txt(style, "focus", color=style.colors[0]))
            if center_subtitle:
                cs_art = ax.text(cx, cy_txt - 15.0, center_subtitle, ha="center", va="top", zorder=9,
                                 **_txt(style, "tick", color=MUTED))
                cv_art._pmf_pair_group = cs_art._pmf_pair_group = f"radc_{id(cv_art)}"

        if legend_entries and grammar_legend:
            style.top_key(fig, legend_entries, y=min(0.24, (bot_space - 2.0) / H))
            g_entries = [
                {"kind": "patch", "color": glass(style.colors[0], "hero"), "edgecolor": "none", "label": "95% CI excludes 0"},
                {"kind": "patch", "color": glass(style.colors[0], "soft"), "edgecolor": to_rgba(style.colors[0], 0.45), "label": "Includes 0"},
                {"kind": "line", "color": INK, "label": "Point estimate"},
            ]
            style.top_key(fig, g_entries, y=max(0.03, (bot_space * 0.46) / H))
        elif legend_entries:
            style.top_key(fig, legend_entries, y=max(0.04, (bot_space - 3.0) / H))
        elif grammar_legend:
            g_entries = [
                {"kind": "patch", "color": glass(style.colors[0], "hero"), "edgecolor": "none", "label": "95% CI excludes 0"},
                {"kind": "patch", "color": glass(style.colors[0], "soft"), "edgecolor": to_rgba(style.colors[0], 0.45), "label": "Includes 0"},
                {"kind": "line", "color": INK, "label": "Point estimate"},
            ]
            style.top_key(fig, g_entries, y=max(0.04, (bot_space - 3.0) / H))

        frame_pt = (cx - outer_r, max(2.0, cy - (0.0 if semicircle else outer_r)), cx + outer_r, cy + outer_r)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=6.0, axes="")
        return RenderResult(
            fig=fig, axes={"canvas": ax}, archetype="radial_intervals",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"radial": d_rep},
            meta={"n_groups": n_g, "semicircle": semicircle, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_distribution_stack(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    mode: str = "raincloud",
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Value",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Clean editorial distribution comparisons ('raincloud' or 'quantile_fan')."""
    if mode not in ("raincloud", "quantile_fan"):
        raise ValueError("mode must be 'raincloud' or 'quantile_fan'")
    if not groups:
        raise ValueError("groups cannot be empty")

    default_aspect = "1:1" if (style.width_in < 4.5 or (mode == "raincloud" and len(groups) >= 5)) else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        top_m = 36 if (title or right_note) else 20
        left_m = 68 if mode == "raincloud" else 42
        right_m = 36 if mode == "quantile_fan" else 18
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, 34, right_m, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])

        anchors = []
        if mode == "raincloud":
            style.style_axis(ax, grid="x", keep_left=False)
            n = len(groups)
            all_s = [float(v) for g in groups for v in g["samples"]]
            if not np.isfinite(all_s).all() or any(len(g["samples"]) == 0 for g in groups):
                raise ValueError("Expected nonempty finite samples for every group")
            lo, hi = min(all_s), max(all_s)
            span = max(hi - lo, 1e-6)
            grid_x = np.linspace(lo - 0.1 * span, hi + 0.1 * span, 160)
            rng = np.random.default_rng(0)
            ys = list(range(n - 1, -1, -1))
            for idx, (y, g) in enumerate(zip(ys, groups)):
                arr = np.asarray(g["samples"], dtype=float)
                col = g.get("color") or style.colors[idx % len(style.colors)]
                std = float(np.std(arr, ddof=1)) if len(arr) > 1 else span * 0.1
                bw = max(1.06 * std * (len(arr) ** (-0.2)), span * 0.03)
                dens = np.mean(np.exp(-0.5 * ((grid_x[:, None] - arr[None, :]) / bw) ** 2), axis=1)
                dens = dens / max(dens.max(), 1e-9) * 0.36
                ax.fill_between(grid_x, y + 0.04, y + 0.04 + dens, facecolor=to_rgba(col, 0.26),
                                edgecolor=col, linewidth=0.80, zorder=3)
                q25, q50, q75 = np.percentile(arr, [25, 50, 75])
                ax.plot([q25, q75], [y - 0.08, y - 0.08], color=col, linewidth=2.3, solid_capstyle="butt", zorder=5)
                ax.scatter([q50], [y - 0.08], s=24, color=style.card_bg, edgecolor=col, linewidth=0.88, zorder=6)
                sc_cloud = ax.scatter(arr, y + rng.uniform(-0.26, -0.15, size=len(arr)), s=9, color=col, alpha=0.55, edgecolor="none", zorder=4)
                sc_cloud._pmf_sample_cloud = True
                anchors.append((q50, y - 0.08))
            ax.set_yticks(ys)
            ax.set_yticklabels([f"{g['label']}\n(n={len(g['samples'])})" for g in groups])
            ax.set_ylim(-0.55, n - 0.35)
            ax.set_xlabel(x_label)
        else:
            style.style_axis(ax, grid="y", keep_left=None)
            col = style.colors[0]
            xs = [float(g["x"]) for g in groups]
            p10 = [float(g["p10"]) for g in groups]
            p25 = [float(g["p25"]) for g in groups]
            p50 = [float(g["p50"]) for g in groups]
            p75 = [float(g["p75"]) for g in groups]
            p90 = [float(g["p90"]) for g in groups]
            q = np.array([p10, p25, p50, p75, p90])
            if not np.isfinite(q).all() or (np.diff(q, axis=0) < 0).any() or not np.isfinite(xs).all() or (np.diff(xs) <= 0).any():
                raise ValueError("Require finite ordered quantiles and increasing x")
            ax.fill_between(xs, p10, p90, facecolor=to_rgba(col, 0.14), edgecolor="none", zorder=2)
            ax.fill_between(xs, p25, p75, facecolor=to_rgba(col, 0.30), edgecolor="none", zorder=3)
            ax.plot(xs, p50, color=col, linewidth=1.30, zorder=5)
            for tag, val in (("P90", p90[-1]), ("P75", p75[-1]), ("Median", p50[-1]), ("P25", p25[-1]), ("P10", p10[-1])):
                ax.annotate(tag, xy=(xs[-1], val), xytext=(5, 0), textcoords="offset points",
                            ha="left", va="center", **_txt(style, "tick", color=col if tag == "Median" else MUTED, bold=(tag == "Median")))
            anchors = list(zip(xs, p50))
            ax.set_xlabel(x_label)

        if right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig, axes={"main": ax}, archetype="distribution_stack",
            width_in=style.width_in, height_in=h_in,
            panels_dist={mode: d_rep},
            meta={"mode": mode, "n_groups": len(groups), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
