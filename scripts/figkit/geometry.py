"""Print-slot sizing, coordinate primitives, and observation-anchor density checks."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import cos, floor, hypot, isfinite, radians, sin, sqrt
from numbers import Integral, Real
from pathlib import Path
import json
import math
import re
import shutil
import subprocess
import tempfile

SPANS = ("line", "column", "text")
ALLOWED_ASPECTS: dict[str, float] = {"1:1": 1.0, "2:1": 2.0}  # width : height
ASPECT_TOLERANCE: float = 0.015


def normalize_aspect(aspect: str | float | int | None = "2:1") -> tuple[str, float]:
    """Validate and normalize figure aspect ratio to strictly '1:1' (1.0) or '2:1' (2.0)."""
    if aspect is None:
        return "2:1", 2.0
    if isinstance(aspect, str):
        key = aspect.strip().lower().replace("：", ":")
        aliases = {"1:1": "1:1", "1": "1:1", "square": "1:1", "2:1": "2:1", "2": "2:1", "wide": "2:1"}
        if key in aliases:
            canon = aliases[key]
            return canon, ALLOWED_ASPECTS[canon]
        raise ValueError(f"Unsupported aspect ratio '{aspect}'. Only strict '1:1' and '2:1' (width:height) are allowed.")
    if isinstance(aspect, (int, float)) and not isinstance(aspect, bool) and math.isfinite(float(aspect)):
        val = float(aspect)
        for canon, target in ALLOWED_ASPECTS.items():
            if abs(val - target) <= ASPECT_TOLERANCE:
                return canon, target
    raise ValueError(f"Unsupported aspect ratio {aspect!r}. Only strict '1:1' (1.0) and '2:1' (2.0) are allowed.")


def aspect_height(width_in: float, aspect: str | float | None = "2:1") -> float:
    """Compute exact physical height in inches for a width and canonical aspect ('1:1' or '2:1')."""
    w = inches(width_in)
    _, ratio = normalize_aspect(aspect)
    return w / ratio


def check_aspect_ratio(width_in: float, height_in: float, *, tol: float = ASPECT_TOLERANCE) -> dict:
    """Check whether physical (width, height) strictly matches 1:1 or 2:1 within tolerance."""
    if not (math.isfinite(width_in) and math.isfinite(height_in) and width_in > 0 and height_in > 0):
        raise ValueError("Figure width and height must be positive and finite")
    actual = float(width_in) / float(height_in)
    matched = None
    for canon, target in ALLOWED_ASPECTS.items():
        if abs(actual - target) <= tol:
            matched = canon
            break
    return {
        "ok": matched is not None,
        "width_in": round(float(width_in), 4),
        "height_in": round(float(height_in), 4),
        "actual_ratio": round(actual, 4),
        "matched_aspect": matched,
        "allowed": list(ALLOWED_ASPECTS),
    }


def resolve_figure_height(
    width_in: float,
    *,
    aspect: str | float | None = None,
    height_in: float | None = None,
    default_aspect: str = "2:1",
) -> tuple[float, str]:
    """Resolve and strictly enforce 1:1 or 2:1 figure height from aspect and/or height_in."""
    w = inches(width_in)
    if aspect is not None:
        canon, ratio = normalize_aspect(aspect)
        target_h = w / ratio
        if height_in is not None:
            h_val = float(height_in)
            if not math.isfinite(h_val) or h_val <= 0:
                raise ValueError("height_in must be positive and finite")
            chk = check_aspect_ratio(w, h_val)
            if chk["matched_aspect"] != canon:
                raise ValueError(
                    f"height_in={h_val:.4f} contradicts aspect='{canon}' for width_in={w:.4f} "
                    f"(expected height_in={target_h:.4f})."
                )
            return h_val, canon
        return target_h, canon
    if height_in is not None:
        h_val = float(height_in)
        if not math.isfinite(h_val) or h_val <= 0:
            raise ValueError("height_in must be positive and finite")
        chk = check_aspect_ratio(w, h_val)
        if not chk["ok"]:
            raise ValueError(
                f"height_in={h_val:.4f} for width_in={w:.4f} gives aspect ratio {chk['actual_ratio']:.3f}:1, "
                f"violating the strict 1:1 or 2:1 policy. Use aspect='1:1' (height_in={w:.4f}) "
                f"or aspect='2:1' (height_in={w / 2.0:.4f})."
            )
        return h_val, str(chk["matched_aspect"])
    canon, ratio = normalize_aspect(default_aspect)
    return w / ratio, canon


# ---------------------------------------------------------------------------
# 1. Print Slot & Canvas Sizing
# ---------------------------------------------------------------------------
def inches(value) -> float:
    """Parse an explicit physical dimension. A bare number denotes inches."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        x = float(value)
    elif isinstance(value, str):
        m = re.fullmatch(r"\s*(\d+(?:\.\d*)?|\.\d+)\s*(mm|cm|in|pt|bp)\s*", value)
        if not m:
            raise ValueError("Supply a measured dimension, e.g. 178mm, 504bp or 510pt (TeX).")
        x = float(m[1]) / {"mm": 25.4, "cm": 2.54, "in": 1.0, "pt": 72.27, "bp": 72.0}[m[2]]
    else:
        raise ValueError("Supply a physical dimension or a number of inches")
    if not math.isfinite(x) or x <= 0:
        raise ValueError("Width must be positive and finite")
    return x


