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
    MUTED,
    PAPER,
    PRIMITIVE_REGISTRY,
    RELATIONS,
    THEMES,
    PaperStyle,
    RadialScale,
    aggregate_ratio,
    audit_colors,
    audit_manifest,
    audit_records,
    budget_envelope,
    canvas,
    check_choices,
    choose_palette,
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
    export_figure,
    fit_layout,
    green_swatches,
    inches,
    init_review,
    inspect_print,
    observed_pareto_front,
    pair_contrast,
    print_slot,
    query_compositions,
    query_paper,
    record_choice,
    save_choice,
    scan_visual_hazards,
    selection_audit,
    verify_palette,
    verify_portfolio,
    verify_review,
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
                    st, height_in=4.35, vmin=-2.0, vmax=6.0, ticks=(0.0, 3.0, 6.0),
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

            # 5. verify (one-shot gate -> exit 0!)
            rv = subprocess.run(cli + [
                "verify", str(d / "figures/fig1.svg"),
                "--choices", str(choices), "--palette", str(pal_path),
                "--paper-id", "demo", "--out-dir", str(d / "checks"),
            ], capture_output=True, text=True, check=True)
            vdata = json.loads(rv.stdout)
            self.assertTrue(vdata["ok"], vdata)
            self.assertTrue(vdata["data_checked"])
            self.assertEqual(vdata["total_visual_hazards"], 0)
            self.assertTrue((d / "checks/proof.html").exists())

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
