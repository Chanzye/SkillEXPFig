# Top-Venue Publication Styling & Zero-Green Color Craft

Every final figure must look as if it belongs inside a **NeurIPS / ICLR / CVPR / OSDI / ACL / Nature** LaTeX paper — never a corporate PowerPoint slide, business infographic, or default Matplotlib box.

## 1. Publication Typography & Chrome — Locked Default `PaperStyle.academic`
**Default policy:** ALWAYS use **`PaperStyle.academic`** across all figures unless the user explicitly asks for sans-serif (`PaperStyle.modern`). Never mix `academic` and `modern` across figures of the same paper or comparison suite:

- **Default Classic Academic (`PaperStyle.academic(theme=<card_id>, width_in=W)`) — *ACL / NeurIPS / ICLR / OSDI / CVPR*:**
  - **Typography:** `STIXGeneral` serif + `mathtext.fontset="stix"` — prose, bold headings, numbers, and math symbols come from ONE native unified typeface matching IEEE/ACL/NeurIPS/OSDI Times body text seamlessly (zero mixed-font weight jumps!).
  - **Coordinate Chrome & Fine-Vector Craft:** Authoritative delicate **scientific frame** (`left` + `bottom` `0.72 pt` `#18181B`, surface-harmonized hairline `top` + `right` `0.48 pt`), crisp **inward hair-ticks** (`2.8 pt`, `0.62 pt` width), fine-vector data strokes (`1.25–1.55 pt` primary / `0.95–1.05 pt` peer / `0.72–0.78 pt` ref & brackets / `0.85–0.92 pt` hollow rims / `0.45 pt` dotted grids), and paired plot substrate.
- **Optional Modern Sans (`PaperStyle.modern(theme=<card_id>, width_in=W)`) — *Only when sans-serif is explicitly requested*:**
  - **Typography:** `Liberation Sans` / `Nimbus Sans` (Helvetica-grade sans) + `mathtext.fontset="stixsans"` (100% CID TrueType, zero Type-3).
  - **Coordinate Chrome & Fine-Vector Craft:** Authoritative delicate **L-axis** (`left` + `bottom` spines `0.72 pt` `#18181B`, `top`/`right` off), crisp outward hair-ticks (`2.8 pt`, `0.62 pt` width), and the same refined fine-vector data strokes.

### Non-Negotiable Best-Paper Authority & Breathing-Room Discipline
- **0.1-Second Hero Pop:** Make **Ours** unmistakable at a glance — filled **`★` star** (`style.hero_star`) on frontiers/scatters/spans, rich `0.90` glass hero fill on bars/wedges — while non-focus baselines recede onto graduated monochrome (`#27272A` → `#A1A7B0`) or delicate tone-on-tone micro-hatching (`hatch_peers=True`). Do NOT double-enclose a star inside both a circle halo and a dashed `pareto_zone`.
- **35–45% Open Whitespace Budget (Structured, NEVER Stuffed!):**
  - **Selective labeling:** On scatters/frontiers, plot every comparable point from `selection_audit`, but label **at most 5–7 key landmarks** (hero `★`, Pareto vertices, 1–2 main rivals). Leave interior dominated clouds unlabeled or summarize with a single concise cluster tag.
  - **At most ONE secondary widget per panel:** Use an `inset_card` OR a compact `scope_badge` ONLY when a genuinely empty quadrant exists — never crowd a dense scatter with both + `pareto_zone` + 15 callouts. Keep verbose caveats (`±1–2 ms`, `N=1,000/split`, `excludes rollout gen.`) in `\caption{}` (`captions/<fig>.txt`).
  - **Strict Canonical Aspect Ratios (`1:1` and `2:1` Only):** Every figure must be rendered at exact **`1:1`** (`height = width`) or **`2:1`** (`height = width / 2`) physical ratio (`aspect="1:1"` or `aspect="2:1"`). Use `2:1` for wide double-column charts (`budget_frontier`, `dual_track`, `marimekko`, `nested_zoom`, `editorial_slope`, semicircle `radial_intervals`, compact `metric_matrix`/`bump_ribbon`/`shift_span`) and `1:1` for single-column (`width_in < 4.5`), tall multi-row (`>= 6–7` rows), full-ring radial (`semicircle=False`), or two-tier composite `exchange_flow` figures. Arbitrary ratios are blocked by Check 17 (`aspect_ratio_violation`) and `figctl.py verify`.
