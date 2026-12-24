"""Frameless editorial point-based styles, zero-green publication themes, and typography helpers."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
import matplotlib as mpl
from matplotlib.colors import to_hex, to_rgb
from matplotlib.font_manager import FontProperties, fontManager
from matplotlib.textpath import TextToPath

# Six user-approved zero-green editorial TRIADS. Structure is identical for every theme:
#   index 0 = hero (the paper's method / focus), 1 = contrast (losses, rival, second family),
#   2 = third accent, 3..6 = NEUTRALS (slate / gray / graphite / light steel).
# Any 4th+ category therefore falls onto neutrals automatically -> never more than 3 chromatic hues.
# Fill colors are chosen for beauty, not text contrast; text automatically uses a darkened same-hue ink.
NEUTRALS = ("#55606E", "#848E9B", "#353C45", "#B3BAC4")
THEMES: dict[str, tuple[str, ...]] = {
    "navy_rust_plum":            ("#1F5591", "#B84A27", "#7A459F") + NEUTRALS,
    "indigo_amber_rose":         ("#2B3A8C", "#C27C1E", "#A2365E") + NEUTRALS,
    "prussian_ochre_brick":      ("#174A74", "#C08A2B", "#A13D2D") + NEUTRALS,
    "plum_coral_mist":           ("#5A2F86", "#CF5A3A", "#4D6E94") + NEUTRALS,
    "cobalt_tangerine_graphite": ("#2153A3", "#D9702B", "#4A4F57") + NEUTRALS,
    "rosso_corsa":               ("#C8102E", "#18181B", "#52565E", "#7A8089", "#363940", "#848E9B", "#C8CDD5"),
    # Backward-compatible aliases
    "editorial":                 ("#1F5591", "#B84A27", "#7A459F") + NEUTRALS,
    "graphite":                  ("#22282E", "#717D87", "#465059", "#889098", "#55606E", "#A1AAB6", "#C8CDD5"),
}
PRIMARY_THEMES = ("navy_rust_plum", "indigo_amber_rose", "prussian_ochre_brick",
                  "plum_coral_mist", "cobalt_tangerine_graphite", "rosso_corsa")

# Translucent "glass" levels (RGBA alpha) -- borderless silky fills (white seams between stacked parts).
#   hero : focus / significant fills (rich, gridlines whisper through)
#   fill : secondary fills and crossing ribbons (overlaps blend optically)
#   soft : null / context / 'missed' remainder of the same hue
#   wash : subtle background envelopes / bands
GLASS = {"hero": 0.90, "fill": 0.72, "soft": 0.24, "wash": 0.06}
CHROME_MODES = ("modern", "academic", "editorial", "cartesian", "frameless")
INK, MUTED, PAPER, GRID = "#18181B", "#3F4754", "#FFFFFF", "#D4D8DF"


@dataclass(frozen=True)
class SurfaceSpec:
    """Publication figure substrate specification with dual-corner luminous gradient support."""
    id: str
    name: str
    mode: str           # "panel" (white outer + luminous gradient plot/plate), "paper", "white"
    figure_bg: str      # Outer figure canvas facecolor (merges with LaTeX paper in 'panel' mode)
    axes_bg: str        # Representative midpoint plot facecolor (used for contrast reference & fallback)
    axes_bg_top: str    # Upper-left luminous tint stop of the plot gradient
    axes_bg_bottom: str # Bottom airy fade stop of the plot gradient
    plate_bg: str       # Representative stage plate facecolor (point-coords charts)
    plate_bg_top: str   # Upper-left tint stop of rounded stage plate gradient
    plate_bg_bottom: str# Bottom fade stop of rounded stage plate gradient
    plate_edge: str     # Ultra-delicate hairline border around stage plate ("none" in 'white' mode)
    grid_color: str     # Coordinate gridline color (subtle hairline visible from top tint to white bottom)
    grid_style: object  # Line style
    grid_lw: float      # Gridline width in pt
    divider_color: str  # Structural separator / range-bar neutral color
    card_bg: str        # Elevated inset_card / scope_badge facecolor
    seam_color: str     # Thin hairline separator between stacked glass segments
    gradient: str = "aurora"  # "aurora" (dual-corner top -> white), "diagonal", "vertical", "radial", or "none"
    axes_bg_top_right: str = ""  # Optional upper-right stop for dual-hue aurora gradients (defaults to axes_bg_top)
    plate_bg_top_right: str = "" # Optional upper-right stop for rounded plates (defaults to plate_bg_top)
    mood: str = ""

    @property
    def top_right_axes(self) -> str:
        return self.axes_bg_top_right or self.axes_bg_top

    @property
    def top_right_plate(self) -> str:
        return self.plate_bg_top_right or self.plate_bg_top

    @property
    def has_gradient(self) -> bool:
        return (
            self.gradient != "none"
            and (
                self.axes_bg_top.upper() != self.axes_bg_bottom.upper()
                or self.top_right_axes.upper() != self.axes_bg_bottom.upper()
            )
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "mode": self.mode,
            "gradient": self.gradient,
            "figure_bg": self.figure_bg,
            "axes_bg": self.axes_bg,
            "axes_bg_top": self.axes_bg_top,
            "axes_bg_top_right": self.top_right_axes,
            "axes_bg_bottom": self.axes_bg_bottom,
            "plate_bg": self.plate_bg,
            "plate_bg_top": self.plate_bg_top,
            "plate_bg_top_right": self.top_right_plate,
            "plate_bg_bottom": self.plate_bg_bottom,
            "plate_edge": self.plate_edge,
            "grid_color": self.grid_color,
            "grid_lw": self.grid_lw,
            "divider_color": self.divider_color,
            "card_bg": self.card_bg,
            "seam_color": self.seam_color,
            "mood": self.mood,
        }


def _gradient_rgba(
    top_hex: str,
    bottom_hex: str,
    *,
    top_right_hex: str = "",
    kind: str = "aurora",
    size: int = 48,
):
    """Build a compact smooth RGBA gradient array (row 0 = top, row -1 = bottom)."""
    import numpy as np
    c_tl = np.asarray(to_rgb(top_hex), dtype=float)
    c_tr = np.asarray(to_rgb(top_right_hex or top_hex), dtype=float)
    c_bot = np.asarray(to_rgb(bottom_hex), dtype=float)
    y = np.linspace(0.0, 1.0, size)[:, None]  # 0 at top, 1 at bottom
    x = np.linspace(0.0, 1.0, size)[None, :]  # 0 at left, 1 at right
    top_row = (1.0 - x[..., None]) * c_tl + x[..., None] * c_tr
    if kind == "vertical":
        fade = np.broadcast_to(y ** 0.82, (size, size))
    elif kind == "radial":
        # Luminous upper-dome aurora skylight fading softly into pure white along the bottom baseline
        dx = (x - 0.5) * 1.12
        dy = (y - 0.08) * 1.04
        r = np.clip(np.hypot(dx, dy), 0.0, 1.0)
        fade = np.clip(0.58 * (y ** 0.80) + 0.42 * (r ** 1.15), 0.0, 1.0)
    elif kind == "diagonal":
        fade = np.clip((0.80 * y + 0.20 * x) ** 0.88, 0.0, 1.0)
    else:  # "aurora": smooth dual-corner luminous skylight across top fading cleanly into pure bottom white
        fade = np.broadcast_to(np.clip(y ** 0.78, 0.0, 1.0), (size, size))
    rgba = np.ones((size, size, 4), dtype=float)
    rgba[..., :3] = (1.0 - fade[..., None]) * top_row + fade[..., None] * c_bot
    return rgba


SURFACES: dict[str, SurfaceSpec] = {
    # ---- Six Approved Luminous Zero-Gray, Zero-Yellow-Beige Aurora Gradients (opposite-hue paired!) ----
    "sky_blush_aurora": SurfaceSpec(
        id="sky_blush_aurora", name="Sky Blush Aurora", mode="panel",
        figure_bg="#FFFFFF",
        axes_bg="#F8FAFE", axes_bg_top="#EAF3FF", axes_bg_top_right="#FDEFF6", axes_bg_bottom="#FFFFFF",
        plate_bg="#F8FAFE", plate_bg_top="#ECF4FF", plate_bg_top_right="#FDF1F7", plate_bg_bottom="#FFFFFF",
        plate_edge="#E3E9F4", grid_color="#DFE7F2", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C9D3E3", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Dual-hue sky-blue to petal-rose dawn gradient fading into crisp pure white",
    ),
    "rose_petal": SurfaceSpec(
        id="rose_petal", name="Rose Petal", mode="panel",
        figure_bg="#FFFFFF",
        axes_bg="#FEF8FA", axes_bg_top="#FCEEF4", axes_bg_top_right="#FFF5F8", axes_bg_bottom="#FFFFFF",
        plate_bg="#FEF8FA", plate_bg_top="#FCEFF5", plate_bg_top_right="#FFF6F9", plate_bg_bottom="#FFFFFF",
        plate_edge="#F1E0E8", grid_color="#EEDCE5", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DBC6D1", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Fresh luminous rose-petal blush gradient opposing cool cobalt & navy heroes cleanly",
    ),
    "peach_sunrise": SurfaceSpec(
        id="peach_sunrise", name="Peach Sunrise", mode="panel",
        figure_bg="#FFFFFF",
        axes_bg="#FFF9F6", axes_bg_top="#FFF1E8", axes_bg_top_right="#FFF7F4", axes_bg_bottom="#FFFFFF",
        plate_bg="#FFF9F6", plate_bg_top="#FFF2EA", plate_bg_top_right="#FFF8F5", plate_bg_bottom="#FFFFFF",
        plate_edge="#F2E2D8", grid_color="#F0DFD5", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DECBC0", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Fresh luminous peach-coral sunrise gradient opposing deep indigo cleanly (zero dirty beige)",
    ),
    "crystal_sky": SurfaceSpec(
        id="crystal_sky", name="Crystal Sky", mode="panel",
        figure_bg="#FFFFFF",
        axes_bg="#F7FAFF", axes_bg_top="#EBF4FF", axes_bg_top_right="#F4F9FF", axes_bg_bottom="#FFFFFF",
        plate_bg="#F7FAFF", plate_bg_top="#ECF5FF", plate_bg_top_right="#F5FAFF", plate_bg_bottom="#FFFFFF",
        plate_edge="#DFEAFA", grid_color="#DCE6F4", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C5D4E8", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Pure luminous crystal-azure sky gradient opposing plum, coral & crimson with vivid clarity",
    ),
    "lilac_aurora": SurfaceSpec(
        id="lilac_aurora", name="Lilac Aurora", mode="panel",
        figure_bg="#FFFFFF",
        axes_bg="#FAF7FE", axes_bg_top="#F3EDFF", axes_bg_top_right="#FDEFF6", axes_bg_bottom="#FFFFFF",
        plate_bg="#FAF7FE", plate_bg_top="#F4EEFF", plate_bg_top_right="#FDF0F7", plate_bg_bottom="#FFFFFF",
        plate_edge="#E9E0F5", grid_color="#E5DDF2", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#D3C8E3", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Iris-lavender to blush-rose aurora gradient opposing Prussian blue & ochre cleanly",
    ),
    "champagne_rose": SurfaceSpec(
        id="champagne_rose", name="Champagne Rose", mode="panel",
        figure_bg="#FFFFFF",
        axes_bg="#FEF8F9", axes_bg_top="#FDF0EA", axes_bg_top_right="#FCEEF5", axes_bg_bottom="#FFFFFF",
        plate_bg="#FEF8F9", plate_bg_top="#FDF1EC", plate_bg_top_right="#FCEFF6", plate_bg_bottom="#FFFFFF",
        plate_edge="#F1E1E7", grid_color="#EEDDE4", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DCC8D0", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Radiant apricot-rose champagne dawn gradient fading smoothly into crisp white",
    ),
    # ---- Optional Full-Canvas Luminous Paper Substrates ----
    "editorial_aurora": SurfaceSpec(
        id="editorial_aurora", name="Editorial Aurora", mode="paper",
        figure_bg="#F5F8FE",
        axes_bg="#FCFDFE", axes_bg_top="#F2F7FF", axes_bg_top_right="#FEF4F9", axes_bg_bottom="#FFFFFF",
        plate_bg="#FCFDFE", plate_bg_top="#F2F7FF", plate_bg_top_right="#FEF4F9", plate_bg_bottom="#FFFFFF",
        plate_edge="#DFE7F4", grid_color="#E0E7F3", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C8D3E4", card_bg="#F7FAFF", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Full-canvas luminous sky paper + dual-tone aurora inner gradient",
    ),
    "editorial_blush": SurfaceSpec(
        id="editorial_blush", name="Editorial Blush", mode="paper",
        figure_bg="#FDF6F9",
        axes_bg="#FFFDFE", axes_bg_top="#FDF2F6", axes_bg_top_right="#FFF6F1", axes_bg_bottom="#FFFFFF",
        plate_bg="#FFFDFE", plate_bg_top="#FDF2F6", plate_bg_top_right="#FFF6F1", plate_bg_bottom="#FFFFFF",
        plate_edge="#F0DFE7", grid_color="#EEDEE6", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DAC6D0", card_bg="#FEF7FA", seam_color="#FFFFFF",
        gradient="aurora",
        mood="Full-canvas rose-petal porcelain paper + luminous blush-peach inner gradient",
    ),
    # ---- Pure White Flat Fallback ----
    "white": SurfaceSpec(
        id="white", name="Pure White", mode="white",
        figure_bg="#FFFFFF", axes_bg="#FFFFFF", axes_bg_top="#FFFFFF", axes_bg_bottom="#FFFFFF",
        plate_bg="#FFFFFF", plate_bg_top="#FFFFFF", plate_bg_bottom="#FFFFFF", plate_edge="none",
        grid_color="#D4D8DF", grid_style=(0, (1.2, 2.2)), grid_lw=0.45,
        divider_color="#D4D8DF", card_bg="#FAFBFC", seam_color="#FFFFFF",
        gradient="none",
        mood="Pure white flat legacy canvas + faint dotted gray grid",
    ),
    # ---- Backward-Compatible Optional Presets ----
    "gallery_pearl": SurfaceSpec(
        id="gallery_pearl", name="Gallery Pearl", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#FAFBFD", axes_bg_top="#F4F5F7", axes_bg_bottom="#FFFFFF",
        plate_bg="#FAFBFD", plate_bg_top="#F4F5F7", plate_bg_bottom="#FFFFFF", plate_edge="#E5E7EC",
        grid_color="#E1E4EA", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#CCD1D9", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="diagonal", mood="Optional neutral pearl gradient",
    ),
    "studio_alabaster": SurfaceSpec(
        id="studio_alabaster", name="Studio Alabaster", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#FBFAFB", axes_bg_top="#F6F5F5", axes_bg_bottom="#FFFFFF",
        plate_bg="#FBFAFB", plate_bg_top="#F6F5F5", plate_bg_bottom="#FFFFFF", plate_edge="#E8E6E6",
        grid_color="#E4E2E2", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#D0CECE", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="diagonal", mood="Optional alabaster gradient",
    ),
    "blush_porcelain": SurfaceSpec(
        id="blush_porcelain", name="Blush Porcelain", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#FCF9FB", axes_bg_top="#FCEEF4", axes_bg_top_right="#FFF5F8", axes_bg_bottom="#FFFFFF",
        plate_bg="#FCF9FB", plate_bg_top="#FCEFF5", plate_bg_top_right="#FFF6F9", plate_bg_bottom="#FFFFFF", plate_edge="#F1E0E8",
        grid_color="#EEDCE5", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DBC6D1", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora", mood="Alias of fresh rose-petal blush porcelain gradient",
    ),
    "mineral_gray": SurfaceSpec(
        id="mineral_gray", name="Mineral Gray", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#F9FAFC", axes_bg_top="#F3F5F7", axes_bg_bottom="#FFFFFF",
        plate_bg="#F9FAFC", plate_bg_top="#F3F5F7", plate_bg_bottom="#FFFFFF", plate_edge="#E4E7EC",
        grid_color="#DFE3EA", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C9CFD9", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="diagonal", mood="Optional neutral mineral gradient",
    ),
    "frost_mist": SurfaceSpec(
        id="frost_mist", name="Frost Mist", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#F7FAFF", axes_bg_top="#EBF4FF", axes_bg_top_right="#F4F9FF", axes_bg_bottom="#FFFFFF",
        plate_bg="#F7FAFF", plate_bg_top="#ECF5FF", plate_bg_top_right="#F5FAFF", plate_bg_bottom="#FFFFFF", plate_edge="#DFEAFA",
        grid_color="#DCE6F4", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C5D4E8", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora", mood="Luminous crystal-frost sky gradient",
    ),
    "lavender_silk": SurfaceSpec(
        id="lavender_silk", name="Lavender Silk", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#FAF7FE", axes_bg_top="#F3EDFF", axes_bg_top_right="#FDEFF6", axes_bg_bottom="#FFFFFF",
        plate_bg="#FAF7FE", plate_bg_top="#F4EEFF", plate_bg_top_right="#FDF0F7", plate_bg_bottom="#FFFFFF", plate_edge="#E9E0F5",
        grid_color="#E5DDF2", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#D3C8E3", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora", mood="Iris-lavender silk aurora gradient",
    ),
    "cool_alabaster": SurfaceSpec(
        id="cool_alabaster", name="Cool Alabaster", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#F7FAFF", axes_bg_top="#EBF4FF", axes_bg_top_right="#F4F9FF", axes_bg_bottom="#FFFFFF",
        plate_bg="#F7FAFF", plate_bg_top="#ECF5FF", plate_bg_top_right="#F5FAFF", plate_bg_bottom="#FFFFFF", plate_edge="#DFEAFA",
        grid_color="#DCE6F4", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C5D4E8", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora", mood="Optional crystal-sky gradient",
    ),
    "warm_parchment": SurfaceSpec(
        id="warm_parchment", name="Warm Parchment", mode="panel",
        figure_bg="#FFFFFF", axes_bg="#FFF9F6", axes_bg_top="#FFF1E8", axes_bg_top_right="#FFF7F4", axes_bg_bottom="#FFFFFF",
        plate_bg="#FFF9F6", plate_bg_top="#FFF2EA", plate_bg_top_right="#FFF8F5", plate_bg_bottom="#FFFFFF", plate_edge="#F2E2D8",
        grid_color="#F0DFD5", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DECBC0", card_bg="#FFFFFF", seam_color="#FFFFFF",
        gradient="aurora", mood="Optional luminous peach-warm gradient",
    ),
    "editorial_cream": SurfaceSpec(
        id="editorial_cream", name="Editorial Cream", mode="paper",
        figure_bg="#FDF6F9", axes_bg="#FFFDFE", axes_bg_top="#FDF2F6", axes_bg_top_right="#FFF6F1", axes_bg_bottom="#FFFFFF",
        plate_bg="#FFFDFE", plate_bg_top="#FDF2F6", plate_bg_top_right="#FFF6F1", plate_bg_bottom="#FFFFFF", plate_edge="#F0DFE7",
        grid_color="#EEDEE6", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#DAC6D0", card_bg="#FEF7FA", seam_color="#FFFFFF",
        gradient="aurora", mood="Optional luminous editorial blush paper",
    ),
    "editorial_stone": SurfaceSpec(
        id="editorial_stone", name="Editorial Stone", mode="paper",
        figure_bg="#F5F8FE", axes_bg="#FCFDFE", axes_bg_top="#F2F7FF", axes_bg_top_right="#FEF4F9", axes_bg_bottom="#FFFFFF",
        plate_bg="#FCFDFE", plate_bg_top="#F2F7FF", plate_bg_top_right="#FEF4F9", plate_bg_bottom="#FFFFFF", plate_edge="#DFE7F4",
        grid_color="#E0E7F3", grid_style=(0, (1.4, 2.2)), grid_lw=0.45,
        divider_color="#C8D3E4", card_bg="#F7FAFF", seam_color="#FFFFFF",
        gradient="aurora", mood="Optional luminous editorial aurora paper",
    ),
}
PRIMARY_SURFACES = (
    "sky_blush_aurora", "rose_petal", "peach_sunrise",
    "crystal_sky", "lilac_aurora", "champagne_rose",
)
# User-approved cross-hue luminous gradient pairings (ZERO gray, ZERO dirty yellow, ZERO hue mixing!):
THEME_SURFACES: dict[str, str] = {
    "navy_rust_plum":            "sky_blush_aurora",
    "cobalt_tangerine_graphite": "rose_petal",
    "indigo_amber_rose":         "peach_sunrise",
    "plum_coral_mist":           "crystal_sky",
    "prussian_ochre_brick":      "lilac_aurora",
    "rosso_corsa":               "sky_blush_aurora",
    "editorial":                 "sky_blush_aurora",
    "graphite":                  "sky_blush_aurora",
}


def auto_surface_for_hero(hero_hex: str) -> str:
    """Pick a luminous opposite-hue aurora gradient (zero gray, zero dirty beige, never matching hero hue)."""
    import colorsys
    r, g, b = to_rgb(hero_hex)
    chroma = max(r, g, b) - min(r, g, b)
    if chroma < 0.12:
        return "sky_blush_aurora"
    h, _, _ = colorsys.rgb_to_hls(r, g, b)
    deg = h * 360.0
    if deg >= 330.0 or deg < 65.0:
        return "sky_blush_aurora"
    if 185.0 <= deg < 228.0:
        return "rose_petal" if luminance(hero_hex) > 0.085 else "lilac_aurora"
    if 228.0 <= deg < 260.0:
        return "peach_sunrise"
    if 260.0 <= deg < 330.0:
        return "crystal_sky"
    return "sky_blush_aurora"


def list_surfaces(*, include_paper: bool = True, include_white: bool = True) -> list[SurfaceSpec]:
    """Return curated built-in SurfaceSpec presets in display order."""
    out = [SURFACES[k] for k in PRIMARY_SURFACES]
    if include_paper:
        out.extend([SURFACES["editorial_aurora"], SURFACES["editorial_blush"]])
    if include_white:
        out.append(SURFACES["white"])
    return out


def get_surface(surface_id: str) -> SurfaceSpec:
    if surface_id in SURFACES:
        return SURFACES[surface_id]
    raise KeyError(f"Unknown surface '{surface_id}'. Available: {', '.join(SURFACES)}")


def resolve_surface(
    surface: str | SurfaceSpec | None = "auto",
    *,
    theme: str | None = None,
    hero: str | None = None,
) -> SurfaceSpec:
    """Resolve 'auto', a named preset in SURFACES, a SurfaceSpec, or a light custom '#RRGGBB' panel tint."""
    import re
    if isinstance(surface, SurfaceSpec):
        return surface
    if surface is None or str(surface).strip().lower() in ("", "auto"):
        if theme in THEME_SURFACES:
            return SURFACES[THEME_SURFACES[theme]]
        if theme:
            from .colorcard import CUSTOM_CARDS
            cc = CUSTOM_CARDS.get(theme)
            if cc is not None and getattr(cc, "surface", "auto") not in ("", "auto", None):
                return resolve_surface(cc.surface, hero=cc.hero)
            if theme in THEMES:
                return SURFACES[auto_surface_for_hero(THEMES[theme][0])]
        if hero:
            return SURFACES[auto_surface_for_hero(hero)]
        return SURFACES["cool_alabaster"]
    key = str(surface).strip()
    if key in SURFACES:
        return SURFACES[key]
    if re.fullmatch(r"#?[0-9A-Fa-f]{6}", key):
        hx = key.upper() if key.startswith("#") else "#" + key.upper()
        lum = luminance(hx)
        if lum < 0.80:
            raise ValueError(
                f"Custom surface hex '{hx}' is too dark (luminance {lum:.2f} < 0.80) for publication legibility."
            )
        r, g, b = bytes.fromhex(hx[1:])
        if g > max(r, b) and (g - r) >= 6:
            raise ValueError(f"Custom surface hex '{hx}' violates the zero-green default.")
        if hx == "#FFFFFF":
            return SURFACES["white"]
        mid_hx = blend(hx, 0.50, PAPER)
        return SurfaceSpec(
            id=f"custom_{hx[1:].lower()}",
            name=f"Custom ({hx})",
            mode="panel",
            figure_bg="#FFFFFF",
            axes_bg=mid_hx,
            axes_bg_top=hx,
            axes_bg_bottom="#FFFFFF",
            plate_bg=mid_hx,
            plate_bg_top=blend(hx, 0.85, PAPER),
            plate_bg_bottom="#FFFFFF",
            plate_edge=darken(hx, 0.055),
            grid_color=darken(hx, 0.085),
            grid_style=(0, (1.4, 2.2)),
            grid_lw=0.48,
            divider_color=darken(hx, 0.14),
            card_bg="#FFFFFF",
            seam_color="#FFFFFF",
            gradient="diagonal",
            mood=f"Custom whisper-light gradient substrate ({hx} → #FFFFFF)",
        )
    raise ValueError(
        f"Unknown surface '{surface}'. Use 'auto', a #RRGGBB light tint, or one of: {', '.join(SURFACES)}"
    )

CHAINS = {
    "sans":  ("Helvetica", "Helvetica Neue", "Liberation Sans", "Nimbus Sans", "Source Sans 3", "IBM Plex Sans", "Inter", "FreeSans", "DejaVu Sans"),
    "serif": ("STIXGeneral", "Times New Roman", "Libertinus Serif", "Liberation Serif", "DejaVu Serif"),
    "cjk":   ("Source Han Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC",
              "Noto Sans CJK JP", "Droid Sans Fallback"),
}
TYPE = {
    "tick":   (7.6, "normal"),
    "legend": (7.9, "normal"),
    "label":  (8.0, "normal"),
    "axis":   (8.6, "bold"),
    "value":  (8.1, "normal"),
    "panel":  (9.0, "bold"),
    "focus":  (12.2, "bold"),
}
LINES = {
    "grid":      (0.45, (0, (1.2, 2.2)), 0),
    "axis":      (0.72, "-", 1),
    "guide":     (0.55, "-", 2),
    "zero":      (0.78, "-", 2),
    "reference": (0.75, (0, (3.8, 2.4)), 3),
    "secondary": (1.00, "-", 4),
    "primary":   (1.35, "-", 5),
    "estimate":  (1.20, "-", 6),
    "leader":    (0.48, "-", 7),
}
DASHES = ("-", (0, (5, 2.3)), (0, (1.4, 1.7)), (0, (5, 2, 1.3, 2)))
MARKERS = ("o", "s", "^", "D", "v", "P", "X", "h")
HATCH = ("", "//", "..", "\\\\", "xx", "--", "oo", "++")
MATH_GLYPHS = set("⊥∅∈∉⊆⊂∪∩∀∃≥≤≠≈→←↔⇒▷ℝξτθπΔ")
DINGBAT_GLYPHS = set("✓✔✗✘✕★☆")


def sanitize_glyph_text(text: str) -> str:
    """Replace U+2113 (script small l, missing in DejaVu Serif) with Latin 'L'."""
    return str(text).replace("\u2113", "L")


def segment_cairo_runs(
    text: str,
    default_font: str = "Liberation Serif",
    math_font: str = "DejaVu Math TeX Gyre",
    dingbat_font: str = "DejaVu Sans Mono",
) -> list[tuple[str, str]]:
    """Split a string into (substring, font_family) runs so PyCairo/SVG writers avoid tofu boxes."""
    clean = sanitize_glyph_text(text)
    if not clean:
        return []
    runs: list[tuple[str, str]] = []
    cur: list[str] = []
    cur_font: str | None = None
    for ch in clean:
        target = math_font if ch in MATH_GLYPHS else dingbat_font if ch in DINGBAT_GLYPHS else default_font
        if cur_font is not None and target != cur_font:
            runs.append(("".join(cur), cur_font))
            cur = [ch]
            cur_font = target
        else:
            cur.append(ch)
            cur_font = target
    if cur and cur_font is not None:
        runs.append(("".join(cur), cur_font))
    return runs


def blend(fg, amount: float = 0.18, background=PAPER) -> str:
    """Opaque sRGB mix for fills. amount=0 gives the background."""
    if not 0.0 <= amount <= 1.0:
        raise ValueError("amount must be in [0, 1]")
    return to_hex([a * amount + b * (1.0 - amount) for a, b in zip(to_rgb(fg), to_rgb(background))]).upper()


def luminance(color) -> float:
    def lin(x: float) -> float:
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return sum(v * lin(x) for v, x in zip((0.2126, 0.7152, 0.0722), to_rgb(color)))


def contrast(first, second=PAPER) -> float:
    a, b = sorted((luminance(first), luminance(second)))
    return (b + 0.05) / (a + 0.05)


def darken(color, amount: float) -> str:
    """Mix toward black (keeps hue identity)."""
    return to_hex([c * (1.0 - amount) for c in to_rgb(color)]).upper()


def glass(color, level: str = "fill"):
    """RGBA translucent fill at a named GLASS level (hero/fill/soft/wash)."""
    from matplotlib.colors import to_rgba
    return to_rgba(color, GLASS[level])


def label_ink(preferred=INK, on=PAPER, target: float = 4.5) -> str:
    """Readable ink for text: keep the data hue, darkening it just enough to reach WCAG AA."""
    if contrast(preferred, on) >= target:
        return to_hex(preferred).upper() if not isinstance(preferred, str) else preferred
    rgb = to_rgb(preferred)
    if luminance(on) > 0.4 and (max(rgb) - min(rgb)) > 0.09:  # chromatic ink on light bg -> darker same hue
        for step in range(1, 15):
            cand = darken(preferred, 0.05 * step)
            if contrast(cand, on) >= target:
                return cand
    return max((INK, PAPER, "#000000"), key=lambda c: contrast(c, on))


def font_chain(face: str, preferred: str | None = None, cjk: bool = False) -> list[str]:
    available = {v.name for v in fontManager.ttflist}
    requested = ([preferred] if preferred else []) + list(CHAINS[face])
    fonts = [v for v in requested if v in available]
    if not fonts:
        raise ValueError("No supported typeface found")
    selected = [fonts[0]]
    if cjk:
        extra = next((v for v in CHAINS["cjk"] if v in available), None)
        if extra is None:
            raise ValueError("Specify an installed CJK font and verify label coverage")
        selected.append(extra)
    return list(dict.fromkeys(selected + ["DejaVu Sans"]))


@dataclass(frozen=True)
class PaperStyle:
    theme: str = "navy_rust_plum"
    width_in: float = 6.875
    face: str = "serif"
    preferred_font: str | None = None
    cjk: bool = False
    chrome: str = "academic"
    aspect: str = "2:1"
    surface: str = "auto"

    @classmethod
    def modern(cls, theme: str = "navy_rust_plum", width_in: float = 6.875, aspect: str = "2:1",
               surface: str = "auto", **kwargs) -> "PaperStyle":
        """Optional sans-serif publication style (Liberation Sans / Helvetica + L-axis; use only when requested)."""
        return cls(theme=theme, width_in=width_in, face="sans", chrome="modern", aspect=aspect, surface=surface, **kwargs)

    @classmethod
    def academic(cls, theme: str = "navy_rust_plum", width_in: float = 6.875, aspect: str = "2:1",
                 surface: str = "auto", **kwargs) -> "PaperStyle":
        """Default top-conference academic style (STIXGeneral serif + stix math + fine 0.72/0.48 pt frame)."""
        return cls(theme=theme, width_in=width_in, face="serif", chrome="academic", aspect=aspect, surface=surface, **kwargs)

    @classmethod
    def from_color_card(
        cls,
        card,
        *,
        width_in: float = 6.875,
        aspect: str = "2:1",
        chrome: str = "academic",
        face: str | None = None,
        card_id: str | None = None,
        surface: str | None = None,
        allow_green: bool = False,
        **kwargs,
    ) -> "PaperStyle":
        """Create a PaperStyle directly from a custom, built-in triad, or built-in extended 10+ ColorCard."""
        from .colorcard import EXTENDED_COLOR_CARDS, register_color_card
        eff_allow_green = allow_green or (isinstance(card, str) and card in EXTENDED_COLOR_CARDS)
        cc = register_color_card(card, card_id=card_id, allow_green=eff_allow_green)
        eff_face = face or ("serif" if chrome == "academic" else "sans")
        eff_surface = surface if surface is not None else getattr(cc, "surface", "auto")
        return cls(theme=cc.id, width_in=width_in, face=eff_face, chrome=chrome, aspect=aspect, surface=eff_surface, **kwargs)

    def __post_init__(self):
        from .geometry import normalize_aspect
        from .colorcard import CUSTOM_CARDS, EXTENDED_COLOR_CARDS
        card_obj = None
        if self.theme in THEMES:
            theme_colors = THEMES[self.theme]
            if self.theme in CUSTOM_CARDS:
                card_obj = CUSTOM_CARDS[self.theme]
        elif self.theme in CUSTOM_CARDS:
            card_obj = CUSTOM_CARDS[self.theme]
            theme_colors = card_obj.colors
        elif self.theme in EXTENDED_COLOR_CARDS:
            card_obj = EXTENDED_COLOR_CARDS[self.theme]
            theme_colors = card_obj.colors
        else:
            known = sorted(set(THEMES) | set(EXTENDED_COLOR_CARDS) | set(CUSTOM_CARDS))
            raise ValueError(f"Unknown theme '{self.theme}'. Choose from: {', '.join(known)}")
        if self.face not in ("serif", "sans"):
            raise ValueError("Choose serif or sans")
        if self.chrome not in CHROME_MODES:
            raise ValueError(f"Choose chrome in {CHROME_MODES}")
        if not isfinite(self.width_in) or self.width_in <= 0:
            raise ValueError("Invalid final width")
        canon_aspect, _ = normalize_aspect(self.aspect)
        eff_surface_req = self.surface
        if eff_surface_req in ("auto", "", None) and card_obj is not None and card_obj.surface not in ("auto", "", None):
            eff_surface_req = card_obj.surface
        sf = resolve_surface(eff_surface_req, theme=self.theme, hero=theme_colors[0])
        object.__setattr__(self, "aspect", canon_aspect)
        object.__setattr__(self, "surface", sf.id)
        object.__setattr__(self, "_surface_spec", sf)
        object.__setattr__(self, "_theme_colors", tuple(theme_colors))
        object.__setattr__(self, "_max_chromatic_hues", int(card_obj.max_chromatic_hues) if card_obj is not None else 3)
        object.__setattr__(self, "_card_tier", card_obj.tier if card_obj is not None else "triad")
        object.__setattr__(self, "families", font_chain(self.face, self.preferred_font, self.cjk))

    @property
    def height_in(self) -> float:
        from .geometry import aspect_height
        return aspect_height(self.width_in, self.aspect)

    @property
    def surface_spec(self) -> SurfaceSpec:
        return self._surface_spec

    @property
    def canvas_bg(self) -> str:
        return self._surface_spec.figure_bg

    @property
    def plot_bg(self) -> str:
        return self._surface_spec.axes_bg

    @property
    def plate_bg(self) -> str:
        return self._surface_spec.plate_bg

    @property
    def plate_edge(self) -> str:
        return self._surface_spec.plate_edge

    @property
    def grid_color(self) -> str:
        return self._surface_spec.grid_color

    @property
    def divider_color(self) -> str:
        return self._surface_spec.divider_color

    @property
    def card_bg(self) -> str:
        return self._surface_spec.card_bg

    @property
    def seam_color(self) -> str:
        return self._surface_spec.seam_color

    @property
    def is_tinted_plot(self) -> bool:
        sf = self._surface_spec
        return sf.axes_bg_top.upper() != "#FFFFFF" or sf.axes_bg.upper() != "#FFFFFF"

    def surface_color_at(self, u: float = 0.5, v: float = 0.5, *, plate: bool = False) -> str:
        """Sample exact local gradient hex at normalized coords u in [0,1] (left->right), v in [0,1] (top->bottom)."""
        sf = self._surface_spec
        c_tl = sf.plate_bg_top if plate else sf.axes_bg_top
        c_tr = sf.top_right_plate if plate else sf.top_right_axes
        c_bot = sf.plate_bg_bottom if plate else sf.axes_bg_bottom
        if not sf.has_gradient or (c_tl.upper() == c_bot.upper() and c_tr.upper() == c_bot.upper()):
            return c_tl
        u_c = min(max(float(u), 0.0), 1.0)
        v_c = min(max(float(v), 0.0), 1.0)
        top_c = blend(c_tr, u_c, c_tl) if c_tr.upper() != c_tl.upper() else c_tl
        if sf.gradient == "vertical":
            w = v_c ** 0.82
        elif sf.gradient == "radial":
            r = min(1.0, (((u_c - 0.5) * 1.12) ** 2 + ((v_c - 0.08) * 1.04) ** 2) ** 0.5)
            w = min(1.0, 0.58 * (v_c ** 0.80) + 0.42 * (r ** 1.15))
        elif sf.gradient == "diagonal":
            w = min(1.0, (0.80 * v_c + 0.20 * u_c) ** 0.88)
        else:  # "aurora"
            w = min(1.0, v_c ** 0.78)
        return blend(c_bot, w, top_c)

    def apply_surface_gradient(self, ax, *, kind: str | None = None, zorder: float = -5.0):
        """Attach a coordinate-independent silky BboxImage gradient underlay to any Cartesian axes."""
        sf = self._surface_spec
        for art in list(getattr(ax, "_children", ())):
            if getattr(art, "_pmf_surface_gradient", False):
                art.remove()
        if not sf.has_gradient:
            return None
        from matplotlib.image import BboxImage
        rgba = _gradient_rgba(
            sf.axes_bg_top, sf.axes_bg_bottom,
            top_right_hex=sf.top_right_axes, kind=kind or sf.gradient, size=48,
        )
        im = BboxImage(ax.bbox, origin="upper", interpolation="bicubic", zorder=zorder, clip_on=False)
        im.set_data(rgba)
        im._pmf_surface_gradient = True
        ax.add_artist(im)
        return im

    def with_aspect(self, aspect: str) -> "PaperStyle":
        return PaperStyle(
            theme=self.theme, width_in=self.width_in, face=self.face,
            preferred_font=self.preferred_font, cjk=self.cjk, chrome=self.chrome,
            aspect=aspect, surface=self._surface_spec,
        )

    def with_surface(self, surface: str | SurfaceSpec) -> "PaperStyle":
        return PaperStyle(
            theme=self.theme, width_in=self.width_in, face=self.face,
            preferred_font=self.preferred_font, cjk=self.cjk, chrome=self.chrome,
            aspect=self.aspect, surface=surface,
        )

    def stage_plate(self, ax, x0: float, y0: float, w: float, h: float, *,
                    radius: float = 6.0, zorder: float = 0.1, gradient: str | None = None):
        """Draw a whisper-light gradient rounded architectural stage plate on point-coords canvases."""
        sf = self._surface_spec
        if sf.mode == "white" or (sf.plate_bg_top.upper() == sf.figure_bg.upper() and sf.plate_edge == "none"):
            return None
        from matplotlib.patches import FancyBboxPatch
        has_edge = sf.plate_edge not in ("none", "", None)
        use_grad = sf.has_gradient and sf.plate_bg_top.upper() != sf.plate_bg_bottom.upper()
        patch = FancyBboxPatch(
            (x0, y0), w, h,
            boxstyle=f"round,pad=0.0,rounding_size={radius:.2f}",
            facecolor="none" if use_grad else sf.plate_bg,
            edgecolor=sf.plate_edge if has_edge else "none",
            linewidth=0.58 if has_edge else 0.0,
            zorder=zorder + 0.06,
        )
        patch._pmf_is_backdrop = True
        patch._pmf_backdrop_hex = sf.plate_bg_top
        ax.add_patch(patch)
        if use_grad:
            xlim_old, ylim_old = ax.get_xlim(), ax.get_ylim()
            asp_old = ax.get_aspect()
            rgba = _gradient_rgba(
                sf.plate_bg_top, sf.plate_bg_bottom,
                top_right_hex=sf.top_right_plate, kind=gradient or sf.gradient, size=48,
            )
            im = ax.imshow(
                rgba, extent=(x0, x0 + w, y0, y0 + h), origin="upper",
                aspect=asp_old, interpolation="bicubic", zorder=zorder,
            )
            im.set_clip_path(patch)
            im._pmf_surface_gradient = True
            ax.set_xlim(xlim_old)
            ax.set_ylim(ylim_old)
        return patch

    @property
    def color_card(self):
        from .colorcard import get_color_card
        return get_color_card(self.theme)

    @property
    def colors(self) -> tuple[str, ...]:
        return self._theme_colors

    @property
    def max_chromatic_hues(self) -> int:
        return self._max_chromatic_hues

    @property
    def card_tier(self) -> str:
        return self._card_tier

    def text(self, role: str = "label", *, color=None, on=None, bold: bool | None = None) -> dict:
        size, weight = TYPE[role]
        if self.width_in < 4.5:
            size = {"focus": 11.0, "panel": 8.5, "axis": 8.2, "tick": 7.5}.get(role, size)
        if self.face == "serif" and role not in ("panel", "focus"):
            size += 0.25
        if bold is not None:
            weight = "bold" if bold else "normal"
        ink = color or (MUTED if role == "tick" else INK)
        # Default contrast surface = deepest stop of plot/plate/canvas gradient so text passes WCAG AA everywhere!
        sf = self._surface_spec
        if on is None:
            eff_on = min((sf.axes_bg_top, sf.top_right_axes, sf.axes_bg, self.canvas_bg), key=luminance)
        elif isinstance(on, str) and on.upper() == sf.plate_bg.upper():
            eff_on = min((sf.plate_bg_top, sf.top_right_plate, sf.plate_bg), key=luminance)
        elif isinstance(on, str) and on.upper() == sf.axes_bg.upper():
            eff_on = min((sf.axes_bg_top, sf.top_right_axes, sf.axes_bg), key=luminance)
        else:
            eff_on = on
        return dict(fontfamily=self.families.copy(), fontsize=size, fontweight=weight,
                    color=label_ink(ink, eff_on))

    @classmethod
    def from_log(cls, theme: str, log, *, span: str = "column", **kwargs) -> "PaperStyle":
        from .geometry import template_width
        return cls(theme, width_in=template_width(log, span), **kwargs)

    def figsize(self, *, aspect: str | None = None, **kwargs) -> tuple[float, float]:
        from .geometry import canvas
        return canvas(self.width_in, aspect=aspect or self.aspect, **kwargs)

    def resolve(self, names, *, focus=None, reference=None, colors=None, **context):
        """Resolve and audit paper-wide series colors once."""
        from .palette import audit_colors, choose_colors
        from matplotlib.colors import to_rgba
        names = list(names)
        if colors is not None and any(to_rgba(c)[3] != 1 for c in colors.values()):
            raise ValueError("Provide opaque base colors and pass alpha separately")
        if context.get("adjacent") is not None:
            context["adjacent"] = list(context["adjacent"])
        roles = dict(focus=focus, reference=reference)
        fitted = choose_colors(self, names, colors=colors, **roles, **context)
        report = audit_colors(fitted, **roles, **context)
        report["selection"] = "fixed" if colors is not None else "fitted"
        report["theme"] = self.theme
        specs = self.series(names, colors=fitted, **roles)
        for name, spec in specs.items():
            swatch = report["swatches"][name]
            spec["labelcolor"] = label_ink(swatch["painted"], swatch["background"])
        return specs, report

    def measure(self, label, role: str = "label", *, bold: bool | None = None) -> float:
        import re
        spec = self.text(role, bold=bold)
        prop = FontProperties(family=self.families, size=spec["fontsize"], weight=spec["fontweight"])
        engine = TextToPath()
        # Strip LaTeX math delimiters/braces so mathtext strings don't inflate estimated width
        clean = re.sub(r"\\(?:Delta|tau|sigma|alpha|beta|gamma|mu|theta|pm|times|cdot)\b", "X", str(label))
        clean = re.sub(r"[\$_{}^\\]", "", clean)
        return max(
            (engine.get_text_width_height_descent(t, prop, ismath=False)[0] for t in clean.splitlines()),
            default=0.0,
        )

    def stroke(self, role: str, *, color=None) -> dict:
        width, dash, z = LINES[role]
        sf = self._surface_spec
        if role == "grid":
            return dict(
                color=color or sf.grid_color, linewidth=sf.grid_lw,
                linestyle=sf.grid_style, zorder=z, solid_capstyle="butt",
                dash_capstyle="butt", solid_joinstyle="round",
            )
        default = {
            "grid": sf.grid_color, "axis": MUTED, "zero": INK,
            "primary": self.colors[0], "secondary": self.colors[1], "estimate": INK,
        }
        return dict(
            color=color or default.get(role, MUTED), linewidth=width,
            linestyle=dash, zorder=z, solid_capstyle="butt",
            dash_capstyle="butt", solid_joinstyle="round",
        )

    def series(self, names, *, focus=None, reference=None, colors=None) -> dict:
        names = list(names)
        if not names or any(not isinstance(n, str) or not n.strip() for n in names) or len(names) != len(set(names)):
            raise ValueError("Supply unique non-empty series names")
        if any(k is not None and k not in names for k in (focus, reference)) or (focus is not None and focus == reference):
            raise ValueError("A named focus and reference must be distinct known series")
        if colors is not None and set(colors) != set(names):
            raise ValueError("Use the complete color map")
        rest = [n for n in names if n not in (focus, reference)]
        order = ([focus] if focus else []) + rest
        if colors is None:
            if len(order) > len(self.colors):
                raise ValueError("Use a larger categorical palette or direct labels")
            colors = dict(zip(order, self.colors))
            if reference:
                colors[reference] = MUTED
        out = {}
        has_ref = reference is not None
        shapes = tuple(v for v in MARKERS if not has_ref or v != "D")
        patterns = tuple(v for v in HATCH if not has_ref or v != "//")
        lines = (DASHES[0], DASHES[2], DASHES[3]) if has_ref else DASHES
        for n in names:
            c = to_hex(colors[n]).upper()
            i = order.index(n) if n in order else 0
            ref = n == reference
            role = "reference" if ref else "primary" if n == focus else "secondary"
            dash = LINES[role][1] if ref else lines[i % len(lines)]
            out[n] = dict(
                color=c, marker="D" if ref else shapes[i % len(shapes)],
                linestyle=dash, hatch="//" if ref else patterns[i % len(patterns)],
                line_width=LINES[role][0], labelcolor=label_ink(c),
                fill=blend(c, 0.21), role=role,
            )
        return out

    def line(self, spec: dict, *, markers: bool = False) -> dict:
        out = self.stroke(spec["role"], color=spec["color"])
        ls = spec["linestyle"]
        if isinstance(ls, list):
            ls = (ls[0], tuple(ls[1]))
        out.update(linewidth=spec["line_width"], linestyle=ls)
        if markers:
            out.update(marker=spec["marker"], markersize=4.8, markeredgewidth=0.6, markeredgecolor=PAPER)
        return out

    def panels(self, height_pt: float, *, columns=(1,), rows=(1,), margins=None, gap=(22, 24)) -> list[tuple]:
        width = self.width_in * 72.0
        left, bottom, right, top = margins if margins is not None else (37, 32, 12, 24)
        dx, dy = gap
        if (not columns or not rows or any(not isfinite(v) or v <= 0 for v in (*columns, *rows, height_pt))
                or any(not isfinite(v) or v < 0 for v in (left, bottom, right, top, dx, dy))):
            raise ValueError("Use positive weights and nonnegative point insets")
        w = width - left - right - dx * (len(columns) - 1)
        h = height_pt - bottom - top - dy * (len(rows) - 1)
        if min(w, h) <= 0:
            raise ValueError("Margins and gutters exceed the canvas")
        boxes = []
        y = height_pt - top
        for ry in rows:
            hh = h * ry / sum(rows)
            y -= hh
            x = left
            for cx in columns:
                ww = w * cx / sum(columns)
                boxes.append((x / width, y / height_pt, ww / width, hh / height_pt))
                x += ww + dx
            y -= dy
        return boxes

    def rc(self) -> dict:
        fs = lambda role: self.text(role)["fontsize"]
        sf = self._surface_spec
        is_acad = self.chrome == "academic"
        is_mod = self.chrome == "modern"
        left_spine = self.chrome in ("modern", "academic", "cartesian")
        bottom_spine = self.chrome != "frameless"
        top_right_spine = is_acad
        tick_dir = "in" if is_acad else "out"
        xtick_sz = 0.0 if self.chrome == "frameless" else (2.2 if self.chrome == "editorial" else 2.8)
        ytick_sz = 2.8 if left_spine else 0.0
        edge_col = INK if (is_mod or is_acad) else ("#8FA1B3" if self.chrome == "editorial" else MUTED)
        grid_ls = sf.grid_style if (sf.mode == "panel" or is_acad or is_mod) else "-"
        return {
            "font.family": self.families.copy(),
            "font.size": fs("label"),
            "mathtext.fontset": "stix" if self.face == "serif" else "stixsans",
            "text.color": INK, "axes.labelcolor": INK, "axes.labelsize": fs("axis"),
            "axes.titlesize": fs("panel"), "axes.titleweight": "bold", "axes.labelweight": "bold",
            "axes.titlelocation": "left", "axes.titlepad": 6, "axes.labelpad": 4.5,
            "axes.prop_cycle": mpl.cycler(color=self.colors), "axes.edgecolor": edge_col,
            "axes.linewidth": 0.72 if (is_acad or is_mod) else 0.62,
            "axes.spines.top": top_right_spine, "axes.spines.right": top_right_spine,
            "axes.spines.left": left_spine, "axes.spines.bottom": bottom_spine,
            "axes.grid": False, "axes.axisbelow": True,
            "grid.linewidth": sf.grid_lw, "grid.color": sf.grid_color, "grid.linestyle": grid_ls,
            "legend.frameon": False, "legend.fontsize": fs("legend"),
            "legend.handlelength": 1.9, "legend.handletextpad": 0.45,
            "legend.columnspacing": 1.15, "legend.labelspacing": 0.38,
            "lines.linewidth": LINES["secondary"][0], "lines.scale_dashes": False,
            "lines.solid_capstyle": "butt", "lines.dash_capstyle": "butt",
            "lines.solid_joinstyle": "round", "lines.markersize": 4.8, "hatch.linewidth": 0.42,
            "xtick.labelsize": fs("tick"), "xtick.direction": tick_dir, "xtick.color": INK,
            "xtick.major.size": xtick_sz, "xtick.major.width": 0.62, "xtick.major.pad": 3.0,
            "ytick.labelsize": fs("tick"), "ytick.direction": tick_dir, "ytick.color": INK,
            "ytick.major.size": ytick_sz, "ytick.major.width": 0.62, "ytick.major.pad": 3.0,
            "axes.unicode_minus": True, "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
            "figure.facecolor": sf.figure_bg, "axes.facecolor": sf.axes_bg, "savefig.facecolor": sf.figure_bg,
            "savefig.bbox": None, "savefig.pad_inches": 0,
        }

    def style_axis(self, ax, *, grid: str = "y", zero=None, keep_left: bool | None = None, keep_bottom: bool = True):
        sf = self._surface_spec
        is_acad = self.chrome == "academic"
        is_mod = self.chrome == "modern"
        if getattr(ax, "figure", None) is not None:
            ax.figure._pmf_max_chromatic_hues = max(
                int(getattr(ax.figure, "_pmf_max_chromatic_hues", 3)),
                int(self._max_chromatic_hues),
            )
        ax.set_facecolor(sf.axes_bg)
        self.apply_surface_gradient(ax)
        show_left = (self.chrome in ("modern", "academic", "cartesian")) if keep_left is None else keep_left
        show_bottom = keep_bottom and (self.chrome != "frameless")
        show_box = is_acad and show_left and show_bottom
        ax.spines["top"].set_visible(show_box)
        ax.spines["right"].set_visible(show_box)
        if show_box:
            box_col = darken(sf.divider_color, 0.14) if sf.mode != "white" else "#94A3B8"
            for sp in ("top", "right"):
                ax.spines[sp].set_color(box_col)
                ax.spines[sp].set_linewidth(0.48)
        ax.spines["left"].set_visible(show_left)
        ax.spines["bottom"].set_visible(show_bottom)
        if show_left:
            ax.spines["left"].set_color(INK if (is_mod or is_acad) else MUTED)
            ax.spines["left"].set_linewidth(0.72 if (is_acad or is_mod) else 0.62)
        if show_bottom:
            ax.spines["bottom"].set_color(INK if (is_mod or is_acad) else MUTED)
            ax.spines["bottom"].set_linewidth(0.72 if (is_acad or is_mod) else 0.62)
        if not show_left:
            ax.tick_params(axis="y", length=0, colors=INK)
        else:
            ax.tick_params(axis="y", direction="in" if is_acad else "out", length=2.8, width=0.62, colors=INK)
        if not show_bottom:
            ax.tick_params(axis="x", length=0, colors=INK)
        else:
            ax.tick_params(axis="x", direction="in" if is_acad else "out", length=2.8, width=0.62, colors=INK)
        ax.set_axisbelow(True)
        grid_ls = sf.grid_style if (sf.mode == "panel" or is_acad or is_mod) else "-"
        eff_grid = "both" if (is_acad and grid == "y") else grid
        if eff_grid in ("y", "both"):
            ax.yaxis.grid(True, color=sf.grid_color, linewidth=sf.grid_lw, linestyle=grid_ls, zorder=0.5)
        if eff_grid in ("x", "both"):
            ax.xaxis.grid(True, color=sf.grid_color, linewidth=sf.grid_lw, linestyle=grid_ls, zorder=0.5)
        if zero is not None:
            axis_name, val = zero if isinstance(zero, tuple) else ("y", zero)
            if axis_name == "y":
                ax.axhline(val, **self.stroke("zero"))
            else:
                ax.axvline(val, **self.stroke("zero"))
        return ax

    def top_key(self, fig, entries, *, y: float = 0.985, left: float = 0.02, right: float = 0.98,
                right_note: str | None = None, ncol: int | None = None):
        from matplotlib.lines import Line2D
        from matplotlib.patches import Patch
        handles = []
        for item in entries:
            if isinstance(item, (Line2D, Patch)):
                handles.append(item)
            elif isinstance(item, dict):
                kind = item.get("kind", "marker")
                label = item["label"]
                col = item.get("color", INK)
                if kind == "patch":
                    handles.append(Patch(
                        facecolor=item.get("facecolor", col),
                        edgecolor=item.get("edgecolor", "none"),
                        linewidth=item.get("linewidth", 0.6),
                        hatch=item.get("hatch", ""),
                        label=label,
                    ))
                elif kind == "line":
                    mfc = item.get("markerfacecolor", item.get("mfc", col))
                    mec = item.get("markeredgecolor", col if mfc in (PAPER, self.canvas_bg, self.card_bg) else PAPER)
                    handles.append(Line2D(
                        [0], [0], color=col,
                        linewidth=item.get("linewidth", LINES["primary"][0]),
                        linestyle=item.get("linestyle", item.get("ls", "-")),
                        marker=item.get("marker", None),
                        markersize=item.get("markersize", 5.0),
                        markerfacecolor=mfc,
                        markeredgecolor=mec,
                        markeredgewidth=item.get("markeredgewidth", 0.72),
                        label=label,
                    ))
                else:
                    hollow = item.get("hollow", False)
                    handles.append(Line2D(
                        [0], [0], linestyle="none",
                        marker=item.get("marker", "o"),
                        markersize=item.get("markersize", 5.2),
                        markerfacecolor=self.canvas_bg if hollow else item.get("facecolor", col),
                        markeredgecolor=col if hollow else item.get("edgecolor", self.canvas_bg),
                        markeredgewidth=item.get("markeredgewidth", 0.90 if hollow else 0.45),
                        label=label,
                    ))
            else:
                raise TypeError("top_key entries must be Matplotlib handles or dicts")
        n_cols = ncol if ncol is not None else max(1, len(handles))
        avail_w = (right - left) * self.width_in * 72.0
        est_leg_w = sum(self.measure(h.get_label(), "legend") + 28.0 for h in handles)
        note_w = self.measure(right_note, "tick") if right_note else 0.0
        stack_note = bool(right_note and (est_leg_w + note_w + 18.0 > avail_w))
        h_pt = max(float(fig.get_figheight()) * 72.0, 72.0)

        if stack_note:
            note_art = fig.text(right, y, right_note, ha="right", va="top", **self.text("tick", color=MUTED))
            leg_y = max(0.02, y - 12.5 / h_pt)
            leg = fig.legend(
                handles=handles, loc="upper center", bbox_to_anchor=(0.5 * (left + right), leg_y),
                ncol=n_cols, frameon=False, fontsize=self.text("legend")["fontsize"],
                handlelength=1.8, handletextpad=0.45, columnspacing=1.0, borderaxespad=0.0,
            )
            return leg, note_art

        loc = "upper left" if right_note else "upper center"
        anchor_x = left if right_note else 0.5 * (left + right)
        leg = fig.legend(
            handles=handles, loc=loc, bbox_to_anchor=(anchor_x, y),
            ncol=n_cols, frameon=False, fontsize=self.text("legend")["fontsize"],
            handlelength=1.8, handletextpad=0.45, columnspacing=1.1, borderaxespad=0.0,
        )
        note_art = None
        if right_note:
            note_art = fig.text(right, y - 0.006, right_note, ha="right", va="top",
                                **self.text("tick", color=MUTED))
        return leg, note_art

    def section_header(self, ax, title: str, subtitle: str | None = None, *,
                       loc: str = "center", y: float = 1.06, sub_gap: float = 0.065):
        x = {"left": 0.0, "center": 0.5, "right": 1.0}[loc]
        t_y = y + (sub_gap if subtitle else 0.0)
        t_art = ax.text(x, t_y, title, transform=ax.transAxes, ha=loc, va="bottom", **self.text("panel"))
        s_art = None
        if subtitle:
            s_art = ax.text(x, y, subtitle, transform=ax.transAxes, ha=loc, va="bottom",
                            **self.text("tick", color=MUTED))
            gid = f"sec_{id(t_art)}"
            t_art._pmf_pair_group = gid
            s_art._pmf_pair_group = gid
        return t_art, s_art

    def hero_callout(self, ax, x: float, y: float, value, subtitle: str | None = None, *,
                     color=None, ha: str = "right", va: str = "bottom", transform=None, gap_pt: float = 3.0):
        kw = dict(ha=ha, va=va, zorder=10)
        if transform is not None:
            kw["transform"] = transform
        big = ax.text(x, y, str(value), **self.text("focus", color=color or self.colors[0]), **kw)
        sub = None
        if subtitle:
            sub_kw = dict(ha=ha, va="top", zorder=10, xy=(x, y), xytext=(0, -gap_pt), textcoords="offset points")
            if transform is not None:
                sub_kw["xycoords"] = transform
            sub = ax.annotate(str(subtitle), **self.text("tick", color=MUTED), **sub_kw)
            gid = f"hero_{id(big)}"
            big._pmf_pair_group = gid
            sub._pmf_pair_group = gid
        return big, sub

    def span_bracket(self, ax, x0: float, x1: float, y: float, label, *, color=None,
                     drop_frac: float = 0.04, text_offset_pt: float = 4.0, log_x: bool = False):
        col = color or self.colors[0]
        y0, y1 = ax.get_ylim()
        drop = (y1 - y0) * drop_frac
        ax.plot([x0, x0, x1, x1], [y - drop, y, y, y - drop],
                color=col, linewidth=0.75, solid_capstyle="butt", clip_on=False, zorder=8)
        mid = (x0 * x1) ** 0.5 if (log_x and x0 > 0 and x1 > 0) else 0.5 * (x0 + x1)
        kw = self.text("axis", color=col)
        kw["fontweight"] = "bold"
        return ax.annotate(
            str(label), xy=(mid, y), xytext=(0, text_offset_pt),
            textcoords="offset points", ha="center", va="bottom",
            annotation_clip=False, zorder=9, **kw,
        )

    def group_bracket(self, ax, x0: float, x1: float, y_axes: float, label: str, *,
                      sublabel: str | None = None, color=MUTED, drop_axes: float = 0.032):
        """Architectural top grouping rail (`┌─── label · sublabel ───┐`) in mixed x-data / y-axes coords."""
        from matplotlib.transforms import blended_transform_factory
        trans = blended_transform_factory(ax.transData, ax.transAxes)
        ax.plot([x0, x0, x1, x1], [y_axes - drop_axes, y_axes, y_axes, y_axes - drop_axes],
                color=color, linewidth=0.62, solid_capstyle="butt",
                transform=trans, clip_on=False, zorder=7)
        mid = 0.5 * (x0 + x1)
        txt = f"{label}  ·  {sublabel}" if sublabel else label
        return ax.annotate(
            txt, xy=(mid, y_axes), xycoords=trans, xytext=(0, 3.5), textcoords="offset points",
            ha="center", va="bottom", annotation_clip=False, zorder=8,
            **self.text("tick", color=INK if color == MUTED else color, bold=True),
        )

    def regime_band(self, ax, x0: float, x1: float, *, label: str | None = None,
                    color=None, alpha: float = 0.025, label_y_axes: float = 0.96, log_x: bool = False):
        """Whisper-subtle vertical operating-regime backdrop with hairline dashed boundaries."""
        from matplotlib.colors import to_rgba
        from matplotlib.transforms import blended_transform_factory
        col = color or MUTED
        eff_alpha = max(alpha, 0.042) if (alpha > 0 and self.is_tinted_plot) else alpha
        if eff_alpha > 0:
            ax.axvspan(x0, x1, facecolor=to_rgba(col, eff_alpha), edgecolor="none", zorder=0.4)
        for bx in (x0, x1):
            ax.axvline(bx, color=self.divider_color, linestyle=(0, (2.5, 3.0)), linewidth=0.48, zorder=0.6)
        if label:
            mid = (x0 * x1) ** 0.5 if (log_x and x0 > 0 and x1 > 0) else 0.5 * (x0 + x1)
            trans = blended_transform_factory(ax.transData, ax.transAxes)
            return ax.text(mid, label_y_axes, label, transform=trans, ha="center", va="top",
                           zorder=2, **self.text("tick", color=MUTED, bold=False))
        return None

    def winner_halo(self, ax, x: float, y: float, color=None, *, size: float = 110.0, lw: float = 0.90, zorder: float = 5.5):
        """Concentric editorial target ring (`◎`) highlighting a column/row leader."""
        col = color or self.colors[0]
        art = ax.scatter([x], [y], s=size, marker="o", facecolor="none", edgecolor=col, linewidth=lw, zorder=zorder)
        art._pmf_halo = True
        return art

    def hero_star(self, ax, x: float, y: float, color=None, *, size: float = 114.0, halo: bool = False, zorder: float = 7.0):
        """Unmistakable Best-Paper hero ★ marker with crisp dark rim (halo off by default to avoid swallowing neighbors)."""
        from matplotlib.colors import to_rgba
        col = color or self.colors[0]
        if halo:
            h_art = ax.scatter([x], [y], s=size * 1.85, marker="o", facecolor=to_rgba(col, 0.08),
                               edgecolor=to_rgba(col, 0.35), linewidth=0.60, zorder=zorder - 0.5)
            h_art._pmf_halo = True
        return ax.scatter([x], [y], s=size, marker="*", facecolor=col,
                          edgecolor=darken(col, 0.35), linewidth=0.50, zorder=zorder)

    def pareto_zone(self, ax, x0: float, y0: float, w: float, h: float, *, color=None, label: str | None = None):
        """Crisp hero-accented Pareto sweet-spot highlight zone separated cleanly from substrate & curve wash."""
        from matplotlib.colors import to_rgba
        from matplotlib.patches import FancyBboxPatch
        col = color or self.colors[0]
        pad = min(abs(w), abs(h)) * 0.04
        patch = FancyBboxPatch(
            (x0, y0), w, h, boxstyle=f"round,pad=0.0,rounding_size={pad:.4g}",
            facecolor=to_rgba(self.card_bg, 0.72) if self.is_tinted_plot else to_rgba(col, 0.06),
            edgecolor=to_rgba(col, 0.65),
            linewidth=0.68, linestyle=(0, (3.5, 2.5)), zorder=2.2,
        )
        ax.add_patch(patch)
        if label:
            ax.text(x0 + w * 0.5, y0 + h * 0.94, label, ha="center", va="top", zorder=2.6,
                    **self.text("tick", color=col, bold=True))
        return patch

    def scope_badge(self, ax, text: str, *, loc: str = "lower right", accent: str | None = None):
        """Crisp rounded protocol/scope summary badge tucked cleanly into an open corner of an axes."""
        coords = {
            "lower right": (0.975, 0.045, "right", "bottom"),
            "lower left":  (0.025, 0.045, "left",  "bottom"),
            "upper right": (0.975, 0.955, "right", "top"),
            "upper left":  (0.025, 0.955, "left",  "top"),
        }
        rx, ry, ha, va = coords[loc]
        return ax.text(
            rx, ry, text, transform=ax.transAxes, ha=ha, va=va, zorder=9,
            bbox=dict(boxstyle="round,pad=0.32,rounding_size=0.22",
                      facecolor=self.card_bg, edgecolor=accent or self.divider_color, linewidth=0.55),
            **self.text("tick", color=MUTED, on=self.card_bg, bold=False),
        )

    def inset_card(self, ax, bounds_axes: tuple[float, float, float, float], title: str, *, accent: str | None = None):
        """Create an architectural rounded inset card inside an open quadrant (OSDI/NeurIPS style).

        Returns `(inset_ax, card_patch)` where `inset_ax` sits inside the card with a crisp hero top rule.
        """
        from matplotlib.patches import FancyBboxPatch
        x0, y0, w, h = bounds_axes
        col = accent or self.colors[0]
        card = FancyBboxPatch(
            (x0, y0), w, h, transform=ax.transAxes,
            boxstyle="round,pad=0.012,rounding_size=0.022",
            facecolor=self.card_bg, edgecolor=darken(self.divider_color, 0.25), linewidth=0.58, zorder=6,
        )
        ax.add_patch(card)
        rule_y = y0 + h - 0.125 * h
        ax.plot([x0 + 0.03 * w, x0 + 0.97 * w], [rule_y, rule_y],
                transform=ax.transAxes, color=col, linewidth=0.72, zorder=7)
        ax.text(x0 + 0.5 * w, y0 + h - 0.055 * h, title, transform=ax.transAxes,
                ha="center", va="center", zorder=7, **self.text("tick", color=INK, on=self.card_bg, bold=True))
        ins = ax.inset_axes([x0 + 0.08 * w, y0 + 0.06 * h, 0.84 * w, 0.76 * h], zorder=7)
        ins.set_facecolor(self.card_bg)
        for sp in ins.spines.values():
            sp.set_visible(False)
        return ins, card

    def callout_card(self, ax, x: float, y: float, title: str, subtitle: str | None = None, *,
                     dx: float = 6.0, dy: float = 6.0, color=None, ha: str | None = None,
                     va: str | None = None, bold: bool = True, leader: bool = False):
        """Two-tier typographic callout: bold primary title + muted smaller sub-metric line (+ optional thin leader)."""
        col = color or INK
        ha_ = ha or ("left" if dx >= 0 else "right")
        va_ = va or ("bottom" if dy >= 0 else "top")
        ap = dict(arrowstyle="-", color="#94A3B8", lw=0.45, shrinkA=0, shrinkB=4) if leader else None
        t_kw = self.text("label" if bold else "tick", color=col, bold=bold)
        main = ax.annotate(
            title, xy=(x, y), xytext=(dx, dy), textcoords="offset points",
            ha=ha_, va=va_, zorder=8, arrowprops=ap, **t_kw,
        )
        sub = None
        if subtitle:
            # Place subtitle directly beneath title with clean editorial leading
            if va_ == "bottom":
                main.set_position((dx, dy + 10.5))
                sub = ax.annotate(
                    subtitle, xy=(x, y), xytext=(dx, dy - 0.5), textcoords="offset points",
                    ha=ha_, va="bottom", zorder=8, **self.text("tick", color=MUTED, bold=False),
                )
            else:
                sub = ax.annotate(
                    subtitle, xy=(x, y), xytext=(dx, dy - 11.5), textcoords="offset points",
                    ha=ha_, va="top", zorder=8, **self.text("tick", color=MUTED, bold=False),
                )
            gid = f"cc_{id(main)}"
            main._pmf_pair_group = gid
            sub._pmf_pair_group = gid
        return main, sub

    def record(self) -> dict:
        return dict(
            theme=self.theme, width_in=self.width_in, height_in=self.height_in, aspect=self.aspect,
            surface=self.surface_spec.to_dict(),
            requested_font=self.preferred_font,
            fonts=self.families, face=self.face, chrome=self.chrome, colors=self.colors,
            type_pt={k: self.text(k)["fontsize"] for k in TYPE}, lines_pt=LINES,
        )
