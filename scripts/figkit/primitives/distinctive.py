"""Seven liberated distinctive publication primitives:
  - draw_violin_box (variant='violin' | 'split_violin' | 'box_swarm' | 'boxen')
  - draw_joint_contour (2D iso-mass KDE contour + top/right marginal densities)
  - draw_upset (UpSet multi-set intersection matrix + set-size & intersection-size bars)
  - draw_parallel_profile (normalized multi-axis parallel coordinates)
  - draw_bubble_matrix (2D size+color balloon matrix for 3-variable tables)
  - draw_volcano (effect-size vs -log10(p) significance landscape)
  - draw_treemap (squarified glass hierarchical area partition)
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import matplotlib as mpl
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, to_rgba
from matplotlib.patches import Circle, Rectangle
import matplotlib.pyplot as plt
import numpy as np

from ..geometry import assess_distribution, dist_from_axes, resolve_figure_height
from ..kernels import gaussian_kde_1d, swarm_offsets_pt
from ..palette import pair_contrast
from ..style import GLASS, INK, MUTED, PAPER, PaperStyle, blend, glass
from .canvas import RenderResult, _clamp_anchors, _txt, editorial_canvas, fmt_signed


def draw_violin_box(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    variant: str = "violin",  # "violin" | "split_violin" | "box_swarm" | "boxen"
    aspect: str | None = None,
    height_in: float | None = None,
    y_label: str = "Value",
    x_label: str = "",
    show_swarm: bool = True,
    show_mean: bool = False,
    split_labels: tuple[str, str] = ("Baseline", "Ours"),
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Publication-grade Violin+Box, Split-Violin, Box+Beeswarm, and Letter-Value Boxen charts.

    For variant in ('violin', 'box_swarm', 'boxen'):
      each group dict: {label, samples, color?, focus?}
    For variant == 'split_violin':
      each group dict: {label, left_samples, right_samples}
    """
    if variant not in ("violin", "split_violin", "box_swarm", "boxen"):
        raise ValueError("variant must be 'violin', 'split_violin', 'box_swarm', or 'boxen'")
    if not groups:
        raise ValueError("groups cannot be empty")
    n = len(groups)
    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 34.0 if (title or right_note or variant == "split_violin") else 18.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(46.0, 34.0 if x_label else 26.0, 14.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="y", keep_left=True)

        if variant == "split_violin":
            all_vals = np.concatenate([
                np.r_[np.asarray(g["left_samples"], dtype=float), np.asarray(g["right_samples"], dtype=float)]
                for g in groups
            ])
        else:
            all_vals = np.concatenate([np.asarray(g["samples"], dtype=float) for g in groups])
        if not len(all_vals) or not np.isfinite(all_vals).all():
            raise ValueError("Every group requires nonempty finite numeric samples")

        y_lo, y_hi = float(all_vals.min()), float(all_vals.max())
        y_sp = max(y_hi - y_lo, 1e-6)
        ax.set_xlim(-0.55, n - 0.45)
        ax.set_ylim(y_lo - 0.12 * y_sp, y_hi + 0.14 * y_sp)

        fig.canvas.draw()
        m_mat = ax.transData.get_matrix()
        x2pt = abs(float(m_mat[0, 0])) * 72.0 / fig.dpi
        y2pt = abs(float(m_mat[1, 1])) * 72.0 / fig.dpi

        anchors: list[tuple[float, float]] = []
        xs = np.arange(n, dtype=float)

        if variant == "split_violin":
            col_l, col_r = style.colors[1], style.colors[0]
            for xi, g in zip(xs, groups):
                sl = np.asarray(g["left_samples"], dtype=float)
                sr = np.asarray(g["right_samples"], dtype=float)
                if len(sl) < 2 or len(sr) < 2:
                    raise ValueError("split_violin requires >= 2 samples per side")
                g_lo = min(float(sl.min()), float(sr.min())) - 0.08 * y_sp
                g_hi = max(float(sl.max()), float(sr.max())) + 0.08 * y_sp
                gy = np.linspace(g_lo, g_hi, 140)
                dl = gaussian_kde_1d(gy, sl)
                dr = gaussian_kde_1d(gy, sr)
                dmax = max(float(dl.max()), float(dr.max()), 1e-9)
                wl = 0.36 * dl / dmax
                wr = 0.36 * dr / dmax
                ax.fill_betweenx(gy, xi - wl, xi, facecolor=to_rgba(col_l, 0.32), edgecolor="none", zorder=2)
                ax.plot(xi - wl, gy, color=col_l, lw=1.0, zorder=3)
                ax.fill_betweenx(gy, xi, xi + wr, facecolor=to_rgba(col_r, 0.48), edgecolor="none", zorder=2)
                ax.plot(xi + wr, gy, color=col_r, lw=1.25, zorder=3)
                seam = ax.plot([xi, xi], [g_lo, g_hi], color=style.seam_color, lw=0.8, zorder=3.5)[0]
                seam._pmf_is_grid = True
                # Inner mini IQR bars & median markers on left/right sides
                for side_s, arr_s, c_s in ((-1.0, sl, col_l), (1.0, sr, col_r)):
                    q25, q50, q75 = np.percentile(arr_s, [25, 50, 75])
                    ox = xi + side_s * 0.045
                    ax.plot([ox, ox], [q25, q75], color=INK, lw=1.9, solid_capstyle="round", zorder=5)
                    ax.scatter([ox], [q50], s=18, facecolor=style.card_bg, edgecolor=INK, lw=0.85, zorder=6)
                    anchors.append((ox, float(q50)))
            leg_entries = [
                {"kind": "patch", "color": to_rgba(col_l, 0.45), "label": split_labels[0]},
                {"kind": "patch", "color": to_rgba(col_r, 0.72), "label": split_labels[1]},
            ]
            style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        else:
            for idx, (xi, g) in enumerate(zip(xs, groups)):
                arr = np.asarray(g["samples"], dtype=float)
                is_f = bool(g.get("focus", idx == 0))
                col = g.get("color") or (style.colors[0] if is_f else style.colors[idx % len(style.colors)])
                q25, q50, q75 = np.percentile(arr, [25, 50, 75])
                iqr = q75 - q25
                w_lo = float(arr[arr >= q25 - 1.5 * iqr].min()) if len(arr) else q25
                w_hi = float(arr[arr <= q75 + 1.5 * iqr].max()) if len(arr) else q75

                if variant == "violin":
                    g_lo = float(arr.min()) - 0.08 * y_sp
                    g_hi = float(arr.max()) + 0.08 * y_sp
                    gy = np.linspace(g_lo, g_hi, 140)
                    dens = gaussian_kde_1d(gy, arr)
                    hw = 0.34 * dens / max(float(dens.max()), 1e-9)
                    ax.fill_betweenx(gy, xi - hw, xi + hw, facecolor=to_rgba(col, 0.36 if is_f else 0.22),
                                     edgecolor="none", zorder=2)
                    ax.plot(xi - hw, gy, color=col, lw=1.05 if is_f else 0.85, zorder=3)
                    ax.plot(xi + hw, gy, color=col, lw=1.05 if is_f else 0.85, zorder=3)
                    # Sleek inner Tukey whisker + IQR box + median dot
                    ax.plot([xi, xi], [w_lo, w_hi], color=INK, lw=0.85, zorder=4)
                    ax.add_patch(Rectangle((xi - 0.055, q25), 0.11, max(q75 - q25, 1e-6),
                                           facecolor=style.card_bg, edgecolor=INK, lw=0.95, zorder=5))
                    ax.scatter([xi], [q50], s=22, facecolor=col, edgecolor=style.seam_color, lw=0.75, zorder=6)
                    if show_swarm and len(arr) <= 80:
                        offs = swarm_offsets_pt(arr, y2pt, diameter_pt=3.2) / max(x2pt, 1e-6)
                        sc = ax.scatter(xi + np.clip(offs, -0.22, 0.22), arr, s=7.5, color=col,
                                        alpha=0.42, edgecolor="none", zorder=3.5)
                        sc._pmf_sample_cloud = True
                elif variant == "box_swarm":
                    ax.plot([xi, xi], [w_lo, w_hi], color=INK, lw=0.90, zorder=3)
                    ax.plot([xi - 0.09, xi + 0.09], [w_lo, w_lo], color=INK, lw=0.85, zorder=3)
                    ax.plot([xi - 0.09, xi + 0.09], [w_hi, w_hi], color=INK, lw=0.85, zorder=3)
                    ax.add_patch(Rectangle((xi - 0.20, q25), 0.40, max(q75 - q25, 1e-6),
                                           facecolor=to_rgba(col, 0.34 if is_f else 0.18),
                                           edgecolor=col, lw=1.10 if is_f else 0.90, zorder=4))
                    ax.plot([xi - 0.20, xi + 0.20], [q50, q50], color=INK, lw=1.65, zorder=5)
                    if show_swarm and len(arr) <= 120:
                        offs = swarm_offsets_pt(arr, y2pt, diameter_pt=3.6) / max(x2pt, 1e-6)
                        sc = ax.scatter(xi + np.clip(offs, -0.26, 0.26), arr, s=11.0,
                                        facecolor=col if is_f else style.card_bg,
                                        edgecolor=style.seam_color if is_f else col,
                                        lw=0.65, alpha=0.82, zorder=6)
                        sc._pmf_sample_cloud = True
                else:  # boxen (letter-value stepped quantile boxes)
                    levels = [(6.25, 93.75, 0.14, 0.14), (12.5, 87.5, 0.24, 0.22), (25.0, 75.0, 0.38, 0.34)]
                    for p_lo, p_hi, hw_b, al_b in levels:
                        ql, qh = np.percentile(arr, [p_lo, p_hi])
                        ax.add_patch(Rectangle((xi - hw_b, ql), 2.0 * hw_b, max(qh - ql, 1e-6),
                                               facecolor=to_rgba(col, al_b + (0.14 if is_f else 0.0)),
                                               edgecolor=col, lw=0.68, zorder=3))
                    ax.plot([xi - 0.38, xi + 0.38], [q50, q50], color=INK, lw=1.65, zorder=5)

                if show_mean:
                    ax.scatter([xi], [float(arr.mean())], s=26, marker="D", facecolor=style.card_bg,
                               edgecolor=INK, lw=0.85, zorder=7)
                anchors.append((xi, float(q50)))

            if right_note:
                fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        ax.set_xticks(xs)
        ax.set_xticklabels([str(g["label"]) for g in groups])
        ax.set_ylabel(y_label)
        if x_label:
            ax.set_xlabel(x_label)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="violin_box",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={variant: d_rep},
            meta={"variant": variant, "n_groups": n, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_joint_contour(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Dimension X",
    y_label: str = "Dimension Y",
    levels: Sequence[float] = (0.85, 0.60, 0.35, 0.15),
    show_points: bool = False,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """2D iso-mass KDE contour plot paired with top & right marginal density curves (lifted from atlas D4).

    Each group dict: {label, x, y, color?}
    """
    if not groups:
        raise ValueError("groups cannot be empty")
    default_aspect = "1:1" if style.width_in < 5.0 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    all_x = np.concatenate([np.asarray(g["x"], dtype=float) for g in groups])
    all_y = np.concatenate([np.asarray(g["y"], dtype=float) for g in groups])
    if not (len(all_x) and len(all_y) and np.isfinite(all_x).all() and np.isfinite(all_y).all()):
        raise ValueError("x and y samples must be nonempty and finite")

    x_lo, x_hi = float(all_x.min()), float(all_x.max())
    y_lo, y_hi = float(all_y.min()), float(all_y.max())
    x_sp, y_sp = max(x_hi - x_lo, 1e-6), max(y_hi - y_lo, 1e-6)
    gx = np.linspace(x_lo - 0.16 * x_sp, x_hi + 0.16 * x_sp, 110)
    gy = np.linspace(y_lo - 0.16 * y_sp, y_hi + 0.16 * y_sp, 110)

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt, h_pt = style.width_in * 72.0, h_in * 72.0
        left_m, bot_m, right_m, top_m = 44.0, 34.0, 14.0, (28.0 if (title or right_note) else 16.0)
        avail_w = w_pt - left_m - right_m
        avail_h = h_pt - bot_m - top_m
        gap_m = 6.0
        main_w = (avail_w - gap_m) * 0.80
        side_w = avail_w - gap_m - main_w
        main_h = (avail_h - gap_m) * 0.76
        top_h = avail_h - gap_m - main_h

        ax = fig.add_axes([left_m / w_pt, bot_m / h_pt, main_w / w_pt, main_h / h_pt])
        ax_top = fig.add_axes([left_m / w_pt, (bot_m + main_h + gap_m) / h_pt, main_w / w_pt, top_h / h_pt], sharex=ax)
        ax_side = fig.add_axes([(left_m + main_w + gap_m) / w_pt, bot_m / h_pt, side_w / w_pt, main_h / h_pt], sharey=ax)
        style.style_axis(ax, grid="xy", keep_left=True)
        ax_top.set_axis_off()
        ax_side.set_axis_off()

        anchors: list[tuple[float, float]] = []
        leg_entries: list[dict[str, Any]] = []
        masses = np.sort(np.asarray(levels, dtype=float))[::-1]

        for gi, g in enumerate(groups):
            xs_g = np.asarray(g["x"], dtype=float)
            ys_g = np.asarray(g["y"], dtype=float)
            if len(xs_g) != len(ys_g) or len(xs_g) < 4:
                raise ValueError("Each joint_contour group needs >= 4 paired (x, y) samples")
            col = g.get("color") or style.colors[gi % len(style.colors)]
            # Separable Silverman Gaussian kernel matrix
            bwx = max(0.95 * float(np.std(xs_g, ddof=1)) * (len(xs_g) ** (-0.2)), x_sp * 0.04)
            bwy = max(0.95 * float(np.std(ys_g, ddof=1)) * (len(ys_g) ** (-0.2)), y_sp * 0.04)
            kx = np.exp(-0.5 * ((gx[:, None] - xs_g[None, :]) / bwx) ** 2) / (bwx * np.sqrt(2.0 * np.pi))
            ky = np.exp(-0.5 * ((gy[:, None] - ys_g[None, :]) / bwy) ** 2) / (bwy * np.sqrt(2.0 * np.pi))
            dens = (ky @ kx.T) / len(xs_g)

            flat = np.sort(dens.ravel())[::-1]
            cdf = np.cumsum(flat) / max(float(flat.sum()), 1e-12)
            cutoffs = np.unique(flat[np.minimum(np.searchsorted(cdf, masses), len(flat) - 1)])
            cutoffs = np.sort(cutoffs)
            if len(cutoffs) >= 2:
                pal_ramp = [blend(col, 0.22 + 0.62 * k / max(len(cutoffs) - 1, 1), PAPER) for k in range(len(cutoffs))]
                ax.contourf(gx, gy, dens, levels=np.r_[cutoffs, dens.max() * 1.02], colors=pal_ramp, alpha=0.58, zorder=2 + gi * 0.2)
                ax.contour(gx, gy, dens, levels=cutoffs, colors=[col], linewidths=0.78, zorder=3 + gi * 0.2)
            if show_points:
                sc = ax.scatter(xs_g, ys_g, s=6.0, color=col, alpha=0.35, edgecolor="none", zorder=3.5)
                sc._pmf_sample_cloud = True

            mx, my = kx.mean(axis=1), ky.mean(axis=1)
            ax_top.fill_between(gx, 0.0, mx, facecolor=to_rgba(col, 0.28), edgecolor="none", zorder=2 + gi)
            ax_top.plot(gx, mx, color=col, lw=1.15, zorder=3 + gi)
            ax_side.fill_betweenx(gy, 0.0, my, facecolor=to_rgba(col, 0.28), edgecolor="none", zorder=2 + gi)
            ax_side.plot(my, gy, color=col, lw=1.15, zorder=3 + gi)

            anchors.append((float(xs_g.mean()), float(ys_g.mean())))
            leg_entries.append({"kind": "patch", "color": glass(col, "fill"), "label": str(g["label"])})

        ax.set_xlim(gx[0], gx[-1])
        ax.set_ylim(gy[0], gy[-1])
        ax.set_xlabel(x_label)
        ax.set_ylabel(y_label)
        ax_top.set_ylim(bottom=0.0)
        ax_side.set_xlim(left=0.0)

        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            fig.text(left_m / w_pt, 0.985, title, ha="left", va="top", **_txt(style, "panel", color=INK))

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax, "top": ax_top, "right": ax_side},
            archetype="joint_contour",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"joint_contour": d_rep},
            meta={"n_groups": len(groups), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_upset(
    sets: Sequence[Mapping[str, Any]],
    intersections: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    count_label: str = "Intersection size",
    set_size_label: str = "Set size",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Publication-grade UpSet multi-set intersection matrix (ideal for multi-model failure / refusal overlap).

    - sets: list of {name, size} (ordered top to bottom)
    - intersections: list of {members: [set_names], count: int/float, focus?: bool}
    """
    if not sets or not intersections:
        raise ValueError("sets and intersections cannot be empty")
    n_s = len(sets)
    n_i = len(intersections)
    set_names = [str(s["name"]) for s in sets]
    name_to_row = {nm: idx for idx, nm in enumerate(set_names)}

    default_aspect = "1:1" if (n_s >= 6 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt, h_pt = style.width_in * 72.0, h_in * 72.0
        top_m = 28.0 if (title or right_note) else 14.0
        bot_m = 28.0
        left_m = 14.0
        right_m = 14.0
        avail_w = w_pt - left_m - right_m
        avail_h = h_pt - bot_m - top_m

        max_sl = max(len(nm) for nm in set_names)
        lbl_gap = min(max(46.0, max_sl * 4.5 + 10.0), avail_w * 0.24)
        left_bar_w = avail_w * 0.20
        mat_w = avail_w - left_bar_w - lbl_gap - 6.0
        top_h = avail_h * 0.56
        mat_h = avail_h * 0.38
        v_gap = avail_h - top_h - mat_h

        x_mat = left_m + left_bar_w + lbl_gap
        ax_top = fig.add_axes([x_mat / w_pt, (bot_m + mat_h + v_gap) / h_pt, mat_w / w_pt, top_h / h_pt])
        ax_mat = fig.add_axes([x_mat / w_pt, bot_m / h_pt, mat_w / w_pt, mat_h / h_pt], sharex=ax_top)
        ax_left = fig.add_axes([left_m / w_pt, bot_m / h_pt, left_bar_w / w_pt, mat_h / h_pt], sharey=ax_mat)

        style.style_axis(ax_top, grid="y", keep_left=True)
        ax_top.tick_params(axis="x", bottom=False, labelbottom=False)
        style.style_axis(ax_left, grid="x", keep_left=False)
        ax_left.spines["left"].set_visible(False)
        ax_left.spines["right"].set_visible(True)
        ax_left.spines["right"].set_color(style.divider_color)
        ax_left.tick_params(axis="y", left=False, labelleft=False)

        ax_mat.set_facecolor(PAPER)
        for sp in ax_mat.spines.values():
            sp.set_visible(False)
        ax_mat.tick_params(axis="both", length=0, labelbottom=False, labelleft=False)

        # Top intersection bars
        xs = np.arange(n_i, dtype=float)
        counts = [float(it["count"]) for it in intersections]
        c_max = max(counts + [1.0])
        anchors_top: list[tuple[float, float]] = []
        for idx, (xi, it, cnt) in enumerate(zip(xs, intersections, counts)):
            is_f = bool(it.get("focus", idx == 0))
            col = style.colors[0] if is_f else style.colors[2 if len(style.colors) > 2 else 1]
            ax_top.bar(xi, cnt, width=0.58, facecolor=glass(col, "hero" if is_f else "soft"),
                       edgecolor="none", zorder=3)
            ax_top.annotate(f"{cnt:g}", xy=(xi, cnt), xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", **_txt(style, "tick", color=col if is_f else INK, bold=is_f))
            anchors_top.append((xi, cnt))
        ax_top.set_xlim(-0.55, n_i - 0.45)
        ax_top.set_ylim(0.0, c_max * 1.22)
        ax_top.set_ylabel(count_label)

        # Matrix rows (top to bottom)
        ys = np.arange(n_s - 1, -1, -1, dtype=float)
        for r_i, yi in enumerate(ys):
            if r_i % 2 == 0:
                ax_mat.axhspan(yi - 0.44, yi + 0.44, facecolor=to_rgba(MUTED, 0.06), edgecolor="none", zorder=0.5)
            # Row label in gap between left bar & matrix
            ax_mat.text(-0.62, yi, set_names[r_i], ha="right", va="center", clip_on=False,
                        **_txt(style, "tick", color=INK, bold=True))

        # Matrix dots & vertical connectors
        anchors_mat: list[tuple[float, float]] = []
        for idx, (xi, it) in enumerate(zip(xs, intersections)):
            is_f = bool(it.get("focus", idx == 0))
            col = style.colors[0] if is_f else INK
            active_rows = sorted(ys[name_to_row[str(m)]] for m in it["members"] if str(m) in name_to_row)
            for yi in ys:
                is_on = yi in active_rows
                ax_mat.scatter([xi], [yi], s=26 if is_on else 18,
                               facecolor=col if is_on else to_rgba(MUTED, 0.24),
                               edgecolor="none", zorder=4 if is_on else 2)
            if len(active_rows) >= 2:
                ax_mat.plot([xi, xi], [min(active_rows), max(active_rows)], color=col, lw=1.45, zorder=3)
            if active_rows:
                anchors_mat.append((xi, float(np.mean(active_rows))))
        ax_mat.set_ylim(-0.55, n_s - 0.45)

        # Left horizontal set-size bars (inverted x so bars grow leftward cleanly from labels)
        sizes = [float(s["size"]) for s in sets]
        s_max = max(sizes + [1.0])
        ax_left.barh(ys, sizes, height=0.56, facecolor=glass(style.colors[1], "fill"), edgecolor="none", zorder=3)
        ax_left.set_xlim(s_max * 1.18, 0.0)
        ax_left.set_xlabel(set_size_label)

        if title:
            fig.text(left_m / w_pt, 0.985, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note:
            fig.text(0.98, 0.985, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        fig.canvas.draw()
        d_top = dist_from_axes(ax_top, anchors_top, diameter_pt=5.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"intersections": ax_top, "matrix": ax_mat, "set_sizes": ax_left},
            archetype="upset",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"upset": d_top},
            meta={"n_sets": n_s, "n_intersections": n_i, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_parallel_profile(
    dimensions: Sequence[Mapping[str, Any]],
    series: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Normalized multi-axis parallel coordinates profile across 3-8 distinct evaluation dimensions.

    - dimensions: list of {label, min?, max?, higher_better?}
    - series: list of {name, values, focus?, color?}
    """
    n_d = len(dimensions)
    if n_d < 3:
        raise ValueError("dimensions must have >= 3 axes")
    if not series or len(series) > 8:
        raise ValueError("draw_parallel_profile supports 1 to 8 series (use metric_matrix for >8)")

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    vals_mat = np.asarray([s["values"] for s in series], dtype=float)
    if vals_mat.shape != (len(series), n_d) or not np.isfinite(vals_mat).all():
        raise ValueError("Every series must provide finite values matching dimensions")

    norm_mat = np.zeros_like(vals_mat)
    dim_bounds = []
    for d_i, dim in enumerate(dimensions):
        col_v = vals_mat[:, d_i]
        lo = float(dim.get("min", col_v.min()))
        hi = float(dim.get("max", col_v.max()))
        if hi <= lo:
            lo, hi = lo - 1.0, hi + 1.0
        hb = bool(dim.get("higher_better", True))
        frac = (col_v - lo) / (hi - lo)
        norm_mat[:, d_i] = frac if hb else (1.0 - frac)
        dim_bounds.append((lo, hi, hb))

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 36.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(24.0, 28.0, 24.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="", keep_left=False)
        ax.spines["bottom"].set_visible(False)
        ax.set_yticks([])

        xs = np.arange(n_d, dtype=float)
        ax.set_xlim(-0.25, n_d - 0.75)
        ax.set_ylim(-0.12, 1.14)

        for xi, (dim, (lo, hi, hb)) in zip(xs, zip(dimensions, dim_bounds)):
            ln = ax.plot([xi, xi], [0.0, 1.0], color=style.divider_color, lw=0.85, zorder=1)[0]
            ln._pmf_is_grid = True
            top_v, bot_v = (hi, lo) if hb else (lo, hi)
            ax.text(xi, 1.04, f"{top_v:g}", ha="center", va="bottom", **_txt(style, "tick", color=MUTED))
            ax.text(xi, -0.04, f"{bot_v:g}", ha="center", va="top", **_txt(style, "tick", color=MUTED))

        leg_entries: list[dict[str, Any]] = []
        anchors: list[tuple[float, float]] = []
        _ls = ("-", (0, (4.2, 2.0)), (0, (1.6, 1.6)), (0, (5.0, 1.8, 1.2, 1.8)), ":")
        for si, s in enumerate(series):
            is_f = bool(s.get("focus", si == 0))
            col = s.get("color") or style.colors[si % len(style.colors)]
            ls = "-" if is_f else _ls[si % len(_ls)]
            ys = norm_mat[si]
            ax.plot(xs, ys, color=col, lw=1.60 if is_f else 1.0, linestyle=ls, alpha=0.95 if is_f else 0.78, zorder=5 if is_f else 3)
            if is_f:
                ax.scatter(xs, ys, s=22, facecolor=col, edgecolor=style.seam_color, lw=0.75, zorder=6)
            anchors.extend(zip(xs, ys))
            leg_entries.append({"kind": "line", "color": col, "ls": ls, "label": str(s["name"])})

        ax.set_xticks(xs)
        ax.set_xticklabels([str(d["label"]) for d in dimensions])
        ax.tick_params(axis="x", length=0, pad=12.0)

        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.06)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="parallel_profile",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"parallel": d_rep},
            meta={"n_dims": n_d, "n_series": len(series), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_bubble_matrix(
    size_matrix: Sequence[Sequence[float]],
    color_matrix: Sequence[Sequence[float]],
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    size_label: str = "Size",
    color_label: str = "Score",
    x_label: str = "",
    y_label: str = "",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """2D Balloon / Bubble Matrix encoding two quantitative metrics simultaneously (area + tonal color)."""
    sz = np.asarray(size_matrix, dtype=float)
    cl = np.asarray(color_matrix, dtype=float)
    if sz.ndim != 2 or sz.shape != cl.shape or not sz.size:
        raise ValueError("size_matrix and color_matrix must be nonempty 2D arrays of matching shape")
    nr, nc = sz.shape
    if len(row_labels) != nr or len(col_labels) != nc:
        raise ValueError("Labels must match matrix dimensions")

    default_aspect = "1:1" if (nr >= nc * 0.85 and nr >= 5) or style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    lo_c, hi_c = float(np.nanmin(cl)), float(np.nanmax(cl))
    if hi_c <= lo_c:
        hi_c = lo_c + 1.0
    s_max = max(float(np.nanmax(sz)), 1e-9)
    cmap = LinearSegmentedColormap.from_list(
        "pmf_bubble", [blend(style.colors[0], 0.18, PAPER), blend(style.colors[0], 0.56, PAPER), style.colors[0]]
    )
    norm = mpl.colors.Normalize(vmin=lo_c, vmax=hi_c)

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt, h_pt = style.width_in * 72.0, h_in * 72.0
        max_rl = max(len(str(r)) for r in row_labels)
        left_m = min(max(46.0, max_rl * 4.7 + 16.0), w_pt * 0.28)
        bot_m = 34.0 if x_label else 26.0
        top_m = 30.0
        cbar_w = 10.0
        right_m = 38.0 + cbar_w

        main_w = max(80.0, w_pt - left_m - right_m)
        main_h = max(60.0, h_pt - bot_m - top_m)
        ax = fig.add_axes([left_m / w_pt, bot_m / h_pt, main_w / w_pt, main_h / h_pt])
        style.style_axis(ax, grid="xy", keep_left=True)
        ax.set_xlim(-0.55, nc - 0.45)
        ax.set_ylim(nr - 0.45, -0.55)

        cell_pt = min(main_w / nc, main_h / nr)
        max_r_pt = min(cell_pt * 0.38, 12.5)
        max_area = np.pi * (max_r_pt ** 2)

        xs_all, ys_all, ss_all, cs_all = [], [], [], []
        for r in range(nr):
            for c_i in range(nc):
                if np.isfinite(sz[r, c_i]) and np.isfinite(cl[r, c_i]) and sz[r, c_i] > 0:
                    xs_all.append(float(c_i))
                    ys_all.append(float(r))
                    ss_all.append(max(12.0, (sz[r, c_i] / s_max) * max_area))
                    cs_all.append(cmap(norm(cl[r, c_i])))

        ax.scatter(xs_all, ys_all, s=ss_all, c=cs_all, edgecolor=style.seam_color, linewidth=0.75, zorder=4)
        ax.set_xticks(np.arange(nc))
        ax.set_xticklabels([str(c) for c in col_labels])
        ax.set_yticks(np.arange(nr))
        ax.set_yticklabels([str(r) for r in row_labels])
        if x_label:
            ax.set_xlabel(x_label)
        if y_label:
            ax.set_ylabel(y_label)

        cax = fig.add_axes([(left_m + main_w + 10.0) / w_pt, bot_m / h_pt, cbar_w / w_pt, main_h / h_pt])
        sm = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
        sm.set_array(cl)
        cb = fig.colorbar(sm, cax=cax)
        cb.outline.set_linewidth(0.45)
        cb.outline.set_edgecolor(style.divider_color)
        tick_fs = float(style.text("tick")["fontsize"])
        cb.ax.tick_params(labelsize=tick_fs, length=2.2, width=0.5, pad=2.5)
        cb.ax.set_title(color_label, fontsize=tick_fs, color=INK, pad=5.0, loc="left")

        if title:
            fig.text(left_m / w_pt, 0.982, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        note = right_note or f"Area ∝ {size_label}"
        fig.text((left_m + main_w) / w_pt, 0.982, note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, list(zip(xs_all, ys_all)), diameter_pt=5.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax, "colorbar": cax},
            archetype="bubble_matrix",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"bubble_matrix": d_rep},
            meta={"shape": [nr, nc], "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_volcano(
    points: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    effect_thresh: float = 1.0,
    p_thresh: float = 0.05,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Effect size (Δ)",
    y_label: str = r"$-\log_{10}(p)$",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Effect-size vs. statistical-significance Volcano Plot with selective landmark labeling.

    Each point dict: {label, effect, p_value (or neg_log10_p), annotate?, dx?, dy?}
    """
    if not points:
        raise ValueError("points cannot be empty")
    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    y_thr = float(-np.log10(max(p_thresh, 1e-300)))
    xs, ys = [], []
    for p in points:
        xs.append(float(p["effect"]))
        if "neg_log10_p" in p:
            ys.append(float(p["neg_log10_p"]))
        else:
            ys.append(float(-np.log10(max(float(p["p_value"]), 1e-300))))
    xs_a, ys_a = np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)
    if not (np.isfinite(xs_a).all() and np.isfinite(ys_a).all()):
        raise ValueError("Volcano coordinates must be finite")

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 34.0
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(44.0, 34.0, 16.0, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="xy", keep_left=True)

        x_bound = max(float(np.abs(xs_a).max()), effect_thresh * 1.35) * 1.22
        y_hi = max(float(ys_a.max()), y_thr * 1.4) * 1.18
        ax.set_xlim(-x_bound, x_bound)
        ax.set_ylim(0.0, y_hi)

        for vx in (-effect_thresh, effect_thresh):
            ln = ax.axvline(vx, color=MUTED, lw=0.72, linestyle=(0, (3.0, 2.2)), zorder=1.5)
            ln._pmf_is_grid = True
        hl = ax.axhline(y_thr, color=MUTED, lw=0.72, linestyle=(0, (3.0, 2.2)), zorder=1.5)
        hl._pmf_is_grid = True

        pos_m = (xs_a >= effect_thresh) & (ys_a >= y_thr)
        neg_m = (xs_a <= -effect_thresh) & (ys_a >= y_thr)
        null_m = ~(pos_m | neg_m)

        sc_null = ax.scatter(xs_a[null_m], ys_a[null_m], s=14, facecolor=to_rgba(MUTED, 0.34), edgecolor="none", zorder=2)
        sc_null._pmf_sample_cloud = True
        if pos_m.any():
            sc_p = ax.scatter(xs_a[pos_m], ys_a[pos_m], s=26, facecolor=style.colors[0], edgecolor=style.seam_color, lw=0.65, zorder=4)
            sc_p._pmf_sample_cloud = True
        if neg_m.any():
            sc_n = ax.scatter(xs_a[neg_m], ys_a[neg_m], s=26, facecolor=style.colors[1], edgecolor=style.seam_color, lw=0.65, zorder=4)
            sc_n._pmf_sample_cloud = True

        # Selective annotations: point inward near outer walls to never cross left/right spines
        for p, xv, yv in zip(points, xs_a, ys_a):
            if p.get("annotate"):
                col = style.colors[0] if xv >= 0 else style.colors[1]
                default_dx = (-6.0 if xv >= 0 else 6.0) if abs(xv) > 0.55 * x_bound else (6.0 if xv >= 0 else -6.0)
                dx = float(p.get("dx", default_dx))
                dy = float(p.get("dy", -3.0 if yv > 0.85 * y_hi else 4.0))
                ha = p.get("ha", "left" if dx >= 0 else "right")
                va = p.get("va", "top" if dy < 0 else "bottom")
                ax.annotate(str(p["label"]), xy=(xv, yv), xytext=(dx, dy), textcoords="offset points",
                            ha=ha, va=va, zorder=7, **_txt(style, "tick", color=col, bold=True))

        ax.set_xlabel(x_label)
        ax.set_ylabel(y_label)
        leg_entries = [
            {"kind": "marker", "color": style.colors[0], "label": f"Positive sig. ({int(pos_m.sum())})"},
            {"kind": "marker", "color": style.colors[1], "label": f"Negative sig. ({int(neg_m.sum())})"},
            {"kind": "marker", "color": to_rgba(MUTED, 0.45), "label": f"Null ({int(null_m.sum())})"},
        ]
        style.top_key(fig, leg_entries, y=0.985, right_note=right_note or f"p < {p_thresh:g}, |Δ| ≥ {effect_thresh:g}")
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        anchors = list(zip(xs_a[::max(1, len(xs_a) // 24)], ys_a[::max(1, len(ys_a) // 24)]))
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes={"main": ax},
            archetype="volcano",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"volcano": d_rep},
            meta={"n_points": len(points), "n_pos": int(pos_m.sum()), "n_neg": int(neg_m.sum()), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def _squarify_rects(items: list[tuple[str, float, str]], x: float, y: float, w: float, h: float) -> list[dict[str, Any]]:
    """Simple clean binary slice-and-dice squarified treemap layout."""
    if not items:
        return []
    if len(items) == 1:
        lbl, val, col = items[0]
        return [{"label": lbl, "value": val, "color": col, "x": x, "y": y, "w": w, "h": h}]
    tot = sum(it[1] for it in items)
    half = tot * 0.5
    acc = 0.0
    split = 1
    for i in range(len(items) - 1):
        acc += items[i][1]
        if acc >= half:
            split = i + 1
            break
    left_it, right_it = items[:split], items[split:]
    frac = sum(it[1] for it in left_it) / max(tot, 1e-12)
    if w >= h:
        return (
            _squarify_rects(left_it, x, y, w * frac, h)
            + _squarify_rects(right_it, x + w * frac, y, w * (1.0 - frac), h)
        )
    return (
        _squarify_rects(left_it, x, y + h * (1.0 - frac), w, h * frac)
        + _squarify_rects(right_it, x, y, w, h * (1.0 - frac))
    )


def draw_treemap(
    parts: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    unit: str = "",
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Squarified glass Treemap for hierarchical corpus, token, latency, or failure taxonomies."""
    if not parts:
        raise ValueError("parts cannot be empty")
    parsed = sorted(
        [(str(p["label"]), float(p["value"]), p.get("color") or style.colors[i % len(style.colors)])
         for i, p in enumerate(parts)],
        key=lambda t: -t[1],
    )
    tot = sum(t[1] for t in parsed)
    if tot <= 0 or any(t[1] < 0 or not np.isfinite(t[1]) for t in parsed):
        raise ValueError("Treemap values must be nonnegative finite numbers with positive sum")

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        pad_x = 12.0
        pad_b = 10.0
        pad_t = 22.0 if (title or right_note) else 10.0
        rects = _squarify_rects(parsed, pad_x, pad_b, W - 2.0 * pad_x, H - pad_b - pad_t)

        anchors: list[tuple[float, float]] = []
        for r in rects:
            col = r["color"]
            comp_hex = blend(col, 0.86, PAPER)
            ax.add_patch(Rectangle((r["x"], r["y"]), r["w"], r["h"],
                                   facecolor=comp_hex, edgecolor=style.seam_color, linewidth=1.35, zorder=3))
            cx, cy = r["x"] + 0.5 * r["w"], r["y"] + 0.5 * r["h"]
            anchors.append((cx, cy))
            pct = r["value"] / tot * 100.0
            if r["w"] >= 46.0 and r["h"] >= 26.0:
                c_w = pair_contrast("#FFFFFF", comp_hex)["contrast"]
                c_i = pair_contrast(INK, comp_hex)["contrast"]
                t_col = "#FFFFFF" if c_w >= c_i else INK
                val_s = f"{pct:.1f}% ({r['value']:g}{(' ' + unit) if unit else ''})" if r["w"] >= 82.0 else f"{pct:.0f}%"
                ax.text(cx, cy + 4.5, r["label"], ha="center", va="center", zorder=6,
                        **_txt(style, "label", color=t_col, on=comp_hex, bold=True))
                ax.text(cx, cy - 6.5, val_s, ha="center", va="center", zorder=6,
                        **_txt(style, "tick", color=t_col, on=comp_hex, bold=False))
            elif r["w"] >= 26.0 and r["h"] >= 16.0:
                c_w = pair_contrast("#FFFFFF", comp_hex)["contrast"]
                c_i = pair_contrast(INK, comp_hex)["contrast"]
                t_col = "#FFFFFF" if c_w >= c_i else INK
                ax.text(cx, cy, f"{pct:.0f}%", ha="center", va="center", zorder=6,
                        **_txt(style, "tick", color=t_col, on=comp_hex, bold=True))

        if title:
            ax.text(pad_x, H - 8.0, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note:
            ax.text(W - pad_x, H - 8.0, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        frame_pt = (pad_x, pad_b, W - pad_x, H - pad_t)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=6.0, axes="")
        return RenderResult(
            fig=fig,
            axes={"canvas": ax},
            archetype="treemap",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"treemap": d_rep},
            meta={"n_parts": len(parsed), "total": tot, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
