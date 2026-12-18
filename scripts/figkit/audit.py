"""Selection scope auditing, data hygiene, AABB geometry collision checks, and Matplotlib capture."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from itertools import groupby
import json
import math


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"expected a finite number, got {value!r}")
    return value


def _field(row, key, uid):
    try:
        return _num(row[key])
    except (KeyError, ValueError) as exc:
        raise ValueError(f"{uid}: missing or invalid {key}") from exc


def _ordered(rows, metric, direction):
    if direction not in ('min', 'max'):
        raise ValueError("direction must be min or max")
    groups = defaultdict(list)
    for uid, row in rows.items():
        groups[_field(row, metric, uid)].append(uid)
    for score in sorted(groups, reverse=direction == 'max'):
        yield score, sorted(groups[score])


def _best(rows, metric, direction):
    score, ids = next(_ordered(rows, metric, direction))
    return dict(value=score, ids=ids)


def _rank(rows, metric, direction, top=None):
    """Competition ranks (1,1,3). Keep the entire boundary tie."""
    if top is not None and (type(top) is not int or top < 1):
        raise ValueError("top must be a positive integer")
    out, rank = [], 1
    for score, ids in _ordered(rows, metric, direction):
        if top is not None and rank > top:
            break
        out.append(dict(rank=rank, value=score, ids=ids))
        rank += len(ids)
    return out


def _frontier(rows, metric, direction, cost):
    """Lower cost is better. Keep efficient vertices and exact score-tie events."""
    points = sorted((_field(row, cost, uid), uid) for uid, row in rows.items())
    frontier, ties, best = [], [], None
    for cap, group in groupby(points, key=lambda p: p[0]):
        win = _best({uid: rows[uid] for _, uid in group}, metric, direction)
        val = win['value']
        if best is None or (val > best if direction == 'max' else val < best):
            frontier.append(dict(budget=cap, **win))
            best = val
        elif val == best:
            # Same score at greater cost ties under a cap but is Pareto dominated.
            ties.append(dict(budget=cap, **win))
    return dict(vertices=frontier, additional_budget_ties=ties)


def _budget_changes(rows, cost, before, after):
    # Both envelopes are constant between observed costs. None means infeasible.
    events = [{p['budget']: p['value'] for p in s['vertices']} for s in (before, after)]
    old, new = None, None
    for budget in sorted({row[cost] for row in rows.values()}):
        old, new = events[0].get(budget, old), events[1].get(budget, new)
        if old != new:
            yield dict(budget=budget, full=old, selected=new)


def _share(rows, numerator, denominator):
    """Ratio of sums for additive disjoint parts, including explicit weights."""
    a, b = [], []
    for uid, row in rows.items():
        x, y = _field(row, numerator, uid), _field(row, denominator, uid)
        if not 0 <= x <= y:
            raise ValueError(f"{uid}: invalid part or total")
        a.append(x)
        b.append(y)
    def total(values):
        return sum(values) if all(isinstance(v, int) for v in values) else _num(math.fsum(values))
    num, den = total(a), total(b)
    if not den:
        raise ValueError("zero denominator")
    return dict(numerator=num, denominator=den, share=num / den)


def _intervals(rows, low, high, reference):
    """Classify supplied bounds. No pooling, interval estimation or hypothesis test."""
    out = {'above': [], 'below': [], 'includes': []}
    for uid, row in sorted(rows.items()):
        lo, hi = _field(row, low, uid), _field(row, high, uid)
        if lo > hi:
            raise ValueError(f"{uid}: reversed interval")
        side = 'above' if lo > _num(reference) else 'below' if hi < reference else 'includes'
        out[side].append(uid)
    return dict(reference=reference, denominator=len(rows), **out)


def _statistic(rows, method, compute=None):
    """Reuse the author's estimator/test with its predeclared settings."""
    if not callable(compute) or not isinstance(method, str) or not method.strip():
        raise ValueError("supply the original analysis function, method and required data")
    try:
        result = compute(rows)
    except Exception as exc:
        # One unavailable analysis must not conceal changes in other claims.
        raise ValueError(f"analysis unavailable ({type(exc).__name__}): {exc}") from exc
    if not isinstance(result, Mapping) or not {'estimate', 'n', 'decision'} <= result.keys():
        raise ValueError("return estimate, n and decision with the original uncertainty or test")
    _num(result['estimate'])
    decision = result['decision']
    if (_num(result['n']) <= 0 or
            not (isinstance(decision, bool) or (isinstance(decision, str) and decision.strip()))):
        raise ValueError("missing sample count or decision")
    if 'interval' in result:
        if not isinstance(result['interval'], (list, tuple)):
            raise ValueError("supply interval endpoints")
        low, high = result['interval']
        if _num(low) > _num(high):
            raise ValueError("reversed interval")
    if 'p' in result and not 0 <= _num(result['p']) <= 1:
        raise ValueError("invalid p value")
    if 'uncertainty' in result and _num(result['uncertainty']) < 0:
        raise ValueError("negative uncertainty")
    if 'test_statistic' in result:
        _num(result['test_statistic'])
    if not any(k in result for k in ('interval', 'p', 'uncertainty', 'test_statistic')):
        raise ValueError("missing uncertainty or original test result")
    return json.loads(json.dumps(dict(result), allow_nan=False))


