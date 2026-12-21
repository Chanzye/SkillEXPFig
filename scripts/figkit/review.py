"""Unified portfolio verification, HTML proof galleries, stage comparison sheets, and visual review binding."""
from __future__ import annotations

import base64
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from html import escape
import json
import math
import os
from pathlib import Path
import re
import struct
import tempfile
from typing import Sequence
import xml.etree.ElementTree as ET

from .captions import verify_captions
from .export import verify_rendered_figure
from .geometry import check_aspect_ratio
from .layout import inspect_print
from .palette import verify_palette
from .registry import check_choices

ET.register_namespace("", "http://www.w3.org/2000/svg")
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

VALUE = re.compile(r"[+−–\-]?(?:\d[\d,]*\.?\d*|\.\d+)(?:[Ee][+−\-]?\d+)?"
                   r"(?:\s*(?:[%‰°×]|[kKMGμmun]?s|[kKMG]|[kKMG]?bits?|[kKMG]?B))?")
AXIS = re.compile(r"(?:^|[\s_.-])(?:[xy]?(?:axis|tick)s?)(?:$|[\s_.-]|\d)", re.I)


def reading(label: str) -> bool:
    return bool(re.search(r"\d", label)) and not re.sub(r"[\s,;·±/<>≤≥≈=~()\[\]:–—]+", "", VALUE.sub("", label))


def _origin(node, transforms):
    try:
        x, y = (float(node.get(k, "0").removesuffix("px")) for k in ("x", "y"))
        if not (transforms or "x" in node.attrib or "y" in node.attrib) or any(node.get(k) for k in ("dx", "dy")):
            return None
        for spec in reversed(transforms):
            ops = list(re.finditer(r"([a-zA-Z]+)\(([^()]*)\)", spec))
            if re.sub(r"[a-zA-Z]+\([^()]*\)", "", spec).strip(" ,\n\t"):
                return None
            for op in reversed(ops):
                name, args = op.groups()
                v = [float(n) for n in args.replace(",", " ").split()]
                if name == "translate" and len(v) in (1, 2):
                    x, y = x + v[0], y + (v[1] if len(v) == 2 else 0)
                elif name == "scale" and len(v) in (1, 2):
                    x, y = x * v[0], y * v[-1]
                elif name == "rotate" and len(v) in (1, 3):
                    a, cx, cy = (v + [0, 0])[:3]
                    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                    x, y = cx + c * (x - cx) - s * (y - cy), cy + s * (x - cx) + c * (y - cy)
                elif name == "matrix" and len(v) == 6:
                    a, b, c, d, e, f = v
                    x, y = a * x + c * y + e, b * x + d * y + f
                else:
                    return None
        if math.isfinite(x) and math.isfinite(y):
            return x, y
    except (ValueError, OverflowError):
        return None


def _labels(node, transforms=(), axis=False):
    tag = str(node.tag).split("}")[-1]
    if tag in ("defs", "clipPath", "mask", "metadata", "symbol", "pattern"):
        return
    markers = " ".join(node.get(k, "") for k in ("id", "class", "data-role"))
    axis = axis or bool(AXIS.search(markers))
    if node.get("transform"):
        transforms += (node.get("transform"),)
    if tag == "text":
        yield node, "".join(node.itertext()).strip(), axis, _origin(node, transforms)
        return
    if tag == "g" and re.fullmatch(r"text_\d+", node.get("id", "")):
        comment = next((c for c in node if c.tag is ET.Comment), None)
        glyphs = next((c for c in node if str(c.tag).split("}")[-1] == "g"), None)
        if comment is not None and glyphs is not None and node.find(".//{*}text") is None:
            t = transforms + (glyphs.get("transform", ""),)
            yield node, (comment.text or "").strip(), axis, _origin(glyphs, t)
            return
    for child in node:
        yield from _labels(child, transforms, axis)


def _clusters(values, tolerance):
    group, start = {}, -math.inf
    for v in sorted(set(values)):
        if v - start > tolerance:
            start = v
        group[v] = start
    return group


