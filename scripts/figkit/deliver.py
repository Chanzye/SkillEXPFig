"""One-shot portfolio delivery gate, uniform-scale contact sheet, corpus preview PDF, and standard prompt builder."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
from typing import Any, Sequence
import zipfile

from PIL import Image, ImageDraw, ImageFont

from .captions import compile_captions
from .colorcard import get_color_card
from .registry import audit_corpus_diversity
from .review import verify_portfolio

SKILL_ROOT = Path(__file__).resolve().parent.parent.parent
LEGACY_QUAD = {"radial_intervals", "dual_track", "budget_frontier", "metric_matrix"}


def _load_serif_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/matplotlib/mpl-data/fonts/ttf/STIXGeneralBol.ttf" if bold else "/usr/share/matplotlib/mpl-data/fonts/ttf/STIXGeneral.ttf",
        "/usr/share/fonts/truetype/stix/STIXGeneral-Bold.otf" if bold else "/usr/share/fonts/truetype/stix/STIXGeneral-Regular.otf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    ]
    for path_str in candidates:
        if Path(path_str).is_file():
            return ImageFont.truetype(path_str, size)
    return ImageFont.load_default()


def _infer_paper_title(paper_dir: Path, fallback: str = "") -> str:
    plan = paper_dir / "figure_plan.json"
    if plan.is_file():
        try:
            d = json.loads(plan.read_text(encoding="utf-8"))
            for key in ("paper_title", "title", "manuscript_title"):
                if d.get(key):
                    return str(d[key]).strip()
            if isinstance(d.get("paper"), dict) and d["paper"].get("title"):
                return str(d["paper"]["title"]).strip()
        except Exception:
            pass
    return fallback or paper_dir.name


def _card_hero_color(card_id: str | None) -> str:
    if not card_id:
        return "#2C5575"
    try:
        cc = get_color_card(card_id)
        hero = getattr(cc, "hero", None) or getattr(cc, "primary", None)
        if not hero:
            sw = list(getattr(cc, "swatches", None) or getattr(cc, "colors", None) or [])
            hero = sw[0] if sw else "#2C5575"
        return str(hero)
    except Exception:
        return "#2C5575"


def _figure_entries(paper_dir: Path) -> list[dict[str, Any]]:
    figs_dir = paper_dir / "figures"
    caps_dir = paper_dir / "captions"
    choices_p = paper_dir / "checks" / "composition_choices.json"
    choices_map: dict[str, Any] = {}
    if choices_p.is_file():
        choices_map = json.loads(choices_p.read_text(encoding="utf-8")).get("figures", {})

    svgs = sorted(figs_dir.glob("*.svg"))
    entries: list[dict[str, Any]] = []
    for idx, svg in enumerate(svgs, start=1):
        stem = svg.stem
        png = figs_dir / f"{stem}.png"
        pdf = figs_dir / f"{stem}.pdf"
        aspect = "2:1"
        iw, ih = 0, 0
        if png.is_file():
            with Image.open(png) as im:
                iw, ih = im.size
            aspect = "2:1" if (iw / max(ih, 1)) > 1.45 else "1:1"
        cap_json = caps_dir / f"{stem}.json"
        cap = json.loads(cap_json.read_text(encoding="utf-8")) if cap_json.is_file() else {}
        ch = choices_map.get(stem, {})
        entries.append({
            "idx": idx,
            "stem": stem,
            "svg": svg,
            "pdf": pdf,
            "png": png,
            "iw": iw,
            "ih": ih,
            "aspect": aspect,
            "archetype": str(ch.get("selected", "custom")),
            "primitive": str(ch.get("primitive", "")),
            "label": str(cap.get("label", f"fig:{stem}")),
            "title": str(cap.get("title", stem)),
            "title_zh": str(cap.get("title_zh", "")),
        })
    return entries


def build_latex_figures_block(
    paper_dir: Path,
    *,
    width_mm: float = 160.0,
    paper_id: str | None = None,
) -> Path:
    """Write copy-pasteable captions/latex_figures_block.tex aligned to figures/<stem>.pdf."""
    paper_dir = Path(paper_dir)
    caps_dir = paper_dir / "captions"
    caps_dir.mkdir(parents=True, exist_ok=True)
    entries = _figure_entries(paper_dir)
    if not entries:
        raise FileNotFoundError(f"No exported figures/*.svg found in {paper_dir}")

    pid = paper_id or paper_dir.name
    blocks = [
        f"% Copy-pasteable LaTeX figure environments for {pid} (SkillEXPFig v9.3, width={width_mm:g}mm)",
        "",
    ]
    for e in entries:
        tex_p = caps_dir / f"{e['stem']}.tex"
        if not tex_p.is_file():
            raise FileNotFoundError(f"Missing caption TeX file: {tex_p}")
        cap_tex = tex_p.read_text(encoding="utf-8").strip()
        blocks.extend([
            f"% --- Fig. {e['idx']}: {e['stem']} ({e['archetype']}, {e['aspect']}) ---",
            r"\begin{figure*}[t]",
            r"  \centering",
            f"  \\includegraphics[width={width_mm:g}mm]{{figures/{e['stem']}.pdf}}",
            "  " + cap_tex.replace("\n", "\n  "),
            r"\end{figure*}",
            "",
        ])
    out = caps_dir / "latex_figures_block.tex"
    out.write_text("\n".join(blocks), encoding="utf-8")
    return out


def build_contact_sheet(
    paper_dir: Path,
    *,
    paper_id: str | None = None,
    paper_title: str = "",
    width_mm: float = 160.0,
    out_path: Path | None = None,
) -> Path:
    """Render a uniform-print-scale contact_sheet.png (identical pixel width across 1:1 & 2:1 panels)."""
    paper_dir = Path(paper_dir)
    entries = _figure_entries(paper_dir)
    if not entries:
        raise FileNotFoundError(f"No exported figures/*.png found in {paper_dir}")

    pal_p = paper_dir / "checks" / "palette.json"
    pal_id = ""
    if pal_p.is_file():
        pal_id = str(json.loads(pal_p.read_text(encoding="utf-8")).get("palette_id", ""))
    hero_hex = _card_hero_color(pal_id)
    pid = paper_id or paper_dir.name
    title_str = paper_title or _infer_paper_title(paper_dir, fallback=pid)

    # Group into 2-column rows preserving uniform scale (pair same-aspect figures cleanly when possible)
    wides = [e for e in entries if e["aspect"] == "2:1"]
    squares = [e for e in entries if e["aspect"] == "1:1"]
    ordered = wides + squares
    rows: list[list[dict[str, Any]]] = [ordered[i : i + 2] for i in range(0, len(ordered), 2)]

    tile_w = 1260
    pad_x, pad_y, hdr_h, c_hdr, c_pad, gap_x, gap_y = 44, 40, 114, 44, 18, 40, 38
    card_w = tile_w + 2 * c_pad
    n_cols = 2 if len(entries) >= 2 else 1
    canvas_w = 2 * pad_x + n_cols * card_w + (n_cols - 1) * gap_x

    resample = getattr(Image, "Resampling", Image).LANCZOS
    row_imgs: list[tuple[list[tuple[dict[str, Any], Image.Image]], int]] = []
    for r_items in rows:
        loaded = []
        max_h = 0
        for e in r_items:
            im = Image.open(e["png"]).convert("RGB")
            eh = int(round(im.height * (tile_w / max(im.width, 1))))
            loaded.append((e, im.resize((tile_w, eh), resample)))
            max_h = max(max_h, eh)
        row_imgs.append((loaded, max_h))

    canvas_h = hdr_h + sum(mh + c_hdr + 2 * c_pad for _, mh in row_imgs) + max(0, len(row_imgs) - 1) * gap_y + pad_y
    sheet = Image.new("RGB", (canvas_w, canvas_h), "#F8F9FC")
    draw = ImageDraw.Draw(sheet)

    hdr_main = f"{pid} — {len(entries)}-Figure Camera-Ready Portfolio (Uniform {width_mm:g} mm Print Scale)"
    if len(hdr_main) > 102:
        hdr_main = hdr_main[:99].rstrip() + "..."
    draw.text((pad_x, 20), hdr_main, fill="#18181B", font=_load_serif_font(32, True))
    sub = f"SkillEXPFig v9.3 · {pal_id or 'academic'} · {len({e['archetype'] for e in entries})}/{len(entries)} unique archetypes · {title_str}"
    if len(sub) > 135:
        sub = sub[:132].rstrip() + "..."
    draw.text((pad_x, 66), sub, fill="#4B5563", font=_load_serif_font(21))
    draw.line([(pad_x, hdr_h - 10), (canvas_w - pad_x, hdr_h - 10)], fill="#D5DEE9", width=2)

    y = hdr_h
    for loaded, max_h in row_imgs:
        ch = max_h + c_hdr + 2 * c_pad
        x_start = pad_x if len(loaded) == n_cols else pad_x + (canvas_w - 2 * pad_x - card_w) // 2
        for ci, (e, im_r) in enumerate(loaded):
            x = x_start + ci * (card_w + gap_x)
            draw.rounded_rectangle([x, y, x + card_w, y + ch], radius=12, fill="#FFFFFF", outline="#D5DEE9", width=2)
            draw.text((x + c_pad, y + 12), f"Fig. {e['idx']} · {e['stem']} [{e['archetype']} · {e['aspect']}]",
                      fill=hero_hex, font=_load_serif_font(21, True))
            py = y + c_hdr + c_pad + (max_h - im_r.height) // 2
            sheet.paste(im_r, (x + c_pad, py))
        y += ch + gap_y

    dest = out_path or (paper_dir / "contact_sheet.png")
    sheet.save(dest, dpi=(200, 200))
    return dest


def write_figure_plan(
    paper_dir: Path,
    *,
    paper_id: str | None = None,
    paper_title: str = "",
    width_mm: float = 160.0,
) -> Path:
    """Write or refresh figure_plan.json summarizing verified outputs and archetypes."""
    paper_dir = Path(paper_dir)
    entries = _figure_entries(paper_dir)
    pal_p = paper_dir / "checks" / "palette.json"
    pal_id = ""
    if pal_p.is_file():
        pal_id = str(json.loads(pal_p.read_text(encoding="utf-8")).get("palette_id", ""))
    pid = paper_id or paper_dir.name
    plan = {
        "topic_id": pid,
        "paper_title": paper_title or _infer_paper_title(paper_dir, fallback=pid),
        "skill_version": "SkillEXPFig v9.3",
        "style": "PaperStyle.academic",
        "palette_id": pal_id,
        "print_width_mm": float(width_mm),
        "n_figures": len(entries),
        "unique_archetypes": len({e["archetype"] for e in entries}),
        "contact_sheet": "contact_sheet.png",
        "figures": [
            {
                "figure_number": f"Fig. {e['idx']}",
                "stem": e["stem"],
                "label": e["label"],
                "archetype": e["archetype"],
                "primitive": e["primitive"],
                "aspect": e["aspect"],
                "width_mm": float(width_mm),
                "title": e["title"],
                "title_zh": e["title_zh"],
                "outputs": {
                    "pdf": f"figures/{e['stem']}.pdf",
                    "svg": f"figures/{e['stem']}.svg",
                    "png": f"figures/{e['stem']}.png",
                    "caption_tex": f"captions/{e['stem']}.tex",
                    "caption_json": f"captions/{e['stem']}.json",
                },
            }
            for e in entries
        ],
    }
    out = paper_dir / "figure_plan.json"
    out.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def _check_live_svg_and_academic_fonts(
    entries: Sequence[dict[str, Any]],
    *,
    strict_academic_fonts: bool = True,
) -> list[str]:
    errors: list[str] = []
    for e in entries:
        svg = e["svg"]
        if "<text" not in svg.read_text(encoding="utf-8", errors="ignore"):
            errors.append(f"{svg.name}: missing live <text> nodes (converted to outlines)")
        pdf = e["pdf"]
        if pdf.is_file():
            try:
                proc = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True)
                if proc.returncode == 0:
                    lines = [ln for ln in proc.stdout.splitlines()[2:] if ln.strip()]
                    for ln in lines:
                        if "Type 3" in ln:
                            errors.append(f"{pdf.name}: leaked Type 3 bitmap font ({ln.split()[0]})")
                        elif strict_academic_fonts and "FreeSans" in ln:
                            errors.append(f"{pdf.name}: leaked FreeSans font ({ln.split()[0]}) under PaperStyle.academic")
            except FileNotFoundError:
                pass
    return errors


def deliver_portfolio(
    paper_dir: Path,
    *,
    paper_id: str | None = None,
    paper_title: str = "",
    width_mm: float = 160.0,
    require_data: bool = True,
    require_captions: bool = True,
    require_unique_archetypes: bool = True,
    strict_academic_fonts: bool = True,
    allow_green: bool = False,
    zip_out: Path | None = None,
) -> dict[str, Any]:
    """One-shot host delivery gate: captions -> verify -> font/SVG/diversity checks -> contact sheet -> zip."""
    paper_dir = Path(paper_dir)
    pid = paper_id or paper_dir.name
    ptitle = paper_title or _infer_paper_title(paper_dir, fallback=pid)
    figs_dir = paper_dir / "figures"
    caps_dir = paper_dir / "captions"
    checks_dir = paper_dir / "checks"

    svgs = sorted(figs_dir.glob("*.svg"))
    if not svgs:
        raise FileNotFoundError(f"No figures/*.svg found in {paper_dir}")

    # 1. Remove stale latex_figures_block.tex BEFORE caption compile so labels never collide
    stale_block = caps_dir / "latex_figures_block.tex"
    if stale_block.exists():
        stale_block.unlink()

    cap_compile = None
    if require_captions and caps_dir.is_dir():
        cap_compile = compile_captions(
            caps_dir,
            figures=[p.stem for p in svgs],
            paper_title=ptitle,
        )

    # 2. Run full verify_portfolio gate
    choices_p = checks_dir / "composition_choices.json"
    palette_p = checks_dir / "palette.json"
    verify_rep = verify_portfolio(
        svgs,
        report_path=checks_dir / "composition.json",
        gallery_path=checks_dir / "proof.html",
        choices_path=choices_p if choices_p.is_file() else None,
        palette_path=palette_p if palette_p.is_file() else None,
        paper_id=pid,
        width_in=round(width_mm / 25.4, 4),
        require_data=require_data,
        allow_green=allow_green,
        captions_dir=caps_dir if caps_dir.is_dir() else None,
        require_captions=require_captions,
    )

    entries = _figure_entries(paper_dir)
    archs = [e["archetype"] for e in entries]
    gate_errors = list(verify_rep.get("errors", []))
    gate_errors.extend(_check_live_svg_and_academic_fonts(entries, strict_academic_fonts=strict_academic_fonts))

    if len(entries) >= 5 and LEGACY_QUAD.issubset(set(archs)):
        gate_errors.append(f"Legacy 4-template boilerplate detected: {archs}")
    if require_unique_archetypes and len(entries) >= 3 and len(set(archs)) < len(entries):
        gate_errors.append(f"Duplicate archetypes within paper ({len(set(archs))}/{len(entries)} unique): {archs}")

    # 3. Build copy-pasteable latex_figures_block.tex, uniform contact_sheet.png, and figure_plan.json
    block_path = build_latex_figures_block(paper_dir, width_mm=width_mm, paper_id=pid) if (require_captions and caps_dir.is_dir()) else None
    sheet_path = build_contact_sheet(paper_dir, paper_id=pid, paper_title=ptitle, width_mm=width_mm)
    plan_path = write_figure_plan(paper_dir, paper_id=pid, paper_title=ptitle, width_mm=width_mm)

    # 4. Optional editable zip bundle + integrity verification
    zip_str = None
    if zip_out is not None:
        zp = Path(zip_out)
        zp.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for fp in sorted(paper_dir.rglob("*")):
                if fp.is_dir():
                    continue
                rel = fp.relative_to(paper_dir)
                if rel.parts[0] in ("source_paper", "experiments") or "__pycache__" in rel.parts or fp.suffix == ".pyc":
                    continue
                zf.write(fp, arcname=f"{pid}/{rel.as_posix()}")
        with zipfile.ZipFile(zp, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                gate_errors.append(f"Zip integrity check failed at member: {bad}")
        zip_str = str(zp)

    return {
        "ok": len(gate_errors) == 0,
        "paper_id": pid,
        "paper_title": ptitle,
        "n_figures": len(entries),
        "unique_archetypes": len(set(archs)),
        "archetypes": archs,
        "total_visual_hazards": int(verify_rep.get("total_visual_hazards", 0)),
        "type3_pdf_count": int(verify_rep.get("type3_pdf_count", 0)),
        "data_checked": bool(verify_rep.get("data_checked", False)),
        "captions_checked": bool(verify_rep.get("captions_checked", False)),
        "contact_sheet": str(sheet_path),
        "figure_plan": str(plan_path),
        "latex_figures_block": str(block_path) if block_path else None,
        "caption_compile": cap_compile,
        "zip": zip_str,
        "errors": gate_errors,
    }


def _split_quick_pages(entries: list[dict[str, Any]]) -> list[tuple[str, list[dict[str, Any]]]]:
    wides = [e for e in entries if e["aspect"] == "2:1"]
    squares = [e for e in entries if e["aspect"] == "1:1"]
    if len(entries) == 6:
        if len(wides) == 4 and len(squares) == 2:
            return [("2w_1s", [wides[0], wides[1], squares[0]]), ("2w_1s", [wides[2], wides[3], squares[1]])]
        if len(wides) == 5 and len(squares) == 1:
            return [("2w_1s", [wides[0], wides[1], squares[0]]), ("3w", [wides[2], wides[3], wides[4]])]
        if len(wides) == 3 and len(squares) == 3:
            return [("3w", [wides[0], wides[1], wides[2]]), ("3s", [squares[0], squares[1], squares[2]])]
    chunks = [entries[i : i + 3] for i in range(0, len(entries), 3)]
    out = []
    for ch in chunks:
        ws = [e for e in ch if e["aspect"] == "2:1"]
        ss = [e for e in ch if e["aspect"] == "1:1"]
        if len(ws) == 2 and len(ss) == 1:
            out.append(("2w_1s", [ws[0], ws[1], ss[0]]))
        elif len(ws) == 3:
            out.append(("3w", ws))
        elif len(ss) == 3:
            out.append(("3s", ss))
        else:
            out.append(("auto", ch))
    return out


def build_quick_preview_pdf(paper_dirs: Sequence[Path], out_pdf: Path) -> Path:
    """Build a 16:9 widescreen figure-only quick-preview PDF (paper header + crisp large figures, sidebar bookmarks)."""
    try:
        from reportlab.lib import colors as rl_colors
        from reportlab.lib.units import mm as rl_mm
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas as rl_canvas
    except ImportError as exc:
        raise RuntimeError("build_quick_preview_pdf requires reportlab (`pip install reportlab`)") from exc

    stix_dir = Path("/usr/share/matplotlib/mpl-data/fonts/ttf")
    f_reg, f_bold, f_ital = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
    if (stix_dir / "STIXGeneral.ttf").is_file() and (stix_dir / "STIXGeneralBol.ttf").is_file():
        for name, fn in [("PMF-STIX", "STIXGeneral.ttf"), ("PMF-STIX-B", "STIXGeneralBol.ttf"), ("PMF-STIX-I", "STIXGeneralItalic.ttf")]:
            fp = stix_dir / fn
            if fp.is_file() and name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(fp)))
        f_reg, f_bold, f_ital = "PMF-STIX", "PMF-STIX-B", "PMF-STIX-I"

    page_w, page_h = 320 * rl_mm, 180 * rl_mm
    margin_x, top_h, bot_m = 6 * rl_mm, 12 * rl_mm, 4.5 * rl_mm
    slate = rl_colors.HexColor("#4B5565")
    muted = rl_colors.HexColor("#7B8494")
    hairline = rl_colors.HexColor("#DCE2EB")
    bg = rl_colors.HexColor("#F7F9FC")

    papers = []
    for pd in paper_dirs:
        pdir = Path(pd)
        entries = _figure_entries(pdir)
        if not entries:
            continue
        pal_p = pdir / "checks" / "palette.json"
        pal_id = json.loads(pal_p.read_text(encoding="utf-8")).get("palette_id", "") if pal_p.is_file() else ""
        ptitle = _infer_paper_title(pdir)
        papers.append({
            "id": pdir.name,
            "title": ptitle,
            "short": ptitle if len(ptitle) <= 46 else ptitle[:43].rstrip() + "...",
            "hero": _card_hero_color(pal_id),
            "pages": _split_quick_pages(entries),
        })

    if not papers:
        raise ValueError("No valid paper directories with figures/*.png supplied")

    total_pages = sum(len(p["pages"]) for p in papers)
    out_pdf = Path(out_pdf)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    c = rl_canvas.Canvas(str(out_pdf), pagesize=(page_w, page_h), pageCompression=1)
    c.setTitle("SkillEXPFig Visual Quick Preview (Figures & Paper Titles Only)")

    def _draw_card(e: dict[str, Any], x: float, y: float, w: float, h: float, hero_col):
        tag_h, pad = 5.0 * rl_mm, 1.6 * rl_mm
        c.setFillColor(rl_colors.white)
        c.setStrokeColor(hairline)
        c.setLineWidth(0.5)
        c.roundRect(x, y, w, h, 2.2, fill=1, stroke=1)
        c.setFillColor(hero_col)
        c.setFont(f_bold, 7.8)
        c.drawString(x + pad + 0.8 * rl_mm, y + h - tag_h + 1.2 * rl_mm, f"Fig. {e['idx']}")
        c.setFillColor(muted)
        c.setFont(f_reg, 7.2)
        c.drawString(x + pad + 11.0 * rl_mm, y + h - tag_h + 1.2 * rl_mm, f"·  {e['archetype']} ({e['aspect']})")
        box_w, box_h = w - 2 * pad, h - tag_h - 1.6 * pad
        with Image.open(e["png"]) as im:
            im = im.convert("RGB")
            iw, ih = im.size
            sc_px = min(1.0, 1600 / max(iw, 1), 1600 / max(ih, 1))
            if sc_px < 0.999:
                im = im.resize((max(1, int(round(iw * sc_px))), max(1, int(round(ih * sc_px)))),
                               getattr(Image, "Resampling", Image).LANCZOS)
                iw, ih = im.size
            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            buf.seek(0)
            reader = ImageReader(buf)
        sc = min(box_w / iw, box_h / ih)
        dw, dh = iw * sc, ih * sc
        c.drawImage(reader, x + pad + (box_w - dw) / 2.0, y + 0.8 * pad + (box_h - dh) / 2.0,
                    width=dw, height=dh, preserveAspectRatio=True, mask="auto")

    pg = 1
    for p_idx, p in enumerate(papers, start=1):
        hero_col = rl_colors.HexColor(p["hero"])
        for part_i, (lk, pfigs) in enumerate(p["pages"], start=1):
            dest = f"p{p_idx:02d}_part{part_i}"
            c.bookmarkPage(dest)
            if part_i == 1:
                c.addOutlineEntry(f"{p_idx:02d}. {p['id']} — {p['short']}", dest, level=0, closed=False)

            c.setFillColor(bg)
            c.rect(0, 0, page_w, page_h, fill=1, stroke=0)
            c.setFillColor(rl_colors.white)
            c.rect(0, page_h - top_h, page_w, top_h, fill=1, stroke=0)
            c.setFillColor(hero_col)
            c.rect(0, page_h - top_h, 3.2 * rl_mm, top_h, fill=1, stroke=0)
            c.setStrokeColor(hairline)
            c.setLineWidth(0.55)
            c.line(0, page_h - top_h, page_w, page_h - top_h)

            ty = page_h - 7.8 * rl_mm
            id_str = f"{p_idx:02d}/{len(papers)}  ·  {p['id']}"
            c.setFillColor(hero_col)
            c.setFont(f_bold, 10.2)
            c.drawString(margin_x + 1.5 * rl_mm, ty, id_str)
            id_w = c.stringWidth(id_str, f_bold, 10.2)

            title = p["title"]
            max_tw = page_w - margin_x - id_w - 58 * rl_mm
            c.setFont(f_ital, 8.8)
            while len(title) > 20 and c.stringWidth(title, f_ital, 8.8) > max_tw:
                title = title[:-4].rstrip() + "..."
            c.setFillColor(slate)
            c.drawString(margin_x + id_w + 5.5 * rl_mm, ty + 0.2 * rl_mm, title)

            fig_nums = ", ".join(f"Fig.{f['idx']}" for f in pfigs)
            c.setFillColor(muted)
            c.setFont(f_bold, 8.2)
            c.drawRightString(page_w - margin_x, ty + 0.3 * rl_mm, f"{fig_nums}   |   {pg} / {total_pages}")

            ax0, ay0 = margin_x, bot_m
            aw = page_w - 2 * margin_x
            ah = page_h - top_h - bot_m - 3.5 * rl_mm
            gap = 4.5 * rl_mm
            if lk == "2w_1s":
                cw, rh = (aw - gap) / 2.0, (ah - gap) / 2.0
                _draw_card(pfigs[0], ax0, ay0 + rh + gap, cw, rh, hero_col)
                _draw_card(pfigs[1], ax0, ay0, cw, rh, hero_col)
                _draw_card(pfigs[2], ax0 + cw + gap, ay0, cw, ah, hero_col)
            elif lk == "3w":
                cw, rh = (aw - gap) / 2.0, (ah - gap) / 2.0
                _draw_card(pfigs[0], ax0, ay0 + rh + gap, cw, rh, hero_col)
                _draw_card(pfigs[1], ax0 + cw + gap, ay0 + rh + gap, cw, rh, hero_col)
                _draw_card(pfigs[2], ax0 + (aw - cw) / 2.0, ay0, cw, rh, hero_col)
            elif lk == "3s":
                cw = (aw - 2 * gap) / 3.0
                ch = min(ah, cw + 5.5 * rl_mm)
                y0 = ay0 + (ah - ch) / 2.0
                for i, e in enumerate(pfigs):
                    _draw_card(e, ax0 + i * (cw + gap), y0, cw, ch, hero_col)
            else:
                cw = (aw - max(len(pfigs) - 1, 0) * gap) / max(len(pfigs), 1)
                for i, e in enumerate(pfigs):
                    _draw_card(e, ax0 + i * (cw + gap), ay0, cw, ah, hero_col)
            c.showPage()
            pg += 1

    c.save()
    return out_pdf


def deliver_corpus(
    paper_dirs: Sequence[Path],
    *,
    max_paper_share: float = 0.35,
    quick_preview_pdf: Path | None = None,
    zip_out: Path | None = None,
) -> dict[str, Any]:
    """Multi-paper corpus diversity audit + optional 16:9 quick-preview PDF & unified editable figures zip."""
    dirs = [Path(p) for p in paper_dirs]
    choice_files = [d / "checks" / "composition_choices.json" for d in dirs if (d / "checks" / "composition_choices.json").is_file()]
    diversity = audit_corpus_diversity(choice_files, max_paper_share=max_paper_share)

    preview_path = None
    if quick_preview_pdf is not None:
        preview_path = str(build_quick_preview_pdf(dirs, quick_preview_pdf))

    zip_path = None
    if zip_out is not None:
        zp = Path(zip_out)
        zp.parent.mkdir(parents=True, exist_ok=True)
        root_name = zp.stem
        with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for d in dirs:
                pid = d.name
                for p in sorted((d / "figures").glob("*.svg")) + sorted((d / "figures").glob("*.pdf")):
                    zf.write(p, f"{root_name}/{pid}/figures/{p.name}")
                if (d / "captions").is_dir():
                    for p in sorted((d / "captions").glob("*")):
                        if p.suffix in (".tex", ".md", ".txt"):
                            zf.write(p, f"{root_name}/{pid}/captions/{p.name}")
        with zipfile.ZipFile(zp, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"Corpus zip integrity check failed at {bad}")
        zip_path = str(zp)

    return {
        "ok": bool(diversity["ok"]),
        "n_papers": len(dirs),
        "diversity": diversity,
        "quick_preview_pdf": preview_path,
        "zip": zip_path,
    }


def render_agent_prompt(
    *,
    mode: str = "portfolio",
    paper_id: str,
    paper_title: str = "",
    src_dir: str = "<paper_tex_dir>",
    exp_dir: str = "<experiments_dir_or_none>",
    out_dir: str = "<output_dir>",
    card: str = "auto",
    width_mm: float = 160.0,
    n_figures: int | None = None,
    old_stem: str = "",
    new_stem: str = "",
    target_arch: str = "",
    goal: str = "",
) -> str:
    """Generate a standardized, self-contained SkillEXPFig v9.3 execution prompt for subagents or CLI workflows."""
    skill_root = str(SKILL_ROOT)
    width_in = round(width_mm / 25.4, 4)
    if mode == "surgical":
        return (
            f"Surgical SkillEXPFig v9.3 single-figure upgrade for `{paper_id}`.\n\n"
            f"- Working directory: `{out_dir}` | Skill (READ-ONLY): `{skill_root}`\n"
            f"- Locked palette & style (DO NOT CHANGE): `PaperStyle.academic` (`STIXGeneral`), exact `{width_mm:g} mm` (`{width_in} in`), strict `1:1` or `2:1`.\n"
            f"- **ONLY replace/upgrade ONE figure:** `{old_stem or '<old_fig_stem>'}` -> `{new_stem or '<new_fig_stem>'}` (`{target_arch or '<target_archetype>'}`).\n"
            f"- **DO NOT modify the other verified figures.**\n"
            + (f"- Goal: {goal}\n" if goal else "")
            + "\nRequired Steps:\n"
            f"1. Read `{skill_root}/references/agent-protocol.md`, inspect the relevant high-res sheet under `{skill_root}/references/sheets/`, and read `{out_dir}/scripts/build_figures.py`.\n"
            f"2. Mine 100% real empirical data from `{exp_dir}` or `{out_dir}/data/` (zero synthetic fabrication).\n"
            f"3. Lock the new choice via `figctl.py pick --paper {paper_id} --fig {new_stem or '<new_stem>'} --select {target_arch or '<arch>'} --out {out_dir}/checks/composition_choices.json` and remove stale `{old_stem or '<old_stem>'}` files/keys from `composition_choices.json`, `figures/`, `draft/`, `refined/`, and `captions/`.\n"
            f"4. Regenerate `{new_stem or '<new_stem>'}` with `Evidence` + bilingual EN/ZH `FigureCaption`.\n"
            f"5. Run `python3 {skill_root}/scripts/figctl.py deliver --paper-dir {out_dir} --paper-id {paper_id} --width-mm {width_mm:g}` and confirm exit code 0 (0 hazards, 0 Type-3/FreeSans fonts, live SVGs, refreshed `contact_sheet.png` and `latex_figures_block.tex`).\n"
            f"6. Visually inspect `{out_dir}/figures/{new_stem or '<new_stem>'}.png` and `{out_dir}/contact_sheet.png` via `read_file`; repair any overlap before finishing.\n"
        )

    card_line = (
        "Autonomously inspect `references/sheets/color_cards_extended.png`, pick the best-fitting 10-12 color tonal-luxe card, and lock it via `figctl.py palette ... --select <card_id> --reason \"...\" --out checks/palette.json`."
        if card == "auto"
        else f"Lock color card **`{card}`** via `figctl.py palette ... --select {card} --reason \"...\" --out checks/palette.json` with `surface=\"auto\"`."
    )
    title_hdr = f" ({paper_title})" if paper_title else ""
    if n_figures is not None:
        count_hdr = f"**{n_figures}-figure** experimental portfolio"
        count_rule = f"Enforce **{n_figures}/{n_figures} unique archetypes**"
        inspect_phrase = f"ALL {n_figures} final 600 DPI PNGs"
    else:
        count_hdr = "experimental figure portfolio (autonomously decide the optimal figure count `N` from the paper's real evidence — never pad filler figures or artificially drop distinct core findings)"
        count_rule = "Autonomously determine the right figure count `N` from the paper's genuinely distinct quantitative claims, and enforce **N/N unique archetypes**"
        inspect_phrase = "ALL exported final 600 DPI PNGs"
    return (
        f"Produce the complete, camera-ready, fully editable {count_hdr} & EN+ZH caption package "
        f"for `{paper_id}`{title_hdr} strictly via **SkillEXPFig v9.3**.\n\n"
        f"- Skill directory (READ-ONLY — NEVER edit): `{skill_root}`\n"
        f"- Manuscript LaTeX sources (READ-ONLY): `{src_dir}`\n"
        f"- Raw experimental logs / per-item records (READ-ONLY — actively mine!): `{exp_dir}`\n"
        f"- Dedicated output directory: `{out_dir}`\n\n"
        "Mandatory v9.3 Protocol:\n"
        f"1. Read `{skill_root}/SKILL.md`, `references/agent-protocol.md`, `references/composition-workflow.md`, and inspect the 4 studio sheets under `{skill_root}/references/sheets/` (`primitives_distinctive_studio.png`, `primitives_curves_matrix.png`, `primitives_attribution_breakdown.png`, `primitives_atlas_studio.png`).\n"
        f"2. Scan `{exp_dir}` AND `{src_dir}` tables for real per-item, per-seed, or multi-slice (`>= 8`) empirical data (ZERO fabrication) to unlock distinctive statistical charts (`violin_box`, `joint_contour`, `ridgeline`, `paired_estimation`, `upset`, `volcano`, `bubble_matrix`, `parallel_profile`, `treemap`, `curve_grid`, `annotated_heatmap`, `diagnostic_curves`, `waterfall`, `tornado_delta`, `shift_span`, `editorial_slope`, `composition_ring`, `bipartite_chord`, `system_profile`, `compose_panels`).\n"
        f"3. {count_rule} (no duplicates inside the paper, no legacy 4-template boilerplate, and NEVER default every CI table to `forest_ci` — if used, always use capless `variant=\"slab\"` or `variant=\"halfeye\"`).\n"
        f"4. {card_line} Lock `PaperStyle.academic` (`STIXGeneral` serif + native `stix` math) at exact `{width_mm:g} mm` (`{width_in} in`) width, strict `1:1` or `2:1` aspect ratio, zero `FreeSans` or rotated y-axis arrows.\n"
        f"5. Export standalone `scripts/prepare_data.py`, `scripts/build_figures.py`, `data/*.csv`, `draft/`, `refined/`, final `figures/*.{{svg,pdf,png}}` + `Evidence` + EN/ZH `FigureCaption`.\n"
        f"6. Run one-shot gate: `python3 {skill_root}/scripts/figctl.py deliver --paper-dir {out_dir} --paper-id {paper_id} --width-mm {width_mm:g}` (must exit 0: 0 hazards, 0 Type-3/FreeSans, live `<text>` SVGs, `100%` data & caption verified, uniform `contact_sheet.png` + `latex_figures_block.tex` + `figure_plan.json`).\n"
        f"7. Visually inspect {inspect_phrase} and `{out_dir}/contact_sheet.png` via `read_file`, fix any defect through the script + re-run `deliver`, and finish only when clean.\n"
    )