_CHECKS = dict(best=_best, rank=_rank, frontier=_frontier, share=_share,
               intervals=_intervals, statistic=_statistic)


def selection_audit(rows, shown, *, scope, claims):
    """Return a JSON-ready comparison. Reject ambiguous IDs. Never impute missing fields.

    rows maps stable string IDs to records. shown is the iterable of unique
    contributor IDs. claims maps a short name to a kind and its arguments.
    """
    if not isinstance(rows, Mapping) or not rows or not isinstance(scope, str) or not scope.strip():
        raise ValueError("supply full data and scope")
    if any(not isinstance(k, str) or not k.strip() or not isinstance(v, Mapping) for k,v in rows.items()):
        raise ValueError("use unique nonempty string IDs and record mappings")
    if not isinstance(claims, Mapping) or not claims or isinstance(shown, (str, bytes)):
        raise ValueError("supply named claims and an iterable of selected IDs")
    ids = list(shown)
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= rows.keys():
        raise ValueError("empty, duplicate or unknown selected IDs")
    keep = set(ids)
    selected = {k: v for k,v in rows.items() if k in keep}
    results = {}
    for name, spec in claims.items():
        params = dict(spec)
        kind = params.pop('kind')
        if kind not in _CHECKS:
            raise ValueError(f"unknown claim kind: {kind}")
        item = results[name] = {'kind': kind, 'parameters': {k:v for k,v in params.items() if k != 'compute'}}
        try:
            for key, source in [('full', rows), ('selected', selected)]:
                item[key] = _CHECKS[kind](source, **params)
            a, b = item['full'], item['selected']
            if kind == 'frontier':
                item['budget_changes'] = list(_budget_changes(rows, params['cost'], a, b))
            if kind == 'rank':
                ra, rb = ({i:g['rank'] for g in d for i in g['ids']} for d in (a, b))
                item['rank_changes'] = {i:[ra.get(i), rb.get(i)] for i in sorted(ra.keys() | rb.keys())
                                        if ra.get(i) != rb.get(i)}
            if kind == 'statistic':
                item['decision_changed'] = a['decision'] != b['decision']
            item['status'] = 'unchanged' if a == b else 'changed'
        except (ArithmeticError, KeyError, TypeError, ValueError, StopIteration) as exc:
            item.update(status='unverified', reason=str(exc))
    statuses = {k:[n for n, r in results.items() if r['status'] == k] for k in ('changed','unverified')}
    return dict(scope=scope, full_n=len(rows), selected_n=len(ids), selected_ids=sorted(keep),
                omitted_ids=sorted(rows.keys()-keep), claims=results, **statuses,
                needs_review=any(statuses.values()))


import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

KINDS = {"text", "icon", "frame", "mark", "background"}
EPS = 1e-9


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be finite numeric data")
    return float(value)


def _vector(value, size, label):
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise ValueError(f"{label} must contain {size} coordinates")
    return [_number(v, label) for v in value]


def _box(value, label):
    result = _vector(value, 4, label)
    if result[2] <= result[0] or result[3] <= result[1]:
        raise ValueError(f"{label} must have positive width and height")
    return result


def _contains(outer, inner, tolerance=0.0):
    return (inner[0] >= outer[0] - tolerance and inner[1] >= outer[1] - tolerance
            and inner[2] <= outer[2] + tolerance and inner[3] <= outer[3] + tolerance)


def _overlap(a, b, tolerance=0.0):
    return (min(a[2], b[2]) - max(a[0], b[0]) > tolerance
            and min(a[3], b[3]) - max(a[1], b[1]) > tolerance)


def _expanded(box, padding):
    return [box[0] - padding, box[1] - padding, box[2] + padding, box[3] + padding]


def _point_in(p, box, tolerance=0.0):
    return (box[0] - tolerance <= p[0] <= box[2] + tolerance
            and box[1] - tolerance <= p[1] <= box[3] + tolerance)


