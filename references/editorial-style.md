# Top-Venue Publication Styling & Zero-Green Color Craft

Every final figure must look as if it belongs inside a **NeurIPS / ICLR / CVPR / OSDI / ACL / Nature** LaTeX paper — never a corporate PowerPoint slide, business infographic, or default Matplotlib box.

## 1. Two Authentic Top-Venue Publication Presets (`PaperStyle.modern` & `PaperStyle.academic`)
Pick ONE preset per paper (starting from `suggested_venue_style` in `figctl.py palette`) and apply it consistently across all figures of that paper:

- **Modern Top-Venue (`PaperStyle.modern(theme=<triad>, width_in=W)`) — *Nature / DeepMind / Anthropic*:**
  - **Typography:** Helvetica-grade `FreeSans` + `mathtext.fontset="stixsans"` (100% CID TrueType, zero Type-3).
  - **Coordinate Chrome:** Authoritative crisp **L-axis** (`left` + `bottom` spines `1.05 pt` `#18181B` Nero Carbonio, `top`/`right` off), crisp outward ticks (`3.4 pt`, `0.85 pt` width, `#18181B`), bold axis titles with `↑`/`↓` direction cues, clean dotted grid (`#D4D8DF`, `0.58 pt`).
- **Classic Academic (`PaperStyle.academic(theme=<triad>, width_in=W)`) — *NeurIPS / ICLR / OSDI / CVPR*:**
  - **Typography:** `STIXGeneral` serif + `mathtext.fontset="stix"` — matches IEEE/ACL/NeurIPS/OSDI Times body text and LaTeX equations seamlessly.
  - **Coordinate Chrome:** Authoritative **scientific frame** (`left` + `bottom` `1.05 pt` `#18181B`, refined `top` + `right` `0.65 pt` `#94A3B8`), crisp **inward ticks** (`3.4 pt`, `0.85 pt` width, `#18181B`), bold axis titles with `↑`/`↓` direction cues, clean dotted xy grid (`#D4D8DF`, `0.58 pt`).

### Non-Negotiable Best-Paper Authority & Breathing-Room Discipline
- **0.1-Second Hero Pop:** Make **Ours** unmistakable at a glance — filled **`★` star** (`style.hero_star`) on frontiers/scatters/spans, rich `0.90` glass hero fill on bars/wedges — while non-focus baselines recede onto graduated monochrome (`#27272A` → `#A1A7B0`) or delicate tone-on-tone micro-hatching (`hatch_peers=True`). Do NOT double-enclose a star inside both a circle halo and a dashed `pareto_zone`.
- **35–45% Open Whitespace Budget (Structured, NEVER Stuffed!):**
  - **Selective labeling:** On scatters/frontiers, plot every comparable point from `selection_audit`, but label **at most 5–7 key landmarks** (hero `★`, Pareto vertices, 1–2 main rivals). Leave interior dominated clouds unlabeled or summarize with a single concise cluster tag.
  - **At most ONE secondary widget per panel:** Use an `inset_card` OR a compact `scope_badge` ONLY when a genuinely empty quadrant exists — never crowd a dense scatter with both + `pareto_zone` + 15 callouts. Keep verbose caveats (`±1–2 ms`, `N=1,000/split`, `excludes rollout gen.`) in `\caption{}` (`captions/<fig>.txt`).
  - **Airy row/column rhythm:** Leave `height_in=None` on `draw_metric_matrix`, `draw_shift_span`, and `draw_bump_ribbon` so row height scales generously (`>= 0.34–0.46 in/row`). Keep `<= 10` bars in `draw_dual_track`, `<= 2` vertical reference lines inside any single x-axis, and let `draw_metric_matrix(auto_dodge=True)` fan colliding peer dots cleanly off the rail.
