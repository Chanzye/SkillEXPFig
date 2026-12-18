#!/usr/bin/env python3
"""figctl — Unified CLI facade for the paper-method-figures v4 workflow.

Subcommands:
  slot     Measure/resolve print slot width and grid canvas dimensions
  pick     Query data-driven primitives, validate inspected high-res PNG sheets, and lock choices
  palette  Query, lock, verify per-paper zero-green semantic palettes, or test WCAG pair contrast
  verify   One-shot verification gate (choices + palette + visual hazards + Type-3 fonts + proof.html)
  proof    Generate draft -> refined -> final grayscale geometry stage comparison sheet
  review   Initialize or verify SHA-256 artifact-bound visual review records
  sheets   Regenerate the 5 high-resolution v4 primitive showcase sheets
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from figkit.geometry import SPANS, canvas, print_slot, proof_pages
from figkit.palette import COLOR_ROLES, choose_palette, pair_contrast, query_paper, verify_palette
from figkit.registry import RELATIONS, check_choices, query_compositions, record_choice, save_choice
from figkit.review import init_review, verify_portfolio, verify_review, write_stage_proof
from figkit.sheets import render_primitive_sheets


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
    p_slot.add_argument("--aspect", type=float, default=0.67)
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
    p_pick.add_argument("--select", help="Primitive ID or 'custom'")
    p_pick.add_argument("--inspected-sheets", nargs="+", help="High-res PNG sheet(s) opened under references/sheets/")
    p_pick.add_argument("--reason", help="Why this geometry matches the scientific finding")
    p_pick.add_argument("--rejected-notes", default="")
    p_pick.add_argument("--out", type=Path)
    p_pick.add_argument("--check", type=Path, help="Verify composition_choices.json")
    p_pick.add_argument("--figures", nargs="*", type=Path, default=[])

    # 3. palette
    p_pal = sub.add_parser("palette", help="Query, lock, verify paper palettes, or check WCAG contrast pair")
    p_pal.add_argument("--paper-id")
    p_pal.add_argument("--role", choices=COLOR_ROLES)
    p_pal.add_argument("--series", nargs="+")
    p_pal.add_argument("--hero")
    p_pal.add_argument("--reference")
    p_pal.add_argument("--indices", type=int, nargs="+")
    p_pal.add_argument("--select", metavar="PALETTE_ID")
    p_pal.add_argument("--actual", type=json.loads)
    p_pal.add_argument("--allow-green", action="store_true")
    p_pal.add_argument("--check", type=Path)
    p_pal.add_argument("--contrast", nargs=2, metavar=("FG", "BG"), help="Check WCAG contrast ratio for FG on BG")
    p_pal.add_argument("--out", type=Path)

    # 4. verify (ONE-SHOT full audit!)
    p_ver = sub.add_parser("verify", help="One-shot gate: choices + palette + visual hazards + Type-3 fonts + proof.html")
    p_ver.add_argument("svg", nargs="+", type=Path)
    p_ver.add_argument("--choices", type=Path, required=True)
    p_ver.add_argument("--palette", type=Path)
    p_ver.add_argument("--paper-id")
    p_ver.add_argument("--out-dir", type=Path, default=Path("checks"))
    p_ver.add_argument("--width-in", type=float)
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
    p_sh = sub.add_parser("sheets", help="Regenerate the 5 high-resolution v4 primitive reference PNG sheets")
    p_sh.add_argument("--out-dir", type=Path)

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
            _out_json({"slot": slot, "figsize_in": list(canvas(slot["width_in"], nrows=args.rows, ncols=args.columns, ratio=args.aspect))}, args.out)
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
                                    rejected_notes=args.rejected_notes)
                if args.out:
                    save_choice(rec, args.out)
                _out_json(rec)
            else:
                _out_json(q, args.out)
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
            q = query_paper(args.paper_id, args.role, args.series, hero=args.hero, reference=args.reference)
            if args.select:
                res = choose_palette(q, args.select, actual=args.actual, indices=args.indices, allow_green=args.allow_green)
                _out_json(res, args.out)
            else:
                _out_json(q, args.out)
            return 0

        if args.cmd == "verify":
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

    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
