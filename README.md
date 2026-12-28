# Sig

An original, monoline, connected signature-style cursive script font with **automatic live cursive shaping** as you type. Built from centerline paths in `sources/glyphs-v2.json`, expanded with round caps and joins, and engineered with OpenType contextual alternates (`calt`), ligatures (`liga`), and kerning (`kern`) that run **on by default** in modern browsers, Figma, Word, Pages, and HarfBuzz.

- **Weight**: Single `Regular` (`400`, stroke width `70` / `1000` UPM)
- **Formats**: `OTF` (63 KB), `TTF` (75 KB), `WOFF2` (21 KB)
- **Glyphs**: 359 generated source glyphs (79 base + 280 alternates, connected capitals, ligatures, and stylistic capitals); 108 Unicode-mapped characters; 360 OTF glyphs / 362 TTF and WOFF2 glyphs (including `.notdef`, `.null`, and `nonmarkingreturn`)
- **License**: SIL Open Font License 1.1 (`OFL.txt`)

## Quick Start (Web / CSS)

```css
@font-face {
  font-family: "Sig";
  src: url("fonts/Sig-Regular.woff2") format("woff2"),
       url("fonts/Sig-Regular.ttf") format("truetype");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

.signature {
  font-family: "Sig", cursive;
  font-feature-settings: "calt" 1, "liga" 1, "kern" 1;
}
```

## OpenType Features

| Feature | Default | Description |
| :--- | :--- | :--- |
| `calt` | **ON** | Automatic live cursive engine: 21 zero-inflection connected capitals before lowercase (`Ch`, `Si`, `Sa`, `Na`, `Oa`, `Va`, `Wa`, `Yo`, etc.) while `D F I P T` remain cleanly disconnected and kerned; word-start lead-in strokes; high-waist joins after `b o v w` (including `f_f`/`t_t` and chains like `bobby`, `voodoo`, `brown`, `over`, `coffee`, `cotton`); subtle variation on doubled letters (`c d e g l m n p r s`); contextual final forms; and word-end lift-off tails. |
| `liga` | **ON** | Flowing connected ligatures for `ff` and `tt`, with initial, high-waist, and word-final forms (`f_f.init`, `f_f.high`, `f_f.fina`, etc.). |
| `kern` | **ON** | 1,488 kerning rules covering `UC+UC` pairs, disconnected capitals (`D F I P T`) + lowercase/ligatures, stylistic `ss01`/`salt` capitals, and punctuation pairs (`T./F./P./V./W./Y.`, `.'`/`."`). |
| `init` / `fina` | Optional | Explicit standalone initial/final lookups for apps that toggle them directly. All lowercase letters have `.init`, `.fina`, and combined initial-final forms. |
| `ss01` | Optional | Simple clean monoline capitals (`A-Z`), with a description registered in the `name` table. |
| `salt` | Optional | Expressive swash capitals (`A-Z`). |

Character coverage includes all printable ASCII (`U+0020–U+007E`), non-breaking space, low and curly quotes, en/em dashes, ellipsis, middle dot, bullet, and the `ff` ligature (`U+FB00`).

## Repository Layout

```text
.
├── fonts/                  # Built Sig-Regular.{otf,ttf,woff2}
├── sources/
│   ├── glyphs-v2.json      # Canonical master centerline source (79 base glyphs, stroke 70, join y=-140)
│   ├── extended_glyphs.json# Generated 351-glyph centerline set
│   ├── features.fea        # Generated OpenType feature file (369 kern pairs)
│   ├── glyphs_original.json# Historical original draft backup
│   └── glyphs.json         # Historical stage-2 refined draft
├── scripts/
│   ├── build_all.sh        # One-command rebuild for everything
│   ├── generate_glyph_set.py
│   ├── generate_features.py
│   ├── expand_and_build.py # FontForge circular stroke expansion
│   ├── finalize_fonts.py   # fontTools metrics, names, OpenType compilation, prep table, WOFF2
│   ├── qa_verify.py        # HarfBuzz shaping checks, table validation, QA proof images
│   ├── render_proof.py     # Legacy centerline proof renderer
│   └── refine_glyphs.py    # Historical stage-2 refinement script
├── specimen/
│   ├── index.html          # One-page interactive HTML specimen & live type tester
│   ├── qa_regular_glyphs.png
│   ├── qa_waterfall.png
│   ├── qa_features.png
│   └── qa_edges.png
├── build/                  # Generated intermediates (FontForge raw outputs)
├── OFL.txt
├── FONTLOG.txt
└── README.md
```

## One-Command Rebuild

Requires `fontforge`, `python3.11` with `fonttools`, `brotli`, and `pillow` (plus `harfbuzz` CLI for QA).

```bash
bash scripts/build_all.sh
python3.11 scripts/qa_verify.py
```

`fontbakery` is optional and not required for the build.

## Verification Notes

- **QA suite**: `scripts/qa_verify.py` and `scripts/qa_hard.py` pass on OTF, TTF, and WOFF2. They verify exact `unitsPerEm = 1000`, `hhea`/`OS/2` metrics (`ascender = 900`, `descender = -440`, `lineGap = 0`, `xHeight = 300`, `capHeight = 720`), `.notdef` advance `500`, `GDEF` (`GlyphClassDef` + 12 `LigatureCaretByPos` midpoints), valid CFF `BlueValues`/`BlueScale`/`UnderlinePosition`, `gasp = 0x000F`, zero inner pinhole contours, mirrored quotes/brackets/parens/slashes, optically centered digits `0–9`, zero S-curve connector wobbles, `j.init` non-negative LSB, `D`/`C`/`q+j` clearances, all 676 `lc+lc` and 676 `UC+lc` joins, `+fina` interactions, and HarfBuzz shaping parity across OTF and TTF.
- **FontBakery**: `fontbakery check-universal` reports 0 FAIL on both `fonts/Sig-Regular.otf` and `fonts/Sig-Regular.ttf`. Remaining warnings are: uppercase vertical centering against script metrics, missing GDEF ligature caret positions, and `less`/`greater` width 520 vs 490; TTF adds contour-count notes from overlapping monoline strokes, overlapping path segments on `I`, `F.conn`, `I.conn`, and `I.salt`, and `nonmarkingreturn` being unreachable. OTF reports 3 warnings, TTF reports 6.
- **Build notes**: FontForge emits non-fatal internal overlap warnings while expanding a few centerlines; final outlines still pass QA, rendering proofs, and FontBakery. Manual QA inside native Figma / Word desktop UIs has not been performed.