def template_width(log: str | Path, span: str = "column") -> float:
    """Read a single unambiguous PMF-LINE, PMF-COLUMN or PMF-TEXT width in inches."""
    if span not in SPANS:
        raise ValueError("span must be line, column or text")
    raw = Path(log).read_text(encoding="utf-8", errors="replace")
    marker = "PMF-" + span.upper()
    vals = set()
    for line in raw.splitlines():
        match = re.fullmatch(r"\s*" + marker + r"\s*=\s*(.*)", line)
        if match:
            value = match[1].strip()
            if not value.endswith("pt"):
                raise ValueError(f"Expected TeX pt for {marker} in {log}")
            vals.add(inches(value))
    if len(vals) != 1:
        raise ValueError(f"Missing or conflicting {marker} measurements. Isolate the insertion site or supply its width.")
    return vals.pop()


def print_slot(*, log=None, span=None, width=None, provisional=None, fraction: float = 1.0, source=None) -> dict:
    """Resolve the final artwork width in inches/mm before subtracting internal margins."""
    if sum(v is not None for v in (log, width, provisional)) != 1:
        raise ValueError("Provide exactly one of log, width or provisional")
    if not isinstance(fraction, (int, float)) or isinstance(fraction, bool) or not 0 < fraction <= 1:
        raise ValueError("Use a fraction in (0, 1] relative to the supplied width")
    if log is not None:
        span = "column" if span is None else span
        base = template_width(log, span)
        origin = {"kind": "tex_log", "log": str(log), "marker": "PMF-" + span.upper()}
        label = f"{log} ({origin['marker']})"
    else:
        if span is not None:
            raise ValueError("span only selects a measurement from a TeX log")
        label = "provisional" if provisional is not None else "declared"
        value = provisional if provisional is not None else width
        base = inches(value)
        origin = {"kind": label, "dimension": value}
    target = inches(base * fraction)
    if not math.isfinite(target * 25.4):
        raise ValueError("Width in millimetres must be finite")
    return dict(
        width_in=target, width_mm=target * 25.4, base_width_in=base,
        fraction=fraction, source=str(source or label), span=span,
        provisional=provisional is not None, **origin,
    )


