"""Collision boxes in final print points. Labels may move, measured positions never do."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import floor, sqrt

import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.markers import MarkerStyle
from matplotlib.path import Path
from matplotlib.text import Text, Annotation
from matplotlib.transforms import Affine2D, Bbox


@dataclass
class Mark:
    key: str
    axis: int
    path: Path
    half_edge: float
    box: Bbox
    artist: object
    hollow: bool


def axes_tree(fig):
    def walk(ax):
        if ax.get_visible():
            yield ax
            for child in ax.child_axes:
                yield from walk(child)
    for ax in fig.axes:
        yield from walk(ax)


def _indices(line, n):
    every = line.get_markevery()
    if every is None:
        return range(n)
    if isinstance(every, int):
        return range(0, n, every)
    if isinstance(every, tuple) and all(isinstance(x, int) for x in every):
        return range(every[0], n, every[1])
    if isinstance(every, (list, slice, np.ndarray)):
        return np.arange(n)[every]
    # Float markevery uses display-distance sampling. Reuse Matplotlib's actual selection.
    from matplotlib.lines import _mark_every_path
    transformed = line.get_transform().transform_path(line.get_path())
    selected = _mark_every_path(every, transformed, Affine2D(), line.axes)
    points = set(map(tuple, selected.vertices))
    return [i for i, xy in enumerate(transformed.vertices) if tuple(xy) in points]


def _shapes(ax):
    for ci, coll in enumerate(ax.collections):
        if not isinstance(coll, PathCollection) or not coll.get_visible():
            continue
        if getattr(coll, "_pmf_halo", False) or getattr(coll, "_pmf_sample_cloud", False):
            continue
        paths, transforms = coll.get_paths(), coll.get_transforms()
        if not paths or not len(transforms):
            continue
        offsets = np.ma.filled(np.ma.asarray(coll.get_offsets(), dtype=float), np.nan)
        widths = coll.get_linewidths()
        face, edge = coll.get_facecolors(), coll.get_edgecolors()
        for i, center in enumerate(coll.get_offset_transform().transform(offsets)):
            stroke = widths[i % len(widths)] if len(widths) and len(edge) and edge[i % len(edge),3] else 0
            if not stroke and not (len(face) and face[i % len(face),3]):
                continue
            yield (f"scatter{ci}.{i}", coll, center, paths[i % len(paths)],
                   Affine2D(transforms[i % len(transforms)]), stroke)
    for li, line in enumerate(ax.lines):
        if not line.get_visible() or line.get_alpha() == 0 or line.get_marker() in (None, 'None', '', ' '):
            continue
        if line.get_markersize() <= 0 or getattr(line, '_pmf_halo', False):
            continue
        marker = MarkerStyle(line.get_marker(), fillstyle=line.get_fillstyle())
        xy = line.get_transform().transform(line.get_xydata())
        tr = marker.get_transform().scale(line.get_markersize() * ax.figure.dpi / 72)
        for i in _indices(line, len(xy)):
            yield f"line{li}.{i}", line, xy[i], marker.get_path(), tr, line.get_markeredgewidth()


def markers(fig, width):
    unit = 72 * width / fig.bbox.width
    ratio = width / fig.get_figwidth()
    for ai, ax in enumerate(axes_tree(fig)):
        for key, obj, (x,y), path, tr, lw in _shapes(ax):
            if not np.isfinite([x,y]).all():
                continue
            transform = tr + Affine2D().translate(x-fig.bbox.x0, y-fig.bbox.y1).scale(unit, -unit)
            p = transform.transform_path(path)
            half = float(lw or 0) * ratio / 2
            box = p.get_extents().padded(half)
            if obj.get_clip_on() and obj.get_clip_box() is not None:
                clip = obj.get_clip_box()
                crop = Bbox.from_extents((clip.x0-fig.bbox.x0)*unit,(fig.bbox.y1-clip.y1)*unit,
                                         (clip.x1-fig.bbox.x0)*unit,(fig.bbox.y1-clip.y0)*unit)
                box = Bbox.intersection(box, crop)
            if box is not None and box.width > 0 and box.height > 0:
                hollow = isinstance(obj,PathCollection) and len(obj.get_facecolors()) == 0
                yield Mark(f"ax{ai}.{key}", ai, p, half, box, obj, hollow)


def _touch(a, b):
    if not a.box.overlaps(b.box):
        return False
    # A hollow outer glyph can surround a second glyph at its own true coordinate.
    for outer,inner in ((a,b),(b,a)):
        if outer.hollow and not outer.path.intersects_path(inner.path,filled=False):
            # Check the entire inner bounding box, including the stroke, inside the rim.
            box = inner.box.padded(outer.half_edge + .30)
            if outer.path.contains_points(box.corners()).all():
                return False
    if a.path.intersects_path(b.path, filled=True):
        return True
    # Include painted rims. Matplotlib's radius expands a boundary by radius/2.
    radius = 2*(a.half_edge + b.half_edge)
    for outer, inner in ((a,b),(b,a)):
        if outer.path.contains_points(inner.path.interpolated(3).vertices, radius=radius).any():
            return True
    return False


def check_boxes(fig, width, texts, *, record=None):
    """Spatial hash for broad phase. Store all boxes, report one example per covered marker."""
    marks = list(markers(fig, width))
    cells = defaultdict(list)
    issues = []
    if record is not None:
        record.update(units="pt, top left", marks={m.key:m.box.extents.tolist() for m in marks},
                      texts={t["id"]:t["ink_box"] for t in texts})
    def grid(b):
        for x in range(floor(b.x0/12), floor(b.x1/12)+1):
            for y in range(floor(b.y0/12), floor(b.y1/12)+1):
                yield x, y
    def near(box):
        for i in sorted({i for key in grid(box) for i in cells.get(key, ())}):
            yield marks[i]
    for i,m in enumerate(marks):
        for other in near(m.box):
            if _touch(m,other):
                issues.append(dict(kind='marker_pileup', severity='error', axes_index=m.axis,
                                   objects=[other.key,m.key], center_pt=list(m.box.get_points().mean(axis=0)),
                                   message=f"{other.key} and {m.key} overlap. Keep values and separate labels or zoom."))
                break
        for key in grid(m.box):
            cells[key].append(i)
    for t in texts:
        b = Bbox.from_extents(*t['ink_box']).padded(.8)
        for m in near(b):
            if m.box.overlaps(b) and m.path.intersects_bbox(b.padded(m.half_edge), filled=True):
                issues.append(dict(kind='text_marker_overlap', severity='error', text=t['text'],
                                   objects=[t['id'],m.key], axes_index=m.axis,
                                   message=f"{t['text']} touches {m.key} within 0.8 pt. Move the label."))
                break
    return issues


def spread_row(present, offsets, focus, xscale, pitch, labels):
    """Keep V8 positions when clear. Fit actual symbol bounds only along a categorical row."""
    boxes = {}
    def occupied(y, x, bounds):
        return bounds.translated(x,y*pitch)
    ordered = sorted(present, key=lambda item: (item[0]['name'] != focus, abs(offsets[item[0]['name']])))
    for series, value in ordered:
        name = series['name']
        primary = name == focus
        marker = MarkerStyle(series.get('marker', 'o' if primary else 's'))
        bounds = marker.get_path().transformed(marker.get_transform().scale(sqrt(28 if primary else 16)))
        box = bounds.get_extents().padded((.55 if series.get('hollow',not primary) else .25)+.18)
        boxes[name] = (xscale*value, box)
    def clear(name, y, others):
        return all(not occupied(y, *boxes[name]).overlaps(occupied(v,*boxes[k])) for k,v in others.items())
    result = {}
    for name in boxes:
        if not clear(name, offsets[name], result):
            break
        result[name] = offsets[name]
    else:
        return
    # Few series per category. Bounded backtracking avoids trapping the last marker.
    used = {}
    attempts = 0
    def place(names):
        nonlocal attempts
        if not names:
            return True
        name, *rest = names
        options = np.arange(-int(.42*pitch*2), int((.36 if labels else .42)*pitch*2)+1) / (2*pitch)
        order = sorted(set(options.tolist()+[offsets[name]]), key=lambda y: abs(y-offsets[name]))
        for y in ([0.] if name == focus else order):
            attempts += 1
            if attempts > 3500:
                return False
            if clear(name, y, used):
                used[name] = y
                if place(rest):
                    return True
                del used[name]
        return False
    if place(list(boxes)):
        offsets.update(used)
        return
    # Dense rows: pack the categorical lane around its center, preserving order.
    names = sorted(boxes, key=offsets.get)
    total = sum(boxes[k][1].height for k in names)
    if total <= .86*pitch:
        bottom = -total / 2
        for k in names:
            bounds = boxes[k][1]
            offsets[k] = (bottom - bounds.y0) / pitch
            bottom += bounds.height


def resolve_labels(fig, width, *, max_moves=5):
    """Move only affected, unambiguous axis labels in display space. Recheck and roll back regressions."""
    from .hazards import scan_visual_hazards
    def scan():
        return scan_visual_hazards(fig,target_width_in=width)
    def signature(issues):
        return Counter((i['kind'],i.get('text'),tuple(i.get('objects',()))) for i in issues)
    issues = scan()
    moves = []
    allowed = {'text_marker_overlap','text_text_overlap','text_crowding','text_spine_crossing','leader_crosses_text'}
    unit = fig.bbox.width / (72 * width)
    for _ in range(max_moves):
        targets = {name for issue in issues if issue['kind'] in allowed
                   for name in issue.get('text','').split(' <> ')}
        if not targets:
            break
        artists = [a for ax in axes_tree(fig) for a in ax.texts if a.get_visible()]
        counts = Counter(a.get_text().strip().replace('\n',' / ') for a in artists)
        before = signature(issues)
        changed = False
        for a in reversed(artists):
            label = a.get_text().strip().replace('\n',' / ')
            if label not in targets or counts[label] != 1 or getattr(a,'_pmf_fixed',False):
                continue
            group = getattr(a,'_pmf_pair_group',None)
            bundle = [b for b in artists if b is a or (group and getattr(b,'_pmf_pair_group',None)==group)]
            if any(getattr(b,'_pmf_fixed',False) or b.get_rotation() or
                   (isinstance(b,Annotation) and b.anncoords!='offset points') for b in bundle):
                continue
            original = [b.get_position() for b in bundle]
            if not all(np.asarray(pos).dtype.kind in 'fiu' for pos in original):
                continue
            for radius in (1,2,4,6,8):
                for dx,dy in [(0,1),(0,-1),(1,0),(-1,0),(1,1),(-1,1),(1,-1),(-1,-1)]:
                    delta = np.array([dx,dy]) * radius / np.hypot(dx,dy)
                    try:
                        for b,pos in zip(bundle,original):
                            if isinstance(b, Annotation) and b.anncoords == 'offset points':
                                b.set_position((float(pos[0]) + float(delta[0]), float(pos[1]) + float(delta[1])))
                            else:
                                tr = b.get_transform()
                                b.set_position(tr.inverted().transform(tr.transform(pos)+delta*unit))
                        trial = scan()
                        if signature(trial) < before:
                            issues = trial
                            moves.append(dict(label=label, delta_pt=delta.tolist()))
                            changed = True
                            break
                    finally:
                        if not changed:
                            for b,pos in zip(bundle,original):
                                b.set_position(pos)
                if changed:
                    break
            if changed:
                break
        if not changed:
            fig.canvas.draw()
            break
    return moves



def outline_pairs(fig, width):
    """Opt-in for fixed-size categorical glyphs only. Neither raw nor screen positions change."""
    from .hazards import scan_visual_hazards
    def scan():
        return scan_visual_hazards(fig, target_width_in=width)
    def counts(items):
        return Counter((i['kind'], i.get('text'), tuple(i.get('objects',()))) for i in items)
    initial = scan()
    changes = []
    for problem in initial:
        if problem['kind'] != 'marker_pileup':
            continue
        lookup = {m.key:m for m in markers(fig,width)}
        a,b = [lookup[key] for key in problem['objects']]
        if a.axis != b.axis or not _touch(a,b):
            continue
        if any(not isinstance(m.artist,PathCollection) or len(m.artist.get_offsets())!=1
               or m.hollow or len(m.artist.get_sizes())!=1 or m.artist.get_array() is not None
               for m in (a,b)):
            continue
        if not np.isclose(a.artist.get_sizes()[0],b.artist.get_sizes()[0]):
            continue
        # Only circle/square-like convex outlines. Never reinterpret size or a highlight star.
        if any(len(m.artist.get_paths()[0].vertices) not in (5,26) for m in (a,b)):
            continue
        for outer in sorted((a,b),key=lambda m:len(m.artist.get_paths()[0].vertices)):
            obj = outer.artist
            size,face,edge,lw = (np.copy(x) for x in
                (obj.get_sizes(),obj.get_facecolors(),obj.get_edgecolors(),obj.get_linewidths()))
            accepted = False
            try:
                obj.set_facecolor('none')
                obj.set_edgecolor(face)
                obj.set_linewidths([max(1.,lw[0] if len(lw) else 0.)])
                for d in np.arange(sqrt(size[0])+1, min(12.,sqrt(size[0])*2.5)+.1,.5):
                    obj.set_sizes([d*d])
                    trial = scan()
                    if counts(trial) < counts(initial) and not any(
                            outer.key in p.get('objects',()) for p in trial):
                        changes.append(dict(pair=problem['objects'],outline=outer.key,
                                            original_area=float(size[0]),new_area=float(d*d)))
                        accepted = True
                        initial = trial
                        break
            finally:
                if not accepted:
                    obj.set_facecolor(face)
                    obj.set_edgecolor(edge)
                    obj.set_sizes(size)
                    obj.set_linewidths(lw)
                    fig.canvas.draw()
            if accepted:
                break
    return changes
