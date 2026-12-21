"""Color-card (swatch) interface: load, validate, register, audit, export JSON, and render visual color cards."""
from __future__ import annotations

import colorsys
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

import matplotlib as mpl
from matplotlib.colors import to_hex, to_rgb, to_rgba
from matplotlib.patches import FancyBboxPatch, Rectangle
import matplotlib.pyplot as plt

from .geometry import resolve_figure_height
from .palette import PALETTE_CATALOG, audit_colors, green_swatches, pair_contrast
from .style import (
    GLASS,
    GRID,
    INK,
    MUTED,
    NEUTRALS,
    PAPER,
    PRIMARY_THEMES,
    SURFACES,
    THEME_SURFACES,
    THEMES,
    PaperStyle,
    SurfaceSpec,
    _gradient_rgba,
    blend,
    label_ink,
    list_surfaces,
    luminance,
    resolve_surface,
)

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
CUSTOM_CARDS: dict[str, "ColorCard"] = {}


def _norm_hex(color: str) -> str:
    if not isinstance(color, str):
        raise ValueError(f"Expected hex color string like '#1F5591', got {color!r}")
    s = color.strip()
    if not s.startswith("#") and re.fullmatch(r"[0-9A-Fa-f]{6}", s):
        s = "#" + s
    if not HEX_RE.fullmatch(s):
        raise ValueError(f"Invalid hex color '{color}'. Use 6-digit '#RRGGBB'.")
    return s.upper()


def _hex_hue_families(colors: Sequence[str], *, chroma_min: float = 0.2, merge_deg: float = 20.0) -> list[str]:
    hues: list[tuple[float, str]] = []
    for hx in colors:
        r, g, b = to_rgb(hx)
        if max(r, g, b) - min(r, g, b) < chroma_min:
            continue
        h, _, _ = colorsys.rgb_to_hls(r, g, b)
        hues.append((h * 360.0, hx))
    fams: list[list[float]] = []
    reps: list[str] = []
    for deg, hx in sorted(hues):
        for f in fams:
            d = min(abs(deg - f[0]), 360.0 - abs(deg - f[0]))
            if d <= merge_deg:
                break
        else:
            fams.append([deg])
            reps.append(hx)
    return reps


def _avg_saturation_pct(colors: Sequence[str]) -> int:
    sats = []
    for hx in colors:
        r, g, b = to_rgb(hx)
        _, s, _ = colorsys.rgb_to_hsv(r, g, b)
        sats.append(s * 100.0)
    return int(round(sum(sats) / max(len(sats), 1)))


