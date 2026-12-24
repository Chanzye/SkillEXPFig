"""Shared canvas, EditorialCanvas composer (`compose_panels`), RenderResult, and geometry helpers."""
from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from typing import Any, Mapping, Sequence

import matplotlib as mpl
from matplotlib.colors import to_rgba
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

from ..export import export_figure
from ..geometry import dist_from_axes, resolve_figure_height, save_distribution
from ..style import INK, MUTED, PAPER, PaperStyle

MINUS = "\u2212"


def fmt_signed(val: float, fmt: str = ".1f", suffix: str = "") -> str:
    """Format a signed delta using proper typographic minus (U+2212)."""
    s = format(abs(val), fmt)
    sign = "+" if val > 0 else (MINUS if val < 0 else "")
    return f"{sign}{s}{suffix}"


def _txt(style: PaperStyle, role: str = "label", *, color: str | None = None,
         bold: bool | None = None, on: str | None = None) -> dict[str, Any]:
    kw = style.text(role, color=color, on=on)
    if bold is not None:
        kw["fontweight"] = "bold" if bold else "normal"
    return kw


def _clamp_anchors(xy_pt: Sequence[tuple[float, float]],
                   frame_pt: tuple[float, float, float, float]) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = frame_pt
    eps = 1e-4
    return [
        (min(max(float(x), x0 + eps), x1 - eps), min(max(float(y), y0 + eps), y1 - eps))
        for x, y in xy_pt
        if isfinite(x) and isfinite(y)
    ]


def _ribbon(ax, x0: float, x1: float, y0_b: float, y0_t: float,
            y1_b: float, y1_t: float, color: str, z: int = 4, alpha: float = 0.88):
    """Draw a smooth cubic Bezier alluvial ribbon between left [y0_b, y0_t] and right [y1_b, y1_t]."""
    xm = 0.5 * (x0 + x1)
    verts = [
        (x0, y0_b), (xm, y0_b), (xm, y1_b), (x1, y1_b),
        (x1, y1_t), (xm, y1_t), (xm, y0_t), (x0, y0_t),
        (x0, y0_b),
    ]
    codes = [
        MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.LINETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4,
        MplPath.CLOSEPOLY,
    ]
    ax.add_patch(PathPatch(
        MplPath(verts, codes), facecolor=to_rgba(color, alpha),
        edgecolor="none", linewidth=0.0, zorder=z,
    ))


def editorial_canvas(style: PaperStyle, height_in: float | None = None, *,
                     aspect: str | None = None, point_coords: bool = False) -> tuple[Any, Any]:
    """Create a figure at exact final print width obeying strict 1:1 or 2:1 aspect ratio.

    When point_coords=True, returns (fig, ax) on a frameless 72-pt/in canvas.
    """
    h_in, _ = resolve_figure_height(style.width_in, aspect=aspect, height_in=height_in, default_aspect=style.aspect)
    fig = plt.figure(figsize=(style.width_in, h_in), facecolor=style.canvas_bg)
    fig._pmf_max_chromatic_hues = max(int(getattr(fig, "_pmf_max_chromatic_hues", 3)), int(style.max_chromatic_hues))
    if point_coords:
        w_pt = style.width_in * 72.0
        h_pt = h_in * 72.0
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], xlim=(0.0, w_pt), ylim=(0.0, h_pt), aspect="equal")
        ax.set_facecolor(style.canvas_bg)
        ax.axis("off")
        return fig, ax
    return fig, None