- **No PPT Slide Headlines & No Sideways Y-Axis Arrows:** Never put a giant bold sentence title across the top of a figure (that duplicates LaTeX `\caption{}`). Use concise `(a) ...` / `(b) ...` subpanel labels and bold axis titles with real LaTeX mathtext (`$\Delta$`, `$n = 1{,}114$`, `$10^6$`, `$\times$`). Do NOT place `↑`/`↓` inside 90°-rotated vertical y-axis labels (they rotate into `←`/`→`); put direction cues on horizontal axes, column headers, or captions instead.
- **Vector Portability:** `res.export()` enforces `pdf.fonttype=42`, `ps.fonttype=42`, `svg.fonttype="none"` (`0` Type-3 fonts).

## 2. Color System: Tonal-Luxe 10–12 Color Cards, Classic Triads & Glass Fills

Choose a single coherent color card for the entire paper by **visually inspecting** both **`references/sheets/color_cards_extended.png`** (12 tonal-luxe, CNS & museum 10–12 color cards built on **deep velvety AA/AAA anchors → silky tonal ramps → airy mist/champagne accents**) and **`references/sheets/color_cards.png`** (6 classic high-contrast zero-green triads).

### 2.1 Twelve Curated Tonal-Luxe, CNS & Museum 10–12 Color Cards (`references/sheets/color_cards_extended.png`)
Every extended card is ordered for WYSIWYG chart use: **`colors[0]`** = deep velvety AA/AAA Hero anchor (`5.3–8.5:1`), **`colors[1]`** = contrasting family anchor, **`colors[2]`** = restrained third accent, **`colors[3–7]`** = rich mid-tone peers, **`colors[8–11]`** = airy mist/champagne fills (for bands, stacked remainders, and area fills only — never thin un-outlined lines). Every card auto-pairs with an opposite-hue luminous aurora substrate:

| card id | colors | hero contrast | paired aurora surface | aesthetic & best domain fit |
|---|---:|---:|---|---|
| `burgundy_slate` | 12 | 7.5:1 AAA | `crystal_sky` | **Zero-Green & CB-Safe** · Velvet burgundy `#713E50` + steel slate `#526879` + rose & champagne gold (flagship ML/NLP/materials) |
| `indigo_lilac` | 12 | 7.5:1 AAA | `rose_petal` | **Zero-Green & CB-Safe** · Deep ink indigo `#414A78` + soft lilac `#8B739F` + antique gold (statistics, reasoning, safety) |
| `glacier_teal` | 12 | 6.5:1 AA+ | `rose_petal` | **Zero-Green** · Deep glacier petrol `#315C6B` + sea-glass teal `#538A95` + champagne sand (systems, OS, networking, robotics) |
| `dusk_purple_rose` | 12 | 6.0:1 AA+ | `crystal_sky` | **Zero-Green & CB-Safe** · Velvet dusk plum `#655675` + antique rose `#A96F80` + quiet sage (vision, multimodal, generative) |
| `sage_violet` | 12 | 5.3:1 AA | `rose_petal` | **CB-Safe** · Deep pine sage `#4C6B58` + misty violet `#817799` + warm ochre sand (bio/science, verification) |
| `smoked_lilac_garden` | 12 | 6.9:1 AA+ | `sky_blush_aurora` | Royal smoked lilac `#5B4789` + garden sage, glacier sky, blush rose & gold (5–10 series leaderboards) |
| `burgundy_indigo_luxe` | 12 | 7.6:1 AAA | `crystal_sky` | **Zero-Green & CB-Safe** · Dual-anchor wine-plum `#634167` + slate indigo `#465681` + champagne (security, consensus, two-regime) |
| `glacier_dusk_horizon` | 12 | 7.0:1 AAA | `rose_petal` | **Zero-Green** · Deep Nordic fjord blue `#2C5575` + misty iris `#7E7899` + soft peach-clay (compilers, hardware, frontiers) |
| `cns_coral_slate` | 11 | 8.2:1 AAA | `lilac_aurora` | Real CNS journal extraction: ocean slate `#334A55` + sunlit coral `#E76E50` + sea-glass teal & ochre |
| `cns_vintage_editorial` | 10 | 6.4:1 AA+ | `crystal_sky` | **Zero-Green** · Classic CNS vintage: wine plum `#724E58` + charcoal slate `#4B565B` + sea-teal & terracotta |
| `met_hiroshige` | 10 | 8.5:1 AAA | `lilac_aurora` | **Zero-Green & CB-Safe** · Ukiyo-e deep lake indigo `#1E466E` vs coral-apricot `#E76254` (warm-vs-cool tradeoffs) |
| `met_demuth` | 10 | 8.2:1 AAA | `crystal_sky` | **Zero-Green & CB-Safe** · Matte museum slate `#41485F`, brick `#9B332B` & antique gold `#D39A2D` |