@dataclass(frozen=True)
class ColorCard:
    """Immutable semantic color card (3-hue triad OR 10-14 color extended swatchbook + paired luminous surface)."""
    id: str
    colors: tuple[str, ...]
    name: str = ""
    mood: str = ""
    family: str = "hero"
    surface: str = "auto"
    allow_green: bool = False
    source: str = "custom"
    tier: str = "triad"            # "triad" (<=3 chromatic hues) or "extended" (10-14 color library card)
    max_chromatic_hues: int = 3
    colorblind_safe: bool = False
    recommended_for: str = ""

    def __post_init__(self):
        cid = str(self.id).strip()
        if not cid or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_\-.]*", cid):
            raise ValueError(f"Invalid color card id '{self.id}'. Use letters, digits, '_', '-', or '.'.")
        if not self.colors or len(self.colors) < 2:
            raise ValueError("A color card requires at least 2 hex colors (hero and contrast).")
        norm = tuple(_norm_hex(c) for c in self.colors)
        object.__setattr__(self, "id", cid)
        object.__setattr__(self, "colors", norm)
        if not self.name:
            object.__setattr__(self, "name", cid.replace("_", " ").title())
        sf = resolve_surface(self.surface, theme=cid if cid in THEME_SURFACES else None, hero=norm[0])
        if self.surface not in ("auto", "", None):
            object.__setattr__(self, "surface", sf.id)
        object.__setattr__(self, "_surface_spec", sf)
        if self.tier == "extended" and self.max_chromatic_hues <= 3:
            hue_n = len(_hex_hue_families(norm))
            object.__setattr__(self, "max_chromatic_hues", max(6, hue_n))

    @property
    def surface_spec(self) -> SurfaceSpec:
        return self._surface_spec

    @property
    def hero(self) -> str:
        return self.colors[0]

    @property
    def contrast(self) -> str:
        return self.colors[1]

    @property
    def third(self) -> str:
        return self.colors[2] if len(self.colors) > 2 else NEUTRALS[0]

    @property
    def neutrals(self) -> tuple[str, ...]:
        return self.colors[3:] if len(self.colors) > 3 else NEUTRALS

    def glass_levels(self) -> dict[str, dict[str, str]]:
        """Return composited sRGB hex previews of hero/contrast/third at all four GLASS alpha strengths on the paired surface."""
        bg = self.surface_spec.axes_bg
        slots = [("hero", self.hero), ("contrast", self.contrast), ("third", self.third)]
        return {
            slot: {lvl: blend(hx, alpha, bg) for lvl, alpha in GLASS.items()}
            for slot, hx in slots
        }

    def text_inks(self) -> dict[str, dict[str, Any]]:
        """Return auto-darkened WCAG-AA text inks for hero/contrast/third on the paired surface."""
        bg = min((self.surface_spec.axes_bg, self.surface_spec.figure_bg), key=luminance)
        out: dict[str, dict[str, Any]] = {}
        for slot, hx in (("hero", self.hero), ("contrast", self.contrast), ("third", self.third)):
            ink = label_ink(hx, bg)
            out[slot] = {
                "swatch": hx,
                "text_ink": ink,
                "surface_bg": bg,
                "swatch_contrast": pair_contrast(hx, bg)["contrast"],
                "text_contrast": pair_contrast(ink, bg)["contrast"],
            }
        return out

    def audit(self) -> dict[str, Any]:
        """Run zero-green, 3-hue-cap, WCAG contrast, and CIELAB perceptual separation audits on the paired surface."""
        sf = self.surface_spec
        named = {
            "hero": self.hero,
            "contrast": self.contrast,
            "third": self.third,
        }
        rep = audit_colors(named, focus="hero", background=sf.axes_bg)
        greens = green_swatches(self.colors)
        hue_fams = _hex_hue_families(self.colors)
        return {
            "id": self.id,
            "name": self.name,
            "tier": self.tier,
            "n_colors": len(self.colors),
            "avg_saturation_pct": _avg_saturation_pct(self.colors),
            "colorblind_safe": self.colorblind_safe,
            "recommended_for": self.recommended_for,
            "mood": self.mood,
            "source": self.source,
            "surface": sf.id,
            "surface_axes_bg": sf.axes_bg,
            "surface_figure_bg": sf.figure_bg,
            "colors": list(self.colors),
            "chromatic_hue_families": hue_fams,
            "chromatic_hue_count": len(hue_fams),
            "max_chromatic_hues": self.max_chromatic_hues,
            "green_or_teal": greens,
            "no_green_ok": len(greens) == 0 or self.allow_green,
            "hue_cap_ok": len(hue_fams) <= self.max_chromatic_hues,
            "min_contrast": round(rep["min_contrast"], 2),
            "min_delta_l": round(rep["min_delta_l"], 2) if rep["min_delta_l"] is not None else None,
            "min_delta_e": round(rep["min_delta_e"], 2) if rep["min_delta_e"] is not None else None,
            "text_inks": self.text_inks(),
            "glass_levels": self.glass_levels(),
            "warnings": rep["warnings"],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "tier": self.tier,
            "n_colors": len(self.colors),
            "avg_saturation_pct": _avg_saturation_pct(self.colors),
            "colorblind_safe": self.colorblind_safe,
            "recommended_for": self.recommended_for,
            "mood": self.mood,
            "family": self.family,
            "surface": self.surface_spec.id,
            "hero": self.hero,
            "contrast": self.contrast,
            "third": self.third,
            "neutrals": list(self.neutrals),
            "colors": list(self.colors),
            "allow_green": self.allow_green,
            "max_chromatic_hues": self.max_chromatic_hues,
        }

    def sha256(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


def make_color_card(
    card_id: str,
    colors: Sequence[str] | str | None = None,
    *,
    hero: str | None = None,
    contrast: str | None = None,
    third: str | None = None,
    neutrals: Sequence[str] | None = None,
    name: str = "",
    mood: str = "",
    family: str = "hero",
    surface: str = "auto",
    allow_green: bool = False,
    max_chromatic_hues: int | None = None,
    tier: str = "triad",
    colorblind_safe: bool = False,
    recommended_for: str = "",
    source: str = "custom",
) -> ColorCard:
    """Construct and validate a ColorCard from either a hex list/comma-string or named slots."""
    if isinstance(colors, str):
        colors = [c.strip() for c in re.split(r"[\s,;]+", colors.strip()) if c.strip()]
    if colors is not None:
        raw = [_norm_hex(c) for c in colors]
        if len(raw) < 2:
            raise ValueError("Supply at least 2 hex colors (hero, contrast[, third, ...]).")
        if len(raw) == 2:
            base = raw + [NEUTRALS[0]]
            tail = list(neutrals) if neutrals is not None else list(NEUTRALS[1:])
        elif len(raw) == 3:
            base = raw
            tail = list(neutrals) if neutrals is not None else list(NEUTRALS)
        else:
            base = raw[:3]
            tail = list(neutrals) if neutrals is not None else raw[3:]
        full = tuple(base + [_norm_hex(c) for c in tail])
    else:
        if not (hero and contrast):
            raise ValueError("Provide either `colors=[...]` or named `hero=` and `contrast=` hex colors.")
        base = [_norm_hex(hero), _norm_hex(contrast), _norm_hex(third) if third else NEUTRALS[0]]
        tail = [_norm_hex(c) for c in (neutrals if neutrals is not None else NEUTRALS)]
        full = tuple(base + tail)

    eff_tier = "extended" if (tier == "extended" or len(full) >= 10) else "triad"
    eff_max_hues = max_chromatic_hues if max_chromatic_hues is not None else (12 if eff_tier == "extended" else 3)

    greens = green_swatches(full)
    if greens and not allow_green:
        raise ValueError(
            f"Color card '{card_id}' contains green/teal swatch(es) {greens}, violating the zero-green default. "
            "Pass allow_green=True only when green is explicitly requested."
        )
    hue_fams = _hex_hue_families(full)
    if len(hue_fams) > eff_max_hues:
        raise ValueError(
            f"Color card '{card_id}' has {len(hue_fams)} chromatic hue families {hue_fams} "
            f"(max {eff_max_hues}). Keep slots 0..2 chromatic and slots 3+ neutral."
        )
    return ColorCard(
        id=card_id,
        colors=full,
        name=name,
        mood=mood,
        family=family,
        surface=surface,
        allow_green=allow_green,
        source=source,
        tier=eff_tier,
        max_chromatic_hues=eff_max_hues,
        colorblind_safe=colorblind_safe,
        recommended_for=recommended_for,
    )


# 12 curated 10-to-12-color Tonal-Luxe, CNS & Museum publication cards for autonomous agent selection.
# Design grammar: deep velvety AA/AAA Hero anchor (slot 0) + contrasting family anchor (slot 1) +
# restrained accent (slot 2) + rich mid-tone peers (slots 3-7) + airy mist/champagne fill tints (slots 8-11).
EXTENDED_COLOR_CARDS: dict[str, ColorCard] = {
    c.id: c for c in (
        ColorCard(
            id="burgundy_slate",
            name="Burgundy Slate · 勃艮第灰 (12)",
            colors=("#713E50", "#526879", "#A56778", "#B59467", "#3B1022", "#2E4352",
                    "#8FA4B3", "#C997A3", "#D5B78C", "#C4CFD6", "#E9D5DB", "#EFE2CE"),
            mood="Tonal-luxe zero-green editorial (AAA wine hero #713E50 + steel slate #526879 + rose mauve & champagne gold)",
            surface="crystal_sky",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="Flagship ML/AI, NLP, reasoning, materials & evaluation papers seeking restrained high-fashion journal authority",
        ),
        ColorCard(
            id="indigo_lilac",
            name="Indigo Lilac · 靛蓝丁香 (12)",
            colors=("#414A78", "#8B739F", "#A69269", "#6978A6", "#0E1D44", "#6C577E",
                    "#A5B4D1", "#B7A1C8", "#C7B38A", "#DCE3F0", "#DDD0E6", "#EAE0CC"),
            mood="Rational zero-green tonal-luxe (AAA ink indigo #414A78 + soft lilac #8B739F + antique sand gold #A69269)",
            surface="rose_petal",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="Statistics, theoretical ML, systems modeling, safety & multi-backbone benchmarks needing crisp legibility",
        ),
        ColorCard(
            id="glacier_teal",
            name="Glacier Teal · 冰川蓝绿 (12)",
            colors=("#315C6B", "#538A95", "#B0A27A", "#607D8B", "#00232D", "#395561",
                    "#8CB9BB", "#A5BCC7", "#C6B992", "#C9DEDA", "#DCE6EC", "#E5DDC8"),
            mood="Clear cool aquatic tonal ramp (AAA deep glacier #315C6B + sea-glass teal #538A95 + warm champagne sand #B0A27A)",
            surface="rose_petal",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=False,
            recommended_for="Systems, networking, OS, distributed infrastructure, robotics & physical-science benchmarks",
        ),
        ColorCard(
            id="dusk_purple_rose",
            name="Dusk Purple Rose · 暮紫玫瑰 (12)",
            colors=("#655675", "#A96F80", "#6D8067", "#9382A3", "#261A34", "#784555",
                    "#CF9CAA", "#A7B6A1", "#C0B3CD", "#E8C9CE", "#E4DCEB", "#DCE4D8"),
            mood="Gentle layered zero-green journal palette (velvet dusk plum #655675 + antique rose #A96F80 + quiet sage #6D8067)",
            surface="crystal_sky",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="Multimodal, computer vision, generative modeling, alignment & calm human-centric empirical papers",
        ),
        ColorCard(
            id="sage_violet",
            name="Sage & Violet · 鼠尾草紫 (12)",
            colors=("#4C6B58", "#817799", "#B49A62", "#6F8F7B", "#1F3B2B", "#221B36",
                    "#A7BCA3", "#B5A8C6", "#D4B77A", "#D9E3D2", "#DED6E7", "#E9DCC3"),
            mood="Colorblind-safe botanical tonal-luxe (deep pine sage #4C6B58 + misty violet #817799 + warm ochre sand #B49A62)",
            surface="rose_petal",
            allow_green=True,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="Biology, scientific computing, verification & multi-group studies wanting restful CB-safe hierarchy",
        ),
        ColorCard(
            id="smoked_lilac_garden",
            name="Smoked Lilac Garden · 熏紫春庭 (12)",
            colors=("#5B4789", "#6C8D72", "#5C8FA5", "#B68692", "#22154D", "#947CC4",
                    "#8992A0", "#DBC496", "#A4C8AA", "#A4CDDF", "#EEB8C6", "#DFD0ED"),
            mood="Airy high-craft multi-hue editorial (royal smoked lilac #5B4789 + spring sage, glacier sky, dusty rose & gold)",
            surface="sky_blush_aurora",
            allow_green=True,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=8,
            colorblind_safe=False,
            recommended_for="Multi-category 5–10 series leaderboards, ablation portfolios & interdisciplinary AI papers",
        ),
        ColorCard(
            id="burgundy_indigo_luxe",
            name="Burgundy-Indigo Luxe · 勃艮第×靛蓝 (12)",
            colors=("#634167", "#465681", "#916D95", "#B59467", "#38091E", "#19244A",
                    "#657091", "#BBA4C2", "#9BA5C3", "#CEB58B", "#CBD1E1", "#E4DBE9"),
            mood="Dual-anchor zero-green luxe blend (velvet wine-plum #634167 + slate indigo #465681 + dusty orchid & champagne)",
            surface="crystal_sky",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="High-stakes security, verification, consensus & two-regime opposing system comparisons",
        ),
        ColorCard(
            id="glacier_dusk_horizon",
            name="Glacier-Dusk Horizon · 冰川×暮紫 (12)",
            colors=("#2C5575", "#7E7899", "#6C88A6", "#B68878", "#1B3B54", "#5D5678",
                    "#475A77", "#9EB8CF", "#B3AECA", "#E2BDAD", "#CEDFEA", "#E9E7DE"),
            mood="Nordic marine-to-iris zero-green tonal palette (deep fjord blue #2C5575 + misty iris #7E7899 + soft peach-clay)",
            surface="rose_petal",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=False,
            recommended_for="Distributed systems, ML compilers, hardware & latency/throughput frontier studies",
        ),
        ColorCard(
            id="cns_coral_slate",
            name="CNS #27 Coral Slate · 珊瑚海岩 (11)",
            colors=("#334A55", "#E76E50", "#4D9A8E", "#E18D64", "#3A6F6F", "#70A68B",
                    "#92AF81", "#E4C57B", "#E6B471", "#A5B47E", "#BCBC80"),
            mood="Real CNS journal extraction (ocean slate #334A55 + sunlit coral #E76E50 + sea-glass teal #4D9A8E & warm ochre)",
            surface="lilac_aurora",
            allow_green=True,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=8,
            colorblind_safe=False,
            recommended_for="Nature/Science/Cell-style empirical studies needing vivid yet tasteful slate-vs-coral contrast",
        ),
        ColorCard(
            id="cns_vintage_editorial",
            name="CNS #47 Vintage Editorial · 复古雅致 (10)",
            colors=("#724E58", "#4B565B", "#61A0A8", "#CC7E63", "#D87C7C", "#919E8B",
                    "#D7AB82", "#EFA18D", "#787464", "#6E7074"),
            mood="Classic refined zero-green journal vintage (wine plum #724E58 + slate charcoal #4B565B + sea-teal & terracotta)",
            surface="crystal_sky",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=8,
            colorblind_safe=False,
            recommended_for="Broad 6–10 method comparisons wanting classic Nature/CNS editorial gravitas without neon hues",
        ),
        ColorCard(
            id="met_hiroshige",
            name="MetBrewer · Hiroshige (10)",
            colors=("#1E466E", "#E76254", "#528FAD", "#EF8A47", "#376795", "#F7AA58",
                    "#72BCD5", "#FFD06F", "#AADCE0", "#8B8890"),
            mood="Utagawa Hiroshige ukiyo-e (CB-safe, Zero-Green): deep lake indigo #1E466E opposing warm coral-apricot #E76254",
            surface="lilac_aurora",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="High-clarity warm-vs-cool tradeoffs and diverging regimes needing strict CB safety & zero green",
        ),
        ColorCard(
            id="met_demuth",
            name="MetBrewer · Demuth (10)",
            colors=("#41485F", "#9B332B", "#D39A2D", "#5D6174", "#B64F32", "#262D42",
                    "#8B8B99", "#F7C267", "#591C19", "#B9B9B8"),
            mood="Charles Demuth matte museum editorial (CB-safe, Zero-Green): deep slate #41485F, matte brick #9B332B & gold",
            surface="crystal_sky",
            allow_green=False,
            source="builtin_extended",
            tier="extended",
            max_chromatic_hues=6,
            colorblind_safe=True,
            recommended_for="Authoritative papers needing zero-green CB-safe gravitas and crisp monochrome print separation",
        ),
    )
}


def list_extended_color_cards() -> list[ColorCard]:
    """Return the 12 curated built-in 10-to-12-color cards for autonomous agent selection."""
    return list(EXTENDED_COLOR_CARDS.values())


def _builtin_cards() -> dict[str, ColorCard]:
    catalog_by_id = {p["id"]: p for p in PALETTE_CATALOG}
    cards: dict[str, ColorCard] = {}
    for pid in PRIMARY_THEMES:
        entry = catalog_by_id.get(pid, {})
        cols = tuple(_norm_hex(c) for c in THEMES[pid])
        cards[pid] = ColorCard(
            id=pid,
            colors=cols,
            name=pid.replace("_", " ").title(),
            mood=entry.get("mood", ""),
            family=entry.get("family", "hero"),
            surface=THEME_SURFACES.get(pid, "auto"),
            allow_green=False,
            source="builtin",
            tier="triad",
            max_chromatic_hues=3,
        )
    return cards


def get_color_card(card_id: str) -> ColorCard:
    """Look up a built-in triad, built-in extended 10+ color card, or registered custom ColorCard by ID."""
    if card_id in CUSTOM_CARDS:
        return CUSTOM_CARDS[card_id]
    if card_id in EXTENDED_COLOR_CARDS:
        return EXTENDED_COLOR_CARDS[card_id]
    builtins = _builtin_cards()
    if card_id in builtins:
        return builtins[card_id]
    if card_id in THEMES:
        cols = tuple(_norm_hex(c) for c in THEMES[card_id])
        return ColorCard(id=card_id, colors=cols, source="builtin")
    known = sorted(set(builtins) | set(EXTENDED_COLOR_CARDS) | set(CUSTOM_CARDS))
    raise KeyError(f"Unknown color card '{card_id}'. Available: {', '.join(known)}")


def list_color_cards(*, include_custom: bool = True, include_extended: bool = False) -> list[ColorCard]:
    """Return built-in triad cards, optionally including the 12 extended 10+ color cards and registered custom cards."""
    cards = list(_builtin_cards().values())
    seen = {c.id for c in cards}
    if include_extended:
        for cid, card in EXTENDED_COLOR_CARDS.items():
            if cid not in seen:
                cards.append(card)
                seen.add(cid)
    if include_custom:
        for cid, card in CUSTOM_CARDS.items():
            if cid not in seen:
                cards.append(card)
                seen.add(cid)
    return cards


def _card_from_mapping(data: Mapping[str, Any], *, allow_green: bool = False, source: str = "custom") -> ColorCard:
    cid = str(data.get("id") or data.get("name") or "custom_card").strip()
    eff_green = bool(allow_green or data.get("allow_green", False))
    eff_surface = str(data.get("surface", "auto"))
    if "hero" in data and "contrast" in data and not data.get("colors"):
        return make_color_card(
            cid,
            hero=data["hero"],
            contrast=data["contrast"],
            third=data.get("third"),
            neutrals=data.get("neutrals"),
            name=str(data.get("name", "")),
            mood=str(data.get("mood", "")),
            family=str(data.get("family", "hero")),
            surface=eff_surface,
            allow_green=eff_green,
            source=source,
        )
    return make_color_card(
        cid,
        colors=data.get("colors"),
        neutrals=data.get("neutrals"),
        name=str(data.get("name", "")),
        mood=str(data.get("mood", "")),
        family=str(data.get("family", "hero")),
        surface=eff_surface,
        allow_green=eff_green,
        source=source,
    )


def load_color_cards(path: str | Path, *, allow_green: bool = False) -> list[ColorCard]:
    """Load one or more ColorCard definitions from a JSON file (single card or {'cards': [...]})."""
    p = Path(path)
    doc = json.loads(p.read_text(encoding="utf-8"))
    src = str(p)
    if isinstance(doc, list):
        return [_card_from_mapping(item, allow_green=allow_green, source=src) for item in doc]
    if isinstance(doc, Mapping):
        if "cards" in doc and isinstance(doc["cards"], list):
            return [_card_from_mapping(item, allow_green=allow_green, source=src) for item in doc["cards"]]
        return [_card_from_mapping(doc, allow_green=allow_green, source=src)]
    raise ValueError(f"Unsupported color card JSON structure in {p}")


def load_color_card(
    source: ColorCard | Mapping[str, Any] | Sequence[str] | str | Path,
    *,
    card_id: str | None = None,
    allow_green: bool = False,
) -> ColorCard:
    """Load a single ColorCard from a ColorCard object, built-in ID, JSON path, mapping, or hex sequence."""
    if isinstance(source, ColorCard):
        if not allow_green and green_swatches(source.colors) and not source.allow_green:
            raise ValueError(f"Color card '{source.id}' contains green/teal swatches")
        return source
    if isinstance(source, Mapping):
        if "cards" in source and isinstance(source["cards"], list):
            cards = [_card_from_mapping(item, allow_green=allow_green) for item in source["cards"]]
            if card_id is not None:
                for c in cards:
                    if c.id == card_id:
                        return c
                raise KeyError(f"Card '{card_id}' not found in swatchbook (available: {[c.id for c in cards]})")
            if len(cards) == 1:
                return cards[0]
            raise ValueError(f"Swatchbook contains {len(cards)} cards; pass card_id= to select one.")
        return _card_from_mapping(source, allow_green=allow_green)
    if isinstance(source, Path) or (isinstance(source, str) and (
        source.endswith(".json") or Path(source).is_file()
    )):
        cards = load_color_cards(Path(source), allow_green=allow_green)
        if card_id is not None:
            for c in cards:
                if c.id == card_id:
                    return c
            raise KeyError(f"Card '{card_id}' not found in {source} (available: {[c.id for c in cards]})")
        if len(cards) == 1:
            return cards[0]
        raise ValueError(f"{source} contains {len(cards)} color cards; pass --card-id / card_id= to select one.")
    if isinstance(source, str):
        if "," in source or source.strip().startswith("#"):
            return make_color_card(card_id or "custom_card", colors=source, allow_green=allow_green)
        return get_color_card(source)
    if isinstance(source, Sequence):
        return make_color_card(card_id or "custom_card", colors=source, allow_green=allow_green)
    raise TypeError(f"Unsupported color card source: {type(source).__name__}")


def register_color_card(
    card: ColorCard | Mapping[str, Any] | Sequence[str] | str | Path,
    *,
    card_id: str | None = None,
    allow_green: bool = False,
    overwrite: bool = True,
) -> ColorCard:
    """Register a custom or extended ColorCard into figkit's runtime registry (`CUSTOM_CARDS` + zero-green `THEMES`)."""
    cc = load_color_card(card, card_id=card_id, allow_green=allow_green)
    if cc.id in _builtin_cards() and cc.source not in ("builtin", "builtin_extended") and not overwrite:
        raise ValueError(f"Cannot overwrite built-in color card '{cc.id}' with overwrite=False")
    if cc.id in CUSTOM_CARDS and not overwrite:
        raise ValueError(f"Color card '{cc.id}' is already registered; pass overwrite=True to replace")
    if cc.source != "builtin_extended":
        CUSTOM_CARDS[cc.id] = cc
    if not green_swatches(cc.colors):
        THEMES[cc.id] = cc.colors
    return cc


def color_card_template(card_id: str = "my_paper_card") -> dict[str, Any]:
    """Return a clean, editable JSON color-card template ready to customize."""
    return {
        "id": card_id,
        "name": "Custom Paper Triad",
        "mood": "Deep hero + warm contrast + muted third (zero green; neutrals auto-appended)",
        "family": "hero",
        "surface": "sky_blush_aurora",
        "hero": "#1D4E89",
        "contrast": "#C8553D",
        "third": "#6D597A",
        "neutrals": list(NEUTRALS),
        "allow_green": False,
    }


def export_color_card_json(
    cards: ColorCard | Sequence[ColorCard] | str | None,
    out_path: str | Path,
) -> Path:
    """Export one ColorCard or a swatchbook list to JSON."""
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if cards is None:
        payload: Any = {"cards": [c.to_dict() for c in list_color_cards()]}
    elif isinstance(cards, (ColorCard, str)):
        cc = load_color_card(cards)
        payload = cc.to_dict()
    else:
        payload = {"cards": [load_color_card(c).to_dict() for c in cards]}
    p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def _gray_hex(color: str) -> str:
    lum = luminance(color)
    # Approximate sRGB gray matching perceptual luminance for B&W print preview
    v = 12.92 * lum if lum <= 0.0031308 else 1.055 * (lum ** (1.0 / 2.4)) - 0.055
    v = min(max(v, 0.0), 1.0)
    return to_hex((v, v, v)).upper()


def render_color_card(
    cards: ColorCard | Sequence[ColorCard | str | Mapping[str, Any]] | str | Path | None = None,
    *,
    width_in: float = 6.875,
    aspect: str | None = None,
    chrome: str = "academic",
    title: str | None = None,
    out_path: str | Path | None = None,
    dpi: int = 300,
):
    """Render a publication-grade visual Color Card / Swatch Sheet obeying strict 1:1 or 2:1 aspect ratios.

    Displays for each card:
      - Hero / Contrast / Third / Neutrals swatches with #HEX and auto-darkened WCAG-AA text ink ('Aa')
      - 4 GLASS alpha ramp strips (hero 0.90 / fill 0.72 / soft 0.24 / wash 0.06)
      - Grayscale B&W print luminance strip + min ΔL / min ΔE / Zero-Green audit summary
    """
    from .primitives.canvas import RenderResult, editorial_canvas

    if cards is None:
        resolved = list_color_cards()
    elif isinstance(cards, (ColorCard, Mapping, str, Path)):
        if isinstance(cards, (str, Path)) and str(cards).endswith(".json") and Path(cards).is_file():
            resolved = load_color_cards(cards)
        else:
            resolved = [load_color_card(cards)]
    else:
        resolved = [load_color_card(c) for c in cards]
    if not resolved:
        raise ValueError("No color cards to render")

    n_cards = len(resolved)
    default_aspect = "1:1" if n_cards >= 3 else "2:1"
    h_in, matched_aspect = resolve_figure_height(width_in, aspect=aspect, default_aspect=default_aspect)
    st = PaperStyle.academic(width_in=width_in, aspect=matched_aspect, surface="white") if chrome == "academic" else PaperStyle.modern(width_in=width_in, aspect=matched_aspect, surface="white")

    with mpl.rc_context(st.rc()):
        fig, ax = editorial_canvas(st, h_in, point_coords=True)
        W, H = width_in * 72.0, h_in * 72.0
        pad_x = 14.0
        top_hdr = 28.0
        bot_pad = 12.0
        hdr = title or (f"Color Card Reference ({n_cards} Zero-Green Triads)" if n_cards > 1 else f"Color Card · {resolved[0].id}")
        ax.text(pad_x, H - 14.0, hdr, ha="left", va="center", **st.text("panel", color=INK))
        ax.text(W - pad_x, H - 14.0, f"Aspect {matched_aspect} · Paired Surface + GLASS (0.90–0.06) + Grayscale",
                ha="right", va="center", **st.text("tick", color=MUTED))

        gap_y = 8.0 if n_cards >= 4 else 12.0
        avail_h = H - top_hdr - bot_pad - gap_y * max(n_cards - 1, 0)
        card_h = avail_h / n_cards
        inner_w = W - 2.0 * pad_x

        for idx, card in enumerate(resolved):
            aud = card.audit()
            sf = card.surface_spec
            y_top = H - top_hdr - idx * (card_h + gap_y)
            y_bot = y_top - card_h

            # Card backdrop: whisper-light gradient matching the card's paired substrate!
            use_g = sf.has_gradient and sf.axes_bg_top.upper() != sf.axes_bg_bottom.upper()
            c_frame = FancyBboxPatch(
                (pad_x, y_bot), inner_w, card_h,
                boxstyle="round,pad=0.0,rounding_size=4.0",
                facecolor="none" if use_g else sf.axes_bg, edgecolor=sf.divider_color, linewidth=0.75, zorder=1.2,
            )
            c_frame._pmf_is_backdrop = True
            c_frame._pmf_backdrop_hex = sf.axes_bg_top
            ax.add_patch(c_frame)
            if use_g:
                im_c = ax.imshow(
                    _gradient_rgba(sf.axes_bg_top, sf.axes_bg_bottom, top_right_hex=sf.top_right_axes, kind=sf.gradient, size=40),
                    extent=(pad_x, pad_x + inner_w, y_bot, y_top), origin="upper",
                    aspect="equal", interpolation="bicubic", zorder=1.0,
                )
                im_c.set_clip_path(c_frame)
                ax.set_xlim(0.0, W); ax.set_ylim(0.0, H)

            # Card header strip: ID + paired surface gradient + audit metrics
            hdr_y = y_top - min(13.0, card_h * 0.17)
            if use_g and sf.top_right_axes.upper() != sf.axes_bg_top.upper():
                sf_lbl = f"{sf.id} ({sf.axes_bg_top}/{sf.top_right_axes}→#FFF)"
            elif use_g:
                sf_lbl = f"{sf.id} ({sf.axes_bg_top}→{sf.axes_bg_bottom})"
            else:
                sf_lbl = f"{sf.id} ({sf.axes_bg})"
            ax.text(pad_x + 9.0, hdr_y, f"{card.id}  ·  {sf_lbl}", ha="left", va="center", zorder=4,
                    **st.text("label", color=card.hero, on=sf.axes_bg_top, bold=True))
            dl_s = f"min ΔL={aud['min_delta_l']:.0f}" if aud["min_delta_l"] is not None else ""
            de_s = f"min ΔE={aud['min_delta_e']:.0f}" if aud["min_delta_e"] is not None else ""
            g_tag = "Zero-Green" if not aud["green_or_teal"] else f"Green:{len(aud['green_or_teal'])}"
            meta_txt = " · ".join(p for p in (g_tag, dl_s, de_s, f"WCAG≥{aud['min_contrast']:.1f}") if p)
            ax.text(pad_x + inner_w - 9.0, hdr_y, meta_txt, ha="right", va="center", zorder=4,
                    **st.text("tick", color=MUTED, on=sf.axes_bg_top))

            # Swatch blocks: 3 primary chromatic slots + neutral strip
            body_top = y_top - min(24.0, card_h * 0.30)
            body_bot = y_bot + 7.0
            body_h = max(body_top - body_bot, 18.0)

            slots = [
                ("Hero", card.hero),
                ("Contrast", card.contrast),
                ("Third", card.third),
            ]
            # Layout across card width: 3 primary swatches (68%) + Neutrals column (28%)
            sw_x0 = pad_x + 9.0
            sw_total_w = inner_w - 18.0
            neut_w = sw_total_w * 0.25
            prim_gap = 8.0
            prim_w = (sw_total_w - neut_w - prim_gap * 3.0) / 3.0

            main_h = body_h * 0.54
            glass_h = body_h * 0.20
            gray_h = body_h * 0.14
            v_gap = max((body_h - main_h - glass_h - gray_h) / 2.0, 1.5)

            y_main = body_top - main_h
            y_glass = y_main - v_gap - glass_h
            y_gray = y_glass - v_gap - gray_h

            for si, (role_lbl, hx) in enumerate(slots):
                sx = sw_x0 + si * (prim_w + prim_gap)
                # Solid swatch
                ax.add_patch(Rectangle(
                    (sx, y_main), prim_w, main_h,
                    facecolor=hx, edgecolor="none", zorder=3,
                ))
                on_col = label_ink(PAPER, hx)
                lbl_s = f"{role_lbl}  {hx}"
                ax.text(sx + 5.0, y_main + main_h * 0.56, lbl_s, ha="left", va="center", zorder=5,
                        **st.text("tick", color=on_col, bold=True, on=hx))
                ink_info = aud["text_inks"][role_lbl.lower()]
                if main_h >= 24.0:
                    ax.text(sx + 5.0, y_main + main_h * 0.22,
                            f"Ink {ink_info['text_ink']} ({ink_info['text_contrast']:.1f}:1)",
                            ha="left", va="center", zorder=5,
                            **st.text("tick", color=on_col, bold=False, on=hx))

                # 4-step GLASS ramp strip
                gw = prim_w / 4.0
                for gi, (lvl, alpha_v) in enumerate(GLASS.items()):
                    ax.add_patch(Rectangle(
                        (sx + gi * gw, y_glass), gw, glass_h,
                        facecolor=to_rgba(hx, alpha_v), edgecolor=PAPER, linewidth=0.6, zorder=3,
                    ))

                # Grayscale print preview bar
                ax.add_patch(Rectangle(
                    (sx, y_gray), prim_w, gray_h,
                    facecolor=_gray_hex(hx), edgecolor="none", zorder=3,
                ))

            # Neutrals block (slots 3+)
            nx = sw_x0 + 3.0 * (prim_w + prim_gap)
            n_list = list(card.neutrals[:4])
            nw = neut_w / max(len(n_list), 1)
            for ni, nhx in enumerate(n_list):
                ax.add_patch(Rectangle(
                    (nx + ni * nw, y_main), nw, main_h,
                    facecolor=nhx, edgecolor=PAPER, linewidth=0.7, zorder=3,
                ))
                ax.add_patch(Rectangle(
                    (nx + ni * nw, y_glass), nw, glass_h,
                    facecolor=to_rgba(nhx, GLASS["soft"]), edgecolor=PAPER, linewidth=0.6, zorder=3,
                ))
                ax.add_patch(Rectangle(
                    (nx + ni * nw, y_gray), nw, gray_h,
                    facecolor=_gray_hex(nhx), edgecolor=PAPER, linewidth=0.5, zorder=3,
                ))

        if n_cards > 1:
            fig._pmf_is_swatchbook = True

        res = RenderResult(
            fig=fig,
            axes={"canvas": ax},
            archetype="color_card",
            width_in=width_in,
            height_in=h_in,
            panels_dist={},
            meta={
                "cards": [c.id for c in resolved],
                "aspect": matched_aspect,
                "aspect_ratio": round(width_in / h_in, 4),
            },
        )
        if out_path is not None:
            p = Path(out_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            ext = p.suffix.lower().lstrip(".") or "png"
            with mpl.rc_context({"pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none"}):
                fig.savefig(p, format=ext, dpi=dpi, bbox_inches=None, pad_inches=0, facecolor=fig.get_facecolor())
        return res


def render_extended_color_cards(
    cards: Sequence[ColorCard | str] | None = None,
    *,
    width_in: float = 9.0,
    aspect: str = "1:1",
    chrome: str = "academic",
    title: str | None = None,
    out_path: str | Path | None = None,
    dpi: int = 240,
):
    """Render the full 10-to-12-color tonal-luxe, CNS & museum swatch gallery.

    Slots 0..2 are high-contrast Hero / Contrast / Third anchors; slots 3..7 are rich mid-tones;
    slots 8..11 are soft mist/champagne fill tints. Obeys strict 1:1 / 2:1 aspect ratio with 0 hazards.
    """
    from .primitives.canvas import RenderResult, editorial_canvas

    resolved = [load_color_card(c, allow_green=True) for c in cards] if cards is not None else list_extended_color_cards()
    if not resolved:
        raise ValueError("No extended color cards to render")

    h_in, matched_aspect = resolve_figure_height(width_in, aspect=aspect, default_aspect="1:1")
    st = (
        PaperStyle.academic(width_in=width_in, aspect=matched_aspect, surface="white")
        if chrome == "academic"
        else PaperStyle.modern(width_in=width_in, aspect=matched_aspect, surface="white")
    )

    with mpl.rc_context(st.rc()):
        fig, ax = editorial_canvas(st, h_in, point_coords=True)
        W, H = width_in * 72.0, h_in * 72.0
        pad_x = 14.0
        top_hdr = 30.0
        bot_pad = 10.0
        hdr = title or f"Extended 10–12 Color Cards ({len(resolved)} Tonal-Luxe, CNS & Museum Palettes)"
        ax.text(pad_x, H - 14.0, hdr, ha="left", va="center", **st.text("panel", color=INK))
        ax.text(W - pad_x, H - 14.0, f"Aspect {matched_aspect} · Slots 0–2 Anchors · Slots 8–11 Soft Fills · Grayscale",
                ha="right", va="center", **st.text("tick", color=MUTED))

        n_cards = len(resolved)
        gap_y = 6.0 if n_cards >= 10 else 9.0
        avail_h = H - top_hdr - bot_pad - gap_y * max(n_cards - 1, 0)
        card_h = avail_h / n_cards
        inner_w = W - 2.0 * pad_x

        for idx, card in enumerate(resolved):
            sf = card.surface_spec
            y_top = H - top_hdr - idx * (card_h + gap_y)
            y_bot = y_top - card_h

            use_g = sf.has_gradient and sf.axes_bg_top.upper() != sf.axes_bg_bottom.upper()
            c_frame = FancyBboxPatch(
                (pad_x, y_bot), inner_w, card_h,
                boxstyle="round,pad=0.0,rounding_size=4.0",
                facecolor="none" if use_g else sf.axes_bg, edgecolor=sf.divider_color, linewidth=0.72, zorder=1.2,
            )
            c_frame._pmf_is_backdrop = True
            c_frame._pmf_backdrop_hex = sf.axes_bg_top
            ax.add_patch(c_frame)
            if use_g:
                im_c = ax.imshow(
                    _gradient_rgba(sf.axes_bg_top, sf.axes_bg_bottom, top_right_hex=sf.top_right_axes, kind=sf.gradient, size=40),
                    extent=(pad_x, pad_x + inner_w, y_bot, y_top), origin="upper",
                    aspect="equal", interpolation="bicubic", zorder=1.0,
                )
                im_c.set_clip_path(c_frame)
                ax.set_xlim(0.0, W); ax.set_ylim(0.0, H)

            hdr_y = y_top - min(10.5, card_h * 0.22)
            sat_pct = _avg_saturation_pct(card.colors)
            tags = [f"{len(card.colors)}c", f"Sat {sat_pct}%", sf.id]
            if not green_swatches(card.colors):
                tags.append("Zero-Green")
            if card.colorblind_safe:
                tags.append("CB-Safe")
            clean_name = re.sub(r"\s*·\s*[^\x00-\x7F]+", "", card.name)
            ax.text(pad_x + 8.0, hdr_y, f"{card.id}  ·  {clean_name}", ha="left", va="center", zorder=4,
                    **st.text("label", color=card.hero, on=sf.axes_bg_top, bold=True))
            ax.text(pad_x + inner_w - 8.0, hdr_y, " · ".join(tags), ha="right", va="center", zorder=4,
                    **st.text("tick", color=MUTED, on=sf.axes_bg_top))

            sw_x0 = pad_x + 8.0
            sw_total_w = inner_w - 16.0
            k = len(card.colors)
            s_gap = 2.6
            sw = (sw_total_w - s_gap * (k - 1)) / k
            body_top = y_top - min(19.0, card_h * 0.42)
            body_bot = y_bot + 4.5
            body_h = max(body_top - body_bot, 14.0)
            gray_h = max(3.6, body_h * 0.19)
            v_gap = 1.6
            main_h = max(body_h - gray_h - v_gap, 9.0)
            y_gray = body_bot
            y_main = body_bot + gray_h + v_gap

            for j, hx in enumerate(card.colors):
                sx = sw_x0 + j * (sw + s_gap)
                light_edge = luminance(hx) > 0.78
                ax.add_patch(FancyBboxPatch(
                    (sx, y_main), sw, main_h,
                    boxstyle="round,pad=0.0,rounding_size=1.8",
                    facecolor=hx, edgecolor="#CFD6E0" if light_edge else "none",
                    linewidth=0.45 if light_edge else 0.0, zorder=3,
                ))
                on_col = label_ink(PAPER, hx)
                ax.text(sx + sw * 0.5, y_main + main_h * 0.5, hx,
                        ha="center", va="center", zorder=5,
                        fontfamily="monospace", fontsize=5.2 if k >= 12 else 5.8,
                        fontweight="bold", color=on_col)
                ax.add_patch(Rectangle(
                    (sx, y_gray), sw, gray_h,
                    facecolor=_gray_hex(hx), edgecolor="none", zorder=3,
                ))

        fig._pmf_is_swatchbook = True
        res = RenderResult(
            fig=fig,
            axes={"canvas": ax},
            archetype="extended_color_cards",
            width_in=width_in,
            height_in=h_in,
            panels_dist={},
            meta={
                "cards": [c.id for c in resolved],
                "aspect": matched_aspect,
                "aspect_ratio": round(width_in / h_in, 4),
            },
        )
        if out_path is not None:
            p = Path(out_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            ext = p.suffix.lower().lstrip(".") or "png"
            with mpl.rc_context({"pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none"}):
                fig.savefig(p, format=ext, dpi=dpi, bbox_inches=None, pad_inches=0, facecolor=fig.get_facecolor())
        return res


def render_surface_sheet(
    surfaces: Sequence[str | SurfaceSpec] | None = None,
    *,
    width_in: float = 6.875,
    aspect: str = "1:1",
    chrome: str = "academic",
    out_path: str | Path | None = None,
    dpi: int = 240,
):
    """Render a 3x3 visual reference sheet comparing all curated publication substrates with live mini-charts."""
    from .primitives.canvas import RenderResult, editorial_canvas

    sfs = [resolve_surface(s) for s in surfaces] if surfaces is not None else list_surfaces()
    if not sfs:
        raise ValueError("No surfaces to render")

    h_in, matched_aspect = resolve_figure_height(width_in, aspect=aspect, default_aspect="1:1")
    st = (
        PaperStyle.academic(width_in=width_in, aspect=matched_aspect, surface="white")
        if chrome == "academic"
        else PaperStyle.modern(width_in=width_in, aspect=matched_aspect, surface="white")
    )

    demo_themes = {
        "sky_blush_aurora": "navy_rust_plum",
        "rose_petal": "cobalt_tangerine_graphite",
        "peach_sunrise": "indigo_amber_rose",
        "crystal_sky": "plum_coral_mist",
        "lilac_aurora": "prussian_ochre_brick",
        "champagne_rose": "navy_rust_plum",
        "editorial_aurora": "rosso_corsa",
        "editorial_blush": "cobalt_tangerine_graphite",
        "white": "navy_rust_plum",
    }

    with mpl.rc_context(st.rc()):
        fig, ax = editorial_canvas(st, h_in, point_coords=True)
        W, H = width_in * 72.0, h_in * 72.0
        pad_x, top_hdr, bot_pad = 14.0, 30.0, 12.0
        ax.text(pad_x, H - 14.0, f"Publication Surface Reference ({len(sfs)} Curated Substrates)",
                ha="left", va="center", **st.text("panel", color=INK))
        ax.text(W - pad_x, H - 14.0, f"Aspect {matched_aspect} · Plot-Tinted (panel) / Paper / White",
                ha="right", va="center", **st.text("tick", color=MUTED))

        ncols = 3 if len(sfs) >= 5 else min(len(sfs), 2)
        nrows = (len(sfs) + ncols - 1) // ncols
        gx, gy = 12.0, 12.0
        cw = (W - 2.0 * pad_x - gx * (ncols - 1)) / ncols
        ch = (H - top_hdr - bot_pad - gy * (nrows - 1)) / nrows

        for idx, sf in enumerate(sfs):
            r, c = divmod(idx, ncols)
            x0 = pad_x + c * (cw + gx)
            y_top = H - top_hdr - r * (ch + gy)
            y0 = y_top - ch
            th = demo_themes.get(sf.id, "navy_rust_plum")
            hero, contrast_c, third_c = THEMES[th][:3]

            # Outer figure canvas preview box
            outer = FancyBboxPatch(
                (x0, y0), cw, ch,
                boxstyle="round,pad=0.0,rounding_size=4.5",
                facecolor=sf.figure_bg, edgecolor="#D0D6DF", linewidth=0.75, zorder=1,
            )
            outer._pmf_is_backdrop = True
            ax.add_patch(outer)

            # Top label inside outer canvas
            ax.text(x0 + 7.5, y_top - 11.0, sf.id, ha="left", va="center", zorder=5,
                    **st.text("label", color=hero, on=sf.figure_bg, bold=True))
            ax.text(x0 + cw - 7.5, y_top - 11.0, sf.mode.upper(), ha="right", va="center", zorder=5,
                    **st.text("tick", color=MUTED, on=sf.figure_bg))

            # Inner plot panel rectangle demonstrating silky gradient + grid + glass bars
            px0, py0 = x0 + 10.0, y0 + 25.0
            pw, ph = cw - 20.0, ch - 46.0
            plot_box = Rectangle(
                (px0, py0), pw, ph,
                facecolor="none" if sf.has_gradient else sf.axes_bg, edgecolor="none", zorder=2.1,
            )
            plot_box._pmf_is_backdrop = True
            plot_box._pmf_backdrop_hex = sf.axes_bg_top
            ax.add_patch(plot_box)
            if sf.has_gradient:
                im_p = ax.imshow(
                    _gradient_rgba(sf.axes_bg_top, sf.axes_bg_bottom, top_right_hex=sf.top_right_axes, kind=sf.gradient, size=40),
                    extent=(px0, px0 + pw, py0, py0 + ph), origin="upper",
                    aspect="equal", interpolation="bicubic", zorder=2.0,
                )
                im_p.set_clip_path(plot_box)
                ax.set_xlim(0.0, W); ax.set_ylim(0.0, H)

            # Gridlines inside mini plot
            for frac in (0.28, 0.56, 0.84):
                gy_l = py0 + ph * frac
                ax.plot([px0, px0 + pw], [gy_l, gy_l], color=sf.grid_color,
                        linewidth=sf.grid_lw, linestyle=sf.grid_style, zorder=2.5)

            # L-axis spines
            ax.plot([px0, px0], [py0, py0 + ph], color=INK, linewidth=0.95, zorder=4)
            ax.plot([px0, px0 + pw], [py0, py0], color=INK, linewidth=0.95, zorder=4)

            # Mini glass bars + elevated card chip
            vals = (0.44, 0.62, 0.84, 0.52)
            cols = (third_c, contrast_c, hero, NEUTRALS[0])
            alphas = (GLASS["fill"], GLASS["fill"], GLASS["hero"], GLASS["soft"])
            bw = pw * 0.14
            for bi, (vf, bc, al) in enumerate(zip(vals, cols, alphas)):
                bx = px0 + pw * (0.14 + bi * 0.21) - 0.5 * bw
                bh = ph * vf
                ax.add_patch(Rectangle((bx, py0 + 0.6), bw, bh, facecolor=to_rgba(bc, al), edgecolor="none", zorder=3.2))
            ax.add_patch(FancyBboxPatch(
                (px0 + 4.5, py0 + ph - 14.5), pw * 0.34, 10.5,
                boxstyle="round,pad=0.0,rounding_size=2.0",
                facecolor=sf.card_bg, edgecolor=sf.divider_color, linewidth=0.55, zorder=4.2,
            ))
            # Crisp footer metadata showing gradient stops
            if sf.has_gradient and sf.top_right_axes.upper() != sf.axes_bg_top.upper():
                foot = f"{sf.axes_bg_top} / {sf.top_right_axes} → #FFF"
            elif sf.has_gradient:
                foot = f"{sf.axes_bg_top} → {sf.axes_bg_bottom}"
            else:
                foot = f"flat {sf.axes_bg}"
            ax.text(x0 + 7.5, y0 + 10.0, foot, ha="left", va="center", zorder=5,
                    **st.text("tick", color=MUTED, on=sf.figure_bg))

        fig._pmf_is_swatchbook = True
        res = RenderResult(
            fig=fig,
            axes={"canvas": ax},
            archetype="surface_sheet",
            width_in=width_in,
            height_in=h_in,
            panels_dist={},
            meta={"surfaces": [s.id for s in sfs], "aspect": matched_aspect, "aspect_ratio": round(width_in / h_in, 4)},
        )
        if out_path is not None:
            p = Path(out_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            ext = p.suffix.lower().lstrip(".") or "png"
            with mpl.rc_context({"pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none"}):
                fig.savefig(p, format=ext, dpi=dpi, bbox_inches=None, pad_inches=0, facecolor=fig.get_facecolor())
        return res
