"""One-shot publication exporter: PDF (forced Type 42), SVG, 600 DPI PNG, distribution, geometry & visual hazards."""
from __future__ import annotations

import math
from pathlib import Path
import shutil
import subprocess
from typing import Any, Mapping, Sequence

import matplotlib as mpl
import numpy as np

from .audit import audit_matplotlib
from .geometry import check_aspect_ratio, save_distribution
from .layout import fit_layout, inspect_print


def measure_print_text(fig, target_width_in: float, minimum_pt: float = 7.5) -> dict[str, Any]:
    """Measure visible Matplotlib text sizes after uniform scaling to target print width."""
    if not math.isfinite(target_width_in) or target_width_in <= 0:
        raise ValueError("target_width_in must be finite and positive")
    from matplotlib.text import Text
    fig.canvas.draw()
    scale = target_width_in / float(fig.get_figwidth())
    measured = []
    for obj in fig.findobj(match=Text):
        if obj.get_visible() and obj.get_text().strip():
            measured.append({"text": obj.get_text()[:160], "printed_pt": round(obj.get_fontsize() * scale, 3)})
    small = [row for row in measured if row["printed_pt"] < minimum_pt]
    return {
        "figure_width_in": float(fig.get_figwidth()),
        "target_width_in": target_width_in,
        "scale_factor": scale,
        "minimum_required_pt": minimum_pt,
        "minimum_printed_pt": min((r["printed_pt"] for r in measured), default=None),
        "visible_text_count": len(measured),
        "below_minimum": small,
        "warnings": [f"{len(small)} text items are below {minimum_pt:g} pt at target width."] if small else [],
    }


