"""Pre-export grid layout reflow (Matplotlib 3.5+) and read-only SVG print-size/font inspection."""
from __future__ import annotations

from collections import defaultdict
from copy import copy
from itertools import combinations
from math import isfinite

from matplotlib.text import Annotation, Text
from matplotlib.transforms import Bbox, ScaledTranslation


def _get_ncols(k):
    return k._ncols if hasattr(k, "_ncols") else k._ncol


def _set_ncols(k, val):
    if hasattr(k, "_ncols"):
        k._ncols = val
    else:
        k._ncol = val


def _set_loc(k, loc):
    if hasattr(k, "set_loc"):
        k.set_loc(loc)
    else:
        code = k.codes[loc] if isinstance(loc, str) and hasattr(k, "codes") else loc
        k._set_loc(code)


def _grid(fig):
    engine = (fig.get_layout_engine() if hasattr(fig, "get_layout_engine")
              else (fig.get_constrained_layout() or fig.get_tight_layout()))
    if not fig.axes or fig.subfigs or engine or len(fig.legends) > 1:
        return None
    specs = []
    for ax in fig.axes:
        spec = ax.get_subplotspec() if hasattr(ax, "get_subplotspec") else None
        if (spec is None or spec.num1 != spec.num2 or ax.name != "rectilinear"
                or ax.child_axes or not ax.get_in_layout() or ax.get_aspect() != "auto"
                or ax.get_axes_locator() or ax.get_box_aspect() is not None
                or any(abs(x-y) > 1e-6 for x,y in zip(ax.get_position().bounds,
                                                         spec.get_position(fig).bounds))):
            return None
        specs.append(spec)
    grid = specs[0].get_gridspec()
    if (any(s.get_gridspec() is not grid for s in specs)
            or len(set(s.num1 for s in specs)) != len(specs)
            or not hasattr(grid, "locally_modified_subplot_params")
            or grid.locally_modified_subplot_params()):
        return None
    return grid


def _annotations(fig, named):
    out = {}
    for name, labels in (named or {}).items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Use stable, nonempty series names")
        for a in labels if isinstance(labels, (tuple, list)) else [labels]:
            if (not isinstance(a, Annotation) or a.axes not in fig.axes
                    or a.anncoords != "offset points" or a in out):
                raise ValueError("Declare each offset-points Annotation on this figure once")
            out[a] = name
    return out


def _texts(ax, renderer):
    artists = [*ax.texts, ax.title, ax._left_title, ax._right_title]
    for axis in (ax.xaxis, ax.yaxis):
        if ax.axison and axis.get_visible():
            artists.extend([axis.label, axis.offsetText])
            for tick in axis._update_ticks():
                if tick.get_visible():
                    artists.extend([tick.label1, tick.label2])
    return {t: Text.get_window_extent(t, renderer) for t in artists
            if t.get_visible() and t.get_text().strip() and t.get_alpha() != 0
            and (not isinstance(t, Annotation) or t.get_window_extent(renderer).width > 1)}


def _spread(named, boxes, gap, unit):
    # Order by the true anchor in display space, including inverted axes.
    groups = defaultdict(list)
    for a, name in named.items():
        if a not in boxes:
            continue
        b, frame = boxes[a], a.axes.bbox
        side = -1 if b.x1 <= frame.x0 else 1 if b.x0 >= frame.x1 else 0
        if side:
            y = a.get_transform().transform((0, 0))[1]
            groups[a.axes, side].append((y, name, a))
    for (ax, _), group in groups.items():
        labels = [v[2] for v in sorted(group, key=lambda v: v[:2])]
        if len(labels) < 2:
            continue
        pos = []
        y = ax.bbox.y0
        for a in labels:
            pos.append(max(y, boxes[a].y0))
            y = pos[-1] + boxes[a].height + gap
        y = ax.bbox.y1
        for a, lo in reversed(list(zip(labels, pos))):
            bottom = min(lo, y - boxes[a].height)
            x, dy = a.get_position()
            a.set_position((x, float(dy + (bottom - boxes[a].y0) / unit)))
            y = bottom - gap


