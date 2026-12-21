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
    return written