def _bounds(points):
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def _segment_box(a, b, box):
    """Return the two clipped points, or None; diagonal AABBs are insufficient."""
    low, high = 0.0, 1.0
    delta = [b[i] - a[i] for i in (0, 1)]
    for axis in (0, 1):
        if abs(delta[axis]) <= EPS:
            if a[axis] < box[axis] - EPS or a[axis] > box[axis + 2] + EPS:
                return None
        else:
            left = (box[axis] - a[axis]) / delta[axis]
            right = (box[axis + 2] - a[axis]) / delta[axis]
            low, high = max(low, min(left, right)), min(high, max(left, right))
            if high < low - EPS:
                return None
    return [[a[i] + t * delta[i] for i in (0, 1)] for t in (low, high)]


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _segment_intersection(a, b, c, d):
    """Return ('point', points) or ('collinear', endpoints), including contact."""
    r, s, q = [b[i] - a[i] for i in (0, 1)], [d[i] - c[i] for i in (0, 1)], [c[i] - a[i] for i in (0, 1)]
    rr, ss = sum(v*v for v in r), sum(v*v for v in s)
    if rr <= EPS or ss <= EPS:
        return None
    den = _cross(r, s)
    if abs(den) > EPS:
        t, u = _cross(q, s) / den, _cross(q, r) / den
        if -EPS <= t <= 1 + EPS and -EPS <= u <= 1 + EPS:
            return "point", [[a[i] + t*r[i] for i in (0, 1)]]
        return None
    if abs(_cross(q, r)) > EPS:
        return None
    t0 = sum(q[i]*r[i] for i in (0, 1)) / rr
    t1 = t0 + sum(s[i]*r[i] for i in (0, 1)) / rr
    left, right = max(0.0, min(t0, t1)), min(1.0, max(t0, t1))
    if right < left - EPS:
        return None
    points = [[a[i] + t*r[i] for i in (0, 1)] for t in (left, right)]
    return ("collinear" if math.dist(*points) > EPS else "point"), points


def _point_polygon(point, polygon):
    inside = False
    x, y = point
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        if (a[1] > y) != (b[1] > y):
            intersection = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if x < intersection:
                inside = not inside
    return inside


def _polygon_box_contacts(polygon, box):
    corners = [[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]]
    contacts = [p for p in polygon if _point_in(p, box)]
    contacts.extend(p for p in corners if _point_polygon(p, polygon))
    for a, b in zip(polygon, polygon[1:] + polygon[:1]):
        for c, d in zip(corners, corners[1:] + corners[:1]):
            hit = _segment_intersection(a, b, c, d)
            if hit:
                contacts.extend(hit[1])
    return contacts


def _boundary_distance(point, box):
    x, y = point
    if _point_in(point, box):
        return min(x - box[0], box[2] - x, y - box[1], box[3] - y)
    return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))


def _validated(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a JSON object")
    canvas = _vector(manifest.get("canvas"), 2, "canvas")
    if min(canvas) <= 0:
        raise ValueError("canvas dimensions must be positive")
    objects, connectors, ids = [], [], set()
    for section in ("objects", "connectors", "allowances"):
        if not isinstance(manifest.get(section, []), list):
            raise ValueError(f"{section} must be an array")
    for kind, rows in (("object", manifest.get("objects", [])), ("connector", manifest.get("connectors", []))):
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"{kind} must be an object")
            name = row.get("id")
            if not isinstance(name, str) or not name.strip() or name in ids:
                raise ValueError(f"missing or duplicate object/connector id: {name!r}")
            ids.add(name)
            out = dict(row)
            if not isinstance(row.get("visible", True), bool):
                raise ValueError(f"{name}.visible must be boolean")
            if kind == "object":
                if row.get("kind") not in KINDS:
                    raise ValueError(f"{name} has an unknown kind")
                out["bbox"] = _box(row.get("bbox"), name + ".bbox")
                if "font_pt" in row:
                    out["font_pt"] = _number(row["font_pt"], name + ".font_pt")
                    if out["font_pt"] <= 0:
                        raise ValueError(f"{name}.font_pt must be positive")
                objects.append(out)
            else:
                if not isinstance(row.get("points"), list) or len(row["points"]) < 2:
                    raise ValueError(f"{name}.points needs at least two points")
                out["points"] = [_vector(p, 2, name + ".points") for p in row["points"]]
                out["stroke_pt"] = _number(row.get("stroke_pt", 0), name + ".stroke_pt")
                if out["stroke_pt"] < 0:
                    raise ValueError(f"{name}.stroke_pt must not be negative")
                if "arrowhead" in row:
                    if not isinstance(row["arrowhead"], list) or len(row["arrowhead"]) < 3:
                        raise ValueError(f"{name}.arrowhead needs a polygon with at least three vertices")
                    out["arrowhead"] = [_vector(p, 2, name + ".arrowhead") for p in row["arrowhead"]]
                    area = sum(_cross(a, b) for a, b in zip(out["arrowhead"], out["arrowhead"][1:] + out["arrowhead"][:1]))
                    if abs(area) <= EPS:
                        raise ValueError(f"{name}.arrowhead has no area")
                connectors.append(out)
    by_id = {o["id"]: o for o in objects}
    for obj in objects:
        name, visited = obj["id"], {obj["id"]}
        while by_id[name].get("parent") is not None:
            parent = by_id[name]["parent"]
            if not isinstance(parent, str) or parent not in by_id:
                raise ValueError(f"{name} refers to an unknown parent")
            if parent in visited:
                raise ValueError(f"parent cycle at {parent}")
            visited.add(parent)
            name = parent
    for connector in connectors:
        for end in ("source", "target"):
            endpoint = connector.get(end)
            if endpoint is not None and (not isinstance(endpoint, str) or endpoint not in by_id):
                raise ValueError(f"{connector['id']} has unknown {end} endpoint")
    allowances, pairs = [], set()
    for row in manifest.get("allowances", []):
        if not isinstance(row, dict):
            raise ValueError("each allowance must be an object")
        pair = row.get("ids")
        if (not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(p, str) and p in ids for p in pair)
                or pair[0] == pair[1]):
            raise ValueError("allowance requires two distinct existing ids")
        if not isinstance(row.get("reason"), str) or not row["reason"].strip():
            raise ValueError("allowance must have a nonempty reason")
        key = tuple(sorted(pair))
        if key in pairs:
            raise ValueError("duplicate pair-specific allowance")
        pairs.add(key)
        allowances.append({"ids": list(key), "reason": row["reason"].strip(), "matched_issue_ids": []})
    return canvas, objects, connectors, allowances