def _hits_marks(ax, box):
    for line in ax.lines:
        if line.get_visible() and line.get_path().transformed(line.get_transform()).intersects_bbox(
                box, filled=False):
            return True
    for patch in ax.patches:
        if patch.get_visible() and patch.get_window_extent().overlaps(box):
            return True
    for c in ax.collections:
        if c.get_visible() and any(box.contains(x, y) for x,y in
                                   c.get_offset_transform().transform(c.get_offsets())):
            return True
    return False


def _measure(fig, keys, pad, gap):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    bounds = fig.bbox
    frames, boxes, owners, issues = {}, {}, {}, []
    for ax in fig.axes:
        texts = _texts(ax, renderer)
        boxes.update(texts)
        owners.update(dict.fromkeys(texts, ax))
        frames[ax] = Bbox.union([ax.bbox, *texts.values()])
    for t in fig.texts:
        if t.get_visible() and t.get_text():
            boxes[t] = t.get_window_extent(renderer)
    for i, j in combinations(boxes, 2):
        if boxes[i].fully_overlaps(boxes[j]):
            issues.append(f"text {i.get_text()} / {j.get_text()}")
    for t, b in boxes.items():
        if any(ax is not owners.get(t) and ax.bbox.fully_overlaps(b) for ax in fig.axes):
            issues.append("foreign panel: " + t.get_text())
    bad = []
    keyboxes = {k: k.get_window_extent(renderer) for k in keys}
    def clipped(b):
        return (b.x0 < pad-.5 or b.x1 > bounds.width-pad+.5 or
                b.y0 < pad-.5 or b.y1 > bounds.height-pad+.5)
    for i, (k,b) in enumerate(keyboxes.items()):
        if (clipped(b) or any(b.overlaps(t) for t in boxes.values())
                or any(b.overlaps(v) for other,v in keyboxes.items() if other is not k)
                or any(b.overlaps(a.bbox) and (a is not k.axes or _hits_marks(a,b))
                       for a in fig.axes)):
            bad.append(k)
            issues.append(f"legend {i+1}")
    for k,b in keyboxes.items():
        if k.axes is not None:
            frames[k.axes] = Bbox.union([frames[k.axes], b])
    for i, frame in enumerate(frames.values()):
        if clipped(frame):
            issues.append(f"panel {i+1} margin")
    for a,b in combinations(frames.values(), 2):
        if a.padded(gap/2-.25).fully_overlaps(b.padded(gap/2-.25)):
            issues.append("panel gap")
    for t,b in boxes.items():
        if t in fig.texts and clipped(b):
            issues.append("figure text margin")
    def points(b):
        return [round(float(v)*72/fig.dpi, 3) for v in b.bounds]
    report = dict(size_in=[float(x) for x in fig.get_size_inches()], issues=issues,
                  panels_pt=[points(b) for b in frames.values()],
                  legends_pt=[points(b) for b in keyboxes.values()], text_count=len(boxes))
    return report, frames, boxes, bad


class _Key:
    """Repack the existing label/handle pairs. Never regenerate their proxies.

    Matplotlib's set_ncols alone does not rebuild a drawn legend. Keep this
    private packer access isolated and restore the exact old tree on failure.
    """
    def __init__(self, k):
        self.key = k
        self.packer = k._legend_handle_box
        self.columns = self.packer.get_children()
        self.old = _get_ncols(k), k._loc, k._bbox_to_anchor, k._loc_used_default

    def restore(self):
        k = self.key
        self.packer._children = self.columns
        nc, k._loc, k._bbox_to_anchor, k._loc_used_default = self.old
        _set_ncols(k, nc)

    def fit(self, fig, renderer, width, upper):
        k = self.key
        pairs = [item for col in self.columns for item in col.get_children()]
        if k._mode == "expand" or not pairs or len(pairs) != len(k.texts):
            raise ValueError("Custom legend requires manual layout")
        choices = []
        for n in range(1, len(pairs)+1):
            cols = []
            q, r = divmod(len(pairs), n)
            for j in range(n):
                col = copy(self.columns[0])
                start = j*q + min(j,r)
                col._children = pairs[start:start+q+(j<r)]
                cols.append(col)
            self.packer._children = cols
            b = k.get_window_extent(renderer)
            if b.width <= width:
                choices.append((b.height, b.width, n, cols))
        if not choices:
            raise ValueError("Legend cannot fit at this print width")
        _, _, nc, self.packer._children = min(choices)
        _set_ncols(k, nc)
        _set_loc(k, "lower center" if upper else "upper center")