def _collect_axes_anchors(ax) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for ln in ax.get_lines():
        if getattr(ln, "_pmf_is_grid", False) or getattr(ln, "_pmf_halo", False):
            continue
        xd, yd = ln.get_xdata(orig=False), ln.get_ydata(orig=False)
        if len(xd) and len(yd):
            step = max(1, len(xd) // 16)
            for x, y in zip(xd[::step], yd[::step]):
                try:
                    xf, yf = float(x), float(y)
                    if isfinite(xf) and isfinite(yf):
                        pts.append((xf, yf))
                except (TypeError, ValueError):
                    pass
    for col in ax.collections:
        if getattr(col, "_pmf_sample_cloud", False):
            continue
        offs = col.get_offsets()
        if len(offs):
            step = max(1, len(offs) // 24)
            for xy in offs[::step]:
                if len(xy) >= 2 and isfinite(float(xy[0])) and isfinite(float(xy[1])):
                    pts.append((float(xy[0]), float(xy[1])))
    for p in ax.patches:
        if getattr(p, "_pmf_is_backdrop", False):
            continue
        if hasattr(p, "get_x") and hasattr(p, "get_width") and hasattr(p, "get_y") and hasattr(p, "get_height"):
            cx = float(p.get_x()) + 0.5 * float(p.get_width())
            cy = float(p.get_y()) + float(p.get_height())
            if isfinite(cx) and isfinite(cy):
                pts.append((cx, cy))
    return pts[:64]


@dataclass
class RenderResult:
    """Standard return object from every figkit primitive and EditorialCanvas."""
    fig: Any
    axes: dict[str, Any]
    archetype: str
    width_in: float
    height_in: float
    panels_dist: dict[str, dict[str, Any]] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    def finalize_distribution(self) -> dict[str, dict[str, Any]]:
        """Auto-measure spatial anchor distribution across all non-empty panels if not already recorded."""
        if self.panels_dist:
            return self.panels_dist
        self.fig.canvas.draw()
        measured: dict[str, dict[str, Any]] = {}
        for name, ax in self.axes.items():
            if ax is None or name in ("colorbar", "cbar", "canvas"):
                continue
            pts = _collect_axes_anchors(ax)
            if pts:
                measured[name] = dist_from_axes(ax, pts, diameter_pt=5.5, target_width_in=self.width_in)
        self.panels_dist = measured
        return self.panels_dist

    def save_distribution(self, svg_path: str | Path) -> Path | None:
        if not self.panels_dist:
            self.finalize_distribution()
        if not self.panels_dist:
            return None
        return save_distribution(svg_path, self.panels_dist, width_in=self.width_in)

    def export(self, out_stem: str | Path, *, dpi: int = 600, reflow: bool = False,
               geometry_check: bool = True, **kwargs) -> dict[str, Any]:
        """One-shot export: Type-42 PDF, SVG, PNG, .distribution.json, geometry & visual hazards."""
        if not self.panels_dist:
            self.finalize_distribution()
        return export_figure(
            self, out_stem, dpi=dpi, target_width_in=self.width_in,
            panels_dist=self.panels_dist, reflow=reflow, geometry_check=geometry_check, **kwargs,
        )


def compose_panels(
    style: PaperStyle,
    *,
    layout: str = "shared_axes",
    nrows: int = 1,
    ncols: int = 2,
    width_ratios: Sequence[float] | None = None,
    height_ratios: Sequence[float] | None = None,
    aspect: str | None = None,
    height_in: float | None = None,
    margins: tuple[float, float, float, float] | None = None,
    gap: tuple[float, float] = (28.0, 26.0),
    grid: str = "y",
    keep_left: bool | None = None,
    panel_titles: Sequence[str] | None = None,
    legend_entries: Sequence[Mapping[str, Any]] = (),
    right_note: str | None = None,
    archetype: str = "custom",
) -> RenderResult:
    """First-class EditorialCanvas composer bridging all 16 layout_library.json patterns & 72 chart recipes.

    Automatically enforces PaperStyle.academic typography, exact 1:1 / 2:1 print dimensions,
    luminous aurora plot substrates, clean (a)/(b) subpanel headers, top key legend, and
    one-shot `.export(..., evidence=..., caption=...)` with full 17-check hazard verification.

    Named `layout` shortcuts:
      - "marginals": main scatter/contour panel + top & right marginal density strips
      - "overview_detail": wide left overview (1.45) + right zoomed detail (1.0)
      - "aligned_tracks": stacked top/bottom synchronized tracks (1.65 / 1.0)
      - "mixed_evidence" / "mechanism_evidence": asymmetric left/right two-panel (1.25 / 1.0)
      - "shared_axes" / "facets" / "parameter_grid" / "independent_panels": nrows x ncols grid
    """
    default_aspect = "1:1" if (nrows >= 2 or style.width_in < 4.5) else style.aspect
    h_in, matched_aspect = resolve_figure_height(
        style.width_in, aspect=aspect, height_in=height_in, default_aspect=default_aspect
    )
    h_pt = h_in * 72.0

    with mpl.rc_context(style.rc()):
        fig, _ = editorial_canvas(style, h_in, point_coords=False)
        top_m = 36.0 if (legend_entries or right_note) else (24.0 if panel_titles else 14.0)
        if legend_entries and panel_titles:
            top_m = 44.0
        left_m, bot_m, right_m, top_m = margins if margins is not None else (42.0, 32.0, 14.0, top_m)

        axes: dict[str, Any] = {}
        if layout == "marginals":
            w_pt = style.width_in * 72.0
            avail_w = w_pt - left_m - right_m
            avail_h = h_pt - bot_m - top_m
            g_m = 6.0
            main_w = (avail_w - g_m) * 0.78
            side_w = avail_w - g_m - main_w
            main_h = (avail_h - g_m) * 0.76
            top_h = avail_h - g_m - main_h
            ax_main = fig.add_axes([left_m / w_pt, bot_m / h_pt, main_w / w_pt, main_h / h_pt])
            ax_top = fig.add_axes([left_m / w_pt, (bot_m + main_h + g_m) / h_pt, main_w / w_pt, top_h / h_pt], sharex=ax_main)
            ax_side = fig.add_axes([(left_m + main_w + g_m) / w_pt, bot_m / h_pt, side_w / w_pt, main_h / h_pt], sharey=ax_main)
            style.style_axis(ax_main, grid="xy" if grid else "", keep_left=keep_left)
            ax_top.set_axis_off()
            ax_side.set_axis_off()
            axes = {"main": ax_main, "top": ax_top, "right": ax_side}
        else:
            if layout == "overview_detail" and width_ratios is None and nrows == 1 and ncols == 2:
                cols = (1.45, 1.0)
                rows = (1.0,)
            elif layout == "aligned_tracks" and height_ratios is None and ncols == 1:
                cols = (1.0,)
                rows = (1.65, 1.0) if nrows <= 2 else tuple(1.0 for _ in range(nrows))
            elif layout in ("mixed_evidence", "mechanism_evidence") and width_ratios is None and nrows == 1 and ncols == 2:
                cols = (1.25, 1.0)
                rows = (1.0,)
            else:
                cols = tuple(float(x) for x in width_ratios) if width_ratios else tuple(1.0 for _ in range(ncols))
                rows = tuple(float(x) for x in height_ratios) if height_ratios else tuple(1.0 for _ in range(nrows))

            boxes = style.panels(h_pt, columns=cols, rows=rows, margins=(left_m, bot_m, right_m, top_m), gap=gap)
            names = [f"p{i}" for i in range(len(boxes))] if len(boxes) > 1 else ["main"]
            for idx, (nm, box) in enumerate(zip(names, boxes)):
                ax = fig.add_axes(box)
                style.style_axis(ax, grid=grid, keep_left=keep_left)
                if panel_titles and idx < len(panel_titles) and panel_titles[idx]:
                    style.section_header(ax, str(panel_titles[idx]), loc="left", y=1.04)
                axes[nm] = ax

        if legend_entries:
            style.top_key(fig, legend_entries, y=0.985, right_note=right_note)
        elif right_note:
            fig.text(0.98, 0.982, right_note, ha="right", va="top", **_txt(style, "tick", color=MUTED))

        return RenderResult(
            fig=fig,
            axes=axes,
            archetype=archetype,
            width_in=style.width_in,
            height_in=h_in,
            meta={
                "layout": layout,
                "n_panels": len(axes),
                "aspect": matched_aspect,
                "aspect_ratio": round(style.width_in / h_in, 4),
            },
        )