def audit_manifest(manifest: dict[str, Any], *, minimum_font_pt: float | None = None,
                   input_sha256: str | None = None, tolerance_pt: float = 0.05) -> dict[str, Any]:
    """Return geometric candidates, never a visual-review PASS.

    A 0.05 pt numerical/contact tolerance is a documented default, not a layout
    spacing rule. Object bboxes, roles, containment and connector ownership are
    declarations. Unspecified/nonrectangular endpoint contours remain unverified.
    """
    canvas, objects, connectors, allowances = _validated(manifest)
    tolerance = _number(tolerance_pt, "tolerance_pt")
    if tolerance < 0:
        raise ValueError("tolerance_pt must not be negative")
    if minimum_font_pt is not None:
        minimum_font_pt = _number(minimum_font_pt, "minimum_font_pt")
        if minimum_font_pt <= 0:
            raise ValueError("minimum_font_pt must be positive")
    by_id = {o["id"]: o for o in objects}
    active = [o for o in objects if o.get("visible", True) and o["kind"] != "background"]
    routes = [c for c in connectors if c.get("visible", True)]
    safe = [0, 0, *canvas]
    issues, contacts, seen = [], [], set()
    allow_map = {tuple(row["ids"]): row for row in allowances}

    def ancestor(outer, inner):
        parent = by_id[inner].get("parent")
        while parent:
            if parent == outer:
                return True
            parent = by_id[parent].get("parent")
        return False

    def issue(code, ids, detail, *, severity="candidate", **extra):
        key = (code, tuple(sorted(ids)), extra.get("endpoint"))
        if key in seen:
            return
        seen.add(key)
        row = {"id": f"geometry-{len(issues)+1:04d}", "code": code, "ids": list(ids),
               "severity": severity, "detail": detail, **extra}
        allowance = allow_map.get(tuple(sorted(ids))) if len(ids) == 2 else None
        row["disposition"] = "allowed" if allowance else "review"
        if allowance:
            row["allowance_reason"] = allowance["reason"]
            allowance["matched_issue_ids"].append(row["id"])
        issues.append(row)

    if not active and not routes:
        issue("no_visible_geometry", [], "No visible non-background geometry was supplied.", severity="warning")
    for obj in active:
        name, box = obj["id"], obj["bbox"]
        if not _contains(safe, box, tolerance):
            issue("outside_canvas", [name], "Object bounds exceed the final printed canvas.", bbox=box)
        parent = obj.get("parent")
        if parent and not _contains(by_id[parent]["bbox"], box, tolerance):
            issue("container_overflow", [name, parent], "Child bounds cross the declared parent boundary.", bbox=box)
        if obj["kind"] == "text" and minimum_font_pt is not None:
            if "font_pt" not in obj:
                issue("font_size_unavailable", [name], "Text has no declared final printed font size.", severity="warning")
            elif obj["font_pt"] + tolerance < minimum_font_pt:
                issue("font_below_minimum", [name], "Declared final printed font size is below the requested minimum.", font_pt=obj["font_pt"], minimum_font_pt=minimum_font_pt)
    for index, left in enumerate(active):
        for right in active[index+1:]:
            a, b = left["id"], right["id"]
            if not _overlap(left["bbox"], right["bbox"], tolerance):
                continue
            outer, inner = ((left, right) if ancestor(a, b) else (right, left) if ancestor(b, a) else (None, None))
            if outer:
                if _contains(outer["bbox"], inner["bbox"], tolerance):
                    continue
                issue("container_overflow", [inner["id"], outer["id"]], "Descendant bounds cross a declared ancestor boundary.", bbox=inner["bbox"])
                continue
            kinds = {left["kind"], right["kind"]}
            # Statistical data marks may intentionally overlap; inspect their
            # visibility/occlusion rather than declaring every mark pair faulty.
            if kinds == {"mark"}:
                continue
            code = "text_text_collision" if kinds == {"text"} else "text_object_collision" if "text" in kinds else "object_overlap"
            issue(code, [a, b], "Unrelated declared object bounds overlap; inspect actual visible contours/ink.", bboxes=[left["bbox"], right["bbox"]])

    for connector in routes:
        cid, points = connector["id"], connector["points"]
        stroke = connector["stroke_pt"] / 2
        contact_tolerance = tolerance + stroke
        head = connector.get("arrowhead", [])
        if head and min(math.dist(p, points[-1]) for p in head) > tolerance:
            issue("arrowhead_tip_unverified", [cid], "No arrowhead vertex matches the declared target endpoint; attachment may refer only to the shaft.", severity="warning")
        route_bounds = _expanded(_bounds(points + head), stroke)
        if not _contains(safe, route_bounds, tolerance):
            issue("connector_outside_canvas", [cid], "Connector stroke or arrowhead exceeds the printed canvas.", bbox=route_bounds)
        if sum(math.dist(a, b) for a, b in zip(points, points[1:])) <= tolerance:
            issue("degenerate_connector", [cid], "Connector has no measurable route length.", severity="warning")
        for field, point in (("source", points[0]), ("target", points[-1])):
            owner = connector.get(field)
            if owner is None:
                issue("endpoint_ownership_missing", [cid], "Endpoint ownership is missing; attachment cannot be checked.", severity="warning", endpoint=field)
                contacts.append({"connector": cid, "endpoint": field, "status": "unverified", "reason": "no declared owner"})
                continue
            endpoint = by_id[owner]
            if not endpoint.get("visible", True) or endpoint["kind"] == "background":
                issue("endpoint_not_visible", [cid, owner], "Endpoint refers to a hidden object or background.", severity="warning", endpoint=field)
                contacts.append({"connector": cid, "endpoint": field, "object": owner, "status": "unverified", "reason": "no visible endpoint"})
                continue
            distance = _boundary_distance(point, endpoint["bbox"])
            contacts.append({"connector": cid, "endpoint": field, "object": owner, "point": point,
                             "distance_pt": distance, "within_tolerance": distance <= contact_tolerance,
                             "status": "bbox_contact_candidate" if distance <= contact_tolerance else "bbox_gap",
                             "measurement": "declared bbox boundary; actual visible contour not verified"})
            if distance > contact_tolerance:
                issue("connector_endpoint_gap", [cid, owner], "Endpoint does not meet the declared object boundary.", severity="warning", endpoint=field, distance_pt=distance)
        for obj in active:
            oid, box = obj["id"], obj["bbox"]
            # A route inside the explicitly shared ancestor container is not
            # crossing its frame. Partial containment cannot earn this exception.
            endpoints = [connector.get("source"), connector.get("target")]
            if (obj["kind"] == "frame" and all(e and ancestor(oid, e) for e in endpoints)
                    and _contains(box, route_bounds, tolerance)):
                continue
            collision = False
            expanded = _expanded(box, stroke)
            for seg_index, (a, b) in enumerate(zip(points, points[1:])):
                clipped = _segment_box(a, b, expanded)
                if clipped is None:
                    continue
                allowed_contact = False
                for field, endpoint, expected_index in (("source", points[0], 0), ("target", points[-1], len(points)-2)):
                    if (connector.get(field) == oid and seg_index == expected_index
                            and _boundary_distance(endpoint, box) <= contact_tolerance
                            and all(math.dist(p, endpoint) <= contact_tolerance + EPS for p in clipped)):
                        allowed_contact = True
                if not allowed_contact:
                    collision = True
                    break
            if collision:
                issue("connector_object_collision", [cid, oid], "Connector stroke intersects an object away from a permitted endpoint contact.", obstacle_kind=obj["kind"], bbox=box)
            if head:
                hit = _polygon_box_contacts(head, box)
                allowed_tip = (connector.get("target") == oid and _boundary_distance(points[-1], box) <= tolerance
                               and all(math.dist(p, points[-1]) <= tolerance + EPS for p in hit))
                if hit and not allowed_tip:
                    issue("arrowhead_object_collision", [cid, oid], "Arrowhead polygon intersects an object away from its permitted target tip.", obstacle_kind=obj["kind"], bbox=box)
    for index, left in enumerate(routes):
        for right in routes[index+1:]:
            for a, b in zip(left["points"], left["points"][1:]):
                for c, d in zip(right["points"], right["points"][1:]):
                    hit = _segment_intersection(a, b, c, d)
                    if hit:
                        code = "connector_collinear_overlap" if hit[0] == "collinear" else "connector_crossing_or_contact"
                        issue(code, [left["id"], right["id"]], "Connector centerlines meet; inspect whether a visible junction is intended.", severity="warning", points=hit[1])
    candidates = [r for r in issues if r["disposition"] == "review" and r["severity"] == "candidate"]
    warnings = [r for r in issues if r["disposition"] == "review" and r["severity"] == "warning"]
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
    return {
        "schema_version": 1, "status": "candidates_found" if candidates else "no_candidates_detected",
        "input_sha256": input_sha256 or hashlib.sha256(canonical).hexdigest(),
        "input_hash_basis": "supplied_exact_bytes" if input_sha256 else "canonical_json",
        "canvas": canvas, "units": "final_printed_pt_top_left", "tolerance_pt": tolerance,
        "minimum_font_pt": minimum_font_pt, "geometry_source": manifest.get("geometry_source", "caller-declared"),
        "issues": issues, "candidates": candidates, "warnings": warnings, "allowances": allowances,
        "endpoint_contacts": contacts, "visual_review": "pending",
        "coverage": {"declared_objects": len(objects), "checked_visible_objects": len(active),
                     "ignored_backgrounds": sum(o["kind"] == "background" and o.get("visible", True) for o in objects),
                     "checked_connectors": len(routes), "connector_segments": sum(len(c["points"])-1 for c in routes),
                     "caller_coverage": manifest.get("coverage"), "visible_contour_attachment_verified": False},
        "limits": ["Object roles, ownership, visibility, boxes and polylines are caller declarations.",
                   "Bounds can overestimate glyph/icon ink; candidates need actual rendered inspection.",
                   "Endpoint contact uses declared bounding boxes, not arbitrary visible contours.",
                   "Mark-mark overlap is not automatically classified as a fault; inspect occlusion.",
                   "Empty candidates do not prove complete extraction, visual readability or semantic correctness."],
    }


