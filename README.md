# Sig

![Sig - Monoline Signature Script](assets/og-image.jpeg)

An original monoline connected signature script font with automatic live OpenType shaping as you type.

- **Weight**: Regular (`400`, stroke `70` / `1000` UPM)
- **Formats**: `OTF` (63 KB), `TTF` (75 KB), `WOFF2` (21 KB)
- **Coverage**: Printable ASCII, curly and low quotes, en/em dashes, ellipsis, middle dot, bullet, and `ff` ligature (`108` mapped characters, `359` source glyphs, `1,488` kern rules)
- **License**: SIL Open Font License 1.1 (`OFL.txt`)
- **Website**: [sig.devc.in](https://sig.devc.in)
- **Source**: [github.com/dqev/sig](https://github.com/dqev/sig)

## Quick Start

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

- **`calt`** (ON by default): Live cursive joins, 21 smooth connected capitals (`D F I P T` stay disconnected and kerned), high-waist joins after `b o v w` (including `ff` and `tt`), subtle doubled-letter alternates, and word-start/end strokes.
- **`liga`** (ON by default): Flowing `ff` and `tt` ligatures with initial, high-waist, and final forms.
- **`kern`** (ON by default): Capital pairs, disconnected capitals, and punctuation kerning.

## Rebuild

Requires `fontforge`, `python3.11` with `fonttools`, `brotli`, `pillow`, and `harfbuzz`.

```bash
bash scripts/build_all.sh
python3.11 scripts/qa_verify.py
python3.11 scripts/qa_hard.py
```

## License

Released under the [SIL Open Font License 1.1](OFL.txt).