- **No PPT Slide Headlines Inside Figures:** Never put a giant bold sentence title across the top of a figure (that duplicates LaTeX `\caption{}`). Use concise `(a) ...` / `(b) ...` subpanel labels and bold axis titles with `↑`/`↓` direction arrows and real LaTeX mathtext (`$\Delta$`, `$n = 1{,}114$`, `$10^6$`, `$\times$`).
- **Vector Portability:** `res.export()` enforces `pdf.fonttype=42`, `ps.fonttype=42`, `svg.fonttype="none"` (`0` Type-3 fonts).

## 2. Color System: One Triad, Three Strengths, Glass Fills

The look to aim for: **one rich hero hue carries the story; one contrast hue marks the rival / loss / negative; an optional third hue; everything else is slate-gray.** A figure that uses six different hues looks cheap no matter how good each swatch is.

### 2.1 Six approved zero-green triads (`figctl.py palette`; `PaperStyle(theme=...)`)
Every theme has the same structure: `colors[0]` hero, `colors[1]` contrast, `colors[2]` third, `colors[3:]` neutrals (slate `#55606E`, gray `#848E9B`, graphite `#353C45`, light steel `#B3BAC4`).

| theme | hero | contrast | third | character |
|---|---|---|---|---|
| `navy_rust_plum` | `#1F5591` navy | `#B84A27` rust | `#7A459F` plum | classic editorial (reference look) |
| `indigo_amber_rose` | `#2B3A8C` ink indigo | `#C27C1E` amber | `#A2365E` rose | warm-cool jewel |
| `prussian_ochre_brick` | `#174A74` Prussian blue | `#C08A2B` ochre gold | `#A13D2D` brick | almanac / cartographic |
| `plum_coral_mist` | `#5A2F86` plum | `#CF5A3A` coral | `#4D6E94` mist blue | soft monograph |
| `cobalt_tangerine_graphite` | `#2153A3` cobalt | `#D9702B` tangerine | `#4A4F57` graphite | bright engineering |
| `rosso_corsa` | `#D40000` Ferrari red | `#15171A` carbon black | `#7A828E` cool gray | racing spotlight, red + black + grays |

Query first and look at `suggested_for_paper`, then lock the triad that suits the paper. Use the same triad for every figure in that paper, and keep each method's color identical across figures.

### 2.2 Hard rule: at most 3 chromatic hues per figure (`hazards` Check 10 `hue_overload`)
- Give the hero hue to the paper's method or focal finding, and the contrast hue to the main rival, losses, or negative deltas. Use the third hue only when a third family really needs its own color.
- **Put the 4th category and beyond on the neutrals** (`style.colors[3:]`). Tell them apart with marker shape (`● □ ◇ △`), dash pattern, direct labels, or lightness. Never bring in a new hue.
- Grouped categories (e.g. 6 systems in 3 families) get **one hue per family**. Inside a family, separate members with hero vs. soft strength rather than with new hues.

### 2.3 Three strengths of the same hue — Borderless Silky Glass Fills
- **Solid** (alpha 1): lines, markers, the hero value label, and the single emphasized element.
- **Borderless Glass** (`figkit.style.glass(col, level)`, **`edgecolor="none"`** — NEVER box every bar or wedge in a heavy `1.0 pt` dark outline!):
  - `hero` 0.88: the focus or significant fill (bars, strong CI wedges, stacked retained base). Rich and crisp; gridlines faintly whisper through.
  - `fill` 0.72: secondary chromatic fills and crossing alluvial ribbons (`0.62 / 0.78`), so overlaps optically blend like layered tinted glass.
  - `soft` 0.22: null / non-significant / "missed" remainder and non-focus bars of the same hue (separated from stacked hero segments by a thin `0.8–1.0 pt` white seam; null CI wedges use thin radial end-cap arcs only).
  - `wash` 0.06: subtle Pareto envelopes or focus bands (never multi-color pastel zebra stripes!).