def find_label_position(bbox, obstacles, canvas, candidate_offsets):
    """Suggest the first feasible supplied offset; never mutate artists or data.

    Obstacles are boxes or object dictionaries with bbox/visible/kind. This is a
    bounding-box feasibility helper, not an optical optimization or route search.
    """
    box = _box(bbox, "label bbox")
    size = _vector(canvas, 2, "canvas")
    if min(size) <= 0:
        raise ValueError("canvas dimensions must be positive")
    boxes = []
    for obstacle in obstacles:
        if isinstance(obstacle, dict):
            if not obstacle.get("visible", True) or obstacle.get("kind") == "background":
                continue
            obstacle = obstacle.get("bbox")
        boxes.append(_box(obstacle, "obstacle bbox"))
    tried = 0
    for offset in candidate_offsets:
        dx, dy = _vector(offset, 2, "candidate offset")
        proposed = [box[0]+dx, box[1]+dy, box[2]+dx, box[3]+dy]
        tried += 1
        if _contains([0, 0, *size], proposed) and not any(_overlap(proposed, b) for b in boxes):
            return {"feasible": True, "offset": [dx, dy], "suggested_bbox": proposed, "candidates_checked": tried,
                    "source_changed": False, "scope": "declared bounding-box feasibility only"}
    return {"feasible": False, "offset": None, "suggested_bbox": None, "candidates_checked": tried,
            "source_changed": False, "scope": "no supplied candidate is feasible"}


