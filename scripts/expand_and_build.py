#!/usr/bin/env fontforge -script
"""Stage 3: Expand centerline SVG paths into clean closed outlines using FontForge."""

import json
import math
import re
import sys

import fontforge

TOKEN_RE = re.compile(r"[MLC]|-?\d+(?:\.\d+)?")


def parse_svg_path(d):
    if not d or not d.strip():
        return []
    tokens = TOKEN_RE.findall(d)
    subpaths = []
    cur = None
    i = 0
    cmd = None
    while i < len(tokens):
        if tokens[i] in ("M", "L", "C"):
            cmd = tokens[i]
            i += 1
        if cmd == "M":
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            cur = [("M", (x, y))]
            subpaths.append(cur)
            cmd = "L"
        elif cmd == "L":
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            cur.append(("L", (x, y)))
        elif cmd == "C":
            p1 = (float(tokens[i]), float(tokens[i + 1]))
            p2 = (float(tokens[i + 2]), float(tokens[i + 3]))
            p3 = (float(tokens[i + 4]), float(tokens[i + 5]))
            i += 6
            cur.append(("C", p1, p2, p3))
    return subpaths


def add_circle(pen, cx, cy, r):
    k = r * 0.5522847498
    pen.moveTo((cx + r, cy))
    pen.curveTo((cx + r, cy + k), (cx + k, cy + r), (cx, cy + r))
    pen.curveTo((cx - k, cy + r), (cx - r, cy + k), (cx - r, cy))
    pen.curveTo((cx - r, cy - k), (cx - k, cy - r), (cx, cy - r))
    pen.curveTo((cx + k, cy - r), (cx + r, cy - k), (cx + r, cy))
    pen.closePath()


def build_weight(stroke_width, style_name, out_otf, out_ttf):
    with open("sources/extended_glyphs.json", "r", encoding="utf-8") as fh:
        data = json.load(fh)

    font = fontforge.font()
    font.encoding = "UnicodeFull"
    font.em = 1000
    font.ascent = 720
    font.descent = 280
    font.familyname = "Sig"
    font.fullname = "Sig" if style_name == "Regular" else f"Sig {style_name}"
    font.fontname = f"Sig-{style_name}"
    font.weight = style_name

    notdef = font.createChar(-1, ".notdef")
    pen = notdef.glyphPen()
    pen.moveTo((60, 0))
    pen.lineTo((60, 700))
    pen.lineTo((440, 700))
    pen.lineTo((440, 0))
    pen.closePath()
    pen.moveTo((115, 55))
    pen.lineTo((385, 55))
    pen.lineTo((385, 645))
    pen.lineTo((115, 645))
    pen.closePath()
    pen = None
    notdef.correctDirection()
    notdef.width = 500

    glyphs = data["glyphs"]
    unicodes = data["unicodes"]
    dot_r = stroke_width * 0.5 * 1.05

    count = 0
    for gname, (adv, d) in glyphs.items():
        uni = unicodes.get(gname, -1)
        g = font.createChar(uni, gname)
        g.width = int(round(adv))
        sps = parse_svg_path(d)
        if not sps:
            continue

        stroke_sps = []
        dots = []
        for sp in sps:
            if len(sp) == 2 and sp[0][0] == "M" and sp[1][0] == "L":
                x0, y0 = sp[0][1]
                x1, y1 = sp[1][1]
                if math.hypot(x1 - x0, y1 - y0) <= 6.0:
                    dots.append(((x0 + x1) * 0.5, -(y0 + y1) * 0.5))
                    continue
            stroke_sps.append(sp)

        if stroke_sps:
            pen = g.glyphPen()
            for sp in stroke_sps:
                for seg in sp:
                    op = seg[0]
                    if op == "M":
                        pen.moveTo((seg[1][0], -seg[1][1]))
                    elif op == "L":
                        pen.lineTo((seg[1][0], -seg[1][1]))
                    elif op == "C":
                        pen.curveTo(
                            (seg[1][0], -seg[1][1]),
                            (seg[2][0], -seg[2][1]),
                            (seg[3][0], -seg[3][1]),
                        )
                pen.endPath()
            pen = None
            g.stroke("circular", float(stroke_width), "round", "round", removeinternal=False, removeexternal=False)
            g.removeOverlap()

        if dots:
            dp = g.glyphPen(replace=False)
            for cx, cy in dots:
                add_circle(dp, cx, cy, dot_r)
            dp = None
            g.removeOverlap()

        g.simplify(1.0, ("smoothcurves", "forcelines", "choosehv"), 0.2)
        g.round()
        g.addExtrema("all")
        g.round()
        g.correctDirection()
        g.width = int(round(adv))
        count += 1

    font.generate(out_otf)
    font.generate(out_ttf)
    print(f"FontForge built {style_name} (w={stroke_width}): {count} glyphs -> {out_otf}, {out_ttf}")


if __name__ == "__main__":
    build_weight(float(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4])
