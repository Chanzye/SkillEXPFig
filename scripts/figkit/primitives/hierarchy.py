"""Hierarchy & unequal-denominator primitives: draw_nested_zoom and draw_marimekko."""
from __future__ import annotations

from math import isfinite
from typing import Any, Mapping, Sequence
import matplotlib as mpl
from matplotlib.colors import to_rgba
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle
import numpy as np

from ..geometry import assess_distribution, dist_from_axes, resolve_figure_height
from ..style import GLASS, INK, MUTED, PAPER, PaperStyle, blend, label_ink
from .canvas import RenderResult, _clamp_anchors, _txt, editorial_canvas


def _draw_cascade_column(ax, style: PaperStyle, x_left: float, col_w: float,
                         top_y: float, bot_y: float, levels: Sequence[Mapping[str, Any]],
                         header: str | None = None, subheader: str | None = None) -> list[tuple[float, float]]:
    """Render a 2- or 3-tier cascading zoom stack inside [x_left, x_left + col_w] x [bot_y, top_y]."""
    n_lv = len(levels)
    avail_span = max(top_y - bot_y, 60.0)
    bar_h = min(22.0, max(16.0, avail_span / (n_lv * 2.5))) if n_lv >= 3 else min(26.0, max(18.0, avail_span / 3.2))
    anchors: list[tuple[float, float]] = []
    h_art = s_art = None
    if header:
        h_art = ax.text(x_left + 0.5 * col_w, top_y + bar_h + (20.0 if subheader else 10.0), header,
                        ha="center", va="center", **_txt(style, "panel", color=INK))
    if subheader:
        s_art = ax.text(x_left + 0.5 * col_w, top_y + bar_h + 8.0, subheader,
                        ha="center", va="center", **_txt(style, "tick", color=MUTED))
        if h_art is not None:
            h_art._pmf_pair_group = s_art._pmf_pair_group = f"nzh_{id(h_art)}"
    ys = np.linspace(top_y, bot_y, n_lv)
    focus_spans: list[tuple[float, float, str]] = []

    for lv_i, lv in enumerate(levels):
        parts = lv["parts"]
        vals = [float(p["value"]) for p in parts]
        tot = sum(vals)
        if not np.isfinite(tot) or tot <= 0 or min(vals) < 0:
            raise ValueError("Cascade level values must sum to a positive total")
        foc_i = lv.get("focus_index")
        y = float(ys[lv_i])
        x = x_left
        f_span = (x_left, x_left, style.colors[0])
        small_idx = 0
        for idx, (part, val) in enumerate(zip(parts, vals)):
            w = col_w * (val / tot)
            is_foc = (foc_i is not None and idx == foc_i)
            is_last = (lv_i == n_lv - 1)
            base_c = part.get("color") or (style.colors[0] if is_foc else (style.colors[0] if is_last and idx == 0 else MUTED))
            alpha_v = float(part.get("alpha", GLASS["hero"] if (is_foc or (is_last and part.get("color"))) else GLASS["soft"]))
            comp_bg = blend(base_c, alpha_v, style.plate_bg)
            if is_foc:
                f_span = (x, x + w, base_c)
            ax.add_patch(Rectangle(
                (x, y), w, bar_h,
                facecolor=to_rgba(base_c, alpha_v),
                edgecolor=style.seam_color,
                linewidth=0.75, zorder=4,
            ))
            anchors.append((x + 0.5 * w, y + 0.5 * bar_h))
            lbl, pct = part["label"], 100.0 * val / tot
            inside_txt = part.get("note") or (f"{lbl}\n{pct:.1f}%" if not is_last else f"{lbl}\n{val:g}")
            if not is_last:
                if w >= max(style.measure(lbl, "tick") + 6.0, 30.0):
                    ax.text(x + 0.5 * w, y + 0.5 * bar_h, inside_txt, ha="center", va="center", zorder=6,
                            **_txt(style, "tick", color=label_ink(PAPER if alpha_v >= 0.55 else INK, comp_bg),
                                   bold=is_foc, on=comp_bg))
            else:
                if w >= max(style.measure(lbl, "tick") + 8.0, 36.0) and part.get("inside", False):
                    ax.text(x + 0.5 * w, y + 0.5 * bar_h, inside_txt, ha="center", va="center", zorder=6,
                            **_txt(style, "tick", color=label_ink(PAPER if alpha_v >= 0.55 else INK, comp_bg),
                                   bold=(idx == 0), on=comp_bg))
                else:
                    # Clean below-bar leader tick + 2-line label/count (Codex p.2 style!)
                    cx_seg = x + 0.5 * w
                    # Spread crowded bottom labels slightly horizontally across slots
                    slot_x = x_left + (idx + 0.5) * (col_w / max(len(parts), 1)) if len(parts) <= 4 else cx_seg
                    ax.plot([cx_seg, slot_x], [y - 1.0, y - 9.0], color=MUTED, lw=0.55, zorder=5)
                    t_lbl = ax.text(slot_x, y - 12.0, lbl, ha="center", va="top", zorder=6,
                                    **_txt(style, "tick", color=MUTED, bold=False))
                    cnt_s = part.get("count_str") or f"{int(round(val)):,}"
                    t_cnt = ax.text(slot_x, y - 23.0, cnt_s, ha="center", va="top", zorder=6,
                                    **_txt(style, "label", color=INK, bold=True))
                    t_lbl._pmf_pair_group = t_cnt._pmf_pair_group = f"nzb_{id(t_lbl)}"
                    small_idx += 1
            x += w
        focus_spans.append(f_span)

    for lv_i in range(n_lv - 1):
        fx0, fx1, fcol = focus_spans[lv_i]
        y_hi, y_lo = float(ys[lv_i]), float(ys[lv_i + 1]) + bar_h
        ax.add_patch(Polygon(
            [(fx0, y_hi), (fx1, y_hi), (x_left + col_w, y_lo), (x_left, y_lo)],
            closed=True, facecolor=to_rgba(fcol, 0.095), edgecolor="none", zorder=1,
        ))
        ax.plot([fx0, x_left], [y_hi, y_lo], color=to_rgba(fcol, 0.55), linewidth=0.62, zorder=2)
        ax.plot([fx1, x_left + col_w], [y_hi, y_lo], color=to_rgba(fcol, 0.55), linewidth=0.62, zorder=2)
        conn = levels[lv_i].get("connector_label")
        if conn:
            mid_f = 0.5 * (fx0 + fx1)
            if mid_f <= x_left + 0.5 * col_w:
                ax.text(x_left + col_w - 2.0, y_hi - 3.0, conn,
                        ha="right", va="top", zorder=6, **_txt(style, "tick", color=fcol, bold=True))
            else:
                ax.text(x_left + 2.0, y_hi - 3.0, conn,
                        ha="left", va="top", zorder=6, **_txt(style, "tick", color=fcol, bold=True))
    return anchors