import hashlib
import json
import math
from pathlib import Path


def capture_matplotlib(fig, *, target_width_in=None, objects=(), connectors=(),
                       allowances=(), maximum_marks=2000):
    import numpy as np
    from matplotlib.collections import PathCollection
    from matplotlib.container import BarContainer
    from matplotlib.text import Text
    from matplotlib.transforms import Affine2D

    width = float(target_width_in or fig.get_figwidth())
    if not math.isfinite(width) or width <= 0 or maximum_marks < 1:
        raise ValueError('Positive finite print width and positive maximum_marks required')
    original_canvas = fig.canvas
    if hasattr(original_canvas, 'get_renderer'):
        original_canvas.draw()
        renderer = original_canvas.get_renderer()
    else:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        try:
            temporary_canvas = FigureCanvasAgg(fig)
            temporary_canvas.draw()
            renderer = temporary_canvas.get_renderer()
        finally:
            fig.set_canvas(original_canvas)
    box = fig.bbox
    scale = width * 72.0 / box.width
    font_scale = width / fig.get_figwidth()
    registry = {id(row['artist']): row for row in objects}
    if len(registry) != len(objects):
        raise ValueError('An artist may only be registered once')
    rows, routes, skipped = [], [], []
    used_artists = set()
    mark_count = 0
    truncated = False
    excluded_text = set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            ticks = list(axis.get_major_ticks()) + list(axis.get_minor_ticks())
            low, high = sorted(axis.get_view_interval())
            hidden = not (ax.get_visible() and ax.axison and axis.get_visible())
            if hidden:
                excluded_text.update(id(t) for t in axis.findobj(match=Text))
            for tick in ticks:
                if hidden or tick.get_loc() < low or tick.get_loc() > high:
                    excluded_text.update([id(tick.label1), id(tick.label2)])

    def point(p):
        return [(float(p[0]) - box.x0) * scale, (box.y1 - float(p[1])) * scale]

    def rect(b):
        return [(b.x0-box.x0)*scale, (box.y1-b.y1)*scale,
                (b.x1-box.x0)*scale, (box.y1-b.y0)*scale]

    def put(artist, default_id, kind, bounds, extra=None):
        if not artist.get_visible() or artist.get_alpha() == 0:
            return
        if not np.isfinite(bounds.extents).all() or bounds.width <= 0 or bounds.height <= 0:
            skipped.append({'artist': default_id, 'reason': 'empty or invalid rendered bounds'})
            return
        meta = registry.get(id(artist), {})
        row = dict(extra or {})
        row.update({k: v for k, v in meta.items() if k != 'artist'})
        row.update(id=meta.get('id', default_id), kind=meta.get('kind', kind), bbox=rect(bounds))
        rows.append(row)
        used_artists.add(id(artist))

    for i, text in enumerate(fig.findobj(match=Text)):
        if id(text) in excluded_text or not text.get_visible() or not text.get_text().strip():
            continue
        # get_window_extent alone includes an Annotation's arrow, where present.
        # get_tightbbox/Text.get_window_extent separates the actual text footprint.
        bounds = Text.get_window_extent(text, renderer)
        put(text, f'text_{i}', 'text', bounds,
            {'text': text.get_text(), 'font_pt': text.get_fontsize() * font_scale})

    for ai, ax in enumerate(fig.axes):
        if not ax.get_visible():
            continue
        for ci, col in enumerate(ax.collections):
            if not col.get_visible() or col.get_alpha() == 0:
                continue
            if id(col) in registry:
                put(col, f'collection_{ai}_{ci}', 'icon', col.get_window_extent(renderer))
                continue
            if not isinstance(col, PathCollection):
                skipped.append({'artist': f'collection_{ai}_{ci}', 'reason': 'non-point collection; inspect lines/bands visually'})
                continue
            if not col.get_transform().is_affine or not np.allclose(col.get_transform().get_matrix(), np.eye(3)):
                skipped.append({'artist': f'collection_{ai}_{ci}', 'reason': 'nonstandard marker transform'})
                continue
            offsets = np.ma.asarray(col.get_offsets())
            visible = ~np.ma.getmaskarray(offsets).any(axis=1)
            offsets = col.get_offset_transform().transform(offsets.filled(np.nan))
            paths, transforms = col.get_paths(), col.get_transforms()
            if not paths or not len(transforms):
                skipped.append({'artist': f'collection_{ai}_{ci}', 'reason': 'marker path/size unavailable'})
                continue
            for pi, (xy, ok) in enumerate(zip(offsets, visible)):
                if not ok or not np.isfinite(xy).all():
                    continue
                if mark_count >= maximum_marks:
                    truncated = True
                    break
                path = paths[pi % len(paths)]
                trans = Affine2D(transforms[pi % len(transforms)]).translate(*xy)
                b = path.get_extents(trans)
                linewidths = col.get_linewidths()
                stroke_px = (float(linewidths[pi % len(linewidths)]) * fig.dpi / 72) if len(linewidths) else 0
                b = b.padded(stroke_px/2)
                if col.get_clip_on():
                    if b.x1 < ax.bbox.x0 or b.x0 > ax.bbox.x1 or b.y1 < ax.bbox.y0 or b.y0 > ax.bbox.y1:
                        continue
                    if b.x0 < ax.bbox.x0 or b.x1 > ax.bbox.x1 or b.y0 < ax.bbox.y0 or b.y1 > ax.bbox.y1:
                        skipped.append({'artist': f'mark_{ai}_{ci}_{pi}', 'reason': 'partially clipped marker; full bounds retained conservatively'})
                put(col, f'mark_{ai}_{ci}_{pi}', 'mark', b)
                mark_count += 1
        for bi, container in enumerate(ax.containers):
            if not isinstance(container, BarContainer):
                continue
            for pi, patch in enumerate(container.patches):
                if id(patch) in used_artists:
                    continue
                if mark_count >= maximum_marks:
                    truncated = True
                    break
                put(patch, f'bar_{ai}_{bi}_{pi}', 'mark', patch.get_window_extent(renderer))
                mark_count += 1

    for i, row in enumerate(objects):
        artist = row['artist']
        if id(artist) not in used_artists:
            put(artist, f'object_{i}', row.get('kind', 'icon'), artist.get_window_extent(renderer))

    for i, row in enumerate(connectors):
        route = {k: v for k, v in row.items() if k not in {'artist', 'head_artist'}}
        line = row['artist']
        if not line.get_visible():
            continue
        if not hasattr(line, 'get_xydata'):
            raise ValueError('Register a rendered Line2D polyline; arbitrary curved arrows require a separate final-geometry manifest')
        xy = line.get_transform().transform(line.get_xydata())
        route.update(id=row.get('id', f'connector_{i}'), points=[point(p) for p in xy],
                     stroke_pt=line.get_linewidth() * font_scale)
        if row.get('head_artist') is not None:
            head = row['head_artist']
            polygon = head.get_path().transformed(head.get_transform()).vertices
            route['arrowhead'] = [point(p) for p in polygon]
        routes.append(route)

    return {'canvas': [width*72, box.height*scale], 'objects': rows,
            'connectors': routes, 'allowances': list(allowances),
            'geometry_source': 'Matplotlib post-draw renderer extents, scaled to final printed points',
            'renderer': type(renderer).__name__,
            'capture_coverage': {'text': 'renderer bounding boxes', 'point_and_bar_marks': mark_count,
                'diagram_objects': len(objects), 'connectors': len(routes), 'truncated_marks': truncated,
                'skipped': skipped, 'limits': [
                    'Bounds are conservative; glyph outlines and transparent icon contours are not resolved.',
                    'Grid/data curves, unregistered patches/icons, legends handles, raster alpha and arrow routing are not automatically inferred.',
                    'SVG/PDF/PPTX exports may differ from the canvas; inspect final files and their endpoints.']}}