def _adjust(fig, grid, frames, boxes, keys, pad, gap, height_limit, min_height):
    w, h = fig.bbox.width, fig.bbox.height
    left = right = bottom = top = pad
    dx = dy = gap
    for ax, b in frames.items():
        p, s = ax.bbox, ax.get_subplotspec()
        if s.is_first_col(): left = max(left, pad+p.x0-b.x0)
        if s.is_last_col(): right = max(right, pad+b.x1-p.x1)
        if s.is_first_row(): top = max(top, pad+b.y1-p.y1)
        if s.is_last_row(): bottom = max(bottom, pad+p.y0-b.y0)
        for other, c in frames.items():
            t = other.get_subplotspec()
            if s.num1+1 == t.num1 and s.rowspan == t.rowspan:
                dx = max(dx, gap+b.x1-p.x1+other.bbox.x0-c.x0)
            if s.num1+grid.ncols == t.num1:
                dy = max(dy, gap+p.y0-b.y0+c.y1-other.bbox.y1)
    for t,b in boxes.items():
        if t in fig.texts:
            if b.y0 > h/2: top += h-b.y0+gap
            else: bottom += b.y1+gap
    for k in keys:
        if k.axes is None:
            b = k.get_window_extent()
            if b.y0 > h/2: top += h-b.y0+gap-pad
            else: bottom += b.y1+gap-pad
    nc, nr = grid.ncols, grid.nrows
    new_h = max(h, top+bottom+(nr-1)*dy+nr*min_height)
    aw = (w-left-right-(nc-1)*dx)/nc
    ah = (new_h-top-bottom-(nr-1)*dy)/nr
    if new_h > height_limit or min(aw,ah) <= 0:
        raise ValueError("Insufficient space within the requested dimensions")
    fig.set_figheight(new_h/fig.dpi, forward=False)
    fig.subplots_adjust(left=left/w, right=1-right/w, top=1-top/new_h,
                        bottom=bottom/new_h, wspace=dx/aw, hspace=dy/ah)


