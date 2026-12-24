#!/usr/bin/env python3
"""figctl — Unified CLI facade for the paper-method-figures v9.3 workflow.

Subcommands:
  slot       Measure/resolve print slot width and canonical 1:1 / 2:1 canvas dimensions
  pick       Query data-driven primitives, validate inspected high-res PNG sheets, and lock choices
  catalog    Browse the full 72-chart recipe library and 16 multi-panel composition layouts
  palette    Query, lock, verify per-paper zero-green palettes (built-in or custom color cards)
  colorcard  Inspect, validate, export JSON templates, or render visual color-card sheets (alias: swatch)
  surface    List or render visual publication substrate presets (plot-tinted / paper / white; alias: surfaces)
  caption    Write, compile (LaTeX + bilingual MD), or verify figure titles and captions (alias: captions)
  verify     One-shot verification gate (choices + palette + captions + 17 checks incl. 1:1/2:1 + data + Type-3)
  deliver    One-shot camera-ready portfolio finisher (captions + verify + font/SVG/diversity gate + contact sheet + zip)
  corpus     Multi-paper batch diversity audit + 16:9 widescreen quick-preview PDF + unified editable zip
  prompt     Emit standardized v9.3 agent execution prompt (full portfolio or surgical single-figure edit)
  proof      Generate draft -> refined -> final grayscale geometry stage comparison sheet
  review     Initialize or verify SHA-256 artifact-bound visual review records
  sheets     Regenerate the high-resolution primitive showcase sheets and built-in color card sheet
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from figkit.captions import FigureCaption, compile_captions, verify_captions, write_caption
from figkit.catalog import get_chart, get_layout, list_charts, list_layouts
from figkit.colorcard import (
    color_card_template,
    export_color_card_json,
    list_color_cards,
    list_extended_color_cards,
    load_color_card,
    load_color_cards,
    make_color_card,
    register_color_card,
    render_color_card,
    render_extended_color_cards,
    render_surface_sheet,
)
from figkit.deliver import deliver_corpus, deliver_portfolio, render_agent_prompt
from figkit.geometry import ALLOWED_ASPECTS, SPANS, canvas, print_slot, proof_pages
from figkit.palette import COLOR_ROLES, choose_palette, pair_contrast, query_paper, verify_palette
from figkit.registry import RELATIONS, check_choices, query_compositions, record_choice, save_choice
from figkit.review import init_review, verify_portfolio, verify_review, write_stage_proof
from figkit.sheets import render_primitive_sheets
from figkit.style import THEME_SURFACES, list_surfaces, resolve_surface


def _out_json(payload, out: Path | None = None) -> None:
    txt = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(txt, encoding="utf-8")
    else:
        print(txt, end="")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="figctl", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    # 1. slot
    p_slot = sub.add_parser("slot", help="Resolve print slot width (in/mm) or render manuscript proof pages")
    g_slot = p_slot.add_mutually_exclusive_group(required=True)
    g_slot.add_argument("--width", help="Declared width, e.g. 5.5in, 86mm, 396bp (PDF pt=1/72in), 504pt (TeX pt=1/72.27in)")
    g_slot.add_argument("--log", help="TeX log containing unique PMF-COLUMN / PMF-TEXT measurement")
    g_slot.add_argument("--provisional", help="Provisional draft width")
    g_slot.add_argument("--pages-pdf", help="PDF path to rasterize specific proof pages")
    p_slot.add_argument("--span", choices=SPANS, help="For --log only: select PMF-LINE, PMF-COLUMN, or PMF-TEXT")
    p_slot.add_argument("--fraction", type=float, default=1.0)
    p_slot.add_argument("--source")
    p_slot.add_argument("--rows", type=int, default=1)
    p_slot.add_argument("--columns", type=int, default=1)
    p_slot.add_argument("--aspect", choices=tuple(ALLOWED_ASPECTS), default="2:1",
                        help="Strict canonical figure aspect ratio (width:height): 1:1 or 2:1")
    p_slot.add_argument("--pages", nargs="+", type=int)
    p_slot.add_argument("--out", type=Path)

    # 2. pick
    p_pick = sub.add_parser("pick", help="Query, lock, or check figure composition choices")
    p_pick.add_argument("--list-relations", action="store_true")
    p_pick.add_argument("--paper")
    p_pick.add_argument("--fig")
    p_pick.add_argument("--relation", choices=sorted(RELATIONS))
    p_pick.add_argument("--n-groups", type=int, default=3)
    p_pick.add_argument("--n-series", type=int, default=3)
    p_pick.add_argument("--slot-width-in", type=float, default=6.875)
    p_pick.add_argument("--has-ci", action="store_true")
    p_pick.add_argument("--has-paired-flow", action="store_true")
    p_pick.add_argument("--has-denominators", action="store_true")
    p_pick.add_argument("--select", help="Primitive ID (25 built-in), any 72-chart catalog ID, or 'custom'")
    p_pick.add_argument("--layout", help="Optional multi-panel layout ID from the 16-layout library")
    p_pick.add_argument("--inspected-sheets", nargs="+", help="High-res PNG sheet(s) opened under references/sheets/")
    p_pick.add_argument("--reason", help="Why this geometry matches the scientific finding")
    p_pick.add_argument("--rejected-notes", default="")
    p_pick.add_argument("--out", type=Path)
    p_pick.add_argument("--check", type=Path, help="Verify composition_choices.json")
    p_pick.add_argument("--figures", nargs="*", type=Path, default=[])

    # 2b. catalog (browse full 72-chart & 16-layout template libraries)
    p_cat = sub.add_parser("catalog", aliases=["templates"],
                           help="Browse the full 72-chart recipe library and 16 multi-panel layouts")
    p_cat.add_argument("--list-charts", action="store_true", help="List all 72 chart recipes (filterable by --family/--query)")
    p_cat.add_argument("--list-layouts", action="store_true", help="List all 16 multi-panel composition layouts")
    p_cat.add_argument("--family", help="Filter charts by family (e.g. comparison, distribution, evaluation, systems)")
    p_cat.add_argument("--query", help="Keyword search across chart or layout names, intents, and questions")
    p_cat.add_argument("--direct-only", action="store_true", help="Only show charts with a direct first-class figkit.draw_* primitive")
    p_cat.add_argument("--chart", help="Show full contract & renderer entry point for one catalog chart ID")
    p_cat.add_argument("--layout", help="Show full specification for one multi-panel layout ID")
    p_cat.add_argument("--out", type=Path)

    # 3. palette
    p_pal = sub.add_parser("palette", help="Query, lock, verify paper palettes (built-in or custom color card), or check WCAG contrast")
    p_pal.add_argument("--paper-id")
    p_pal.add_argument("--role", choices=COLOR_ROLES)
    p_pal.add_argument("--series", nargs="+")
    p_pal.add_argument("--hero")
    p_pal.add_argument("--reference")
    p_pal.add_argument("--indices", type=int, nargs="+")
    p_pal.add_argument("--select", metavar="PALETTE_ID")
    p_pal.add_argument("--reason", default="", help="Brief justification explaining why this color card fits the paper")
    p_pal.add_argument("--color-card", type=Path, help="Path to custom color card JSON (single card or swatchbook)")
    p_pal.add_argument("--colors", help="Inline comma/space-separated #RRGGBB hex colors for a custom color card")
    p_pal.add_argument("--card-id", help="Color card ID (for --colors or selecting inside a multi-card --color-card JSON)")
    p_pal.add_argument("--actual", type=json.loads)
    p_pal.add_argument("--allow-green", action="store_true")
    p_pal.add_argument("--check", type=Path)
    p_pal.add_argument("--contrast", nargs=2, metavar=("FG", "BG"), help="Check WCAG contrast ratio for FG on BG")
    p_pal.add_argument("--out", type=Path)

    # 3b. colorcard (alias: swatch)
    p_cc = sub.add_parser("colorcard", aliases=["swatch"],
                          help="List, validate, export JSON templates, or render visual color-card sheets")
    p_cc.add_argument("--list", action="store_true", help="List built-in triads + 12 extended 10-12 color cards with audits")
    p_cc.add_argument("--extended", action="store_true", help="Select the 12 curated low-saturation 10-12 color extended cards")
    p_cc.add_argument("--all", action="store_true", help="Select all built-in color cards (triads + 12 extended 10+ cards + loaded)")
    p_cc.add_argument("--card", help="Select a single built-in or loaded card ID")
    p_cc.add_argument("--color-card", type=Path, help="Load custom color card or swatchbook JSON")
    p_cc.add_argument("--colors", help="Inline comma/space-separated #RRGGBB hex colors")
    p_cc.add_argument("--card-id", default="custom_card", help="Card ID when supplying --colors (or selecting from multi-card JSON)")
    p_cc.add_argument("--validate", action="store_true", help="Validate supplied card(s) against zero-green, 3-hue cap, and contrast checks")
    p_cc.add_argument("--template", type=Path, help="Write a clean editable custom color-card JSON template to PATH")
    p_cc.add_argument("--export-json", type=Path, help="Export selected color card(s) to JSON")
    p_cc.add_argument("--width-in", type=float, default=6.875)
    p_cc.add_argument("--aspect", choices=tuple(ALLOWED_ASPECTS), help="Force rendered color card aspect ratio: 1:1 or 2:1")
    p_cc.add_argument("--chrome", choices=("modern", "academic"), default="academic")
    p_cc.add_argument("--dpi", type=int, default=300)
    p_cc.add_argument("--allow-green", action="store_true")
    p_cc.add_argument("--out", type=Path, help="Output image/PDF/SVG path for visual color card, or JSON output for --list")

    # 3b2. surface (aliases: surfaces, backdrop)
    p_sf = sub.add_parser("surface", aliases=["surfaces", "backdrop"],
                          help="Inspect curated publication figure substrates or render a visual surface sheet")
    p_sf.add_argument("--list", action="store_true", help="List all built-in substrates and default theme pairings")
    p_sf.add_argument("--select", nargs="+", help="Specific surface ID(s) or #RRGGBB light hex tint(s)")
    p_sf.add_argument("--width-in", type=float, default=6.875)
    p_sf.add_argument("--aspect", choices=tuple(ALLOWED_ASPECTS), default="1:1")
    p_sf.add_argument("--chrome", choices=("modern", "academic"), default="academic")
    p_sf.add_argument("--dpi", type=int, default=240)
    p_sf.add_argument("--out", type=Path, help="Output image/PDF/SVG path for visual surface sheet, or JSON path")

    # 3c. caption (alias: captions)
    p_cap = sub.add_parser("caption", aliases=["captions"],
                           help="Write, compile (all_captions.tex + bilingual MD), or verify figure titles and captions")
    cap_sub = p_cap.add_subparsers(dest="cap_cmd", required=True)
    c_wr = cap_sub.add_parser("write", help="Validate and write <fig>.json, <fig>.tex, and <fig>.txt")
    c_wr.add_argument("--fig", required=True, help="Figure stem (e.g. fig1_pareto)")
    c_wr.add_argument("--title", required=True, help="Short declarative English lead-in title (bolded in LaTeX)")
    c_wr.add_argument("--caption", required=True, help="Full publication caption body (encoding, key numbers, scope)")
    c_wr.add_argument("--label", default="", help="LaTeX label (defaults to fig:<fig>)")
    c_wr.add_argument("--title-zh", default="", help="Optional Chinese review title")
    c_wr.add_argument("--caption-zh", default="", help="Optional Chinese review caption")
    c_wr.add_argument("--out-dir", type=Path, default=Path("captions"))

    c_cmp = cap_sub.add_parser("compile", help="Bundle captions into all_captions.tex and captions_bilingual.md")
    c_cmp.add_argument("--captions-dir", type=Path, default=Path("captions"))
    c_cmp.add_argument("--figures", nargs="*", help="Optional ordered figure stems/paths")
    c_cmp.add_argument("--paper-title", default="")
    c_cmp.add_argument("--out-tex", type=Path)
    c_cmp.add_argument("--out-md", type=Path)

    c_ver = cap_sub.add_parser("verify", help="Verify every supplied figure has a valid title, caption, and unique LaTeX label")
    c_ver.add_argument("svg", nargs="+", type=Path)
    c_ver.add_argument("--captions-dir", type=Path, default=Path("captions"))

    # 4. verify (ONE-SHOT full audit!)
    p_ver = sub.add_parser("verify", help="One-shot gate: choices + palette + captions + 17 checks + Type-3 fonts + proof.html")
    p_ver.add_argument("svg", nargs="+", type=Path)
    p_ver.add_argument("--choices", type=Path, required=True)
    p_ver.add_argument("--palette", type=Path)
    p_ver.add_argument("--paper-id")
    p_ver.add_argument("--out-dir", type=Path, default=Path("checks"))
    p_ver.add_argument("--width-in", type=float)
    p_ver.add_argument("--captions-dir", type=Path, help="Directory holding captions/<fig>.{json,tex,txt} (auto-detected if omitted)")
    cap_mode = p_ver.add_mutually_exclusive_group()
    cap_mode.add_argument("--require-captions", dest="require_captions", action="store_true", default=None,
                          help="Require valid title + caption for every figure (default when --require-data is active)")
    cap_mode.add_argument("--no-captions", dest="require_captions", action="store_false",
                          help="Skip mandatory caption gate (draft preview only)")
    evidence_mode = p_ver.add_mutually_exclusive_group()
    evidence_mode.add_argument("--require-data", action="store_true", default=True,
                               help="Require source-to-artist checks and zero unresolved hazards (default)")
    evidence_mode.add_argument("--visual-only", dest="require_data", action="store_false",
                               help="Draft layout check only, does not certify data")
    p_ver.add_argument("--allow-hazards", action="store_true")
    p_ver.add_argument("--allow-green", action="store_true")

    # 5. proof (draft -> refined -> final)
    p_prf = sub.add_parser("proof", help="Generate draft -> refined -> final grayscale geometry stage sheet")
    p_prf.add_argument("draft_svg", nargs="+", type=Path)
    p_prf.add_argument("--refined-dir", type=Path)
    p_prf.add_argument("--final-dir", type=Path)
    p_prf.add_argument("--choices", type=Path)
    p_prf.add_argument("--out", type=Path, required=True)

    # 6. review
    p_rev = sub.add_parser("review", help="Initialize or verify artifact-bound visual review records")
    rev_sub = p_rev.add_subparsers(dest="rev_cmd", required=True)
    r_init = rev_sub.add_parser("init")
    r_init.add_argument("--artifacts", nargs="+", required=True)
    r_init.add_argument("--geometry-reports", nargs="*", default=[])
    r_init.add_argument("--sources", nargs="*", default=[])
    r_init.add_argument("--out", type=Path, required=True)
    r_init.add_argument("--diagram", action="store_true")
    r_init.add_argument("--final-width-mm", type=float)
    r_init.add_argument("--force", action="store_true")
    r_ver = rev_sub.add_parser("verify")
    r_ver.add_argument("review_file", type=Path)
    r_ver.add_argument("--artifacts", nargs="+")

    # 7. sheets
    p_sh = sub.add_parser("sheets", help="Regenerate all high-resolution primitive & color-card reference PNG sheets")
    p_sh.add_argument("--out-dir", type=Path)

    # 8. deliver (one-shot camera-ready finisher & host gate)
    p_del = sub.add_parser("deliver", help="One-shot finisher: captions + verify + font/SVG/diversity gate + contact_sheet.png + zip")
    p_del.add_argument("--paper-dir", type=Path, required=True, help="Paper output directory containing figures/, captions/, checks/")
    p_del.add_argument("--paper-id", help="Optional paper ID (defaults to directory name)")
    p_del.add_argument("--paper-title", default="", help="Optional full manuscript title for contact sheet & figure_plan.json")
    p_del.add_argument("--width-mm", type=float, default=160.0, help="Target print width in mm (default 160 mm)")
    p_del.add_argument("--visual-only", dest="require_data", action="store_false", default=True)
    p_del.add_argument("--no-captions", dest="require_captions", action="store_false", default=True)
    p_del.add_argument("--allow-duplicate-archetypes", dest="require_unique", action="store_false", default=True)
    p_del.add_argument("--allow-modern-fonts", dest="strict_academic", action="store_false", default=True)
    p_del.add_argument("--allow-green", action="store_true")
    p_del.add_argument("--zip-out", type=Path, help="Optional path to package verified editable bundle .zip")
    p_del.add_argument("--out", type=Path, help="Optional JSON report path")

    # 9. corpus (multi-paper diversity audit + 16:9 quick-preview PDF + unified zip)
    p_cor = sub.add_parser("corpus", help="Multi-paper diversity audit + optional 16:9 quick-preview PDF & unified editable zip")
    p_cor.add_argument("--paper-dirs", nargs="+", type=Path, required=True, help="List of paper output directories")
    p_cor.add_argument("--max-share", type=float, default=0.35, help="Max paper share for any single non-custom archetype (default 0.35)")
    p_cor.add_argument("--quick-preview-pdf", type=Path, help="Optional output path for 16:9 widescreen figure-only preview PDF")
    p_cor.add_argument("--zip-out", type=Path, help="Optional output path for unified editable SVG/PDF + captions zip")
    p_cor.add_argument("--out", type=Path, help="Optional JSON report path")

    # 10. prompt (standardized v9.3 agent execution prompt generator)
    p_prm = sub.add_parser("prompt", help="Emit standardized v9.3 agent execution prompt (full portfolio or surgical edit)")
    p_prm.add_argument("--mode", choices=("portfolio", "surgical"), default="portfolio")
    p_prm.add_argument("--paper-id", required=True)
    p_prm.add_argument("--paper-title", default="")
    p_prm.add_argument("--src-dir", default="<paper_tex_dir>")
    p_prm.add_argument("--exp-dir", default="<experiments_dir_or_none>")
    p_prm.add_argument("--out-dir", default="<output_dir>")
    p_prm.add_argument("--card", default="auto", help="Color card ID or 'auto' for autonomous selection")
    p_prm.add_argument("--width-mm", type=float, default=160.0)
    p_prm.add_argument("--n-figures", type=int, default=None, help="Optional fixed figure count; omit (default) so the agent decides autonomously from paper evidence")
    p_prm.add_argument("--old-stem", default="")
    p_prm.add_argument("--new-stem", default="")
    p_prm.add_argument("--target-arch", default="")
    p_prm.add_argument("--goal", default="")
    p_prm.add_argument("--out", type=Path, help="Optional file path to write the prompt")

    args = ap.parse_args(argv)
    try:
        if args.cmd == "slot":
            if args.pages_pdf:
                if not args.pages or not args.out:
                    ap.error("--pages-pdf requires --pages and --out")
                _out_json({"rendered_pages": proof_pages(args.pages_pdf, args.pages, args.out)})
                return 0
            slot = print_slot(log=args.log, span=args.span, width=args.width, provisional=args.provisional,
                              fraction=args.fraction, source=args.source)
            w = slot["width_in"]
            _out_json({
                "slot": slot,
                "aspect": args.aspect,
                "figsize_in": list(canvas(w, nrows=args.rows, ncols=args.columns, aspect=args.aspect)),
                "allowed_sizes_in": {k: list(canvas(w, aspect=k)) for k in ALLOWED_ASPECTS},
            }, args.out)
            return 0

        if args.cmd == "pick":
            if args.list_relations:
                _out_json(RELATIONS)
                return 0
            if args.check:
                rep = check_choices(args.check, args.figures)
                _out_json(rep)
                return 0 if rep["ok"] else 1
            if not (args.paper and args.fig and args.relation):
                ap.error("pick requires --paper, --fig, and --relation (or --check / --list-relations)")
            q = query_compositions(
                args.paper, args.fig, args.relation,
                n_groups=args.n_groups, n_series=args.n_series, slot_width_in=args.slot_width_in,
                has_ci=args.has_ci, has_paired_flow=args.has_paired_flow, has_denominators=args.has_denominators,
            )
            if args.select:
                rec = record_choice(q, args.select, args.inspected_sheets or [], args.reason or "",
                                    rejected_notes=args.rejected_notes, layout=args.layout)
                if args.out:
                    save_choice(rec, args.out)
                _out_json(rec)
            else:
                _out_json(q, args.out)
            return 0

        if args.cmd in ("catalog", "templates"):
            if args.chart:
                _out_json(get_chart(args.chart), args.out)
                return 0
            if args.layout:
                _out_json(get_layout(args.layout), args.out)
                return 0
            if args.list_layouts and not args.list_charts:
                lays = list_layouts(query=args.query)
                _out_json({"ok": True, "n_layouts": len(lays), "layouts": lays}, args.out)
                return 0
            charts = list_charts(family=args.family, query=args.query, direct_only=args.direct_only)
            payload = {"ok": True, "n_charts": len(charts), "charts": charts}
            if args.list_layouts:
                lays = list_layouts(query=args.query)
                payload["n_layouts"] = len(lays)
                payload["layouts"] = lays
            _out_json(payload, args.out)
            return 0

        if args.cmd == "palette":
            if args.contrast:
                _out_json(pair_contrast(args.contrast[0], args.contrast[1]))
                return 0
            if args.check:
                rec = json.loads(args.check.read_text(encoding="utf-8"))
                pid = args.paper_id or rec.get("paper_id")
                verify_palette(rec, pid, actual=args.actual, allow_green=args.allow_green)
                _out_json({"ok": True, "paper_id": pid, "palette_id": rec["palette_id"], "green_or_teal": rec.get("green_or_teal", [])})
                return 0
            if not (args.paper_id and args.role and args.series):
                ap.error("palette requires --paper-id, --role, and --series (or --check / --contrast)")
            card_src = args.color_card if args.color_card is not None else args.colors
            q = query_paper(
                args.paper_id, args.role, args.series,
                hero=args.hero, reference=args.reference,
                color_card=card_src, card_id=args.card_id, allow_green=args.allow_green,
            )
            sel_id = args.select or (q["custom_color_card"]["id"] if (card_src is not None and args.out is not None) else None)
            if sel_id:
                res = choose_palette(q, sel_id, actual=args.actual, indices=args.indices,
                                     allow_green=args.allow_green, reason=args.reason)
                _out_json(res, args.out)
            else:
                _out_json(q, args.out)
            return 0

        if args.cmd in ("colorcard", "swatch"):
            if args.template:
                tpl = color_card_template(args.card_id or "my_paper_card")
                _out_json(tpl, args.template)
                _out_json({"ok": True, "template": str(args.template), "id": tpl["id"]})
                return 0
            loaded = []
            if args.color_card is not None:
                for cc in load_color_cards(args.color_card, allow_green=args.allow_green):
                    register_color_card(cc, allow_green=args.allow_green)
                    loaded.append(cc)
            if args.colors:
                cc = make_color_card(args.card_id, colors=args.colors, allow_green=args.allow_green)
                register_color_card(cc, allow_green=args.allow_green)
                loaded.append(cc)

            if args.card:
                selected = [load_color_card(args.card, allow_green=True if args.extended else args.allow_green)]
            elif args.extended:
                selected = list_extended_color_cards() + loaded
            elif args.all:
                selected = list_color_cards(include_custom=True, include_extended=True)
            elif loaded:
                selected = loaded
            elif args.list:
                selected = list_color_cards(include_custom=True, include_extended=True)
            else:
                selected = list_color_cards(include_custom=True, include_extended=False)

            if args.export_json:
                export_color_card_json(selected[0] if len(selected) == 1 else selected, args.export_json)

            if args.validate:
                audits = [c.audit() for c in selected]
                ok = all(a["no_green_ok"] and a["hue_cap_ok"] for a in audits)
                _out_json({"ok": ok, "n_cards": len(audits), "cards": audits},
                          args.out if (args.out and args.out.suffix.lower() == ".json") else None)
                return 0 if ok else 1

            if args.out and args.out.suffix.lower() in (".png", ".pdf", ".svg"):
                import matplotlib.pyplot as plt
                if args.extended or all(c.tier == "extended" or len(c.colors) >= 10 for c in selected):
                    res = render_extended_color_cards(
                        selected, width_in=max(args.width_in, 8.5) if len(selected) >= 6 else args.width_in,
                        aspect=args.aspect or ("1:1" if len(selected) >= 3 else "2:1"),
                        chrome=args.chrome, out_path=args.out, dpi=args.dpi,
                    )
                else:
                    res = render_color_card(
                        selected, width_in=args.width_in, aspect=args.aspect,
                        chrome=args.chrome, out_path=args.out, dpi=args.dpi,
                    )
                plt.close(res.fig)
                _out_json({
                    "ok": True,
                    "output": str(args.out),
                    "cards": res.meta["cards"],
                    "aspect": res.meta["aspect"],
                    "size_in": [res.width_in, res.height_in],
                })
                return 0

            audits = [c.audit() for c in selected]
            _out_json({"ok": True, "n_cards": len(audits), "cards": audits}, args.out)
            return 0

        if args.cmd in ("surface", "surfaces", "backdrop"):
            selected_sf = [resolve_surface(s) for s in args.select] if args.select else list_surfaces()
            if args.out and args.out.suffix.lower() in (".png", ".pdf", ".svg"):
                import matplotlib.pyplot as plt
                res = render_surface_sheet(
                    selected_sf, width_in=args.width_in, aspect=args.aspect,
                    chrome=args.chrome, out_path=args.out, dpi=args.dpi,
                )
                plt.close(res.fig)
                _out_json({
                    "ok": True,
                    "output": str(args.out),
                    "surfaces": res.meta["surfaces"],
                    "aspect": res.meta["aspect"],
                    "size_in": [res.width_in, res.height_in],
                })
                return 0
            _out_json({
                "ok": True,
                "n_surfaces": len(selected_sf),
                "theme_defaults": THEME_SURFACES,
                "surfaces": [s.to_dict() for s in selected_sf],
            }, args.out)
            return 0

        if args.cmd in ("caption", "captions"):
            if args.cap_cmd == "write":
                cap = FigureCaption(
                    figure=args.fig, title=args.title, caption=args.caption,
                    label=args.label, title_zh=args.title_zh, caption_zh=args.caption_zh,
                )
                paths = write_caption(cap, args.out_dir, strict=True)
                _out_json({
                    "ok": True, "figure": cap.figure, "label": cap.label,
                    "title": cap.title, "paths": {k: str(v) for k, v in paths.items()},
                })
                return 0
            if args.cap_cmd == "compile":
                res = compile_captions(
                    args.captions_dir, figures=args.figures, paper_title=args.paper_title,
                    out_tex=args.out_tex, out_md=args.out_md,
                )
                _out_json(res)
                return 0
            rep = verify_captions(args.svg, args.captions_dir)
            _out_json(rep)
            return 0 if rep["ok"] else 1

        if args.cmd == "verify":
            req_caps = args.require_data if args.require_captions is None else args.require_captions
            rep = verify_portfolio(
                args.svg,
                report_path=args.out_dir / "composition.json",
                gallery_path=args.out_dir / "proof.html",
                choices_path=args.choices,
                palette_path=args.palette,
                paper_id=args.paper_id,
                width_in=args.width_in,
                allow_hazards=args.allow_hazards,
                require_data=args.require_data,
                allow_green=args.allow_green,
                captions_dir=args.captions_dir,
                require_captions=req_caps,
            )
            _out_json({k: v for k, v in rep.items() if k != "figures"})
            return 0 if rep["ok"] else 1

        if args.cmd == "proof":
            out = write_stage_proof(args.draft_svg, args.out, refined_dir=args.refined_dir,
                                    final_dir=args.final_dir, choices_path=args.choices)
            _out_json({"ok": True, "proof_html": str(out)})
            return 0

        if args.cmd == "review":
            if args.rev_cmd == "init":
                p = init_review(args.artifacts, args.out, geometry_reports=args.geometry_reports,
                                sources=args.sources, diagram=args.diagram,
                                final_width_mm=args.final_width_mm, force=args.force)
                _out_json({"status": "pending", "review": str(args.out.resolve()), "artifact_count": len(p["artifacts"])})
                return 0
            rep = verify_review(args.review_file, expected_artifacts=args.artifacts)
            _out_json(rep)
            return 0 if rep["status"] == "reviewed_current" else 1

        if args.cmd == "sheets":
            written = render_primitive_sheets(args.out_dir)
            _out_json({"ok": True, "sheets": written})
            return 0

        if args.cmd == "deliver":
            rep = deliver_portfolio(
                args.paper_dir,
                paper_id=args.paper_id,
                paper_title=args.paper_title,
                width_mm=args.width_mm,
                require_data=args.require_data,
                require_captions=args.require_captions,
                require_unique_archetypes=args.require_unique,
                strict_academic_fonts=args.strict_academic,
                allow_green=args.allow_green,
                zip_out=args.zip_out,
            )
            _out_json(rep, args.out)
            return 0 if rep["ok"] else 1

        if args.cmd == "corpus":
            rep = deliver_corpus(
                args.paper_dirs,
                max_paper_share=args.max_share,
                quick_preview_pdf=args.quick_preview_pdf,
                zip_out=args.zip_out,
            )
            _out_json(rep, args.out)
            return 0 if rep["ok"] else 1

        if args.cmd == "prompt":
            text = render_agent_prompt(
                mode=args.mode,
                paper_id=args.paper_id,
                paper_title=args.paper_title,
                src_dir=args.src_dir,
                exp_dir=args.exp_dir,
                out_dir=args.out_dir,
                card=args.card,
                width_mm=args.width_mm,
                n_figures=args.n_figures,
                old_stem=args.old_stem,
                new_stem=args.new_stem,
                target_arch=args.target_arch,
                goal=args.goal,
            )
            if args.out is not None:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(text, encoding="utf-8")
                _out_json({"ok": True, "mode": args.mode, "prompt_file": str(args.out)})
            else:
                print(text, end="")
            return 0

    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
