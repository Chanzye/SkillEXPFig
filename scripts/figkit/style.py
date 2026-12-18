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
    "graphite":                  ("#22282E", "#717D87", "#465059", "#889098"),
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

CHAINS = {
    "sans":  ("Helvetica", "Helvetica Neue", "FreeSans", "Source Sans 3", "IBM Plex Sans", "Inter", "DejaVu Sans"),
    "serif": ("STIXGeneral", "Times New Roman", "Libertinus Serif", "Liberation Serif", "DejaVu Serif"),
    "cjk":   ("Source Han Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC",
              "Droid Sans Fallback", "Noto Sans CJK JP"),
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
    "grid":      (0.58, (0, (1.2, 2.2)), 0),
    "axis":      (1.05, "-", 1),
    "guide":     (0.75, "-", 2),
    "zero":      (1.10, "-", 2),
    "reference": (1.05, (0, (4, 2.4)), 3),
    "secondary": (1.40, "-", 4),
    "primary":   (2.00, "-", 5),
    "estimate":  (1.75, "-", 6),
    "leader":    (0.65, "-", 7),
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
    if luminance(on) > 0.4 and (max(rgb) - min(rgb)) > 0.15:  # chromatic ink on light bg -> darker same hue
        for step in range(1, 13):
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
    face: str = "sans"
    preferred_font: str | None = None
    cjk: bool = False
    chrome: str = "modern"

    @classmethod
    def modern(cls, theme: str = "navy_rust_plum", width_in: float = 6.875, **kwargs) -> "PaperStyle":
        """Nature / DeepMind / Anthropic modern publication style (Helvetica sans + L-axis + outward ticks)."""
        return cls(theme=theme, width_in=width_in, face="sans", chrome="modern", **kwargs)

    @classmethod
    def academic(cls, theme: str = "navy_rust_plum", width_in: float = 6.875, **kwargs) -> "PaperStyle":
        """NeurIPS / ICLR / OSDI / CVPR classic academic style (STIXGeneral serif + fine frame + inward ticks)."""
        return cls(theme=theme, width_in=width_in, face="serif", chrome="academic", **kwargs)

    def __post_init__(self):
        if self.theme not in THEMES:
            raise ValueError(f"Unknown theme '{self.theme}'. Choose from: {', '.join(THEMES)}")
        if self.face not in ("serif", "sans"):
            raise ValueError("Choose serif or sans")
        if self.chrome not in CHROME_MODES:
            raise ValueError(f"Choose chrome in {CHROME_MODES}")
        if not isfinite(self.width_in) or self.width_in <= 0:
            raise ValueError("Invalid final width")
        object.__setattr__(self, "families", font_chain(self.face, self.preferred_font, self.cjk))

    @property
    def colors(self) -> tuple[str, ...]:
        return THEMES[self.theme]

    def text(self, role: str = "label", *, color=None, on=PAPER, bold: bool | None = None) -> dict:
        size, weight = TYPE[role]
        if self.width_in < 4.5:
            size = {"focus": 11.0, "panel": 8.5, "axis": 8.2, "tick": 7.5}.get(role, size)
        if self.face == "serif" and role not in ("panel", "focus"):
            size += 0.25
        if bold is not None:
            weight = "bold" if bold else "normal"
        ink = color or (MUTED if role == "tick" else INK)
        return dict(fontfamily=self.families.copy(), fontsize=size, fontweight=weight,
                    color=label_ink(ink, on))

    @classmethod
    def from_log(cls, theme: str, log, *, span: str = "column", **kwargs) -> "PaperStyle":
        from .geometry import template_width
        return cls(theme, width_in=template_width(log, span), **kwargs)

    def figsize(self, **kwargs) -> tuple[float, float]:
        from .geometry import canvas
        return canvas(self.width_in, **kwargs)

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
        default = {
            "grid": GRID, "axis": MUTED, "zero": INK,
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
        is_acad = self.chrome == "academic"
        is_mod = self.chrome == "modern"
        left_spine = self.chrome in ("modern", "academic", "cartesian")
        bottom_spine = self.chrome != "frameless"
        top_right_spine = is_acad
        tick_dir = "in" if is_acad else "out"
        xtick_sz = 0.0 if self.chrome == "frameless" else (2.4 if self.chrome == "editorial" else 3.4)
        ytick_sz = 3.4 if left_spine else 0.0
        edge_col = INK if (is_mod or is_acad) else ("#8FA1B3" if self.chrome == "editorial" else MUTED)
        grid_ls = (0, (1.2, 2.2)) if (is_acad or is_mod) else "-"
        return {
            "font.family": self.families.copy(),
            "font.size": fs("label"),
            "mathtext.fontset": "stix" if self.face == "serif" else "stixsans",
            "text.color": INK, "axes.labelcolor": INK, "axes.labelsize": fs("axis"),
            "axes.titlesize": fs("panel"), "axes.titleweight": "bold", "axes.labelweight": "bold",
            "axes.titlelocation": "left", "axes.titlepad": 6, "axes.labelpad": 4.5,
            "axes.prop_cycle": mpl.cycler(color=self.colors), "axes.edgecolor": edge_col,
            "axes.linewidth": 1.05 if (is_acad or is_mod) else 0.80,
            "axes.spines.top": top_right_spine, "axes.spines.right": top_right_spine,
            "axes.spines.left": left_spine, "axes.spines.bottom": bottom_spine,
            "axes.grid": False, "axes.axisbelow": True,
            "grid.linewidth": LINES["grid"][0], "grid.color": GRID, "grid.linestyle": grid_ls,
            "legend.frameon": False, "legend.fontsize": fs("legend"),
            "legend.handlelength": 1.9, "legend.handletextpad": 0.45,
            "legend.columnspacing": 1.15, "legend.labelspacing": 0.38,
            "lines.linewidth": LINES["secondary"][0], "lines.scale_dashes": False,
            "lines.solid_capstyle": "butt", "lines.dash_capstyle": "butt",
            "lines.solid_joinstyle": "round", "lines.markersize": 5.0, "hatch.linewidth": 0.55,
            "xtick.labelsize": fs("tick"), "xtick.direction": tick_dir, "xtick.color": INK,
            "xtick.major.size": xtick_sz, "xtick.major.width": 0.85, "xtick.major.pad": 3.2,
            "ytick.labelsize": fs("tick"), "ytick.direction": tick_dir, "ytick.color": INK,
            "ytick.major.size": ytick_sz, "ytick.major.width": 0.85, "ytick.major.pad": 3.2,
            "axes.unicode_minus": True, "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
            "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
            "savefig.bbox": None, "savefig.pad_inches": 0,
        }

    def style_axis(self, ax, *, grid: str = "y", zero=None, keep_left: bool | None = None, keep_bottom: bool = True):
        is_acad = self.chrome == "academic"
        is_mod = self.chrome == "modern"
        show_left = (self.chrome in ("modern", "academic", "cartesian")) if keep_left is None else keep_left
        show_bottom = keep_bottom and (self.chrome != "frameless")
        show_box = is_acad and show_left and show_bottom
        ax.spines["top"].set_visible(show_box)
        ax.spines["right"].set_visible(show_box)
        if show_box:
            for sp in ("top", "right"):
                ax.spines[sp].set_color("#94A3B8")
                ax.spines[sp].set_linewidth(0.65)
        ax.spines["left"].set_visible(show_left)
        ax.spines["bottom"].set_visible(show_bottom)
        if show_left:
            ax.spines["left"].set_color(INK if (is_mod or is_acad) else MUTED)
            ax.spines["left"].set_linewidth(1.05 if (is_acad or is_mod) else 0.80)
        if show_bottom:
            ax.spines["bottom"].set_color(INK if (is_mod or is_acad) else MUTED)
            ax.spines["bottom"].set_linewidth(1.05 if (is_acad or is_mod) else 0.80)
        if not show_left:
            ax.tick_params(axis="y", length=0, colors=INK)
        else:
            ax.tick_params(axis="y", direction="in" if is_acad else "out", length=3.4, width=0.85, colors=INK)
        if not show_bottom:
            ax.tick_params(axis="x", length=0, colors=INK)
        else:
            ax.tick_params(axis="x", direction="in" if is_acad else "out", length=3.4, width=0.85, colors=INK)
        ax.set_axisbelow(True)
        grid_ls = (0, (1.2, 2.2)) if (is_acad or is_mod) else "-"
        eff_grid = "both" if (is_acad and grid == "y") else grid
        if eff_grid in ("y", "both"):
            ax.yaxis.grid(True, color=GRID, linewidth=LINES["grid"][0], linestyle=grid_ls, zorder=0)
        if eff_grid in ("x", "both"):
            ax.xaxis.grid(True, color=GRID, linewidth=LINES["grid"][0], linestyle=grid_ls, zorder=0)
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
                    handles.append(Line2D(
                        [0], [0], color=col,
                        linewidth=item.get("linewidth", LINES["primary"][0]),
                        linestyle=item.get("linestyle", "-"),
                        marker=item.get("marker", None),
                        markersize=item.get("markersize", 5.2),
                        markerfacecolor=item.get("markerfacecolor", col),
                        markeredgecolor=item.get("markeredgecolor", PAPER),
                        markeredgewidth=item.get("markeredgewidth", 0.8),
                        label=label,
                    ))
                else:
                    hollow = item.get("hollow", False)
                    handles.append(Line2D(
                        [0], [0], linestyle="none",
                        marker=item.get("marker", "o"),
                        markersize=item.get("markersize", 5.6),
                        markerfacecolor=PAPER if hollow else item.get("facecolor", col),
                        markeredgecolor=col if hollow else item.get("edgecolor", PAPER),
                        markeredgewidth=item.get("markeredgewidth", 1.35 if hollow else 0.5),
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
                color=col, linewidth=1.05, solid_capstyle="butt", clip_on=False, zorder=8)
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
                color=color, linewidth=0.85, solid_capstyle="butt",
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
        if alpha > 0:
            ax.axvspan(x0, x1, facecolor=to_rgba(col, alpha), edgecolor="none", zorder=0.4)
        for bx in (x0, x1):
            ax.axvline(bx, color="#CBD5E1", linestyle=(0, (2.5, 3.0)), linewidth=0.55, zorder=0.6)
        if label:
            mid = (x0 * x1) ** 0.5 if (log_x and x0 > 0 and x1 > 0) else 0.5 * (x0 + x1)
            trans = blended_transform_factory(ax.transData, ax.transAxes)
            return ax.text(mid, label_y_axes, label, transform=trans, ha="center", va="top",
                           zorder=2, **self.text("tick", color=MUTED, bold=False))
        return None

    def winner_halo(self, ax, x: float, y: float, color=None, *, size: float = 115.0, lw: float = 1.25, zorder: float = 5.5):
        """Concentric editorial target ring (`◎`) highlighting a column/row leader."""
        col = color or self.colors[0]
        art = ax.scatter([x], [y], s=size, marker="o", facecolor="none", edgecolor=col, linewidth=lw, zorder=zorder)
        art._pmf_halo = True
        return art

    def hero_star(self, ax, x: float, y: float, color=None, *, size: float = 122.0, halo: bool = False, zorder: float = 7.0):
        """Unmistakable Best-Paper hero ★ marker with crisp dark rim (halo off by default to avoid swallowing neighbors)."""
        from matplotlib.colors import to_rgba
        col = color or self.colors[0]
        if halo:
            h_art = ax.scatter([x], [y], s=size * 1.85, marker="o", facecolor=to_rgba(col, 0.08),
                               edgecolor=to_rgba(col, 0.35), linewidth=0.80, zorder=zorder - 0.5)
            h_art._pmf_halo = True
        return ax.scatter([x], [y], s=size, marker="*", facecolor=col,
                          edgecolor=darken(col, 0.35), linewidth=0.65, zorder=zorder)

    def pareto_zone(self, ax, x0: float, y0: float, w: float, h: float, *, color=None, label: str | None = None):
        """Soft rounded hero-tinted Pareto sweet-spot highlight zone with fine dashed perimeter."""
        from matplotlib.colors import to_rgba
        from matplotlib.patches import FancyBboxPatch
        col = color or self.colors[0]
        pad = min(abs(w), abs(h)) * 0.04
        patch = FancyBboxPatch(
            (x0, y0), w, h, boxstyle=f"round,pad=0.0,rounding_size={pad:.4g}",
            facecolor=to_rgba(col, 0.06), edgecolor=to_rgba(col, 0.42),
            linewidth=0.85, linestyle=(0, (3.5, 2.5)), zorder=1.0,
        )
        ax.add_patch(patch)
        if label:
            ax.text(x0 + w * 0.5, y0 + h * 0.94, label, ha="center", va="top", zorder=2.0,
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
                      facecolor="#FAFBFC", edgecolor=accent or "#CBD5E1", linewidth=0.65),
            **self.text("tick", color=MUTED, bold=False),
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
            facecolor="#FAFBFC", edgecolor="#64748B", linewidth=0.80, zorder=6,
        )
        ax.add_patch(card)
        rule_y = y0 + h - 0.125 * h
        ax.plot([x0 + 0.03 * w, x0 + 0.97 * w], [rule_y, rule_y],
                transform=ax.transAxes, color=col, linewidth=0.95, zorder=7)
        ax.text(x0 + 0.5 * w, y0 + h - 0.055 * h, title, transform=ax.transAxes,
                ha="center", va="center", zorder=7, **self.text("tick", color=INK, bold=True))
        ins = ax.inset_axes([x0 + 0.08 * w, y0 + 0.06 * h, 0.84 * w, 0.76 * h], zorder=7)
        ins.set_facecolor("#FAFBFC")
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
        ap = dict(arrowstyle="-", color="#94A3B8", lw=0.55, shrinkA=0, shrinkB=4) if leader else None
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
            theme=self.theme, width_in=self.width_in, requested_font=self.preferred_font,
            fonts=self.families, face=self.face, chrome=self.chrome, colors=self.colors,
            type_pt={k: self.text(k)["fontsize"] for k in TYPE}, lines_pt=LINES,
        )
