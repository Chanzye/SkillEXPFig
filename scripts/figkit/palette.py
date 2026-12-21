"""Self-contained zero-green semantic palette catalog, receipt lock, and CIELAB/WCAG contrast audit."""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
from itertools import combinations
import json
from math import dist, isfinite, sqrt
import re
from matplotlib.colors import to_hex, to_rgba

from .style import PAPER, contrast

COLOR_ROLES = ("hero", "categorical", "grayscale", "sequential", "diverging", "cyclic")
CONTINUOUS_ROLES = {"sequential", "diverging", "cyclic"}

# Curated publication palettes. Hero family = six user-approved triads (hero, contrast, third + neutrals).
from .style import NEUTRALS as _N
PALETTE_CATALOG: tuple[dict, ...] = (
    # ---- Hero triads (3 chromatic hues max; indices 3+ are neutrals) ----
    {"id": "navy_rust_plum", "family": "hero", "max_series": 7,
     "mood": "Classic editorial (reference look): deep navy hero + rust contrast + plum third",
     "colors": ["#1F5591", "#B84A27", "#7A459F", *_N]},
    {"id": "indigo_amber_rose", "family": "hero", "max_series": 7,
     "mood": "Warm-cool jewel: ink indigo hero + amber contrast + rose third",
     "colors": ["#2B3A8C", "#C27C1E", "#A2365E", *_N]},
    {"id": "prussian_ochre_brick", "family": "hero", "max_series": 7,
     "mood": "Cartographic / almanac: Prussian blue hero + ochre gold contrast + brick third",
     "colors": ["#174A74", "#C08A2B", "#A13D2D", *_N]},
    {"id": "plum_coral_mist", "family": "hero", "max_series": 7,
     "mood": "Soft monograph: plum hero + coral contrast + mist-blue third",
     "colors": ["#5A2F86", "#CF5A3A", "#4D6E94", *_N]},
    {"id": "cobalt_tangerine_graphite", "family": "hero", "max_series": 7,
     "mood": "Bright engineering: cobalt hero + tangerine contrast + graphite third",
     "colors": ["#2153A3", "#D9702B", "#4A4F57", *_N]},
    {"id": "rosso_corsa", "family": "hero", "max_series": 7,
     "mood": "Racing spotlight: Ferrari Crimson Rosso (#C8102E) hero + Nero Carbonio (#18181B) + Grigio Metallic",
     "colors": ["#C8102E", "#18181B", "#52565E", "#7A8089", "#363940", "#848E9B", "#C8CDD5"]},
    {"id": "blue_slate",       "family": "hero", "max_series": 4,
     "mood": "Ultra-minimal 1-hue focus + grayscale peers",
     "colors": ["#1F5591", "#18181B", "#66717E", "#AAB2BC"]},

    # ---- Categorical: triad + neutrals only (never more than 3 chromatic hues per figure) ----
    {"id": "tol_high_contrast",   "family": "categorical", "max_series": 3,
     "mood": "Paul Tol high-contrast trio",
     "colors": ["#004488", "#DDAA33", "#BB5566"]},
    {"id": "triad_neutral7",      "family": "categorical", "max_series": 7,
     "mood": "Navy-rust-plum triad, remaining classes on slate/gray/graphite (separate them with markers/dashes)",
     "colors": ["#1F5591", "#B84A27", "#7A459F", *_N]},

    # ---- Grayscale (drafts & print proofs) ----
    {"id": "print_grays", "family": "grayscale", "max_series": 5,
     "colors": ["#18181B", "#52565E", "#7B828D", "#A5ACB6", "#CDD2DA"]},

    # ---- Sequential (zero-green perceptual ramps) ----
    {"id": "cividis", "family": "sequential", "mpl_colormap": "cividis",
     "colors": ["#00224E", "#1A386F", "#434E6C", "#61656F", "#7D7C78", "#9B9476", "#BBA96F", "#DDC45C", "#FEE838"]},
    {"id": "blues",   "family": "sequential", "mpl_colormap": "Blues",
     "colors": ["#F7FBFF", "#DEEBF7", "#C6DBEF", "#9ECAE1", "#6BAED6", "#4292C6", "#2171B5", "#08519C", "#08306B"]},
    {"id": "purples", "family": "sequential", "mpl_colormap": "Purples",
     "colors": ["#FCFBFD", "#EFEDF5", "#DADAEB", "#BCBDDC", "#9E9AC8", "#807DBA", "#6A51A3", "#54278F", "#3F007D"]},
    {"id": "plasma",  "family": "sequential", "mpl_colormap": "plasma",
     "colors": ["#0D0887", "#46039F", "#7201A8", "#9C179E", "#BD3786", "#D8576B", "#ED7953", "#FB9F3A", "#F0F921"]},
    {"id": "inferno", "family": "sequential", "mpl_colormap": "inferno",
     "colors": ["#000004", "#1B0C41", "#4A0C6B", "#781C6D", "#A52C60", "#CF4446", "#ED6925", "#FB9B06", "#FCFFA4"]},
    {"id": "magma",   "family": "sequential", "mpl_colormap": "magma",
     "colors": ["#000004", "#180F3D", "#440F76", "#721F81", "#9E2F7F", "#CD4071", "#F1605D", "#FD9668", "#FCFDBF"]},
    {"id": "gray_magnitude", "family": "sequential", "mpl_colormap": "Greys",
     "colors": ["#FFFFFF", "#F0F0F0", "#D9D9D9", "#BDBDBD", "#969696", "#737373", "#525252", "#252525", "#000000"]},

    # ---- Diverging (zero-centered, zero-green) ----
    {"id": "blue_red_zero",      "family": "diverging", "mpl_colormap": "RdBu_r",
     "colors": ["#053061", "#2166AC", "#4393C3", "#92C5DE", "#F7F7F7", "#F4A582", "#D6604D", "#B2182B", "#67001F"]},
    {"id": "purple_orange_zero", "family": "diverging", "mpl_colormap": "PuOr",
     "colors": ["#7F3B08", "#B35806", "#E08214", "#FDB863", "#F7F7F7", "#B2ABD2", "#8073AC", "#542788", "#2D004B"]},
    {"id": "coolwarm_zero",      "family": "diverging", "mpl_colormap": "coolwarm",
     "colors": ["#3B4CC0", "#6282EA", "#8DB0FE", "#B9D0F9", "#DDDCDC", "#F5C4AC", "#F49A7B", "#DD5F4B", "#B40426"]},

    # ---- Cyclic (zero-green angular/periodic) ----
    {"id": "twilight",         "family": "cyclic", "mpl_colormap": "twilight",
     "colors": ["#E2D9E2", "#95B5C7", "#6276BA", "#592A8F", "#2F1436", "#741E4F", "#AC515F", "#C8958B", "#E2D9E2"]},
    {"id": "twilight_shifted", "family": "cyclic", "mpl_colormap": "twilight_shifted",
     "colors": ["#301437", "#592A8F", "#6276BA", "#95B5C7", "#E2D9E2", "#CCA389", "#AC515F", "#741E4F", "#301437"]},
)


