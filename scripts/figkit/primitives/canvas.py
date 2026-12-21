"""Shared canvas, RenderResult (with one-shot .export()), and geometry helpers for primitives."""
from __future__ import annotations
from matplotlib.colors import to_rgba

from dataclasses import dataclass, field
from math import isfinite
from pathlib import Path
from typing import Any, Sequence

import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

from ..export import export_figure
from ..geometry import resolve_figure_height, save_distribution
from ..style import PAPER, PaperStyle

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


@dataclass
class RenderResult:
    """Standard return object from every figkit primitive."""
    fig: Any
    axes: dict[str, Any]
    archetype: str
    width_in: float
    height_in: float
    panels_dist: dict[str, dict[str, Any]] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    def save_distribution(self, svg_path: str | Path) -> Path | None:
        if not self.panels_dist:
            return None
        return save_distribution(svg_path, self.panels_dist, width_in=self.width_in)

    def export(self, out_stem: str | Path, *, dpi: int = 600, reflow: bool = False,
               geometry_check: bool = True, **kwargs) -> dict[str, Any]:
        """One-shot export: Type-42 PDF, SVG, PNG, .distribution.json, geometry & visual hazards."""
        return export_figure(
            self, out_stem, dpi=dpi, target_width_in=self.width_in,
            panels_dist=self.panels_dist, reflow=reflow, geometry_check=geometry_check, **kwargs,
        )
