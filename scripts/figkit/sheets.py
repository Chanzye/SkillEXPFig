"""Render crisp, zero-hazard high-resolution reference sheets directly from figkit.primitives."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from .colorcard import render_color_card, render_extended_color_cards, render_surface_sheet
from .hazards import scan_visual_hazards
from .primitives import (
    draw_annotated_heatmap,
    draw_bipartite_chord,
    draw_bubble_matrix,
    draw_budget_frontier,
    draw_bump_ribbon,
    draw_composition_ring,
    draw_curve_grid,
    draw_diagnostic_curves,
    draw_distribution_stack,
    draw_dual_track,
    draw_editorial_slope,
    draw_exchange_flow,
    draw_forest_ci,
    draw_joint_contour,
    draw_marimekko,
    draw_metric_matrix,
    draw_nested_zoom,
    draw_paired_estimation,
    draw_parallel_profile,
    draw_radar_profile,
    draw_radial_intervals,
    draw_rank_arcs,
    draw_ridgeline,
    draw_shift_span,
    draw_small_multiples,
    draw_system_profile,
    draw_tornado_delta,
    draw_treemap,
    draw_upset,
    draw_violin_box,
    draw_volcano,
    draw_waterfall,
)
from .registry import SKILL_ROOT
from .style import MUTED, PaperStyle


def _render_img(res, dpi: int = 200) -> Image.Image:
    hz = [h for h in scan_visual_hazards(res.fig, target_width_in=res.width_in) if h.get("severity") == "error"]
    if hz:
        plt.close(res.fig)
        raise RuntimeError(f"Reference sheet primitive '{res.archetype}' triggered hazard(s): {hz}")
    buf = BytesIO()
    res.fig.savefig(buf, format="png", dpi=dpi, facecolor=res.fig.get_facecolor())
    plt.close(res.fig)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _stack_vertical(images: list[Image.Image], pad: int = 22) -> Image.Image:
    w = max(im.width for im in images)
    h = sum(im.height for im in images) + pad * (len(images) + 1)
    canvas = Image.new("RGB", (w + 2 * pad, h), (255, 255, 255))
    y = pad
    for im in images:
        canvas.paste(im, ((w - im.width) // 2 + pad, y))
        y += im.height + pad
    return canvas


def render_primitive_sheets(out_dir: Path | None = None) -> list[str]:
    """Generate all 5 v4 primitive reference sheets into references/sheets/ with zero visual hazards."""
    mpl.use("Agg")
    dest = out_dir or (SKILL_ROOT / "references" / "sheets")
    dest.mkdir(parents=True, exist_ok=True)
    # Unified default publication preset across all reference sheets:
    #   PaperStyle.academic(...) -> NeurIPS / ICLR / ACL / OSDI / CVPR (STIXGeneral Serif + fine 0.72/0.48 pt frame)
    st_cob  = PaperStyle.academic(theme="cobalt_tangerine_graphite", width_in=6.875)
    st_burg = PaperStyle.academic(theme="navy_rust_plum",            width_in=6.875)
    st_ind  = PaperStyle.academic(theme="indigo_amber_rose",         width_in=6.875)
    st_plum = PaperStyle.academic(theme="plum_coral_mist",           width_in=6.875)
    st_obs  = PaperStyle.academic(theme="rosso_corsa",               width_in=6.875)
    st_cer  = PaperStyle.academic(theme="prussian_ochre_brick",      width_in=6.875)
    st_ame  = PaperStyle.academic(theme="indigo_amber_rose",         width_in=6.875)
    written: list[str] = []

    # Sheet 1: metric_matrix + bump_ribbon (pill style) + rank_arcs
    rows_mm = [
        {"label": "Backbone A (8B)", "values": {
            "cost": {"Ours": 11.2, "SC": 12.3, "FV": 14.7, "PRM": 33.4},
            "ent":  {"Ours": 80.4, "SC": 77.9, "FV": 78.6, "PRM": 74.8},
            "e2e":  {"Ours": 74.1, "SC": 70.4, "FV": 69.9, "PRM": 66.2},
            "dacc": {"Ours": 7.9,  "SC": 5.2,  "FV": 4.7,  "PRM": 2.1},
        }},
        {"label": "Backbone B (14B)", "values": {
            "cost": {"Ours": 11.7, "SC": 13.1, "FV": 15.8, "PRM": 35.0},
            "ent":  {"Ours": 77.6, "SC": 75.1, "FV": 76.2, "PRM": 72.5},
            "e2e":  {"Ours": 71.5, "SC": 68.4, "FV": 69.1, "PRM": 64.9},
            "dacc": {"Ours": 7.7,  "SC": 4.8,  "FV": 5.1,  "PRM": 1.9},
        }},
        {"label": "Backbone C (32B)", "values": {
            "cost": {"Ours": 11.5, "SC": 12.8, "FV": 15.1, "PRM": 34.2},
            "ent":  {"Ours": 82.9, "SC": 79.8, "FV": 80.5, "PRM": 76.9},
            "e2e":  {"Ours": 76.8, "SC": 72.9, "FV": 73.1, "PRM": 68.4},
            "dacc": {"Ours": 8.2,  "SC": 5.4,  "FV": 5.0,  "PRM": 2.4},
        }},
    ]
    metrics_mm = [
        {"key": "cost", "label": "Cost", "subtitle": "k tok (lower ->)", "higher_better": False, "fmt": ".1f"},
        {"key": "ent",  "label": "Entity", "subtitle": "hit %", "higher_better": True, "fmt": ".1f"},
        {"key": "e2e",  "label": "End-to-End", "subtitle": "acc %", "higher_better": True, "fmt": ".1f"},
        {"key": "dacc", "label": "Delta Acc", "subtitle": "pp", "higher_better": True, "fmt": "+.1f"},
    ]
    series_mm = [
        {"name": "Ours", "color": st_cob.colors[0], "marker": "o", "hollow": False},
        {"name": "SC",   "color": st_cob.colors[2], "marker": "s", "hollow": True},
        {"name": "FV",   "color": st_cob.colors[1], "marker": "D", "hollow": True},
        {"name": "PRM",  "color": MUTED,            "marker": "^", "hollow": True},
    ]
    im_mm = _render_img(draw_metric_matrix(
        rows_mm, metrics_mm, series_mm, st_cob, focus_series="Ours",
        title="(a) draw_metric_matrix · academic (cobalt_tangerine_graphite)", right_note="Right = better",
    ))
    im_br = _render_img(draw_bump_ribbon(
        [
            {"label": "Cost", "subtitle": "Low first", "higher_better": False},
            {"label": "Entity", "subtitle": "High first", "higher_better": True},
            {"label": "End-to-End", "subtitle": "High first", "higher_better": True},
            {"label": "OOD", "subtitle": "High first", "higher_better": True},
        ],
        [
            {"id": "A", "name": "Ours (CTV)",   "marker": "s", "values": [11.2, 80.4, 74.1, 8.0], "fmt_values": ["11.2k", "80.4%", "74.1%", "8"], "focus": True, "color": st_burg.colors[0]},
            {"id": "B", "name": "Self-Consist.", "marker": "o", "values": [12.3, 77.9, 70.4, 6.0], "fmt_values": ["12.3k", "77.9%", "70.4%", "6"], "color": st_burg.colors[1]},
            {"id": "C", "name": "FineVerify",    "marker": "o", "values": [14.7, 78.6, 69.9, 0.0], "fmt_values": ["14.7k", "78.6%", "69.9%", "0"], "color": st_burg.colors[2]},
            {"id": "D", "name": "VisualPRM",     "marker": "^", "values": [33.4, 74.8, 66.2, 0.0], "fmt_values": ["33.4k", "74.8%", "66.2%", "0"], "color": MUTED},
            {"id": "E", "name": "Base-Vote",     "marker": "D", "values": [38.0, 71.2, 62.5, 0.0], "fmt_values": ["38.0k", "71.2%", "62.5%", "0"], "color": MUTED},
        ],
        st_burg, aspect="2:1", pill_style=False, tie_bracket=(3, 3, 5),
        title="(b) draw_bump_ribbon · academic (navy_rust_plum)",
    ))
    im_ra = _render_img(draw_rank_arcs(
        [
            {"label": "M1", "start_rank": 1, "end_rank": 3},
            {"label": "M2", "start_rank": 2, "end_rank": 5},
            {"label": "Ours", "start_rank": 3, "end_rank": 1},
            {"label": "M4", "start_rank": 4, "end_rank": 4},
            {"label": "M5", "start_rank": 5, "end_rank": 2},
        ],
        st_ind, aspect="2:1", title="(c) draw_rank_arcs · academic (indigo_amber_rose)",
    ))
    p1 = dest / "primitives_matrix_ribbon.png"
    _stack_vertical([im_mm, im_br, im_ra]).save(p1)
    written.append(str(p1))

    # Sheet 2: budget_frontier (indigo_amber_rose, academic) + dual_track (rosso_corsa, modern)
    im_bf = _render_img(draw_budget_frontier(
        [
            {"label": "Ours-Lite  54.1", "sublabel": "11.2k tok · 190 ms", "x": 11.2, "y": 54.1, "highlight": True, "dx": -9, "dy": 8},
            {"label": "SC", "x": 12.3, "y": 51.4, "dx": -6, "dy": -12, "ha": "right", "leader": True},
            {"label": "FineVerify", "x": 14.7, "y": 50.9, "dx": 9, "dy": -7, "leader": True},
            {"label": "Ours-Full  56.8", "sublabel": "22.0k tok · 310 ms", "x": 22.0, "y": 56.8, "highlight": True, "dx": 9, "dy": -9, "va": "top"},
            {"label": "HeavyPRM", "x": 33.4, "y": 48.4, "dx": -8, "ha": "right", "dy": 8, "va": "bottom", "leader": True},
        ],
        st_ind, aspect="2:1",
        references=[{"label": "Pass@1", "y": 46.2}],
        span_bracket=(11.2, 33.4, "3.0× cheaper"),
        pareto_zone=(18.5, 53.1, 26.0, 5.0),
        scope_note="N = 1,000 queries · 95% CI\nPareto sweet spot shaded",
        scope_loc="lower right",
        x_label=r"Verifier Cost ($\times 10^3$ tokens/query, log) ↓", y_label="Accuracy (%) ↑",
        title="(a) draw_budget_frontier · academic (indigo_amber_rose)",
    ))
    im_dt = _render_img(draw_dual_track(
        ["N=4", "N=8", "N=16", "N=20", "N=32"],
        [836, 992, 1010, 1073, 1045],
        [0, 0, 15, 30, 22],
        st_obs, aspect="2:1", top_mode="bar", top_fmt=",.0f",
        top_totals=[1450, 1450, 1431, 1431, 1431],
        top_label="Retained / Pool", bottom_label="Novel matches",
        groups=[
            {"start": 0, "end": 1, "label": "Tree pool", "sublabel": "1,450 avail."},
            {"start": 2, "end": 4, "label": "Adaptive pool", "sublabel": "1,431 avail.", "color": st_obs.colors[0]},
        ],
        title="(b) draw_dual_track · academic (rosso_corsa)",
    ))
    p2 = dest / "primitives_frontier_dual.png"
    _stack_vertical([im_bf, im_dt]).save(p2)
    written.append(str(p2))

    # Sheet 3: nested_zoom side-by-side 3-tier cascade (plum_coral_mist) + marimekko (prussian_ochre_brick)
    im_nz = _render_img(draw_nested_zoom(
        style=st_plum, aspect="2:1",
        title="(a) draw_nested_zoom · academic (plum_coral_mist)",
        panels=[
            {
                "header": "Model A (8B)", "subheader": "5,101 questions",
                "levels": [
                    {"focus_index": 0, "connector_label": "932 rescored\n18.3% of all", "parts": [
                        {"label": "932", "value": 932, "color": st_plum.colors[0]},
                        {"label": "No rescore  4,169", "value": 4169, "note": "No rescore  4,169"},
                    ]},
                    {"focus_index": 0, "connector_label": "92 reread\n9.9% of rescored", "parts": [
                        {"label": "92", "value": 92, "color": st_plum.colors[2]},
                        {"label": "No reread  840", "value": 840, "note": "No reread  840"},
                    ]},
                    {"parts": [
                        {"label": "Higher", "value": 15, "color": st_plum.colors[2]},
                        {"label": "Same", "value": 64, "color": st_plum.colors[2], "alpha": 0.24},
                        {"label": "Lower", "value": 13, "color": st_plum.colors[1]},
                    ]},
                ],
            },
            {
                "header": "Model B (8B)", "subheader": "5,101 questions",
                "levels": [
                    {"focus_index": 0, "connector_label": "1,199 rescored\n23.5% of all", "parts": [
                        {"label": "1,199", "value": 1199, "color": st_plum.colors[0]},
                        {"label": "No rescore  3,902", "value": 3902, "note": "No rescore  3,902"},
                    ]},
                    {"focus_index": 0, "connector_label": "99 reread\n8.3% of rescored", "parts": [
                        {"label": "99", "value": 99, "color": st_plum.colors[2]},
                        {"label": "No reread  1,100", "value": 1100, "note": "No reread  1,100"},
                    ]},
                    {"parts": [
                        {"label": "Higher", "value": 21, "color": st_plum.colors[2]},
                        {"label": "Same", "value": 75, "color": st_plum.colors[2], "alpha": 0.24},
                        {"label": "Lower", "value": 3, "color": st_plum.colors[1]},
                    ]},
                ],
            },
        ],
    ))
    im_mk = _render_img(draw_marimekko(
        [
            {"label": "0/8", "n": 1027, "rate": 0.0, "excluded": True, "count_label": "0/8 excl."},
            {"label": "1/8", "n": 373, "rate": 25.2, "count_label": "25.2%"},
            {"label": "2-3/8", "n": 508, "rate": 52.6, "count_label": "52.6%"},
            {"label": "4-8/8", "n": 1842, "rate": 90.0, "count_label": "90.0%"},
        ],
        st_cer, aspect="2:1",
        series_overlays=[
            {"label": "Ours", "values": [None, 25.2, 52.6, 90.0], "color": st_cer.colors[0], "marker": "o"},
            {"label": "Baseline", "values": [None, 15.0, 41.1, 83.4], "color": st_cer.colors[1], "marker": "s"},
        ],
        y_label="Selection (%)", title="(b) draw_marimekko · academic (prussian_ochre_brick)",
    ))
    p3 = dest / "primitives_hierarchy.png"
    _stack_vertical([im_nz, im_mk]).save(p3)
    written.append(str(p3))

    # Sheet 4: editorial_slope (navy_rust_plum) + shift_span (rosso_corsa) + composite exchange_flow (indigo_amber_rose)
    im_es = _render_img(draw_editorial_slope(
        [
            {"label": "Dataset A", "sublabel": "n = 4,096", "start": 55.7, "end": 93.0, "anchor": 67.4},
            {"label": "Dataset B", "sublabel": "n = 308", "start": 95.8, "end": 94.5, "anchor": 97.7},
        ],
        st_burg, aspect="2:1", anchor_label="External ref.", title="(a) draw_editorial_slope · academic (navy_rust_plum)",
    ))
    im_ss = _render_img(draw_shift_span(
        [
            {"label": "Baseline A", "start": 59.8, "end": 91.2, "extra": 35.4},
            {"label": "Baseline B", "start": 14.8, "end": 46.5, "extra": 78.2},
            {"label": "Ours", "start": 3.0, "end": 5.1, "extra": 1.2, "focus": True},
        ],
        st_obs, aspect="2:1", extra_label="Exception metric", title="(b) draw_shift_span · academic (rosso_corsa)",
    ))
    im_ef = _render_img(draw_exchange_flow(
        [
            {"title": "Stage 1: Vote → 8B", "left_label": "Vote", "right_label": "8B",
             "retained": 102, "lost": 61, "gained": 94, "failed_twice": 857},
            {"title": "Stage 2: 8B → 32B", "left_label": "8B", "right_label": "32B",
             "retained": 154, "lost": 42, "gained": 120, "failed_twice": 798},
        ],
        st_ame, aspect="1:1",
        title="(c) draw_exchange_flow · academic (indigo_amber_rose)",
        right_note="N = 1,114 matched",
        subgroup_title="Breakdown by backbone × benchmark",
        subgroup_labels=("Stage 1 fixed", "Stage 2 fixed"),
        subgroups=[
            {"label": "Q / H", "sublabel": "n=102", "fixed": [7, 14], "lost": [6, 3]},
            {"label": "Q / M", "sublabel": "n=239", "fixed": [12, 8], "lost": [7, 3]},
            {"label": "Q / W", "sublabel": "n=158", "fixed": [21, 24], "lost": [11, 9]},
            {"label": "L / H", "sublabel": "n=149", "fixed": [15, 20], "lost": [16, 8]},
            {"label": "L / M", "sublabel": "n=247", "fixed": [16, 11], "lost": [10, 6]},
            {"label": "L / W", "sublabel": "n=219", "fixed": [23, 43], "lost": [11, 13]},
        ],
    ))
    p4 = dest / "primitives_change_flow.png"
    _stack_vertical([im_es, im_ss, im_ef]).save(p4)
    written.append(str(p4))

    # Sheet 5: radial_intervals sweeping 180-deg arch (plum_coral_mist) + distribution_stack (cobalt_tangerine_graphite)
    im_ri = _render_img(draw_radial_intervals(
        [
            {"label": "2Wiki", "side": "left", "items": [
                {"code": "C", "low": -1.8, "estimate": -0.2, "high": 1.4, "color": st_plum.colors[1], "strong": False},
                {"code": "B", "low": 1.4,  "estimate": 3.0,  "high": 4.6, "color": st_plum.colors[2], "strong": True},
                {"code": "A", "low": 0.9,  "estimate": 2.6,  "high": 4.3, "color": st_plum.colors[0], "strong": True},
            ]},
            {"label": "Hotpot", "side": "left", "items": [
                {"code": "C", "low": -0.8, "estimate": 0.9,  "high": 2.6, "color": st_plum.colors[1], "strong": False},
                {"code": "B", "low": 0.5,  "estimate": 2.2,  "high": 3.9, "color": st_plum.colors[2], "strong": True},
                {"code": "A", "low": -1.2, "estimate": 0.4,  "high": 2.0, "color": st_plum.colors[0], "strong": False},
            ]},
            {"label": "Hotpot", "side": "right", "items": [
                {"code": "A", "low": -1.4, "estimate": 0.6,  "high": 2.6, "color": st_plum.colors[0], "strong": False},
                {"code": "B", "low": 0.8,  "estimate": 2.4,  "high": 4.1, "color": st_plum.colors[2], "strong": True},
                {"code": "C", "low": -0.6, "estimate": 1.0,  "high": 2.7, "color": st_plum.colors[1], "strong": False},
            ]},
            {"label": "2Wiki", "side": "right", "items": [
                {"code": "A", "low": -0.4, "estimate": 1.2,  "high": 2.9, "color": st_plum.colors[0], "strong": False},
                {"code": "B", "low": 4.1,  "estimate": 6.0,  "high": 7.9, "color": st_plum.colors[2], "strong": True},
                {"code": "C", "low": -4.6, "estimate": -3.0, "high": -1.4, "color": st_plum.colors[1], "strong": True, "callout": "−3.0"},
            ]},
        ],
        st_plum, aspect="2:1", vmin=-5.5, vmax=8.5, ticks=(-3.0, 0.0, 3.0, 6.0),
        semicircle=True, center_value="5 / 12", center_subtitle="95% CIs excl. 0",
        metric_label="Δ EM (pp)", side_labels=("Model A search", "Model B search"),
        legend_entries=[
            {"kind": "patch", "color": st_plum.colors[0], "label": "A · 8B vs vote"},
            {"kind": "patch", "color": st_plum.colors[2], "label": "B · 32B vs 8B"},
            {"kind": "patch", "color": st_plum.colors[1], "label": "C · 32B vs rand."},
        ],
        grammar_legend=True,
    ))
    rng = np.random.default_rng(7)
    im_ds = _render_img(draw_distribution_stack(
        [
            {"label": "Baseline", "samples": rng.normal(320, 48, 45)},
            {"label": "Ours", "samples": rng.normal(190, 32, 45)},
        ],
        st_cob, mode="raincloud", aspect="2:1", x_label="Latency (ms)",
        title="(b) draw_distribution_stack · academic (cobalt_tangerine_graphite)",
    ))
    p5 = dest / "primitives_uncertainty.png"
    _stack_vertical([im_ri, im_ds]).save(p5)
    written.append(str(p5))

    # Sheet 6: Visual Color Cards reference sheet — 6 Classic Zero-Green Triads (strict 1:1)
    p6 = dest / "color_cards.png"
    res_cc = render_color_card(None, width_in=6.875, aspect="1:1", out_path=p6, dpi=220)
    hz_cc = [h for h in scan_visual_hazards(res_cc.fig, target_width_in=res_cc.width_in) if h.get("severity") == "error"]
    plt.close(res_cc.fig)
    if hz_cc:
        raise RuntimeError(f"Color card reference sheet triggered hazard(s): {hz_cc}")
    written.append(str(p6))

    # Sheet 7: Extended 10-12 Color Low-Saturation & Editorial Color Cards (strict 1:1)
    p7 = dest / "color_cards_extended.png"
    res_ec = render_extended_color_cards(None, width_in=9.0, aspect="1:1", out_path=p7, dpi=240)
    hz_ec = [h for h in scan_visual_hazards(res_ec.fig, target_width_in=res_ec.width_in) if h.get("severity") == "error"]
    plt.close(res_ec.fig)
    if hz_ec:
        raise RuntimeError(f"Extended 10+ color card sheet triggered hazard(s): {hz_ec}")
    written.append(str(p7))

    # Sheet 8: Curated Publication Surfaces reference sheet (strict 1:1)
    p8 = dest / "surfaces.png"
    res_sf = render_surface_sheet(None, width_in=6.875, aspect="1:1", out_path=p8, dpi=220)
    hz_sf = [h for h in scan_visual_hazards(res_sf.fig, target_width_in=res_sf.width_in) if h.get("severity") == "error"]
    plt.close(res_sf.fig)
    if hz_sf:
        raise RuntimeError(f"Surface reference sheet triggered hazard(s): {hz_sf}")
    written.append(str(p8))

    # --- 3 Brand-New v9 Showcase Sheets (all 13 new primitives in X03/X04/X06/X07/X08 tonal-luxe academic chrome) ---
    st_x03 = PaperStyle.academic(theme="glacier_teal", width_in=6.875)
    st_x04 = PaperStyle.academic(theme="dusk_purple_rose", width_in=6.875)
    st_x06 = PaperStyle.academic(theme="smoked_lilac_garden", width_in=6.875)
    st_x07 = PaperStyle.academic(theme="burgundy_indigo_luxe", width_in=6.875)
    st_x08 = PaperStyle.academic(theme="glacier_dusk_horizon", width_in=6.875)

    # Sheet 9: primitives_curves_matrix.png (curve_grid + annotated_heatmap + diagnostic_curves + small_multiples)
    xs_c = [1, 2, 4, 8, 16, 32]
    im_cg = _render_img(draw_curve_grid(
        [
            {
                "title": "(a) Scaling vs. Budget",
                "x_label": "Rollout budget (log)",
                "y_label": "Accuracy (%)",
                "x_scale": "log",
                "x_ticks": xs_c,
                "x_ticklabels": [str(v) for v in xs_c],
                "series": [
                    {"name": "Ours", "x": xs_c, "y": [58.0, 65.4, 72.1, 77.6, 80.8, 82.4],
                     "low": [56.2, 63.8, 70.6, 76.2, 79.5, 81.2], "high": [59.8, 67.0, 73.6, 79.0, 82.1, 83.6], "focus": True},
                    {"name": "Strong Base", "x": xs_c, "y": [56.5, 61.2, 66.0, 69.8, 72.2, 73.1]},
                    {"name": "Static", "x": xs_c, "y": [54.0, 57.0, 59.8, 61.5, 62.1, 62.3]},
                ],
                "vlines": [{"x": 8, "label": "Knee"}],
            },
            {
                "title": "(b) Layer Probe Dynamics",
                "x_label": "Transformer layer",
                "y_label": "Probe AUROC (%)",
                "series": [
                    {"name": "Ours", "x": [4, 8, 12, 16, 20, 24, 28, 32],
                     "y": [55.2, 61.4, 68.9, 76.5, 83.1, 87.2, 89.4, 90.1], "focus": True},
                    {"name": "Strong Base", "x": [4, 8, 12, 16, 20, 24, 28, 32],
                     "y": [54.8, 59.1, 63.4, 67.2, 70.1, 71.8, 72.0, 71.5]},
                    {"name": "Static", "x": [4, 8, 12, 16, 20, 24, 28, 32],
                     "y": [52.0, 54.2, 56.8, 58.1, 59.2, 59.0, 58.6, 58.2]},
                ],
            },
        ],
        st_x03, aspect="2:1", right_note="draw_curve_grid · X03 glacier_teal",
    ))
    im_hm = _render_img(draw_annotated_heatmap(
        [
            [68.4, 72.1, 75.8, 76.2, 74.0],
            [70.2, 75.4, 79.6, 80.5, 78.1],
            [71.0, 77.2, 82.9, 81.4, 79.0],
            [69.5, 74.8, 79.1, 78.7, 76.4],
        ],
        ["τ = 0.1", "τ = 0.25", "τ = 0.5", "τ = 1.0"],
        ["λ=0.05", "λ=0.1", "λ=0.2", "λ=0.5", "λ=1.0"],
        st_x04, aspect="2:1", highlight_best="max", marginal_means=True,
        x_label="Regularization weight λ", y_label="Temperature τ", cbar_label="F1 (%)",
        title="draw_annotated_heatmap · X04 dusk_purple_rose",
    ))
    rng_pr = np.random.default_rng(1771)
    y_bin = (rng_pr.random(1200) < 0.28).astype(float)
    z_comm = rng_pr.standard_normal(len(y_bin))
    im_dc = _render_img(draw_diagnostic_curves(
        [
            {"name": "Ours (AUPRC 0.86)", "labels": y_bin, "scores": z_comm * 0.45 + rng_pr.standard_normal(len(y_bin)) * 0.85 + 2.2 * y_bin, "focus": True},
            {"name": "Baseline (AUPRC 0.69)", "labels": y_bin, "scores": z_comm * 0.45 + rng_pr.standard_normal(len(y_bin)) * 0.85 + 1.3 * y_bin},
        ],
        st_x06, mode="pr", aspect="2:1", right_note="draw_diagnostic_curves (PR + iso-F1) · X06",
    ))
    im_sm = _render_img(draw_small_multiples(
        [
            {"title": "(a) HotpotQA", "categories": ["8B", "14B", "32B"], "series": [
                {"name": "Ours", "values": [71.2, 75.4, 79.8], "focus": True},
                {"name": "Base A", "values": [64.5, 68.9, 73.2]},
                {"name": "Base B", "values": [61.0, 65.8, 70.1]},
            ]},
            {"title": "(b) 2WikiMH", "categories": ["8B", "14B", "32B"], "series": [
                {"name": "Ours", "values": [68.4, 72.9, 77.6], "focus": True},
                {"name": "Base A", "values": [58.1, 63.4, 68.2]},
                {"name": "Base B", "values": [55.3, 60.2, 65.0]},
            ]},
            {"title": "(c) MuSiQue", "categories": ["8B", "14B", "32B"], "series": [
                {"name": "Ours", "values": [49.8, 54.6, 59.2], "focus": True},
                {"name": "Base A", "values": [42.1, 46.8, 51.0]},
                {"name": "Base B", "values": [39.5, 44.0, 48.4]},
            ]},
        ],
        st_x08, kind="bar", aspect="2:1", share_y=True, y_label="Exact Match (%)",
        right_note="draw_small_multiples · X08 glacier_dusk_horizon",
    ))
    p9 = dest / "primitives_curves_matrix.png"
    _stack_vertical([im_cg, im_hm, im_dc, im_sm]).save(p9)
    written.append(str(p9))

    # Sheet 10: primitives_attribution_breakdown.png (capless halfeye + slab CI, waterfall, tornado_delta, composition_ring)
    im_fc_he = _render_img(draw_forest_ci(
        [
            {"label": "Qwen3-8B", "items": [
                {"label": "vs. Standard RAG", "estimate": 4.82, "low": 3.15, "high": 6.49, "focus": True},
                {"label": "vs. Rerank-TopK", "estimate": 2.94, "low": 1.40, "high": 4.48},
                {"label": "vs. Multi-Agent", "estimate": 0.65, "low": -0.72, "high": 2.02},
            ]},
            {"label": "Llama-3.1-8B", "items": [
                {"label": "vs. Standard RAG", "estimate": 6.14, "low": 4.42, "high": 7.86, "focus": True},
                {"label": "vs. Rerank-TopK", "estimate": 3.71, "low": 2.08, "high": 5.34},
            ]},
        ],
        st_x07, variant="halfeye", aspect="2:1", x_label="Paired Δ F1 (pp, 95% bootstrap CI)",
        right_note="draw_forest_ci (variant='halfeye', capless) · X07",
    ))
    im_fc_sl = _render_img(draw_forest_ci(
        [
            {"label": "Qwen3-8B", "items": [
                {"label": "vs. Standard RAG", "estimate": 4.82, "low": 3.15, "high": 6.49, "focus": True},
                {"label": "vs. Rerank-TopK", "estimate": 2.94, "low": 1.40, "high": 4.48},
                {"label": "vs. Multi-Agent", "estimate": 0.65, "low": -0.72, "high": 2.02},
            ]},
            {"label": "Llama-3.1-8B", "items": [
                {"label": "vs. Standard RAG", "estimate": 6.14, "low": 4.42, "high": 7.86, "focus": True},
                {"label": "vs. Rerank-TopK", "estimate": 3.71, "low": 2.08, "high": 5.34},
            ]},
        ],
        st_x08, variant="slab", aspect="2:1", x_label="Paired Δ F1 (pp, 50% core + 95% glass slab)",
        right_note="draw_forest_ci (variant='slab', capless) · X08",
    ))
    im_wf = _render_img(draw_waterfall(
        [
            {"label": "Baseline", "value": 137.0, "total": True},
            {"label": "KV Cache", "delta": -39.0},
            {"label": "Gate Check", "delta": 14.0},
            {"label": "Batching", "delta": -24.0},
            {"label": "Subtotal", "total": True},
            {"label": "Pruning", "delta": -34.0},
            {"label": "Final (Ours)", "total": True},
        ],
        st_x03, aspect="2:1", x_label="End-to-End Latency (ms)", fmt=".0f", lower_is_better=True,
        right_note="draw_waterfall · X03 glacier_teal",
    ))
    im_td = _render_img(draw_tornado_delta(
        [
            {"label": "Full System (Ours)", "delta": 6.40, "low": 5.4, "high": 7.4, "focus": True},
            {"label": "+ Adaptive Gate", "delta": 3.85, "low": 2.9, "high": 4.8},
            {"label": "+ Evidence Pruning", "delta": 2.45, "low": 1.6, "high": 3.3},
            {"label": "w/o Calibration", "delta": -1.90, "low": -2.8, "high": -1.0},
            {"label": "w/o Verifier", "delta": -4.65, "low": -5.6, "high": -3.7},
        ],
        st_x04, aspect="2:1", x_label="Δ Macro Accuracy vs. Baseline (pp)", fmt=".2f", suffix=" pp",
        right_note="draw_tornado_delta · X04 dusk_purple_rose",
    ))
    im_cr = _render_img(draw_composition_ring(
        [
            {"title": "(a) Variance Decomposition", "center_value": "100%", "center_subtitle": "Total Var.",
             "parts": [{"label": "Retriever", "value": 44}, {"label": "Reranker", "value": 28},
                       {"label": "Reader", "value": 18}, {"label": "Residual", "value": 10}]},
            {"title": "(b) Failure Taxonomy", "center_value": "412", "center_subtitle": "Error cases",
             "parts": [{"label": "Retriever", "value": 198}, {"label": "Reranker", "value": 112},
                       {"label": "Reader", "value": 74}, {"label": "Residual", "value": 28}]},
        ],
        st_x06, mode="donut", aspect="2:1", right_note="draw_composition_ring · X06 smoked_lilac_garden",
    ))
    p10 = dest / "primitives_attribution_breakdown.png"
    _stack_vertical([im_fc_he, im_fc_sl, im_wf, im_td, im_cr]).save(p10)
    written.append(str(p10))

    # Sheet 11: primitives_atlas_studio.png (radar_profile + paired_estimation + ridgeline + bipartite_chord + system_profile)
    im_rp = _render_img(draw_radar_profile(
        ["Multi-Hop", "Faithful", "Calib.", "Latency", "OOD", "Robust"],
        [
            {"name": "Ours", "values": [88, 92, 85, 81, 84, 90], "focus": True},
            {"name": "Strong Base", "values": [76, 72, 68, 86, 65, 74]},
        ],
        st_x07, aspect="2:1", metric_label="Normalized score (%)",
        title="draw_radar_profile · X07 burgundy_indigo_luxe",
    ))
    rng_pe = np.random.default_rng(123)
    pre_a = rng_pe.normal(76, 5.2, 22)
    pre_b = rng_pe.normal(69, 5.5, 22)
    pre_c = rng_pe.normal(63, 5.8, 22)
    im_pe = _render_img(draw_paired_estimation(
        [
            {"label": "Low Noise", "pre": pre_a, "post": pre_a + rng_pe.normal(7.2, 4.1, 22)},
            {"label": "Mid Noise", "pre": pre_b, "post": pre_b + rng_pe.normal(2.4, 4.8, 22)},
            {"label": "High Noise", "pre": pre_c, "post": pre_c + rng_pe.normal(-4.5, 4.6, 22)},
        ],
        st_x08, aspect="2:1", y_label="Accuracy (%)", delta_label="Δ (pp)",
        title="draw_paired_estimation · X08 glacier_dusk_horizon", right_note="n = 22 pairs · 95% CI",
    ))
    rng_rl = np.random.default_rng(3101)
    im_rl = _render_img(draw_ridgeline(
        [
            {"label": "Layer 4", "samples": rng_rl.normal(0.32, 0.08, 300)},
            {"label": "Layer 12", "samples": rng_rl.normal(0.45, 0.09, 300)},
            {"label": "Layer 20", "samples": np.r_[rng_rl.normal(0.54, 0.07, 210), rng_rl.normal(0.81, 0.05, 90)]},
            {"label": "Layer 28", "samples": np.r_[rng_rl.normal(0.58, 0.07, 150), rng_rl.normal(0.86, 0.04, 150)]},
        ],
        st_x04, aspect="2:1", x_label="Attention Entropy / Score",
        title="draw_ridgeline · X04 dusk_purple_rose",
    ))
    im_bc = _render_img(draw_bipartite_chord(
        [[18, 5, 0, 3], [3, 19, 8, 0], [0, 0, 10, 12], [2, 0, 0, 20]],
        ["Solar", "Wind", "Hydro", "Gas"],
        ["Offices", "Homes", "Transit", "Industry"],
        st_x03, unit="MW", aspect="2:1", title="draw_bipartite_chord · X03 glacier_teal",
    ))
    im_sp = _render_img(draw_system_profile(
        {
            "bandwidth": 2.0, "peak_compute": 32.0,
            "bw_label": "2 TB/s", "peak_label": "32 TFLOP/s",
            "x_label": "Arithmetic Intensity (FLOP/byte)", "y_label": "Throughput (TFLOP/s)",
            "points": [
                {"ai": 0.5, "throughput": 0.57, "label": "Base"},
                {"ai": 1.9, "throughput": 1.67},
                {"ai": 7.0, "throughput": 6.25},
                {"ai": 24.0, "throughput": 14.6},
                {"ai": 66.0, "throughput": 22.9, "label": "Ours", "focus": True},
            ],
        },
        st_x06, mode="roofline", aspect="2:1", title="draw_system_profile (Roofline) · X06 smoked_lilac_garden",
    ))
    p11 = dest / "primitives_atlas_studio.png"
    _stack_vertical([im_rp, im_pe, im_rl, im_bc, im_sp]).save(p11)
    written.append(str(p11))

    # Sheet 12: primitives_distinctive_studio.png (all 7 newly liberated distinctive primitives)
    rng_d = np.random.default_rng(2027)
    im_sv = _render_img(draw_violin_box(
        [
            {"label": "HotpotQA", "left_samples": rng_d.normal(64, 7.5, 90), "right_samples": rng_d.normal(76, 5.5, 90)},
            {"label": "2WikiMH", "left_samples": rng_d.normal(55, 8.2, 90), "right_samples": rng_d.normal(71, 5.8, 90)},
            {"label": "MuSiQue", "left_samples": rng_d.normal(42, 7.8, 90), "right_samples": rng_d.normal(54, 6.2, 90)},
            {"label": "OOD", "left_samples": rng_d.normal(49, 8.5, 90), "right_samples": rng_d.normal(63, 6.0, 90)},
        ],
        st_x06, variant="split_violin", aspect="2:1", y_label="Per-Case Score (%)",
        split_labels=("Standard Baseline", "Ours"), right_note="draw_violin_box (split_violin) · X06",
    ))
    im_bs = _render_img(draw_violin_box(
        [
            {"label": "Ours", "samples": rng_d.normal(82.0, 3.8, 28), "focus": True},
            {"label": "Rival A", "samples": rng_d.normal(75.5, 5.1, 28)},
            {"label": "Rival B", "samples": rng_d.normal(71.0, 6.2, 28)},
            {"label": "Static", "samples": rng_d.normal(64.5, 5.8, 28)},
        ],
        st_x03, variant="box_swarm", aspect="2:1", y_label="Benchmark Accuracy (%)",
        title="draw_violin_box (box_swarm) · X03 glacier_teal", right_note="n = 28 benchmarks",
    ))
    im_jc = _render_img(draw_joint_contour(
        [
            {"label": "Ours (Calibrated)", "x": rng_d.normal(0.78, 0.08, 320), "y": rng_d.normal(0.84, 0.06, 320)},
            {"label": "Collapsed Base", "x": rng_d.normal(0.46, 0.11, 320), "y": rng_d.normal(0.58, 0.09, 320)},
        ],
        st_x04, aspect="2:1", x_label="Confidence Score", y_label="Empirical Accuracy",
        right_note="draw_joint_contour · X04 dusk_purple_rose",
    ))
    im_up = _render_img(draw_upset(
        [{"name": "Qwen3-14B", "size": 144}, {"name": "Qwen3-8B", "size": 148},
         {"name": "Tulu-3-8B", "size": 145}, {"name": "Llama-3.1-8B", "size": 142}],
        [
            {"members": ["Qwen3-14B", "Qwen3-8B", "Tulu-3-8B", "Llama-3.1-8B"], "count": 140, "focus": True},
            {"members": ["Qwen3-8B", "Tulu-3-8B", "Llama-3.1-8B"], "count": 4},
            {"members": ["Qwen3-14B", "Qwen3-8B"], "count": 3},
            {"members": ["Qwen3-8B"], "count": 1},
            {"members": ["Tulu-3-8B"], "count": 1},
        ],
        st_x07, aspect="2:1", count_label="Shared Failures", set_size_label="Model Errors",
        title="draw_upset · X07 burgundy_indigo_luxe",
    ))
    im_vol = _render_img(draw_volcano(
        [
            {"label": "FalseQA", "effect": 3.4, "p_value": 1e-6, "annotate": True},
            {"label": "PopQA-Tail", "effect": 2.6, "p_value": 4e-5, "annotate": True},
            {"label": "AmbigQA", "effect": 1.9, "p_value": 2e-3, "annotate": True},
            {"label": "Layer-0 Collapse", "effect": -2.8, "p_value": 2e-5, "annotate": True},
            {"label": "No-Calib", "effect": -1.6, "p_value": 8e-3, "annotate": True},
            *[{"label": f"n{k}", "effect": float(rng_d.normal(0.0, 0.7)), "p_value": float(rng_d.uniform(0.08, 0.9))} for k in range(32)],
        ],
        st_x08, aspect="2:1", effect_thresh=1.0, p_thresh=0.05,
        x_label="Effect size Δ (pp)", right_note="draw_volcano · X08 glacier_dusk_horizon",
    ))
    im_bm = _render_img(draw_bubble_matrix(
        [[92, 85, 78, 88], [76, 80, 65, 72], [60, 58, 52, 55]],
        [[88.4, 82.1, 74.5, 85.2], [75.2, 79.0, 62.4, 70.8], [61.0, 59.3, 51.2, 54.6]],
        ["Ours", "Strong Base", "Static"], ["QA", "Math", "Code", "OOD"],
        st_x03, aspect="2:1", size_label="Throughput", color_label="Acc (%)",
        title="draw_bubble_matrix · X03 glacier_teal",
    ))
    im_tm = _render_img(draw_treemap(
        [{"label": "Retrieval Miss", "value": 42}, {"label": "Distractor Trap", "value": 27},
         {"label": "Rerank Swap", "value": 16}, {"label": "Format Error", "value": 9}, {"label": "Other", "value": 6}],
        st_x04, aspect="2:1", unit="cases", title="draw_treemap · X04 dusk_purple_rose",
    ))
    p12 = dest / "primitives_distinctive_studio.png"
    _stack_vertical([im_sv, im_bs, im_jc, im_up, im_vol, im_bm, im_tm]).save(p12)
    written.append(str(p12))
    return written