- **Emphasize one thing per panel.** Bars of the same metric should not all be loud. Make the peak or focus bar `hero` and the rest `soft` (`draw_dual_track` does this automatically through `focus_index="auto"`).
- **Text ink** comes from `style.text(..., color=col)`. It keeps the data hue and auto-darkens it to reach 4.5:1, so amber or tangerine labels stay legible without turning black.

### 2.4 Never
- Never wash every fill out to 0.6–0.7 alpha. Pastel lavender, khaki, or dusty-pink bars look muddy.
- Never use rainbow categorical palettes, and never mix two near-identical warm hues (e.g. rust + amber + brick in one figure).
- No green or teal (`green_or_teal = []`) unless the user explicitly allows it.
- Encode roles redundantly (shape + dash + color) so every figure survives grayscale printing.

## 3. Zero Visual-Hazard & Anti-Crowding Discipline (Enforced by `figkit.hazards`)
Every exported figure must pass all 16 automated checks (`visual_hazard_count == 0`):
1. `text_low_contrast` — WCAG contrast `< 4.5:1` against enclosing patch or halo
2. `text_on_hatch` — text directly on a hatched fill without an opaque halo
3. `text_line_crossing` — label sliced by a solid curve, stem, edge, or unhaloed reference line
4. `text_patch_straddle` — text straddling a ribbon, trapezoid, arc, or box boundary
5. `arrow_crosses_data` — annotation leader arrow cutting across plotted curves or bars
6. `truncated_bar_zero` — positive magnitude bars or vertical stems anchored on a truncated non-zero floor
7. `text_text_overlap` — direct ink overlap between non-tick text labels
8. `spaghetti_crossings` — dense steep crossing tangle in narrow transition bands (`>= 18` crossings or `>= 8` steep crossings in one 45-pt band)
9. `text_outside_canvas` — visible text extending `> 2.0 pt` outside the figure canvas bounds
10. `hue_overload` — more than 3 chromatic hue families in one figure (move extra categories onto neutrals + markers)
11. `text_crowding` — unrelated non-tick text labels closer than `2.0 pt` horizontally and `1.4 pt` vertically
12. `marker_pileup` — intersecting data symbols, including small markers, large collections and inset axes. Inspect the reported object IDs at print size.
13. `panel_overcrowded` — interior non-tick text ink covers `> 24%` of a coordinate axes or exceeds the callout cap on a scatter/line panel
14. `text_spine_crossing` — non-chrome text sliced by a visible axes spine border (widen limits or place label cleanly inside/outside frame)
15. `text_marker_overlap` — text ink with 0.8 pt clearance against marker paths and rims.
16. `leader_crosses_text` — annotation leader arrow segment slicing through any other visible text label (including its own sublabel)

## Collision checks

- Work at final print width. Inspect `collision_boxes` in `*.geometry_report.json` in points from the upper left. A spatial grid narrows candidate pairs, then marker contours and strokes refine the check. Small symbols, dense scatter collections, line markers and inset axes count. Decorative halos and deliberately overlapping raincloud samples are excluded from the individual marker check. Inspect these, complex clipping, rotated text and the final PDF visually.
- Export tries small local label moves and retains only changes that reduce detected hazards without adding new ones. Inspect `label_moves` and the final association with the correct mark. Set `text._pmf_fixed = True` for labels locked to artwork. Use `avoid_collisions=False` for diagnosis without moving labels. A disabled geometry scan has no final approval.
- Preserve quantitative coordinates and the observations they represent. Prefer local clearance, categorical spacing, more physical room or a labelled inset. Exact ties may share a mark only when every encoded dimension agrees, with multiplicity, all IDs, and a verified grouping record. Preserve differences in other metrics. Never silently combine near ties.
- For two overlapping, equal-size scatter symbols, `separate_symbols=True` can outline one in place. Default off. Only enable if marker area and fill have no meaning. Inspect `outlined_pairs`, verify both centers and check legend consistency. If any conflict remains, fix the drawing and rerun. Never suppress a collision by deleting measurements or hiding the corresponding audit.