def draw_nested_zoom(
    parent_parts: Sequence[Mapping[str, Any]] | None = None,
    focus_index: int = 0,
    child_parts: Sequence[Mapping[str, Any]] | None = None,
    style: PaperStyle | None = None,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    parent_title: str = "All observations (100%)",
    child_title: str = "Magnified subset (100% of highlighted group)",
    title: str | None = None,
    subtitle: str | None = None,
    panels: Sequence[Mapping[str, Any]] | None = None,
) -> RenderResult:
    """Horizontal stacked parent bar with translucent zoom trapezoid into a child breakdown.

    Also supports multi-tier / side-by-side cascading funnels via `panels=[{"header": ..., "subheader": ...,
    "levels": [{"parts": [...], "focus_index": 0, "connector_label": ...}, ...]}, ...]` (2 or 3 tiers!).
    """
    if style is None:
        raise ValueError("style is required")
    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    if panels:
        with mpl.rc_context(style.rc()):
            fig, ax = editorial_canvas(style, h_in, point_coords=True)
            W, H = style.width_in * 72.0, h_in * 72.0
            pad_x, gap_x = 12.0, 22.0
            n_p = len(panels)
            col_w = (W - 2 * pad_x - gap_x * (n_p - 1)) / n_p
            if title:
                ax.text(pad_x, H - 12.0, title, ha="left", va="center", **_txt(style, "panel"))
                if subtitle:
                    ax.text(W - pad_x, H - 12.0, subtitle, ha="right", va="center", **_txt(style, "tick", color=MUTED))
            top_y = H - (76.0 if title else 58.0)
            bot_y = 36.0
            all_anchors: list[tuple[float, float]] = []
            for pi, pnl in enumerate(panels):
                xl = pad_x + pi * (col_w + gap_x)
                n_lv = len(pnl["levels"])
                avail_sp = max(top_y - bot_y, 60.0)
                bh_est = min(22.0, max(16.0, avail_sp / (n_lv * 2.5))) if n_lv >= 3 else min(26.0, max(18.0, avail_sp / 3.2))
                has_hdr_p = bool(pnl.get("header"))
                has_sub_p = bool(pnl.get("subheader"))
                plate_top = min(H - (22.0 if title else 4.0), top_y + bh_est + (32.0 if has_sub_p else (22.0 if has_hdr_p else 8.0)))
                style.stage_plate(ax, xl - 6.0, 4.0, col_w + 12.0, max(28.0, plate_top - 4.0), radius=6.0)
                all_anchors.extend(_draw_cascade_column(
                    ax, style, xl, col_w, top_y, bot_y, pnl["levels"],
                    header=pnl.get("header"), subheader=pnl.get("subheader"),
                ))
            frame_pt = (pad_x, bot_y, W - pad_x, top_y + 24.0)
            d_rep = assess_distribution(_clamp_anchors(all_anchors, frame_pt), frame_pt, diameter_pt=8.0, axes="")
            return RenderResult(
                fig=fig, axes={"canvas": ax}, archetype="nested_zoom",
                width_in=style.width_in, height_in=h_in,
                panels_dist={"nested": d_rep},
                meta={"n_panels": n_p, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
            )

    if not parent_parts or not child_parts:
        raise ValueError("parent_parts and child_parts must be non-empty")
    if not 0 <= focus_index < len(parent_parts):
        raise ValueError("focus_index out of range")
    p_vals = [float(p["value"]) for p in parent_parts]
    c_vals = [float(c["value"]) for c in child_parts]
    if not np.isfinite(p_vals + c_vals).all() or any(v < 0 for v in p_vals + c_vals) or sum(p_vals) <= 0 or sum(c_vals) <= 0:
        raise ValueError("Values must be nonnegative with positive totals")

    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        pad_x, bar_h = 12.0, 26.0
        bar_w = W - 2 * pad_x
        top_y = H - (46.0 if title else 24.0) - bar_h
        bot_y = 32.0

        if title:
            ax.text(pad_x, H - 14.0, title, ha="left", va="center", **_txt(style, "panel", on=style.canvas_bg))
            if subtitle:
                ax.text(W - pad_x, H - 14.0, subtitle, ha="right", va="center", **_txt(style, "tick", color=MUTED, on=style.canvas_bg))
        plate_top = min(H - (24.0 if title else 4.0), top_y + bar_h + 20.0)
        style.stage_plate(ax, pad_x - 6.0, 4.0, bar_w + 12.0, max(28.0, plate_top - 4.0), radius=6.0)
        ax.text(pad_x, top_y + bar_h + 10.0, parent_title, ha="left", va="center", **_txt(style, "tick", color=MUTED, on=style.plate_bg))

        p_total = sum(p_vals)
        x = pad_x
        focus_span, focus_col = (pad_x, pad_x), style.colors[0]
        anchors = []
        for idx, (part, val) in enumerate(zip(parent_parts, p_vals)):
            w = bar_w * (val / p_total)
            base_c = part.get("color") or (style.colors[0] if idx == focus_index else MUTED)
            is_foc = idx == focus_index
            alpha_p = GLASS["hero"] if is_foc else GLASS["soft"]
            comp_bg = blend(base_c, alpha_p, style.plate_bg)
            if is_foc:
                focus_span, focus_col = (x, x + w), base_c
            ax.add_patch(Rectangle(
                (x, top_y), w, bar_h,
                facecolor=to_rgba(base_c, alpha_p),
                edgecolor=style.seam_color,
                linewidth=0.75, zorder=4,
            ))
            anchors.append((x + 0.5 * w, top_y + 0.5 * bar_h))
            lbl, pct = part["label"], 100.0 * val / p_total
            inside_txt = part.get("note") or f"{lbl}\n{pct:.1f}%"
            if w >= max(style.measure(lbl, "tick") + 6.0, 34.0):
                ax.text(x + 0.5 * w, top_y + 0.5 * bar_h, inside_txt, ha="center", va="center", zorder=6,
                        **_txt(style, "tick", color=label_ink(PAPER if is_foc else INK, comp_bg), bold=is_foc, on=comp_bg))
            else:
                ax.plot([x + 0.5 * w, x + 0.5 * w], [top_y + bar_h, top_y + bar_h + 5], color=MUTED, lw=0.7, zorder=5)
                ax.text(x + 0.5 * w, top_y + bar_h + 11.0, f"{lbl} {pct:.1f}%",
                        ha="right" if x + w > W * 0.7 else "left", va="center", zorder=6, **_txt(style, "tick", color=MUTED))
            x += w

        fx0, fx1 = focus_span
        ax.add_patch(Polygon(
            [(fx0, top_y), (fx1, top_y), (pad_x + bar_w, bot_y + bar_h), (pad_x, bot_y + bar_h)],
            closed=True, facecolor=to_rgba(focus_col, 0.10), edgecolor="none", zorder=1,
        ))
        ax.plot([fx0, pad_x], [top_y, bot_y + bar_h], color=to_rgba(focus_col, 0.55), linewidth=0.65, zorder=2)
        ax.plot([fx1, pad_x + bar_w], [top_y, bot_y + bar_h], color=to_rgba(focus_col, 0.55), linewidth=0.65, zorder=2)

        mid_y = 0.5 * (top_y + bot_y + bar_h)
        trap_h = max(top_y - (bot_y + bar_h), 1.0)

        def _trap_x(yy: float) -> tuple[float, float]:
            frac = min(max((top_y - yy) / trap_h, 0.0), 1.0)
            return fx0 + (pad_x - fx0) * frac, fx1 + (pad_x + bar_w - fx1) * frac

        lbl_y = bot_y + bar_h + 9.0
        lx_b, rx_b = _trap_x(lbl_y + 5.0)
        avail_w = max(rx_b - lx_b - 14.0, 60.0)
        display_title = child_title
        if style.measure(display_title, "tick") > avail_w and "\n" not in display_title:
            words = display_title.split()
            if len(words) >= 4:
                half = len(words) // 2
                display_title = " ".join(words[:half]) + "\n" + " ".join(words[half:])
                lbl_y = bot_y + bar_h + 13.0
        lx_m, rx_m = _trap_x(mid_y + 5.0)
        if style.measure(display_title, "tick") <= (rx_m - lx_m - 16.0):
            lbl_y, cx_lbl = mid_y, 0.5 * (lx_m + rx_m)
        else:
            lx_f, rx_f = _trap_x(lbl_y + 4.0)
            cx_lbl = 0.5 * (lx_f + rx_f)
        ax.text(cx_lbl, lbl_y, display_title, ha="center", va="center", zorder=6,
                **_txt(style, "tick", color=focus_col, bold=True))

        c_total = sum(c_vals)
        x, small_idx = pad_x, 0
        for idx, (part, val) in enumerate(zip(child_parts, c_vals)):
            w = bar_w * (val / c_total)
            base_c = part.get("color") or focus_col
            alpha_c = GLASS["hero"] if part.get("color") else max(GLASS["soft"], GLASS["hero"] - 0.18 * idx)
            comp_bg = blend(base_c, alpha_c, style.plate_bg)
            ax.add_patch(Rectangle(
                (x, bot_y), w, bar_h,
                facecolor=to_rgba(base_c, alpha_c), edgecolor=style.seam_color, linewidth=0.90, zorder=4,
            ))
            anchors.append((x + 0.5 * w, bot_y + 0.5 * bar_h))
            lbl, pct = part["label"], 100.0 * val / c_total
            inside_txt = part.get("note") or f"{lbl}\n{pct:.1f}%"
            if w >= max(style.measure(lbl, "tick") + 6.0, 34.0):
                ax.text(x + 0.5 * w, bot_y + 0.5 * bar_h, inside_txt, ha="center", va="center", zorder=6,
                        **_txt(style, "tick", color=label_ink(INK, comp_bg), bold=(idx == 0), on=comp_bg))
            else:
                drop = 7.0 + (small_idx % 2) * 9.0
                small_idx += 1
                ax.plot([x + 0.5 * w, x + 0.5 * w], [bot_y, bot_y - drop + 2.0], color=MUTED, lw=0.7, zorder=5)
                ax.text(x + 0.5 * w, bot_y - drop - 3.0, f"{lbl} {pct:.1f}%",
                        ha="right" if x + 0.5 * w > W * 0.65 else "center", va="top", zorder=6, **_txt(style, "tick", color=INK))
            x += w

        frame_pt = (pad_x, bot_y, pad_x + bar_w, top_y + bar_h)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=8.0, axes="")
        return RenderResult(
            fig=fig, axes={"canvas": ax}, archetype="nested_zoom",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"nested": d_rep},
            meta={"parent_total": p_total, "child_total": c_total, "focus_index": focus_index, "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_marimekko(
    buckets: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    y_label: str = "Rate (%)",
    x_label: str = "Width proportional to bucket size n",
    title: str | None = None,
    subtitle: str | None = None,
    series_overlays: Sequence[Mapping[str, Any]] = (),
    right_note: str | None = None,
    highlight_best: bool = False,
) -> RenderResult:
    """Population-width x rate-height Marimekko mosaic with optional midpoint method overlays."""
    if not buckets:
        raise ValueError("buckets cannot be empty")
    ns = [float(b["n"]) for b in buckets]
    if any(b.get("rate") is None for b in buckets):
        raise ValueError("Missing bucket rate, supply observed values including explicit zeros")
    rates = [float(b["rate"]) for b in buckets]
    for series in series_overlays or ():
        vs = series["values"]
        if len(vs) != len(ns) or any(v is not None and not np.isfinite(float(v)) for v in vs):
            raise ValueError("Overlay needs one finite value or explicit gap per bucket")
    if any(n <= 0 or not n.is_integer() for n in ns):
        raise ValueError("Every bucket must have positive sample size n")
    if any(r < 0 or not np.isfinite(r) for r in rates):
        raise ValueError("Rates must be nonnegative (true-zero height)")

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        top_m = 46 if (title or series_overlays or right_note) else 26
        boxes = style.panels(h_pt, columns=(1.0,), rows=(1.0,), margins=(38, 42, 14, top_m), gap=(12, 12))
        ax = fig.add_axes(boxes[0])
        style.style_axis(ax, grid="y", zero=("y", 0.0), keep_left=None)

        total_n = sum(ns)
        lefts = np.cumsum([0.0] + ns[:-1])
        mids = lefts + np.array(ns) * 0.5

        all_y = list(rates)
        for s in series_overlays:
            all_y.extend(float(v) for v in s["values"] if v is not None and isfinite(v))
        ymax = max(all_y) if all_y else 100.0
        has_top_lbls = any(b.get("count_label") for b in buckets)
        if 55.0 < ymax <= 100.0:
            y_top = 114.0 if (has_top_lbls and ymax >= 82.0) else 104.0
        else:
            y_top = ymax * 1.24
        ax.set_xlim(0.0, total_n)
        ax.set_ylim(0.0, y_top)
        if 55.0 < ymax <= 100.0:
            ax.set_yticks([0, 25, 50, 75, 100])

        anchors_data = []
        for i, (b, x0, n, r) in enumerate(zip(buckets, lefts, ns, rates)):
            is_excl = bool(b.get("excluded", False))
            base_c = b.get("color") or (MUTED if is_excl else style.colors[0])
            alpha_m = 0.14 if is_excl else (0.30 + 0.48 * (r / max(y_top, 1e-6)))
            ax.add_patch(Rectangle(
                (x0, 0.0), n, r,
                facecolor=to_rgba(base_c, alpha_m),
                edgecolor=PAPER,
                linewidth=0.65, hatch="//" if is_excl else "", zorder=3,
            ))
            if not is_excl and r > 0:
                ax.plot([x0, x0 + n], [r, r], color=to_rgba(base_c, 0.85), linewidth=0.80, zorder=3.5)
            anchors_data.append((x0 + 0.5 * n, r))
            cnt_lbl = b.get("count_label")
            if cnt_lbl and not is_excl:
                xc = x0 + 0.5 * n
                ov_vals = [float(s["values"][i]) for s in series_overlays
                           if i < len(s["values"]) and s["values"][i] is not None and isfinite(s["values"][i])]
                top_mark = max([r] + ov_vals)
                rises_r = any(i + 1 < len(s["values"]) and s["values"][i] is not None and s["values"][i + 1] is not None
                              and s["values"][i + 1] > s["values"][i] + y_top * 0.08 for s in series_overlays)
                rises_l = any(i - 1 >= 0 and s["values"][i] is not None and s["values"][i - 1] is not None
                              and s["values"][i - 1] > s["values"][i] + y_top * 0.08 for s in series_overlays)
                ha_lbl = "right" if (rises_r and not rises_l) else ("left" if (rises_l and not rises_r) else "center")
                dx_pt = -4.0 if ha_lbl == "right" else (4.0 if ha_lbl == "left" else 0.0)
                dy_pt = 9.0 if (rises_r or rises_l) else 6.5
                u_lbl = max(0.0, min(1.0, xc / max(total_n, 1e-6)))
                v_lbl = max(0.0, min(1.0, 1.0 - top_mark / max(y_top, 1e-6)))
                cnt_bg = style.surface_color_at(u_lbl, v_lbl)
                ax.annotate(
                    cnt_lbl, xy=(xc, top_mark), xytext=(dx_pt, dy_pt), textcoords="offset points",
                    ha=ha_lbl, va="bottom",
                    bbox=dict(facecolor=cnt_bg, edgecolor="none", pad=1.2, alpha=0.94),
                    zorder=8, **_txt(style, "tick", color=INK, on=cnt_bg, bold=True),
                )
            elif is_excl:
                ex_y = max(r * 0.5, y_top * 0.18)
                u_ex = max(0.0, min(1.0, (x0 + 0.5 * n) / max(total_n, 1e-6)))
                v_ex = max(0.0, min(1.0, 1.0 - ex_y / max(y_top, 1e-6)))
                excl_bg = style.card_bg if r > 0 else style.surface_color_at(u_ex, v_ex)
                ax.text(x0 + 0.5 * n, ex_y, b.get("count_label", "excluded"),
                        ha="center", va="center", bbox=dict(facecolor=excl_bg, edgecolor="none", pad=2.4, alpha=0.95),
                        zorder=8, **_txt(style, "tick", color=MUTED, on=excl_bg))

        key_entries = []
        for s_idx, s in enumerate(series_overlays):
            scol = s.get("color") or style.colors[s_idx % len(style.colors)]
            mk = s.get("marker", "o")
            ls = s.get("linestyle", "-" if s_idx == 0 else "--")
            lw = 1.30 if s_idx == 0 else 0.95
            xs_s, ys_s = [], []
            for mx, v in zip(mids, s["values"]):
                if v is not None and isfinite(v):
                    xs_s.append(mx)
                    ys_s.append(float(v))
                    anchors_data.append((mx, float(v)))
            ax.plot(xs_s, ys_s, color=scol, linewidth=lw, linestyle=ls,
                    marker=mk, markersize=4.8 if s_idx == 0 else 4.2,
                    markerfacecolor=scol if s_idx == 0 else style.plot_bg,
                    markeredgecolor=style.seam_color if s_idx == 0 else scol,
                    markeredgewidth=0.65 if s_idx == 0 else 0.88, zorder=6)
            key_entries.append({
                "kind": "line", "color": scol, "linestyle": ls, "marker": mk,
                "markerfacecolor": scol if s_idx == 0 else style.canvas_bg,
                "markeredgecolor": style.canvas_bg if s_idx == 0 else scol,
                "label": s["label"],
            })

        if highlight_best and len(series_overlays) >= 2:
            for bi, mx in enumerate(mids):
                if buckets[bi].get("excluded"):
                    continue
                cand = [
                    (float(s["values"][bi]), s.get("color") or style.colors[si % len(style.colors)])
                    for si, s in enumerate(series_overlays)
                    if bi < len(s["values"]) and s["values"][bi] is not None and isfinite(s["values"][bi])
                ]
                if cand:
                    bv, bcol = max(cand, key=lambda t: t[0])
                    style.winner_halo(ax, mx, bv, color=bcol, size=105.0, lw=0.85, zorder=5.5)

        ax.set_xticks(mids)
        plot_w_pt = boxes[0][2] * style.width_in * 72.0
        ax.set_xticklabels([
            f"{b['label']}\n{int(b['n']):,}" if plot_w_pt * (ns[idx] / total_n) < 36.0 else f"{b['label']}\nn={int(b['n']):,}"
            for idx, b in enumerate(buckets)
        ])
        ax.set_ylabel(y_label)
        ax.set_xlabel(x_label)

        if key_entries:
            style.top_key(fig, key_entries, y=0.988, right_note=right_note)
        elif right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
        if title:
            style.section_header(ax, title, subtitle, loc="left", y=1.03)

        fig.canvas.draw()
        d_rep = dist_from_axes(ax, anchors_data, diameter_pt=6.0, target_width_in=style.width_in)
        return RenderResult(
            fig=fig, axes={"main": ax}, archetype="marimekko",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"marimekko": d_rep},
            meta={"total_n": total_n, "n_buckets": len(buckets), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