def fit_layout(fig, *, movable=None, legends=True, preserve=False, pad_pt=4,
               gap_pt=3, max_height_in=None):
    """Try a measured layout in place. Roll back any unresolved trial.

    Use ordinary plt.subplots with layout disabled. No export is performed.
    Default height limit is 1.6 times the current height. All distances are
    physical points. needs_review concerns detected geometry only.
    """
    named = _annotations(fig, movable)
    w,h = map(float, fig.get_size_inches())
    limit = 1.6*h if max_height_in is None else float(max_height_in)
    if not all(isfinite(v) and v >= 0 for v in (pad_pt,gap_pt,limit)) or limit < h:
        raise ValueError("Provide finite nonnegative gaps and a height limit >= current height")
    result = dict(status="skipped", changes=[], before=None, after=None,
                  warnings=[], needs_review=True)
    grid = None if preserve else _grid(fig)
    if grid is None or not hasattr(fig.canvas, "get_renderer"):
        result["warnings"].append("Preserved custom layout, layout engine or unsupported canvas")
        return result
    keys = [k for k in [*fig.legends, *(a.get_legend() for a in fig.axes)]
            if k is not None and k.get_visible()]
    unit = fig.dpi/72
    pad, gap = pad_pt*unit, gap_pt*unit
    def measure():
        return _measure(fig, keys, pad, gap)
    before, frames, boxes, bad = measure()
    result.update(before=before, after=before)
    if not before["issues"]:
        result.update(status="unchanged", needs_review=False)
        return result
    old = {k:getattr(fig.subplotpars,k) for k in ("left","right","bottom","top","wspace","hspace")}
    orig = {a:a.get_position() for a in named}
    saved = {}
    min_height = sum(ax.bbox.height for ax in fig.axes)/len(fig.axes)
    changes = []
    try:
        for _ in range(5):
            if named:
                _spread(named, boxes, gap, unit)
                after, frames, boxes, bad = measure()
            if legends:
                for k in bad:
                    if k not in saved:
                        b = k.get_window_extent()
                        upper = (b.y0+b.y1) >= sum((k.axes.bbox if k.axes else fig.bbox).intervaly)
                        saved[k] = (_Key(k), upper)
                for k,(state,upper) in saved.items():
                    target = k.axes.bbox if k.axes else fig.bbox
                    state.fit(fig, fig.canvas.get_renderer(), target.width-2*pad, upper)
                    if k.axes:
                        a = k.axes
                        edge = Bbox.union([a.bbox, *_texts(a, fig.canvas.get_renderer()).values()])
                        dy = edge.y1-target.y1+gap if upper else edge.y0-target.y0-gap
                        transform = a.transAxes
                    else:
                        _set_loc(k, "upper center" if upper else "lower center")
                        inset = pad - k.borderaxespad*k.get_texts()[0].get_size()*unit
                        dy = -inset if upper else inset
                        transform = fig.transFigure
                    shift = ScaledTranslation(0, dy/fig.dpi, fig.dpi_scale_trans)
                    k.set_bbox_to_anchor((.5, int(upper)), transform=transform+shift)
            after, frames, boxes, bad = measure()
            if not after["issues"]:
                break
            _adjust(fig, grid, frames, boxes, keys, pad, gap, limit*fig.dpi, min_height)
            after, frames, boxes, bad = measure()
            if not after["issues"]:
                break
        if after["issues"]:
            raise ValueError("Remaining conflicts: " + ", ".join(after["issues"][:4]))
        for k,(_,upper) in saved.items():
            changes.append(dict(legend=keys.index(k)+1, columns=int(_get_ncols(k)),
                                side="top" if upper else "bottom"))
        for a,pos in orig.items():
            if pos != a.get_position():
                changes.append(dict(series=named[a], panel=fig.axes.index(a.axes)+1,
                                    dy_pt=float(a.get_position()[1]-pos[1])))
        if any(getattr(fig.subplotpars,k) != v for k,v in old.items()):
            changes.append(dict(grid=True, height_in=after["size_in"][1]))
        result.update(status="adjusted", after=after, changes=changes, needs_review=False)
    except Exception as exc:
        for state,_ in saved.values():
            state.restore()
        for a,pos in orig.items():
            a.set_position(pos)
        fig.set_size_inches(w,h,forward=False)
        fig.subplots_adjust(**old)
        fig.canvas.draw()
        result.update(status="review", warnings=[str(exc)])
    return result


from collections import Counter
import math
import re
import xml.etree.ElementTree as ET


_UNITS = {"": 1, "px": 1, "pt": 96/72, "pc": 16, "in": 96, "cm": 96/2.54, "mm": 96/25.4}
_NUMBER = r"[+]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?"
_FONT = re.compile(rf"(?<!\S)({_NUMBER}[a-z%]+)(?:\s*/\s*\S+)?\s+(.+)", re.I)
_SHAPES = {"path", "line", "polyline", "polygon", "rect", "circle", "ellipse"}
_PROPS = ("font", "font-size", "font-family", "font-weight", "stroke", "stroke-width",
          "fill", "color", "visibility", "fill-opacity", "stroke-opacity")
_LOCAL = ("display", "opacity", "transform", "vector-effect", "width", "height")


def _px(value):
    m = re.fullmatch(rf"({_NUMBER})([a-z]*)", value.strip().lower())
    if m and m[2] in _UNITS:
        n = float(m[1]) * _UNITS[m[2]]
        if math.isfinite(n):
            return n


