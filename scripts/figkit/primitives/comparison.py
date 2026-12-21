"""Multi-metric & ranking primitives: draw_metric_matrix, draw_bump_ribbon, and draw_rank_arcs."""
from __future__ import annotations

from math import isfinite
from typing import Any, Mapping, Sequence
import matplotlib as mpl
from matplotlib.colors import to_rgba
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MaxNLocator
import numpy as np

from ..collision import spread_row
from ..geometry import assess_distribution, dist_from_axes, resolve_figure_height
from ..style import DASHES, GRID, INK, MUTED, PAPER, PaperStyle, blend, label_ink
from .canvas import RenderResult, _clamp_anchors, _txt, editorial_canvas, fmt_signed


def draw_metric_matrix(
    rows: Sequence[Mapping[str, Any]],
    metrics: Sequence[Mapping[str, Any]],
    series: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    focus_series: str | None = None,
    title: str | None = None,
    right_note: str | None = None,
    show_focus_values: bool = True,
    show_winner_halo: bool = False,
    auto_dodge: bool = True,
) -> RenderResult:
    """Frameless aligned multi-metric dot-lead matrix for two-factor designs (e.g. 4 backbones x 4 methods x 5 metrics).

    Replaces both clipped multi-spoke radars and unreadable >10-row spaghetti bump charts.
    Columns with `higher_better=False` automatically orient better values to the right so every column reads left-to-right.
    Automatically micro-dodges colliding peer markers vertically when multiple series cluster within 6.5% of column width.
    """
    n_r, n_c = len(rows), len(metrics)
    if n_r < 1 or n_c < 2 or len(series) < 2:
        raise ValueError("metric_matrix requires >=1 row, >=2 metrics, and >=2 series")

    s_map = {s["name"]: s for s in series}
    focus_name = focus_series or series[0]["name"]
    if focus_name not in s_map:
        raise ValueError(f"focus_series '{focus_name}' not in series")

    default_aspect = "1:1" if (n_r >= 6 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)

    with mpl.rc_context(style.rc()):
        fig = plt.figure(figsize=(style.width_in, h_in))
        h_pt = h_in * 72.0
        longest_r = max(
            (max(style.measure(r["label"], "tick"), style.measure(r.get("sublabel", ""), "tick")) for r in rows),
            default=56.0,
        )
        left_m = min(max(longest_r + 18.0, 68.0), style.width_in * 72.0 * 0.28)
        has_sub = any(m.get("subtitle") for m in metrics)
        header_h = 28.0 if has_sub else 18.0
        top_m = (48.0 if title else 28.0) + header_h
        bot_m = 28.0
        col_gap = 20.0 if n_c <= 5 else 15.0
        boxes = style.panels(
            h_pt, columns=tuple([1.0] * n_c), rows=(1.0,),
            margins=(left_m, bot_m, 16.0, top_m), gap=(col_gap, 12.0),
        )
        axes = {}
        panels_dist = {}
        ys = np.arange(n_r - 1, -1, -1, dtype=float)
        c_focus = s_map[focus_name]["color"]
        panel_w_pt = max(boxes[0][2] * style.width_in * 72.0, 40.0)
        panel_h_pt = max(boxes[0][3] * h_pt, 36.0)
        row_h_pt = panel_h_pt / (n_r + 0.50)
        hdr_y = 1.0 + 7.0 / panel_h_pt
        hdr_sub_gap = 12.0 / panel_h_pt

        for ci, (box, m) in enumerate(zip(boxes, metrics)):
            ax = fig.add_axes(box)
            axes[m["key"]] = ax
            style.style_axis(ax, grid="x", keep_left=False, keep_bottom=True)
            hb = bool(m.get("higher_better", True))

            all_v = [
                float(r["values"][m["key"]][s["name"]])
                for r in rows for s in series
                if m["key"] in r["values"] and s["name"] in r["values"][m["key"]]
                and r["values"][m["key"]][s["name"]] is not None
            ]
            if not all_v or not np.isfinite(all_v).all():
                raise ValueError("Empty or non-finite metric column")
            lo_v, hi_v = min(all_v), max(all_v)
            pad_lo = max((hi_v - lo_v) * 0.16, 1e-6)
            pad_hi = max((hi_v - lo_v) * (0.24 if show_focus_values else 0.16), 1e-6)
            if m.get("xlim") is not None:
                xl0, xl1 = m["xlim"]
            else:
                xl0, xl1 = (lo_v - pad_lo, hi_v + pad_hi) if hb else (hi_v + pad_lo, lo_v - pad_hi)
            if not min(xl0, xl1) <= lo_v <= hi_v <= max(xl0, xl1):
                raise ValueError("Metric limits hide observations")
            ax.set_xlim(xl0, xl1)
            ax.set_ylim(-0.72, n_r - 0.22)
            x_span_abs = max(abs(xl1 - xl0), 1e-9)
            if m.get("ticks") is not None:
                ax.set_xticks(m["ticks"])
            else:
                ax.xaxis.set_major_locator(MaxNLocator(nbins=3, min_n_ticks=2))

            # Clean luminous white/pearl zebra bands (never colored wash that blends with markers!)
            prev_grp = None
            for ri, (y, r) in enumerate(zip(ys, rows)):
                if ri % 2 == 0:
                    band_col = to_rgba("#FFFFFF", 0.62) if style.is_tinted_plot else to_rgba(MUTED, 0.038)
                    ax.axhspan(y - 0.44, y + 0.44, facecolor=band_col, edgecolor="none", zorder=0)
                grp = r.get("group")
                if prev_grp is not None and grp is not None and grp != prev_grp:
                    ax.axhline(y + 0.5, color=style.divider_color, linestyle=(0, (3, 3)), linewidth=0.60, zorder=1)
                prev_grp = grp

            anchors_c = []
            hero_pts = []
            fmt = m.get("fmt", ".1f")
            for ri, (y, r) in enumerate(zip(ys, rows)):
                vals_d = r["values"].get(m["key"], {})
                pts_row = [float(vals_d[s["name"]]) for s in series if vals_d.get(s["name"]) is not None]
                if len(pts_row) >= 2:
                    ax.plot([min(pts_row), max(pts_row)], [y, y], color=style.divider_color, linewidth=1.00, zorder=2)

                fv = vals_d.get(focus_name)
                peers = [float(vals_d[s["name"]]) for s in series if s["name"] != focus_name and vals_d.get(s["name"]) is not None]
                if fv is not None and peers:
                    fv_f = float(fv)
                    best_peer = max(peers) if hb else min(peers)
                    is_lead = (fv_f >= best_peer) if hb else (fv_f <= best_peer)
                    span_c = c_focus if is_lead else style.colors[1]
                    ax.plot([best_peer, fv_f], [y, y], color=to_rgba(span_c, 0.24),
                            linewidth=3.0, solid_capstyle="round", zorder=2.6)
                    ax.plot(
                        [best_peer, fv_f], [y, y],
                        color=c_focus if is_lead else blend(style.colors[1], 0.78),
                        linewidth=1.25 if is_lead else 0.95, zorder=3,
                    )
                    hero_pts.append((fv_f, y))

                # True point-space vertical micro-dodge when markers come within 6.2 pt horizontally
                present = [(s, float(vals_d[s["name"]])) for s in series if vals_d.get(s["name"]) is not None]
                y_offsets: dict[str, float] = {s["name"]: 0.0 for s, _ in present}
                if auto_dodge and len(present) >= 2:
                    px_per_x = panel_w_pt / x_span_abs
                    order_u = sorted(present, key=lambda item: (item[1] - xl0) / (xl1 - xl0))
                    clusters: list[list[tuple[Mapping[str, Any], float]]] = []
                    for item in order_u:
                        if not clusters or abs(item[1] - clusters[-1][-1][1]) * px_per_x > 6.2:
                            clusters.append([item])
                        else:
                            clusters[-1].append(item)
                    step_y = min(0.20, max(0.13, 5.4 / max(row_h_pt, 20.0)))
                    for cl in clusters:
                        if len(cl) < 2:
                            continue
                        has_f = any(s["name"] == focus_name for s, _ in cl)
                        if has_f:
                            peers_cl = [s for s, _ in cl if s["name"] != focus_name]
                            # Fan peers cleanly while keeping top inter-row label lane open
                            slots = [-step_y, +0.92 * step_y, -1.92 * step_y, +1.78 * step_y, -2.75 * step_y]
                            for idx_p, ps in enumerate(peers_cl):
                                y_offsets[ps["name"]] = max(-0.32, min(0.22, slots[idx_p % len(slots)]))
                        else:
                            offs = np.linspace(-step_y * (len(cl) - 1) * 0.5, step_y * (len(cl) - 1) * 0.5, len(cl))
                            for (ps, _), dy_o in zip(cl, offs):
                                y_offsets[ps["name"]] = float(max(-0.30, min(0.22, dy_o)))

                    spread_row(present, y_offsets, focus_name, px_per_x, row_h_pt, show_focus_values)

                win_val = (max(pts_row) if hb else min(pts_row)) if pts_row else None
                v_frac = ri / max(n_r - 1, 1)
                base_row_bg = style.surface_color_at(0.5, v_frac)
                row_bg = (blend("#FFFFFF", 0.62, base_row_bg) if style.is_tinted_plot else blend(MUTED, 0.038, base_row_bg)) if (ri % 2 == 0) else base_row_bg
                for s, v in present:
                    is_f = s["name"] == focus_name
                    mk = s.get("marker", "o" if is_f else "s")
                    hollow = bool(s.get("hollow", not is_f))
                    col = s["color"]
                    yy = y + y_offsets[s["name"]]
                    ax.scatter(
                        [v], [yy], s=28 if is_f else 16, marker=mk,
                        facecolor=row_bg if hollow else col,
                        edgecolor=col if hollow else style.seam_color,
                        linewidth=0.85 if hollow else 0.45,
                        zorder=6 if is_f else 4,
                    )
                    artist = ax.collections[-1]
                    artist._pmf_id = f"{r.get('id', r['label'])}|{m['key']}|{s['name']}"
                    artist._pmf_lane = float(y)
                    if show_winner_halo and win_val is not None and v == win_val:
                        style.winner_halo(ax, v, yy, color=col, size=76.0, lw=0.78, zorder=5.5)
                    anchors_c.append((v, yy))

                if show_focus_values and fv is not None:
                    fv_f = float(fv)
                    # Compute exact point clearance above ANY marker near fv_f (including upward-dodged peers)
                    px_per_x = panel_w_pt / x_span_abs
                    lbl_half_w = 0.5 * style.measure(format(fv_f, fmt), "tick", bold=True) + 4.0
                    max_up_pt = max(
                        (
                            y_offsets.get(ps["name"], 0.0) * row_h_pt + (3.2 if ps["name"] == focus_name else 2.6)
                            for ps, pv in present
                            if abs(pv - fv_f) * px_per_x <= lbl_half_w + 4.5
                        ),
                        default=3.2,
                    )
                    lbl_dy = max(8.2, max_up_pt + 5.2)
                    ax.annotate(
                        format(fv_f, fmt), xy=(fv_f, y), xytext=(0, lbl_dy),
                        textcoords="offset points", ha="center", va="bottom",
                        bbox=dict(facecolor=row_bg, edgecolor="none", pad=0.4, alpha=0.88),
                        zorder=8, **_txt(style, "tick", color=c_focus, on=row_bg, bold=True),
                    )

            if (not show_focus_values) and len(hero_pts) >= 2:
                ax.plot([p[0] for p in hero_pts], [p[1] for p in hero_pts],
                        color=blend(c_focus, 0.55), linestyle=":", linewidth=0.75, zorder=2.5)

            ax.set_yticks(ys)
            if ci == 0:
                ax.set_yticklabels([
                    f"{r['label']}\n{r['sublabel']}" if r.get("sublabel") else r["label"] for r in rows
                ])
            else:
                ax.set_yticklabels([])
            style.section_header(ax, m["label"], m.get("subtitle"), loc="center", y=hdr_y, sub_gap=hdr_sub_gap)
            fig.canvas.draw()
            panels_dist[m["key"]] = dist_from_axes(ax, anchors_c, diameter_pt=5.5, target_width_in=style.width_in)

        key_entries = [
            {
                "kind": "marker",
                "marker": s.get("marker", "o" if s["name"] == focus_name else "s"),
                "hollow": bool(s.get("hollow", s["name"] != focus_name)),
                "color": s["color"],
                "label": s["name"],
            }
            for s in series
        ]
        if title:
            fig.text(0.02, 1.0 - 5.5 / h_pt, title, ha="left", va="top", **_txt(style, "panel"))
            if right_note:
                fig.text(0.98, 1.0 - 6.0 / h_pt, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))
            style.top_key(fig, key_entries, y=1.0 - 22.0 / h_pt, right_note=None)
        else:
            style.top_key(fig, key_entries, y=1.0 - 5.5 / h_pt, right_note=right_note)

        return RenderResult(
            fig=fig, axes=axes, archetype="metric_matrix",
            width_in=style.width_in, height_in=h_in,
            panels_dist=panels_dist,
            meta={"n_rows": n_r, "n_metrics": n_c, "n_series": len(series), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_bump_ribbon(
    columns: Sequence[Mapping[str, Any]],
    entities: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    title: str | None = None,
    right_note: str | None = None,
    legend_entries: Sequence[Mapping[str, Any]] = (),
    pill_style: bool = False,
    tie_bracket: tuple[int, int, int] | None = None,
) -> RenderResult:
    """Multi-column Bezier rank ribbon (capped at <=10 single-factor entities to prevent spaghetti).

    Defaults to sleek top-venue editorial curves (`pill_style=False`) with optional per-entity
    family markers (`entity['marker']`), white crossing halos, tabular values, and an optional
    right-hand `tie_bracket=(col_idx, start_rank, end_rank)` grouping tied tail ranks.
    Set `pill_style=True` for compact <=6-row rounded pill nodes.
    """
    n_cols, n_ent = len(columns), len(entities)
    if n_cols < 2 or n_ent < 2:
        raise ValueError("bump_ribbon requires at least 2 columns and 2 entities")
    if n_ent > 10:
        raise ValueError(
            f"bump_ribbon caps at 10 entities (got {n_ent}) to prevent unreadable spaghetti crossings. "
            "Use draw_metric_matrix for two-factor (backbone x method) designs or split into <=10 primary entities."
        )

    if any(len(e["values"]) != n_cols or any(v is not None and not isfinite(v)
               for v in e["values"]) for e in entities):
        raise ValueError("Supply one finite observation or explicit gap per ranking column")
    # Distinct drawing lanes preserve legibility. Equal scores receive identical competition ranks.
    ranks = np.full((n_ent, n_cols), np.nan)
    competition = ranks.copy()
    for c_idx, col in enumerate(columns):
        hb = bool(col.get("higher_better", True))
        valid = [(i, float(e["values"][c_idx])) for i, e in enumerate(entities)
                 if e["values"][c_idx] is not None and isfinite(e["values"][c_idx])]
        valid.sort(key=lambda t: (-t[1] if hb else t[1], t[0]))
        for pos, (i, _) in enumerate(valid):
            ranks[i, c_idx] = pos + 1
            if pos == 0 or valid[pos][1] != valid[pos-1][1]:
                rank = pos + 1
            competition[i, c_idx] = rank

    default_aspect = "1:1" if (n_ent >= 7 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        longest_name = max(
            (style.measure(e["name"], "tick", bold=bool(e.get("focus", False))) for e in entities),
            default=60.0,
        )
        longest_c0 = max(
            (style.measure(e["fmt_values"][0] if e.get("fmt_values") else f"{float(e['values'][0]):.2f}", "tick")
             for e in entities if e["values"][0] is not None),
            default=24.0,
        )
        has_markers = any(e.get("marker") for e in entities)
        est_pill_half = 24.0 if (pill_style and n_ent <= 6) else (longest_c0 + (18.0 if has_markers else 10.0))
        left_margin = min(max(24.0 + longest_name + est_pill_half + 12.0, 128.0), W * 0.44)
        right_margin = 38.0 if pill_style else (38.0 if tie_bracket is not None else 32.0)
        title_w = style.measure(title, "panel") if title else 0.0
        note_w = style.measure(right_note, "tick") if right_note else 0.0
        stack_hdr = bool(title and right_note and (title_w + note_w + 20.0 > W - 20.0))
        top_margin = (78.0 if stack_hdr else 66.0) if title else 50.0
        bot_margin = 32.0 if legend_entries else 20.0

        xs = np.linspace(left_margin, W - right_margin, n_cols)
        ys_grid = np.linspace(H - top_margin, bot_margin, n_ent)
        use_pills = bool(pill_style and n_ent <= 6 and (xs[1] - xs[0]) >= 54.0)
        pill_w = min(46.0, max(32.0, (xs[1] - xs[0]) * 0.50))
        pill_h = min(18.0, max(13.0, (ys_grid[0] - ys_grid[-1]) / max(n_ent - 1, 1) * 0.48))

        if title:
            ax.text(10.0, H - 12.0, title, ha="left", va="center", **_txt(style, "panel", on=style.canvas_bg))
        if right_note:
            ax.text(W - 10.0, H - (24.0 if stack_hdr else 12.0), right_note, ha="right", va="center",
                    **_txt(style, "tick", color=MUTED, on=style.canvas_bg))

        hdr_base = H - top_margin + (pill_h * 0.5 + 8.5 if use_pills else 13.0)
        plate_y0 = max(4.0, bot_margin - 12.0)
        plate_top_cap = H - (34.0 if stack_hdr else (24.0 if (title or right_note) else 6.0))
        plate_y1 = min(plate_top_cap, hdr_base + (22.0 if any(c.get("subtitle") for c in columns) else 12.0))
        if plate_y1 > plate_y0 + 24.0:
            style.stage_plate(ax, 4.0, plate_y0, W - 8.0, plate_y1 - plate_y0, radius=6.0)

        for c_idx, col in enumerate(columns):
            cx = xs[c_idx]
            h_main = ax.text(cx, hdr_base + (12.0 if col.get("subtitle") else 0.0), col["label"], ha="center", va="center",
                             **_txt(style, "label", color=INK, on=style.plate_bg, bold=True))
            if col.get("subtitle"):
                h_sub = ax.text(cx, hdr_base, col["subtitle"], ha="center", va="center",
                                **_txt(style, "tick", color=MUTED, on=style.plate_bg))
                gid = f"brcol_{c_idx}_{id(h_main)}"
                h_main._pmf_pair_group = gid
                h_sub._pmf_pair_group = gid
            if use_pills:
                ax.plot([cx, cx], [bot_margin, H - top_margin],
                        color=style.grid_color if style.is_tinted_plot else style.divider_color,
                        linestyle="-" if style.is_tinted_plot else ":", lw=0.65 if style.is_tinted_plot else 0.52, zorder=1)

        draw_order = sorted(range(n_ent), key=lambda i: (bool(entities[i].get("focus")), i))
        t = np.linspace(0.0, 1.0, 80)
        s_curve = 3 * t * t - 2 * t ** 3
        anchors = []
        for i in draw_order:
            ent = entities[i]
            is_focus = bool(ent.get("focus", False))
            col = ent.get("color") or style.colors[i % len(style.colors)]
            lw = 1.55 if is_focus else 1.05
            alpha = 0.92 if is_focus else 0.78
            z = 6 if is_focus else 3
            ls = ent.get("linestyle", "-" if is_focus else (DASHES[i % len(DASHES)] if use_pills else "-"))

            for c_idx in range(n_cols - 1):
                r0, r1 = ranks[i, c_idx], ranks[i, c_idx + 1]
                if not (isfinite(r0) and isfinite(r1)):
                    continue
                y0, y1 = ys_grid[int(r0) - 1], ys_grid[int(r1) - 1]
                if use_pills:
                    x0, x1 = xs[c_idx] + pill_w * 0.52, xs[c_idx + 1] - pill_w * 0.52
                else:
                    x0 = xs[c_idx] + (20.0 if (c_idx == 0 and has_markers) else 20.0)
                    x1 = xs[c_idx + 1] - 32.0
                if x1 > x0:
                    xx = x0 + (x1 - x0) * t
                    yy = y0 + (y1 - y0) * s_curve
                    u_mid = (0.5 * (x0 + x1) - 4.0) / max(W - 8.0, 1.0)
                    v_mid = (plate_y1 - 0.5 * (y0 + y1)) / max(plate_y1 - plate_y0, 1.0)
                    halo_col = style.surface_color_at(u_mid, v_mid, plate=True)
                    halo_ln, = ax.plot(xx, yy, color=halo_col, linewidth=lw + 1.8, zorder=z - 0.5, solid_capstyle="butt")
                    halo_ln._pmf_halo = True
                    ax.plot(xx, yy, color=col, linewidth=lw, linestyle=ls, alpha=alpha, zorder=z, solid_capstyle="butt")

            for c_idx in range(n_cols):
                r = ranks[i, c_idx]
                if not isfinite(r):
                    continue
                y = ys_grid[int(r) - 1]
                cx = xs[c_idx]
                anchors.append((cx, y))
                rank = int(competition[i, c_idx])
                code = ent.get("id", f"#{rank}")
                v_str = ent["fmt_values"][c_idx] if ent.get("fmt_values") else f"{float(ent['values'][c_idx]):.2f}"
                if c_idx == 0:
                    ax.text(8.0, y, f"#{rank}" if use_pills else code, ha="left", va="center", zorder=8,
                            **_txt(style, "tick", color=col, bold=True))
                    ax.text(24.0, y, ent["name"], ha="left", va="center", zorder=8,
                            **_txt(style, "tick", color=col if is_focus else INK, bold=is_focus))
                if use_pills:
                    face = blend(col, 0.86, style.plate_bg) if is_focus else blend(col, 0.12, style.plate_bg)
                    txt_c = label_ink(PAPER if is_focus else INK, face)
                    ax.add_patch(FancyBboxPatch(
                        (cx - pill_w * 0.5, y - pill_h * 0.5), pill_w, pill_h,
                        boxstyle="round,pad=0.0,rounding_size=3.2",
                        facecolor=face, edgecolor=col, linewidth=0.72, zorder=7,
                    ))
                    ax.text(cx, y, v_str, ha="center", va="center", zorder=9,
                            **_txt(style, "tick", color=txt_c, bold=is_focus, on=face))
                else:
                    if c_idx == 0:
                        val_x = cx + (6.0 if has_markers else 12.0)
                        ax.text(val_x, y, v_str, ha="right", va="center", zorder=8,
                                **_txt(style, "tick", color=col if is_focus else MUTED, on=style.plate_bg, bold=is_focus))
                        if ent.get("marker"):
                            ax.scatter([cx + 13.0], [y], s=28, marker=ent["marker"],
                                       facecolor=col, edgecolor=style.seam_color, linewidth=0.45, zorder=8)
                    else:
                        ax.text(cx - 22.0, y, code, ha="center", va="center", zorder=8,
                                **_txt(style, "tick", color=col, bold=True))
                        ax.text(cx + 14.0, y, v_str, ha="right", va="center", zorder=8,
                                **_txt(style, "tick", color=col if is_focus else INK, bold=is_focus))

        if tie_bracket is not None and not use_pills:
            tb_col, r_start, r_end = tie_bracket
            if 0 <= tb_col < n_cols and 1 <= r_start < r_end <= n_ent:
                bx = xs[tb_col] + 22.0
                y_hi, y_lo = ys_grid[r_start - 1] + 4.0, ys_grid[r_end - 1] - 4.0
                ax.plot([bx - 3.5, bx, bx, bx - 3.5], [y_hi, y_hi, y_lo, y_lo],
                        color=MUTED, linewidth=0.68, solid_capstyle="butt", zorder=6)

        if legend_entries:
            style.top_key(fig, legend_entries, y=max(0.04, 15.0 / H))

        frame_pt = (left_margin - 12.0, bot_margin, W - right_margin + 12.0, H - top_margin)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=6.0, axes="")
        return RenderResult(
            fig=fig, axes={"canvas": ax}, archetype="bump_ribbon",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"ribbon": d_rep},
            meta={"n_columns": n_cols, "n_entities": n_ent, "ranks": competition.tolist(), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )


def draw_rank_arcs(
    items: Sequence[Mapping[str, Any]],
    style: PaperStyle,
    *,
    aspect: str | None = None,
    height_in: float | None = None,
    gain_color: str | None = None,
    loss_color: str | None = None,
    title: str | None = None,
    start_label: str = "Start",
    end_label: str = "End",
) -> RenderResult:
    """Fold two ranking stages onto one horizontal axis (gain arches above, loss below)."""
    if len(items) < 2:
        raise ValueError("rank_arcs requires at least 2 items")
    c_gain = gain_color or style.colors[0]
    c_loss = loss_color or style.colors[1]
    for item in items:
        for field in ("start_rank", "end_rank"):
            value = item[field]
            if isinstance(value, bool) or not float(value).is_integer() or float(value) < 1:
                raise ValueError("Rank must be a positive integer")
    n = max(max(int(it["start_rank"]), int(it["end_rank"])) for it in items)

    default_aspect = "1:1" if style.width_in < 4.5 else style.aspect
    h_in, matched_aspect = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect)
    with mpl.rc_context(style.rc()):
        fig, ax = editorial_canvas(style, h_in, point_coords=True)
        W, H = style.width_in * 72.0, h_in * 72.0
        top_pad = 30.0 if title else 24.0
        bot_pad = 16.0
        mid_y = bot_pad + (H - top_pad - bot_pad) * 0.50
        xs = np.linspace(26.0, W - 26.0, n)
        max_span = max(abs(int(it["start_rank"]) - int(it["end_rank"])) for it in items) or 1
        avail_up = max(16.0, (H - top_pad) - (mid_y + 9.0) - 15.0)
        avail_dn = max(16.0, (mid_y - 9.0) - bot_pad - 15.0)
        max_h = min(avail_up, avail_dn, 62.0)

        if title:
            ax.text(12.0, H - 12.0, title, ha="left", va="center", **_txt(style, "panel", on=style.canvas_bg))

        plate_y1 = H - (22.0 if title else 22.0)
        style.stage_plate(ax, 6.0, 4.0, W - 12.0, max(28.0, plate_y1 - 4.0), radius=6.0)

        for r in range(1, n + 1):
            ax.text(xs[r - 1], mid_y, str(r), ha="center", va="center", zorder=6,
                    **_txt(style, "label", color=INK, on=style.plate_bg, bold=True))

        anchors = []
        theta = np.linspace(0.0, np.pi, 80)
        for it in items:
            s_r, e_r = int(it["start_rank"]), int(it["end_rank"])
            delta = s_r - e_r
            x0, x1 = xs[s_r - 1], xs[e_r - 1]
            anchors.append((x1, mid_y))
            if delta == 0:
                ax.text(x0, mid_y + 13.0, it["label"], ha="center", va="bottom", **_txt(style, "tick", color=MUTED, on=style.plate_bg))
                continue
            sign = 1.0 if delta > 0 else -1.0
            col = c_gain if delta > 0 else c_loss
            cx, rx = 0.5 * (x0 + x1), abs(x1 - x0) * 0.5
            ry = max_h * (abs(delta) / max_span) ** 0.78
            base_y = mid_y + sign * 9.0
            ax.plot(cx + rx * np.cos(theta), base_y + sign * ry * np.sin(theta), color=col, linewidth=1.10, zorder=4)
            ax.scatter([x0], [base_y], s=24, marker="o", facecolor=style.plate_bg, edgecolor=col, linewidth=0.88, zorder=6)
            ax.scatter([x1], [base_y], s=26, marker="o", facecolor=col, edgecolor=style.seam_color, linewidth=0.45, zorder=6)
            ax.text(cx, base_y + sign * (ry + 7.0), f"{it['label']} {fmt_signed(delta, '.0f')}",
                    ha="center", va="bottom" if sign > 0 else "top", zorder=8,
                    **_txt(style, "tick", color=col, on=style.plate_bg, bold=True))

        ax.text(W - 14.0, plate_y1 - 10.0, "Rank gain", ha="right", va="center", **_txt(style, "tick", color=c_gain, on=style.plate_bg))
        ax.text(W - 14.0, 12.0, "Rank loss", ha="right", va="center", **_txt(style, "tick", color=c_loss, on=style.plate_bg))
        from matplotlib.lines import Line2D
        leg_handles = [
            Line2D([0], [0], linestyle="none", marker="o", markersize=5.0, markerfacecolor=style.canvas_bg,
                   markeredgecolor=MUTED, markeredgewidth=0.88, label=start_label),
            Line2D([0], [0], linestyle="none", marker="o", markersize=5.2, markerfacecolor=MUTED,
                   markeredgecolor=style.canvas_bg, markeredgewidth=0.5, label=end_label),
        ]
        fig.legend(
            handles=leg_handles, loc="upper right" if title else "upper center",
            bbox_to_anchor=(0.98 if title else 0.5, 0.96), ncol=2, frameon=False,
            fontsize=style.text("legend")["fontsize"], handlelength=1.4, handletextpad=0.4,
            columnspacing=1.0, borderaxespad=0.0,
        )

        frame_pt = (16.0, 16.0, W - 16.0, H - 24.0)
        d_rep = assess_distribution(_clamp_anchors(anchors, frame_pt), frame_pt, diameter_pt=6.0, axes="")
        return RenderResult(
            fig=fig, axes={"canvas": ax}, archetype="rank_arcs",
            width_in=style.width_in, height_in=h_in,
            panels_dist={"rank_arcs": d_rep},
            meta={"n_items": len(items), "aspect": matched_aspect, "aspect_ratio": round(style.width_in / h_in, 4)},
        )