### 2.1a Six classic high-contrast zero-green triads (`references/sheets/color_cards.png`)
Every classic triad keeps `colors[0]` hero, `colors[1]` contrast, `colors[2]` third, `colors[3:]` neutrals (slate `#55606E`, gray `#848E9B`, graphite `#353C45`, light steel `#B3BAC4`):

| theme | hero | contrast | third | character |
|---|---|---|---|---|
| `navy_rust_plum` | `#1F5591` navy | `#B84A27` rust | `#7A459F` plum | classic editorial (reference look) |
| `indigo_amber_rose` | `#2B3A8C` ink indigo | `#C27C1E` amber | `#A2365E` rose | warm-cool jewel |
| `prussian_ochre_brick` | `#174A74` Prussian blue | `#C08A2B` ochre gold | `#A13D2D` brick | almanac / cartographic |
| `plum_coral_mist` | `#5A2F86` plum | `#CF5A3A` coral | `#4D6E94` mist blue | soft monograph |
| `cobalt_tangerine_graphite` | `#2153A3` cobalt | `#D9702B` tangerine | `#4A4F57` graphite | bright engineering |
| `rosso_corsa` | `#C8102E` Ferrari crimson | `#18181B` carbon black | `#52565E` graphite | racing spotlight, crimson + black + metallic grays |

**Autonomous selection workflow:** Run `figctl.py colorcard --list --extended` + open `references/sheets/color_cards_extended.png`, then lock your chosen card with `figctl.py palette --select <card_id> --reason "<why this card fits the paper>" --out checks/palette.json`. Use the same locked card across every figure in that paper and keep each method's color identical across figures.

### 2.1b Color-Card Interface (`figkit.colorcard` & `figctl.py colorcard` / `swatch`)
Custom palettes can be supplied cleanly through the **Color-Card API** without editing library source code:
- **CLI inspection & visual sheet:**
  - `python3 scripts/figctl.py colorcard --list` — JSON list of all built-in cards with WCAG AA text inks, GLASS alpha fills, and CIELAB min ΔL / ΔE.
  - `python3 scripts/figctl.py colorcard --all --out color_cards.png` — render visual swatch sheet (see `references/sheets/color_cards.png`).
  - `python3 scripts/figctl.py colorcard --template my_card.json --card-id lab_card` — generate a ready-to-edit JSON template.
  - `python3 scripts/figctl.py colorcard --color-card my_card.json --validate` — validate zero-green, `<= 3` chromatic hue cap, and contrast.
  - `python3 scripts/figctl.py palette --paper-id <P> --role hero --series ... --hero ... --color-card my_card.json --out checks/palette.json` (or `--colors "#1B4965,#C8553D,#6D597A" --card-id lab_card`) — lock custom color card into a self-verifying `palette.json` receipt.
- **Python API:**
  - `PaperStyle.from_color_card("my_card.json", width_in=6.875, aspect="2:1", chrome="modern")`
  - `make_color_card(...)`, `load_color_card(...)`, `register_color_card(...)`, `render_color_card(...)`, `export_color_card_json(...)`.