def _alignment(points, svg):
    box = svg.get("viewBox", "").replace(",", " ").split()
    w, h = map(float, box[-2:]) if len(box) == 4 else (400.0, 400.0)
    xs = _clusters((x for x, _ in points), w / 400.0)
    ys = _clusters((y for _, y in points), h / 400.0)
    rows = defaultdict(set)
    for x, y in points:
        rows[ys[y]].add(xs[x])
    dense = [cols for cols in rows.values() if len(cols) >= 3]
    freq = Counter(x for cols in dense for x in cols)
    sigs = Counter(frozenset(x for x in cols if freq[x] >= 3) for cols in dense)
    grids = [(cnt, len(cols)) for cols, cnt in sigs.items() if len(cols) >= 3 and cnt >= 3]
    nr, nc = max(grids, key=lambda rc: rc[0] * rc[1], default=(0, 0))
    return dict(dense_rows=len(dense), grid_rows=nr, grid_columns=nc)


def _load_distribution(path: Path, digest: str, width: float | None):
    src = path.with_suffix(".distribution.json")
    if not src.exists():
        return dict(status="unmeasured", hints=["No anchor measurements (.distribution.json missing)."])
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
        size = float(data["width_in"])
        if (data["svg_sha256"] != digest or not math.isfinite(size) or size <= 0
                or (width is not None and not math.isclose(size, width, abs_tol=0.001))):
            raise ValueError("SVG or print width changed")
        panels = data["panels"]
        if not isinstance(panels, dict) or not panels:
            raise ValueError("Missing panels")
        hints = [f'{lbl} ({rep["action"]}) {msg}' for lbl, rep in panels.items() for msg in rep["hints"]]
        return dict(status="measured", width_in=size, panels=panels, hints=hints)
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        return dict(status="invalid", hints=["Stale or invalid anchor measurements; re-export figure."])


def _svg_dimensions_in(root) -> tuple[float | None, float | None]:
    unit_to_in = {"mm": 1.0 / 25.4, "cm": 1.0 / 2.54, "in": 1.0, "pt": 1.0 / 72.0, "pc": 1.0 / 6.0, "px": 1.0 / 96.0}
    def _parse(attr: str | None) -> float | None:
        if not attr:
            return None
        m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc|px)?\s*", attr)
        if not m:
            return None
        return float(m[1]) * unit_to_in.get(m[2] or "px", 1.0 / 96.0)
    w, h = _parse(root.get("width")), _parse(root.get("height"))
    if w and h and w > 0 and h > 0:
        return w, h
    vb = root.get("viewBox", "").replace(",", " ").split()
    if len(vb) == 4:
        try:
            vw, vh = float(vb[2]), float(vb[3])
            if vw > 0 and vh > 0:
                return vw / 72.0, vh / 72.0
        except ValueError:
            pass
    return None, None