def canvas(width, *, nrows: int = 1, ncols: int = 1, aspect: str | float | None = "2:1",
           ratio: float | None = None, margins=(35, 30, 12, 22), gap=(24, 26)) -> tuple[float, float]:
    """Return exact (width, height) inches obeying strict 1:1 or 2:1 figure aspect ratio."""
    w = inches(width)
    if not all(isinstance(n, int) and n > 0 for n in (nrows, ncols)):
        raise ValueError("Use positive integer row and column counts")
    if any(not math.isfinite(n) or n < 0 for n in (*margins, *gap)):
        raise ValueError("Use nonnegative finite margins and gutters")
    l, b, r, t = margins
    dx, dy = gap
    panel = (72.0 * w - l - r - dx * (ncols - 1)) / ncols
    if panel <= 0:
        raise ValueError("No space for data after margins. Reflow or use the full text width.")
    spec = ratio if ratio is not None else aspect
    _, ar = normalize_aspect(spec)
    return w, w / ar


def fit_traces(ax, lines, *, focus=None, reference=None, target_width_in=None) -> dict:
    """Adapt linewidths and marker sizes of supplied Line2D traces based on rendered crowding."""
    import numpy as np
    if not lines or any(k is not None and k not in lines for k in (focus, reference)):
        raise ValueError("Use a nonempty map of visible line names with matching named roles")
    if focus is not None and focus == reference:
        raise ValueError("Focus and reference must be distinct")
    if any(v.axes is not ax or not v.get_visible() for v in lines.values()):
        raise ValueError("Select visible traces on a single axes")
    fig = ax.figure
    fig.canvas.draw()
    ratio = inches(target_width_in) / fig.get_figwidth() if target_width_in is not None else 1.0
    pt = 72.0 / fig.dpi * ratio
    bbox = ax.bbox
    traces = []
    origin = np.asarray([bbox.x0, bbox.y0])
    size = np.asarray([bbox.width, bbox.height])
    for line in lines.values():
        pts = line.get_transform().transform_path(line.get_path()).vertices
        cells = set()
        finite = np.all(np.isfinite(pts), axis=1)
        for start, end in zip(pts[:-1][finite[:-1] & finite[1:]], pts[1:][finite[:-1] & finite[1:]]):
            d = end - start
            if (np.maximum(start, end) < origin).any() or (np.minimum(start, end) > origin + size).any():
                continue
            n = max(2, min(128, int(np.linalg.norm(d) * pt / 2) + 2))
            p = np.linspace(start, end, n) - origin
            p = p[((p >= 0) & (p <= size)).all(axis=1)]
            cells.update(map(tuple, np.floor(p * pt / 3.0).astype(int)))
        traces.append(cells)
    counts = Counter(c for t in traces for c in t)
    shared = sum(n > 1 for n in counts.values()) / max(1, len(counts))
    crowd = min(1.0, max(0.0, (len(lines) - 2) / 7.0, shared * 2.0))
    warnings = ["Closely overlapping paths. Check crossings and direct labels in grayscale."] if shared > 0.35 else []
    result = {}
    for name, line in lines.items():
        base = 1.68 if name == focus else 1.05 if name == reference else 1.30
        width = round(max(0.88, base * (1.0 - 0.22 * crowd)), 2)
        marker = round(4.6 - 0.95 * crowd, 2)
        line.set_linewidth(width / ratio)
        if line.get_marker() not in (None, "None", "none", "", " "):
            line.set_markersize(marker / ratio)
        else:
            marker = None
        result[str(name)] = dict(width_pt=width, marker_pt=marker)
    return {
        "series": result,
        "shared_cell_fraction": round(shared, 4),
        "warnings": warnings,
        "scope": "Approximate 3 pt occupancy of selected paths. Verify short dashes and dense clusters by eye.",
    }


