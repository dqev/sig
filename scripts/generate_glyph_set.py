#!/usr/bin/env python3
"""Generate extended centerline glyph set for Sig from sources/glyphs-v2.json.

Preserves all user-crafted master paths in sources/glyphs-v2.json (join y=-140,
xHeight=-300, capHeight=-720, strokeWidth=70) with one mirror fix on ')', and
generates:
  - Full printable ASCII punctuation & symbols, curly quotes, low quotes,
    dashes, ellipsis, middle dot, bullet and non-breaking space
  - init / fina / init_fina (word-start lead-in, word-end finishing flick and
    combined single-letter form)
  - high / out / mid / high_fina / out_init (seamless high-waist joins at
    y=-230 after b o v w)
  - dbl / dbl_fina (organic subtle variation for doubled letters so they never
    look stamped, including word-final forms)
  - connected capitals A.conn-Z.conn whose individually curved connector
    strokes land at the baseline join
  - liga (f_f, t_t flowing connected ligatures and their word-final forms)
  - ss01 (simple clean monoline capitals A-Z)
  - salt (expressive swash capitals A-Z)
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path


TOKEN_RE = re.compile(r"[MLC]|-?\d+(?:\.\d+)?")
LOWER = [chr(c) for c in range(ord("a"), ord("z") + 1)]
UPPER = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
HIGH_EXIT = ["b", "o", "v", "w"]
# b/o use the high-waist path; f/t double are ligated (f_f/t_t) before calt.
DOUBLED = ["c", "d", "e", "g", "l", "m", "n", "p", "r", "s"]

JOIN_Y = -140.0
HIGH_Y = -230.0
JOIN_T = (0.55, -0.835)

CHAR_TO_NAME = {
    " ": "space",
    ".": "period",
    ",": "comma",
    "!": "exclam",
    "?": "question",
    "-": "hyphen",
    "'": "quotesingle",
    '"': "quotedbl",
    ":": "colon",
    ";": "semicolon",
    "&": "ampersand",
    "@": "at",
    "(": "parenleft",
    ")": "parenright",
    "/": "slash",
    "+": "plus",
    "=": "equal",
    "#": "numbersign",
    "$": "dollar",
    "%": "percent",
    "*": "asterisk",
    "<": "less",
    ">": "greater",
    "[": "bracketleft",
    "\\": "backslash",
    "]": "bracketright",
    "^": "asciicircum",
    "_": "underscore",
    "`": "grave",
    "{": "braceleft",
    "|": "bar",
    "}": "braceright",
    "~": "asciitilde",
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
}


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


def fmt(v: float) -> str:
    return str(int(round(v)))


def dump_svg_path(subpaths) -> str:
    parts = []
    for sp in subpaths:
        for seg in sp:
            op = seg[0]
            if op in ("M", "L"):
                parts.append(f"{op}{fmt(seg[1][0])} {fmt(seg[1][1])}")
            elif op == "C":
                coords = " ".join(f"{fmt(p[0])} {fmt(p[1])}" for p in seg[1:])
                parts.append(f"C{coords}")
    return " ".join(parts)


def shift_subpaths(sps, dx=0.0, dy=0.0):
    out = []
    for sp in sps:
        nsp = []
        for seg in sp:
            op = seg[0]
            if op in ("M", "L"):
                nsp.append((op, (seg[1][0] + dx, seg[1][1] + dy)))
            else:
                nsp.append(("C", *((p[0] + dx, p[1] + dy) for p in seg[1:])))
        out.append(nsp)
    return out


def scale_y_around(sps, pivot_y=JOIN_Y, sy=1.0, sx=1.0, adv=None):
    out = []
    for sp in sps:
        nsp = []
        for seg in sp:
            op = seg[0]
            if op in ("M", "L"):
                x, y = seg[1]
                nsp.append((op, (x * sx, pivot_y + (y - pivot_y) * sy)))
            else:
                pts = tuple((p[0] * sx, pivot_y + (p[1] - pivot_y) * sy) for p in seg[1:])
                nsp.append(("C", *pts))
        out.append(nsp)
    if adv is not None and out:
        new_adv = int(round(adv * sx))
        out[0][0] = ("M", (0, pivot_y))
        last = out[0][-1]
        if last[0] == "C":
            out[0][-1] = ("C", last[1], last[2], (new_adv, pivot_y))
        elif last[0] == "L":
            out[0][-1] = ("L", (new_adv, pivot_y))
        return new_adv, out
    return out


def make_high_entry(adv: int, d: str, join_y: float = HIGH_Y) -> tuple[int, str]:
    """Lift entry of main stroke from (0, -140) to (0, join_y) smoothly without dipping below join_y."""
    sps = parse_svg_path(d)
    if not sps:
        return adv, d
    sp = sps[main_subpath_index(sps, adv, JOIN_Y)]
    if len(sp) >= 2 and sp[1][0] == "C":
        p0, p1, p2, p3 = sp[0][1], sp[1][1], sp[1][2], sp[1][3]
        sp[0] = ("M", (0.0, join_y))
        new_p1 = (max(p1[0], 35.0), min(join_y, join_y + (p1[1] - join_y) * 0.45))
        new_p2 = (p2[0], min(p2[1], join_y + 8.0) if p3[1] < join_y else p2[1])
        sp[1] = ("C", new_p1, new_p2, p3)
    return adv, dump_svg_path(sps)


# High-exit paths for v2 (b, o, v, w) exiting horizontally at y = -230
HIGH_EXIT_PATHS = {
    "b": (
        450,
        "M0 -140 C50 -180 300 -580 275 -730 C250 -855 140 -730 100 -430 "
        "C70 -230 60 -80 70 -20 C100 -180 190 -300 290 -290 "
        "C392 -272 346 -8 206 -8 C118 -8 96 -78 134 -148 "
        "C176 -222 315 -232 450 -230",
    ),
    "o": (
        425,
        "M0 -140 C25 -240 110 -290 200 -290 C310 -290 290 -5 150 -5 "
        "C40 -5 50 -270 200 -290 C282 -298 345 -232 425 -230",
    ),
    "v": (
        590,
        "M0 -140 C65 -215 75 -290 145 -290 C215 -280 165 -5 285 -5 "
        "C400 -15 415 -230 485 -280 C518 -300 548 -232 590 -230",
    ),
    "w": (
        650,
        "M0 -140 C15 -180 30 -230 40 -280 C15 -180 -25 -5 90 -5 "
        "C190 -5 255 -155 290 -280 C265 -155 240 -5 355 -5 "
        "C475 -15 500 -205 525 -280 C542 -245 588 -232 650 -230",
    ),
}


def main_subpath_index(sps, adv: int, y: float = JOIN_Y) -> int:
    """Index of the subpath carrying the baseline join (ligatures can have
    decorative subpaths before their connecting stroke)."""
    best_idx, best_dist = 0, float("inf")
    for i, sp in enumerate(sps):
        seg = sp[-1]
        end = seg[3] if seg[0] == "C" else seg[1]
        dist = abs(end[0] - adv) + abs(end[1] - y)
        if dist < best_dist:
            best_idx, best_dist = i, dist
    return best_idx


def make_init(adv: int, d: str, exit_y: float = JOIN_Y) -> tuple[int, str]:
    """Subtle, smooth word-initial lead-in stroke (zero downward kink)."""
    sps = parse_svg_path(d)
    if not sps:
        return adv, d
    lead_shift = 28.0
    sps = shift_subpaths(sps, dx=lead_shift, dy=0.0)
    sp = sps[main_subpath_index(sps, adv + lead_shift, exit_y)]
    if len(sp) >= 2 and sp[1][0] == "C":
        p0 = sp[0][1]
        p1 = sp[1][1]
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        ln = math.hypot(dx, dy) or 1.0
        tx, ty = dx / ln, dy / ln
        start = (p0[0] - 28.0, min(p0[1] + 28.0, -35.0))
        c1 = (start[0] + 12.0, start[1] - 4.0)
        c2 = (p0[0] - tx * 14.0, p0[1] - ty * 14.0)
        sp.insert(1, ("C", c1, c2, p0))
        sp[0] = ("M", start)
    last = sp[-1]
    new_adv = int(round(adv + lead_shift))
    if last[0] == "C":
        sp[-1] = ("C", last[1], last[2], (new_adv, exit_y))
    elif last[0] == "L":
        sp[-1] = ("L", (new_adv, exit_y))
    # Ensure descender loops (e.g. word-initial j) never overhang left of x=0.
    min_x = float("inf")
    for cur_sp in sps:
        p = cur_sp[0][1]
        min_x = min(min_x, p[0])
        for seg in cur_sp[1:]:
            if seg[0] == "L":
                p = seg[1]
                min_x = min(min_x, p[0])
            elif seg[0] == "C":
                for i in range(1, 51):
                    pt, _ = _cubic_eval(p, seg[1], seg[2], seg[3], i / 50.0)
                    min_x = min(min_x, pt[0])
                p = seg[3]
    if min_x < -1.0:
        extra = math.ceil(35.0 - min_x)
        sps = shift_subpaths(sps, dx=extra, dy=0.0)
        new_adv += extra
    return new_adv, dump_svg_path(sps)


def make_fina(adv: int, d: str, exit_y: float = JOIN_Y) -> tuple[int, str]:
    """Subtle, natural word-final lift-off tail (tangent-continuous from true endpoint)."""
    sps = parse_svg_path(d)
    if not sps:
        return adv, d
    sp = sps[main_subpath_index(sps, adv, exit_y)]
    last = sp[-1]
    if last[0] == "C":
        p_end = last[3]
        p_prev = last[2]
        dx = p_end[0] - p_prev[0]
        dy = p_end[1] - p_prev[1]
        ln = math.hypot(dx, dy) or 1.0
        tx, ty = dx / ln, dy / ln
        flick_end = (p_end[0] + 46.0, p_end[1] - 18.0)
        c1 = (p_end[0] + tx * 18.0, p_end[1] + ty * 18.0)
        c2 = (flick_end[0] - 20.0, flick_end[1] + 6.0)
        sp.append(("C", c1, c2, flick_end))
    return int(round(adv + 52)), dump_svg_path(sps)


def make_dbl(ch: str, adv: int, d: str) -> tuple[int, str]:
    """Subtle organic variation for doubled letters while preserving exact joins."""
    presets = {
        "c": (1.03, 0.97),
        "d": (0.975, 1.025),
        "e": (1.03, 0.97),
        "g": (0.975, 0.975),
        "l": (0.96, 1.03),
        "m": (0.985, 0.965),
        "n": (1.025, 0.965),
        "p": (0.975, 0.975),
        "r": (1.03, 0.97),
        "s": (1.03, 1.025),
    }
    sx, sy = presets.get(ch, (1.02, 0.98))
    sps = parse_svg_path(d)
    new_adv, out = scale_y_around(sps, pivot_y=JOIN_Y, sy=sy, sx=sx, adv=adv)
    return new_adv, dump_svg_path(out)


def build_ligatures():
    return {
        "f_f": (
            650,
            "M0 -140 C95 -230 295 -600 278 -722 C248 -845 150 -722 122 -375 "
            "C94 -80 102 308 54 308 C-2 298 22 68 118 -38 C192 -100 256 -102 300 -140 "
            "C400 -230 608 -610 588 -736 C558 -860 458 -736 428 -384 "
            "C398 -80 408 325 358 325 C298 315 322 70 422 -40 C505 -100 595 -100 650 -140 "
            "M48 -288 C180 -312 410 -278 580 -304",
        ),
        "t_t": (
            640,
            "M0 -140 C75 -255 190 -480 225 -655 C175 -430 60 -5 175 -5 "
            "C225 -5 268 -68 302 -140 "
            "C378 -255 492 -485 525 -665 C475 -435 360 -5 475 -5 "
            "C540 -5 590 -70 640 -140 "
            "M72 -328 C215 -352 435 -318 600 -344",
        ),
    }


SIMPLE_CAPS = {
    "A": (560, "M70 0 L285 -715 L490 0 M148 -245 L418 -245"),
    "B": (550, "M120 0 L120 -715 C340 -720 430 -640 420 -520 C412 -415 310 -365 120 -365 C355 -365 465 -280 455 -155 C445 -35 335 0 120 0"),
    "C": (540, "M470 -590 C430 -720 265 -735 165 -615 C65 -495 55 -170 175 -55 C270 30 430 10 475 -115"),
    "D": (580, "M120 0 L120 -715 C380 -725 510 -565 505 -350 C500 -145 365 5 120 0"),
    "E": (480, "M420 -715 L120 -715 L120 0 L430 0 M120 -365 L370 -365"),
    "F": (470, "M420 -715 L120 -715 L120 0 M120 -365 L355 -365"),
    "G": (580, "M485 -590 C445 -725 270 -735 165 -615 C60 -490 55 -170 175 -55 C275 30 445 10 495 -115 L495 -345 L335 -345"),
    "H": (580, "M125 -715 L125 0 M455 -715 L455 0 M125 -365 L455 -365"),
    "I": (310, "M155 -715 L155 0 M80 -715 L230 -715 M80 0 L230 0"),
    "J": (420, "M330 -715 L330 -165 C330 20 140 50 75 -110"),
    "K": (550, "M125 -715 L125 0 M455 -715 L130 -350 L470 0"),
    "L": (470, "M125 -715 L125 0 L415 0"),
    "M": (690, "M110 0 L135 -715 L345 -220 L555 -715 L580 0"),
    "N": (580, "M120 0 L120 -715 L460 0 L460 -715"),
    "O": (610, "M305 -720 C130 -720 75 -520 75 -360 C75 -180 130 0 305 0 C480 0 535 -180 535 -360 C535 -520 480 -720 305 -720"),
    "P": (520, "M125 0 L125 -715 C345 -725 455 -635 450 -495 C445 -365 330 -310 125 -310"),
    "Q": (620, "M305 -720 C130 -720 75 -520 75 -360 C75 -180 130 0 305 0 C480 0 535 -180 535 -360 C535 -520 480 -720 305 -720 M340 -145 L515 45"),
    "R": (550, "M125 0 L125 -715 C345 -725 450 -635 445 -495 C440 -365 330 -315 125 -315 M275 -315 L465 0"),
    "S": (500, "M425 -605 C395 -720 205 -740 135 -645 C65 -550 115 -430 270 -365 C425 -300 475 -175 405 -75 C330 30 125 20 80 -105"),
    "T": (520, "M60 -715 L460 -715 M260 -715 L260 0"),
    "U": (570, "M115 -715 L115 -220 C115 -15 205 10 285 10 C365 10 455 -15 455 -220 L455 -715"),
    "V": (540, "M80 -715 L270 0 L460 -715"),
    "W": (740, "M70 -715 L195 0 L370 -530 L545 0 L670 -715"),
    "X": (520, "M90 -715 L430 0 M430 -715 L90 0"),
    "Y": (530, "M85 -715 L265 -330 L445 -715 M265 -330 L265 0"),
    "Z": (500, "M95 -715 L425 -715 L95 0 L435 0"),
}


CONNECT_SPECS = {
    # Pure single-arc (flips=0) calligraphic connectors for 21 capitals.
    # D, F, I, P, T stay disconnected in calt_conn for cleaner legibility (no belly stub / stem crossings / P->R).
    "A": ("append", 0, 620, 0.35, 0.35),
    "B": ("branch", 1, 3, 0.50, 625, 0.35, 0.35),
    "C": ("replace_end", 0, (420, 20), (585, -18), 710),
    "D": ("branch", 0, 5, 0.02, 990, 0.45, 0.45),
    "E": ("append_xy", 0, 545, (465, -75), (510, -85)),
    "F": ("append", 1, 600, 0.35, 0.40),
    "G": ("append_xy", 0, 670, (370, 50), (540, -30)),
    "H": ("replace_end_smooth", 2, 700, 0.36, 0.38),
    "I": ("append", 1, 460, 0.35, 0.40),
    "J": ("append_xy", 1, 540, (210, 75), (410, -25)),
    "K": ("replace_end_smooth", 1, 680, 0.36, 0.38),
    "L": ("append_xy", 0, 595, (535, -72), (565, -98)),
    "M": ("replace_end_smooth", 0, 820, 0.36, 0.38),
    "N": ("branch_xy", 0, 3, 0.0, 630, (490, 15), (565, -20)),
    "O": ("branch_xy", 0, 3, 0.0, 650, (420, 12), (555, -25)),
    "P": ("branch", 1, 2, 0.55, 660, 0.35, 0.45),
    "Q": ("append", 1, 720, 0.35, 0.35),
    "R": ("replace_end_smooth", 2, 690, 0.36, 0.38),
    "S": ("append_xy", 0, 545, (190, 10), (430, 15)),
    "T": ("append", 1, 620, 0.30, 0.40),
    "U": ("replace_end_smooth", 0, 720, 0.36, 0.38),
    "V": ("branch_xy", 0, 3, 0.0, 595, (360, 15), (500, -20)),
    "W": ("branch_xy", 0, 5, 0.0, 820, (620, 15), (735, -20)),
    "X": ("append", 0, 615, 0.35, 0.35),
    "Y": ("append_xy", 0, 630, (320, 75), (500, -30)),
    "Z": ("append_xy", 0, 595, (518, -72), (558, -100)),
}


def _cubic_eval(p0, c1, c2, p3, t):
    u = 1.0 - t
    x = u**3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * p3[0]
    y = u**3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * p3[1]
    dx = 3 * u * u * (c1[0] - p0[0]) + 6 * u * t * (c2[0] - c1[0]) + 3 * t * t * (p3[0] - c2[0])
    dy = 3 * u * u * (c1[1] - p0[1]) + 6 * u * t * (c2[1] - c1[1]) + 3 * t * t * (p3[1] - c2[1])
    return (x, y), (dx, dy)


def _append_connector(sp, target_x: float, k1: float, k2: float) -> tuple[int, str]:
    last = sp[-1]
    if last[0] == "C":
        p_end = last[3]
        p_prev = last[2]
    else:
        p_end = last[1]
        p_prev = sp[-2][-1]
    target = (float(target_x), JOIN_Y)
    dx = target[0] - p_end[0]
    dy = target[1] - p_end[1]
    dist = math.hypot(dx, dy) or 1.0
    tx, ty = p_end[0] - p_prev[0], p_end[1] - p_prev[1]
    tlen = math.hypot(tx, ty) or 1.0
    tx, ty = tx / tlen, ty / tlen
    c1 = (p_end[0] + tx * k1 * dist, p_end[1] + ty * k1 * dist)
    c2 = (target[0] - JOIN_T[0] * k2 * dist, target[1] - JOIN_T[1] * k2 * dist)
    sp.append(("C", c1, c2, target))
    return int(round(target_x)), target_x


def build_connected_caps(core: dict[str, list]):
    connected = {}
    for ch in UPPER:
        adv, d = core[ch]
        kind, *args = CONNECT_SPECS[ch]
        sps = parse_svg_path(d)
        if kind == "append":
            sp_idx, target_x, k1, k2 = args
            new_adv, _ = _append_connector(sps[sp_idx], target_x, k1, k2)
        elif kind == "append_xy":
            sp_idx, target_x, c1, c2 = args
            if sps[sp_idx][-1][0] == "M":
                raise ValueError(f"{ch} append_xy needs an existing segment")
            sps[sp_idx].append(("C", c1, c2, (float(target_x), JOIN_Y)))
            new_adv = int(round(target_x))
        elif kind == "replace_end":
            sp_idx, c1, c2, target_x = args
            sps[sp_idx][-1] = ("C", c1, c2, (float(target_x), JOIN_Y))
            new_adv = int(round(target_x))
        elif kind == "replace_end_smooth":
            sp_idx, target_x, k1, k2 = args
            sp = sps[sp_idx]
            prev = sp[-2]
            if prev[0] == "C":
                p_end = prev[3]
                p_prev = prev[2]
            else:
                p_end = prev[1]
                p_prev = sp[-3][-1]
            target = (float(target_x), JOIN_Y)
            dist = math.hypot(target[0] - p_end[0], target[1] - p_end[1]) or 1.0
            tx, ty = p_end[0] - p_prev[0], p_end[1] - p_prev[1]
            tlen = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tlen, ty / tlen
            c1 = (p_end[0] + tx * k1 * dist, p_end[1] + ty * k1 * dist)
            c2 = (target[0] - JOIN_T[0] * k2 * dist, target[1] - JOIN_T[1] * k2 * dist)
            sp[-1] = ("C", c1, c2, target)
            new_adv = int(round(target_x))
        elif kind == "branch":
            sp_idx, seg_idx, t, target_x, k1, k2 = args
            sp = sps[sp_idx]
            p0 = sp[seg_idx - 1][-1] if sp[seg_idx - 1][0] == "M" else sp[seg_idx - 1][-1]
            seg = sp[seg_idx]
            anchor, tangent = _cubic_eval(p0, seg[1], seg[2], seg[3], t)
            target = (float(target_x), JOIN_Y)
            dx, dy = target[0] - anchor[0], target[1] - anchor[1]
            dist = math.hypot(dx, dy) or 1.0
            tlen = math.hypot(*tangent) or 1.0
            tx, ty = tangent[0] / tlen, tangent[1] / tlen
            c1 = (anchor[0] + tx * k1 * dist, anchor[1] + ty * k1 * dist)
            c2 = (target[0] - JOIN_T[0] * k2 * dist, target[1] - JOIN_T[1] * k2 * dist)
            sps.append([("M", anchor), ("C", c1, c2, target)])
            new_adv = int(round(target_x))
        elif kind == "branch_xy":
            sp_idx, seg_idx, t, target_x, c1, c2 = args
            sp = sps[sp_idx]
            p0 = sp[seg_idx - 1][-1]
            seg = sp[seg_idx]
            anchor, _ = _cubic_eval(p0, seg[1], seg[2], seg[3], t)
            target = (float(target_x), JOIN_Y)
            sps.append([("M", anchor), ("C", c1, c2, target)])
            new_adv = int(round(target_x))
        else:
            raise ValueError(f"unknown connector spec for {ch}: {kind}")
        connected[ch] = (new_adv, dump_svg_path(sps))
    return connected


def build_swash_caps(core: dict[str, list]):
    swash = {}
    for ch in UPPER:
        adv, d = core[ch]
        sps = parse_svg_path(d)
        if not sps:
            swash[ch] = (adv, d)
            continue
        lead = 70.0 if ch in ("A", "B", "F", "H", "I", "J", "K", "L", "M", "N", "P", "R", "T", "U", "V", "W", "Y") else 25.0
        sps = shift_subpaths(sps, dx=lead, dy=0.0)
        new_adv = adv + lead + 50.0
        if ch in ("C", "G", "E", "S", "Z"):
            pe = sps[-1][-1][-1]
            sps[-1].append(("C", (pe[0] + 45, pe[1] - 28), (pe[0] + 92, pe[1] + 10), (pe[0] + 115, pe[1] - 32)))
            new_adv += 115.0 if ch == "C" else 35.0
        elif ch in ("A", "H", "K", "M", "N", "R", "U", "W", "X"):
            p0 = sps[0][0][1]
            c_start = (max(10.0, p0[0] - 96.0), min(10.0, p0[1] - 58.0) if p0[1] > -100 else p0[1] + 86.0)
            sps[0].insert(1, ("C", (c_start[0] + 24, c_start[1] - 46), (p0[0] - 28, p0[1] + 26), p0))
            sps[0][0] = ("M", c_start)
        elif ch in ("T", "F", "I", "J"):
            p0 = sps[0][0][1]
            c_start = (p0[0] - 80.0, p0[1] + 78.0)
            sps[0].insert(1, ("C", (c_start[0] - 18, c_start[1] - 92), (p0[0] - 24, p0[1] - 40), p0))
            sps[0][0] = ("M", c_start)
        elif ch == "D":
            sps[0].append(("C", (120 + lead, -480), (45 + lead, -610), (140 + lead, -695)))
        elif ch in ("B", "P", "L"):
            p0 = sps[0][0][1]
            c_start = (max(15.0, p0[0] - 78.0), p0[1] + 68.0)
            sps[0].insert(1, ("C", (c_start[0] - 20, c_start[1] - 52), (p0[0] - 32, p0[1] + 22), p0))
            sps[0][0] = ("M", c_start)
        swash[ch] = (int(round(new_adv)), dump_svg_path(sps))
    return swash


def build_extra_punct():
    return {
        # Exact 180-deg rotational/mirrored curly quotes (open crisp strokes, zero filled blobs)
        "quoteleft": (220, "M128 -544 C82 -588 72 -650 110 -690"),
        "quoteright": (220, "M92 -690 C138 -646 148 -584 110 -544"),
        "quotedblleft": (
            335,
            "M128 -544 C82 -588 72 -650 110 -690 "
            "M243 -544 C197 -588 187 -650 225 -690",
        ),
        "quotedblright": (
            335,
            "M92 -690 C138 -646 148 -584 110 -544 "
            "M207 -690 C253 -646 263 -584 225 -544",
        ),
        # Baseline low quotes matched to quoteright / quotedblright & comma curve
        "quotesinglbase": (220, "M95 -20 C130 22 138 72 105 104"),
        "quotedblbase": (
            335,
            "M95 -20 C130 22 138 72 105 104 "
            "M210 -20 C245 22 253 72 220 104",
        ),
        "endash": (540, "M70 -240 L470 -240"),
        "emdash": (880, "M70 -240 L810 -240"),
        "ellipsis": (500, "M100 -20 L102 -20 M250 -20 L252 -20 M400 -20 L402 -20"),
        "periodcentered": (420, "M210 -330 L211 -331"),
        "bullet": (420, "M210 -330 L211 -331"),
        "nbspace": (260, ""),
        # Missing printable ASCII symbols
        "numbersign": (
            600,
            "M230 -640 L170 -40 M410 -640 L350 -40 M110 -450 L510 -450 M90 -240 L490 -240",
        ),
        "dollar": (
            530,
            "M400 -570 C360 -705 160 -720 140 -575 C120 -455 390 -420 390 -255 "
            "C390 -85 160 -60 110 -200 M270 -720 L270 10",
        ),
        "percent": (
            660,
            "M250 -520 C250 -478.6 216.4 -445 175 -445 C133.6 -445 100 -478.6 100 -520 "
            "C100 -561.4 133.6 -595 175 -595 C216.4 -595 250 -561.4 250 -520 "
            "M560 -175 C560 -133.6 526.4 -100 485 -100 C443.6 -100 410 -133.6 410 -175 "
            "C410 -216.4 443.6 -250 485 -250 C526.4 -250 560 -216.4 560 -175 "
            "M555 -690 L110 -10",
        ),
        "asterisk": (
            430,
            "M215 -620 L215 -320 M125 -570 L305 -370 M305 -570 L125 -370",
        ),
        "less": (520, "M400 -620 L120 -400 L400 -180"),
        "greater": (520, "M120 -620 L400 -400 L120 -180"),
        "bracketleft": (400, "M270 -700 L130 -700 L130 20 L270 20"),
        "backslash": (430, "M90 -700 L340 40"),
        "bracketright": (400, "M130 -700 L270 -700 L270 20 L130 20"),
        "asciicircum": (430, "M110 -500 L215 -680 L320 -500"),
        "underscore": (520, "M60 90 L460 90"),
        "grave": (300, "M105 -690 L205 -545"),
        "braceleft": (
            480,
            "M330 -700 C260 -700 230 -665 230 -610 L230 -480 C230 -430 200 -405 150 -400 "
            "C200 -395 230 -370 230 -320 L230 -70 C230 -15 260 20 330 20",
        ),
        "bar": (260, "M130 -720 L130 30"),
        "braceright": (
            480,
            "M150 -700 C220 -700 250 -665 250 -610 L250 -480 C250 -430 280 -405 330 -400 "
            "C280 -395 250 -370 250 -320 L250 -70 C250 -15 220 20 150 20",
        ),
        "asciitilde": (
            560,
            "M90 -390 C150 -480 220 -480 280 -390 C340 -300 410 -300 470 -390",
        ),
    }


def main():
    source_path = Path("sources/glyphs-v2.json")
    data = json.loads(source_path.read_text(encoding="utf-8"))
    core = dict(data["glyphs"])

    glyphs = {}
    unicodes = {}

    for ch, (adv, d) in core.items():
        gname = CHAR_TO_NAME.get(ch, ch)
        glyphs[gname] = [adv, d]
        unicodes[gname] = ord(ch)

    extra_u = {
        "quoteleft": 0x2018,
        "quoteright": 0x2019,
        "quotesinglbase": 0x201A,
        "quotedblleft": 0x201C,
        "quotedblright": 0x201D,
        "quotedblbase": 0x201E,
        "endash": 0x2013,
        "emdash": 0x2014,
        "ellipsis": 0x2026,
        "periodcentered": 0x00B7,
        "bullet": 0x2022,
        "nbspace": 0x00A0,
    }
    # All printable ASCII must resolve through the standard AGL names above.
    for code in range(0x21, 0x7F):
        ch = chr(code)
        if ch not in CHAR_TO_NAME and ch not in core:
            raise SystemExit(f"Missing glyph or CHAR_TO_NAME entry for printable ASCII U+{code:04X} {ch!r}")
    name_to_char = {v: k for k, v in CHAR_TO_NAME.items()}
    for gname, (adv, d) in build_extra_punct().items():
        glyphs[gname] = [adv, d]
        unicodes[gname] = extra_u[gname] if gname in extra_u else ord(name_to_char[gname])

    for ch in LOWER:
        adv, d = core[ch]
        init_adv, init_d = make_init(adv, d, exit_y=JOIN_Y)
        glyphs[f"{ch}.init"] = [init_adv, init_d]
        glyphs[f"{ch}.init_fina"] = list(make_fina(init_adv, init_d, exit_y=JOIN_Y))
        glyphs[f"{ch}.fina"] = list(make_fina(adv, d, exit_y=JOIN_Y))
        h_adv, h_d = make_high_entry(adv, d, join_y=HIGH_Y)
        glyphs[f"{ch}.high"] = [h_adv, h_d]
        glyphs[f"{ch}.high_fina"] = list(make_fina(h_adv, h_d, exit_y=JOIN_Y))

    for ch in HIGH_EXIT:
        adv, d = HIGH_EXIT_PATHS[ch]
        glyphs[f"{ch}.out"] = [adv, d]
        glyphs[f"{ch}.out_init"] = list(make_init(adv, d, exit_y=HIGH_Y))
        m_adv, m_d = make_high_entry(adv, d, join_y=HIGH_Y)
        glyphs[f"{ch}.mid"] = [m_adv, m_d]

    for ch in DOUBLED:
        adv, d = core[ch]
        dbl_adv, dbl_d = make_dbl(ch, adv, d)
        glyphs[f"{ch}.dbl"] = [dbl_adv, dbl_d]
        glyphs[f"{ch}.dbl_fina"] = list(make_fina(dbl_adv, dbl_d, exit_y=JOIN_Y))

    for lname, (adv, d) in build_ligatures().items():
        glyphs[lname] = [adv, d]
        glyphs[f"{lname}.fina"] = list(make_fina(adv, d, exit_y=JOIN_Y))
        l_init_adv, l_init_d = make_init(adv, d, exit_y=JOIN_Y)
        glyphs[f"{lname}.init"] = [l_init_adv, l_init_d]
        glyphs[f"{lname}.init_fina"] = list(make_fina(l_init_adv, l_init_d, exit_y=JOIN_Y))
        lh_adv, lh_d = make_high_entry(adv, d, join_y=HIGH_Y)
        glyphs[f"{lname}.high"] = [lh_adv, lh_d]
        glyphs[f"{lname}.high_fina"] = list(make_fina(lh_adv, lh_d, exit_y=JOIN_Y))

    for ch, (adv, d) in build_connected_caps(core).items():
        glyphs[f"{ch}.conn"] = [adv, d]

    for ch in UPPER:
        adv, d = SIMPLE_CAPS[ch]
        glyphs[f"{ch}.ss01"] = [adv, d]

    for ch, (adv, d) in build_swash_caps(core).items():
        glyphs[f"{ch}.salt"] = [adv, d]

    out = {
        "unitsPerEm": data["unitsPerEm"],
        "baseline": data["baseline"],
        "xHeight": data["xHeight"],
        "capHeight": data["capHeight"],
        "ascender": data["ascender"],
        "descender": data["descender"],
        "strokeWidth": data["strokeWidth"],
        "lowercaseJoin": data["lowercaseJoin"],
        "glyphs": glyphs,
        "unicodes": unicodes,
    }
    out_path = Path("sources/extended_glyphs.json")
    out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} from {source_path} ({len(glyphs)} total glyphs, {len(unicodes)} Unicode-mapped)")


if __name__ == "__main__":
    main()
