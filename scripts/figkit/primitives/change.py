"""Before/after & conserved transition primitives: draw_editorial_slope, draw_shift_span, draw_exchange_flow."""
from __future__ import annotations

from typing import Any, Mapping, Sequence
import matplotlib as mpl
from matplotlib.colors import to_rgba
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np

from ..geometry import assess_distribution, dist_from_axes, resolve_figure_height
from ..style import GLASS, GRID, INK, MUTED, PAPER, PaperStyle, blend, darken, glass, label_ink
from .canvas import RenderResult, _clamp_anchors, _ribbon, _txt, editorial_canvas, fmt_signed


def draw_editorial_slope(
    groups: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    y_label: str = "Score (%)",
    left_label: str = "Baseline",
    right_label: str = "Improved",
    anchor_label: str | None = None,
    primary_color: str | None = None,
    negative_color: str | None = None,
    anchor_color: str | None = None,
    title: str | None = None,
    right_note: str | None = None,
    ylim: tuple[float, float] | None = None,
) -> RenderResult:
    """Frameless paired slope + optional external diamond anchor + centered delta badge."""
    if not groups:
        raise ValueError("groups cannot be empty")
    c_pos = primary_color or style.colors[0]
    c_neg = negative_color or style.colors[1]
    c_anc = anchor_color or style.colors[2]

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        top_m = 48 if (title or right_note) else 36
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(38, 46, 16, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="y", keep_left=None)

        vals = [v for g in groups for v in (g["start"], g["end"], g.get("anchor")) if v is not None]
        if not np.isfinite(vals).all() or (ylim and not min(ylim) <= min(vals) <= max(vals) <= max(ylim)):
            raise ValueError("Invalid or clipped observations")
        lo, hi = min(vals), max(vals)
        span = max(hi - lo, 1.0)
        ax.set_ylim(*(ylim or (lo - span * 0.34, hi + span * 0.28)))
        n = len(groups)
        ax.set_xlim(-0.45, n - 0.55)

        anchors_data = []
        has_anchor = any(g.get("anchor") is not None for g in groups)
        for i, g in enumerate(groups):
            if i > 0:
                ax.axvline(i - 0.5, color=style.divider_color, linestyle=(0, (2, 3)), linewidth=0.55, zorder=1)
            s, e = float(g["start"]), float(g["end"])
            fmt = g.get("fmt", ".2f")
            delta = e - s
            col = c_pos if delta >= 0 else c_neg
            x0, x1 = i - 0.26, i + 0.08 if has_anchor else i + 0.22

            ax.plot([x0, x1], [s, e], color=c_pos, linewidth=1.30, zorder=4)
            ax.scatter([x0], [s], s=42, marker="o", facecolor=style.plot_bg, edgecolor=INK, linewidth=0.92, zorder=6)
            ax.scatter([x1], [e], s=42, marker="s", facecolor=c_pos, edgecolor=style.seam_color, linewidth=0.48, zorder=6)
            anchors_data.extend([(x0, s), (x1, e)])

            ax.annotate(format(s, fmt), xy=(x0, s), xytext=(0, -11), textcoords="offset points",
                        ha="center", va="top", **_txt(style, "tick", color=MUTED))
            ax.annotate(format(e, fmt), xy=(x1, e), xytext=(0, 8 if e >= s else -11),
                        textcoords="offset points", ha="center", va="bottom" if e >= s else "top",
                        **_txt(style, "tick", color=c_pos, bold=True))

            mid_x, mid_y = 0.5 * (x0 + x1), 0.5 * (s + e)
            if delta >= 0:
                ax.annotate(f"Δ {fmt_signed(delta, fmt)}", xy=(mid_x, mid_y),
                            xytext=(-8, 9), textcoords="offset points",
                            ha="right", va="bottom", **_txt(style, "label", color=col, bold=True))
            else:
                ax.annotate(f"Δ {fmt_signed(delta, fmt)}", xy=(mid_x, mid_y),
                            xytext=(0, -14), textcoords="offset points",
                            ha="center", va="top", **_txt(style, "label", color=col, bold=True))

            if g.get("anchor") is not None:
                av = float(g["anchor"])
                xa = i + 0.30
                ax.scatter([xa], [av], s=44, marker="D", facecolor=c_anc, edgecolor=PAPER, linewidth=0.5, zorder=6)
                ax.annotate(format(av, fmt), xy=(xa, av), xytext=(0, 8), textcoords="offset points",
                            ha="center", va="bottom", **_txt(style, "tick", color=c_anc))
                anchors_data.append((xa, av))

        ax.set_xticks(range(n))
        ax.set_xticklabels([f"{g['label']}\n{g['sublabel']}" if g.get("sublabel") else g["label"] for g in groups])
        ax.set_ylabel(y_label)

        key = [
            {"kind": "marker", "marker": "o", "hollow": True, "color": INK, "label": left_label},
            {"kind": "marker", "marker": "s", "hollow": False, "color": c_pos, "label": right_label},
        ]
        if has_anchor and anchor_label:
            key.append({"kind": "marker", "marker": "D", "hollow": False, "color": c_anc, "label": anchor_label})
        style.top_key(fig, key, y=0.988, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="center", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors_data, diameter_pt=6.5, target_width_in=style.width_in)
        return RenderResult(
            fig=fig, axes={"main": ax}, archetype="editorial_slope",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"slope": d_rep},
            meta={"n_groups": n, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_shift_span(
    rows: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    x_label: str = "Score (%)",
    start_label: str = "Baseline",
    end_label: str = "Condition",
    extra_label: str | None = None,
    primary_color: str | None = None,
    extra_color: str | None = None,
    reference_x: float | None = None,
    xlim: tuple[float, float] | None = None,
    right_note: str | None = None,
    title: str | None = None,
) -> RenderResult:
    """Frameless horizontal span (open->filled) + optional third-metric exception diamond."""
    if not rows:
        raise ValueError("rows cannot be empty")
    c_main = primary_color or style.colors[0]
    c_ext = extra_color or style.colors[1]
    n = len(rows)
    default_aspect = "1:1" if (n >= 7 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)

    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        longest_lbl = max((style.measure(r["label"], "tick") for r in rows), default=60.0)
        left_m = min(max(longest_lbl + 16.0, 70.0), style.width_in * 72.0 * 0.38)
        top_m = 46 if (title or right_note) else 36
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(left_m, 34, 20, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="x", keep_left=False, keep_bottom=True)

        vals = [v for r in rows for v in (r["start"], r["end"], r.get("extra")) if v is not None]
        lo, hi = min(vals), max(vals)
        pad = max((hi - lo) * 0.18, 1.0)
        if not np.isfinite(vals).all() or (xlim and not min(xlim) <= min(vals) <= max(vals) <= max(xlim)):
            raise ValueError("Invalid or clipped observations")
        ax.set_xlim(*(xlim or (lo - pad, hi + pad)))
        ax.set_ylim(-0.75, n - 0.25)

        if reference_x is not None:
            ax.axvline(reference_x, **style.stroke("reference", color=c_main))

        anchors_data = []
        ys = list(range(n - 1, -1, -1))
        for y, r in zip(ys, rows):
            is_focus = bool(r.get("focus", False))
            if is_focus:
                if style.is_tinted_plot:
                    ax.axhspan(y - 0.44, y + 0.44, facecolor=to_rgba("#FFFFFF", 0.84), edgecolor="none", zorder=0.2)
                    ax.axhline(y - 0.44, color=to_rgba(c_main, 0.28), linewidth=0.55, zorder=0.3)
                    ax.axhline(y + 0.44, color=to_rgba(c_main, 0.28), linewidth=0.55, zorder=0.3)
                else:
                    ax.axhspan(y - 0.44, y + 0.44, facecolor=to_rgba(c_main, 0.055), edgecolor="none", zorder=0)
            if r.get("group_break"):
                ax.axhline(y + 0.5, color=style.divider_color, linestyle=(0, (3, 3)), linewidth=0.58, zorder=1)
            s, e = float(r["start"]), float(r["end"])
            col = r.get("color") or c_main
            # Only the categorical axis admits a displacement. Preserve both measured x values.
            dx_pt = abs(ax.transData.transform((s,y))[0] - ax.transData.transform((e,y))[0]) * 72 / fig.dpi
            pitch = ax.bbox.height * 72 / fig.dpi / (n+.5)
            gap = 9.8 if is_focus else 6.65
            dy = min(.20, np.sqrt(max(0., gap**2 - dx_pt**2)) / (2*pitch))
            ys0, ye = y - dy, y + dy
            x_lo, x_hi = ax.get_xlim()
            y_lo, y_hi = ax.get_ylim()
            u_s = max(0.0, min(1.0, (s - x_lo) / max(x_hi - x_lo, 1e-6)))
            v_s = max(0.0, min(1.0, (y_hi - ys0) / max(y_hi - y_lo, 1e-6)))
            u_mid = max(0.0, min(1.0, (0.5 * (s + e) - x_lo) / max(x_hi - x_lo, 1e-6)))
            v_lbl = max(0.0, min(1.0, (y_hi - (ye + 0.22)) / max(y_hi - y_lo, 1e-6)))
            local_s = style.surface_color_at(u_s, v_s)
            local_lbl = style.surface_color_at(u_mid, v_lbl)
            row_bg = (blend("#FFFFFF", 0.84, local_s) if style.is_tinted_plot else blend(c_main, 0.055, local_s)) if is_focus else local_s
            lbl_bg = (blend("#FFFFFF", 0.84, local_lbl) if style.is_tinted_plot else blend(c_main, 0.055, local_lbl)) if is_focus else local_lbl
            ax.plot([s, e], [ys0, ye], color=col, linewidth=1.40 if is_focus else 1.00, zorder=4)
            sc_s = ax.scatter([s], [ys0], s=32 if is_focus else 26, marker="o",
                              facecolor=row_bg, edgecolor=col, linewidth=0.88, zorder=6)
            sc_s._pmf_span_row = y
            if is_focus:
                sc_e = style.hero_star(ax, e, ye, color=col, size=102.0, halo=False, zorder=7.0)
            else:
                sc_e = ax.scatter([e], [ye], s=26, marker="o",
                                  facecolor=col, edgecolor=style.seam_color, linewidth=0.45, zorder=6)
            sc_e._pmf_span_row = y
            anchors_data.extend([(s, ys0), (e, ye)])

            d_str = r.get("delta_str") or fmt_signed(e - s, ".2f")
            ax.annotate(d_str, xy=(0.5 * (s + e), ye), xytext=(0, 5.5), textcoords="offset points",
                        ha="center", va="bottom",
                        bbox=dict(facecolor=lbl_bg, edgecolor="none", pad=0.6, alpha=0.94),
                        zorder=8, **_txt(style, "tick", color=col, on=lbl_bg, bold=is_focus))

            if r.get("extra") is not None:
                ev = float(r["extra"])
                y_ex = y - (0.35 if is_focus else 0.30)
                ax.scatter([ev], [y_ex], s=20, marker="D", facecolor=c_ext, edgecolor=style.seam_color, linewidth=0.4, zorder=7)
                ax.annotate(f"{ev:.2f}", xy=(ev, y_ex), xytext=(7.5, 0), textcoords="offset points",
                            ha="left", va="center", zorder=8, **_txt(style, "tick", color=c_ext, on=row_bg))
                anchors_data.append((ev, y_ex))

        ax.set_yticks(ys)
        ax.set_yticklabels([r["label"] for r in rows])
        for lbl_art, r in zip(ax.get_yticklabels(), rows):
            if r.get("focus"):
                lbl_art.set_fontweight("bold")
                lbl_art.set_color(label_ink(r.get("color") or c_main, on=style.canvas_bg))
        ax.set_xlabel(x_label)

        key = [
            {"kind": "marker", "marker": "o", "hollow": True, "color": c_main, "label": start_label},
            {"kind": "line", "marker": "o", "color": c_main, "label": end_label},
        ]
        if extra_label and any(r.get("extra") is not None for r in rows):
            key.append({"kind": "marker", "marker": "D", "hollow": False, "color": c_ext, "label": extra_label})
        style.top_key(fig, key, y=0.988, right_note=right_note)
        if title:
            style.section_header(ax, title, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors_data, diameter_pt=6.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig, axes={"main": ax}, archetype="shift_span",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"shift_span": d_rep},
            meta={"n_rows": n, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_exchange_flow(
    stages: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    gain_color: str | None = None,
    loss_color: str | None = None,
    stage2_color: str | None = None,
    keep_color: str | None = None,
    fail_color: str = "#F1F5F8",
    title: str | None = None,
    right_note: str | None = None,
    subgroups: Sequence[Mapping[str, Any]] | None = None,
    subgroup_title: str | None = None,
    subgroup_labels: Sequence[str] | None = None,
    compress_fail: bool = True,
) -> RenderResult:
    """Strictly conserved crossing glass exchange ribbons with optional lower diverging subgroup bar strip.

    Each stage dict: {"left_label": str, "right_label": str, "retained": int, "lost": int,
        "gained": int, "failed_twice": int, "title": str (opt), "gain_label": str (opt), "loss_label": str (opt)}.
    Optional `subgroups` adds a composite second layer underneath (like top-venue paired transition figures):
        [{"label": "Q / H", "sublabel": "n = 102", "fixed": [7, 14], "lost": [6, 3]}, ...]
        (each `fixed`/`lost` may be an int for 1-stage or a 2-element sequence for 2-stage comparison).
    """
    if not stages:
        raise ValueError("stages cannot be empty")
    from decimal import Decimal, InvalidOperation

    def count(value):
        try:
            n = Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError("Invalid exchange count") from exc
        if not n.is_finite() or n < 0 or n != n.to_integral_value():
            raise ValueError("Exchange counts must be nonnegative integers")
        return int(n)

    cells = ("retained", "lost", "gained", "failed_twice")
    for st in stages:
        total = sum(count(st[k]) for k in cells)
        if total <= 0 or ("total" in st and count(st["total"]) != total):
            raise ValueError("Exchange totals do not reconcile")
    for sg in subgroups or ():
        for key, field in (("fixed", "gained"), ("lost", "lost")):
            vs = sg[key] if isinstance(sg[key], (list, tuple)) else [sg[key]]
            if len(vs) != len(stages) or len(vs) > 2:
                raise ValueError("Subgroup strip requires one count per stage (up to two)")
            if any(count(v) > count(s[field]) for v, s in zip(vs, stages)):
                raise ValueError("Subgroup exceeds stage count")
    c_gain = gain_color or style.colors[0]
    c_loss = loss_color or style.colors[1]
    c_stage2 = stage2_color or (style.colors[2] if len(style.colors) > 2 else blend(c_gain, 0.55, style.plate_bg))
    c_keep = keep_color or blend(c_gain, 0.24, style.plate_bg)
    eff_fail_color = darken(style.plate_bg, 0.036) if (fail_color == "#F1F5F8" and style.is_tinted_plot) else fail_color
    has_sub = bool(subgroups)
    default_aspect = "1:1" if (has_sub or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)

    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        n_st = len(stages)
        gap_x, pad_x = 24.0, 12.0
        panel_w = (W - 2 * pad_x - gap_x * (n_st - 1)) / n_st
        has_panel_titles = any(s.get("title") for s in stages)
        title_w = style.measure(title, "panel") if title else 0.0
        note_w = style.measure(right_note, "tick") if right_note else 0.0
        stack_hdr = bool(title and right_note and (title_w + note_w + 18.0 > W - 2 * pad_x))
        header_drop = ((32.0 if stack_hdr else 20.0) if title else 0.0) + (16.0 if has_panel_titles else 0.0)
        top_y = H - 36.0 - header_drop
        sub_reserve = H * 0.43 if has_sub else 0.0
        bot_y = sub_reserve + 26.0
        bar_h = max(top_y - bot_y, 64.0)
        anchors = []

        if title:
            ax.text(pad_x, H - 12.0, title, ha="left", va="center", **_txt(style, "panel"))
        if right_note:
            ax.text(W - pad_x, H - (24.0 if stack_hdr else 12.0), right_note, ha="right", va="center", **_txt(style, "tick", color=MUTED))

        for idx, st in enumerate(stages):
            ret, lost, gain, fail2 = (count(st[k]) for k in cells)
            if min(ret, lost, gain, fail2) < 0:
                raise ValueError("Exchange counts must be nonnegative")
            total = ret + lost + gain + fail2
            if total <= 0:
                raise ValueError("Stage total must be positive")

            x0 = pad_x + idx * (panel_w + gap_x)
            x1 = x0 + panel_w
            plate_y0 = bot_y - 22.0
            plate_y1 = min(H - (32.0 if stack_hdr else (22.0 if (title or right_note) else 4.0)),
                           top_y + (45.0 if has_panel_titles else 30.0))
            style.stage_plate(ax, x0 - 6.0, plate_y0, panel_w + 12.0, max(28.0, plate_y1 - plate_y0),
                              radius=6.0, gradient="vertical")
            if idx > 0 and style.surface_spec.mode == "white":
                ax.plot([x0 - 0.5 * gap_x, x0 - 0.5 * gap_x], [bot_y - 12.0, top_y + 28.0],
                        color=style.divider_color, linewidth=0.8, zorder=1)

            if st.get("title"):
                ax.text(0.5 * (x0 + x1), top_y + 37.0, st["title"], ha="center", va="center",
                        **_txt(style, "label", color=INK, bold=True))

            l_pass, r_pass, net = ret + lost, ret + gain, gain - lost
            tl1 = ax.text(x0, top_y + 22.0, st["left_label"], ha="left", va="center", **_txt(style, "tick", color=MUTED, bold=True))
            tl2 = ax.text(x0, top_y + 10.0, f"{l_pass:,}", ha="left", va="center", **_txt(style, "tick", color=MUTED))
            tr1 = ax.text(x1, top_y + 22.0, st["right_label"], ha="right", va="center", **_txt(style, "tick", color=c_gain, bold=True))
            tr2 = ax.text(x1, top_y + 10.0, f"{r_pass:,}", ha="right", va="center", **_txt(style, "tick", color=c_gain, bold=True))
            tl1._pmf_pair_group = tl2._pmf_pair_group = f"exl_{idx}_{id(tl1)}"
            tr1._pmf_pair_group = tr2._pmf_pair_group = f"exr_{idx}_{id(tr1)}"
            ax.text(0.5 * (x0 + x1), top_y + 16.0, fmt_signed(net, ",.0f"), ha="center", va="center",
                    **_txt(style, "focus", color=c_gain if net >= 0 else c_loss))

            split_gap = min(20.0, bar_h * 0.14)
            active = max(ret + lost + gain, 1)
            fail_compressed = bool(compress_fail and fail2 > 1.55 * active)
            vis_fail2 = (1.15 * active) if fail_compressed else float(fail2)
            vis_total = active + vis_fail2
            scale = (bar_h - split_gap) / vis_total
            h_ret, h_lost, h_gain, h_fail2 = ret * scale, lost * scale, gain * scale, vis_fail2 * scale

            y_l_fail_top = bot_y + h_fail2 + h_gain
            y_l_pass_bot = top_y - h_ret - h_lost
            y_r_fail_top = bot_y + h_fail2 + h_lost
            y_r_pass_bot = top_y - h_ret - h_gain

            ax.add_patch(Rectangle((x0, top_y - h_ret), panel_w, h_ret, facecolor=to_rgba(c_keep, 0.72), edgecolor="none", zorder=2))
            ax.add_patch(Rectangle((x0, bot_y), panel_w, h_fail2, facecolor=to_rgba(eff_fail_color, 0.88), edgecolor="none", zorder=2))
            if lost > 0:
                _ribbon(ax, x0, x1, y_l_pass_bot, y_l_pass_bot + h_lost, bot_y + h_fail2, y_r_fail_top, c_loss, z=4, alpha=0.66)
            if gain > 0:
                _ribbon(ax, x0, x1, bot_y + h_fail2, y_l_fail_top, y_r_pass_bot, y_r_pass_bot + h_gain, c_gain, z=5, alpha=0.82)

            for ex, y_p_b, y_f_t in ((x0, y_l_pass_bot, y_l_fail_top), (x1, y_r_pass_bot, y_r_fail_top)):
                ax.plot([ex, ex], [y_p_b, top_y], color=INK, linewidth=1.45, zorder=7)
                ax.plot([ex, ex], [bot_y, y_f_t], color=MUTED, linewidth=1.10, zorder=7)
                if fail_compressed and h_fail2 >= 24.0:
                    yb = bot_y + 0.28 * h_fail2
                    ax.plot([ex, ex], [yb - 2.5, yb + 2.5], color=style.plate_bg, linewidth=2.4, zorder=7.5)
                    for dy_s in (-1.6, 1.6):
                        ax.plot([ex - 2.4, ex + 2.4], [yb + dy_s - 1.3, yb + dy_s + 1.3], color=MUTED, linewidth=0.70, zorder=8)

            if h_ret >= 14.0:
                ax.text(0.5 * (x0 + x1), top_y - 0.5 * h_ret, f"{ret:,} both correct",
                        ha="center", va="center", zorder=8, **_txt(style, "tick", color=INK, bold=True, on=c_keep))
            if h_fail2 >= 16.0:
                f_note = f"{fail2:,} both wrong (scale compressed)" if fail_compressed and panel_w >= 175.0 else f"{fail2:,} both wrong"
                ax.text(0.5 * (x0 + x1), bot_y + 0.52 * h_fail2, f_note,
                        ha="center", va="center", zorder=8, **_txt(style, "tick", color=MUTED, on=eff_fail_color))

            # Clean bottom swatch footer (never straddles curved ribbons!)
            foot_y = bot_y - 13.0
            sw = 6.8
            g_lbl = st.get("gain_label", f"+{gain:,} fixed")
            l_lbl = st.get("loss_label", f"\u2212{lost:,} lost")
            ax.add_patch(Rectangle((x0, foot_y - sw * 0.5), sw, sw, facecolor=glass(c_gain, "hero"), edgecolor="none", zorder=7))
            ax.text(x0 + sw + 4.0, foot_y, g_lbl, ha="left", va="center", zorder=8, **_txt(style, "tick", color=c_gain, bold=True))
            ax.text(x1, foot_y, l_lbl, ha="right", va="center", zorder=8, **_txt(style, "tick", color=c_loss, bold=True))
            lw_txt = style.measure(l_lbl, "tick")
            ax.add_patch(Rectangle((x1 - lw_txt - sw - 4.5, foot_y - sw * 0.5), sw, sw, facecolor=glass(c_loss, "hero"), edgecolor="none", zorder=7))

            anchors.extend([(x0 + 0.25 * panel_w, y_l_pass_bot), (x0 + 0.75 * panel_w, y_r_pass_bot)])

        axes_map: dict[str, Any] = {"canvas": ax}
        panels_dist: dict[str, Any] = {}
        frame_pt = (pad_x, bot_y, W - pad_x, top_y)
        panels_dist["exchange"] = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=6.0, axes="")

        if has_sub and subgroups is not None:
            sub_top_frac = (sub_reserve - 4.0) / H
            sub_hdr_y = sub_reserve - 10.0
            if subgroup_title:
                ax.text(W * 0.5, sub_hdr_y, subgroup_title, ha="center", va="center", **_txt(style, "panel", color=INK))
            # Determine 1-stage vs 2-stage per subgroup
            sample_f = subgroups[0]["fixed"]
            two_stage = isinstance(sample_f, (list, tuple)) and len(sample_f) >= 2
            lbl_s1 = subgroup_labels[0] if (subgroup_labels and len(subgroup_labels) >= 1) else "Stage 1 fixed"
            lbl_s2 = subgroup_labels[1] if (subgroup_labels and len(subgroup_labels) >= 2) else "Stage 2 fixed"
            # Inline compact legend strip directly beneath subgroup title
            leg_y = sub_hdr_y - (15.0 if subgroup_title else 2.0)
            leg_items = ([(c_gain, lbl_s1), (c_stage2, lbl_s2), (c_loss, "Lost")]
                         if two_stage else [(c_gain, lbl_s1), (c_loss, "Lost")])
            total_lw = sum(12.0 + style.measure(lb, "tick") + 16.0 for _, lb in leg_items) - 16.0
            lx = 0.5 * (W - total_lw)
            for col_i, lb_i in leg_items:
                ax.add_patch(Rectangle((lx, leg_y - 3.3), 6.8, 6.8, facecolor=glass(col_i, "hero"), edgecolor="none", zorder=7))
                ax.text(lx + 10.0, leg_y, lb_i, ha="left", va="center", zorder=8, **_txt(style, "tick", color=INK))
                lx += 12.0 + style.measure(lb_i, "tick") + 16.0

            ax_bot_pt = 28.0
            ax_top_pt = leg_y - 12.0
            ax_sub = fig.add_axes([38.0 / W, ax_bot_pt / H, (W - 52.0) / W, max(32.0, ax_top_pt - ax_bot_pt) / H])
            style.style_axis(ax_sub, grid="none", zero=("y", 0.0), keep_left=False, keep_bottom=False)
            n_g = len(subgroups)
            xs_g = np.arange(n_g, dtype=float)
            max_fix, max_los = 1.0, 1.0
            sub_anchors = []
            for gi, sg in enumerate(subgroups):
                fs = list(sg["fixed"]) if isinstance(sg["fixed"], (list, tuple)) else [sg["fixed"]]
                ls = list(sg["lost"]) if isinstance(sg["lost"], (list, tuple)) else [sg["lost"]]
                max_fix = max(max_fix, *(float(v) for v in fs))
                max_los = max(max_los, *(float(v) for v in ls))
                if two_stage:
                    bw, off = 0.30, 0.18
                    for k, (fv, lv, fc) in enumerate(zip(fs[:2], ls[:2], (c_gain, c_stage2))):
                        bx = gi + (-off if k == 0 else off)
                        fv, lv = float(fv), float(lv)
                        ax_sub.bar(bx, fv, width=bw, facecolor=glass(fc, "hero"), edgecolor="none", zorder=3)
                        ax_sub.bar(bx, -lv, width=bw, facecolor=glass(c_loss, "hero"), edgecolor="none", zorder=3)
                        ax_sub.annotate(f"{int(round(fv))}", xy=(bx, fv), xytext=(0, 3.0), textcoords="offset points",
                                        ha="center", va="bottom", zorder=8, **_txt(style, "tick", color=fc, bold=True))
                        ax_sub.annotate(f"{int(round(lv))}", xy=(bx, -lv), xytext=(0, -3.5), textcoords="offset points",
                                        ha="center", va="top", zorder=8, **_txt(style, "tick", color=c_loss, bold=False))
                        sub_anchors.extend([(bx, fv), (bx, -lv)])
                else:
                    bw = 0.44
                    fv, lv = float(fs[0]), float(ls[0])
                    ax_sub.bar(gi, fv, width=bw, facecolor=glass(c_gain, "hero"), edgecolor="none", zorder=3)
                    ax_sub.bar(gi, -lv, width=bw, facecolor=glass(c_loss, "hero"), edgecolor="none", zorder=3)
                    ax_sub.annotate(f"{int(round(fv))}", xy=(gi, fv), xytext=(0, 3.0), textcoords="offset points",
                                    ha="center", va="bottom", zorder=8, **_txt(style, "tick", color=c_gain, bold=True))
                    ax_sub.annotate(f"{int(round(lv))}", xy=(gi, -lv), xytext=(0, -3.5), textcoords="offset points",
                                    ha="center", va="top", zorder=8, **_txt(style, "tick", color=c_loss, bold=False))
                    sub_anchors.extend([(gi, fv), (gi, -lv)])

            ax_sub.set_xlim(-0.62, n_g - 0.38)
            ax_sub.set_ylim(-max_los * 1.72, max_fix * 1.36)
            ax_sub.set_yticks([])
            ax_sub.set_xticks(xs_g)
            ax_sub.set_xticklabels([
                f"{sg['label']}\n{sg['sublabel']}" if sg.get("sublabel") else sg["label"] for sg in subgroups
            ])
            ax_sub.tick_params(axis="x", length=0, pad=2.0)
            ax_sub.text(-0.66, max_fix * 0.52, "Fixed", ha="right", va="center", **_txt(style, "tick", color=c_gain, bold=True))
            ax_sub.text(-0.66, -max_los * 0.55, "Lost", ha="right", va="center", **_txt(style, "tick", color=c_loss, bold=True))
            fig.canvas.draw()
            axes_map["subgroups"] = ax_sub
            panels_dist["subgroups"] = dist_from_axes(ax_sub, sub_anchors, diameter_pt=5.5, target_width_in=style.width_in)

        return RenderResult(
            fig=fig, axes=axes_map, archetype="exchange_flow",
            width_in=style.width_in, height_in=h_in,
            panels_dist=panels_dist,
            meta={"n_stages": n_st, "has_subgroups": has_sub, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
