"""Frontier & dual-scale primitives: draw_budget_frontier and draw_dual_track."""
from __future__ import annotations

from typing import Any, Mapping, Sequence
import matplotlib as mpl
from matplotlib.colors import to_rgba
import matplotlib.pyplot as plt
import numpy as np

from ..geometry import dist_from_axes, resolve_figure_height
from ..audit import observed_pareto_front
from ..style import GLASS, GRID, INK, MUTED, PAPER, PaperStyle, blend, glass, label_ink
from .canvas import RenderResult, _txt


def draw_budget_frontier(
    points: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Cost",
    y_label: str = "Score",
    log_x: bool = True,
    lower_x_better: bool = True,
    higher_y_better: bool = True,
    references: Sequence[Mapping[str, Any]] = (),
    focus_color: str | None = None,
    other_color: str = MUTED,
    span_bracket: tuple[float, float, str] | None = None,
    regimes: Sequence[Mapping[str, Any]] = (),
    legend_entries: Sequence[Mapping[str, Any]] = (),
    pareto_zone: tuple[float, float, float, float] | None = None,
    scope_note: str | None = None,
    scope_loc: str = "lower right",
    right_note: str | None = None,
    title: str | None = None,
    subtitle: str | None = None,
) -> RenderResult:
    """Stepwise budget/Pareto frontier with hollow dominated points and optional 0-cost gutter."""
    if not points:
        raise ValueError("points cannot be empty")
    c_focus = focus_color or style.colors[0]
    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        top_m = 52 if (title or right_note) else 38
        if span_bracket:
            top_m = max(top_m, 58)
        if references:
            boxes = style.panels(h_pt, columns=(0.24, 1.0), rows=(1.0,), margins=(42, 36, 16, top_m), gap=(12, 12))
            ax_ref, ax = fig.add_axes(boxes[0]), fig.add_axes(boxes[1])
        else:
            boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(40, 36, 16, top_m), gap=(12, 12))
            ax_ref, ax = None, fig.add_axes(boxes[0])

        xs = [float(p["x"]) for p in points]
        ys = [float(p["y"]) for p in points]
        if log_x and any(x <= 0 for x in xs):
            raise ValueError("log_x=True requires strictly positive x values in points")

        env_pts = observed_pareto_front(points, minimize_x=lower_x_better, maximize_y=higher_y_better)
        env_set = set(env_pts)

        all_y = ys + [float(r["y"]) for r in references]
        y_lo, y_hi = min(all_y), max(all_y)
        y_pad = max((y_hi - y_lo) * 0.25, 1e-6)
        top_mult = 1.85 if span_bracket is not None else 1.38
        ylim = (y_lo - y_pad, y_hi + y_pad * top_mult)

        if log_x:
            ax.set_xscale("log")
            xlim = (min(xs) * 0.56, max(xs) * 1.75)
        else:
            x_span = max(max(xs) - min(xs), 1e-6)
            xlim = (min(xs) - x_span * 0.12, max(xs) + x_span * 0.18)

        style.style_axis(ax, grid="y", keep_left=None if ax_ref is None else False)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)

        for rg in regimes:
            style.regime_band(
                ax, float(rg["x0"]), float(rg["x1"]),
                label=rg.get("label"), color=rg.get("color", MUTED),
                alpha=float(rg.get("alpha", 0.025)),
                label_y_axes=float(rg.get("label_y", 0.965)), log_x=log_x,
            )

        if env_pts:
            ex = [p[0] for p in env_pts]
            ey = [p[1] for p in env_pts]
            if lower_x_better:
                step_x, step_y, where = ex + [xlim[1]], ey + [ey[-1]], "post"
            else:
                where = "pre"
                step_x, step_y = [xlim[0]] + ex[::-1], [ey[-1]] + ey[::-1]
            ax.step(step_x, step_y, where=where, color=c_focus, linewidth=1.25, zorder=4)
            fill_base = ylim[0] if higher_y_better else ylim[1]
            ax.fill_between(step_x, fill_base, step_y, step=where,
                            facecolor=to_rgba(c_focus, 0.055), edgecolor="none", zorder=1)

        if pareto_zone is not None:
            px0, py0, pw, ph = pareto_zone
            style.pareto_zone(ax, px0, py0, pw, ph, color=c_focus)

        for p in points:
            x, y = float(p["x"]), float(p["y"])
            on_front = (x, y) in env_set
            col = p.get("color") or (c_focus if on_front else other_color)
            if on_front and p.get("highlight") and not p.get("marker"):
                style.hero_star(ax, x, y, color=col, size=118.0, halo=False, zorder=7.0)
            elif on_front:
                sz = 42 if p.get("highlight") else 36
                ax.scatter([x], [y], s=sz, marker=p.get("marker", "s"), facecolor=col, edgecolor=style.seam_color, linewidth=0.55, zorder=6)
            else:
                ax.scatter([x], [y], s=24, marker=p.get("marker", "o"),
                           facecolor=to_rgba(col, 0.72), edgecolor=to_rgba(INK, 0.45), linewidth=0.48, zorder=5)
            ax.collections[-1]._pmf_id = p.get("id")
            lbl = p.get("label")
            if lbl:
                is_inner_front = on_front and env_pts and (x, y) != env_pts[-1]
                dx = float(p.get("dx", -7 if is_inner_front else 7))
                dy = float(p.get("dy", 7 if on_front else -8))
                ha = p.get("ha", "left" if dx >= 0 else "right")
                va = p.get("va", "bottom" if dy >= 0 else "top")
                style.callout_card(
                    ax, x, y, lbl, p.get("sublabel"),
                    dx=dx, dy=dy, color=col if on_front else INK,
                    ha=ha, va=va, bold=bool(p.get("highlight", on_front)),
                    leader=bool(p.get("leader", False)),
                )

        if span_bracket is not None:
            bx0, bx1, blbl = span_bracket
            style.span_bracket(ax, bx0, bx1, ylim[1] - y_pad * 0.55, blbl, color=c_focus, log_x=log_x)
        if scope_note:
            style.scope_badge(ax, scope_note, loc=scope_loc)

        ax.set_xlabel(x_label)
        if ax_ref is None:
            ax.set_ylabel(y_label)
        else:
            ax.set_yticklabels([])
            style.style_axis(ax_ref, grid="y", keep_left=None)
            ax_ref.set_xlim(0.0, 1.0)
            ax_ref.set_ylim(*ylim)
            ax_ref.set_xticks([0.5])
            ax_ref.set_xticklabels(["Ref.\n(0 cost)"])
            ax_ref.axvline(0.98, color=style.divider_color, linestyle=(0, (3, 3)), linewidth=0.65, zorder=2)
            ax_ref.set_ylabel(y_label)
            for ref in references:
                ry = float(ref["y"])
                rcol = ref.get("color", MUTED)
                ax_ref.scatter([0.48], [ry], s=42, marker="D", facecolor=style.plot_bg, edgecolor=rcol, linewidth=0.95, zorder=6)
                ax_ref.collections[-1]._pmf_id = ref.get("id")
                ax_ref.annotate(ref["label"], xy=(0.48, ry), xytext=(0, 8), textcoords="offset points",
                                ha="center", va="bottom", zorder=8, **_txt(style, "tick", color=rcol, bold=False))

        key_entries = list(legend_entries) if legend_entries else [
            {"kind": "marker", "marker": "o", "hollow": True, "color": other_color, "label": "Observed configuration"},
            {"kind": "line", "marker": "s", "color": c_focus, "label": "Best within budget"},
        ]
        style.top_key(fig, key_entries, y=0.988, right_note=right_note)
        if title:
            style.section_header(ax, title, subtitle, loc="left", y=1.04)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, list(zip(xs, ys)), diameter_pt=6.5, target_width_in=style.width_in)
        axes_map = {"main": ax}
        if ax_ref is not None:
            axes_map["references"] = ax_ref
        return RenderResult(
            fig=fig, axes=axes_map, archetype="budget_frontier",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"frontier": d_rep},
            meta={"frontier_points": env_pts, "n_points": len(points), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_dual_track(
    categories: Sequence[str],
    top_values: Sequence[float],
    bottom_values: Sequence[float],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    top_label: str = "Primary score",
    bottom_label: str = "Secondary / shift",
    top_colors: Sequence[str] | None = None,
    bottom_colors: Sequence[str] | None = None,
    top_mode: str = "lollipop",
    bottom_pairs: Sequence[tuple[float, float]] | None = None,
    top_ylim: tuple[float, float] | None = None,
    bottom_ylim: tuple[float, float] | None = None,
    top_fmt: str = ".1f",
    bottom_fmt: str = "g",
    title: str | None = None,
    right_note: str | None = None,
    legend_entries: Sequence[Mapping[str, Any]] = (),
    focus_index: int | None | str = "auto",
    focus_indices: Sequence[int] | None = None,
    groups: Sequence[Mapping[str, Any]] = (),
    top_totals: Sequence[float] | None = None,
    top_sublabels: Sequence[str] | None = None,
    top_ref: tuple[float, str] | None = None,
    hatch_peers: bool = False,
) -> RenderResult:
    """Shared-x dual-track layout: upper primary metric + lower shift/cost/overflow track.

    Supports top-venue editorial layering:
      - `groups`: [{"start": 0, "end": 1, "label": "Ref. (0 b)", "sublabel": "opt"}, ...] draws
        architectural top group brackets and subtle alternating regime backdrops across both tracks.
      - `top_totals`: when provided with `top_mode="bar"`, renders stacked capacity glass bars
        (soft same-hue remainder cap + hero achieved base + bold dual-line interior value/pct).
      - `top_ref`: `(value, label)` draws a crisp horizontal dashed reference benchmark.
    """
    n = len(categories)
    if n < 2 or len(top_values) != n or len(bottom_values) != n:
        raise ValueError("categories, top_values, and bottom_values must share length >= 2")
    if not np.isfinite([top_values, bottom_values]).all():
        raise ValueError("Dual tracks require finite measurements")
    if top_totals is not None and (len(top_totals) != n or not np.isfinite(top_totals).all()
            or any(not 0 <= v <= t for v, t in zip(top_values, top_totals))):
        raise ValueError("Totals must cover the matching components")
    if bottom_pairs is not None and (np.shape(bottom_pairs) != (n, 2) or not np.isfinite(bottom_pairs).all()):
        raise ValueError("Expected two finite values per category")

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        top_m = (70 if (title and groups) else (56 if groups else 44)) if (title or legend_entries or right_note) else (36 if groups else 22)
        gap_y = 24 if h_pt < 260.0 else 32
        bot_m = 34 if h_pt < 260.0 else 38
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.45, 1.0), margins=(44, bot_m, 16, top_m), gap=(12, gap_y))
        ax_t, ax_b = fig.add_axes(boxes[0]), fig.add_axes(boxes[1])
        style.style_axis(ax_t, grid="y", zero=("y", 0.0), keep_left=None)
        style.style_axis(ax_b, grid="y", zero=("y", 0.0), keep_left=None)

        xs = np.arange(n, dtype=float)
        t_cols = list(top_colors) if top_colors else [style.colors[0]] * n
        b_cols = list(bottom_colors) if bottom_colors else [style.colors[1]] * n

        # Crisp vertical hairline group dividers (never muddy colored rectangles behind bars!)
        for gi, grp in enumerate(groups):
            if gi > 0:
                gx_sep = 0.5 * (float(groups[gi - 1]["end"]) + float(grp["start"]))
                ax_t.axvline(gx_sep, color=style.divider_color, linestyle=(0, (2.5, 2.5)), linewidth=0.52, zorder=0.8)
                ax_b.axvline(gx_sep, color=style.divider_color, linestyle=(0, (2.5, 2.5)), linewidth=0.52, zorder=0.8)

        if focus_indices is not None:
            foc_set = {int(i) for i in focus_indices}
            emph = [i in foc_set for i in range(n)]
        else:
            if top_colors is None and focus_index == "auto":
                focus_index = int(np.nanargmax(np.asarray(top_values, dtype=float)))
            emph = [True] * n if (top_colors is not None or focus_index is None) else [i == focus_index for i in range(n)]
        has_totals = top_totals is not None and len(top_totals) == n and top_mode == "bar"
        bar_w = min(0.48, max(0.32, 3.6 / n)) if n >= 7 else 0.50
        for i, (x, v, c, em) in enumerate(zip(xs, top_values, t_cols, emph)):
            if has_totals and top_totals is not None:
                tot = float(top_totals[i])
                rem = max(0.0, tot - float(v))
                ax_t.bar(x, tot, width=bar_w, facecolor=glass(c, "soft"), edgecolor="none", zorder=2.5)
                ax_t.bar(x, v, width=bar_w, facecolor=glass(c, "hero"), edgecolor="none", zorder=3)
                ax_t.plot([x - 0.5 * bar_w, x + 0.5 * bar_w], [v, v], color=style.seam_color, linewidth=0.70, zorder=3.5)
                comp_h = blend(c, GLASS["hero"], style.plot_bg)
                sub_s = top_sublabels[i] if (top_sublabels and i < len(top_sublabels)) else (f"{100.0 * v / tot:.1f}%" if tot > 0 else "")
                inner_lbl = f"{format(v, top_fmt)}\n{sub_s}" if sub_s else format(v, top_fmt)
                ax_t.text(x, float(v) * 0.50, inner_lbl, ha="center", va="center", zorder=6,
                          **_txt(style, "tick", color=label_ink(PAPER, comp_h), bold=True, on=comp_h))
                if rem > tot * 0.14:
                    comp_s = blend(c, GLASS["soft"], style.plot_bg)
                    ax_t.text(x, float(v) + rem * 0.50, format(rem, top_fmt), ha="center", va="center", zorder=6,
                              **_txt(style, "tick", color=label_ink(INK, comp_s), bold=False, on=comp_s))
            elif top_mode == "bar":
                level = ("hero" if c == style.colors[0] else "fill") if em else "soft"
                peer_hatches = ("///", "\\\\\\", "...", "xxx", "+++")
                ht = peer_hatches[i % len(peer_hatches)] if (hatch_peers and not em) else ""
                ec = to_rgba(c, 0.55) if ht else "none"
                ax_t.bar(x, v, width=bar_w, facecolor=glass(c, level), edgecolor=ec,
                         linewidth=0.55 if ht else 0.0, hatch=ht, zorder=3)
                ax_t.annotate(format(v, top_fmt), xy=(x, v), xytext=(0, 4.5), textcoords="offset points",
                              ha="center", va="bottom", **_txt(style, "tick", color=c if em else MUTED, bold=em))
            else:
                ax_t.plot([x, x], [0.0, v], color=c if em else blend(c, 0.45), linewidth=1.05, zorder=3)
                ax_t.scatter([x], [v], s=38, color=c if em else blend(c, 0.45), edgecolor=PAPER, linewidth=0.48, zorder=5)
                ax_t.annotate(format(v, top_fmt), xy=(x, v), xytext=(0, 4.5), textcoords="offset points",
                              ha="center", va="bottom", **_txt(style, "tick", color=c if em else MUTED, bold=em))

        t_max_data = max(max(top_totals) if has_totals and top_totals is not None else 0.0, max(top_values))
        if top_ref is not None:
            t_max_data = max(t_max_data, float(top_ref[0]))
        t_hi = t_max_data * (1.18 if has_totals else 1.24) if t_max_data > 0 else 1.0
        ax_t.set_xlim(-0.6, n - 0.4)
        ax_t.set_ylim(*(top_ylim or (0.0, t_hi)))
        ax_t.set_xticks(xs)
        ax_t.set_xticklabels([])
        ax_t.set_ylabel(top_label)

        if top_ref is not None:
            rv, rlbl = float(top_ref[0]), str(top_ref[1])
            ax_t.axhline(rv, color=MUTED, linestyle=(0, (3.5, 2.5)), linewidth=0.70, zorder=2.2)
            ax_t.text(n - 0.45, rv, f" {rlbl} ", ha="right", va="bottom", zorder=7,
                      bbox=dict(facecolor=style.plot_bg, edgecolor="none", pad=0.6, alpha=0.94),
                      **_txt(style, "tick", color=MUTED, bold=False))

        for grp in groups:
            style.group_bracket(
                ax_t, float(grp["start"]) - 0.34, float(grp["end"]) + 0.34,
                y_axes=1.03, label=grp["label"], sublabel=grp.get("sublabel"),
                color=grp.get("color", MUTED),
            )

        b_anchors = []
        if bottom_pairs is not None:
            all_b_pre = [v for pair in bottom_pairs for v in pair]
            b_span_pre = max(max(all_b_pre) - min(all_b_pre), 1.0) if all_b_pre else 1.0
            for x, (v0, v1), c in zip(xs, bottom_pairs, b_cols):
                tight_pair = abs(v1 - v0) < 0.11 * b_span_pre
                dx0, dx1 = (-0.11, 0.11) if tight_pair else (0.0, 0.0)
                ax_b.plot([x + dx0, x + dx1], [v0, v1], color=c, linewidth=1.05, zorder=3)
                ax_b.scatter([x + dx0], [v0], s=30, marker="o", facecolor=style.plot_bg, edgecolor=c, linewidth=0.88, zorder=5)
                ax_b.scatter([x + dx1], [v1], s=28, marker="o", facecolor=c, edgecolor=style.seam_color, linewidth=0.45, zorder=6)
                ax_b.annotate(f"{v1:.1f}", xy=(x + dx1, v1), xytext=(7, 0), textcoords="offset points",
                              ha="left", va="center", **_txt(style, "tick", color=c, bold=True))
                b_anchors.extend([(x + dx0, v0), (x + dx1, v1)])
            all_b = all_b_pre
        else:
            for x, v, c in zip(xs, bottom_values, b_cols):
                ax_b.plot([x, x], [0.0, v], color=c, linewidth=1.05, zorder=3)
                ax_b.scatter([x], [v], s=38, marker="D",
                             facecolor=style.plot_bg if v == 0 else c, edgecolor=c, linewidth=0.88, zorder=5)
                off_y = 6 if v >= 0 else -7.5
                ax_b.annotate(format(v, bottom_fmt), xy=(x, v), xytext=(0, off_y), textcoords="offset points",
                              ha="center", va="bottom" if v >= 0 else "top",
                              **_txt(style, "tick", color=c, bold=(v != 0)))
                b_anchors.append((x, v))
            all_b = list(bottom_values) + [0.0]

        b_lo, b_hi = min(all_b), max(all_b)
        b_span = max(b_hi - b_lo, 1.0)
        b_pad_lo = b_span * (0.75 if b_lo < 0 else 0.24)
        b_pad_hi = b_span * (0.42 if b_hi >= 0 else 0.24)
        ax_b.set_xlim(-0.6, n - 0.4)
        ax_b.set_ylim(*(bottom_ylim or (min(0.0, b_lo - b_pad_lo), max(0.0, b_hi + b_pad_hi))))
        ax_b.set_xticks(xs)
        ax_b.set_xticklabels(categories)
        ax_b.set_ylabel(bottom_label)

        if legend_entries:
            style.top_key(fig, legend_entries, y=0.988, right_note=right_note)
        elif right_note:
            fig.text(0.98, 0.985, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
        if title:
            top_h_pt = max(boxes[0][3] * h_pt, 48.0)
            title_y = 1.0 + (22.0 / top_h_pt if groups else 0.04 * top_h_pt / top_h_pt)
            style.section_header(ax_t, title, loc="left", y=title_y)

        fig.canvas.draw()
        d_top = dist_from_axes(ax_t, list(zip(xs, top_values)), diameter_pt=6.0, target_width_in=style.width_in)
        d_bot = dist_from_axes(ax_b, b_anchors, diameter_pt=6.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig, axes={"top": ax_t, "bottom": ax_b}, archetype="dual_track",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"top": d_top, "bottom": d_bot},
            meta={"n_categories": n, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