def catalog_sha256() -> str:
    return hashlib.sha256(json.dumps(PALETTE_CATALOG, sort_keys=True).encode("utf-8")).hexdigest()


def green_swatches(colors) -> list[str]:
    """Flag green-dominant or teal hex swatches (no-green hard preference)."""
    hits = []
    for c in colors:
        hx = to_hex(c).upper()
        r, g, b = bytes.fromhex(hx[1:])
        if g >= max(r, b) and (g - r) > 0.15 * g:
            hits.append(hx)
    return hits


def pair_contrast(fg: str, bg: str = PAPER) -> dict:
    """Return WCAG contrast ratio and pass/fail checks for normal text (>=4.5) and marks (>=3.0)."""
    ratio = contrast(fg, bg)
    return {
        "fg": to_hex(fg).upper(),
        "bg": to_hex(bg).upper(),
        "contrast": round(ratio, 2),
        "text_aa_ok": ratio >= 4.5,
        "mark_ok": ratio >= 3.0,
    }


def _inks(names, actual) -> dict[str, str]:
    if not isinstance(actual, dict) or set(actual) != set(names) or any(
            not isinstance(c, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in actual.values()):
        raise ValueError("Supply a complete name-to-#RRGGBB mapping")
    return {n: actual[n].upper() for n in names}


def query_paper(paper_id: str, role: str, series, *, hero=None, reference=None,
                color_card=None, card_id: str | None = None, allow_green: bool = False) -> dict:
    """Return all eligible zero-green palettes (plus optional custom color card) for one paper and semantic role."""
    if not isinstance(paper_id, str) or not paper_id.strip():
        raise ValueError("Supply a paper ID")
    if role not in COLOR_ROLES:
        raise ValueError(f"Unknown color role '{role}'. Choose from: {', '.join(COLOR_ROLES)}")
    if not isinstance(series, (list, tuple)) or not series or any(
            not isinstance(n, str) or not n.strip() for n in series) or len(set(series)) != len(series):
        raise ValueError("Supply distinct, nonempty series names in paper order")
    if role == "hero":
        if hero not in series or (reference is not None and (reference not in series or reference == hero)):
            raise ValueError("Name a focus series and optionally a distinct reference")
    elif hero is not None or reference is not None:
        raise ValueError("Use hero and reference only with role 'hero'")
    if role in CONTINUOUS_ROLES and len(series) != 1:
        raise ValueError("Name the measured variable for one continuous scale")

    context = dict(paper_id=paper_id, role=role, series=list(series), hero=hero, reference=reference)
    catalog_entries = list(PALETTE_CATALOG)
    from .colorcard import EXTENDED_COLOR_CARDS, _avg_saturation_pct, register_color_card
    if role in ("hero", "categorical"):
        for cc in EXTENDED_COLOR_CARDS.values():
            catalog_entries.append({
                "id": cc.id,
                "family": role,
                "max_series": len(cc.colors),
                "mood": cc.mood,
                "colors": list(cc.colors),
                "tier": "extended_10plus",
                "n_colors": len(cc.colors),
                "avg_saturation_pct": _avg_saturation_pct(cc.colors),
                "colorblind_safe": cc.colorblind_safe,
                "zero_green": not green_swatches(cc.colors),
                "paired_surface": cc.surface_spec.id,
                "recommended_for": cc.recommended_for,
            })
    custom_card_dict = None
    custom_card_sha = None
    if color_card is not None:
        cc = register_color_card(color_card, card_id=card_id, allow_green=allow_green)
        custom_card_dict = cc.to_dict()
        custom_card_sha = cc.sha256()
        catalog_entries = [p for p in catalog_entries if p["id"] != cc.id] + [{
            "id": cc.id,
            "family": role if role in ("hero", "categorical") else cc.family,
            "max_series": len(cc.colors),
            "mood": cc.mood or f"Custom color card ({cc.name})",
            "colors": list(cc.colors),
            "tier": cc.tier,
            "n_colors": len(cc.colors),
            "avg_saturation_pct": _avg_saturation_pct(cc.colors),
            "paired_surface": cc.surface_spec.id,
        }]

    candidates = {}
    for pal in catalog_entries:
        if pal["family"] != role:
            continue
        colors = list(pal["colors"])
        if role in CONTINUOUS_ROLES:
            scale = {"mpl_colormap": pal["mpl_colormap"]}
            candidates[pal["id"]] = dict(scale=scale, preview=colors, green_or_teal=green_swatches(colors))
        else:
            if len(series) > min(len(colors), pal["max_series"]):
                continue
            order = [n for n in (hero, reference) if n is not None]
            order.extend(n for n in series if n not in (hero, reference))
            assigned = dict(zip(order, colors))
            entry_out = dict(
                tier=pal.get("tier", "triad"),
                n_colors=len(colors),
                mood=pal.get("mood", ""),
                swatches=colors,
                colors={n: assigned[n] for n in series},
                green_or_teal=green_swatches(assigned.values()),
            )
            for opt_k in ("avg_saturation_pct", "colorblind_safe", "zero_green", "paired_surface", "recommended_for"):
                if opt_k in pal:
                    entry_out[opt_k] = pal[opt_k]
            candidates[pal["id"]] = entry_out
    cand_ids = list(candidates)
    # Autonomous selection pool: prioritize curated low-saturation 10-12 color cards AND 6 classic triads.
    extended_pool = [pid for pid in cand_ids if candidates[pid].get("tier") == "extended_10plus"]
    primary_pool = [pid for pid in cand_ids if pid != "blue_slate" and candidates[pid].get("tier") != "extended_10plus"] or cand_ids
    suggested = custom_card_dict["id"] if (custom_card_dict and custom_card_dict["id"] in candidates) else None
    venue_style = "academic"
    pool_for_hint = extended_pool if (len(series) > 7 and extended_pool) else (extended_pool + primary_pool if extended_pool else primary_pool)
    if pool_for_hint:
        digest = int(hashlib.sha256(paper_id.strip().lower().encode("utf-8")).hexdigest()[:8], 16)
        if suggested is None:
            suggested = pool_for_hint[digest % len(pool_for_hint)]
    out = dict(
        context=context,
        library_sha256=catalog_sha256(),
        suggested_for_paper=suggested,
        suggested_venue_style=venue_style,
        selection_guidance=(
            "Inspect references/sheets/color_cards_extended.png (12 tonal-luxe, CNS & museum 10-12 color cards "
            "with velvety AA/AAA Hero anchors at slots 0-2 and airy mist fills at slots 8-11) and "
            "references/sheets/color_cards.png (6 classic zero-green triads), then autonomously select the card "
            "matching your paper's mood and series count with --select <id> --reason '...'. "
            "Keep 1-Hero visual hierarchy (do not rainbow-color every bar in single-metric ablations)."
        ),
        candidates=candidates,
    )
    if custom_card_dict is not None:
        out["custom_color_card"] = custom_card_dict
        out["color_card_sha256"] = custom_card_sha
    return out


def choose_palette(query: dict, palette_id: str, *, actual=None, indices=None, allow_green: bool = False, reason: str = "") -> dict:
    """Lock a verified per-paper palette choice (supports built-in triads, built-in extended 10+ cards, and custom color cards)."""
    from .colorcard import EXTENDED_COLOR_CARDS
    context = query["context"]
    custom_card = query.get("custom_color_card")
    rebuilt = query_paper(**context, color_card=custom_card, allow_green=allow_green) if custom_card else query_paper(**context)
    if query != rebuilt:
        raise ValueError("Query differs from the current catalog or paper context")
    if palette_id not in query["candidates"]:
        raise ValueError(f"Palette '{palette_id}' is not eligible for role '{context['role']}'")
    selected = query["candidates"][palette_id]
    record = dict(
        paper_id=context["paper_id"], context=context,
        library_sha256=query["library_sha256"],
        candidate_ids=list(query["candidates"]), palette_id=palette_id,
    )
    if reason:
        record["selection_reason"] = str(reason).strip()
    if custom_card is not None:
        record["custom_color_card"] = custom_card
        record["color_card_sha256"] = query["color_card_sha256"]
    if "scale" in selected:
        if actual is not None or indices is not None:
            raise ValueError("A continuous scale cannot use nominal series colors")
        return dict(record, scale=selected["scale"], green_or_teal=selected["green_or_teal"])

    series = context["series"]
    swatches = selected["swatches"]
    if indices is None:
        indices = [swatches.index(selected["colors"][name]) for name in series]
    if (not isinstance(indices, (list, tuple)) or len(indices) != len(series)
            or any(type(i) is not int or not 0 <= i < len(swatches) for i in indices)
            or len(set(indices)) != len(indices)):
        raise ValueError("Provide a distinct zero-based swatch index for every series")
    for role_k, expected in [("hero", 0), ("reference", 1)]:
        if context[role_k] is not None and indices[series.index(context[role_k])] != expected:
            raise ValueError("Preserve the declared focus and reference colors")
    base = _inks(series, {name: swatches[i] for name, i in zip(series, indices)})
    paints = _inks(series, base if actual is None else actual)
    greens = green_swatches(paints.values())
    curated_allows_green = (
        palette_id in EXTENDED_COLOR_CARDS
        and EXTENDED_COLOR_CARDS[palette_id].allow_green
        and base == paints
    )
    if greens and not (allow_green or curated_allows_green):
        raise ValueError(f"Green/teal swatch(es) {greens} violate no-green preference (pass allow_green=True only if explicitly requested).")
    if palette_id in EXTENDED_COLOR_CARDS:
        cc = EXTENDED_COLOR_CARDS[palette_id]
        record["tier"] = "extended_10plus"
        record["paired_surface"] = cc.surface_spec.id
    return dict(
        record, indices=list(indices), library_colors=base,
        actual_colors=paints, adjusted=(base != paints), green_or_teal=greens,
    )


def verify_palette(record: dict, paper_id: str, *, actual=None, allow_green: bool = False) -> bool:
    """Re-verify a saved palette receipt against the catalog (built-in triads, extended 10+ cards, or custom card)."""
    if not isinstance(record, dict) or record.get("paper_id") != paper_id:
        raise ValueError("Palette record belongs to a different paper or is missing a choice")
    try:
        custom_card = record.get("custom_color_card")
        if custom_card is not None:
            query = query_paper(**record["context"], color_card=custom_card, allow_green=allow_green)
        else:
            query = query_paper(**record["context"])
        expected = choose_palette(
            query, record["palette_id"], indices=record.get("indices"),
            actual=actual if actual is not None else record.get("actual_colors"),
            allow_green=allow_green,
            reason=record.get("selection_reason", ""),
        )
    except (TypeError, KeyError) as exc:
        raise ValueError("Invalid palette record") from exc
    if expected != record:
        raise ValueError("Paper context, candidates, selected palette or actual colors differ")
    return True


# ---------------------------------------------------------------------------
# CIELAB D65 Perceptual Separation & Lightness Audit
# ---------------------------------------------------------------------------
def _lab(rgb):
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb)
    f = lambda t: t ** (1 / 3) if t > (6 / 29) ** 3 else t * (29 / 6) ** 2 / 3 + 4 / 29
    x = f((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047)
    y = f(0.2126729 * r + 0.7151522 * g + 0.0721750 * b)
    z = f((0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def _tone(light: float, a: float, b: float) -> str:
    inv = lambda t: t ** 3 if t > 6 / 29 else 3 * (6 / 29) ** 2 * (t - 4 / 29)
    fy = (light + 16) / 116
    y = inv(fy)
    for step in range(21):
        scale = 1 - step / 20
        x = 0.95047 * inv(fy + scale * a / 500)
        z = 1.08883 * inv(fy - scale * b / 200)
        rgb = (
            3.2404542 * x - 1.5371385 * y - 0.4985314 * z,
            -0.969266 * x + 1.8760108 * y + 0.041556 * z,
            0.0556434 * x - 0.2040259 * y + 1.0572252 * z,
        )
        if min(rgb) >= 0 and max(rgb) <= 1:
            return to_hex([12.92 * t if t <= 0.0031308 else 1.055 * t ** (1 / 2.4) - 0.055 for t in rgb]).upper()
    raise ValueError("Tone outside sRGB")


def _opaque(color):
    *rgb, alpha = to_rgba(color)
    if alpha != 1:
        raise ValueError("Supply an opaque, composited background")
    return tuple(rgb)


def _color_context(names, focus, reference, adjacent, areas, background, alpha, underlays):
    if not names or any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError("Supply named colors")
    if any(n is not None and n not in names for n in (focus, reference)) or (focus is not None and focus == reference):
        raise ValueError("Use distinct known roles")
    for mapping in (areas, underlays, alpha if isinstance(alpha, Mapping) else None):
        if mapping is not None and (not isinstance(mapping, Mapping) or set(mapping) - set(names)):
            raise ValueError("Unknown or missing paint mapping")
    shares = {}
    if areas is not None:
        if set(areas) != set(names):
            raise ValueError("Supply all visible areas in the same units")
        raw = {n: float(areas[n]) for n in names}
        total = sum(raw.values())
        if not isfinite(total) or min(raw.values()) < 0 or total <= 0:
            raise ValueError("Expected finite nonnegative areas with positive total")
        shares = {n: v / total for n, v in raw.items()}
    bg = _opaque(background)
    back = {n: _opaque(underlays[n]) if underlays and n in underlays else bg for n in names}
    alpha = 1 if alpha is None else alpha
    opacity = {n: float(alpha.get(n, 1) if isinstance(alpha, Mapping) else alpha) for n in names}
    if any(not 0 <= a <= 1 for a in opacity.values()):
        raise ValueError("Opacity outside [0, 1]")
    if adjacent is None:
        edges = list(combinations(names, 2))
    else:
        selected = set()
        for pair in adjacent:
            if isinstance(pair, str) or len(pair) != 2 or len(set(pair)) != 2 or set(pair) - set(names):
                raise ValueError("Specify two distinct known neighbors")
            selected.add(frozenset(pair))
        edges = [(i, j) for i, j in combinations(names, 2) if frozenset((i, j)) in selected]
    return shares, back, opacity, edges


def _measure(color, base, alpha: float):
    r, g, b, a = to_rgba(color)
    a *= alpha
    painted = tuple(a * x + (1 - a) * y for x, y in zip((r, g, b), base))
    return _lab(painted), contrast(painted, base), painted, a


def audit_colors(colors, *, focus=None, reference=None, adjacent=None, areas=None,
                 background=PAPER, alpha=None, underlays=None) -> dict:
    """Read-only CIELAB & WCAG contrast audit of a name-to-color mapping."""
    if not isinstance(colors, Mapping):
        raise ValueError("Supply a name-to-color mapping")
    names = list(colors)
    shares, back, opacity, edges = _color_context(names, focus, reference, adjacent, areas, background, alpha, underlays)
    warnings, suggestions, pairs, swatches, labs = [], [], [], {}, {}

    def flag(msg, hint):
        warnings.append(msg)
        if hint not in suggestions:
            suggestions.append(hint)

    for n in names:
        lab, ratio, paint, a = _measure(colors[n], back[n], opacity[n])
        labs[n] = lab
        role = "focus" if n == focus else "reference" if n == reference else "peer"
        swatches[n] = dict(
            role=role, source=to_hex(colors[n], keep_alpha=True),
            background=to_hex(back[n]), alpha=a, painted=to_hex(paint),
            lightness=lab[0], contrast=ratio, area_share=shares.get(n),
        )
        if ratio < 3.0:
            flag(f"{n} has low background contrast", "Inspect thin marks or add a contrasting outline.")
        if shares.get(n, 0) > 0.6 and n != focus and ratio > 4.5:
            flag(f"{n} covers most of the painted area in dark ink", "Try a lighter tint with a distinct edge.")
    for i, j in edges:
        dl, de = abs(labs[i][0] - labs[j][0]), dist(labs[i], labs[j])
        pairs.append(dict(names=[i, j], delta_l=dl, delta_e=de))
        if dl < 10:
            flag(f"{i} and {j} have similar lightness", "Use distinct dashes or markers in grayscale.")
        if de < 20:
            flag(f"{i} and {j} have similar color", "Separate touching marks or add direct labels.")
    return dict(
        swatches=swatches, pairs=pairs,
        min_contrast=min(s["contrast"] for s in swatches.values()),
        min_delta_l=min((p["delta_l"] for p in pairs), default=None),
        min_delta_e=min((p["delta_e"] for p in pairs), default=None),
        green_or_teal=green_swatches(colors.values()),
        warnings=warnings, suggestions=suggestions,
    )


def choose_colors(style, names, *, focus=None, reference=None, adjacent=None, areas=None,
                  background=PAPER, alpha=None, underlays=None, colors=None) -> dict[str, str]:
    """Optimize secondary peer lightness tones in CIELAB while locking focus and reference inks."""
    names = list(names)
    specs = style.series(names, focus=focus, reference=reference, colors=colors)
    shares, back, opacity, edges = _color_context(names, focus, reference, adjacent, areas, background, alpha, underlays)
    if colors is not None:
        if any(to_rgba(colors[n])[3] != 1 for n in names):
            raise ValueError("PaperStyle.series strips alpha. Use audit_colors for RGBA paints")
        return {n: colors[n] for n in names}
    result = {n: specs[n]["color"] for n in names}
    if not edges:
        return result
    primary = focus or next(n for n in names if n != reference)
    peers = [n for n in names if n not in (primary, reference)]
    current = {n: _measure(result[n], back[n], opacity[n]) for n in names}
    initial = current.copy()
    floor_e = min(dist(initial[i][0], initial[j][0]) for i, j in edges)
    floor_l = min(abs(initial[i][0][0] - initial[j][0][0]) for i, j in edges)

    def score():
        light, difference = [], []
        for i, j in edges:
            a, b = current[i][0], current[j][0]
            dl, de = abs(a[0] - b[0]), dist(a, b)
            if dl < floor_l or de < floor_e:
                return float("-inf")
            light.append(min(dl, 22))
            difference.append(sqrt(de))
        penalty = sum(
            0.025 * dist(current[n][0], initial[n][0]) + 0.45 * shares.get(n, 0) * current[n][1]
            for n in peers
        )
        return min(light) + 0.4 * sum(light) / len(light) + 2.0 * min(difference) - penalty

    best = score()
    original = result.copy()
    for sweep in (peers, reversed(peers), peers):
        for n in sweep:
            if not any(n in e for e in edges):
                continue
            l, a, b = _lab(_opaque(original[n]))
            winner = current[n]
            for step in range(-16, 17):
                if not 23 <= l + step <= 63:
                    continue
                candidate = _tone(l + step, a, b) if step else original[n]
                trial = _measure(candidate, back[n], opacity[n])
                if trial[1] < min(3.2, initial[n][1]):
                    continue
                current[n] = trial
                value = score()
                if value > best:
                    result[n], winner, best = candidate, trial, value
            current[n] = winner
    return result