### 2.1c Curated Publication Substrates (`figkit.SURFACES` & `figctl.py surface`)
Pure stark `#FFFFFF` feels plain, while gloomy gray boxes, dirty yellowed beige, or same-hue backgrounds degrade aesthetics. By default (`surface="auto"`), every built-in theme and custom `ColorCard` pairs with one of **6 approved luminous opposite-hue aurora gradients** (`figure_bg=#FFFFFF` seamlessly merging with white LaTeX pages; plot interiors & rounded stage plates softly glowing at the top with a fresh single- or dual-corner skylight fading cleanly into pure `#FFFFFF` with delicate dotted gridlines `0.58 pt`, NEVER gray, NEVER yellow-beige, and NEVER sharing the hero's hue — see `references/sheets/surfaces.png`):

| `surface` | default theme(s) | mode | `figure_bg` | top-left / top-right → bottom | `grid_color` | aesthetic & figure-ground role |
|---|---|---|---|---|---|---|
| `sky_blush_aurora` | `navy_rust_plum`, `rosso_corsa`, `editorial`, `graphite` | `panel` | `#FFFFFF` | `#EAF3FF / #FDEFF6 → #FFFFFF` | `#DFE7F2` | Dual-hue sky-blue to petal-rose dawn glow |
| `rose_petal` | `cobalt_tangerine_graphite` | `panel` | `#FFFFFF` | `#FCEEF4 / #FFF5F8 → #FFFFFF` | `#EEDCE5` | Fresh rose-petal blush opposing cool cobalt cleanly |
| `peach_sunrise` | `indigo_amber_rose` | `panel` | `#FFFFFF` | `#FFF1E8 / #FFF7F4 → #FFFFFF` | `#F0DFD5` | Luminous peach-coral sunrise opposing deep indigo |
| `crystal_sky` | `plum_coral_mist` | `panel` | `#FFFFFF` | `#EBF4FF / #F4F9FF → #FFFFFF` | `#DCE6F4` | Pure crystal-azure sky opposing plum & coral vividly |
| `lilac_aurora` | `prussian_ochre_brick` | `panel` | `#FFFFFF` | `#F3EDFF / #FDEFF6 → #FFFFFF` | `#E5DDF2` | Iris-lavender to blush aurora opposing Prussian & ochre |
| `champagne_rose` | *(optional)* | `panel` | `#FFFFFF` | `#FDF0EA / #FCEEF5 → #FFFFFF` | `#EEDDE4` | Radiant apricot-rose champagne dawn glow |
| `editorial_aurora` | *(optional)* | `paper` | `#F5F8FE` | `#F2F7FF / #FEF4F9 → #FFFFFF` | `#E0E7F3` | Luminous full-canvas sky paper + aurora inner plot |
| `editorial_blush` | *(optional)* | `paper` | `#FDF6F9` | `#FDF2F6 / #FFF6F1 → #FFFFFF` | `#EEDEE6` | Luminous rose-petal paper + blush-peach inner plot |
| `white` | *(legacy fallback)* | `white` | `#FFFFFF` | `#FFFFFF` (flat) | `#D4D8DF` | Pure white flat canvas + faint dotted gray grid |

- Override per paper or per figure via `PaperStyle.modern(theme=..., surface="warm_parchment")`, `style.with_surface("editorial_cream")`, a light custom hex `surface="#F3EFE8"`, or inside a `ColorCard` JSON (`"surface": "warm_parchment"`).
- Inspect or render the visual comparison sheet via `python3 scripts/figctl.py surface --list` / `python3 scripts/figctl.py surface --out surfaces.png`.

### 2.2 Chromatic hierarchy (`hazards` Check 10 `hue_overload`) & 1-Hero Discipline
- On classic 3-hue triads, at most 3 chromatic hue families are allowed per figure; put the 4th+ category on neutrals (`style.colors[3:]`) with distinct markers or dashes.
- On curated 10–12 color tonal-luxe cards (`PaperStyle.modern("<card_id>")` / `PaperStyle.from_color_card("<card_id>")`), Check 10 respects the card's curated hue budget (`6–8` harmonized hues). **Still enforce strict 1-Hero visual hierarchy:**
  - **Single-metric ablations & row comparisons (`draw_dual_track`, `draw_shift_span`, `draw_editorial_slope`):** Never paint every bar or row a different rainbow color! Spotlight the Hero with `colors[0]` (`0.90` glass / focus `★`), use `colors[1]` only for the single key rival or opposite direction, and let non-focus peers recede into quiet tonal softness (`GLASS["soft"]` or calm slate neutral).
  - **Multi-series charts (`draw_budget_frontier`, `draw_metric_matrix`, `draw_bump_ribbon`, `draw_radial_intervals`, `draw_marimekko`):** Assign `colors[0]` Hero, `colors[1]` Contrast, `colors[2–7]` ordered mid-tone peers, and keep pale mist slots (`colors[8–11]`) strictly for fills, bands, or stacked remainders — never un-outlined thin curves or tiny dots. Always pair with redundant markers/dashes for grayscale print survival.

### 2.3 Three strengths of the same hue — Borderless Silky Glass Fills
- **Solid** (alpha 1): lines, markers, the hero value label, and the single emphasized element.
- **Borderless Glass** (`figkit.style.glass(col, level)`, **`edgecolor="none"`** — NEVER box every bar or wedge in a heavy `1.0 pt` dark outline!):
  - `hero` 0.90: the focus or significant fill (bars, strong CI wedges, stacked retained base). Rich and crisp; gridlines faintly whisper through.
  - `fill` 0.72: secondary chromatic fills and crossing alluvial ribbons (`0.66 / 0.82`), so overlaps optically blend like layered tinted glass.
  - `soft` 0.24: null / non-significant / "missed" remainder and non-focus bars of the same hue (separated from stacked hero segments by a thin `0.8–1.0 pt` white seam; null CI wedges use thin radial end-cap arcs only).
  - `wash` 0.06: subtle Pareto envelopes or focus bands (never multi-color pastel zebra stripes!).
- **Emphasize one thing per panel.** Bars of the same metric should not all be loud. Make the peak or focus bar `hero` and the rest `soft` (`draw_dual_track` does this automatically through `focus_index="auto"`).
- **Text ink** comes from `style.text(..., color=col)`. It keeps the data hue and auto-darkens it to reach 4.5:1, so amber or tangerine labels stay legible without turning black.

### 2.4 Never
- Never use screeching neon rainbow palettes, and never mix clashing high-saturation primaries in one figure.
- When choosing custom hexes outside curated low-saturation cards, keep green/teal out (`green_or_teal = []`) unless explicitly permitted via `--allow-green`.
- Encode roles redundantly (shape + dash + color) so every figure survives grayscale printing.

## 3. Zero Visual-Hazard & Anti-Crowding Discipline (Enforced by `figkit.hazards`)
Every exported figure must pass all 17 automated checks (`visual_hazard_count == 0`):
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
17. `aspect_ratio_violation` — physical figure ratio (`width / height`) deviates from strict `1:1` or `2:1` (tolerance `1.5%`)

## Collision checks

- Work at final print width. Inspect `collision_boxes` in `*.geometry_report.json` in points from the upper left. A spatial grid narrows candidate pairs, then marker contours and strokes refine the check. Small symbols, dense scatter collections, line markers and inset axes count. Decorative halos and deliberately overlapping raincloud samples are excluded from the individual marker check. Inspect these, complex clipping, rotated text and the final PDF visually.
- Export tries small local label moves and retains only changes that reduce detected hazards without adding new ones. Inspect `label_moves` and the final association with the correct mark. Set `text._pmf_fixed = True` for labels locked to artwork. Use `avoid_collisions=False` for diagnosis without moving labels. A disabled geometry scan has no final approval.
- Preserve quantitative coordinates and the observations they represent. Prefer local clearance, categorical spacing, more physical room or a labelled inset. Exact ties may share a mark only when every encoded dimension agrees, with multiplicity, all IDs, and a verified grouping record. Preserve differences in other metrics. Never silently combine near ties.
- For two overlapping, equal-size scatter symbols, `separate_symbols=True` can outline one in place. Default off. Only enable if marker area and fill have no meaning. Inspect `outlined_pairs`, verify both centers and check legend consistency. If any conflict remains, fix the drawing and rerun. Never suppress a collision by deleting measurements or hiding the corresponding audit.
