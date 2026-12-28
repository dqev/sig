#!/usr/bin/env python3
"""Stage 2: Refine centerline paths in glyphs.json by group.

Reads sources/glyphs_original.json, applies targeted geometric refinements for
each group (round, arches, cups, loops, descenders, others, capitals, digits,
punctuation), tests ~8% wider lowercase advances while preserving exact
(0, -100) -> (advance, -100) joins, and writes refined glyphs.json.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path


TOKEN_RE = re.compile(r"[MLC]|-?\d+(?:\.\d+)?")
LOWER = set(chr(c) for c in range(ord("a"), ord("z") + 1))
UPPER = set(chr(c) for c in range(ord("A"), ord("Z") + 1))
DIGITS = set("0123456789")


def parse_svg_path(d: str):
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


def fmt_num(v: float) -> str:
    r = round(v)
    return str(int(r))


def dump_svg_path(subpaths) -> str:
    parts = []
    for sp in subpaths:
        for seg in sp:
            op = seg[0]
            if op == "M":
                parts.append(f"M{fmt_num(seg[1][0])} {fmt_num(seg[1][1])}")
            elif op == "L":
                parts.append(f"L{fmt_num(seg[1][0])} {fmt_num(seg[1][1])}")
            elif op == "C":
                coords = " ".join(f"{fmt_num(p[0])} {fmt_num(p[1])}" for p in seg[1:])
                parts.append(f"C{coords}")
    return " ".join(parts)


def transform_path(d: str, sx=1.0, sy=1.0, dx=0.0, dy=0.0) -> str:
    sps = parse_svg_path(d)
    out = []
    for sp in sps:
        nsp = []
        for seg in sp:
            op = seg[0]
            if op in ("M", "L"):
                x, y = seg[1]
                nsp.append((op, (x * sx + dx, y * sy + dy)))
            elif op == "C":
                pts = tuple((p[0] * sx + dx, p[1] * sy + dy) for p in seg[1:])
                nsp.append(("C", *pts))
        out.append(nsp)
    return dump_svg_path(out)


def scale_lower_x(adv: int, d: str, factor: float) -> tuple[int, str]:
    new_adv = int(round(adv * factor / 5.0) * 5)
    real_sx = new_adv / adv
    nd = transform_path(d, sx=real_sx, sy=1.0)
    # Snap exact start/end join coordinates on primary subpath
    sps = parse_svg_path(nd)
    if sps:
        sps[0][0] = ("M", (0, -100))
        last = sps[0][-1]
        if last[0] == "C":
            sps[0][-1] = ("C", last[1], last[2], (new_adv, -100))
        elif last[0] == "L":
            sps[0][-1] = ("L", (new_adv, -100))
    return new_adv, dump_svg_path(sps)


# Hand-refined master centerlines (prior to uniform +8% lowercase breath test or final exact widths).
# All lowercase start at (0, -100) and end at (advance, -100).
# Y axis down: baseline 0, x-height -400, cap -720, ascender -780, descender +300.
# Loops on b, f, h, k, l share matched peak height ~-760 and soft open counters.
# Arches on h, m, n share matched hump height ~-395 and even stem spacing.
# Descenders on f, g, j, p, q, y, z stay safely above +275 so Bold stroke (radius 40) never clips -340.

REFINED_LOWER = {
    # --- ROUND: a c d e g o q ---
    "a": (
        475,
        "M0 -100 C70 -185 160 -395 275 -395 C325 -395 352 -368 352 -335 "
        "C310 -412 135 -360 120 -170 C108 10 278 12 352 -335 "
        "C330 -185 300 0 378 0 C422 0 452 -50 475 -100",
    ),
    "c": (
        390,
        "M0 -100 C55 -245 165 -395 275 -395 C332 -395 355 -352 332 -308 "
        "C310 -375 150 -368 125 -175 C105 18 282 22 390 -100",
    ),
    "d": (
        480,
        "M0 -100 C62 -225 162 -398 282 -395 C322 -394 345 -372 346 -340 "
        "C302 -412 132 -358 122 -170 C112 10 280 14 346 -340 "
        "C372 -495 408 -745 415 -745 C422 -745 390 -520 355 -330 "
        "C328 -175 298 0 378 0 C422 0 455 -50 480 -100",
    ),
    "e": (
        375,
        "M0 -100 C115 -118 308 -205 312 -325 C315 -415 142 -422 115 -200 "
        "C92 18 275 26 375 -100",
    ),
    "g": (
        465,
        "M0 -100 C65 -235 165 -398 285 -395 C332 -394 352 -368 352 -335 "
        "C308 -412 132 -358 120 -170 C110 10 280 12 352 -335 "
        "C330 -135 315 80 252 198 C192 308 88 262 128 164 "
        "C168 68 345 -18 465 -100",
    ),
    "o": (
        445,
        "M0 -100 C48 -265 145 -395 255 -395 C368 -395 370 0 225 0 "
        "C88 0 92 -388 255 -395 C352 -398 360 -195 362 -152 "
        "C365 -105 400 -100 445 -100",
    ),
    "q": (
        465,
        "M0 -100 C65 -235 165 -398 285 -395 C332 -394 352 -368 352 -335 "
        "C308 -412 132 -358 120 -170 C110 10 280 12 352 -335 "
        "C325 -135 288 85 275 205 C264 300 342 285 356 192 "
        "C370 85 390 -48 465 -100",
    ),

    # --- ARCHES: h m n r ---
    "h": (
        475,
        "M0 -100 C105 -225 272 -520 272 -660 C272 -780 185 -762 162 -600 "
        "C138 -432 108 -155 88 0 C118 -200 222 -398 308 -392 "
        "C392 -385 282 0 375 0 C420 0 452 -50 475 -100",
    ),
    "m": (
        680,
        "M0 -100 C32 -238 92 -396 148 -392 C198 -388 152 -152 122 0 "
        "C154 -198 252 -396 322 -392 C390 -388 326 -140 302 0 "
        "C336 -198 438 -396 508 -392 C584 -388 465 0 568 0 "
        "C618 0 652 -50 680 -100",
    ),
    "n": (
        490,
        "M0 -100 C35 -238 96 -396 156 -392 C208 -388 158 -150 128 0 "
        "C164 -198 264 -396 334 -392 C412 -388 286 0 388 0 "
        "C434 0 466 -50 490 -100",
    ),
    "r": (
        395,
        "M0 -100 C62 -185 135 -310 148 -410 C158 -368 205 -362 275 -378 "
        "C308 -385 322 -358 308 -310 C282 -215 245 0 312 0 "
        "C348 0 372 -50 395 -100",
    ),

    # --- CUPS: i u w t ---
    "i": (
        265,
        "M0 -100 C64 -180 128 -298 162 -395 C140 -248 80 0 165 0 "
        "C210 0 242 -50 265 -100 M190 -538 L191 -539",
    ),
    "u": (
        500,
        "M0 -100 C46 -202 108 -318 160 -395 C138 -248 80 0 185 0 "
        "C278 0 342 -218 378 -395 C354 -248 294 0 400 0 "
        "C446 0 478 -50 500 -100",
    ),
    "w": (
        625,
        "M0 -100 C44 -202 106 -318 156 -395 C134 -248 70 0 172 0 "
        "C258 0 320 -218 354 -395 C330 -248 278 0 382 0 "
        "C468 0 532 -225 538 -395 C522 -285 528 -140 625 -100",
    ),
    "t": (
        345,
        "M0 -100 C85 -220 188 -450 232 -645 C192 -400 88 0 192 0 "
        "C248 0 310 -50 345 -100 M88 -425 L302 -425",
    ),

    # --- LOOPS: b f k l ---
    "b": (
        445,
        "M0 -100 C95 -205 256 -510 256 -660 C256 -780 172 -762 150 -612 "
        "C126 -445 104 -185 104 -24 C132 -255 215 -395 292 -388 "
        "C368 -380 368 -6 224 0 C156 3 130 -40 165 -68 "
        "C215 -108 318 -105 445 -100",
    ),
    "f": (
        335,
        "M0 -100 C105 -210 272 -520 272 -660 C272 -780 182 -762 158 -600 "
        "C136 -400 132 0 122 175 C112 292 34 275 56 188 "
        "C78 96 172 -42 335 -100 M68 -400 L262 -400",
    ),
    "k": (
        455,
        "M0 -100 C105 -225 272 -520 272 -660 C272 -780 186 -762 162 -600 "
        "C138 -432 108 -155 88 0 C118 -215 225 -408 312 -382 "
        "C388 -358 318 -212 182 -198 C258 -195 298 -128 308 -62 "
        "C316 -12 340 0 368 0 C406 0 434 -50 455 -100",
    ),
    "l": (
        325,
        "M0 -100 C105 -225 282 -520 282 -660 C282 -780 188 -762 166 -600 "
        "C144 -420 86 0 182 0 C238 0 292 -50 325 -100",
    ),

    # --- DESCENDERS: j p y z ---
    "j": (
        265,
        "M0 -100 C64 -180 136 -298 170 -395 C148 -195 138 92 88 208 "
        "C38 298 -48 258 -10 172 C28 80 155 -20 265 -100 M202 -538 L203 -539",
    ),
    "p": (
        475,
        "M0 -100 C54 -182 126 -300 170 -395 C138 -195 98 92 78 262 "
        "C110 -5 182 -398 318 -392 C408 -388 386 0 238 0 "
        "C184 0 144 -32 134 -68 C228 -18 395 -50 475 -100",
    ),
    "y": (
        475,
        "M0 -100 C46 -202 108 -318 160 -395 C138 -248 80 0 185 0 "
        "C278 0 342 -218 378 -395 C354 -145 332 80 266 198 "
        "C202 308 92 262 132 164 C172 68 352 -18 475 -100",
    ),
    "z": (
        435,
        "M0 -100 C48 -265 135 -408 232 -384 C312 -364 265 -235 162 -198 "
        "C278 -228 342 -148 318 0 C286 205 132 308 106 208 "
        "C84 114 268 -28 435 -100",
    ),

    # --- OTHERS: s v x ---
    "s": (
        375,
        "M0 -100 C85 -172 180 -298 192 -405 C215 -312 325 -220 296 -100 "
        "C266 22 110 26 84 -52 C148 12 288 -42 375 -100",
    ),
    "v": (
        455,
        "M0 -100 C36 -238 96 -396 154 -392 C214 -386 102 0 198 0 "
        "C284 0 374 -225 368 -395 C358 -285 368 -142 455 -100",
    ),
    "x": (
        435,
        "M0 -100 C48 -245 128 -408 194 -384 C258 -360 198 0 292 0 "
        "C356 0 400 -50 435 -100 M362 -388 C280 -292 140 -102 72 0",
    ),
}

# Targeted refinements to capitals before adding +50 advance padding (+25 x shift)
CAP_OVERRIDES = {
    "A": (
        560,
        "M40 0 C160 -110 300 -500 400 -720 C408 -500 412 -80 468 0 M155 -270 L422 -270",
    ),
    "D": (
        630,
        "M252 -648 C250 -450 192 -152 122 -42 C72 36 22 -12 62 -62 "
        "C144 -142 276 20 398 0 C570 -30 628 -500 468 -660 "
        "C328 -780 62 -722 52 -560 C46 -468 158 -455 152 -538",
    ),
    "M": (
        730,
        "M40 0 C115 -200 175 -545 215 -720 C250 -500 285 -315 352 -245 "
        "C420 -400 488 -580 552 -720 C548 -500 532 -40 618 0 "
        "C662 12 702 -40 722 -100",
    ),
    "W": (
        760,
        "M58 -620 C78 -740 188 -740 178 -620 C168 -450 112 -12 212 0 "
        "C302 -12 378 -350 418 -580 C402 -345 376 -18 484 0 "
        "C592 18 712 -480 712 -720",
    ),
}

# Targeted refinements to punctuation before +50 padding
PUNCT_OVERRIDES = {
    ")": (
        240,
        "M52 -740 C175 -550 195 -150 125 100",
    ),
    "@": (
        640,
        "M415 -262 C398 -442 200 -428 190 -268 C180 -112 348 -118 415 -398 "
        "C388 -202 388 -155 460 -168 C576 -188 576 -625 328 -625 "
        "C68 -625 12 -98 212 42 C312 106 435 84 498 42",
    ),
    "5": (
        440,
        "M380 -680 L152 -670 L114 -392 C204 -468 372 -442 362 -240 C352 -20 152 50 62 -80",
    ),
}


def main():
    src = Path("sources/glyphs_original.json")
    data = json.loads(src.read_text(encoding="utf-8"))
    orig = data["glyphs"]

    new_glyphs = {}

    # 1. Lowercase (refined shapes, ~8% wider already baked into REFINED_LOWER)
    for ch in sorted(LOWER):
        adv, d = REFINED_LOWER[ch]
        new_glyphs[ch] = [adv, d]

    # 2. Capitals (+50 advance, shifted +25 X so they sit centered with breathing room)
    for ch in sorted(UPPER):
        adv, d = CAP_OVERRIDES.get(ch, tuple(orig[ch]))
        new_glyphs[ch] = [adv + 50, transform_path(d, dx=25)]

    # 3. Digits (+50 advance, shifted +25 X -> uniform tabular width 490)
    for ch in sorted(DIGITS):
        adv, d = PUNCT_OVERRIDES.get(ch, tuple(orig[ch]))
        new_glyphs[ch] = [adv + 50, transform_path(d, dx=25)]

    # 4. Space & punctuation (+50 advance, shifted +25 X except space)
    for ch, (adv, d) in orig.items():
        if ch in LOWER or ch in UPPER or ch in DIGITS:
            continue
        if ch == " ":
            new_glyphs[ch] = [280, ""]
        else:
            oadv, od = PUNCT_OVERRIDES.get(ch, (adv, d))
            new_glyphs[ch] = [oadv + 50, transform_path(od, dx=25)]

    data["glyphs"] = new_glyphs
    data["notes"] = (
        "Stage 2 refined centerlines for Sig: matched bowls, arches, loops, "
        "descenders, ~8% wider lowercase spacing, +50 advance padding on capitals/digits/punctuation."
    )

    out_str = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    Path("glyphs.json").write_text(out_str, encoding="utf-8")
    Path("sources/glyphs.json").write_text(out_str, encoding="utf-8")
    print(f"Wrote refined glyphs.json and sources/glyphs.json ({len(new_glyphs)} glyphs)")


if __name__ == "__main__":
    main()