def proof_pages(pdf, pages, output, *, dpi: int = 144) -> list[str]:
    """Render selected manuscript pages to PNG via Poppler pdftoppm without editing the PDF."""
    if not isinstance(dpi, int) or dpi <= 0:
        raise ValueError("Use positive integer dpi")
    pages = list(dict.fromkeys(pages))
    if not pages or any(not isinstance(p, int) or p <= 0 for p in pages):
        raise ValueError("Supply positive one-based page numbers")
    pdf_path = Path(pdf).resolve(strict=True)
    out_dir = Path(output)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = dict.fromkeys([shutil.which("pdftoppm"), "/usr/bin/pdftoppm"])
    renderer = next(
        (p for p in paths if p and Path(p).is_file() and subprocess.run([p, "-v"], capture_output=True).returncode == 0),
        None,
    )
    if renderer is None:
        raise RuntimeError("A working Poppler pdftoppm is needed for page proofs")
    result = []
    with tempfile.TemporaryDirectory() as td:
        for p in pages:
            tmp = Path(td) / f"page-{p}"
            target = out_dir / (pdf_path.stem + f"-p{p}.png")
            if target.exists():
                raise FileExistsError(f"Choose an empty output path: {target}")
            subprocess.run([renderer, "-png", "-r", str(dpi), "-f", str(p), "-l", str(p),
                            "-singlefile", str(pdf_path), str(tmp)], check=True)
            if not tmp.with_suffix(".png").is_file():
                raise ValueError("Unavailable page " + str(p))
            result.append((tmp.with_suffix(".png"), target))
        for src, dst in result:
            with dst.open("xb") as f:
                f.write(src.read_bytes())
    return [str(dst) for _, dst in result]


# ---------------------------------------------------------------------------
# 2. Custom Coordinate Geometry Primitives
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RadialScale:
    """Linear radius in data coordinates. Angles in degrees CCW from the right."""
    center: tuple[float, float]
    at_reference: float
    step: float
    reference: float = 0.0

    def __post_init__(self):
        if len(self.center) != 2 or not all(map(isfinite, (*self.center, self.at_reference, self.step, self.reference))):
            raise ValueError("A finite origin and scale are required")
        if self.at_reference < 0 or self.step <= 0:
            raise ValueError("Use a nonnegative reference radius and positive step")

    def radius(self, value: float) -> float:
        r = self.at_reference + (value - self.reference) * self.step
        if not isfinite(r) or r < 0:
            raise ValueError("Radius outside the reading scale")
        return r

    def xy(self, angle: float, value: float) -> tuple[float, float]:
        if not isfinite(angle):
            raise ValueError("Invalid angle")
        a = radians(angle)
        r = self.radius(value)
        return self.center[0] + r * cos(a), self.center[1] + r * sin(a)

    def read(self, x: float, y: float) -> float:
        return self.reference + (hypot(x - self.center[0], y - self.center[1]) - self.at_reference) / self.step

    def interval(self, ax, start: float, stop: float, low: float, high: float, **style):
        if not all(map(isfinite, (start, stop))) or not 0 < stop - start <= 360 or high < low:
            raise ValueError("Check angular limits and endpoint order")
        from matplotlib.patches import Wedge
        if high == low:
            raise ValueError("Use arc for a zero-width interval")
        outer = self.radius(high)
        patch = Wedge(self.center, outer, start, stop, width=outer - self.radius(low), **style)
        ax.add_patch(patch)
        return patch

    def arc(self, ax, start: float, stop: float, value: float, **style):
        from matplotlib.patches import Arc
        if not all(map(isfinite, (start, stop))) or not 0 < stop - start <= 360:
            raise ValueError("Invalid angular sweep")
        d = 2.0 * self.radius(value)
        if d == 0:
            raise ValueError("Use a center mark at radius zero")
        return ax.add_patch(Arc(self.center, d, d, theta1=start, theta2=stop, **style))


def budget_envelope(pairs) -> list[tuple[float, float]]:
    """Sorted (cost, highest feasible observed score) breakpoints for a hard cap."""
    best: dict[float, float] = {}
    for cost, score in pairs:
        if not (isfinite(cost) and isfinite(score)) or cost < 0:
            raise ValueError("Expected comparable finite values and nonnegative costs")
        best[cost] = max(score, best.get(cost, score))
    if not best:
        raise ValueError("Missing observations")
    out = []
    for x, y in sorted(best.items()):
        if not out or y > out[-1][1]:
            out.append((x, y))
    return out


