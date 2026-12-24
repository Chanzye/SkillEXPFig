#!/usr/bin/env python3
"""Comprehensive offline verification suite for paper-method-figures v4 (figkit + figctl)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, FancyBboxPatch, Polygon, Rectangle
import numpy as np

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from figkit import (
    ALLOWED_ASPECTS,
    MUTED,
    PAPER,
    PRIMARY_SURFACES,
    PRIMITIVE_REGISTRY,
    RELATIONS,
    SURFACES,
    THEME_SURFACES,
    THEMES,
    ColorCard,
    FigureCaption,
    PaperStyle,
    RadialScale,
    SurfaceSpec,
    aggregate_ratio,
    aspect_height,
    audit_colors,
    audit_manifest,
    audit_records,
    budget_envelope,
    canvas,
    check_aspect_ratio,
    check_choices,
    choose_palette,
    color_card_template,
    compile_captions,
    composition_xy,
    draw_budget_frontier,
    draw_bump_ribbon,
    draw_distribution_stack,
    draw_dual_track,
    draw_editorial_slope,
    draw_exchange_flow,
    draw_marimekko,
    draw_metric_matrix,
    draw_nested_zoom,
    draw_radial_intervals,
    draw_rank_arcs,
    draw_shift_span,
    escape_latex_text,
    export_color_card_json,
    export_figure,
    fit_layout,
    get_color_card,
    green_swatches,
    inches,
    init_review,
    inspect_print,
    list_color_cards,
    list_surfaces,
    load_caption,
    load_color_card,
    make_color_card,
    normalize_aspect,
    observed_pareto_front,
    pair_contrast,
    print_slot,
    query_compositions,
    query_paper,
    record_choice,
    register_color_card,
    render_color_card,
    render_surface_sheet,
    resolve_figure_height,
    resolve_labels,
    resolve_surface,
    save_choice,
    scan_visual_hazards,
    selection_audit,
    verify_captions,
    verify_palette,
    verify_portfolio,
    verify_review,
    write_caption,
    write_stage_proof,
)


class StyleAndPaletteTests(unittest.TestCase):
    def test_all_default_themes_are_zero_green(self):
        for name, cols in THEMES.items():
            self.assertEqual(green_swatches(cols), [], f"Theme {name} leaked green: {cols}")
        # Six approved triads: hero/contrast/third are chromatic, every later swatch is neutral,
        # every swatch is a usable mark (>= 3:1) and text ink auto-darkens to >= 4.5:1 in the same hue.
        from figkit.style import PRIMARY_THEMES, label_ink
        from figkit.hazards import chromatic_hue_families
        self.assertEqual(len(PRIMARY_THEMES), 6)
        for pid in PRIMARY_THEMES:
            cols = THEMES[pid]
            for hx in cols[:6]:
                self.assertGreaterEqual(pair_contrast(hx, "#FFFFFF")["contrast"], 3.0, f"{pid}:{hx}")
                self.assertGreaterEqual(pair_contrast(label_ink(hx), "#FFFFFF")["contrast"], 4.5, f"ink {pid}:{hx}")
            fig = plt.figure()
            for i, c in enumerate(cols):
                fig.patches.append(plt.Rectangle((i * 0.1, 0), 0.08, 0.5, color=c, transform=fig.transFigure))
            self.assertLessEqual(len(chromatic_hue_families(fig)), 3, pid)
            plt.close(fig)
        sugs = {query_paper(f"paper_{i}", "hero", ["A", "B", "C"], hero="A")["suggested_for_paper"] for i in range(12)}
        self.assertGreaterEqual(len(sugs), 4, f"Paper suggestions lacked diversity: {sugs}")
        # Default publication style is locked to academic (STIXGeneral serif), never random coin-flipping
        st_def = PaperStyle()
        self.assertEqual(st_def.chrome, "academic")
        self.assertEqual(st_def.face, "serif")
        for i in range(6):
            self.assertEqual(query_paper(f"paper_{i}", "hero", ["A", "B"], hero="A")["suggested_venue_style"], "academic")

    def test_palette_query_lock_verify_and_no_green_gate(self):
        q = query_paper("dive", "hero", ["CTV", "SC", "FV", "VP"], hero="CTV")
        self.assertIn("navy_rust_plum", q["candidates"])
        rec = choose_palette(q, "navy_rust_plum")
        self.assertEqual(rec["green_or_teal"], [])
        self.assertTrue(verify_palette(rec, "dive"))

        # Green override must fail unless allow_green=True
        with self.assertRaises(ValueError):
            choose_palette(q, "navy_rust_plum", actual={"CTV": "#009E73", "SC": "#B84A27", "FV": "#6E459F", "VP": "#486176"})
        rec_g = choose_palette(q, "navy_rust_plum", actual={"CTV": "#009E73", "SC": "#B84A27", "FV": "#6E459F", "VP": "#486176"}, allow_green=True)
        self.assertEqual(rec_g["green_or_teal"], ["#009E73"])

    def test_contrast_and_cielab_audit(self):
        pc = pair_contrast("#1D4E89", "#FFFFFF")
        self.assertTrue(pc["text_aa_ok"])
        rep = audit_colors({"A": "#1D4E89", "B": "#B84A27", "C": "#6E459F"}, focus="A")
        self.assertEqual(rep["green_or_teal"], [])
        self.assertGreater(rep["min_contrast"], 4.5)


class HueCapTests(unittest.TestCase):
    def test_hue_overload_flagged_and_triad_passes(self):
        from figkit.hazards import scan_visual_hazards
        fig, ax = plt.subplots(figsize=(4, 2))
        for i, c in enumerate(["#1F5591", "#B84A27", "#7A459F", "#C08A2B", "#B8296B"]):
            ax.bar(i, 1 + i, color=c)
        kinds = [h["kind"] for h in scan_visual_hazards(fig)]
        self.assertIn("hue_overload", kinds)
        plt.close(fig)
        fig, ax = plt.subplots(figsize=(4, 2))
        for i, c in enumerate(["#1F5591", "#B84A27", "#7A459F", "#55606E", "#8C96A3"]):
            ax.bar(i, 1 + i, color=c)
        self.assertNotIn("hue_overload", [h["kind"] for h in scan_visual_hazards(fig)])
        plt.close(fig)


class GeometryAndAuditTests(unittest.TestCase):
    def test_slot_canvas_and_coordinate_helpers(self):
        self.assertAlmostEqual(inches("5.5in"), 5.5, places=4)
        self.assertAlmostEqual(inches("396bp"), 5.5, places=4)
        sl = print_slot(width="139.7mm")
        self.assertAlmostEqual(sl["width_in"], 5.5, places=3)
        w, h = canvas(5.5, nrows=1, ncols=2)
        self.assertEqual(w, 5.5)
        self.assertGreater(h, 1.5)
        rs = RadialScale((100.0, 100.0), 40.0, 5.0, reference=0.0)
        self.assertAlmostEqual(rs.read(*rs.xy(45.0, 3.0)), 3.0, places=6)
        self.assertEqual(budget_envelope([(10, 50), (20, 48), (20, 55), (30, 55)]), [(10, 50), (20, 55)])
        self.assertAlmostEqual(composition_xy(0, 0, 1)[1], (3 ** 0.5) / 2, places=6)

    def test_selection_audit_and_hygiene(self):
        rows = {
            "A": {"cost": 10, "acc": 50.0},
            "B": {"cost": 20, "acc": 55.0},
            "C": {"cost": 30, "acc": 52.0},
        }
        res = selection_audit(rows, ["B", "C"], scope="full", claims={"best": {"kind": "best", "metric": "acc", "direction": "max"},
                                                                       "front": {"kind": "frontier", "metric": "acc", "direction": "max", "cost": "cost"}})
        self.assertEqual(res["claims"]["best"]["status"], "unchanged")
        self.assertEqual(res["claims"]["front"]["status"], "changed")
        self.assertTrue(res["needs_review"])
        self.assertAlmostEqual(aggregate_ratio([1, 3], [2, 2]), 1.0)
        self.assertEqual(observed_pareto_front([{"x": 1, "y": 2}, {"x": 2, "y": 1}, {"x": 2, "y": 3}]), [(1.0, 2.0), (2.0, 3.0)])
        aud = audit_records([{"g": "x", "v": 1.0}, {"g": "x", "v": None}], "g", ["v"])
        self.assertTrue(aud["issues"])

    def test_layout_fit_matplotlib35_safe(self):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.0, 2.5))
        try:
            ax1.plot([0, 1], [0, 1], label="Series A")
            ax2.plot([0, 1], [1, 0], label="Series B")
            fig.legend(loc="upper center", ncol=2)
            rep = fit_layout(fig)
            self.assertIn(rep["status"], ("adjusted", "fitted", "unchanged", "preserved"))
        finally:
            plt.close(fig)

    def test_manifest_collision_detection(self):
        manifest = {
            "canvas": [200, 100],
            "objects": [
                {"id": "t1", "kind": "text", "bbox": [10, 10, 60, 22], "font_pt": 9.0},
                {"id": "t2", "kind": "text", "bbox": [50, 12, 95, 24], "font_pt": 9.0},
            ],
            "connectors": [],
        }
        rep = audit_manifest(manifest)
        self.assertTrue(len(rep["candidates"]) >= 1, rep)


class RegistryAndAntiSpaghettiTests(unittest.TestCase):
    def test_all_sheets_exist_and_no_overview(self):
        for pid, spec in PRIMITIVE_REGISTRY.items():
            self.assertTrue(spec["visual_sheets"], pid)
            for rel in spec["visual_sheets"]:
                self.assertTrue((SKILL_ROOT / rel).exists(), f"Missing sheet {rel} for {pid}")
                self.assertNotIn("overview.png", rel)
        for rel in RELATIONS:
            q = query_compositions("demo", "f1", rel, has_ci=True, has_paired_flow=True, has_denominators=True)
            self.assertTrue(q["candidates"], rel)

    def test_anti_spaghetti_and_precondition_guards(self):
        q16 = query_compositions("dive", "fig13", "multi_metric_compare", n_groups=5, n_series=16, slot_width_in=6.875)
        self.assertEqual(q16["candidates"][0]["id"], "metric_matrix")
        self.assertIn("bump_ribbon", [r["id"] for r in q16["rejected"]])
        with self.assertRaises(ValueError):
            record_choice(q16, "bump_ribbon", ["references/sheets/primitives_matrix_ribbon.png"], "Force 16 rows into spaghetti")

        q9_narrow = query_compositions("dive", "fig13n", "rank_evolution", n_groups=5, n_series=9, slot_width_in=5.5)
        self.assertIn("bump_ribbon", [r["id"] for r in q9_narrow["rejected"]])

        q_no_flow = query_compositions("demo", "f", "conserved_transition", has_paired_flow=False)
        self.assertIn("exchange_flow", [r["id"] for r in q_no_flow["rejected"]])

        q_no_den = query_compositions("demo", "f", "unequal_buckets", has_denominators=False)
        self.assertIn("marimekko", [r["id"] for r in q_no_den["rejected"]])


class PrimitivesAndHazardsTests(unittest.TestCase):
    def test_all_12_primitives_export_zero_hazards_and_type42(self):
        st = PaperStyle(theme="editorial", width_in=6.875, face="sans", chrome="editorial")
        st_col = PaperStyle(theme="rosso_corsa", width_in=3.35, face="sans", chrome="editorial")

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            cases = [
                ("p01_frontier", draw_budget_frontier(
                    [{"label": "Ours-A", "x": 11.2, "y": 54.1, "highlight": True},
                     {"label": "SC", "x": 12.3, "y": 51.4, "dy": -12},
                     {"label": "Ours-B", "x": 22.0, "y": 56.8, "highlight": True}],
                    st, references=[{"label": "Pass@1", "y": 46.2}],
                    span_bracket=(11.2, 22.0, "2.0x"), x_label="Cost", y_label="Score",
                )),
                ("p02_dual", draw_dual_track(
                    ["A", "B", "C", "D"], [74.2, 69.2, 43.2, 91.1], [0, -1, -15, -30],
                    st_col, top_label="Acc (%)", bottom_label="Delta", title="Dual track",
                )),
                ("p03_nested", draw_nested_zoom(
                    [{"label": "Visual", "value": 40.2}, {"label": "Text", "value": 31.3, "color": st.colors[0]}, {"label": "Img", "value": 28.5}],
                    1, [{"label": "3-Term", "value": 34.6}, {"label": "2-Term", "value": 30.7}, {"label": "Other", "value": 34.7}],
                    st, title="Nested breakdown",
                )),
                ("p04_marimekko", draw_marimekko(
                    [{"label": "0/8", "n": 1027, "rate": 0.0, "excluded": True, "count_label": "0/8 excl."},
                     {"label": "1/8", "n": 373, "rate": 25.2, "count_label": "25.2%"},
                     {"label": "2-3/8", "n": 508, "rate": 52.6, "count_label": "52.6%"},
                     {"label": "4-8/8", "n": 1842, "rate": 90.0, "count_label": "90.0%"}],
                    st_col, series_overlays=[{"label": "CTV", "values": [None, 25.2, 52.6, 90.0], "color": st_col.colors[0]}],
                    title="Scarcity buckets",
                )),
                ("p05_matrix", draw_metric_matrix(
                    [{"label": "Q-8B", "values": {"c": {"Ours": 11.2, "SC": 12.3}, "a": {"Ours": 80.4, "SC": 77.9}}},
                     {"label": "Q-32B", "values": {"c": {"Ours": 11.5, "SC": 13.0}, "a": {"Ours": 82.9, "SC": 79.8}}}],
                    [{"key": "c", "label": "Cost", "higher_better": False}, {"key": "a", "label": "Acc", "higher_better": True}],
                    [{"name": "Ours", "color": st.colors[0]}, {"name": "SC", "color": st.colors[1]}],
                    st, focus_series="Ours", title="Matrix",
                )),
                ("p06_bump", draw_bump_ribbon(
                    [{"label": "Cost", "higher_better": False}, {"label": "Entity"}, {"label": "E2E"}],
                    [{"id": "A", "name": "Ours", "values": [11.2, 80.4, 74.1], "focus": True, "color": st.colors[0]},
                     {"id": "B", "name": "SC", "values": [12.3, 77.9, 70.4], "color": st.colors[2]},
                     {"id": "C", "name": "FV", "values": [14.7, 78.6, 69.9], "color": st.colors[1]}],
                    st, title="Pill bump ribbon",
                )),
                ("p07_arcs", draw_rank_arcs(
                    [{"label": "A", "start_rank": 1, "end_rank": 3}, {"label": "B", "start_rank": 3, "end_rank": 1},
                     {"label": "C", "start_rank": 2, "end_rank": 2}],
                    st, title="Rank swaps",
                )),
                ("p08_slope", draw_editorial_slope(
                    [{"label": "Set A", "start": 55.7, "end": 93.0, "anchor": 67.4},
                     {"label": "Set B", "start": 95.8, "end": 94.5, "anchor": 97.7}],
                    st, anchor_label="Ref", title="Editorial slope",
                )),
                ("p09_span", draw_shift_span(
                    [{"label": "Base", "start": 59.8, "end": 91.2, "extra": 35.4},
                     {"label": "Ours", "start": 3.0, "end": 5.1, "extra": 1.2, "focus": True}],
                    st, extra_label="Extra", title="Shift span",
                )),
                ("p10_exchange", draw_exchange_flow(
                    [{"title": "Pass@1", "left_label": "Retr.", "right_label": "Ours",
                      "retained": 1130, "lost": 326, "gained": 602, "failed_twice": 1692}],
                    st, title="Exchange flow",
                )),
                ("p11_radial", draw_radial_intervals(
                    [{"label": "Left", "side": "left", "items": [{"label": "A", "low": 1.0, "estimate": 2.5, "high": 4.0, "color": st.colors[0]}]},
                     {"label": "Right", "side": "right", "items": [{"label": "B", "low": -0.5, "estimate": 1.0, "high": 2.5, "color": st.colors[1], "strong": False}]}],
                    st, vmin=-2.0, vmax=6.0, ticks=(0.0, 3.0, 6.0), center_value="1/2", metric_label="Radial CIs",
                )),
                ("p11b_radial_full", draw_radial_intervals(
                    [{"label": "Hotpot", "side": "left", "items": [{"label": "A", "low": 1.0, "estimate": 2.5, "high": 4.0, "color": st.colors[0]}]},
                     {"label": "2Wiki", "side": "left", "items": [{"label": "B", "low": -0.5, "estimate": 1.0, "high": 2.5, "color": st.colors[1], "strong": False}]},
                     {"label": "MuSiQue", "side": "right", "items": [{"label": "A", "low": 1.5, "estimate": 3.0, "high": 4.5, "color": st.colors[0]}]},
                     {"label": "Bamboogle", "side": "right", "items": [{"label": "B", "low": 0.4, "estimate": 2.0, "high": 3.6, "color": st.colors[2]}]}],
                    st, aspect="1:1", vmin=-2.0, vmax=6.0, ticks=(0.0, 3.0, 6.0),
                    semicircle=False, center_value="3 / 4", center_subtitle="CIs > 0", metric_label="Mirrored Full-Ring CIs",
                )),
                ("p12_dist", draw_distribution_stack(
                    [{"label": "A", "samples": np.random.default_rng(1).normal(100, 15, 30)},
                     {"label": "B", "samples": np.random.default_rng(2).normal(150, 20, 30)}],
                    st_col, mode="raincloud", x_label="ms", title="Raincloud",
                )),
            ]
            for stem, res in cases:
                try:
                    rep = res.export(d / stem, dpi=150)
                    self.assertTrue(rep["ok"], f"{stem} failed: hazards={rep['visual_hazards']} pdf={rep['pdf']}")
                    self.assertTrue(rep["aspect_ok"], f"{stem} violated 1:1/2:1: {rep['physical_size_in']}")
                    self.assertIn(rep["aspect"], ("1:1", "2:1"), stem)
                    self.assertEqual(rep["visual_hazard_count"], 0, f"{stem}: {rep['visual_hazards']}")
                    self.assertEqual(rep["pdf"].get("type3_fonts", []), [], f"{stem}: Type 3 font leaked!")
                    self.assertTrue(Path(rep["distribution_path"]).exists(), stem)
                    pr = inspect_print((d / stem).with_suffix(".svg"), res.width_in)
                    self.assertIsNotNone(pr["width_in"])
                finally:
                    plt.close(res.fig)

        with self.assertRaises(ValueError):
            draw_bump_ribbon(
                [{"label": "M1"}, {"label": "M2"}],
                [{"id": str(i), "name": f"E{i}", "values": [i, 11 - i]} for i in range(11)],
                st,
            )

    def test_all_8_visual_hazards_detected(self):
        # 1. text_low_contrast
        fig, ax = plt.subplots(figsize=(4, 2))
        ax.set_xlim(0, 10); ax.set_ylim(0, 4)
        ax.add_patch(FancyBboxPatch((2, 1), 3, 1.5, facecolor="#1D4E89", edgecolor="none", zorder=2))
        ax.text(3.5, 1.75, "DarkOnDark", ha="center", va="center", color="#1A2938", fontsize=9, zorder=5)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "text_low_contrast" for h in hz), hz)

        # 2. text_on_hatch
        fig, ax = plt.subplots(figsize=(4, 2))
        ax.set_xlim(0, 10); ax.set_ylim(0, 4)
        ax.add_patch(Rectangle((1, 0.5), 4, 3, facecolor="#DCE3EA", edgecolor="#4B5D70", hatch="//", zorder=2))
        ax.text(3, 2, "OnHatch", ha="center", va="center", color="#1A2938", fontsize=9, zorder=5)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "text_on_hatch" for h in hz), hz)

        # 3. text_line_crossing + 7. text_text_overlap
        fig, ax = plt.subplots(figsize=(4.5, 2.5))
        ax.plot([0, 10], [0, 10], color="#1D4E89", lw=2.0, zorder=3)
        ax.text(5, 5, "Crossed", ha="center", va="center", fontsize=9, zorder=5)
        ax.text(5.1, 5.1, "Overlap", ha="center", va="center", fontsize=9, zorder=5)
        hz = scan_visual_hazards(fig); plt.close(fig)
        kinds = {h["kind"] for h in hz}
        self.assertIn("text_line_crossing", kinds)
        self.assertIn("text_text_overlap", kinds)

        # 4. text_patch_straddle
        fig, ax = plt.subplots(figsize=(5, 3))
        ax.set_xlim(0, 100); ax.set_ylim(0, 60); ax.axis("off")
        ax.add_patch(Polygon([(40, 50), (60, 50), (90, 20), (10, 20)], closed=True, facecolor="#E8EEF5", edgecolor="#1D4E89", lw=1.0))
        ax.text(50, 35, "Very long subtitle slicing trapezoid walls cleanly", ha="center", va="center", fontsize=9, zorder=5)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "text_patch_straddle" for h in hz), hz)

        # 5. arrow_crosses_data
        fig, ax = plt.subplots(figsize=(5, 3))
        ax.plot([10, 20, 40, 80], [0.18, 0.16, 0.14, 0.13], color="#1D4E89", lw=1.8)
        ax.plot([10, 20, 40, 80], [0.12, 0.10, 0.10, 0.10], color="#B84A27", lw=2.0)
        ax.annotate("Ours", xy=(10, 0.12), xytext=(55, 0.175), arrowprops=dict(arrowstyle="-", color="#B84A27"))
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "arrow_crosses_data" for h in hz), hz)

        # 6. truncated_bar_zero
        fig, ax = plt.subplots(figsize=(4, 2.5))
        ax.bar([0, 1, 2], [95, 85, 63]); ax.set_ylim(45, 105)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "truncated_bar_zero" for h in hz), hz)

        # 8. spaghetti_crossings
        fig, ax = plt.subplots(figsize=(5.5, 4.2))
        ax.set_xlim(0, 400); ax.set_ylim(0, 300); ax.axis("off")
        ys = [20.0 + i * 16.0 for i in range(16)]
        perm = [15, 3, 12, 0, 14, 5, 11, 2, 13, 1, 9, 4, 10, 6, 8, 7]
        for i in range(16):
            ax.plot([140.0, 165.0], [ys[i], ys[perm[i]]], color="#1D4E89", lw=1.2)
            ax.plot([210.0, 235.0], [ys[perm[i]], ys[15 - i]], color="#B84A27", lw=1.2)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "spaghetti_crossings" and h["severity"] == "error" for h in hz), hz)

        # 9. text_outside_canvas
        fig, ax = plt.subplots(figsize=(4, 2))
        ax.set_xlim(0, 10); ax.set_ylim(0, 4)
        ax.text(10.5, 2.0, "Clipped right label extending far outside", ha="left", va="center", fontsize=9)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "text_outside_canvas" and h["severity"] == "error" for h in hz), hz)

    def test_v7_anti_crowding_checks_11_12_13_and_auto_dodge(self):
        # 11. text_crowding (gap < 1.6 pt between unrelated non-tick labels)
        fig, ax = plt.subplots(figsize=(5.0, 2.6))
        ax.set_xlim(0, 100); ax.set_ylim(0, 50)
        ax.text(30, 25, "Alpha", ha="right", va="center", fontsize=9)
        ax.text(30.3, 25, "Beta", ha="left", va="center", fontsize=9)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] in ("text_crowding", "text_text_overlap") for h in hz), hz)

        # 12. marker_pileup (>=3 colliding scatter markers) vs auto_dodge rescue in draw_metric_matrix
        fig, ax = plt.subplots(figsize=(5.0, 2.6))
        ax.set_xlim(0, 100); ax.set_ylim(0, 50)
        for dx in (0.0, 0.2, 0.4):
            ax.scatter([50.0 + dx], [25.0], s=32, color="#1F5591")
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "marker_pileup" and h["severity"] == "error" for h in hz), hz)

        st = PaperStyle.modern("navy_rust_plum", width_in=6.875)
        rows_tight = [
            {"label": "Backbone A", "values": {
                "m1": {"Ours": 75.0, "B1": 74.8, "B2": 74.6, "B3": 40.0},
                "m2": {"Ours": 11.2, "B1": 11.4, "B2": 11.6, "B3": 34.0},
            }},
            {"label": "Backbone B", "values": {
                "m1": {"Ours": 72.0, "B1": 71.9, "B2": 71.7, "B3": 38.0},
                "m2": {"Ours": 11.5, "B1": 11.6, "B2": 11.8, "B3": 35.0},
            }},
        ]
        metrics_t = [{"key": "m1", "label": "Acc"}, {"key": "m2", "label": "Cost", "higher_better": False}]
        series_t = [
            {"name": "Ours", "color": st.colors[0], "marker": "o", "hollow": False},
            {"name": "B1",   "color": st.colors[1], "marker": "s", "hollow": True},
            {"name": "B2",   "color": st.colors[2], "marker": "D", "hollow": True},
            {"name": "B3",   "color": "#55606E",    "marker": "^", "hollow": True},
        ]
        res_dd = draw_metric_matrix(rows_tight, metrics_t, series_t, st, focus_series="Ours", auto_dodge=True)
        hz_dd = [h for h in scan_visual_hazards(res_dd.fig, target_width_in=res_dd.width_in) if h["kind"] == "marker_pileup"]
        plt.close(res_dd.fig)
        self.assertEqual(hz_dd, [], f"auto_dodge should prevent marker_pileup: {hz_dd}")

        # 13. panel_overcrowded (>12 floating callouts inside a scatter panel)
        fig, ax = plt.subplots(figsize=(5.5, 3.0))
        ax.set_xlim(0, 100); ax.set_ylim(0, 100)
        for k in range(16):
            cx = 10 + (k % 4) * 24
            cy = 12 + (k // 4) * 24
            ax.scatter([cx], [cy], s=25, color="#1F5591")
            ax.text(cx + 2, cy + 2, f"Model-{k:02d} (82.{k}%)", fontsize=8.5)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "panel_overcrowded" and h["severity"] == "error" for h in hz), hz)

        # 14. text_spine_crossing (text sliced by visible right spine border)
        fig, ax = plt.subplots(figsize=(5.0, 2.8))
        ax.set_xlim(0, 100); ax.set_ylim(0, 50)
        ax.text(98, 25, "Label slicing right border", ha="center", va="center", fontsize=9)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "text_spine_crossing" and h["severity"] == "error" for h in hz), hz)

        # 15. text_marker_overlap (floating label touching/clipping a scatter marker)
        fig, ax = plt.subplots(figsize=(5.0, 2.8))
        ax.set_xlim(0, 100); ax.set_ylim(0, 50)
        ax.scatter([50], [25], s=36, color="#1F5591")
        ax.text(50, 25.5, "68.8", ha="center", va="bottom", fontsize=9)
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "text_marker_overlap" and h["severity"] == "error" for h in hz), hz)

        # 12b. 2-marker overlap caught cleanly
        fig, ax = plt.subplots(figsize=(5.0, 2.8))
        ax.set_xlim(0, 100); ax.set_ylim(0, 50)
        ax.scatter([40], [25], s=40, color="#1F5591")
        ax.scatter([40.3], [25], s=40, color="#B84A27")
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "marker_pileup" and h["severity"] == "error" for h in hz), hz)

        # 16. leader_crosses_text (leader line slicing through another label)
        fig, ax = plt.subplots(figsize=(5.0, 2.8))
        ax.set_xlim(0, 100); ax.set_ylim(0, 50)
        ax.scatter([80], [10], s=30, color="#1F5591")
        ax.text(50, 25, "Obstacle label text", ha="center", va="center", fontsize=9)
        ax.annotate("Callout", xy=(80, 10), xytext=(20, 40), fontsize=9,
                    arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.6))
        hz = scan_visual_hazards(fig); plt.close(fig)
        self.assertTrue(any(h["kind"] == "leader_crosses_text" and h["severity"] == "error" for h in hz), hz)


class UnifiedCLITests(unittest.TestCase):
    def test_figctl_end_to_end_pipeline(self):
        cli = [sys.executable, str(SCRIPTS_DIR / "figctl.py")]
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # 1. slot
            r = subprocess.run(cli + ["slot", "--width", "5.5in"], capture_output=True, text=True, check=True)
            self.assertAlmostEqual(json.loads(r.stdout)["slot"]["width_in"], 5.5)

            # 2. pick
            choices = d / "checks/composition_choices.json"
            subprocess.run(cli + [
                "pick", "--paper", "demo", "--fig", "fig1", "--relation", "multi_metric_compare",
                "--n-series", "16", "--slot-width-in", "5.5",
                "--select", "metric_matrix",
                "--inspected-sheets", "references/sheets/primitives_matrix_ribbon.png",
                "--reason", "Two-factor 4x4x5 diagnostics unfold cleanly into aligned unclipped matrix.",
                "--out", str(choices),
            ], capture_output=True, text=True, check=True)

            # 3. palette
            pal_path = d / "checks/palette.json"
            subprocess.run(cli + [
                "palette", "--paper-id", "demo", "--role", "hero", "--series", "Ours", "SC",
                "--hero", "Ours", "--select", "navy_rust_plum", "--out", str(pal_path),
            ], capture_output=True, text=True, check=True)

            # 4. export clean figure + draft
            st = PaperStyle("editorial", 5.5)
            res = draw_metric_matrix(
                [{"label": "B1", "values": {"m1": {"Ours": 80, "SC": 75}, "m2": {"Ours": 11, "SC": 14}}}],
                [{"key": "m1", "label": "Acc"}, {"key": "m2", "label": "Cost", "higher_better": False}],
                [{"name": "Ours", "color": st.colors[0]}, {"name": "SC", "color": st.colors[1]}],
                st, focus_series="Ours",
            )
            try:
                from figkit.evidence import Evidence, matrix_rows
                source = d / "matrix.csv"
                source.write_text("id,value\nB1|m1|Ours,80\nB1|m1|SC,75\nB1|m2|Ours,11\nB1|m2|SC,14\n")
                ev = Evidence(source, ("value",), lambda fig: matrix_rows(res.axes), "All demo cells")
                res.export(d / "figures/fig1", dpi=150, evidence=ev)
                res.export(d / "draft/fig1", dpi=100, formats=("svg",))
            finally:
                plt.close(res.fig)

            # 5. verify MUST fail when captions are missing under strict mode!
            rv_missing = subprocess.run(cli + [
                "verify", str(d / "figures/fig1.svg"),
                "--choices", str(choices), "--palette", str(pal_path),
                "--paper-id", "demo", "--out-dir", str(d / "checks"),
            ], capture_output=True, text=True)
            self.assertEqual(rv_missing.returncode, 1)

            # 5b. write title + caption via CLI and compile -> verify passes (exit 0!)
            subprocess.run(cli + [
                "caption", "write", "--fig", "fig1",
                "--title", "Accuracy and cost across two methods",
                "--caption", (
                    "Filled circles mark Ours and open squares mark SC on backbone B1 across two aligned columns. "
                    "Farther right is better in both columns, with cost reversed. Ours reaches 80% accuracy at 11 units "
                    "compared with 75% at 14 units for SC across all evaluated cells."
                ),
                "--title-zh", "两种方法在准确率与成本上的对比",
                "--caption-zh", "实心圆表示 Ours，空心方框表示 SC，在两列指标中越靠右越好。",
                "--out-dir", str(d / "captions"),
            ], capture_output=True, text=True, check=True)
            r_cmp = subprocess.run(cli + [
                "caption", "compile", "--captions-dir", str(d / "captions"),
                "--paper-title", "Demo Paper",
            ], capture_output=True, text=True, check=True)
            self.assertTrue(json.loads(r_cmp.stdout)["ok"])
            self.assertTrue((d / "captions/all_captions.tex").is_file())
            self.assertTrue((d / "captions/captions_bilingual.md").is_file())

            rv = subprocess.run(cli + [
                "verify", str(d / "figures/fig1.svg"),
                "--choices", str(choices), "--palette", str(pal_path),
                "--captions-dir", str(d / "captions"),
                "--paper-id", "demo", "--out-dir", str(d / "checks"),
            ], capture_output=True, text=True, check=True)
            vdata = json.loads(rv.stdout)
            self.assertTrue(vdata["ok"], vdata)
            self.assertTrue(vdata["data_checked"])
            self.assertTrue(vdata["captions_checked"])
            self.assertEqual(vdata["total_visual_hazards"], 0)
            self.assertTrue((d / "checks/proof.html").exists())
            self.assertIn("Accuracy and cost across two methods.", (d / "checks/proof.html").read_text(encoding="utf-8"))

            # 6. proof (stages.html)
            subprocess.run(cli + [
                "proof", str(d / "draft/fig1.svg"), "--final-dir", str(d / "figures"),
                "--choices", str(choices), "--out", str(d / "checks/stages.html"),
            ], capture_output=True, text=True, check=True)
            self.assertTrue((d / "checks/stages.html").exists())

            # 7. review init -> populate -> verify
            rev_path = d / "checks/fig1.review.json"
            subprocess.run(cli + [
                "review", "init", "--artifacts", str(d / "figures/fig1.png"),
                "--geometry-reports", str(d / "figures/fig1.geometry_report.json"),
                "--out", str(rev_path),
            ], capture_output=True, text=True, check=True)
            # Pending review must fail verify (exit 1)
            r_pend = subprocess.run(cli + ["review", "verify", str(rev_path)], capture_output=True, text=True)
            self.assertEqual(r_pend.returncode, 1)
            # Fill review -> verify passes (exit 0)
            doc = json.loads(rev_path.read_text(encoding="utf-8"))
            doc["status"] = "reviewed"
            doc["reviewer"] = {"identity": "test", "notes": "Inspected 1:1 print PNG."}
            for art in doc["artifacts"]:
                art["review"]["outcome"] = "accepted"
                art["review"]["notes"] = "Crisp aligned matrix, zero collisions."
                for ck in art["review"]["checks"].values():
                    ck["outcome"] = "accepted"
                    ck["notes"] = "Verified."
            rev_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
            r_ok = subprocess.run(cli + ["review", "verify", str(rev_path)], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r_ok.stdout)["status"], "reviewed_current")


class ColorCardAndAspectTests(unittest.TestCase):
    def test_strict_aspect_ratio_enforcement(self):
        self.assertEqual(normalize_aspect("1:1"), ("1:1", 1.0))
        self.assertEqual(normalize_aspect("2:1"), ("2:1", 2.0))
        self.assertEqual(normalize_aspect("1：1"), ("1:1", 1.0))
        self.assertEqual(normalize_aspect("2：1"), ("2:1", 2.0))
        self.assertAlmostEqual(aspect_height(6.875, "2:1"), 3.4375, places=4)
        self.assertAlmostEqual(aspect_height(6.875, "1:1"), 6.875, places=4)
        self.assertEqual(canvas(6.0, aspect="1:1"), (6.0, 6.0))
        self.assertEqual(canvas(6.0, aspect="2:1"), (6.0, 3.0))
        for bad in ("4:3", "16:9", "3:2", 0.67, 1.5):
            with self.assertRaises(ValueError):
                normalize_aspect(bad)
        with self.assertRaises(ValueError):
            PaperStyle.modern(width_in=6.875, aspect="4:3")
        st = PaperStyle.modern(width_in=6.875, aspect="2:1")
        with self.assertRaises(ValueError):
            draw_budget_frontier([{"label": "A", "x": 1.0, "y": 2.0}], st, height_in=3.90)

        # Check 17 catches non-canonical raw Matplotlib figures and passes 1:1 and 2:1
        fig, ax = plt.subplots(figsize=(5.0, 3.0))
        ax.plot([0, 1], [0, 1])
        hz = scan_visual_hazards(fig)
        plt.close(fig)
        self.assertIn("aspect_ratio_violation", {h["kind"] for h in hz})

        for sz in ((4.0, 4.0), (6.0, 3.0)):
            fig, ax = plt.subplots(figsize=sz)
            ax.plot([0, 1], [0, 1])
            hz = scan_visual_hazards(fig)
            plt.close(fig)
            self.assertNotIn("aspect_ratio_violation", {h["kind"] for h in hz})

        # verify_portfolio hard-blocks an SVG with non-canonical aspect ratio
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            fig, ax = plt.subplots(figsize=(5.0, 3.0))
            ax.plot([0, 1], [0, 1])
            rep = export_figure(fig, d / "bad_ratio", dpi=100, formats=("svg",))
            plt.close(fig)
            self.assertFalse(rep["aspect_ok"])
            self.assertFalse(rep["ok"])
            vrep = verify_portfolio(
                [d / "bad_ratio.svg"],
                report_path=d / "comp.json",
                gallery_path=d / "proof.html",
                require_data=False,
                allow_hazards=True,
            )
            self.assertFalse(vrep["ok"])
            self.assertTrue(any("1:1 or 2:1" in e for e in vrep["errors"]), vrep["errors"])

    def test_color_card_api_and_cli(self):
        cards = list_color_cards(include_custom=False)
        self.assertEqual(len(cards), 6)
        for c in cards:
            aud = c.audit()
            self.assertTrue(aud["no_green_ok"], c.id)
            self.assertTrue(aud["hue_cap_ok"], c.id)
            self.assertGreaterEqual(aud["min_contrast"], 2.7, c.id)
            for slot_info in aud["text_inks"].values():
                self.assertGreaterEqual(slot_info["text_contrast"], 4.5, f"{c.id}:{slot_info}")

        # Custom card rejects green unless allowed, rejects >3 chromatic hues
        with self.assertRaises(ValueError):
            make_color_card("bad_green", ["#009E73", "#B84A27", "#7A459F"])
        with self.assertRaises(ValueError):
            make_color_card("too_many_hues", ["#1F5591", "#B84A27", "#7A459F", "#C08A2B"])
        cc = make_color_card("lab_royal", hero="#1B4965", contrast="#C8553D", third="#6D597A",
                             mood="Deep royal + terracotta + plum")
        self.assertEqual(len(cc.colors), 7)
        self.assertTrue(cc.audit()["no_green_ok"])

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            card_json = d / "lab_royal.json"
            export_color_card_json(cc, card_json)
            loaded = load_color_card(card_json)
            self.assertEqual(loaded.colors, cc.colors)

            # PaperStyle.from_color_card + draw_budget_frontier + zero hazards
            st = PaperStyle.from_color_card(card_json, width_in=6.875, aspect="2:1", chrome="modern")
            self.assertEqual(st.colors[0], "#1B4965")
            res = draw_budget_frontier(
                [{"id": "a", "label": "Ours", "x": 10.0, "y": 80.0, "highlight": True},
                 {"id": "b", "label": "Base", "x": 30.0, "y": 70.0}],
                st, aspect="2:1",
            )
            try:
                rep = res.export(d / "custom_card_fig", dpi=120)
                self.assertTrue(rep["ok"], rep["visual_hazards"])
                self.assertEqual(rep["aspect"], "2:1")
            finally:
                plt.close(res.fig)

            # Visual color card rendering (both 1:1 multi-card and 2:1 single card) with 0 hazards
            for arg_cards, exp_ar in ((None, "1:1"), (cc, "2:1")):
                r_cc = render_color_card(arg_cards, width_in=6.875, out_path=d / f"card_{exp_ar.replace(':', 'x')}.png", dpi=120)
                try:
                    hz = scan_visual_hazards(r_cc.fig, target_width_in=r_cc.width_in)
                    self.assertEqual(hz, [], f"render_color_card ({exp_ar}) hazards: {hz}")
                    self.assertEqual(r_cc.meta["aspect"], exp_ar)
                finally:
                    plt.close(r_cc.fig)

            # CLI: colorcard (and swatch alias) + palette --color-card + verify_palette
            cli = [sys.executable, str(SCRIPTS_DIR / "figctl.py")]
            r_tpl = subprocess.run(cli + ["colorcard", "--template", str(d / "tpl.json"), "--card-id", "my_card"],
                                   capture_output=True, text=True, check=True)
            self.assertTrue(json.loads(r_tpl.stdout)["ok"])
            r_val = subprocess.run(cli + ["swatch", "--color-card", str(d / "tpl.json"), "--validate"],
                                   capture_output=True, text=True, check=True)
            self.assertTrue(json.loads(r_val.stdout)["ok"])
            r_img = subprocess.run(cli + ["colorcard", "--color-card", str(card_json), "--aspect", "2:1",
                                          "--out", str(d / "cli_card.png")],
                                   capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r_img.stdout)["aspect"], "2:1")
            self.assertTrue((d / "cli_card.png").is_file())

            # palette lock + re-verify using custom color card across separate CLI invocations
            pal_file = d / "custom_palette.json"
            subprocess.run(cli + [
                "palette", "--paper-id", "custom_paper", "--role", "hero",
                "--series", "Ours", "Base", "Abl", "--hero", "Ours",
                "--color-card", str(card_json), "--select", "lab_royal",
                "--out", str(pal_file),
            ], capture_output=True, text=True, check=True)
            r_chk = subprocess.run(cli + ["palette", "--check", str(pal_file)],
                                   capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r_chk.stdout)["palette_id"], "lab_royal")

            # slot enforces strict 1:1 and 2:1
            r_s1 = subprocess.run(cli + ["slot", "--width", "6.0in", "--aspect", "1:1"],
                                  capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r_s1.stdout)["figsize_in"], [6.0, 6.0])
            r_s2 = subprocess.run(cli + ["slot", "--width", "6.0in", "--aspect", "2:1"],
                                  capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r_s2.stdout)["figsize_in"], [6.0, 3.0])
            r_bad = subprocess.run(cli + ["slot", "--width", "6.0in", "--aspect", "0.67"],
                                   capture_output=True, text=True)
            self.assertNotEqual(r_bad.returncode, 0)

    def test_resolve_labels_log_scale_annotation(self):
        fig, ax = plt.subplots(figsize=(6.0, 3.0))
        ax.set_xscale("log")
        ax.set_xlim(1.0, 1000.0)
        ax.set_ylim(0.0, 100.0)
        ax.scatter([10.0], [50.0], s=36, color="#1F5591")
        ax.annotate("Tight", xy=(10.0, 50.0), xytext=(0, 1), textcoords="offset points", ha="center", va="bottom")
        moves = resolve_labels(fig, 6.0)
        hz = scan_visual_hazards(fig, target_width_in=6.0)
        plt.close(fig)
        self.assertTrue(moves)
        self.assertNotIn("text_marker_overlap", {h["kind"] for h in hz})

    def test_titles_and_captions_api_and_cli(self):
        # LaTeX escaping preserves math `$...$` and existing `\%` while escaping bare `%` and `&`
        self.assertEqual(
            escape_latex_text(r"Gain is 12.5% (95\% CI) for A & B with $n = 450$ cases."),
            r"Gain is 12.5\% (95\% CI) for A \& B with $n = 450$ cases.",
        )

        # Reject missing/short title, short caption, placeholder text
        bad_todo = FigureCaption(
            figure="fig1", title="Valid declarative title",
            caption="TODO replace this placeholder text with real quantitative findings and denominators across all evaluated runs.",
        )
        self.assertTrue(bad_todo.validate())
        bad_short = FigureCaption(figure="fig1", title="One", caption="Too short.")
        self.assertGreaterEqual(len(bad_short.validate()), 2)

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            st = PaperStyle.modern("navy_rust_plum", width_in=6.875, aspect="2:1")
            res = draw_budget_frontier(
                [{"id": "a", "label": "Ours", "x": 10.0, "y": 88.5, "highlight": True},
                 {"id": "b", "label": "Base", "x": 30.0, "y": 74.2}],
                st, aspect="2:1",
            )
            cap1 = FigureCaption(
                figure="fig1_frontier",
                label="fig:frontier",
                title="Accuracy and token cost on benchmark A",
                caption=(
                    "The star marks Ours and the circle marks Base across 500 test queries on one H100. "
                    "Ours achieves 88.5% accuracy at 10.0 tokens versus 74.2% at 30.0 tokens for Base, "
                    "forming the observed Pareto frontier across all comparable systems."
                ),
                title_zh="基准 A 上的准确率与 Token 成本",
                caption_zh="星号表示 Ours，圆点表示 Base（500 条测试样本）。",
            )
            try:
                rep = res.export(d / "figures/fig1_frontier", dpi=120, caption=cap1)
                self.assertEqual(rep["caption"]["status"], "written")
                tex_p = d / "captions/fig1_frontier.tex"
                self.assertTrue(tex_p.is_file())
                tex_s = tex_p.read_text(encoding="utf-8")
                self.assertIn(r"\caption{\textbf{Accuracy and token cost on benchmark A.}", tex_s)
                self.assertIn(r"88.5\%", tex_s)
                self.assertIn(r"\label{fig:frontier}", tex_s)
            finally:
                plt.close(res.fig)

            # Fallback loader parses hand-written .tex captions too
            (d / "captions/fig2_manual.tex").write_text(
                "\\caption{\\textbf{Manual LaTeX caption test.} Bars compare accuracy across four backbones with 1,000 test items each, showing consistent gains over the baseline.}\n"
                "\\label{fig:manual}\n",
                encoding="utf-8",
            )
            loaded2 = load_caption(d / "captions", "fig2_manual")
            self.assertEqual(loaded2.title, "Manual LaTeX caption test.")
            self.assertEqual(loaded2.label, "fig:manual")
            self.assertEqual(loaded2.validate(), [])

            # Duplicate label detection fails compile_captions and verify_captions
            write_caption(
                FigureCaption(
                    figure="fig3_dup", label="fig:frontier",
                    title="Duplicate label test case",
                    caption="Open and filled circles show paired accuracy across 400 test cases on two models with exact source counts and units.",
                ),
                d / "captions",
            )
            with self.assertRaisesRegex(ValueError, "Duplicate LaTeX label"):
                compile_captions(d / "captions")
            (d / "captions/fig3_dup.json").unlink()
            (d / "captions/fig3_dup.tex").unlink()
            (d / "captions/fig3_dup.txt").unlink()

            # Clean compile produces all_captions.tex and captions_bilingual.md
            bundled = compile_captions(d / "captions", paper_title="Test Study")
            self.assertEqual(bundled["n_captions"], 2)
            self.assertIn("fig:frontier", Path(bundled["all_captions_tex"]).read_text(encoding="utf-8"))
            self.assertIn("基准 A 上的准确率与 Token 成本", Path(bundled["captions_bilingual_md"]).read_text(encoding="utf-8"))

            # verify_captions passes for covered SVG and fails for missing one
            v_ok = verify_captions([d / "figures/fig1_frontier.svg"], d / "captions")
            self.assertTrue(v_ok["ok"], v_ok)
            v_miss = verify_captions([d / "figures/fig1_frontier.svg", d / "figures/fig9_missing.svg"], d / "captions")
            self.assertFalse(v_miss["ok"])

    def test_surfaces_api_cli_and_modes(self):
        # Every built-in theme maps automatically to a luminous opposite-hue aurora gradient
        self.assertEqual(
            PRIMARY_SURFACES,
            ("sky_blush_aurora", "rose_petal", "peach_sunrise", "crystal_sky", "lilac_aurora", "champagne_rose"),
        )
        for sf_id in PRIMARY_SURFACES:
            sf_obj = SURFACES[sf_id]
            self.assertTrue(sf_obj.has_gradient, sf_id)
            self.assertEqual(sf_obj.gradient, "aurora", sf_id)
            self.assertTrue(sf_obj.axes_bg_top_right, sf_id)
            self.assertEqual(sf_obj.axes_bg_bottom, "#FFFFFF", sf_id)
        for pid in ("navy_rust_plum", "indigo_amber_rose", "prussian_ochre_brick",
                    "plum_coral_mist", "cobalt_tangerine_graphite", "rosso_corsa"):
            st = PaperStyle.modern(theme=pid, width_in=6.875)
            self.assertEqual(st.surface, THEME_SURFACES[pid])
            self.assertEqual(st.canvas_bg, "#FFFFFF")
            self.assertNotEqual(st.plot_bg, "#FFFFFF")
            self.assertTrue(st.is_tinted_plot)
            for hx in st.colors[:3]:
                self.assertGreaterEqual(pair_contrast(hx, st.plot_bg)["contrast"], 2.7, f"{pid}:{hx} on {st.plot_bg}")
                self.assertGreaterEqual(pair_contrast(st.text("label", color=hx)["color"], st.plot_bg)["contrast"], 4.5)

        # Reject dark or green custom surface hexes; accept light custom hex
        with self.assertRaises(ValueError):
            resolve_surface("#222222")
        with self.assertRaises(ValueError):
            resolve_surface("#E4F5E8")
        sf_custom = resolve_surface("#F3EFE8")
        self.assertEqual(sf_custom.axes_bg_top, "#F3EFE8")
        self.assertEqual(sf_custom.axes_bg_bottom, "#FFFFFF")
        self.assertTrue(sf_custom.has_gradient)

        # ColorCard with explicit surface propagates through PaperStyle.from_color_card
        cc = make_color_card("warm_lab", hero="#1B4965", contrast="#C8553D", third="#6D597A", surface="champagne_rose")
        st_cc = PaperStyle.from_color_card(cc, width_in=6.875)
        self.assertEqual(st_cc.surface, "champagne_rose")
        self.assertEqual(st_cc.plot_bg, SURFACES["champagne_rose"].axes_bg)

        # All 6 luminous aurora presets + editorial paper + custom hex + white render with 0 hazards
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for sf_name in ("sky_blush_aurora", "rose_petal", "peach_sunrise", "crystal_sky",
                            "lilac_aurora", "champagne_rose", "editorial_aurora", "editorial_blush", "white", "#F4F1EC"):
                st = PaperStyle.modern("navy_rust_plum", width_in=6.875, surface=sf_name)
                res_f = draw_budget_frontier(
                    [{"id": "a", "label": "Ours", "x": 10.0, "y": 86.0, "highlight": True},
                     {"id": "b", "label": "Base", "x": 28.0, "y": 74.0}],
                    st, scope_note="N = 500",
                )
                try:
                    rep = res_f.export(d / f"front_{st.surface}", dpi=100, formats=("png", "svg"))
                    self.assertTrue(rep["ok"], f"{sf_name}: {rep['visual_hazards']}")
                    self.assertEqual(rep["visual_hazard_count"], 0, f"{sf_name}: {rep['visual_hazards']}")
                finally:
                    plt.close(res_f.fig)

            # Render visual surface gallery + verify 0 hazards
            r_sf = render_surface_sheet(None, width_in=6.875, out_path=d / "surfaces.png", dpi=120)
            try:
                hz = scan_visual_hazards(r_sf.fig, target_width_in=r_sf.width_in)
                self.assertEqual(hz, [], f"render_surface_sheet hazards: {hz}")
            finally:
                plt.close(r_sf.fig)

            # CLI: figctl.py surface --list and --out
            cli = [sys.executable, str(SCRIPTS_DIR / "figctl.py")]
            r_ls = subprocess.run(cli + ["surface", "--list"], capture_output=True, text=True, check=True)
            data_ls = json.loads(r_ls.stdout)
            self.assertTrue(data_ls["ok"])
            self.assertEqual(data_ls["n_surfaces"], len(list_surfaces()))
            r_img = subprocess.run(cli + ["surfaces", "--out", str(d / "cli_surfaces.png")], capture_output=True, text=True, check=True)
            self.assertTrue(json.loads(r_img.stdout)["ok"])
            self.assertTrue((d / "cli_surfaces.png").is_file())

    def test_extended_10plus_color_cards_autonomous_flow(self):
        from figkit import EXTENDED_COLOR_CARDS, list_extended_color_cards, render_extended_color_cards
        from figkit.style import label_ink
        ext = list_extended_color_cards()
        self.assertEqual(len(ext), 12)
        for cc in ext:
            self.assertGreaterEqual(len(cc.colors), 10, cc.id)
            self.assertEqual(cc.tier, "extended", cc.id)
            aud = cc.audit()
            self.assertTrue(aud["no_green_ok"], cc.id)
            self.assertTrue(aud["hue_cap_ok"], cc.id)
            self.assertGreaterEqual(pair_contrast(cc.hero, cc.surface_spec.axes_bg_top)["contrast"], 5.0, cc.id)
            for slot_info in aud["text_inks"].values():
                self.assertGreaterEqual(slot_info["text_contrast"], 4.5, f"{cc.id}:{slot_info}")

        # Regression: muted chromatic ink (chroma ~0.12-0.145) preserves same hue rather than snapping to black
        ink_muted = label_ink("#817799", on="#FCEEF4")
        self.assertNotEqual(ink_muted, "#18181B")
        self.assertGreaterEqual(pair_contrast(ink_muted, "#FCEEF4")["contrast"], 4.5)

        # Autonomous selection via query_paper -> choose_palette(--reason) -> verify_palette -> PaperStyle
        series_8 = ["Ours", "RivalA", "RivalB", "RivalC", "RivalD", "RivalE", "RivalF", "RivalG"]
        q = query_paper("autoselect_study", "hero", series_8, hero="Ours")
        self.assertIn("burgundy_slate", q["candidates"])
        self.assertIn("indigo_lilac", q["candidates"])
        self.assertIn("glacier_teal", q["candidates"])
        self.assertNotIn("navy_rust_plum", q["candidates"])  # 7-slot triad skipped cleanly for 8 series!
        rec = choose_palette(q, "burgundy_slate", reason="Tonal-luxe zero-green burgundy-slate 12-color card for 8 arms")
        self.assertEqual(rec["selection_reason"], "Tonal-luxe zero-green burgundy-slate 12-color card for 8 arms")
        self.assertTrue(verify_palette(rec, "autoselect_study"))

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # Render extended 12-card visual sheet with 0 hazards
            r_ext = render_extended_color_cards(None, width_in=9.0, aspect="1:1", out_path=d / "ext_cards.png", dpi=140)
            try:
                hz = scan_visual_hazards(r_ext.fig, target_width_in=r_ext.width_in)
                self.assertEqual(hz, [], f"render_extended_color_cards hazards: {hz}")
            finally:
                plt.close(r_ext.fig)

            # PaperStyle.modern & from_color_card both accept extended 10+ cards & export multi-series with 0 hazards
            for cid in ("burgundy_slate", "indigo_lilac", "glacier_teal", "cns_coral_slate"):
                st = PaperStyle.modern(theme=cid, width_in=6.875, aspect="2:1")
                self.assertEqual(len(st.colors), len(EXTENDED_COLOR_CARDS[cid].colors))
                self.assertEqual(st.surface, EXTENDED_COLOR_CARDS[cid].surface_spec.id)
                res_mm = draw_metric_matrix(
                    [{"label": "Bench A", "values": {"m1": {"S0": 82, "S1": 78, "S2": 75, "S3": 71, "S4": 68},
                                                     "m2": {"S0": 91, "S1": 87, "S2": 84, "S3": 80, "S4": 77}}}],
                    [{"key": "m1", "label": "Metric 1", "higher_better": True},
                     {"key": "m2", "label": "Metric 2", "higher_better": True}],
                    [{"name": f"S{i}", "color": st.colors[i], "marker": ["o", "s", "D", "^", "v"][i], "hollow": i > 0}
                     for i in range(5)],
                    st, focus_series="S0",
                )
                try:
                    rep = res_mm.export(d / f"mm_{cid}", dpi=120, formats=("png", "svg"))
                    self.assertTrue(rep["ok"], f"{cid}: {rep['visual_hazards']}")
                    self.assertEqual(rep["visual_hazard_count"], 0, f"{cid}: {rep['visual_hazards']}")
                finally:
                    plt.close(res_mm.fig)

            # CLI: colorcard --extended + palette --select <extended> --reason + palette --check
            cli = [sys.executable, str(SCRIPTS_DIR / "figctl.py")]
            r_ls = subprocess.run(cli + ["colorcard", "--list", "--extended"], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r_ls.stdout)["n_cards"], 12)
            pal_p = d / "ext_pal.json"
            subprocess.run(cli + [
                "palette", "--paper-id", "autoselect_cli", "--role", "hero",
                "--series", *series_8, "--hero", "Ours",
                "--select", "indigo_lilac",
                "--reason", "Rational tonal-luxe indigo-lilac 12-color palette for 8-arm study",
                "--out", str(pal_p),
            ], capture_output=True, text=True, check=True)
            r_chk = subprocess.run(cli + ["palette", "--check", str(pal_p)], capture_output=True, text=True, check=True)
            self.assertTrue(json.loads(r_chk.stdout)["ok"])


class FullCatalogAndV9PrimitivesTests(unittest.TestCase):
    def test_72_chart_and_16_layout_catalog_and_cli(self):
        from figkit import (
            binary_curves,
            calibration_bins,
            empirical_curve,
            get_chart,
            get_layout,
            kaplan_meier,
            list_charts,
            list_layouts,
            performance_profile,
            roofline_bound,
            ternary_coordinates,
            waterfall_positions,
        )
        charts = list_charts()
        layouts = list_layouts()
        self.assertEqual(len(charts), 72)
        self.assertEqual(len(layouts), 16)
        self.assertEqual(len(PRIMITIVE_REGISTRY), 32)
        self.assertEqual(get_chart("heatmap")["mapped_primitive_id"], "annotated_heatmap")
        self.assertEqual(get_chart("violin")["mapped_primitive_id"], "violin_box")
        self.assertEqual(get_chart("upset")["mapped_primitive_id"], "upset")
        self.assertEqual(get_chart("qq")["figkit_primitive"], "figkit.compose_panels")
        self.assertIn("construction", get_layout("marginals"))

        # Scientific kernels sanity
        xk, yk = empirical_curve([1.0, 2.0, 2.0, 4.0])
        self.assertEqual(list(xk), [1.0, 2.0, 4.0])
        self.assertAlmostEqual(yk[-1], 1.0)
        bc = binary_curves([0, 1, 0, 1], [0.1, 0.9, 0.4, 0.8])
        self.assertAlmostEqual(bc["tpr"][-1], 1.0)
        cb = calibration_bins([0, 1, 1, 0], [0.1, 0.9, 0.8, 0.2], [0.0, 0.5, 1.0])
        self.assertEqual(cb["count"].sum(), 4)
        pp = performance_profile([[1.0, 2.0], [2.0, 1.0]], [1.0, 2.0])
        self.assertAlmostEqual(pp["fraction"][0, 1], 1.0)
        km = kaplan_meier([1.0, 2.0, 3.0], [1, 0, 1])
        self.assertEqual(km["at_risk"][0], 3)
        wf = waterfall_positions(100.0, [-20.0, 5.0])
        self.assertAlmostEqual(wf["levels"][-1], 85.0)
        tc = ternary_coordinates([[0.2, 0.3, 0.5]])
        self.assertEqual(tc.shape, (1, 2))
        rb = roofline_bound([1.0, 100.0], 2.0, 32.0)
        self.assertEqual(list(rb), [2.0, 32.0])

        # CLI catalog + pick accepting catalog ID, layout ID, and custom with zero rejected-notes friction
        cli = [sys.executable, str(SCRIPTS_DIR / "figctl.py")]
        r_lc = subprocess.run(cli + ["catalog", "--list-charts"], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(r_lc.stdout)["n_charts"], 72)
        r_ll = subprocess.run(cli + ["catalog", "--list-layouts"], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(r_ll.stdout)["n_layouts"], 16)

        with tempfile.TemporaryDirectory() as tmp:
            ch = Path(tmp) / "choices.json"
            for fid, rel, sel, lay in [
                ("f1", "matrix_grid", "heatmap", "parameter_grid"),
                ("f2", "multi_metric_compare", "upset", "shared_axes"),
                ("f3", "scaling_curve", "custom", "overview_detail"),
            ]:
                subprocess.run(cli + [
                    "pick", "--paper", "cat_demo", "--fig", fid, "--relation", rel,
                    "--select", sel, "--layout", lay,
                    "--inspected-sheets", "references/sheets/atlas-changes.png",
                    "--reason", f"Testing {sel} with {lay} layout from full 72x16 catalog.",
                    "--out", str(ch),
                ], capture_output=True, text=True, check=True)
            rep = check_choices(ch)
            self.assertTrue(rep["ok"], rep)
            self.assertEqual(rep["n_figures"], 3)

    def test_all_13_new_primitives_and_compose_panels_zero_hazards(self):
        from figkit import (
            compose_panels,
            draw_annotated_heatmap,
            draw_bipartite_chord,
            draw_bubble_matrix,
            draw_composition_ring,
            draw_curve_grid,
            draw_diagnostic_curves,
            draw_forest_ci,
            draw_joint_contour,
            draw_paired_estimation,
            draw_parallel_profile,
            draw_radar_profile,
            draw_ridgeline,
            draw_small_multiples,
            draw_system_profile,
            draw_tornado_delta,
            draw_treemap,
            draw_upset,
            draw_violin_box,
            draw_volcano,
            draw_waterfall,
        )
        st = PaperStyle.academic(theme="glacier_teal", width_in=6.3, aspect="2:1")
        st2 = PaperStyle.academic(theme="dusk_purple_rose", width_in=6.3, aspect="2:1")
        rng = np.random.default_rng(77)

        res_cp = compose_panels(
            st, layout="overview_detail", aspect="2:1",
            panel_titles=["(a) Overview Curve", "(b) Zoomed Region"],
            legend_entries=[{"kind": "line", "color": st.colors[0], "label": "Ours"},
                            {"kind": "line", "color": st.colors[1], "ls": "--", "label": "Base"}],
        )
        res_cp.axes["p0"].plot([1, 2, 4, 8], [50, 62, 74, 82], color=st.colors[0], lw=1.45)
        res_cp.axes["p0"].plot([1, 2, 4, 8], [48, 55, 61, 65], color=st.colors[1], lw=1.0, ls="--")
        res_cp.axes["p1"].plot([4, 6, 8], [74, 79, 82], color=st.colors[0], lw=1.45)
        res_cp.axes["p1"].plot([4, 6, 8], [61, 63, 65], color=st.colors[1], lw=1.0, ls="--")

        y_bin = (rng.random(400) < 0.3).astype(float)
        pre1 = rng.normal(75, 4.5, 18)
        pre2 = rng.normal(66, 4.8, 18)

        cases = [
            ("v9_compose", res_cp),
            ("v9_curve_grid", draw_curve_grid(
                [{"title": "(a) Scaling", "x_label": "Budget", "y_label": "F1 (%)",
                  "series": [{"name": "Ours", "x": [1, 2, 4, 8], "y": [60, 68, 75, 81],
                              "low": [58, 66, 73, 79], "high": [62, 70, 77, 83], "focus": True},
                             {"name": "Base", "x": [1, 2, 4, 8], "y": [58, 62, 66, 69]}]},
                 {"title": "(b) Layers", "x_label": "Layer", "y_label": "Probe (%)",
                  "series": [{"name": "Ours", "x": [4, 8, 16, 24], "y": [55, 65, 78, 88], "focus": True},
                             {"name": "Base", "x": [4, 8, 16, 24], "y": [54, 60, 66, 70]}]}],
                st, aspect="2:1",
            )),
            ("v9_heatmap", draw_annotated_heatmap(
                [[70.1, 74.5, 79.2], [72.4, 81.8, 80.1], [68.9, 75.0, 77.3]],
                ["r1", "r2", "r3"], ["c1", "c2", "c3"], st2, aspect="2:1",
                highlight_best="max", marginal_means=True, cbar_label="F1",
            )),
            ("v9_diag_pr", draw_diagnostic_curves(
                [{"name": "Ours", "labels": y_bin, "scores": rng.standard_normal(400) + 2.0 * y_bin, "focus": True},
                 {"name": "Base", "labels": y_bin, "scores": rng.standard_normal(400) + 1.0 * y_bin}],
                st, mode="pr", aspect="2:1",
            )),
            ("v9_diag_cal", draw_diagnostic_curves(
                [{"name": "Ours", "labels": y_bin, "probabilities": np.clip(0.15 + 0.65 * y_bin + rng.normal(0, 0.12, 400), 0.01, 0.99), "focus": True}],
                st2, mode="calibration", aspect="2:1",
            )),
            ("v9_small_mult", draw_small_multiples(
                [{"title": "(a) Bench 1", "categories": ["8B", "32B"], "series": [{"name": "Ours", "values": [72, 81], "focus": True}, {"name": "Base", "values": [64, 73]}]},
                 {"title": "(b) Bench 2", "categories": ["8B", "32B"], "series": [{"name": "Ours", "values": [65, 76], "focus": True}, {"name": "Base", "values": [55, 66]}]}],
                st, kind="bar", aspect="2:1", y_label="EM (%)",
            )),
            ("v9_forest", draw_forest_ci(
                [{"label": "8B", "items": [{"label": "vs. Base", "estimate": 4.2, "low": 2.5, "high": 5.9, "focus": True},
                                           {"label": "vs. Strong", "estimate": 0.8, "low": -0.6, "high": 2.2}]}],
                st2, aspect="2:1",
            )),
            ("v9_waterfall", draw_waterfall(
                [{"label": "Base", "value": 100.0, "total": True}, {"label": "Cache", "delta": -25.0},
                 {"label": "Gate", "delta": 8.0}, {"label": "Final", "total": True}],
                st, aspect="2:1", lower_is_better=True,
            )),
            ("v9_tornado", draw_tornado_delta(
                [{"label": "Ours", "delta": 5.2, "focus": True}, {"label": "+Gate", "delta": 2.8}, {"label": "-Filter", "delta": -3.1}],
                st2, aspect="2:1",
            )),
            ("v9_donut", draw_composition_ring(
                [{"title": "(a) Variance", "center_value": "100%", "center_subtitle": "Total",
                  "parts": [{"label": "A", "value": 45}, {"label": "B", "value": 35}, {"label": "C", "value": 20}]},
                 {"title": "(b) Errors", "center_value": "200", "center_subtitle": "Cases",
                  "parts": [{"label": "A", "value": 90}, {"label": "B", "value": 70}, {"label": "C", "value": 40}]}],
                st, mode="donut", aspect="2:1",
            )),
            ("v9_stacked", draw_composition_ring(
                [{"title": "Model A", "parts": [{"label": "A", "value": 50}, {"label": "B", "value": 30}, {"label": "C", "value": 20}]},
                 {"title": "Model B", "parts": [{"label": "A", "value": 35}, {"label": "B", "value": 40}, {"label": "C", "value": 25}]}],
                st2, mode="stacked_bar", aspect="2:1",
            )),
            ("v9_radar", draw_radar_profile(
                ["A", "B", "C", "D", "E", "F"],
                [{"name": "Ours", "values": [88, 90, 82, 85, 80, 91], "focus": True},
                 {"name": "Base", "values": [70, 74, 68, 84, 62, 72]}],
                st, aspect="2:1",
            )),
            ("v9_paired_est", draw_paired_estimation(
                [{"label": "Low", "pre": pre1, "post": pre1 + rng.normal(6.5, 3.5, 18)},
                 {"label": "High", "pre": pre2, "post": pre2 + rng.normal(-3.2, 4.0, 18)}],
                st2, aspect="2:1",
            )),
            ("v9_ridgeline", draw_ridgeline(
                [{"label": "L4", "samples": rng.normal(0.3, 0.08, 120)},
                 {"label": "L16", "samples": rng.normal(0.55, 0.09, 120)},
                 {"label": "L28", "samples": rng.normal(0.75, 0.07, 120)}],
                st, aspect="2:1",
            )),
            ("v9_chord", draw_bipartite_chord(
                [[14, 4, 2], [2, 16, 5], [1, 3, 18]],
                ["S1", "S2", "S3"], ["T1", "T2", "T3"], st2, aspect="2:1",
            )),
            ("v9_roofline", draw_system_profile(
                {"bandwidth": 2.0, "peak_compute": 32.0, "points": [{"ai": 1.0, "throughput": 1.4, "label": "Base"}, {"ai": 32.0, "throughput": 24.0, "label": "Ours", "focus": True}]},
                st, mode="roofline", aspect="2:1",
            )),
            ("v9_pipeline", draw_system_profile(
                {"stages": ["Read", "Compute", "Write"],
                 "events": [{"stage_idx": 0, "start": 0, "end": 4, "label": "R1"}, {"stage_idx": 1, "start": 4, "end": 10, "label": "C1", "highlight": True},
                            {"stage_idx": 2, "start": 10, "end": 13}, {"stage_idx": 0, "start": 5, "end": 9}, {"stage_idx": 1, "start": 10, "end": 16}]},
                st2, mode="pipeline", aspect="2:1",
            )),
            ("v9_flame", draw_system_profile(
                {"stacks": [(("run", "decode", "parse"), 220), (("run", "lookup", "search"), 480), (("run", "write"), 300)]},
                st, mode="flamegraph", aspect="2:1",
            )),
            ("v9_violin", draw_violin_box(
                [{"label": "Ours", "samples": rng.normal(82, 4, 30), "focus": True},
                 {"label": "Base", "samples": rng.normal(72, 5, 30)}],
                st2, variant="violin", aspect="2:1",
            )),
            ("v9_split_violin", draw_violin_box(
                [{"label": "Set A", "left_samples": rng.normal(65, 6, 40), "right_samples": rng.normal(76, 5, 40)},
                 {"label": "Set B", "left_samples": rng.normal(54, 7, 40), "right_samples": rng.normal(69, 5, 40)}],
                st, variant="split_violin", aspect="2:1",
            )),
            ("v9_box_swarm", draw_violin_box(
                [{"label": "Ours", "samples": rng.normal(82, 4, 24), "focus": True},
                 {"label": "Base", "samples": rng.normal(71, 5, 24)}],
                st2, variant="box_swarm", aspect="2:1", show_mean=True,
            )),
            ("v9_boxen", draw_violin_box(
                [{"label": "Ours", "samples": rng.normal(82, 4, 60), "focus": True},
                 {"label": "Base", "samples": rng.normal(71, 6, 60)}],
                st, variant="boxen", aspect="2:1",
            )),
            ("v9_joint_contour", draw_joint_contour(
                [{"label": "Ours", "x": rng.normal(0.8, 0.08, 140), "y": rng.normal(0.85, 0.06, 140)},
                 {"label": "Base", "x": rng.normal(0.5, 0.1, 140), "y": rng.normal(0.6, 0.09, 140)}],
                st2, aspect="2:1",
            )),
            ("v9_upset", draw_upset(
                [{"name": "M1", "size": 90}, {"name": "M2", "size": 85}, {"name": "M3", "size": 80}],
                [{"members": ["M1", "M2", "M3"], "count": 72, "focus": True},
                 {"members": ["M1", "M2"], "count": 10}, {"members": ["M3"], "count": 8}],
                st, aspect="2:1",
            )),
            ("v9_parallel", draw_parallel_profile(
                [{"label": "Acc"}, {"label": "F1"}, {"label": "Calib"}, {"label": "Cost", "higher_better": False}],
                [{"name": "Ours", "values": [88, 86, 92, 12], "focus": True},
                 {"name": "Base", "values": [76, 74, 70, 28]}],
                st2, aspect="2:1",
            )),
            ("v9_bubble_mat", draw_bubble_matrix(
                [[90, 80, 70], [65, 72, 58]], [[88, 82, 75], [70, 74, 60]],
                ["Ours", "Base"], ["A", "B", "C"], st, aspect="2:1",
            )),
            ("v9_volcano", draw_volcano(
                [{"label": "Hit1", "effect": 3.0, "p_value": 1e-5, "annotate": True},
                 {"label": "Drop1", "effect": -2.5, "p_value": 2e-4, "annotate": True},
                 *[{"label": f"n{k}", "effect": float(rng.normal(0, 0.6)), "p_value": float(rng.uniform(0.1, 0.9))} for k in range(18)]],
                st2, aspect="2:1",
            )),
            ("v9_treemap", draw_treemap(
                [{"label": "Cat A", "value": 48}, {"label": "Cat B", "value": 32}, {"label": "Cat C", "value": 20}],
                st, aspect="2:1",
            )),
            ("v92_ci_slab", draw_forest_ci(
                [{"label": "Main", "items": [
                    {"label": "vs. Base A", "estimate": 4.2, "low": 2.5, "high": 5.9, "focus": True},
                    {"label": "vs. Base B", "estimate": 0.4, "low": -0.9, "high": 1.7},
                ]}],
                st, variant="slab", aspect="2:1",
            )),
            ("v92_ci_halfeye", draw_forest_ci(
                [{"label": "Main", "items": [
                    {"label": "vs. Base A", "estimate": 4.2, "low": 2.5, "high": 5.9, "samples": rng.normal(4.2, 0.85, 80), "focus": True},
                    {"label": "vs. Base B", "estimate": 0.4, "low": -0.9, "high": 1.7},
                ]}],
                st2, variant="halfeye", aspect="2:1",
            )),
            ("v92_ci_lollipop", draw_forest_ci(
                [{"label": "Main", "items": [
                    {"label": "vs. Base A", "estimate": 4.2, "low": 2.5, "high": 5.9, "focus": True},
                    {"label": "vs. Base B", "estimate": -1.5, "low": -2.8, "high": -0.2},
                ]}],
                st, variant="lollipop", aspect="2:1",
            )),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for stem, res in cases:
                try:
                    rep = res.export(d / stem, dpi=120)
                    self.assertTrue(rep["ok"], f"{stem} failed: hazards={rep['visual_hazards']} pdf={rep['pdf']}")
                    self.assertEqual(rep["visual_hazard_count"], 0, f"{stem}: {rep['visual_hazards']}")
                    self.assertEqual(rep["pdf"].get("type3_fonts", []), [], f"{stem}: Type 3 font leaked")
                    self.assertTrue(rep["aspect_ok"], f"{stem}: bad aspect {rep['physical_size_in']}")
                finally:
                    plt.close(res.fig)

    def test_v92_corpus_diversity_and_interval_routing(self):
        from figkit import audit_corpus_diversity
        q_ci = query_compositions("demo", "f_ci", "interval_contrast", has_ci=True)
        cand_ids = [c["id"] for c in q_ci["candidates"]]
        self.assertNotEqual(cand_ids[0], "forest_ci", f"forest_ci must not monopolize #1 slot: {cand_ids}")
        self.assertIn("paired_estimation", cand_ids[:3])
        self.assertIn("volcano", cand_ids[:4])
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            paths = []
            for idx in range(5):
                p = d / f"p{idx}.json"
                p.write_text(json.dumps({
                    "paper_id": f"p{idx}",
                    "figures": {
                        "f1": {"selected": "forest_ci"},
                        "f2": {"selected": "violin_box" if idx < 2 else "waterfall"},
                    },
                }), encoding="utf-8")
                paths.append(p)
            aud = audit_corpus_diversity(paths, max_paper_share=0.35)
            self.assertFalse(aud["ok"])
            self.assertEqual(aud["overused"][0]["archetype"], "forest_ci")

    def test_v93_deliver_corpus_and_prompt_cli(self):
        from figkit import (
            FigureCaption,
            PaperStyle,
            deliver_corpus,
            deliver_portfolio,
            draw_composition_ring,
            draw_waterfall,
            render_agent_prompt,
        )
        # 1. Standardized prompt generator (autonomous figure count by default + optional fixed count + surgical)
        p_full = render_agent_prompt(paper_id="demo_paper", src_dir="./tex", exp_dir="./exp", out_dir="./out", card="glacier_teal")
        self.assertIn("SkillEXPFig v9.3", p_full)
        self.assertIn("figctl.py deliver", p_full)
        self.assertIn("glacier_teal", p_full)
        self.assertIn("Autonomously determine", p_full)
        self.assertNotIn("6-figure", p_full)
        p_fixed = render_agent_prompt(paper_id="demo_paper", n_figures=4)
        self.assertIn("4-figure", p_fixed)
        p_surg = render_agent_prompt(
            mode="surgical", paper_id="demo_paper", out_dir="./out",
            old_stem="fig3_forest", new_stem="fig3_ridgeline", target_arch="ridgeline",
        )
        self.assertIn("fig3_forest", p_surg)
        self.assertIn("fig3_ridgeline", p_surg)

        # 2. One-shot deliver_portfolio + deliver_corpus (captions, latex_figures_block, contact_sheet, zip)
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "demo_paper"
            figs_d, caps_d, chk_d = pdir / "figures", pdir / "captions", pdir / "checks"
            figs_d.mkdir(parents=True)
            caps_d.mkdir(parents=True)
            chk_d.mkdir(parents=True)

            st = PaperStyle.academic(theme="glacier_teal", width_in=160.0 / 25.4, aspect="2:1", surface="auto")
            res1 = draw_waterfall(
                [{"label": "Base", "value": 60.0, "total": True}, {"label": "+ Ours", "delta": 8.5}, {"label": "Final", "total": True}],
                st, aspect="2:1", x_label="Score (%)",
            )
            cap1 = FigureCaption(
                figure="fig1_bridge", label="fig:bridge",
                title="Cumulative accuracy bridge from baseline to final method",
                caption="Horizontal waterfall showing Base 60.0% rising by +8.5 pp to Final 68.5% on held-out evaluation.",
                title_zh="基线到最终方法的累积精度瀑布图", caption_zh="展示从 60.0% 提升 +8.5 pp 至 68.5% 的累积贡献。",
            )
            res1.export(figs_d / "fig1_bridge", dpi=120, caption=cap1, captions_dir=caps_d)
            plt.close(res1.fig)

            res2 = draw_composition_ring(
                [{"title": "Error Share", "center_value": "100%", "parts": [{"label": "A", "value": 65}, {"label": "B", "value": 35}]}],
                st, mode="donut", aspect="2:1",
            )
            cap2 = FigureCaption(
                figure="fig2_share", label="fig:share",
                title="Proportional decomposition of residual errors",
                caption="Glass donut decomposition showing Category A accounts for 65% and Category B for 35% of residual errors.",
                title_zh="残余误差占比环形分解图", caption_zh="A 类占 65%，B 类占 35%。",
            )
            res2.export(figs_d / "fig2_share", dpi=120, caption=cap2, captions_dir=caps_d)
            plt.close(res2.fig)

            # Lock choices & palette
            q1 = query_compositions("demo_paper", "fig1_bridge", "perturbation_drop")
            save_choice(record_choice(q1, "waterfall", ["references/sheets/primitives_attribution_breakdown.png"], "Cumulative step bridge"), chk_d / "composition_choices.json")
            q2 = query_compositions("demo_paper", "fig2_share", "composition_share")
            save_choice(record_choice(q2, "composition_ring", ["references/sheets/primitives_attribution_breakdown.png"], "Proportional share ring"), chk_d / "composition_choices.json")
            from figkit import choose_palette, query_paper
            qp = query_paper("demo_paper", "hero", ["Ours", "Base"], hero="Ours")
            pal = choose_palette(qp, "glacier_teal", reason="Glacier teal tonal card")
            (chk_d / "palette.json").write_text(json.dumps(pal, indent=2), encoding="utf-8")

            zip_one = Path(tmp) / "demo_bundle.zip"
            rep = deliver_portfolio(
                pdir, paper_id="demo_paper", paper_title="Demo Paper Title",
                width_mm=160.0, require_data=False, require_captions=True, zip_out=zip_one,
            )
            self.assertTrue(rep["ok"], rep)
            self.assertTrue((pdir / "contact_sheet.png").is_file())
            self.assertTrue((pdir / "figure_plan.json").is_file())
            self.assertTrue((caps_d / "latex_figures_block.tex").is_file())
            self.assertTrue(zip_one.is_file())

            corp_zip = Path(tmp) / "corpus_all.zip"
            prev_pdf = Path(tmp) / "quick_preview.pdf"
            try:
                import reportlab  # noqa: F401
                has_rl = True
            except ImportError:
                has_rl = False
            crep = deliver_corpus(
                [pdir], max_paper_share=0.5,
                quick_preview_pdf=prev_pdf if has_rl else None,
                zip_out=corp_zip,
            )
            self.assertTrue(crep["ok"], crep)
            self.assertTrue(corp_zip.is_file())
            if has_rl:
                self.assertTrue(prev_pdf.is_file())


if __name__ == "__main__":
    unittest.main(verbosity=2)
