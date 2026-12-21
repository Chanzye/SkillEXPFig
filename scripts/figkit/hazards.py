#!/usr/bin/env python3
"""Post-draw Matplotlib visual-hazard detector catching collisions blind to basic AABB checks.

Detects eight high-frequency failure modes in publication plots:
  1. text_low_contrast     — text rendered over a colored patch with WCAG contrast < 4.5:1
  2. text_on_hatch         — text sitting directly over a hatched patch without an opaque halo
  3. text_line_crossing    — text ink box sliced by a data curve, stem, trapezoid wall, or unhaloed ref line
  4. text_patch_straddle   — text crossing a ribbon/trapezoid/arc/box boundary
  5. arrow_crosses_data    — annotation leader arrow slicing across another curve, bar, or text
  6. truncated_bar_zero    — positive magnitude bars or vertical stems anchored on a truncated non-zero axis
  7. text_text_overlap     — direct ink overlap between non-tick text labels
  8. spaghetti_crossings   — dense steep line-line crossing tangle in narrow transition bands
  9. text_outside_canvas   — visible text clipped outside the figure canvas
 10. hue_overload          — more than 3 chromatic hue families in one figure

No figure artists are mutated. Coordinates are final printed points (top-left origin).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from matplotlib.colors import to_rgba
from matplotlib.container import BarContainer
from matplotlib.patches import Arc, FancyBboxPatch, PathPatch, Polygon, Rectangle, Wedge
from matplotlib.text import Annotation, Text

from .audit import _segment_box, _segment_intersection
from .style import PAPER, contrast, luminance


def _rgba_over_bg(color, alpha_override=None, bg_rgb: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> tuple[float, float, float, float] | None:
    if color is None:
        return None
    if isinstance(color, str) and color.lower() in ("none", ""):
        return None
    try:
        r, g, b, a = to_rgba(color)
    except (ValueError, TypeError):
        return None
    if alpha_override is not None:
        a = a * float(alpha_override)
    if a <= 0.01:
        return None
    br, bg, bb = bg_rgb
    rr = r * a + br * (1.0 - a)
    gg = g * a + bg * (1.0 - a)
    bb_out = b * a + bb * (1.0 - a)
    return (rr, gg, bb_out, a)


def _rgba_over_white(color, alpha_override=None) -> tuple[float, float, float, float] | None:
    return _rgba_over_bg(color, alpha_override, (1.0, 1.0, 1.0))


def _to_hex(rgb: tuple[float, float, float]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(rgb[0] * 255)))),
        max(0, min(255, int(round(rgb[1] * 255)))),
        max(0, min(255, int(round(rgb[2] * 255)))),
    )


def _has_opaque_halo(text: Text) -> tuple[bool, str | None]:
    bp = text.get_bbox_patch()
    if bp is None or not bp.get_visible():
        return False, None
    # Note: Matplotlib's bp.get_facecolor() already incorporates bp.get_alpha().
    fc = _rgba_over_white(bp.get_facecolor())
    if fc is None or fc[3] < 0.82:
        return False, None
    return True, _to_hex(fc[:3])


def _inset_box(box: list[float], dx: float = 0.8, dy: float = 1.2) -> list[float]:
    w = box[2] - box[0]
    h = box[3] - box[1]
    ix = min(dx, w * 0.18)
    iy = min(dy, h * 0.22)
    return [box[0] + ix, box[1] + iy, box[2] - ix, box[3] - iy]


def _box_center(box: list[float]) -> tuple[float, float]:
    return (0.5 * (box[0] + box[2]), 0.5 * (box[1] + box[3]))


def _point_in_box(pt: tuple[float, float], box: list[float], tol: float = 0.0) -> bool:
    return (box[0] - tol <= pt[0] <= box[2] + tol) and (box[1] - tol <= pt[1] <= box[3] + tol)


def _box_contains(outer: list[float], inner: list[float], tol: float = 0.5) -> bool:
    return (
        inner[0] >= outer[0] - tol
        and inner[1] >= outer[1] - tol
        and inner[2] <= outer[2] + tol
        and inner[3] <= outer[3] + tol
    )


def _polyline_hits_box(pts: list[list[float]], box: list[float]) -> bool:
    for a, b in zip(pts, pts[1:]):
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6:
            continue
        if _segment_box(a, b, box) is not None:
            return True
    return False


def _arc_sample_points(arc: Arc, to_pt, n: int = 48) -> list[list[float]]:
    path = arc.get_path().transformed(arc.get_transform())
    verts = path.interpolated(max(1, n // max(1, len(path.vertices)))).vertices
    return [to_pt(v) for v in verts if np.isfinite(v).all()]


def _patch_boundary_polylines(patch, to_pt) -> list[list[list[float]]]:
    """Return boundary polylines in final printed points for a Matplotlib Patch."""
    if isinstance(patch, Arc):
        pts = _arc_sample_points(patch, to_pt, n=64)
        return [pts] if len(pts) >= 2 else []
    try:
        path = patch.get_path().transformed(patch.get_transform())
        polys = path.to_polygons(closed_only=False)
    except Exception:
        return []
    out = []
    for poly in polys:
        if len(poly) >= 2 and np.isfinite(poly).all():
            pts = [to_pt(v) for v in poly]
            out.append(pts)
    return out


def _shrink_segment(a: list[float], b: list[float], trim_pt: float) -> tuple[list[float], list[float]] | None:
    dx, dy = b[0] - a[0], b[1] - a[1]
    dist = math.hypot(dx, dy)
    if dist <= 2.0 * trim_pt + 1.0:
        return None
    ux, uy = dx / dist, dy / dist
    return ([a[0] + ux * trim_pt, a[1] + uy * trim_pt], [b[0] - ux * trim_pt, b[1] - uy * trim_pt])


def _is_faint_grid_line(line, bg_hex: str = PAPER) -> bool:
    lw = float(line.get_linewidth() or 0.0)
    bg_rgb = to_rgba(bg_hex)[:3]
    col = _rgba_over_bg(line.get_color(), line.get_alpha(), bg_rgb)
    if col is None:
        return True
    hx = _to_hex(col[:3])
    lum = luminance(hx)
    # Faint structural gridlines on white (#D7DFE6, lw<=0.65) OR crisp white gridlines on tinted plot panels
    if lw <= 0.65 and lum >= 0.65:
        return True
    if lw <= 1.25 and lum >= 0.85 and contrast(hx, bg_hex) < 1.38:
        return True
    return False


def _is_dashed_or_dotted(line) -> bool:
    ls = line.get_linestyle()
    if ls in ("--", ":", "-."):
        return True
    if isinstance(ls, tuple) and len(ls) == 2 and ls[1]:
        return True
    return False


def scan_visual_hazards(fig, *, target_width_in: float | None = None, boxes=None) -> list[dict[str, Any]]:
    """Inspect a drawn Matplotlib Figure for visual collisions, low contrast, and truncated bars."""
    width = float(target_width_in or fig.get_figwidth())
    if not math.isfinite(width) or width <= 0:
        raise ValueError("Positive finite target_width_in required")

    canvas = fig.canvas
    if hasattr(canvas, "get_renderer"):
        canvas.draw()
        renderer = canvas.get_renderer()
    else:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        try:
            tmp = FigureCanvasAgg(fig)
            tmp.draw()
            renderer = tmp.get_renderer()
        finally:
            fig.set_canvas(canvas)

    fig_box = fig.bbox
    scale = width * 72.0 / fig_box.width

    def to_pt(p) -> list[float]:
        return [(float(p[0]) - fig_box.x0) * scale, (fig_box.y1 - float(p[1])) * scale]

    def to_rect(b) -> list[float]:
        return [
            (b.x0 - fig_box.x0) * scale,
            (fig_box.y1 - b.y1) * scale,
            (b.x1 - fig_box.x0) * scale,
            (fig_box.y1 - b.y0) * scale,
        ]

    # Collect axis tick / label IDs so tick marks & axis titles are handled accurately
    tick_text_ids: set[int] = set()
    axis_label_ids: set[int] = set()
    excluded_text_ids: set[int] = set()
    legend_text_ids: set[int] = set()
    for leg in list(fig.legends) + [a.get_legend() for a in fig.axes if a.get_legend() is not None]:
        for t in leg.get_texts():
            legend_text_ids.add(id(t))
    for ax in fig.axes:
        axis_label_ids.add(id(ax.xaxis.label))
        axis_label_ids.add(id(ax.yaxis.label))
        axis_label_ids.add(id(ax.title))
        for axis in (ax.xaxis, ax.yaxis):
            ticks = list(axis.get_major_ticks()) + list(axis.get_minor_ticks())
            low, high = sorted(axis.get_view_interval())
            hidden = not (ax.get_visible() and ax.axison and axis.get_visible())
            if hidden:
                excluded_text_ids.update(id(t) for t in axis.findobj(match=Text))
            for tk in ticks:
                tick_text_ids.update([id(tk.label1), id(tk.label2)])
                if hidden or tk.get_loc() < low - 1e-9 or tk.get_loc() > high + 1e-9:
                    excluded_text_ids.update([id(tk.label1), id(tk.label2)])

    # Gather visible Text items
    texts: list[dict[str, Any]] = []
    for idx, t in enumerate(fig.findobj(match=Text)):
        if id(t) in excluded_text_ids or not t.get_visible() or not t.get_text().strip():
            continue
        b = Text.get_window_extent(t, renderer)
        if not np.isfinite(b.extents).all() or b.width <= 0 or b.height <= 0:
            continue
        rect = to_rect(b)
        ink = _rgba_over_white(t.get_color(), t.get_alpha())
        halo_ok, halo_hex = _has_opaque_halo(t)
        is_chrome = id(t) in tick_text_ids or id(t) in axis_label_ids or id(t) in legend_text_ids
        texts.append({
            "id": f"text_{idx}",
            "artist": t,
            "text": t.get_text().strip().replace("\n", " / "),
            "ax": t.axes,
            "bbox": rect,
            "ink_box": _inset_box(rect),
            "center": _box_center(rect),
            "zorder": float(t.get_zorder()),
            "ink_hex": _to_hex(ink[:3]) if ink else "#1A2938",
            "has_halo": halo_ok,
            "halo_hex": halo_hex,
            "is_chrome": is_chrome,
            "is_tick": id(t) in tick_text_ids,
            "is_legend": id(t) in legend_text_ids,
            "pair_group": getattr(t, "_pmf_pair_group", None),
        })

    # Gather visible Patches per axes (skipping axes.patch backgrounds, legend frames, & architectural backdrop plates)
    fig_bg_rgba = _rgba_over_white(fig.patch.get_facecolor(), fig.patch.get_alpha())
    fig_bg_rgb = fig_bg_rgba[:3] if fig_bg_rgba else (1.0, 1.0, 1.0)
    fig_bg_hex = _to_hex(fig_bg_rgb)
    ax_bg_map: dict[int, tuple[tuple[float, float, float], str]] = {}
    for ax in fig.axes:
        afc = _rgba_over_bg(ax.patch.get_facecolor(), ax.patch.get_alpha(), fig_bg_rgb)
        argb = afc[:3] if afc else fig_bg_rgb
        ax_bg_map[id(ax)] = (argb, _to_hex(argb))

    bg_patch_ids = {id(fig.patch)} | {id(ax.patch) for ax in fig.axes}
    for leg in list(fig.legends) + [a.get_legend() for a in fig.axes if a.get_legend() is not None]:
        bg_patch_ids.add(id(leg.get_frame()))
    text_bbox_ids = {id(t["artist"].get_bbox_patch()) for t in texts if t["artist"].get_bbox_patch() is not None}

    backdrop_plates: list[dict[str, Any]] = []
    patches_info: list[dict[str, Any]] = []
    for ai, ax in enumerate(fig.axes):
        if not ax.get_visible():
            continue
        ax_rgb, ax_hex = ax_bg_map.get(id(ax), (fig_bg_rgb, fig_bg_hex))
        for pi, patch in enumerate(ax.patches):
            if id(patch) in bg_patch_ids or id(patch) in text_bbox_ids or not patch.get_visible():
                continue
            if patch.get_alpha() == 0:
                continue
            if getattr(patch, "_pmf_is_backdrop", False):
                try:
                    pb = patch.get_window_extent(renderer)
                except Exception:
                    continue
                if np.isfinite(pb.extents).all() and pb.width > 0 and pb.height > 0:
                    fc_b = _rgba_over_bg(patch.get_facecolor(), patch.get_alpha(), ax_rgb)
                    if fc_b is None:
                        fallback_hx = getattr(patch, "_pmf_backdrop_hex", None)
                        if fallback_hx:
                            fc_b = _rgba_over_bg(fallback_hx, 1.0, ax_rgb)
                    if fc_b is not None:
                        backdrop_plates.append({
                            "ax": ax,
                            "bbox": to_rect(pb),
                            "rgb": fc_b[:3],
                            "hex": _to_hex(fc_b[:3]),
                            "zorder": float(patch.get_zorder()),
                        })
                continue
            try:
                pb = patch.get_window_extent(renderer)
            except Exception:
                continue
            if not np.isfinite(pb.extents).all() or pb.width <= 0 or pb.height <= 0:
                continue
            prect = to_rect(pb)
            # Composite patch over enclosing backdrop plate if present, else axes facecolor
            base_rgb = ax_rgb
            p_ctr = _box_center(prect)
            for bp in backdrop_plates:
                if bp["ax"] is ax and _point_in_box(p_ctr, bp["bbox"], tol=0.2):
                    base_rgb = bp["rgb"]
            fc = _rgba_over_bg(patch.get_facecolor(), patch.get_alpha(), base_rgb)
            ec = _rgba_over_bg(patch.get_edgecolor(), patch.get_alpha(), base_rgb)
            lw = float(patch.get_linewidth() or 0.0)
            hatch = patch.get_hatch() or ""
            fc_hex = _to_hex(fc[:3]) if fc else None
            fc_lum = luminance(fc_hex) if fc_hex else 1.0
            is_arc = isinstance(patch, Arc)
            # Check if patch is a subtle tint band (very light fill, no visible stroke, no hatch)
            is_subtle_band = (
                not is_arc
                and not hatch
                and (ec is None or lw <= 0.1)
                and (fc_lum >= 0.82 or (fc is not None and fc[3] <= 0.12 and fc_lum >= 0.72))
            )
            patches_info.append({
                "id": f"patch_{ai}_{pi}",
                "artist": patch,
                "ax": ax,
                "bbox": prect,
                "fc_hex": fc_hex,
                "fc_alpha": fc[3] if fc else 0.0,
                "fc_lum": fc_lum,
                "ec": ec,
                "lw": lw,
                "hatch": hatch,
                "zorder": float(patch.get_zorder()),
                "is_arc": is_arc,
                "is_subtle_band": is_subtle_band,
                "polylines": _patch_boundary_polylines(patch, to_pt),
            })

    # Gather visible Lines per axes
    lines_info: list[dict[str, Any]] = []
    for ai, ax in enumerate(fig.axes):
        if not ax.get_visible():
            continue
        ax_rgb, ax_hex = ax_bg_map.get(id(ax), (fig_bg_rgb, fig_bg_hex))
        ax_bgs = {ax_hex, fig_bg_hex} | {bp["hex"] for bp in backdrop_plates if bp["ax"] is ax}
        for li, line in enumerate(ax.lines):
            if not line.get_visible() or line.get_alpha() == 0:
                continue
            lw = float(line.get_linewidth() or 0.0)
            if lw <= 0.05 or any(_is_faint_grid_line(line, bgh) for bgh in ax_bgs):
                continue
            xy = line.get_xydata()
            if len(xy) < 2:
                continue
            try:
                disp = line.get_transform().transform(xy)
            except Exception:
                continue
            pts = [to_pt(p) for p in disp if np.isfinite(p).all()]
            if len(pts) < 2:
                continue
            # Clip segments roughly to axes bbox if clip_on
            lines_info.append({
                "id": f"line_{ai}_{li}",
                "artist": line,
                "ax": ax,
                "pts": pts,
                "lw": lw,
                "dashed": _is_dashed_or_dotted(line),
                "zorder": float(line.get_zorder()),
                "raw_xy": np.asarray(xy, dtype=float),
            })

    hazards: list[dict[str, Any]] = []

    # ---- CHECK 1 & 2: Text contrast & Text over hatched patches ----
    for t in texts:
        if t["is_chrome"]:
            continue
        # Check contrast against opaque halo if present, else against topmost enclosing filled patch
        if t["has_halo"] and t["halo_hex"] is not None:
            c_ratio = contrast(t["ink_hex"], t["halo_hex"])
            if c_ratio < 4.5:
                hazards.append({
                    "kind": "text_low_contrast",
                    "severity": "error",
                    "text": t["text"],
                    "ink": t["ink_hex"],
                    "background": t["halo_hex"],
                    "contrast": round(c_ratio, 2),
                    "message": f"Text '{t['text']}' ({t['ink_hex']}) on bbox '{t['halo_hex']}' has contrast {c_ratio:.2f}:1 (< 4.5:1).",
                })
            continue

        # Find topmost filled patch whose rendered path contains the text center
        enclosing = []
        for p in patches_info:
            if p["is_arc"] or (p["fc_hex"] is None and not p["hatch"]):
                continue
            if not _point_in_box(t["center"], p["bbox"], tol=0.2):
                continue
            # Verify actual shape containment for non-rectangles
            if not isinstance(p["artist"], (Rectangle, FancyBboxPatch)):
                try:
                    # Convert print pt back to display px for contains_point
                    cx_px = fig_box.x0 + t["center"][0] / scale
                    cy_px = fig_box.y1 - t["center"][1] / scale
                    if not p["artist"].contains_point((cx_px, cy_px)):
                        continue
                except Exception:
                    pass
            enclosing.append(p)

        if enclosing:
            top_p = max(enclosing, key=lambda p: p["zorder"])
            if top_p["hatch"]:
                hazards.append({
                    "kind": "text_on_hatch",
                    "severity": "error",
                    "text": t["text"],
                    "patch": top_p["id"],
                    "hatch": top_p["hatch"],
                    "message": f"Text '{t['text']}' sits directly on hatched patch ({top_p['hatch']}) without an opaque white halo.",
                })
            elif top_p["fc_hex"] is not None:
                c_ratio = contrast(t["ink_hex"], top_p["fc_hex"])
                if c_ratio < 4.5:
                    hazards.append({
                        "kind": "text_low_contrast",
                        "severity": "error",
                        "text": t["text"],
                        "ink": t["ink_hex"],
                        "background": top_p["fc_hex"],
                        "contrast": round(c_ratio, 2),
                        "message": f"Text '{t['text']}' ({t['ink_hex']}) inside patch {top_p['id']} ({top_p['fc_hex']}) has contrast {c_ratio:.2f}:1 (< 4.5:1).",
                    })
        else:
            # Verify text contrast against the actual surface background (enclosing backdrop plate, axes, or figure)
            surf_hex = ax_bg_map.get(id(t["ax"]), (fig_bg_rgb, fig_bg_hex))[1] if t["ax"] is not None else fig_bg_hex
            enc_bp = [bp for bp in backdrop_plates if bp["ax"] is t["ax"] and _point_in_box(t["center"], bp["bbox"], tol=0.2)]
            if enc_bp:
                surf_hex = max(enc_bp, key=lambda b: b["zorder"])["hex"]
            c_ratio = contrast(t["ink_hex"], surf_hex)
            if c_ratio < 4.5:
                hazards.append({
                    "kind": "text_low_contrast",
                    "severity": "error",
                    "text": t["text"],
                    "ink": t["ink_hex"],
                    "background": surf_hex,
                    "contrast": round(c_ratio, 2),
                    "message": f"Text '{t['text']}' ({t['ink_hex']}) on surface '{surf_hex}' has contrast {c_ratio:.2f}:1 (< 4.5:1).",
                })

    # ---- CHECK 3: Text sliced by visible data lines / reference lines / trapezoid edges ----
    for t in texts:
        if t["is_chrome"]:
            continue
        for ln in lines_info:
            if t["ax"] is not None and ln["ax"] is not t["ax"]:
                continue
            if not _polyline_hits_box(ln["pts"], t["ink_box"]):
                continue
            # Allow opaque white halo cleanly breaking a dashed/dotted reference line
            if t["has_halo"] and ln["dashed"]:
                continue
            # Allow opaque filled badge/pill sitting strictly between the line and the text
            t_z = float(t["artist"].get_zorder())
            tb = t["ink_box"]
            if any(
                (not p["is_arc"]) and (not p["hatch"]) and p["fc_hex"] is not None
                and p["fc_alpha"] >= 0.90 and ln["zorder"] < p["zorder"] <= t_z
                and (t["ax"] is None or p["ax"] is t["ax"])
                and p["bbox"][0] <= tb[0] + 0.5 and p["bbox"][1] <= tb[1] + 0.5
                and p["bbox"][2] >= tb[2] - 0.5 and p["bbox"][3] >= tb[3] - 0.5
                for p in patches_info
            ):
                continue
            # Skip tiny horizontal/vertical bar caps or single-segment stems shorter than 6 pt
            seg_len = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(ln["pts"], ln["pts"][1:]))
            if seg_len < 6.0:
                continue
            hazards.append({
                "kind": "text_line_crossing",
                "severity": "error" if (not ln["dashed"] or not t["has_halo"]) else "warning",
                "text": t["text"],
                "line": ln["id"],
                "dashed": ln["dashed"],
                "has_halo": t["has_halo"],
                "message": (
                    f"Text '{t['text']}' is crossed by {'dashed' if ln['dashed'] else 'solid'} line "
                    f"{ln['id']} (lw={ln['lw']:.2f}pt)."
                ),
            })
            break  # One report per colliding text is sufficient to trigger repair

    # ---- CHECK 4: Text straddling patch boundaries (trapezoids, ribbons, outer arcs) ----
    for t in texts:
        if t["is_chrome"]:
            continue
        for p in patches_info:
            if t["ax"] is not None and p["ax"] is not t["ax"]:
                continue
            if p["is_subtle_band"]:
                continue
            # White/surface halo cleanly exempts hatched regions and background grid arcs, not solid ribbons/data arcs/bars
            if t["has_halo"] and (p["hatch"] or getattr(p["artist"], "_pmf_is_grid", False)):
                continue
            # If text is cleanly inside a simple Rectangle/FancyBboxPatch (e.g. bar label or pill), skip
            if isinstance(p["artist"], (Rectangle, FancyBboxPatch)) and _box_contains(p["bbox"], t["ink_box"], tol=0.2):
                continue
            # If text has its own bbox pill sitting intentionally inside a wide bar/ribbon without straddling edges, skip
            has_visible_boundary = p["is_arc"] or (p["ec"] is not None and p["lw"] >= 0.4) or (p["fc_lum"] < 0.78)
            if not has_visible_boundary:
                continue
            if any(_polyline_hits_box(poly, t["ink_box"]) for poly in p["polylines"]):
                hazards.append({
                    "kind": "text_patch_straddle",
                    "severity": "error",
                    "text": t["text"],
                    "patch": p["id"],
                    "patch_type": type(p["artist"]).__name__,
                    "message": f"Text '{t['text']}' crosses boundary of {type(p['artist']).__name__} ({p['id']}).",
                })
                break

    # ---- CHECK 5: Annotation leader arrows cutting across data curves, bars, or other text ----
    bar_boxes_by_ax: dict[int, list[tuple[str, list[float]]]] = {}
    for ai, ax in enumerate(fig.axes):
        b_list = []
        for bi, cont in enumerate(ax.containers):
            if isinstance(cont, BarContainer):
                for pi, rect_p in enumerate(cont.patches):
                    if rect_p.get_visible():
                        b_list.append((f"bar_{ai}_{bi}_{pi}", to_rect(rect_p.get_window_extent(renderer))))
        bar_boxes_by_ax[id(ax)] = b_list

    for t in texts:
        art = t["artist"]
        if not isinstance(art, Annotation) or art.arrow_patch is None or not art.arrow_patch.get_visible():
            continue
        try:
            ap = art.arrow_patch
            # Use exact rendered arrow path (works across Matplotlib 3.5-3.10 and curved arrows)
            if hasattr(ap, "_path_original") and ap._path_original is not None:
                v_disp = ap.get_transform().transform(ap._path_original.vertices)
            else:
                v_disp = ap.get_path().transformed(ap.get_transform()).vertices
            if len(v_disp) < 2 or not np.isfinite(v_disp).all():
                continue
            p0, p1 = to_pt(v_disp[0]), to_pt(v_disp[-1])
        except Exception:
            continue
        # Only check meaningful leader lines longer than 14 pt
        shrunk = _shrink_segment(p0, p1, trim_pt=5.5)
        if shrunk is None:
            continue
        sa, sb = shrunk
        # Check crossings with non-dashed data curves in the same axes
        crossed = []
        for ln in lines_info:
            if art.axes is not None and ln["ax"] is not art.axes:
                continue
            if len(ln["pts"]) < 3:  # focus on multi-point data curves rather than single guide lines
                continue
            for u, v in zip(ln["pts"], ln["pts"][1:]):
                if _segment_intersection(sa, sb, u, v) is not None:
                    crossed.append(ln["id"])
                    break
        # Check crossings with bars in the same axes
        for bid, bbox in bar_boxes_by_ax.get(id(art.axes), []):
            if _segment_box(sa, sb, _inset_box(bbox, 0.5, 0.5)) is not None:
                crossed.append(bid)
        if crossed:
            hazards.append({
                "kind": "arrow_crosses_data",
                "severity": "warning",
                "text": t["text"],
                "crossed": crossed[:4],
                "message": f"Leader arrow for '{t['text']}' cuts across plotted data ({', '.join(crossed[:3])}).",
            })
        # CHECK 16: leader line slicing through ANY other visible text (incl. its own sublabel)
        for ot in texts:
            if ot["artist"] is art:
                continue
            if _segment_box(sa, sb, _inset_box(ot["ink_box"], 0.4, 0.6)) is not None:
                hazards.append({
                    "kind": "leader_crosses_text",
                    "severity": "error",
                    "text": t["text"],
                    "crossed_text": ot["text"],
                    "message": (
                        f"Leader line of '{t['text']}' slices through text '{ot['text']}'. "
                        "Move the callout so its leader starts from the label edge and reaches the marker unobstructed."
                    ),
                })
                break

    # ---- CHECK 6: Truncated non-zero magnitude bars & vertical floor-anchored stems ----
    for ai, ax in enumerate(fig.axes):
        if not ax.get_visible() or not ax.axison:
            continue
        y0, y1 = ax.get_ylim()
        x0, x1 = ax.get_xlim()
        # Positive BarContainers with truncated zero axis
        for bi, cont in enumerate(ax.containers):
            if not isinstance(cont, BarContainer) or not cont.patches:
                continue
            # Detect orientation from patches
            sample = cont.patches[0]
            h_vals = [float(p.get_height()) for p in cont.patches if p.get_visible()]
            w_vals = [float(p.get_width()) for p in cont.patches if p.get_visible()]
            y_bases = [float(p.get_y()) for p in cont.patches if p.get_visible()]
            x_bases = [float(p.get_x()) for p in cont.patches if p.get_visible()]
            if not h_vals:
                continue
            is_vertical = len(set(round(w, 6) for w in w_vals)) <= 2 and any(abs(h) > 0 for h in h_vals)
            if is_vertical and all(h > 0 for h in h_vals) and all(yb <= y0 + 1e-6 for yb in y_bases):
                if y0 > 1e-6 and y1 > y0 and (y0 / y1) > 0.05:
                    hazards.append({
                        "kind": "truncated_bar_zero",
                        "severity": "error",
                        "axes_index": ai,
                        "ylim": [round(y0, 4), round(y1, 4)],
                        "message": f"Axes {ai} vertical bars truncate y-axis at {y0:g} instead of true zero 0.",
                    })
                    break
            elif (not is_vertical) and all(w > 0 for w in w_vals) and all(xb <= x0 + 1e-6 for xb in x_bases):
                if x0 > 1e-6 and x1 > x0 and (x0 / x1) > 0.05:
                    hazards.append({
                        "kind": "truncated_bar_zero",
                        "severity": "error",
                        "axes_index": ai,
                        "xlim": [round(x0, 4), round(x1, 4)],
                        "message": f"Axes {ai} horizontal bars truncate x-axis at {x0:g} instead of true zero 0.",
                    })
                    break

        # Detect vertical magnitude stems anchored to a truncated positive y-floor (excluding log scales)
        if ax.get_yscale() == "linear" and y0 > 1e-6 and y1 > y0 and (y0 / y1) > 0.20:
            floor_stems = 0
            for ln in lines_info:
                if ln["ax"] is not ax or ln["dashed"] or len(ln["raw_xy"]) != 2:
                    continue
                rx0, ry0 = ln["raw_xy"][0]
                rx1, ry1 = ln["raw_xy"][1]
                if abs(rx0 - rx1) < 1e-6 and abs(min(ry0, ry1) - y0) <= (y1 - y0) * 0.03 and max(ry0, ry1) > y0 + (y1 - y0) * 0.15:
                    floor_stems += 1
            if floor_stems >= 2:
                hazards.append({
                    "kind": "truncated_bar_zero",
                    "severity": "error",
                    "axes_index": ai,
                    "ylim": [round(y0, 5), round(y1, 5)],
                    "message": (
                        f"Axes {ai} draws {floor_stems} vertical lollipop stems from truncated floor {y0:g} "
                        "(use true zero, floating dots without floor stems, or a zero-centered Δ track)."
                    ),
                })

    # ---- CHECK 7: Direct Text-Text ink overlap ----
    for i in range(len(texts)):
        a = texts[i]
        for j in range(i + 1, len(texts)):
            b = texts[j]
            if a["is_tick"] and b["is_tick"]:
                continue
            ba, bb = a["ink_box"], b["ink_box"]
            ox = min(ba[2], bb[2]) - max(ba[0], bb[0])
            oy = min(ba[3], bb[3]) - max(ba[1], bb[1])
            if ox > 0.8 and oy > 0.8:
                hazards.append({
                    "kind": "text_text_overlap",
                    "severity": "error",
                    "text": f"{a['text']} <> {b['text']}",
                    "overlap_pt": [round(ox, 2), round(oy, 2)],
                    "message": f"Text '{a['text']}' overlaps text '{b['text']}' ({ox:.1f}×{oy:.1f} pt).",
                })

    # ---- CHECK 8: Spaghetti crossing tangle (dense steep line-line crossings in narrow bands) ----
    lines_by_ax: dict[int, list[dict[str, Any]]] = {}
    for ln in lines_info:
        # Exclude crossing-halo underpaints (white or matching tinted surface) and pure horizontal/vertical reference lines
        if getattr(ln["artist"], "_pmf_halo", False):
            continue
        ax_rgb_l, ax_hex_l = ax_bg_map.get(id(ln["ax"]), (fig_bg_rgb, fig_bg_hex))
        col_rgba = _rgba_over_bg(ln["artist"].get_color(), ln["artist"].get_alpha(), ax_rgb_l)
        if col_rgba is not None:
            col_hex = _to_hex(col_rgba[:3])
            if luminance(col_hex) >= 0.96:
                continue
            local_bgs = [ax_rgb_l, fig_bg_rgb] + [bp["rgb"] for bp in backdrop_plates if bp["ax"] is ln["ax"]]
            if any(max(abs(a - b) for a, b in zip(col_rgba[:3], brgb)) < 0.035 for brgb in local_bgs):
                continue
        pts = ln["pts"]
        dx_tot = abs(pts[-1][0] - pts[0][0])
        dy_tot = abs(pts[-1][1] - pts[0][1])
        if dx_tot < 2.0 or dy_tot < 2.0:
            continue
        # Decimate smooth Bezier curves to ~10 segments for fast exact crossing checks
        if len(pts) > 12:
            idx_s = np.linspace(0, len(pts) - 1, 11).round().astype(int)
            pts_c = [pts[k] for k in idx_s]
        else:
            pts_c = pts
        slope = dy_tot / max(dx_tot, 1.0)
        lines_by_ax.setdefault(id(ln["ax"]), []).append({
            "id": ln["id"],
            "pts": pts_c,
            "x0": min(p[0] for p in pts_c),
            "x1": max(p[0] for p in pts_c),
            "y0": min(p[1] for p in pts_c),
            "y1": max(p[1] for p in pts_c),
            "slope": slope,
            "dx": dx_tot,
        })

    for ax_id, grp in lines_by_ax.items():
        if len(grp) < 6:
            continue
        crossings: list[tuple[float, float, float]] = []  # (x, y, max_slope)
        for i in range(len(grp)):
            la = grp[i]
            for j in range(i + 1, len(grp)):
                lb = grp[j]
                if la["x1"] < lb["x0"] or lb["x1"] < la["x0"] or la["y1"] < lb["y0"] or lb["y1"] < la["y0"]:
                    continue
                hit_pt = None
                for u0, u1 in zip(la["pts"], la["pts"][1:]):
                    for v0, v1 in zip(lb["pts"], lb["pts"][1:]):
                        res = _segment_intersection(u0, u1, v0, v1)
                        if res is not None:
                            hit_pt = res[1][0]
                            break
                    if hit_pt is not None:
                        break
                if hit_pt is not None:
                    # Ignore shared endpoints (converging at the exact same anchor)
                    near_end = any(
                        math.hypot(hit_pt[0] - ep[0], hit_pt[1] - ep[1]) < 2.5
                        for ep in (la["pts"][0], la["pts"][-1], lb["pts"][0], lb["pts"][-1])
                    )
                    if not near_end:
                        crossings.append((hit_pt[0], hit_pt[1], max(la["slope"], lb["slope"])))

        if not crossings:
            continue
        # Cluster crossings into 45-pt horizontal transition bands
        band_counts: dict[int, list[tuple[float, float, float]]] = {}
        for cx, cy, sl in crossings:
            bkey = int(cx // 45.0)
            band_counts.setdefault(bkey, []).append((cx, cy, sl))
        max_band = max((len(v) for v in band_counts.values()), default=0)
        steep_crossings = sum(1 for _, _, sl in crossings if sl >= 1.15)
        if len(crossings) >= 18 or (max_band >= 8 and steep_crossings >= 8):
            hazards.append({
                "kind": "spaghetti_crossings",
                "severity": "error",
                "total_crossings": len(crossings),
                "steep_crossings": steep_crossings,
                "max_band_crossings": max_band,
                "message": (
                    f"Dense crossing tangle detected ({len(crossings)} total crossings, "
                    f"{steep_crossings} steep, up to {max_band} in one 45 pt band). "
                    "Facet two-factor data with draw_metric_matrix or limit bump_ribbon to <=10 series."
                ),
            })

    # ---- CHECK 9: Visible text clipped outside canvas bounds ----
    w_pt = fig_box.width * scale
    h_pt = fig_box.height * scale
    clip_tol = 2.0
    for t in texts:
        bx0, by0, bx1, by1 = t["ink_box"]
        overflow = max(-bx0, -by0, bx1 - w_pt, by1 - h_pt)
        if overflow > clip_tol:
            hazards.append({
                "kind": "text_outside_canvas",
                "severity": "error",
                "text": t["text"],
                "overflow_pt": round(overflow, 2),
                "message": f"Text '{t['text']}' extends {overflow:.1f} pt outside the figure canvas.",
            })

    # ---- CHECK 10: Chromatic hue cap (3 for triads; extended 10+ color cards inherit their curated hue cap) ----
    if not getattr(fig, "_pmf_is_swatchbook", False):
        fam = chromatic_hue_families(fig)
        max_hues = int(getattr(fig, "_pmf_max_chromatic_hues", MAX_CHROMATIC_HUES))
        if len(fam) > max_hues:
            hazards.append({
                "kind": "hue_overload",
                "severity": "error",
                "hue_families": fam,
                "message": (
                    f"{len(fam)} chromatic hue families {fam} in one figure (max {max_hues}). "
                    "Keep hero/contrast/third from the locked triad or curated color card; put remaining categories "
                    "on neutrals (style.colors[3:]) and separate them with markers, dashes, or direct labels."
                ),
            })

    # ---- CHECK 11: Text crowding (unrelated non-tick labels closer than 2.0 pt / 1.5 pt) ----
    for i in range(len(texts)):
        a = texts[i]
        if a["is_tick"] or a["is_legend"]:
            continue
        for j in range(i + 1, len(texts)):
            b = texts[j]
            if b["is_tick"] or b["is_legend"]:
                continue
            if a["pair_group"] is not None and a["pair_group"] == b["pair_group"]:
                continue
            ba_ink, bb_ink = a["ink_box"], b["ink_box"]
            ox_ink = min(ba_ink[2], bb_ink[2]) - max(ba_ink[0], bb_ink[0])
            oy_ink = min(ba_ink[3], bb_ink[3]) - max(ba_ink[1], bb_ink[1])
            # Skip pairs already flagged by Check 7 text_text_overlap
            if ox_ink > 0.8 and oy_ink > 0.8:
                continue
            ba, bb = a["bbox"], b["bbox"]
            ox = min(ba[2], bb[2]) - max(ba[0], bb[0])
            oy = min(ba[3], bb[3]) - max(ba[1], bb[1])
            if ox > -2.0 and oy > -1.4:
                gap_pt = max(-ox, -oy, 0.0)
                hazards.append({
                    "kind": "text_crowding",
                    "severity": "error",
                    "text": f"{a['text']} <> {b['text']}",
                    "gap_pt": round(gap_pt, 2),
                    "message": (
                        f"Text '{a['text']}' is crowded against '{b['text']}' (gap {gap_pt:.1f} pt < 2.0 pt). "
                        "Increase spacing, prune dominated labels, or increase figure height_in."
                    ),
                })

    # Checks 12 and 15 share marker contours at the final print scale.
    from .collision import check_boxes
    hazards.extend(check_boxes(fig, width, texts, record=boxes))

    # ---- CHECK 13: Panel overcrowding (excessive interior text coverage or callout bloat) ----
    for ai, ax in enumerate(fig.axes):
        if not (ax.get_visible() and ax.axison):
            continue
        ax_rect = to_rect(ax.bbox)
        ax_w = max(ax_rect[2] - ax_rect[0], 1.0)
        ax_h = max(ax_rect[3] - ax_rect[1], 1.0)
        if ax_w < 90.0 or ax_h < 60.0:
            continue
        ax_area = ax_w * ax_h
        interior_texts = [
            t for t in texts
            if t["ax"] is ax and not t["is_chrome"]
            and ax_rect[0] <= t["center"][0] <= ax_rect[2]
            and ax_rect[1] <= t["center"][1] <= ax_rect[3]
        ]
        if not interior_texts:
            continue
        ink_area = sum(
            max(0.0, t["ink_box"][2] - t["ink_box"][0]) * max(0.0, t["ink_box"][3] - t["ink_box"][1])
            for t in interior_texts
        )
        text_frac = ink_area / ax_area
        groups_seen: set[str] = set()
        for idx_t, t in enumerate(interior_texts):
            groups_seen.add(t["pair_group"] or f"single_{idx_t}")
        n_callouts = len(groups_seen)

        bar_like = sum(
            1 for p in patches_info
            if p["ax"] is ax and isinstance(p["artist"], Rectangle)
            and not p["is_subtle_band"]
            and (p["bbox"][2] - p["bbox"][0]) >= 3.0
            and (p["bbox"][3] - p["bbox"][1]) >= 3.0
        )
        ytick_count = sum(
            1 for tk in ax.yaxis.get_major_ticks()
            if tk.label1.get_visible() and tk.label1.get_text().strip()
        )
        callout_cap = max(12, ytick_count + 2)
        if text_frac > 0.24 or (bar_like == 0 and ax_area < 85000.0 and n_callouts > callout_cap):
            hazards.append({
                "kind": "panel_overcrowded",
                "severity": "error",
                "axes_index": ai,
                "text_area_frac": round(text_frac, 3),
                "interior_callouts": n_callouts,
                "message": (
                    f"Axes {ai} is overcrowded (interior text covers {100.0 * text_frac:.1f}% of plot area; "
                    f"{n_callouts} interior callouts). Keep >=35% open whitespace: label only 5-7 key "
                    "landmarks, move verbose caveats to captions/*.txt, or increase height_in / split panels."
                ),
            })

    # ---- CHECK 14: Visible non-chrome text sliced by axes spine border ----
    for ai, ax in enumerate(fig.axes):
        if not (ax.get_visible() and ax.axison):
            continue
        ax_rect = to_rect(ax.bbox)
        x0, y0, x1, y1 = ax_rect
        spine_segs = {
            "left":   ([x0, y0], [x0, y1]),
            "right":  ([x1, y0], [x1, y1]),
            "top":    ([x0, y0], [x1, y0]),
            "bottom": ([x0, y1], [x1, y1]),
        }
        visible_spines = [
            (side, seg) for side, seg in spine_segs.items()
            if side in ax.spines and ax.spines[side].get_visible()
            and float(ax.spines[side].get_linewidth() or 0.0) > 0.1
        ]
        if not visible_spines:
            continue
        for t in texts:
            if t["is_chrome"] or t["ax"] is not ax:
                continue
            tb = t["ink_box"]
            for side, (sa, sb) in visible_spines:
                if _polyline_hits_box([sa, sb], tb):
                    hazards.append({
                        "kind": "text_spine_crossing",
                        "severity": "error",
                        "axes_index": ai,
                        "spine": side,
                        "text": t["text"],
                        "message": (
                            f"Text '{t['text']}' crosses the visible {side} axes spine of Axes {ai}. "
                            "Widen xlim/ylim, shorten the label, or place it cleanly inside or outside the frame."
                        ),
                    })
                    break

    # ---- CHECK 17: Strict 1:1 or 2:1 figure aspect ratio ----
    from .geometry import check_aspect_ratio
    ar_chk = check_aspect_ratio(float(fig.get_figwidth()), float(fig.get_figheight()))
    if not ar_chk["ok"]:
        w_f, h_f = float(fig.get_figwidth()), float(fig.get_figheight())
        hazards.append({
            "kind": "aspect_ratio_violation",
            "severity": "error",
            "width_in": ar_chk["width_in"],
            "height_in": ar_chk["height_in"],
            "aspect_ratio": ar_chk["actual_ratio"],
            "allowed_aspects": ar_chk["allowed"],
            "message": (
                f"Figure aspect ratio {w_f:.3f}:{h_f:.3f} ({ar_chk['actual_ratio']:.3f}:1) violates the strict "
                f"1:1 or 2:1 policy. For width_in={w_f:.3f}, use height_in={w_f:.3f} (aspect='1:1') "
                f"or height_in={w_f / 2.0:.4f} (aspect='2:1')."
            ),
        })

    return hazards


MAX_CHROMATIC_HUES = 3


def chromatic_hue_families(fig, *, chroma_min: float = 0.2, merge_deg: float = 20.0) -> list[str]:
    """Cluster the hues of every saturated line/patch/text/categorical-marker color in a figure.

    Neutrals (slate, gray, ink), very light tints and continuous colormaps are ignored.
    Returns one representative hex per hue family.
    """
    import colorsys
    from matplotlib.collections import PathCollection, PolyCollection
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    cols: list[tuple[float, float, float]] = []

    def add(c):
        try:
            arr = np.atleast_2d(np.asarray(to_rgba(c) if isinstance(c, str) else c, dtype=float))
        except (ValueError, TypeError):
            return
        for row in arr:
            if row.shape[-1] >= 4 and row[3] < 0.12:
                continue
            cols.append(tuple(float(v) for v in row[:3]))

    skip_bg_ids = {id(fig.patch)} | {id(ax.patch) for ax in fig.axes}
    for art in fig.findobj():
        if id(art) in skip_bg_ids or getattr(art, "_pmf_is_backdrop", False):
            continue
        if not getattr(art, "get_visible", lambda: True)():
            continue
        if isinstance(art, Line2D):
            add(art.get_color())
            mfc = art.get_markerfacecolor()
            if art.get_marker() not in (None, "None", "", " "):
                add(mfc)
        elif isinstance(art, Text):
            if art.get_text().strip():
                add(art.get_color())
        elif isinstance(art, Patch):
            add(art.get_facecolor())
            add(art.get_edgecolor())
        elif isinstance(art, (PathCollection, PolyCollection)):
            if art.get_array() is not None:  # continuous colormap: exempt
                continue
            fc = art.get_facecolor()
            if len(fc) <= 12:
                add(fc)
    hues: list[tuple[float, str]] = []
    for r, g, b in cols:
        if max(r, g, b) - min(r, g, b) < chroma_min:
            continue
        h, _, _ = colorsys.rgb_to_hls(r, g, b)
        hues.append((h * 360.0, _to_hex((r, g, b))))
    fams: list[list[float]] = []
    reps: list[str] = []
    for deg, hx in sorted(hues):
        for i, f in enumerate(fams):
            d = min(abs(deg - f[0]), 360.0 - abs(deg - f[0]))
            if d <= merge_deg:
                break
        else:
            fams.append([deg])
            reps.append(hx)
    return reps