def composition_xy(a: float, b: float, c: float, total: float = 1.0, atol: float = 1e-9) -> tuple[float, float]:
    """Equilateral barycentric coordinates. Corners left, right, top in that order."""
    if (not all(map(isfinite, (a, b, c, total, atol))) or min(a, b, c, atol) < 0
            or total <= 0 or abs(a + b + c - total) > atol):
        raise ValueError("Three nonnegative parts with the declared sum are required")
    return (b + c / 2.0) / total, sqrt(3.0) / 2.0 * c / total


# ---------------------------------------------------------------------------
# 3. Observation-Anchor Distribution Fit
# ---------------------------------------------------------------------------
def _sizes(value, n: int) -> list[float]:
    values = [float(value)] * n if isinstance(value, Real) else list(map(float, value))
    if len(values) != n or any(not isfinite(v) or v <= 0 for v in values):
        raise ValueError("Give a positive outer diameter in points per mark or one common diameter")
    return values


def _neighbors(xy, sizes, gap: float) -> set[int]:
    step = max(sizes) + gap
    cells: dict[tuple[int, int], list[int]] = defaultdict(list)
    keys = [(floor(x / step), floor(y / step)) for x, y in xy]
    for i, key in enumerate(keys):
        cells[key].append(i)
    near: set[int] = set()
    for i, (x, y) in enumerate(xy):
        if i in near:
            continue
        a, b = keys[i]
        for u, v in ((0, 0), (-1, 0), (1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
            for j in cells.get((a + u, b + v), ()):
                if i != j and hypot(x - xy[j][0], y - xy[j][1]) < (sizes[i] + sizes[j]) / 2.0 + gap:
                    near.update((i, j))
                    break
            if i in near:
                break
    return near


def _axis_density(values, start: float, end: float, ids, near: set[int]) -> dict:
    z = sorted(((values[i] - start) / (end - start), i) for i in ids)
    n = len(z)
    cuts = [0.0] + [v for v, _ in z] + [1.0]
    gap, k = max((b - a, idx) for idx, (a, b) in enumerate(zip(cuts, cuts[1:])))
    left = hits = 0
    best = ()
    for right, (pos, i) in enumerate(z):
        hits += i in near
        while pos - z[left][0] > 0.2 + 1e-10:
            hits -= z[left][1] in near
            left += 1
        count = right - left + 1
        score = (count >= max(3, 0.4 * n), count - n * (pos - z[left][0]), hits, count)
        if score > best:
            best, a, b = score, left, right
    covered, _, crowded, count = best
    lo, hi = z[a][0], z[b][0]
    concentrated = n >= 4 and covered and (gap >= 0.30 - 1e-10 or 2 * crowded >= count)
    return dict(
        n=n, dense_count=count, dense_near=crowded,
        dense_fraction=[round(lo, 5), round(hi, 5)],
        dense_indices=[i for _, i in z[a:b + 1][:16]],
        gap_fraction=round(gap, 5), gap_edges=[round(p, 5) for p in cuts[k:k + 2]],
        gap_kind="edge" if k in (0, n) else "interior",
        concentrated=concentrated,
    )


def assess_distribution(xy_pt, frame_pt, *, diameter_pt, axes: str = "xy", focus=(), clearance_pt: float = 1.0) -> dict:
    """Measure clustering and clearance of real observation anchors in print points."""
    xy = [(float(x), float(y)) for x, y in xy_pt]
    n = len(xy)
    x0, y0, x1, y1 = frame = tuple(map(float, frame_pt))
    if not n or not all(map(isfinite, frame)) or not (x0 < x1 and y0 < y1):
        raise ValueError("Expected observations and a finite, positive plotting rectangle")
    if axes not in ("", "x", "y", "xy") or not isfinite(clearance_pt) or clearance_pt < 0:
        raise ValueError("Use axes='', 'x', 'y' or 'xy' and nonnegative clearance")
    for i, (x, y) in enumerate(xy):
        if not (x0 - 1e-7 <= x <= x1 + 1e-7 and y0 - 1e-7 <= y <= y1 + 1e-7):
            raise ValueError(f"Anchor {i} missing, nonfinite or outside the frame. Check scale and exclusions.")
    focus = list(focus)
    if any(not isinstance(i, Integral) or isinstance(i, bool) or not 0 <= i < n for i in focus):
        raise ValueError("Focus must use zero-based observation indices")
    focus = sorted(set(map(int, focus)))
    sizes = _sizes(diameter_pt, n)
    near = _neighbors(xy, sizes, clearance_pt)
    shared = sum(v for v in Counter(xy).values() if v > 1)
    reports = {}
    messages = []
    blocked = False
    for j, key in enumerate("xy"):
        if key not in axes:
            continue
        vals = [p[j] for p in xy]
        scopes = [(key, range(n))]
        if focus and len(focus) < n:
            scopes.append(("focus_" + key, focus))
        for name, ids in scopes:
            a = reports[name] = _axis_density(vals, frame[j], frame[j + 2], ids, near)
            if a["concentrated"]:
                lo, hi = a["dense_fraction"]
                messages.append(
                    f"{name} {a['dense_count']}/{len(ids)} in {lo:.1%}–{hi:.1%} of the frame, "
                    f"{a['dense_near']} close. Widest {a['gap_kind']} gap {a['gap_fraction']:.1%}."
                )
                blocked |= a["dense_near"] >= 2
    if near:
        messages.append(f"{len(near)}/{n} marks below print clearance, {shared} at shared centers.")
    if blocked:
        messages.append("Revisit this region before styling. Preserve meaningful spans and resolve crowded comparisons.")
    elif messages:
        messages.append("Check local legibility. Preserve meaningful gaps and intentional ties.")
    return dict(
        n=n, frame_pt=frame, clearance_pt=clearance_pt, near_count=len(near),
        coincident_count=shared, near_indices=sorted(near)[:16],
        focus_near_count=len(near.intersection(focus)),
        focus_near_indices=sorted(near.intersection(focus))[:16],
        axes=reports, action="recompose" if blocked else "inspect" if messages else "no_signal",
        hints=messages,
    )


def dist_from_axes(ax, xy, *, diameter_pt, target_width_in=None, **kwargs) -> dict:
    """Map numeric Matplotlib observations through final axes limits and transforms."""
    fig = ax.figure
    fig.canvas.draw()
    width = fig.get_figwidth()
    ratio = 1.0 if target_width_in is None else float(target_width_in) / width
    if not isfinite(ratio) or ratio <= 0:
        raise ValueError("Invalid target width")
    values = [(float(x), float(y)) for x, y in xy]
    if not values:
        raise ValueError("No observations")
    for j, scale in enumerate((ax.get_xscale(), ax.get_yscale())):
        if scale == "log" and any(p[j] <= 0 for p in values):
            raise ValueError("Nonpositive observations cannot use a logarithmic axis")
    pt = 72.0 * ratio / fig.dpi
    return assess_distribution(
        ax.transData.transform(values) * pt,
        ax.bbox.extents * pt,
        diameter_pt=[s * ratio for s in _sizes(diameter_pt, len(values))],
        **kwargs,
    )


def save_distribution(svg: str | Path, panels: dict, *, width_in: float) -> Path:
    """Record anchor distribution measurements beside the exact exported SVG."""
    p = Path(svg)
    if p.suffix.lower() != ".svg" or not panels or not isfinite(width_in) or width_in <= 0:
        raise ValueError("An SVG, named panel measurements and a positive print width are required")
    dest = p.with_suffix(".distribution.json")
    if dest.is_symlink() or (dest.exists() and dest.samefile(p)):
        raise ValueError("Unsafe output path")
    report = dict(svg_sha256=sha256(p.read_bytes()).hexdigest(), width_in=width_in, panels=panels)
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return dest