def _print_scale(root, target):
    """Return final width in inches and points per SVG user unit."""
    props = _style(root, {})
    w, h = (_px(props.get(k, "")) for k in ("width", "height"))
    width = float(target) if target is not None else (w / 96 if w else None)
    if width is not None and (width <= 0 or not math.isfinite(width)):
        raise ValueError("Expected a positive finite print width in inches")
    if "viewBox" not in root.attrib:
        return width, width * 72 / w if w and width else None
    _, _, bw, bh = map(float, root.get("viewBox").replace(",", " ").split())
    if not all(math.isfinite(n) and n > 0 for n in (bw, bh)):
        raise ValueError("Expected positive finite viewBox dimensions")
    if width is None:
        return None, None
    sx = width * 72 / bw
    if w and h:
        sy = width * 72 * h / w / bh
        aspect = root.get("preserveAspectRatio", "").split()
        if "none" in aspect and not math.isclose(sx, sy):
            return width, None
        sx = (max if "slice" in aspect else min)(sx, sy)
    return width, sx


def _scale(spec):
    """Rotations and translations preserve lengths. Skip distorted measurements."""
    factor = 1.
    for op in re.finditer(r"(\w+)\(([^()]*)\)", spec):
        name, args = op.groups()
        if name in ("translate", "rotate"):
            continue
        try:
            v = [float(s) for s in args.replace(",", " ").split()]
        except ValueError:
            return None
        if name == "scale" and len(v) in (1, 2) and abs(v[0]) == abs(v[-1]):
            factor *= abs(v[0])
        elif name == "matrix" and len(v) == 6:
            a, b, c, d = v[:4]
            if not (math.isclose(a*c+b*d, 0, abs_tol=1e-10)
                    and math.isclose(math.hypot(a, b), math.hypot(c, d))):
                return None
            factor *= math.hypot(a, b)
        else:
            return None
    if math.isfinite(factor) and not re.sub(r"\w+\([^()]*\)", "", spec).strip(" ,\n\t"):
        return factor


def _style(node, parent):
    props = {k: parent[k] for k in _PROPS if k in parent}
    pairs = [(k, node.get(k)) for k in _PROPS + _LOCAL if k in node.attrib]
    pairs += [s.split(":", 1) for s in node.get("style", "").split(";") if ":" in s]
    for key, value in pairs:
        key, value = key.strip().lower(), value.strip()
        if value == "inherit":
            continue
        if key == "font":
            m = _FONT.search(value)
            weight = re.search(r"\b(bold|[1-9]00)\b", value[:m.start()], re.I) if m else None
            props.update({"font-size": m[1] if m else "", "font-family": m[2] if m else "",
                          "font-weight": weight[1] if weight else "normal"})
        else:
            props[key] = value
    return props


def _invisible(value):
    return _px(value.removesuffix("%")) == 0