def verify_rendered_figure(path: str | Path) -> dict[str, Any]:
    """Verify non-empty output, PNG resolution/non-blankness, and PDF Type-3 absence via pdffonts."""
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        raise FileNotFoundError(f"Rendered figure missing or empty: {p}")
    info: dict[str, Any] = {"path": str(p), "bytes": p.stat().st_size, "ok": True, "warnings": []}
    suffix = p.suffix.lower()
    if suffix == ".png":
        from PIL import Image
        with Image.open(p) as im:
            info["size_px"] = list(im.size)
            gray = np.asarray(im.convert("L"), dtype=float)
            std_lum = float(np.std(gray))
            info["luminance_std"] = round(std_lum, 2)
            if std_lum < 2.0:
                info["ok"] = False
                info["warnings"].append("PNG appears nearly blank (luminance std < 2.0).")
            if im.size[0] < 900:
                info["warnings"].append(f"PNG width ({im.size[0]} px) is below 900 px; check DPI.")
    elif suffix == ".pdf" and shutil.which("pdffonts"):
        proc = subprocess.run(["pdffonts", str(p)], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            lines = [ln for ln in proc.stdout.splitlines()[2:] if ln.strip()]
            type3 = [ln for ln in lines if "Type 3" in ln]
            info["font_check_completed"] = True
            info["embedded_font_lines"] = len(lines)
            info["type3_fonts"] = type3
            if type3:
                info["ok"] = False
                info["warnings"].append(f"Type 3 font detected in PDF ({len(type3)} font(s)); enforce pdf.fonttype=42.")
        else:
            info["font_check_completed"] = False
            info["warnings"].append("pdffonts returned non-zero status.")
    elif suffix == ".pdf":
        info["font_check_completed"] = False
        info["warnings"].append("pdffonts unavailable; PDF font inspection pending.")
    return info


def export_figure(
    fig_or_result,
    out_stem: str | Path,
    *,
    dpi: int = 600,
    target_width_in: float | None = None,
    panels_dist: Mapping[str, Any] | None = None,
    geometry_objects: Sequence[Mapping[str, Any]] = (),
    geometry_connectors: Sequence[Mapping[str, Any]] = (),
    geometry_allowances: Sequence[Mapping[str, Any]] = (),
    geometry_check: bool = True,
    reflow: bool = False,
    avoid_collisions: bool = True,
    separate_symbols: bool = False,
    evidence=None,
    caption=None,
    captions_dir: str | Path | None = None,
    layout_options: Mapping[str, Any] | None = None,
    formats: Sequence[str] = ("pdf", "svg", "png"),
) -> dict[str, Any]:
    """Export fixed-size PDF (Type 42), SVG, PNG + distribution anchors + geometry & visual-hazard audit.

    Accepts either a `RenderResult` (automatically saving its `panels_dist` and `width_in`)
    or a raw Matplotlib `Figure`. Always enforces `pdf.fonttype=42`, `ps.fonttype=42`, `svg.fonttype='none'`.
    """
    if hasattr(fig_or_result, "fig") and hasattr(fig_or_result, "panels_dist"):
        fig = fig_or_result.fig
        if target_width_in is None:
            target_width_in = float(fig_or_result.width_in)
        if panels_dist is None and fig_or_result.panels_dist:
            panels_dist = fig_or_result.panels_dist
    else:
        fig = fig_or_result

    width_in = float(target_width_in or fig.get_figwidth())
    if reflow and not (geometry_objects or geometry_connectors or geometry_allowances):
        layout_report = fit_layout(fig, **dict(layout_options or {}))
    else:
        layout_report = dict(status="preserved", needs_review=True, changes=[])

    from .collision import resolve_labels, outline_pairs
    rings = outline_pairs(fig, width_in) if geometry_check and separate_symbols else []
    moves = resolve_labels(fig, width_in) if avoid_collisions and geometry_check else []
    stem = Path(out_stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths = {ext: stem.with_suffix("." + ext) for ext in formats}

    from .evidence import check_inputs, seal
    records = check_inputs(evidence, fig, stem.parent)
    # Always force Type 42 vector fonts and preserve exact figure substrate facecolor!
    fig_fc = fig.get_facecolor()
    with mpl.rc_context({
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "savefig.bbox": None,
        "savefig.pad_inches": 0,
        "savefig.facecolor": fig_fc,
    }):
        for ext, path in paths.items():
            fig.savefig(path, format=ext, dpi=dpi, bbox_inches=None, pad_inches=0, facecolor=fig_fc)

    result: dict[str, Any] = {ext: verify_rendered_figure(path) for ext, path in paths.items()}
    result["data_status"] = seal(stem, paths.values(), records)
    result["layout"] = layout_report
    result["label_moves"] = moves
    result["outlined_pairs"] = rings
    result["physical_size_in"] = [float(fig.get_figwidth()), float(fig.get_figheight())]
    ar_info = check_aspect_ratio(float(fig.get_figwidth()), float(fig.get_figheight()))
    result["aspect"] = ar_info["matched_aspect"]
    result["aspect_ratio"] = ar_info["actual_ratio"]
    result["aspect_ok"] = ar_info["ok"]
    result["print_text"] = measure_print_text(fig, width_in)

    if caption is not None:
        from .captions import coerce_caption, write_caption
        cap_obj = coerce_caption(caption, default_figure=stem.name)
        cdir = Path(captions_dir) if captions_dir is not None else (
            stem.parent.parent / "captions" if stem.parent.name in ("figures", "draft", "refined") else stem.parent / "captions"
        )
        cpaths = write_caption(cap_obj, cdir, strict=True)
        result["caption"] = {
            "status": "written",
            "figure": cap_obj.figure,
            "label": cap_obj.label,
            "title": cap_obj.title,
            "paths": {k: str(v) for k, v in cpaths.items()},
        }

    if "svg" in paths:
        result["print_review"] = inspect_print(paths["svg"], width_in)
        if panels_dist:
            dist_path = save_distribution(paths["svg"], dict(panels_dist), width_in=width_in)
            result["distribution_path"] = str(dist_path)

    if geometry_check:
        result["geometry"] = audit_matplotlib(
            fig, stem, target_width_in=width_in,
            objects=geometry_objects, connectors=geometry_connectors,
            allowances=geometry_allowances, artifacts=list(paths.values()),
        )
        result["visual_hazard_count"] = result["geometry"]["visual_hazard_count"]
        result["visual_hazards"] = result["geometry"]["visual_hazards"]
    else:
        # Never reuse a previous collision report for an unchecked re-export.
        stem.with_suffix(".geometry_report.json").write_text('{"status":"not_run"}\n')
        result["geometry"] = {"status": "not_run", "visual_review": "pending"}
        result["visual_hazard_count"] = 0
        result["visual_hazards"] = []

    pdf_ok = result["pdf"]["ok"] if "pdf" in result else True
    png_ok = result["png"]["ok"] if "png" in result else True
    svg_ok = result["svg"]["ok"] if "svg" in result else True
    err_hazards = [h for h in result["visual_hazards"] if h.get("severity") == "error"]
    result["ok"] = bool(pdf_ok and png_ok and svg_ok and ar_info["ok"] and not err_hazards)
    result["ready_for_review"] = bool(result["ok"] and geometry_check
                                      and not result["visual_hazards"] and records
                                      and not result["geometry"].get("candidates"))
    return result