def inspect_svg(path: Path, target_width_in: float | None = None):
    """Inspect one SVG alongside its .distribution.json, .geometry_report.json, and matching .pdf."""
    data = path.read_bytes()
    root = ET.fromstring(data, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    if root.tag.split("}")[-1] != "svg":
        raise ValueError(f"Expected an SVG in {path}")
    items = list(_labels(root))
    numeric = [(n, p) for n, s, axis, p in items if not axis and reading(s)]
    points = [p for _, p in numeric if p is not None]
    svg_w, svg_h = _svg_dimensions_in(root)
    ar_chk = check_aspect_ratio(svg_w, svg_h) if (svg_w and svg_h) else {"ok": False, "actual_ratio": None, "matched_aspect": None}
    result = dict(
        file=path.name, sha256=hashlib.sha256(data).hexdigest(),
        labels=len(items), numeric_labels=len(numeric),
        aspect_ratio=ar_chk["actual_ratio"],
        aspect_matched=ar_chk["matched_aspect"],
        aspect_ok=ar_chk["ok"],
        **_alignment(points, root),
    )
    result["print"] = inspect_print(path, target_width_in)
    width = target_width_in or result["print"].get("width_in")
    result["distribution"] = _load_distribution(path, result["sha256"], width)

    geom_path = path.with_suffix(".geometry_report.json")
    from .evidence import digest, verify_data, verify_files
    result.update(visual_hazards=[], geometry_candidates=None)
    try:
        gdata = json.loads(geom_path.read_text(encoding="utf-8"))
        if digest(path.with_suffix(".geometry.json")) != gdata["input_sha256"]:
            raise ValueError("Geometry scene changed")
        verify_files(path, {Path(a["path"]).name: a["sha256"] for a in gdata["artifacts"]})
        if target_width_in is not None and not math.isclose(
                float(gdata["canvas"][0]), float(target_width_in)*72, abs_tol=.01):
            raise ValueError("Collision report is for a different print width")
        hazards = gdata["visual_hazards"]
        if (not isinstance(hazards, list) or len(hazards) != gdata["visual_hazard_count"]
                or not all(isinstance(h, dict) and h.get("kind") and h.get("severity") for h in hazards)
                or not all(isinstance(gdata["collision_boxes"][k], dict) for k in ("marks","texts"))):
            raise ValueError("Invalid collision report")
        result.update(visual_hazards=hazards, geometry_candidates=len(gdata["candidates"]))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        result["geometry_error"] = str(exc)
    try:
        result["data_status"] = verify_data(path)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        result.update(data_status="invalid", data_error=str(exc))

    pdf_path = path.with_suffix(".pdf")
    if pdf_path.exists():
        pdf_chk = verify_rendered_figure(pdf_path)
        result["pdf_type3_fonts"] = pdf_chk.get("type3_fonts", [])
        result["pdf_ok"] = pdf_chk["ok"]
    else:
        result["pdf_type3_fonts"] = []
        result["pdf_ok"] = None

    hazard_hints = [f"[{h.get('kind', 'hazard')}] {h.get('message', '')}" for h in result["visual_hazards"]]
    result["review_hints"] = result["distribution"]["hints"] + hazard_hints + result["print"]["hints"]

    def masked(nodes):
        for n in nodes:
            n.set("style", n.get("style", "") + ";display:none!important")
        return ET.tostring(root, encoding="utf-8")

    views = [data, masked(n for n, _ in numeric), masked(n for n, *_ in items)]
    return result, views


PROOF_PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Figure composition proof</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1600px;padding:18px 3vw;color:#182f3d;
background:#f1f4f4;font:15px/1.5 system-ui,sans-serif}h1{font:650 23px/1.5 system-ui,sans-serif;margin:0}
label,summary{cursor:pointer}label{display:inline-block;margin:8px 14px 6px 4px}
input:checked+label{color:#1D4E89;font-weight:700}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,410px),1fr));gap:18px;margin:22px 0}
article{background:white;padding:18px;display:flex;flex-direction:column;min-width:0;border:1px solid #d6e0e6;border-radius:6px}
header{display:flex;gap:12px;justify-content:space-between;align-items:baseline;overflow-wrap:anywhere}
small,footer{font-size:13px;color:#476170}footer{border-top:1px solid #dde5e6;padding-top:10px}
figure{flex:1;display:flex;align-items:center;margin:16px 0}img{width:100%;display:none}
#original:checked~main .original,#numbers:checked~main .numbers,#off:checked~main .off{display:block}
#large:checked~main{grid-template-columns:1fr}#large:checked~main img{max-width:1050px;margin:auto}
#gray:checked~main img{filter:grayscale(1)}
#actual:checked~main{grid-template-columns:1fr}#actual:checked~main figure{overflow:auto}
#actual:checked~main figure img{width:var(--print-size,auto);max-width:none;flex:none;margin:auto}
</style><body><h1>Composition, Visual-Hazard &amp; Print Proof</h1>
<input type="radio" name="view" id="original" checked><label for="original">Original</label>
<input type="radio" name="view" id="numbers"><label for="numbers">Hide numbers</label>
<input type="radio" name="view" id="off"><label for="off">All text off</label>
<input type="checkbox" id="gray"><label for="gray">Grayscale</label>
<br><input type="radio" name="size" id="normal" checked><label for="normal">Grid</label>
<input type="radio" name="size" id="large"><label for="large">Enlarge</label>
<input type="radio" name="size" id="actual"><label for="actual">Actual print width (96 px/in)</label>
"""


def verify_portfolio(
    svgs: Sequence[Path],
    *,
    report_path: Path,
    gallery_path: Path,
    choices_path: Path | None = None,
    palette_path: Path | None = None,
    paper_id: str | None = None,
    width_in: float | None = None,
    allow_hazards: bool = False,
    require_data: bool = True,
    allow_green: bool = False,
    captions_dir: Path | None = None,
    require_captions: bool = False,
) -> dict:
    """One-shot verification gate: choices + palette + zero green + 17 checks + data + captions + Type 3 fonts."""
    # Resolve captions directory up front so proof.html can display each figure's bold title & caption
    eff_cap_dir: Path | None = Path(captions_dir) if captions_dir is not None else None
    if eff_cap_dir is None and svgs:
        sib = Path(svgs[0]).parent.parent / "captions"
        same = Path(svgs[0]).parent / "captions"
        if sib.is_dir():
            eff_cap_dir = sib
        elif same.is_dir():
            eff_cap_dir = same
        elif require_captions:
            eff_cap_dir = sib

    caption_status = None
    if eff_cap_dir is not None and (eff_cap_dir.is_dir() or require_captions):
        caption_status = verify_captions(svgs, eff_cap_dir)

    results, cards = [], []
    cap_map = caption_status["captions"] if caption_status else {}
    for p in svgs:
        info, views = inspect_svg(p, width_in)
        results.append(info)
        name = escape(info["file"])
        imgs = "".join(
            f'<img class="{m}" alt="{name}" src="data:image/svg+xml;base64,{base64.b64encode(s).decode()}">'
            for m, s in zip(("original", "numbers", "off"), views)
        )
        pr = info["print"]
        size = pr.get("width_in")
        w_st = f' style="--print-size:{size * 96:g}px"' if size else ""
        hz_cnt = len(info["visual_hazards"])
        stats = f'{size:.2f} in · {info.get("aspect_matched") or "bad-ar"} · hazards {hz_cnt} · dist {info["distribution"]["status"]}' if size else f'hazards {hz_cnt}'
        stats += " · data " + info["data_status"]
        if "geometry_error" in info:
            stats = "Geometry unverified · data " + info["data_status"]
        cap_rec = cap_map.get(Path(p).stem)
        cap_html = ""
        if cap_rec:
            t_s = escape(cap_rec["title"].rstrip(".")) + "."
            c_s = escape(cap_rec["caption"])
            l_s = escape(cap_rec["label"])
            cap_html = f'<p style="margin:6px 0 10px;font-size:13.5px;line-height:1.45;color:#18181B"><b>{t_s}</b> {c_s} <small style="color:#64748B">[{l_s}]</small></p>'
        hints = escape(" ".join(info["review_hints"]))
        cards.append(
            f'<article{w_st}><header><b>{name}</b><small>{stats}</small></header>'
            f'<figure>{imgs}</figure>' + cap_html + (f'<footer>{hints}</footer>' if hints else '') + '</article>'
        )

    errors: list[str] = []
    if not results:
        errors.append("No figures supplied")
    for item in results:
        for key in ("geometry_error", "data_error"):
            if key in item:
                errors.append(f"{item['file']}: {key}: {item[key]}")
        if require_data and item["data_status"] == "unverified":
            errors.append(f"{item['file']}: missing data evidence")
        if require_data and item["geometry_candidates"]:
            errors.append(f"{item['file']}: unresolved geometry candidates")
        if require_data and item["visual_hazards"]:
            errors.append(f"{item['file']}: unresolved visual hazards")
        if not item.get("aspect_ok"):
            errors.append(
                f"{item['file']}: aspect ratio {item.get('aspect_ratio')}:1 violates strict 1:1 or 2:1 policy"
            )
    portfolio = None
    if choices_path is not None:
        try:
            portfolio = check_choices(choices_path, svgs)
            if not portfolio["ok"]:
                errors.extend(portfolio["errors"])
        except Exception as exc:
            portfolio = {"ok": False, "errors": [str(exc)], "advisories": []}
            errors.append(f"choices: {exc}")

    palette_status = None
    if palette_path is not None:
        try:
            rec = json.loads(palette_path.read_text(encoding="utf-8"))
            pid = paper_id or rec.get("paper_id")
            verify_palette(rec, pid, allow_green=allow_green)
            palette_status = {"ok": True, "paper_id": pid, "palette_id": rec.get("palette_id"),
                              "green_or_teal": rec.get("green_or_teal", [])}
        except Exception as exc:
            palette_status = {"ok": False, "error": str(exc)}
            errors.append(f"palette: {exc}")

    err_hazards = [
        f"{r['file']}: [{h.get('kind')}] {h.get('message')}"
        for r in results for h in r.get("visual_hazards", [])
        if h.get("severity") == "error"
    ]
    if err_hazards and not allow_hazards:
        errors.extend(err_hazards)

    type3_errs = [f"{r['file']}: PDF has Type 3 font(s)" for r in results if r.get("pdf_type3_fonts")]
    errors.extend(type3_errs)

    if caption_status is not None and not caption_status["ok"] and (require_captions or captions_dir is not None):
        errors.extend(f"caption: {e}" for e in caption_status["errors"])

    measured = sum(r["distribution"]["status"] == "measured" for r in results)
    total_hazards = sum(len(r.get("visual_hazards", [])) for r in results)
    report = {
        "ok": len(errors) == 0,
        "n_figures": len(results),
        "data_checked": bool(results) and all(r["data_status"] == "matched" for r in results),
        "require_data": require_data,
        "captions_checked": bool(caption_status and caption_status["ok"]),
        "require_captions": require_captions,
        "figures_with_measurements": measured,
        "total_visual_hazards": total_hazards,
        "error_visual_hazards": len(err_hazards),
        "type3_pdf_count": len(type3_errs),
        "portfolio": portfolio,
        "palette": palette_status,
        "captions": caption_status,
        "errors": errors,
        "figures": results,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    gallery_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    mode = "Data + visual" if require_data else "Visual only"
    summary_p = f"<p><b>{mode} status:</b> {'PASS' if report['ok'] else 'FAIL'} · {len(results)} figures · {total_hazards} visual hazards · {measured}/{len(results)} measured.</p>"
    gallery_path.write_text(PROOF_PAGE + summary_p + "<main>" + "".join(cards) + "</main></body></html>", encoding="utf-8")
    return report


# ---------------------------------------------------------------------------
# Stage Comparison Sheet (draft -> refined -> final)
# ---------------------------------------------------------------------------
STAGE_PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Stage Geometry Proof</title><style>
body{max-width:1180px;margin:auto;padding:24px;background:#f4f4f4;color:#222;font:15px/1.5 system-ui,sans-serif}
main{display:grid;gap:16px;margin-top:16px}article{background:white;padding:14px;border:1px solid #d6e0e6;border-radius:6px}
section{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:12px}
figure{margin:8px 0;text-align:center}img{display:block;width:100%;max-height:220px;object-fit:contain;margin:auto;filter:grayscale(1)}
.original,#labels:checked~main .masked{display:none}#labels:checked~main .original{display:block}#color:checked~main img{filter:none}
</style><body><h1>Stage Geometry Proof (Draft → Refined → Final)</h1>
<input id="color" type="checkbox"><label for="color"> Color</label>
<input id="labels" type="checkbox"><label for="labels"> Labels</label>
"""


def write_stage_proof(draft_svgs: Sequence[Path], out: Path, *,
                      refined_dir: Path | None = None, final_dir: Path | None = None,
                      choices_path: Path | None = None) -> Path:
    choices_map = {}
    if choices_path is not None and choices_path.exists():
        choices_map = json.loads(choices_path.read_text(encoding="utf-8")).get("figures", {})
    stages = [("Draft", None)]
    if refined_dir is not None:
        stages.append(("Refined", refined_dir))
    if final_dir is not None:
        stages.append(("Final", final_dir))
    cards = []
    for p in draft_svgs:
        figs_html = []
        for label, d in stages:
            sp = d / p.name if d is not None else p
            if not sp.exists():
                continue
            info, views = inspect_svg(sp)
            imgs = "".join(
                f'<img class="{m}" src="data:image/svg+xml;base64,{base64.b64encode(s).decode()}">'
                for m, s in (("masked", views[2]), ("original", views[0]))
            )
            figs_html.append(f"<figure>{imgs}<figcaption><b>{escape(label)}</b> · hazards={len(info['visual_hazards'])}</figcaption></figure>")
        rec = choices_map.get(p.stem, {})
        meta = f" · archetype={escape(str(rec.get('selected', 'n/a')))}" if rec else ""
        cards.append(f"<article><b>{escape(p.name)}</b><small>{meta}</small><section>{''.join(figs_html)}</section></article>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(STAGE_PAGE + "<main>" + "".join(cards) + "</main></body></html>", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
# Artifact-Bound Visual Review Binding (SHA-256)
# ---------------------------------------------------------------------------
SCHEMA_VERSION = 1
OUTCOMES = {"pending", "accepted", "changes_required"}
CHECKS = ("color", "grayscale", "final_size")
DIAGRAM_CHECKS = ("endpoints", "zoom")
CLAIM_BOUNDARY = (
    "This record binds files and claimed review observations only. It cannot prove "
    "that a human or agent inspected them, certify visual or scientific correctness, "
    "or turn a geometry report with no findings into completed visual review."
)


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _width_mm(path: Path) -> float | None:
    try:
        if path.suffix.lower() == ".svg":
            root = ET.parse(path).getroot()
            m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc)\s*", root.get("width", ""))
            if m:
                return float(m[1]) * {"mm": 1, "cm": 10, "in": 25.4, "pt": 25.4 / 72, "pc": 25.4 / 6}[m[2]]
        elif path.suffix.lower() == ".png":
            with path.open("rb") as s:
                if s.read(8) != b"\x89PNG\r\n\x1a\n":
                    return None
                w = None
                while True:
                    hdr = s.read(8)
                    if len(hdr) != 8:
                        return None
                    ln, tag = struct.unpack(">I4s", hdr)
                    if tag in {b"IHDR", b"pHYs"} and ln <= 13:
                        d = s.read(ln)
                        if tag == b"IHDR" and ln == 13:
                            w = struct.unpack(">I", d[:4])[0]
                        elif tag == b"pHYs" and ln == 9:
                            x_ppm, _, unit = struct.unpack(">IIB", d)
                            if w and x_ppm and unit == 1:
                                return w * 1000.0 / x_ppm
                    else:
                        s.seek(ln, 1)
                    s.read(4)
                    if tag == b"IEND":
                        return None
    except Exception:
        return None
    return None


def init_review(artifacts, out: Path, *, geometry_reports=(), sources=(),
                diagram: bool = False, final_width_mm: float | None = None, force: bool = False) -> dict:
    if not artifacts:
        raise ValueError("At least one final artifact is required")
    output = Path(out).resolve()
    if output.exists() and not force:
        raise FileExistsError(f"Review already exists; pass --force to replace: {output}")
    payload = {
        "schema_version": SCHEMA_VERSION, "kind": "figure_visual_review", "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(), "diagram": bool(diagram),
        "claim_boundary": CLAIM_BOUNDARY, "reviewer": {"identity": "", "notes": ""},
        "artifacts": [], "geometry_reports": [], "sources": [],
    }
    seen = set()
    for field, paths, role in (("artifacts", artifacts, "final_export"),
                               ("geometry_reports", geometry_reports, "geometry_report"),
                               ("sources", sources, "source")):
        for idx, raw_p in enumerate(paths, 1):
            p = Path(raw_p).resolve(strict=True)
            if p == output or p in seen or p.stat().st_size == 0:
                raise ValueError(f"Duplicate, empty, or unsafe review input: {p}")
            seen.add(p)
            row = {"id": f"{role}_{idx}", "role": role, "path": str(p),
                   "sha256": _digest(p), "size_bytes": p.stat().st_size}
            if role == "final_export":
                checks = {name: {"outcome": "pending", "notes": ""} for name in CHECKS + (DIAGRAM_CHECKS if diagram else ())}
                intrinsic = _width_mm(p)
                checks["final_size"].update({
                    "mode": "actual_final_width", "width_mm": final_width_mm or intrinsic,
                    "width_source": "explicit" if final_width_mm else ("file_metadata" if intrinsic else "reviewer_required"),
                })
                row["review"] = {"outcome": "pending", "notes": "", "findings": [], "checks": checks}
            payload[field].append(row)
    output.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".review-", dir=output.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(body)
        os.replace(tmp, output)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return payload


def verify_review(review_path: Path, *, expected_artifacts=None) -> dict:
    path = Path(review_path).resolve()
    result = {"status": "incomplete", "claimed_visual_review_complete": False,
              "review_outcome": "pending", "issues": [], "files": []}
    if not path.is_file():
        result["status"] = "missing"
        result["issues"].append({"code": "missing_review", "detail": str(path)})
        return result
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("status") != "reviewed":
        result["issues"].append({"code": "review_pending", "detail": "Overall status is still pending"})
    rev = doc.get("reviewer", {})
    if not isinstance(rev, dict) or not str(rev.get("identity", "")).strip() or not str(rev.get("notes", "")).strip():
        result["issues"].append({"code": "reviewer_incomplete", "detail": "Fill reviewer identity and notes"})
    req_checks = set(CHECKS + (DIAGRAM_CHECKS if doc.get("diagram") else ()))
    final_paths, outcomes = set(), []
    for field, role in (("artifacts", "final_export"), ("geometry_reports", "geometry_report"), ("sources", "source")):
        for row in doc.get(field, []):
            target = (path.parent / row["path"]).resolve()
            if role == "final_export":
                final_paths.add(target)
            state = "current"
            if not target.is_file():
                state = "missing"
                result["issues"].append({"code": "missing_file", "detail": str(target)})
            elif _digest(target) != row.get("sha256") or target.stat().st_size != row.get("size_bytes"):
                state = "stale"
                result["issues"].append({"code": "stale_file", "detail": str(target)})
            result["files"].append({"id": row.get("id"), "role": role, "path": str(target), "state": state})
            if role == "final_export":
                r = row.get("review", {})
                out = r.get("outcome")
                if out not in ("accepted", "changes_required") or not str(r.get("notes", "")).strip():
                    result["issues"].append({"code": "artifact_review_incomplete", "detail": str(row.get("id"))})
                outcomes.append(out)
                chk = r.get("checks", {})
                for name in req_checks:
                    c = chk.get(name, {})
                    if c.get("outcome") not in ("accepted", "changes_required") or not str(c.get("notes", "")).strip():
                        result["issues"].append({"code": "check_incomplete", "detail": f"{row.get('id')}:{name}"})
    if expected_artifacts is not None and {Path(p).resolve() for p in expected_artifacts} != final_paths:
        result["issues"].append({"code": "artifact_mismatch", "detail": "Expected artifacts differ from review inventory"})
    codes = {i["code"] for i in result["issues"]}
    if "missing_file" in codes:
        result["status"] = "missing"
    elif "stale_file" in codes or "artifact_mismatch" in codes:
        result["status"] = "stale"
    elif not result["issues"]:
        result["status"] = "reviewed_current"
        result["claimed_visual_review_complete"] = True
        result["review_outcome"] = "changes_required" if "changes_required" in outcomes else "accepted"
    return result