def inspect_print(path, target_width_in=None):
    """Estimate rendered text runs, shape strokes and paint declarations at print size."""
    root = ET.parse(path).getroot()
    if root.tag.split("}")[-1] != "svg":
        raise ValueError("Expected an SVG")
    width, unit = _print_scale(root, target_width_in)
    ids = {n.get("id"): n for n in root.iter() if n.get("id")}
    sizes, strokes, colors, weights = Counter(), Counter(), Counter(), Counter()
    families = set()
    hints = []
    outlined = False
    limits = {"Shape strokes include axes and decorations. Paint counts ignore clipping, "
              "blending and visible area. Fonts are declared first choices. "
              "Only presentation attributes and simple inline styles are read."}
    if unit is None:
        hints.append("Print scale is unresolved. Check the SVG dimensions and intended width.")
    if any(n.tag.split("}")[-1] == "style" for n in root.iter()):
        limits.add("Stylesheets may override these estimates. Check computed styles separately.")

    def measure(counter, value, scale):
        size = _px(value)
        if size is None or scale is None or not math.isfinite(size * scale):
            limits.add("Some sizes are unresolved. Minima cover measurable elements only.")
        elif size > 0:
            counter[round(size * scale, 5)] += 1

    def walk(node, parent, scale, refs=()):
        nonlocal outlined
        tag = node.tag.split("}")[-1]
        if tag in {"defs", "clipPath", "mask", "marker", "pattern", "metadata", "style"}:
            return
        if tag == "symbol" and not refs:
            return
        p = _style(node, parent)
        if p.get("display") == "none" or _invisible(p.get("opacity", "1")):
            return
        factor = _scale(p.get("transform", ""))
        if factor == 0:
            return
        if factor is None or (node is not root and tag in {"svg", "symbol"} and "viewBox" in node.attrib):
            limits.add("Unsupported transforms, unequal scales or nested viewports can hide size issues.")
            scale = None
        elif scale is not None:
            scale *= factor
        if tag == "use":
            ref = node.get("href", node.get("{http://www.w3.org/1999/xlink}href", ""))
            if ref.startswith("#") and ref[1:] in ids and ref not in refs:
                walk(ids[ref[1:]], p, scale, refs + (ref,))
            else:
                limits.add("External, unresolved or cyclic references were skipped.")
            return
        if (tag == "g" and re.fullmatch(r"text_\d+", node.get("id", ""))
                and node.find(".//{*}text") is None):
            outlined = True
        text = tag in {"text", "textPath", "tspan"} and any(
            (s or "").strip() for s in [node.text, *(c.tail for c in node)])
        if (text or tag in _SHAPES) and p.get("visibility") not in ("hidden", "collapse"):
            stroke = p.get("stroke", "none")
            fill = p.get("fill", "black") if tag != "line" else "none"
            sw = p.get("stroke-width", "1")
            if _px(sw) == 0:
                stroke = "none"
            painted = False
            for kind, paint in (("fill", fill.lower()), ("stroke", stroke.lower())):
                if paint in ("none", "transparent") or _invisible(p.get(kind + "-opacity", "1")):
                    continue
                painted = True
                ink = p.get("color", "black").lower() if paint == "currentcolor" else paint
                if ink.startswith("url("):
                    limits.add("Paint servers and external colors are unresolved.")
                else:
                    colors[ink] += 1
                if kind == "stroke" and not text:
                    if p.get("vector-effect") == "non-scaling-stroke":
                        limits.add("Non-scaling strokes require a manual check.")
                    else:
                        measure(strokes, sw, scale)
            if text and painted:
                measure(sizes, p.get("font-size", ""), scale)
                family = p.get("font-family", "").split(",")[0].strip(" '\"")
                if family:
                    families.add(family)
                weights[p.get("font-weight", "normal").lower()] += 1
        for child in node:
            walk(child, p, scale, refs)

    walk(root, {}, unit)
    runs = sum(weights.values())
    bold = sum(weights[k] for k in ("bold", "700", "800", "900"))
    if not runs:
        hints.append("No live text detected. Check outlined labels and embedded images manually.")
    elif outlined:
        hints.append("Check the size of outlined labels alongside live text.")
    if runs > sum(sizes.values()):
        hints.append("Some font sizes could not be measured. Check them at print size.")
    if len(families) > 2:
        hints.append("More than two primary font families appear. Check typographic consistency.")
    if runs and runs == bold:
        hints.append("All measured text uses bold weight. Check the hierarchy of labels.")
    elif runs>=12 and bold/runs>1/3:
        hints.append("More than a third of text runs are bold. Check emphasis at final size.")
    if len(sizes)>6:
        hints.append("More than six printed text sizes. Check near-duplicate roles and scaled subplots.")
    if sizes and min(sizes) < 7.5:
        hints.append("Some text falls below 7.5 pt. Inspect essential labels at print size.")
    if strokes and min(strokes) < 0.4:
        hints.append("Some strokes fall below 0.4 pt. Check fine lines in a printed proof.")

    def histogram(counts):
        return {str(k): counts[k] for k in sorted(counts)}

    return dict(width_in=width, min_font_pt=min(sizes, default=None),
                min_stroke_pt=min(strokes, default=None), font_families=sorted(families),
                font_sizes_pt=histogram(sizes), stroke_widths_pt=histogram(strokes),
                colors=dict(colors.most_common()), text_runs=runs, bold_runs=bold,
                bold_fraction=round(bold/runs,4) if runs else None,
                hints=hints, limitations=sorted(limits))