def audit_matplotlib(fig, out_stem, *, target_width_in=None, objects=(), connectors=(),
                     allowances=(), artifacts=(), minimum_font_pt=None):
    from .hazards import scan_visual_hazards
    manifest = capture_matplotlib(fig, target_width_in=target_width_in, objects=objects,
                                  connectors=connectors, allowances=allowances)
    stem = Path(out_stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    scene_path = stem.parent / (stem.name + '.geometry.json')
    scene_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n')
    report = audit_manifest(manifest, minimum_font_pt=minimum_font_pt,
                            input_sha256=hashlib.sha256(scene_path.read_bytes()).hexdigest())
    boxes = {}
    hazards = scan_visual_hazards(fig, target_width_in=target_width_in, boxes=boxes)
    report['collision_boxes'] = boxes
    report['visual_hazards'] = hazards
    report['visual_hazard_count'] = len(hazards)
    report['capture_coverage'] = manifest['capture_coverage']
    report['artifacts'] = [{'path': str(Path(p).resolve()),
                            'sha256': hashlib.sha256(Path(p).read_bytes()).hexdigest()}
                           for p in artifacts]
    report_path = stem.parent / (stem.name + '.geometry_report.json')
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    return {'manifest_path': str(scene_path), 'report_path': str(report_path),
            'candidate_count': len(report['candidates']),
            'visual_hazard_count': len(hazards),
            'visual_hazards': hazards,
            'visual_review': 'pending',
            'coverage': manifest['capture_coverage']}



def aggregate_ratio(numerators, denominators) -> float:
    """Compute corpus-level ratio sum(Y)/sum(X) instead of mean(Y_i/X_i); rejects NaNs."""
    import numpy as np
    num_arr = np.asarray(list(numerators), dtype=float)
    den_arr = np.asarray(list(denominators), dtype=float)
    if num_arr.ndim != 1 or not num_arr.size or num_arr.shape != den_arr.shape:
        raise ValueError("Expected nonempty paired vectors of identical length")
    if not np.isfinite(num_arr).all() or not np.isfinite(den_arr).all():
        raise ValueError("NaN or infinity detected in aggregate_ratio; never silently zero-fill missing runs.")
    den_sum = float(np.sum(den_arr))
    if not np.isfinite(den_sum) or np.any(den_arr <= 0):
        raise ValueError("Each denominator and its sum must be positive and finite")
    if not np.isfinite(np.sum(num_arr) / den_sum):
        raise ValueError(f"Nonfinite aggregate ratio")
    return float(np.sum(num_arr) / den_sum)


def audit_records(records, group_col: str, metric_cols, expected_n: int | None = None) -> dict:
    """Pre-plot statistical hygiene audit over raw row dicts (counts, NaNs, zeros)."""
    import numpy as np
    groups: dict[str, list] = {}
    for row in records:
        groups.setdefault(str(row[group_col]), []).append(row)
    report: dict = {"groups": {}, "issues": []}
    if not groups:
        report["issues"].append("Empty dataset")
    for gname, rows_g in groups.items():
        g_info: dict = {"n": len(rows_g), "metrics": {}}
        if expected_n is not None and len(rows_g) != expected_n:
            report["issues"].append(f"Group '{gname}' has n={len(rows_g)}, expected {expected_n}.")
        for col in metric_cols:
            vals = [r.get(col) for r in rows_g]
            clean = []
            for v in vals:
                try:
                    if not isinstance(v, bool) and math.isfinite(float(v)):
                        clean.append(float(v))
                except (ValueError, TypeError, OverflowError):
                    pass
            missing = len(vals) - len(clean)
            zeros = sum(1 for v in clean if v == 0.0)
            if missing > 0:
                report["issues"].append(f"Group '{gname}' metric '{col}' has {missing} missing/NaN or invalid entries.")
            g_info["metrics"][col] = {
                "valid_n": len(clean), "missing": missing, "zeros": zeros,
                "mean": float(np.mean(clean)) if clean else None,
            }
        report["groups"][gname] = g_info
    return report


def observed_pareto_front(points, minimize_x: bool = True, maximize_y: bool = True) -> list[tuple[float, float]]:
    """Return distinct observed non-dominated (x, y) pairs with strict tie handling."""
    coords = list(dict.fromkeys((float(p["x"]), float(p["y"])) for p in points))
    if any(not (math.isfinite(x) and math.isfinite(y)) for x, y in coords):
        raise ValueError("Pareto coordinates must be finite; audit missing values first.")
    oriented = [(x if minimize_x else -x, -y if maximize_y else y) for x, y in coords]
    keep = []
    for i, (x, y) in enumerate(oriented):
        if not any(j != i and u <= x and v <= y and (u < x or v < y) for j, (u, v) in enumerate(oriented)):
            keep.append(coords[i])
    return sorted(keep, key=lambda xy: xy[0], reverse=not minimize_x)
