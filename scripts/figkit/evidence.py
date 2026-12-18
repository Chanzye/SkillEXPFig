"""Compare source CSV rows with measurements read from the final artists."""
from __future__ import annotations

import csv
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Callable

from .audit import selection_audit


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _index(records, key, fields):
    rows = {}
    for row in records:
        uid = row.get(key)
        if not isinstance(uid, str) or not uid.strip() or uid.strip() != uid or uid in rows:
            raise ValueError(f"Missing, noncanonical or duplicate ID: {uid!r}")
        rec = dict(row)
        if None in rec:
            raise ValueError(f"{uid}: extra columns")
        for name in fields:
            value = rec.get(name)
            try:
                if isinstance(value, bool):
                    raise ValueError()
                number = float(value)
                if not math.isfinite(number) or abs(number) >= 2**53:
                    raise ValueError()
            except (ValueError, TypeError, OverflowError) as exc:
                raise ValueError(f"{uid}.{name}: expected a finite, representable measurement") from exc
            rec[name] = number
        rows[uid] = rec
    if not rows:
        raise ValueError("Empty data")
    return rows


def _compare(path, key, fields, shown, observed, scope, claims):
    if not scope.strip() or not fields or key in fields or len(fields) != len(set(fields)):
        raise ValueError("Supply a scope, an ID column and distinct numeric columns")
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("Missing or duplicate column headers")
        source = _index(reader, key, fields)
    marks = _index(observed, key, fields)
    ids = list(source) if shown is None else list(shown)
    if len(set(ids)) != len(ids) or set(ids) != marks.keys() or not marks.keys() <= source.keys():
        raise ValueError(f"ID mismatch: missing={sorted(set(ids)-marks.keys())}, "
                         f"extra={sorted(marks.keys()-set(ids))}, unknown={sorted(marks.keys()-source.keys())}")
    for uid, row in marks.items():
        for col in fields:
            if source[uid][col] != row[col]:
                raise ValueError(f"{uid}.{col}: source={source[uid][col]}, plotted={row[col]}")
    audit = None
    if claims or marks.keys() != source.keys():
        audit = selection_audit(source, ids, scope=scope, claims=claims)
        if audit["needs_review"]:
            raise ValueError(f"Subset changes or cannot verify claims: {audit}")
    return dict(full_n=len(source), shown_n=len(marks), selection=audit)


@dataclass
class Evidence:
    csv_path: Path | str
    fields: tuple[str, ...]
    readback: Callable
    scope: str
    key: str = "id"
    shown: tuple[str, ...] | None = None
    claims: dict | None = None
    inputs: tuple[Path | str, ...] = ()

    def check(self, fig, directory):
        path = Path(self.csv_path).resolve()
        before = digest(path)
        inputs = {os.path.relpath(Path(p).resolve(), directory): digest(p) for p in self.inputs}
        if isinstance(self.fields, str) or isinstance(self.shown, str):
            raise ValueError("Provide sequences of fields and IDs")
        observed = list(self.readback(fig))
        report = _compare(path, self.key, self.fields, self.shown, observed, self.scope, self.claims)
        values = _index(observed, self.key, self.fields)
        if before != digest(path):
            raise ValueError("Source changed during data verification")
        return dict(report, source=os.path.relpath(path, directory), sha256=before, inputs=inputs,
                    scope=self.scope, key=self.key, fields=list(self.fields), shown=self.shown,
                    observed=[{self.key: uid, **{k: row[k] for k in self.fields}}
                              for uid, row in values.items()])


def frontier_rows(ax, x="x", y="y", key="id"):
    """Read actual XY values of draw_budget_frontier, including unlabelled observations."""
    from matplotlib.collections import PathCollection
    if not ax.get_visible():
        raise ValueError("Hidden axes")
    for obj in ax.collections:
        if not isinstance(obj, PathCollection) or getattr(obj, "_pmf_halo", False):
            continue
        uid = getattr(obj, "_pmf_id", None)
        if not obj.get_visible() or len(obj.get_offsets()) != 1 or obj.get_alpha() == 0:
            raise ValueError(f"{uid}: expected one visible point")
        if not any(obj.get_sizes() > 0) or not any(c[3] > 0 for colors in
                (obj.get_facecolors(), obj.get_edgecolors()) for c in colors):
            raise ValueError(f"{uid}: invisible point")
        xx, yy = map(float, obj.get_offsets()[0])
        if not (min(ax.get_xlim()) <= xx <= max(ax.get_xlim()) and
                min(ax.get_ylim()) <= yy <= max(ax.get_ylim())):
            raise ValueError(f"{uid}: clipped measurement")
        if obj.get_offset_transform() != ax.transData:
            raise ValueError(f"{uid}: shifted data transform")
        yield {key: uid, x: xx, y: yy}


def matrix_rows(axes, key="id", field="value"):
    """Long-form ID row|metric|series. The category offset is not a measurement."""
    for ax in axes.values():
        for point in frontier_rows(ax, field, "_lane", key):
            uid = point[key]
            if uid is None:
                raise ValueError("Missing matrix identity")
            obj = next(m for m in ax.collections if getattr(m, "_pmf_id", None) == uid)
            if abs(point.pop("_lane") - obj._pmf_lane) >= 0.5:
                raise ValueError(f"{uid}: moved into another category")
            yield point


def check_inputs(evidence, fig, directory):
    if evidence is None:
        return []
    items = [evidence] if isinstance(evidence, Evidence) else list(evidence)
    if not items:
        raise ValueError("Empty evidence list")
    fig.canvas.draw()
    return [item.check(fig, directory) for item in items]


def seal(stem, paths, records):
    report = dict(status="matched" if records else "unverified", datasets=records,
                  artifacts={p.name: digest(p) for p in paths})
    stem.with_suffix(".data.json").write_text(json.dumps(report, ensure_ascii=False,
        indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return report["status"]


def verify_files(svg, hashes):
    if svg.name not in hashes:
        raise ValueError("SVG missing from manifest")
    for name, expected in hashes.items():
        if Path(name).name != name or digest(svg.parent / name) != expected:
            raise ValueError(f"Artifact changed: {name}")
    for ext in (".pdf", ".png"):
        sibling = svg.with_suffix(ext)
        if sibling.exists() and sibling.name not in hashes:
            raise ValueError(f"Untracked sibling output: {sibling.name}")


def verify_data(svg):
    path = svg.with_suffix(".data.json")
    if not path.is_file():
        return "unverified"
    data = json.loads(path.read_text(encoding="utf-8"))
    verify_files(svg, data["artifacts"])
    if data["status"] == "unverified" and not data["datasets"]:
        return "unverified"
    if data["status"] != "matched" or not data["datasets"]:
        raise ValueError("Invalid evidence status")
    for rec in data["datasets"]:
        source = svg.parent / rec["source"]
        if digest(source) != rec["sha256"]:
            raise ValueError(f"Source changed: {source.name}")
        for name, expected in rec["inputs"].items():
            if digest(svg.parent / name) != expected:
                raise ValueError(f"Upstream source changed: {name}")
        audit = rec["selection"]
        claims = {name: dict(it["parameters"], kind=it["kind"])
                  for name, it in audit["claims"].items()} if audit else None
        replay = _compare(source, rec["key"], rec["fields"], rec["shown"], rec["observed"],
                          rec["scope"], claims)
        if json.loads(json.dumps(replay)) != {k:rec[k] for k in replay}:
            raise ValueError("Audit replay differs from export")
    return "matched"

