"""Scientific curve grids, annotated heatmaps, diagnostic curves, and faceted small multiples."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap, to_rgba
import matplotlib.pyplot as plt
import numpy as np

from ..geometry import dist_from_axes, resolve_figure_height
from ..kernels import binary_curves, calibration_bins, empirical_curve, performance_profile
from ..palette import pair_contrast
from ..style import GLASS, INK, MUTED, PAPER, PaperStyle, blend, glass
from .canvas import RenderResult, _txt, editorial_canvas

_MARKERS = ("o", "s", "D", "^", "v", "P", "X")
_DASHES = ("-", (0, (4.2, 2.0)), (0, (1.5, 1.5)), (0, (5.0, 1.8, 1.2, 1.8)), ":")


def draw_curve_grid(
    panels: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    ncols: int | None = None,
    aspect: str | None = None,
    height_in: float | None = None,
    share_y: bool = False,
    legend_entries: Sequence[Mapping[str, Any]] | None = None,
    right_note: str | None = None,
    title: str | None = None,
) -> RenderResult:
    """Multi-panel or single-panel scientific curves with optional shaded uncertainty bands.

    Each panel dict supports:
      - title: concise '(a) ...' subpanel header
      - series: list of dicts {name, x, y, low?, high?, color?, marker?, ls?, focus?, lw?}
      - x_label, y_label, x_scale ('linear'|'log'), y_scale ('linear'|'log')
      - x_lim, y_lim, x_ticks, x_ticklabels, y_ticks
      - vlines: list of {x, label?, color?, ls?}
      - hlines: list of {y, label?, color?, ls?}
      - annotations: list of {x, y, text, dx?, dy?, color?, ha?, va?}
    """
    if not panels:
        raise ValueError("panels cannot be empty")
    n_p = len(panels)
    nc = int(ncols) if ncols is not None else (n_p if n_p <= 3 else 2)
    nr = (n_p + nc - 1) // nc
    default_aspect = "1:1" if (nr >= 2 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    # Collect unified legend entries across panels if not explicitly supplied
    auto_leg: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    color_map: dict[str, tuple[str, str, Any, bool]] = {}
    for p in panels:
        for idx, s in enumerate(p.get("series", [])):
            nm = str(s.get("name", f"S{idx}"))
            if nm not in seen_names:
                seen_names.add(nm)
                is_focus = bool(s.get("focus", False))
                col = s.get("color") or (style.colors[0] if is_focus else style.colors[(len(color_map)) % len(style.colors)])
                mk = s.get("marker", None)
                ls = s.get("ls", "-" if is_focus else _DASHES[len(color_map) % len(_DASHES)])
                color_map[nm] = (col, mk, ls, is_focus)
                auto_leg.append({"kind": "line", "color": col, "marker": mk, "ls": ls, "label": nm})

    leg_use = list(legend_entries) if legend_entries is not None else (auto_leg if len(auto_leg) > 1 else [])

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        has_subhdr = any(p.get("title") for p in panels)
        top_m = 36.0 if (leg_use or title or right_note) else 16.0
        if (leg_use or title) and has_subhdr:
            top_m = 46.0
        left_m = 44.0
        bot_m = 34.0
        right_m = 14.0
        gap_x = 28.0 if not share_y else 16.0
        gap_y = 38.0 if nr >= 2 else 22.0

        boxes = style.panels(
            h_pt,
            columns=tuple(1.0 for _ in range(nc)),
            rows=tuple(1.0 for _ in range(nr)),
            margins=(left_m, bot_m, right_m, top_m),
            gap=(gap_x, gap_y),
        )

        axes: dict[str, Any] = {}
        panels_dist: dict[str, dict[str, Any]] = {}
        for idx, p in enumerate(panels):
            ax = fig.add_axes(boxes[idx])
            style.style_axis(ax, grid="y", keep_left=True)
            if p.get("x_scale") == "log":
                ax.set_xscale("log")
            if p.get("y_scale") == "log":
                ax.set_yscale("log")

            anchors: list[tuple[float, float]] = []
            for s_i, s in enumerate(p.get("series", [])):
                nm = str(s.get("name", f"S{s_i}"))
                xs = np.asarray(s["x"], dtype=float)
                ys = np.asarray(s["y"], dtype=float)
                if len(xs) != len(ys) or not len(xs) or not (np.isfinite(xs).all() and np.isfinite(ys).all()):
                    raise ValueError(f"Panel {idx} series '{nm}' requires aligned finite x and y")
                c_def, mk_def, ls_def, f_def = color_map[nm]
                col = s.get("color") or c_def
                mk = s.get("marker", mk_def)
                ls = s.get("ls", ls_def)
                is_focus = bool(s.get("focus", f_def))
                lw = float(s.get("lw", 1.50 if is_focus else 1.05))
                z = 6 if is_focus else 4

                if "low" in s and "high" in s:
                    lo = np.asarray(s["low"], dtype=float)
                    hi = np.asarray(s["high"], dtype=float)
                    if len(lo) == len(xs) and len(hi) == len(xs) and np.isfinite(lo).all() and np.isfinite(hi).all():
                        ax.fill_between(xs, lo, hi, facecolor=to_rgba(col, 0.16 if is_focus else 0.10),
                                        edgecolor="none", zorder=z - 2)
                elif "std" in s:
                    sd = np.asarray(s["std"], dtype=float)
                    ax.fill_between(xs, ys - sd, ys + sd, facecolor=to_rgba(col, 0.16 if is_focus else 0.10),
                                    edgecolor="none", zorder=z - 2)

                show_markers = mk not in (None, "", "none") and len(xs) <= 18
                ax.plot(
                    xs, ys, color=col, linewidth=lw, linestyle=ls,
                    marker=mk if show_markers else None,
                    markersize=4.4 if is_focus else 3.6,
                    markerfacecolor=col if is_focus else style.card_bg,
                    markeredgecolor=style.seam_color if is_focus else col,
                    markeredgewidth=0.75 if is_focus else 0.85,
                    zorder=z, label=nm,
                )
                step = max(1, len(xs) // 10)
                anchors.extend(zip(xs[::step], ys[::step]))

            for vl in p.get("vlines", []):
                vx = float(vl["x"])
                vc = vl.get("color", MUTED)
                ln = ax.axvline(vx, color=vc, lw=0.78, linestyle=vl.get("ls", (0, (3.0, 2.2))), zorder=2)
                ln._pmf_is_grid = True
                if vl.get("label"):
                    ax.annotate(
                        str(vl["label"]), xy=(vx, 0.96), xycoords=("data", "axes fraction"),
                        xytext=(3, 0), textcoords="offset points", ha="left", va="top",
                        **_txt(style, "tick", color=vc),
                    )
            for hl in p.get("hlines", []):
                hy = float(hl["y"])
                hc = hl.get("color", MUTED)
                ln = ax.axhline(hy, color=hc, lw=0.75, linestyle=hl.get("ls", (0, (3.0, 2.2))), zorder=2)
                ln._pmf_is_grid = True
                if hl.get("label"):
                    ax.annotate(
                        str(hl["label"]), xy=(0.98, hy), xycoords=("axes fraction", "data"),
                        xytext=(0, 3), textcoords="offset points", ha="right", va="bottom",
                        **_txt(style, "tick", color=hc),
                    )

            if p.get("x_lim"):
                ax.set_xlim(*p["x_lim"])
            if p.get("y_lim"):
                ax.set_ylim(*p["y_lim"])
            if p.get("x_ticks") is not None:
                ax.set_xticks(p["x_ticks"])
                if p.get("x_ticklabels") is not None:
                    ax.set_xticklabels(p["x_ticklabels"])
            if p.get("y_ticks") is not None:
                ax.set_yticks(p["y_ticks"])
            if p.get("x_label"):
                ax.set_xlabel(str(p["x_label"]))
            if p.get("y_label") and (not share_y or (idx % nc == 0)):
                ax.set_ylabel(str(p["y_label"]))
            if share_y and (idx % nc != 0):
                ax.tick_params(axis="y", labelleft=False)
            if p.get("title"):
                style.section_header(ax, str(p["title"]), loc="left", y=1.04)

            for ann in p.get("annotations", []):
                ax.annotate(
                    str(ann["text"]),
                    xy=(float(ann["x"]), float(ann["y"])),
                    xytext=(float(ann.get("dx", 6.0)), float(ann.get("dy", 6.0))),
                    textcoords="offset points",
                    ha=ann.get("ha", "left"),
                    va=ann.get("va", "bottom"),
                    zorder=9,
                    **_txt(style, "tick", color=ann.get("color", INK), bold=bool(ann.get("bold", False))),
                )

            axes[f"p{idx}"] = ax
            fig.canvas.draw()
            panels_dist[f"p{idx}"] = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)

        if share_y and len(axes) > 1:
            ylo = min(ax.get_ylim()[0] for ax in axes.values())
            yhi = max(ax.get_ylim()[1] for ax in axes.values())
            for ax in axes.values():
                ax.set_ylim(ylo, yhi)

        if title and not leg_use:
            fig.text(0.02, 0.985, title, ha="left", va="top", **_txt(style, "panel", color=INK))
            if right_note:
                fig.text(0.98, 0.985, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
        elif leg_use:
            style.top_key(fig, leg_use, y=0.985, right_note=right_note)
        elif right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        return RenderResult(
            fig=fig,
            axes=axes,
            archetype="curve_grid",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist=panels_dist,
            meta={"n_panels": n_p, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_annotated_heatmap(
    matrix: Sequence[Sequence[float]],
    row_labels: Sequence[str],
    col_labels: Sequence[str],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    fmt: str = ".1f",
    diverging: bool = False,
    center: float = 0.0,
    vmin: float | None = None,
    vmax: float | None = None,
    highlight_best: str | None = None,  # "max" | "min" | None
    x_label: str = "",
    y_label: str = "",
    cbar_label: str = "",
    marginal_means: bool = False,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Publication-grade annotated 2D matrix heatmap using a tonal-luxe style-derived colormap.

    Automatically guarantees WCAG >= 4.5:1 cell text contrast on every tile and optional
    best-cell Hero border highlight or right-side row-mean marginal strip.
    """
    arr = np.asarray(matrix, dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        raise ValueError("matrix must be a nonempty 2D numeric array")
    nr, nc = arr.shape
    if len(row_labels) != nr or len(col_labels) != nc:
        raise ValueError("row_labels and col_labels must match matrix shape")

    finite = arr[np.isfinite(arr)]
    if not len(finite):
        raise ValueError("matrix contains no finite values")

    if diverging:
        bound = max(abs(float(finite.min()) - center), abs(float(finite.max()) - center), 1e-6)
        lo = float(vmin) if vmin is not None else center - bound
        hi = float(vmax) if vmax is not None else center + bound
        cmap = LinearSegmentedColormap.from_list(
            "pmf_div", [style.colors[1], blend(style.colors[1], 0.42, PAPER), "#FAFBFD",
                        blend(style.colors[0], 0.42, PAPER), style.colors[0]]
        )
    else:
        lo = float(vmin) if vmin is not None else float(finite.min())
        hi = float(vmax) if vmax is not None else float(finite.max())
        if hi <= lo:
            hi = lo + 1.0
        mid_col = blend(style.colors[0], 0.52, PAPER)
        light_col = blend(style.colors[0], 0.14, PAPER)
        cmap = LinearSegmentedColormap.from_list("pmf_seq", [light_col, mid_col, style.colors[0]])

    default_aspect = "1:1" if (nr >= nc * 0.85 and nr >= 5) or style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        max_rl = max(len(str(r)) for r in row_labels)
        left_m = min(max(44.0, max_rl * 4.7 + 16.0), w_pt * 0.28)
        bot_m = 34.0 if x_label else 24.0
        top_m = 30.0 if (title or right_note) else 14.0
        cbar_w = 10.0
        marg_w = 52.0 if marginal_means else 0.0
        right_m = 36.0 + cbar_w + (marg_w + 10.0 if marginal_means else 0.0)

        main_w = max(80.0, w_pt - left_m - right_m)
        main_h = max(60.0, h_pt - bot_m - top_m)
        ax = fig.add_axes([left_m / w_pt, bot_m / h_pt, main_w / w_pt, main_h / h_pt])
        ax.set_facecolor(PAPER)
        for sp in ax.spines.values():
            sp.set_visible(False)

        norm = mpl.colors.Normalize(vmin=lo, vmax=hi)
        sm_cmap = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
        sm_cmap.set_array(arr)
        ax.set_xlim(-0.5, nc - 0.5)
        ax.set_ylim(nr - 0.5, -0.5)

        ax.set_xticks(np.arange(nc))
        ax.set_xticklabels([str(c) for c in col_labels])
        ax.set_yticks(np.arange(nr))
        ax.set_yticklabels([str(r) for r in row_labels])
        ax.tick_params(which="major", length=0, pad=4.5)
        if x_label:
            ax.set_xlabel(x_label)
        if y_label:
            ax.set_ylabel(y_label)

        best_idx = None
        if highlight_best == "max":
            best_idx = np.unravel_index(int(np.nanargmax(arr)), arr.shape)
        elif highlight_best == "min":
            best_idx = np.unravel_index(int(np.nanargmin(arr)), arr.shape)

        # Auto-scale cell font size to cell physical dimensions
        cell_w_pt = main_w / nc
        cell_h_pt = main_h / nr
        tick_fs = float(style.text("tick")["fontsize"])
        cell_fs = min(tick_fs, max(5.6, min(cell_h_pt * 0.48, cell_w_pt * 0.24)))

        anchors: list[tuple[float, float]] = []
        for r in range(nr):
            for c_i in range(nc):
                val = arr[r, c_i]
                if not np.isfinite(val):
                    continue
                rgba = cmap(norm(val))
                tile_hex = mpl.colors.to_hex(rgba[:3])
                ax.add_patch(plt.Rectangle(
                    (c_i - 0.5, r - 0.5), 1.0, 1.0,
                    facecolor=tile_hex, edgecolor=PAPER, linewidth=1.15, zorder=2,
                ))
                c_white = pair_contrast("#FFFFFF", tile_hex)["contrast"]
                c_ink = pair_contrast(INK, tile_hex)["contrast"]
                if c_white >= c_ink and c_white >= 4.5:
                    txt_col = "#FFFFFF"
                elif c_ink >= 4.5:
                    txt_col = INK
                else:
                    c_black = pair_contrast("#000000", tile_hex)["contrast"]
                    txt_col = "#FFFFFF" if c_white >= c_black else "#000000"
                is_best = best_idx == (r, c_i)
                ax.text(
                    c_i, r, format(val, fmt), ha="center", va="center",
                    fontsize=cell_fs, fontweight="bold" if is_best else "normal",
                    color=txt_col, zorder=6,
                )
                if is_best:
                    ax.add_patch(plt.Rectangle(
                        (c_i - 0.47, r - 0.47), 0.94, 0.94,
                        fill=False, edgecolor=INK, linewidth=1.30, zorder=7,
                    ))
                anchors.append((float(c_i), float(r)))

        axes: dict[str, Any] = {"main": ax}
        cur_x = left_m + main_w + 8.0

        if marginal_means:
            ax_m = fig.add_axes([cur_x / w_pt, bot_m / h_pt, marg_w / w_pt, main_h / h_pt], sharey=ax)
            style.style_axis(ax_m, grid="x", keep_left=False)
            row_means = np.nanmean(arr, axis=1)
            ys = np.arange(nr)
            m_min = min(0.0, float(np.nanmin(row_means)))
            m_max = max(float(np.nanmax(row_means)), 1e-6)
            ax_m.barh(ys, row_means, height=0.58, facecolor=glass(style.colors[0], "fill"), edgecolor="none", zorder=3)
            ax_m.set_xlim(m_min, m_max * 1.28)
            ax_m.tick_params(axis="y", left=False, labelleft=False)
            ax_m.set_xlabel("Mean", fontsize=tick_fs)
            for yi, mv in zip(ys, row_means):
                ax_m.text(mv + m_max * 0.04, yi, format(mv, fmt), ha="left", va="center",
                          **_txt(style, "tick", color=style.colors[0], bold=True))
            axes["marginal"] = ax_m
            cur_x += marg_w + 10.0

        cax = fig.add_axes([cur_x / w_pt, bot_m / h_pt, cbar_w / w_pt, main_h / h_pt])
        cb = fig.colorbar(sm_cmap, cax=cax)
        cb.outline.set_linewidth(0.45)
        cb.outline.set_edgecolor(style.divider_color)
        cb.ax.tick_params(labelsize=tick_fs, length=2.2, width=0.5, pad=2.5)
        if cbar_label:
            cb.ax.set_title(cbar_label, fontsize=tick_fs, color=INK, pad=5.0, loc="left")
        axes["colorbar"] = cax

        if title:
            fig.text(left_m / w_pt, 0.978, title, ha="left", va="top", **_txt(style, "panel", color=INK))
        if right_note:
            fig.text(0.98, 0.978, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes=axes,
            archetype="annotated_heatmap",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={"heatmap": d_rep},
            meta={"shape": [nr, nc], "diverging": diverging, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_diagnostic_curves(
    series: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    mode: str = "pr",  # "pr" | "roc" | "calibration" | "ecdf" | "ccdf" | "performance_profile"
    aspect: str | None = None,
    height_in: float | None = None,
    iso_f1: Sequence[float] = (0.2, 0.4, 0.6, 0.8),
    x_label: str | None = None,
    y_label: str | None = None,
    title: str | None = None,
    right_note: str | None = None,
) -> RenderResult:
    """Unified publication renderer for PR (with iso-F1 contours), ROC, Calibration, ECDF/CCDF, and Performance Profiles.

    Accepts either precomputed `(x, y)` knots OR raw `(labels, scores)` / `samples` (computed cleanly via figkit.kernels).
    """
    if mode not in ("pr", "roc", "calibration", "ecdf", "ccdf", "performance_profile"):
        raise ValueError(f"Unsupported diagnostic mode '{mode}'")
    if not series:
        raise ValueError("series cannot be empty")

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 34.0 if (title or right_note or len(series) > 1) else 18.0
        if mode == "calibration":
            boxes = style.panels(h_pt, columns=(1.0,), rows=(2.6, 1.0), margins=(44, 32, 16, top_m), gap=(12, 10))
            ax = fig.add_axes(boxes[0])
            ax_hist = fig.add_axes(boxes[1], sharex=ax)
            style.style_axis(ax, grid="xy", keep_left=True)
            style.style_axis(ax_hist, grid="y", keep_left=True)
            ax.tick_params(axis="x", labelbottom=False)
            axes: dict[str, Any] = {"main": ax, "counts": ax_hist}
        else:
            boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(44, 34, 16, top_m), gap=(12, 12))
            ax = fig.add_axes(boxes[0])
            style.style_axis(ax, grid="xy", keep_left=True)
            ax_hist = None
            axes = {"main": ax}

        # Mode-specific reference geometry
        if mode == "pr":
            ax.set_xlim(0.0, 1.02)
            ax.set_ylim(0.0, 1.03)
            for f1 in iso_f1:
                x_iso = np.linspace(f1 / (2.0 - f1) + 1e-4, 1.0, 250)
                y_iso = f1 * x_iso / (2.0 * x_iso - f1)
                ln = ax.plot(x_iso, y_iso, color=MUTED, lw=0.62, linestyle=(0, (2.4, 2.2)), alpha=0.72, zorder=1)[0]
                ln._pmf_is_grid = True
                lx = min(0.95, max(f1 / (2.0 - f1) + 0.08, 0.88 if f1 >= 0.6 else f1 + 0.14))
                ly = f1 * lx / (2.0 * lx - f1)
                if 0.06 <= ly <= 0.94:
                    ax.text(lx, ly, f"F1={f1:.1f}", ha="center", va="center", zorder=2,
                            bbox=dict(facecolor=style.plot_bg, edgecolor="none", pad=0.8, alpha=0.88),
                            **_txt(style, "tick", color=MUTED))
            ax.set_xlabel(x_label or "Recall")
            ax.set_ylabel(y_label or "Precision")
        elif mode == "roc":
            ax.set_xlim(0.0, 1.02)
            ax.set_ylim(0.0, 1.03)
            ln = ax.plot([0.0, 1.0], [0.0, 1.0], color=MUTED, lw=0.72, linestyle=(0, (3.0, 2.5)), zorder=1)[0]
            ln._pmf_is_grid = True
            ax.set_xlabel(x_label or "False Positive Rate")
            ax.set_ylabel(y_label or "True Positive Rate")
        elif mode == "calibration":
            ax.set_xlim(0.0, 1.0)
            ax.set_ylim(0.0, 1.02)
            ln = ax.plot([0.0, 1.0], [0.0, 1.0], color=MUTED, lw=0.75, linestyle=(0, (3.0, 2.5)), zorder=1)[0]
            ln._pmf_is_grid = True
            ax.set_ylabel(y_label or "Observed Accuracy")
            ax_hist.set_xlabel(x_label or "Predicted Confidence")
            ax_hist.set_ylabel("Count")
        elif mode in ("ecdf", "ccdf"):
            ax.set_ylim(-0.02, 1.04)
            ax.set_xlabel(x_label or "Value")
            ax.set_ylabel(y_label or ("CCDF  P(X > x)" if mode == "ccdf" else "ECDF  P(X ≤ x)"))
        elif mode == "performance_profile":
            ax.set_ylim(-0.02, 1.05)
            ax.set_xlabel(x_label or "Cost ratio factor τ (lower is closer to best)")
            ax.set_ylabel(y_label or "Fraction of tasks solved")

        anchors: list[tuple[float, float]] = []
        leg_entries: list[dict[str, Any]] = []
        for idx, s in enumerate(series):
            nm = str(s.get("name", f"Method {idx + 1}"))
            is_focus = bool(s.get("focus", idx == 0))
            col = s.get("color") or style.colors[idx % len(style.colors)]
            ls = s.get("ls", "-" if is_focus else _DASHES[idx % len(_DASHES)])
            lw = float(s.get("lw", 1.50 if is_focus else 1.05))
            z = 6 if is_focus else 4

            if mode in ("pr", "roc"):
                if "labels" in s and "scores" in s:
                    bc = binary_curves(s["labels"], s["scores"])
                    xs, ys = (bc["recall"], bc["precision"]) if mode == "pr" else (bc["fpr"], bc["tpr"])
                else:
                    xs, ys = np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)
                ax.step(xs, ys, where="post", color=col, lw=lw, linestyle=ls, zorder=z)
            elif mode == "calibration":
                if "labels" in s and "probabilities" in s:
                    edges = np.linspace(0.0, 1.0, int(s.get("n_bins", 11)))
                    cb = calibration_bins(s["labels"], s["probabilities"], edges)
                    xs, ys, cnts = cb["mean_probability"], cb["observed_rate"], cb["count"]
                else:
                    xs = np.asarray(s["x"], dtype=float)
                    ys = np.asarray(s["y"], dtype=float)
                    cnts = np.asarray(s.get("counts", np.ones_like(xs)), dtype=float)
                valid = np.isfinite(xs) & np.isfinite(ys)
                mk = s.get("marker", _MARKERS[idx % len(_MARKERS)])
                ax.plot(xs[valid], ys[valid], color=col, lw=lw, linestyle=ls, marker=mk,
                        markersize=4.5 if is_focus else 3.8,
                        markerfacecolor=col if is_focus else style.card_bg,
                        markeredgecolor=style.seam_color if is_focus else col,
                        markeredgewidth=0.82, zorder=z)
                if is_focus and ax_hist is not None:
                    w_bar = 0.72 / max(len(xs), 1)
                    ax_hist.bar(xs[valid], cnts[valid], width=w_bar, facecolor=glass(col, "fill"),
                                edgecolor="none", zorder=3)
            elif mode in ("ecdf", "ccdf"):
                if "samples" in s:
                    xs, ys = empirical_curve(s["samples"], complementary=(mode == "ccdf"))
                else:
                    xs, ys = np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)
                ax.step(xs, ys, where="post", color=col, lw=lw, linestyle=ls, zorder=z)
            elif mode == "performance_profile":
                xs, ys = np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)
                ax.step(xs, ys, where="post", color=col, lw=lw, linestyle=ls, zorder=z)

            leg_entries.append({"kind": "line", "color": col, "ls": ls, "label": nm})
            valid_xy = [(float(x), float(y)) for x, y in zip(xs, ys) if np.isfinite(x) and np.isfinite(y)]
            step = max(1, len(valid_xy) // 12)
            anchors.extend(valid_xy[::step])

        style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig,
            axes=axes,
            archetype="diagnostic_curves",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist={mode: d_rep},
            meta={"mode": mode, "n_series": len(series), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_small_multiples(
    facets: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    kind: str = "bar",  # "bar" | "lollipop" | "line"
    ncols: int | None = None,
    aspect: str | None = None,
    height_in: float | None = None,
    share_y: bool = False,
    y_label: str = "",
    value_fmt: str = ".1f",
    show_values: bool = False,
    right_note: str | None = None,
) -> RenderResult:
    """Clean faceted small-multiples grid (1x3, 1x4, 2x2, 2x3) for multi-dataset / multi-modality comparisons.

    Each facet dict:
      - title: panel header (e.g., '(a) HotpotQA')
      - categories: list of x-axis labels (for bar/lollipop) or numeric x (for line)
      - series: list of {name, values, focus?, color?}
    """
    if kind not in ("bar", "lollipop", "line"):
        raise ValueError("kind must be 'bar', 'lollipop', or 'line'")
    if not facets:
        raise ValueError("facets cannot be empty")
    n_f = len(facets)
    nc = int(ncols) if ncols is not None else (n_f if n_f <= 4 else (3 if n_f in (5, 6) else 2))
    nr = (n_f + nc - 1) // nc
    default_aspect = "1:1" if (nr >= 2 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )

    # Consistent series color/marker assignment across all facets
    s_meta: dict[str, dict[str, Any]] = {}
    leg_entries: list[dict[str, Any]] = []
    for fc in facets:
        for idx, s in enumerate(fc.get("series", [])):
            nm = str(s["name"])
            if nm not in s_meta:
                is_f = bool(s.get("focus", False))
                col = s.get("color") or (style.colors[0] if is_f else style.colors[len(s_meta) % len(style.colors)])
                mk = _MARKERS[len(s_meta) % len(_MARKERS)]
                s_meta[nm] = {"color": col, "focus": is_f, "marker": mk, "idx": len(s_meta)}
                leg_entries.append({
                    "kind": "patch" if kind == "bar" else "line",
                    "color": glass(col, "hero" if is_f else "fill") if kind == "bar" else col,
                    "marker": None if kind == "bar" else mk,
                    "label": nm,
                })

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        h_pt = h_in * 72.0
        top_m = 44.0 if leg_entries else 26.0
        boxes = style.panels(
            h_pt,
            columns=tuple(1.0 for _ in range(nc)),
            rows=tuple(1.0 for _ in range(nr)),
            margins=(42.0, 30.0, 12.0, top_m),
            gap=(24.0 if not share_y else 14.0, 36.0 if nr >= 2 else 18.0),
        )

        axes: dict[str, Any] = {}
        panels_dist: dict[str, dict[str, Any]] = {}
        for idx, fc in enumerate(facets):
            ax = fig.add_axes(boxes[idx])
            style.style_axis(ax, grid="y", keep_left=True)
            cats = fc["categories"]
            s_list = fc["series"]
            n_c = len(cats)
            n_s = len(s_list)
            anchors: list[tuple[float, float]] = []

            if kind == "bar":
                x_base = np.arange(n_c, dtype=float)
                bar_w = min(0.72 / max(n_s, 1), 0.34)
                offs = (np.arange(n_s) - 0.5 * (n_s - 1)) * bar_w
                ymax = 0.0
                for si, s in enumerate(s_list):
                    sm = s_meta[str(s["name"])]
                    vals = np.asarray(s["values"], dtype=float)
                    ymax = max(ymax, float(np.nanmax(vals)))
                    fcol = glass(sm["color"], "hero" if sm["focus"] else "soft")
                    ax.bar(x_base + offs[si], vals, width=bar_w * 0.88, facecolor=fcol,
                           edgecolor=style.seam_color, linewidth=0.5, zorder=4 if sm["focus"] else 3)
                    for xv, yv in zip(x_base + offs[si], vals):
                        anchors.append((float(xv), float(yv)))
                        if show_values and sm["focus"]:
                            ax.annotate(format(yv, value_fmt), xy=(xv, yv), xytext=(0, 3), textcoords="offset points",
                                        ha="center", va="bottom", **_txt(style, "tick", color=sm["color"], bold=True))
                ax.set_xticks(x_base)
                ax.set_xticklabels([str(c) for c in cats])
                ax.set_ylim(0.0, ymax * (1.22 if show_values else 1.14))
            elif kind == "lollipop":
                x_base = np.arange(n_c, dtype=float)
                span = min(0.55, 0.18 * n_s)
                offs = np.linspace(-span / 2.0, span / 2.0, n_s) if n_s > 1 else [0.0]
                for si, s in enumerate(s_list):
                    sm = s_meta[str(s["name"])]
                    vals = np.asarray(s["values"], dtype=float)
                    xs = x_base + offs[si]
                    ax.vlines(xs, 0.0, vals, color=sm["color"], lw=1.25 if sm["focus"] else 0.90, zorder=3)
                    ax.scatter(xs, vals, s=30 if sm["focus"] else 20, marker=sm["marker"],
                               facecolor=sm["color"] if sm["focus"] else style.card_bg,
                               edgecolor=style.seam_color if sm["focus"] else sm["color"],
                               linewidth=0.85, zorder=5 if sm["focus"] else 4)
                    anchors.extend(zip(xs, vals))
                ax.set_xticks(x_base)
                ax.set_xticklabels([str(c) for c in cats])
                ax.set_ylim(bottom=0.0)
            else:
                xs = np.asarray(cats, dtype=float)
                for si, s in enumerate(s_list):
                    sm = s_meta[str(s["name"])]
                    vals = np.asarray(s["values"], dtype=float)
                    ax.plot(xs, vals, color=sm["color"], lw=1.45 if sm["focus"] else 1.0,
                            linestyle="-" if sm["focus"] else _DASHES[sm["idx"] % len(_DASHES)],
                            marker=sm["marker"] if len(xs) <= 12 else None,
                            markersize=4.0 if sm["focus"] else 3.2,
                            markerfacecolor=sm["color"] if sm["focus"] else style.card_bg,
                            markeredgecolor=style.seam_color if sm["focus"] else sm["color"],
                            markeredgewidth=0.8, zorder=5 if sm["focus"] else 3)
                    anchors.extend(zip(xs, vals))

            if y_label and (idx % nc == 0):
                ax.set_ylabel(y_label)
            if share_y and (idx % nc != 0):
                ax.tick_params(axis="y", labelleft=False)
            if fc.get("title"):
                style.section_header(ax, str(fc["title"]), loc="left", y=1.04)

            axes[f"f{idx}"] = ax
            fig.canvas.draw()
            panels_dist[f"f{idx}"] = dist_from_axes(ax, anchors, diameter_pt=5.0, target_width_in=style.width_in)

        if share_y and len(axes) > 1:
            ylo = min(ax.get_ylim()[0] for ax in axes.values())
            yhi = max(ax.get_ylim()[1] for ax in axes.values())
            for ax in axes.values():
                ax.set_ylim(ylo, yhi)

        if leg_entries:
            style.top_key(fig, leg_entries, y=0.985, right_note=right_note)
        elif right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        return RenderResult(
            fig=fig,
            axes=axes,
            archetype="small_multiples",
            width_in=style.width_in,
            height_in=h_in,
            panels_dist=panels_dist,
            meta={"kind": kind, "n_facets": n_f, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
