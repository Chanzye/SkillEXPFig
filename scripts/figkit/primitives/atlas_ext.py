"""Signature Atlas primitives lifted into SkillEXPFig PaperStyle: radar, paired estimation, ridgeline, chord, and system profiles."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import matplotlib as mpl
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgba
from matplotlib.patches import Circle, PathPatch, Rectangle, Wedge
from matplotlib.path import Path as MplPath
import matplotlib.pyplot as plt
import numpy as np

from ..geometry import assess_distribution, dist_from_axes, resolve_figure_height
from ..kernels import gaussian_kde_1d, roofline_bound, swarm_offsets_pt
from ..palette import pair_contrast
from ..style import GLASS, INK, MUTED, PAPER, PaperStyle, blend, glass
from .canvas import RenderResult, _clamp_anchors, _txt, editorial_canvas, fmt_signed

_MARKERS = ("o", "D", "s", "^")


def _polar_xy(cx: float, cy: float, angle_deg: np.ndarray | float, radius: np.ndarray | float):
    rad = np.radians(angle_deg)
    return cx + radius * np.cos(rad), cy + radius * np.sin(rad)


def draw_radar_profile(
    axes_labels: Sequence[str],
    series: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    vmin: float = 0.0,
    vmax: float = 100.0,
    ticks: Sequence[float] | None = None,
    aspect: str | None = None,
    height_in: float | None = None,
    show_values: bool = True,
    metric_label: str = "",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Publication-grade concentric polar radar profile (2-4 series, 5-10 spokes; straight polygon edges)."""
    n_spokes = len(axes_labels)
    if n_spokes < 3 or n_spokes > 12:
        raise ValueError("axes_labels must have 3 to 12 spokes")
    if not series or len(series) > 5:
        raise ValueError("draw_radar_profile supports 1 to 5 series (use metric_matrix for >5 series)")
    if vmax <= vmin:
        raise ValueError("vmax must exceed vmin")

    default_aspect = "1:1" if style.width_in < 5.0 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        bot_m = 26.0
        top_m = 22.0 if (title or right_note) else 10.0
        plate_y0, plate_y1 = bot_m + 2.0, H - top_m
        style.stage_plate(ax, 8.0, plate_y0, W - 16.0, plate_y1 - plate_y0, radius=7.0, gradient="radial")

        cx = W * 0.5
        cy = plate_y0 + (plate_y1 - plate_y0) * 0.50
        R = min((W - 140.0) * 0.44, (plate_y1 - plate_y0 - 46.0) * 0.44)
        R = max(R, 38.0)

        tvals = list(ticks) if ticks is not None else list(np.linspace(vmin, vmax, 5)[1:])
        for fi, tv in enumerate(sorted(tvals, reverse=True)):
            frac = (tv - vmin) / (vmax - vmin)
            rr = frac * R
            fill_c = to_rgba(style.colors[0], 0.035) if (fi % 2 == 1) else "none"
            circ = Circle((cx, cy), rr, facecolor=fill_c, edgecolor=style.grid_color if fi > 0 else style.divider_color,
                          linewidth=0.65 if fi == 0 else 0.45, zorder=1)
            circ._pmf_is_grid = True
            ax.add_patch(circ)

        angles = 90.0 - np.arange(n_spokes) * (360.0 / n_spokes)
        for ang in angles:
            x1, y1 = _polar_xy(cx, cy, ang, R)
            ln = ax.plot([cx, x1], [cy, y1], color=style.grid_color, lw=0.50, zorder=1.2)[0]
            ln._pmf_is_grid = True

        # Clean ring-scale reference note in bottom-left of stage plate (never collides with data polygons!)
        ring_txt = "Rings: " + " · ".join(f"{tv:g}" for tv in sorted(tvals))
        ax.text(16.0, plate_y0 + 7.5, ring_txt, ha="left", va="bottom", zorder=8,
                **_txt(style, "tick", color=MUTED))

        anchors: list[tuple[float, float]] = []
        leg_entries: list[dict[str, Any]] = []
        all_vals = []
        _radar_ls = ("-", (0, (4.0, 2.0)), (0, (1.5, 1.5)), (0, (5.0, 1.8, 1.2, 1.8)), ":")
        for si, s in enumerate(series):
            vals = np.asarray(s["values"], dtype=float)
            if len(vals) != n_spokes or not np.isfinite(vals).all():
                raise ValueError(f"Series '{s.get('name')}' must have {n_spokes} finite values")
            all_vals.append(vals)
            is_focus = bool(s.get("focus", si == 0))
            col = s.get("color") or style.colors[si % len(style.colors)]
            mk = s.get("marker", _MARKERS[si % len(_MARKERS)])
            ls = s.get("ls", "-" if is_focus else _radar_ls[si % len(_radar_ls)])
            radii = np.clip((vals - vmin) / (vmax - vmin), 0.0, 1.0) * R
            xs, ys = _polar_xy(cx, cy, angles, radii)
            ax.fill(xs, ys, facecolor=to_rgba(col, 0.14 if is_focus else 0.06), edgecolor="none", zorder=2.5 + si * 0.2)
            ax.plot(np.r_[xs, xs[0]], np.r_[ys, ys[0]], color=col, lw=1.50 if is_focus else 1.05,
                    linestyle=ls, zorder=4 + si * 0.2)
            if is_focus:
                ax.scatter(xs, ys, s=24, marker=mk, facecolor=col, edgecolor=style.seam_color,
                           linewidth=0.80, zorder=5.5)
            anchors.extend(zip(xs, ys))
            leg_entries.append({"kind": "line", "color": col, "marker": mk if is_focus else None, "ls": ls, "label": str(s["name"])})

        # Spoke labels (+ optional compact values for 2-series comparison)
        for idx, (ang, lbl) in enumerate(zip(angles, axes_labels)):
            lx, ly = _polar_xy(cx, cy, ang, R + 13.0)
            cos_a = float(np.cos(np.radians(ang)))
            sin_a = float(np.sin(np.radians(ang)))
            ha = "left" if cos_a > 0.22 else ("right" if cos_a < -0.22 else "center")
            va = "bottom" if sin_a > 0.55 else ("top" if sin_a < -0.55 else "center")
            lbl_str = str(lbl)
            if show_values and len(series) <= 2:
                val_str = " / ".join(f"{all_vals[si][idx]:g}" for si in range(len(series)))
                lbl_str = f"{lbl}\n({val_str})"
            ax.text(lx, ly, lbl_str, ha=ha, va=va, zorder=9, **_txt(style, "tick", color=INK, bold=True))

        if title:
            ax.text(12.0, H - 8.5, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note or metric_label:
            ax.text(W - 12.0, H - 8.5, right_note or metric_label, ha="right", va="top", **_txt(style, "tick", color=MUTED))
        style.top_key(fig, leg_entries, y=max(0.03, (bot_m * 0.76) / H))

        frame_pt = (cx - R, cy - R, cx + R, cy + R)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=5.5, axes="")
        return RenderResult(
            fig=fig,
            axes={"canvas": ax},
            archetype="radar_profile",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"radar": d_rep},
            meta={"n_spokes": n_spokes, "n_series": len(series), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_paired_estimation(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    y_label: str = "Score",
    delta_label: str = "Mean Δ",
    pre_label: str = "Pre",
    post_label: str = "Post",
    n_boot: int = 4000,
    seed: int = 42,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Two-tier Gardner-Altman / Cumming paired estimation plot.

    Top panel: physical-space swarmed Pre -> Post paired observations connected by slope hairs.
    Bottom panel: aligned bootstrap mean-difference KDE half-violins + 95% CI bars + bold signed delta.
    """
    if not groups:
        raise ValueError("groups cannot be empty")
    n_g = len(groups)
    default_aspect = "1:1" if style.width_in < 5.0 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    rng = np.random.default_rng(seed)
    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 34.0 if (title or right_note) else 24.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.55, 1.0), margins=(46.0, 26.0, 14.0, top_m), gap=(12.0, 22.0))
        ax_top = fig.add_axes(boxes[0])
        ax_low = fig.add_axes(boxes[1])
        style.style_axis(ax_top, grid="y", keep_left=True)
        style.style_axis(ax_low, grid="y", keep_left=True)

        all_y = [float(v) for g in groups for v in (*g["pre"], *g["post"])]
        if not np.isfinite(all_y).all():
            raise ValueError("pre and post arrays must be finite")
        y_lo, y_hi = min(all_y), max(all_y)
        y_sp = max(y_hi - y_lo, 1e-6)
        ax_top.set_xlim(-0.55, n_g - 0.45)
        ax_low.set_xlim(-0.55, n_g - 0.45)
        ax_top.set_ylim(y_lo - 0.14 * y_sp, y_hi + 0.18 * y_sp)

        for sep_x in np.arange(0.5, n_g - 0.5, 1.0):
            for ax_s in (ax_top, ax_low):
                ln = ax_s.axvline(sep_x, color=style.divider_color, lw=0.55, zorder=0.5)
                ln._pmf_is_grid = True

        zero_l = ax_low.axhline(0.0, color=INK, lw=0.78, linestyle=(0, (3.0, 2.2)), zorder=1.5)
        zero_l._pmf_is_grid = True

        fig.canvas.draw()
        # Data-to-point conversion for physical swarm packing
        m_mat = ax_top.transData.get_matrix()
        x2pt = abs(float(m_mat[0, 0])) * 72.0 / fig.dpi
        y2pt = abs(float(m_mat[1, 1])) * 72.0 / fig.dpi

        boot_bounds = [0.0]
        anchors_top: list[tuple[float, float]] = []
        anchors_low: list[tuple[float, float]] = []
        xticks, xticklabels = [], []

        for i, g in enumerate(groups):
            pre = np.asarray(g["pre"], dtype=float)
            post = np.asarray(g["post"], dtype=float)
            if len(pre) != len(post) or len(pre) < 2:
                raise ValueError(f"Group '{g.get('label', i)}' requires paired pre/post arrays of equal length >= 2")
            col = g.get("color") or style.colors[i % len(style.colors)]
            dx = 0.21
            off_pre = swarm_offsets_pt(pre, y2pt, diameter_pt=4.0) / max(x2pt, 1e-6)
            off_post = swarm_offsets_pt(post, y2pt, diameter_pt=4.0) / max(x2pt, 1e-6)
            xpre = (i - dx) + np.clip(off_pre, -0.12, 0.12)
            xpost = (i + dx) + np.clip(off_post, -0.12, 0.12)
            segs = [[(a, u), (b, v)] for a, b, u, v in zip(xpre, xpost, pre, post)]
            lc = LineCollection(segs, colors=[to_rgba(col, 0.34)], linewidths=0.72, zorder=2)
            lc._pmf_sample_cloud = True
            ax_top.add_collection(lc)
            sc1 = ax_top.scatter(xpre, pre, s=14, facecolor=style.card_bg, edgecolor=col, lw=0.80, zorder=3)
            sc2 = ax_top.scatter(xpost, post, s=15, facecolor=col, edgecolor=style.seam_color, lw=0.45, zorder=3)
            sc1._pmf_sample_cloud = sc2._pmf_sample_cloud = True
            anchors_top.extend([(i - dx, float(pre.mean())), (i + dx, float(post.mean()))])
            xticks.extend([i - dx, i + dx])
            xticklabels.extend([pre_label, post_label])

            ax_top.text(i, 1.03, str(g["label"]), transform=ax_top.get_xaxis_transform(),
                        ha="center", va="bottom", **_txt(style, "label", color=col, bold=True))

            delta = post - pre
            boot = rng.choice(delta, size=(n_boot, len(delta)), replace=True).mean(axis=1)
            lo_ci, hi_ci = float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))
            mean_d = float(delta.mean())
            boot_bounds.extend([float(boot.min()), float(boot.max()), lo_ci, hi_ci])

            g_y = np.linspace(float(boot.min()) - 0.15 * max(boot.std(), 1e-4),
                              float(boot.max()) + 0.15 * max(boot.std(), 1e-4), 120)
            dens = gaussian_kde_1d(g_y, boot)
            w_curve = 0.28 * dens / max(dens.max(), 1e-9)
            x0 = i + 0.01
            ax_low.fill_betweenx(g_y, x0, x0 + w_curve, facecolor=to_rgba(col, 0.28), edgecolor="none", zorder=2)
            ax_low.plot(x0 + w_curve, g_y, color=col, lw=0.95, zorder=3)
            ax_low.plot([x0, x0], [lo_ci, hi_ci], color=INK, lw=1.9, solid_capstyle="round", zorder=4)
            ax_low.scatter([x0], [mean_d], s=28, facecolor=col, edgecolor=style.seam_color, lw=0.85, zorder=5)
            ax_low.text(x0 - 0.06, mean_d, fmt_signed(mean_d, ".1f"), ha="right", va="center", zorder=6,
                        **_txt(style, "tick", color=col, bold=True))
            anchors_low.append((x0, mean_d))

        b_lo, b_hi = min(boot_bounds), max(boot_bounds)
        b_sp = max(b_hi - b_lo, 1e-4)
        ax_low.set_ylim(b_lo - 0.22 * b_sp, b_hi + 0.22 * b_sp)
        ax_top.set_xticks(xticks)
        ax_top.set_xticklabels(xticklabels)
        ax_top.set_ylabel(y_label)
        ax_low.set_xticks([])
        ax_low.set_ylabel(delta_label)

        if title:
            fig.text(0.02, 0.985, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note:
            fig.text(0.98, 0.985, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        fig.canvas.draw()
        d_top = dist_from_axes(ax_top, anchors_top, diameter_pt=5.0, target_width_in=style.width_in)
        d_low = dist_from_axes(ax_low, anchors_low, diameter_pt=5.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"top": ax_top, "delta": ax_low},
            archetype="paired_estimation",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"top": d_top, "delta": d_low},
            meta={"n_groups": n_g, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_ridgeline(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    overlap: float = 1.65,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Value",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Overlapping tonal-luxe KDE ridgeline distribution stack across ordered stages/layers/epochs.

    Each group dict: {label, samples, color?, callout?}
    """
    if not groups:
        raise ValueError("groups cannot be empty")
    n = len(groups)
    all_s = np.concatenate([np.asarray(g["samples"], dtype=float) for g in groups])
    if not len(all_s) or not np.isfinite(all_s).all():
        raise ValueError("Every ridgeline group requires finite samples")

    default_aspect = "1:1" if (n >= 7 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        max_lbl = max(len(str(g["label"])) for g in groups)
        left_m = min(max(52.0, max_lbl * 4.7 + 14.0), w_pt * 0.28)
        top_m = 30.0 if (title or right_note) else 16.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, 34.0, 16.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="x", keep_left=False)

        lo, hi = float(all_s.min()), float(all_s.max())
        span = max(hi - lo, 1e-6)
        grid_x = np.linspace(lo - 0.10 * span, hi + 0.10 * span, 260)
        densities = [gaussian_kde_1d(grid_x, g["samples"]) for g in groups]
        max_d = max(float(d.max()) for d in densities)
        scale = float(overlap) / max(max_d, 1e-9)

        # Smooth tonal ramp from style.colors
        n_pal = max(min(len(style.colors), 8), 2)
        anchors: list[tuple[float, float]] = []
        ys = np.arange(n - 1, -1, -1, dtype=float)
        for i, (y, g, dens) in enumerate(zip(ys, groups, densities)):
            col = g.get("color") or style.colors[int(round(i * (n_pal - 1) / max(n - 1, 1)))]
            top = y + scale * dens
            z = 3 * i + 2
            ax.fill_between(grid_x, y, top, facecolor=to_rgba(col, 0.78), edgecolor="none", zorder=z)
            ax.plot(grid_x, top, color=style.seam_color, lw=1.20, zorder=z + 0.5)
            base_ln = ax.hlines(y, grid_x[0], grid_x[-1], color=style.divider_color, lw=0.50, zorder=z + 0.8)
            base_ln._pmf_is_grid = True
            pk_i = int(np.argmax(dens))
            anchors.append((float(grid_x[pk_i]), float(top[pk_i])))

        ax.set_xlim(grid_x[0], grid_x[-1])
        ax.set_ylim(-0.15, (n - 1) + overlap + 0.35)
        ax.set_yticks(ys)
        ax.set_yticklabels([str(g["label"]) for g in groups])
        ax.set_xlabel(x_label)

        if title:
            style.section_header(ax, title, loc="left", y=1.03)
        if right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="ridgeline",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"ridgeline": d_rep},
            meta={"n_groups": n, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_bipartite_chord(
    flow_matrix: Sequence[Sequence[float]],
    source_labels: Sequence[str],
    target_labels: Sequence[str],
    style: PaperStyle,
    *,
    unit: str = "",
    aspect: str | None = None,
    height_in: float | None = None,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Lossless circular bipartite chord diagram with conserved cubic-Bezier ribbons."""
    mat = np.asarray(flow_matrix, dtype=float)
    if mat.ndim != 2 or mat.shape[0] == 0 or mat.shape[1] == 0:
        raise ValueError("flow_matrix must be a nonempty 2D matrix")
    if np.any(~np.isfinite(mat)) or np.any(mat < 0) or float(mat.sum()) <= 0:
        raise ValueError("flow_matrix must contain nonnegative finite values with positive sum")
    if len(source_labels) != mat.shape[0] or len(target_labels) != mat.shape[1]:
        raise ValueError("source_labels and target_labels must match flow_matrix dimensions")

    default_aspect = "1:1" if style.width_in < 5.2 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        top_m = 20.0 if (title or right_note) else 8.0
        plate_y0, plate_y1 = 8.0, H - top_m
        style.stage_plate(ax, 8.0, plate_y0, W - 16.0, plate_y1 - plate_y0, radius=7.0, gradient="radial")

        cx = W * 0.5
        cy = plate_y0 + (plate_y1 - plate_y0) * 0.50
        R = min((W - 180.0) * 0.44, (plate_y1 - plate_y0 - 28.0) * 0.44)
        R = max(R, 38.0)

        gap_l = 4.0
        gap_r = 4.0
        span_deg = 152.0
        scale_l = (span_deg - gap_l * max(mat.shape[0] - 1, 0)) / float(mat.sum())
        scale_r = (span_deg - gap_r * max(mat.shape[1] - 1, 0)) / float(mat.sum())
        src_cols = [style.colors[i % len(style.colors)] for i in range(mat.shape[0])]

        left_slots: dict[tuple[int, int], tuple[float, float]] = {}
        right_slots: dict[tuple[int, int], tuple[float, float]] = {}
        anchors: list[tuple[float, float]] = []

        # Left (sources) and right (targets) outer rings
        for side, m_use, labels_use, slots, sc, gp in [
            (-1, mat, source_labels, left_slots, scale_l, gap_l),
            (1, mat.T, target_labels, right_slots, scale_r, gap_r),
        ]:
            start = 104.0 if side == -1 else 76.0
            for i, (row, name) in enumerate(zip(m_use, labels_use)):
                row_sum = float(row.sum())
                end = start - side * sc * row_sum
                lo_a, hi_a = sorted((start, end))
                ring_col = src_cols[i] if side == -1 else INK
                ax.add_patch(Wedge((cx, cy), R + 10.0, lo_a, hi_a, width=6.5, facecolor=ring_col, edgecolor="none", zorder=4))
                cur = start
                for j, val in enumerate(row):
                    if val <= 0:
                        continue
                    nxt = cur - side * float(val) * sc
                    slots[(i, j)] = (cur, nxt)
                    cur = nxt
                mid_a = 0.5 * (start + end)
                lx, ly = _polar_xy(cx, cy, mid_a, R + 16.0)
                lx += side * 4.0
                ha = "right" if side == -1 else "left"
                val_txt = f"{row_sum:g}{(' ' + unit) if unit else ''}"
                ax.text(lx, ly, f"{name} ({val_txt})", ha=ha, va="center", zorder=8,
                        **_txt(style, "tick", color=src_cols[i] if side == -1 else INK, bold=True))
                anchors.append((lx, ly))
                start = end - side * gp

        # Conserved Bezier chords (draw largest first so smaller crossing ribbons stay legible)
        for i, j in sorted(left_slots, key=lambda k: -mat[k]):
            l0, l1 = left_slots[(i, j)]
            r0, r1 = right_slots[(j, i)]
            pa = np.column_stack(_polar_xy(cx, cy, np.linspace(l0, l1, 24), R))
            pb = np.column_stack(_polar_xy(cx, cy, np.linspace(r1, r0, 24), R))
            c_xy = np.array([cx, cy])
            p_a1_ctrl = c_xy + (pa[-1] - c_xy) * 0.38
            p_b0_ctrl = c_xy + (pb[0] - c_xy) * 0.38
            p_b1_ctrl = c_xy + (pb[-1] - c_xy) * 0.38
            p_a0_ctrl = c_xy + (pa[0] - c_xy) * 0.38
            verts = [pa[0], *pa[1:], p_a1_ctrl, p_b0_ctrl, pb[0], *pb[1:], p_b1_ctrl, p_a0_ctrl, pa[0], pa[0]]
            codes = (
                [MplPath.MOVETO] + [MplPath.LINETO] * 23 + [MplPath.CURVE4] * 3
                + [MplPath.LINETO] * 23 + [MplPath.CURVE4] * 3 + [MplPath.CLOSEPOLY]
            )
            ax.add_patch(PathPatch(
                MplPath(verts, codes), facecolor=to_rgba(src_cols[i], 0.64),
                edgecolor=style.seam_color, linewidth=0.55, zorder=2.5,
            ))

        if title:
            ax.text(12.0, H - 8.0, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note:
            ax.text(W - 12.0, H - 8.0, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        frame_pt = (cx - R, cy - R, cx + R, cy + R)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=5.5, axes="")
        return RenderResult(
            fig=fig,
            axes={"canvas": ax},
            archetype="bipartite_chord",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"chord": d_rep},
            meta={"shape": list(mat.shape), "total": float(mat.sum()), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_system_profile(
    data: Mapping[str, Any],
    style: PaperStyle,
    *,
    mode: str = "roofline",  # "roofline" | "pipeline" | "flamegraph"
    aspect: str | None = None,
    height_in: float | None = None,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Systems & hardware performance primitives lifted from atlas: Roofline, Pipeline Swimlane, and Flamegraph."""
    if mode not in ("roofline", "pipeline", "flamegraph"):
        raise ValueError("mode must be 'roofline', 'pipeline', or 'flamegraph'")

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 32.0 if (title or right_note) else 18.0

        if mode == "roofline":
            boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(46.0, 34.0, 18.0, top_m), gap=(12, 12))
            ax = fig.add_axes(boxes[0])
            style.style_axis(ax, grid="y", keep_left=True)
            bw = float(data["bandwidth"])
            peak = float(data["peak_compute"])
            ridge = peak / bw
            pts = data.get("points", [])
            xs_pts = [float(p["ai"]) for p in pts]
            ys_pts = [float(p["throughput"]) for p in pts]
            x_lo = float(data.get("x_min", min(xs_pts + [ridge * 0.125]) * 0.5))
            x_hi = float(data.get("x_max", max(xs_pts + [ridge * 4.0]) * 1.8))
            y_lo = float(data.get("y_min", min(ys_pts + [bw * x_lo]) * 0.5))
            y_hi = float(data.get("y_max", peak * 1.45))

            ax.set_xscale("log", base=2)
            ax.set_yscale("log", base=2)
            ax.set_xlim(x_lo, x_hi)
            ax.set_ylim(y_lo, y_hi)

            gx = np.geomspace(x_lo, x_hi, 240)
            ceil = roofline_bound(gx, bw, peak)
            mem_m = gx <= ridge
            cmp_m = gx >= ridge
            ax.fill_between(gx[mem_m], y_lo, ceil[mem_m], facecolor=to_rgba(style.colors[0], 0.08), edgecolor="none", zorder=1)
            ax.fill_between(gx[cmp_m], y_lo, ceil[cmp_m], facecolor=to_rgba(style.colors[1], 0.08), edgecolor="none", zorder=1)
            ax.plot(gx[mem_m], ceil[mem_m], color=style.colors[0], lw=1.65, zorder=3)
            ax.plot(gx[cmp_m], ceil[cmp_m], color=style.colors[1], lw=1.65, zorder=3)
            vln = ax.vlines(ridge, y_lo, peak, color=INK, lw=0.75, linestyle=(0, (3.0, 2.2)), zorder=3)
            vln._pmf_is_grid = True
            ax.scatter([ridge], [peak], s=28, facecolor=INK, edgecolor=style.seam_color, lw=0.8, zorder=5)

            ax.text(np.sqrt(x_lo * ridge), y_lo * 1.28, f"Memory bound ({data.get('bw_label', f'{bw:g}')})",
                    ha="center", va="bottom", **_txt(style, "tick", color=style.colors[0], bold=True))
            ax.text(np.sqrt(ridge * x_hi), peak * 1.09, f"Compute bound ({data.get('peak_label', f'{peak:g}')})",
                    ha="center", va="bottom", **_txt(style, "tick", color=style.colors[1], bold=True))

            anchors = []
            if pts:
                ax.plot(xs_pts, ys_pts, color=INK, lw=1.15, zorder=4)
                for pi, p in enumerate(pts):
                    is_f = bool(p.get("focus", pi == len(pts) - 1))
                    col = style.colors[0] if is_f else INK
                    ax.scatter([p["ai"]], [p["throughput"]], s=40 if is_f else 26,
                               facecolor=col if is_f else style.card_bg,
                               edgecolor=style.seam_color if is_f else INK, lw=0.85, zorder=6)
                    if p.get("label"):
                        ax.annotate(str(p["label"]), xy=(p["ai"], p["throughput"]),
                                    xytext=(float(p.get("dx", 0.0)), float(p.get("dy", -11.0))),
                                    textcoords="offset points", ha="center", va="top",
                                    **_txt(style, "tick", color=col, bold=is_f))
                    anchors.append((float(p["ai"]), float(p["throughput"])))

            ax.set_xlabel(data.get("x_label", "Arithmetic intensity (FLOP/byte)"))
            ax.set_ylabel(data.get("y_label", "Throughput"))
            if title:
                style.section_header(ax, title, loc="left", y=1.03)
            if right_note:
                fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
            fig.canvas.draw()
            d_rep = dist_from_axes(ax, anchors or [(ridge, peak)], diameter_pt=5.5, target_width_in=style.width_in)
            return RenderResult(fig=fig, axes={"main": ax}, archetype="system_profile",
                                width_in=style.width_in, height_in=h_in, panels_dist={"roofline": d_rep},
                                meta={"mode": "roofline", "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)})

        if mode == "pipeline":
            stages = list(data["stages"])
            events = list(data["events"])  # list of {stage_idx, start, end, label?, highlight?}
            t_max = float(data.get("t_max", max(float(e["end"]) for e in events)))
            boxes = style.panels(h_pt, columns=(1.0,), rows=(2.4, 1.0), margins=(56.0, 32.0, 14.0, top_m), gap=(12, 10))
            ax = fig.add_axes(boxes[0])
            ax_occ = fig.add_axes(boxes[1], sharex=ax)
            style.style_axis(ax, grid="x", keep_left=False)
            style.style_axis(ax_occ, grid="y", keep_left=True)
            ax.tick_params(axis="x", labelbottom=False)

            n_st = len(stages)
            ys = np.arange(n_st - 1, -1, -1, dtype=float)
            anchors = []
            for ev in events:
                si = int(ev["stage_idx"])
                s0, s1 = float(ev["start"]), float(ev["end"])
                col = style.colors[si % len(style.colors)]
                alpha_ev = 0.92 if ev.get("highlight") else 0.78
                comp_hex = blend(col, alpha_ev, PAPER)
                ax.add_patch(Rectangle((s0, ys[si] - 0.30), s1 - s0, 0.60,
                                       facecolor=comp_hex,
                                       edgecolor=style.seam_color, linewidth=0.55, zorder=4))
                if ev.get("label") and (s1 - s0) >= t_max * 0.045:
                    c_w = pair_contrast("#FFFFFF", comp_hex)["contrast"]
                    c_i = pair_contrast(INK, comp_hex)["contrast"]
                    t_col = "#FFFFFF" if c_w >= c_i else INK
                    ax.text(0.5 * (s0 + s1), ys[si], str(ev["label"]), ha="center", va="center", zorder=6,
                            **_txt(style, "tick", color=t_col, on=comp_hex, bold=True))
                anchors.append((0.5 * (s0 + s1), ys[si]))
            ax.set_xlim(0.0, t_max)
            ax.set_ylim(-0.6, n_st - 0.4)
            ax.set_yticks(ys)
            ax.set_yticklabels(stages)

            # Concurrency profile below
            knots = np.unique([0.0, t_max] + [v for e in events for v in (float(e["start"]), float(e["end"]))])
            active = np.array([sum(float(e["start"]) <= t < float(e["end"]) for e in events) for t in knots])
            ax_occ.fill_between(knots, 0, active, step="post", facecolor=to_rgba(style.colors[0], 0.22), edgecolor="none", zorder=2)
            ax_occ.step(knots, active, where="post", color=style.colors[0], lw=1.15, zorder=3)
            ax_occ.set_ylim(0, max(int(active.max()), 1) + 0.6)
            ax_occ.set_ylabel("Active")
            ax_occ.set_xlabel(data.get("x_label", "Elapsed time (ms)"))
            if title:
                style.section_header(ax, title, loc="left", y=1.04)
            if right_note:
                fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
            fig.canvas.draw()
            d_rep = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)
            return RenderResult(fig=fig, axes={"timeline": ax, "occupancy": ax_occ}, archetype="system_profile",
                                width_in=style.width_in, height_in=h_in, panels_dist={"pipeline": d_rep},
                                meta={"mode": "pipeline", "n_events": len(events), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)})

        # mode == "flamegraph": hierarchical inclusive stack rectangles
        rows = list(data["stacks"])  # list of (path_tuple, count)
        totals: dict[tuple[str, ...], float] = {}
        for path, cnt in rows:
            p_tup = tuple(path)
            for j in range(1, len(p_tup) + 1):
                totals[p_tup[:j]] = totals.get(p_tup[:j], 0.0) + float(cnt)
        n_tot = sum(float(cnt) for _, cnt in rows)
        max_d = max(len(k) for k in totals)
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(14.0, 14.0, 14.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        ax.set_facecolor(PAPER)
        ax.axis("off")
        ax.set_xlim(-n_tot * 0.01, n_tot * 1.01)
        ax.set_ylim(-0.2, max_d + 0.45)

        pos: dict[tuple[str, ...], float] = {}
        anchors = []
        for path, val in totals.items():
            parent = path[:-1]
            depth = len(parent)
            x = pos.get(parent, 0.0)
            col = style.colors[depth % min(len(style.colors), 6)]
            ax.add_patch(Rectangle((x, depth), val, 0.94, facecolor=glass(col, "hero"),
                                   edgecolor=style.seam_color, linewidth=0.85, zorder=3))
            pos[path] = x
            pos[parent] = x + val
            if val >= n_tot * 0.085:
                c_w = pair_contrast("#FFFFFF", col)["contrast"]
                c_i = pair_contrast(INK, col)["contrast"]
                t_col = "#FFFFFF" if c_w >= c_i else INK
                ax.text(x + val * 0.5, depth + 0.47, str(path[-1]), ha="center", va="center", zorder=5,
                        **_txt(style, "tick", color=t_col, on=col, bold=True))
            anchors.append((x + val * 0.5, depth + 0.47))

        if title:
            fig.text(0.02, 0.982, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(fig=fig, axes={"flame": ax}, archetype="system_profile",
                            width_in=style.width_in, height_in=h_in, panels_dist={"flamegraph": d_rep},
                            meta={"mode": "flamegraph", "total": n_tot, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)})
