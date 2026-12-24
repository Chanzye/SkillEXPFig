"""First-class real-data composition primitives (25 primitives + EditorialCanvas composer)."""
from .atlas_ext import (
    draw_bipartite_chord,
    draw_paired_estimation,
    draw_radar_profile,
    draw_ridgeline,
    draw_system_profile,
)
from .attribution import (
    draw_composition_ring,
    draw_forest_ci,
    draw_tornado_delta,
    draw_waterfall,
)
from .canvas import RenderResult, compose_panels, editorial_canvas, fmt_signed
from .change import draw_editorial_slope, draw_exchange_flow, draw_shift_span
from .comparison import draw_bump_ribbon, draw_metric_matrix, draw_rank_arcs
from .curves import (
    draw_annotated_heatmap,
    draw_curve_grid,
    draw_diagnostic_curves,
    draw_small_multiples,
)
from .distinctive import (
    draw_bubble_matrix,
    draw_joint_contour,
    draw_parallel_profile,
    draw_treemap,
    draw_upset,
    draw_violin_box,
    draw_volcano,
)
from .frontier import draw_budget_frontier, draw_dual_track
from .hierarchy import draw_marimekko, draw_nested_zoom
from .uncertainty import draw_distribution_stack, draw_radial_intervals

__all__ = [
    "RenderResult",
    "compose_panels",
    "editorial_canvas",
    "fmt_signed",
    # Original 12 primitives
    "draw_budget_frontier",
    "draw_dual_track",
    "draw_nested_zoom",
    "draw_marimekko",
    "draw_metric_matrix",
    "draw_bump_ribbon",
    "draw_rank_arcs",
    "draw_editorial_slope",
    "draw_shift_span",
    "draw_exchange_flow",
    "draw_radial_intervals",
    "draw_distribution_stack",
    # 13 new v9 primitives (curves, matrices, attribution, breakdown & atlas studios)
    "draw_curve_grid",
    "draw_annotated_heatmap",
    "draw_diagnostic_curves",
    "draw_small_multiples",
    "draw_forest_ci",
    "draw_waterfall",
    "draw_tornado_delta",
    "draw_composition_ring",
    "draw_radar_profile",
    "draw_paired_estimation",
    "draw_ridgeline",
    "draw_bipartite_chord",
    "draw_system_profile",
    # 7 liberated distinctive primitives (violin/split-violin/box/boxen, contour, upset, parallel, bubble, volcano, treemap)
    "draw_violin_box",
    "draw_joint_contour",
    "draw_upset",
    "draw_parallel_profile",
    "draw_bubble_matrix",
    "draw_volcano",
    "draw_treemap",
]
