"""First-class real-data composition primitives."""
from .canvas import RenderResult, editorial_canvas, fmt_signed
from .change import draw_editorial_slope, draw_exchange_flow, draw_shift_span
from .comparison import draw_bump_ribbon, draw_metric_matrix, draw_rank_arcs
from .frontier import draw_budget_frontier, draw_dual_track
from .hierarchy import draw_marimekko, draw_nested_zoom
from .uncertainty import draw_distribution_stack, draw_radial_intervals

__all__ = [
    "RenderResult",
    "editorial_canvas",
    "fmt_signed",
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
]
