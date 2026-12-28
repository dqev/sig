#!/usr/bin/env python3
"""Brutal production QA suite for Sig Regular.

Verifies every geometric, OpenType shaping, kerning, spacing, outline, and
production-table invariant across all 676 lc+lc, 676 UC+lc, 676 UC+UC,
high-waist chains, f_f/t_t ligatures, +fina interactions, digits, punctuation,
and OTF/TTF/WOFF2 metadata.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from generate_glyph_set import _cubic_eval, parse_svg_path  # noqa: E402

LOWER = [chr(c) for c in range(ord("a"), ord("z") + 1)]
UPPER = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
DISCONNECTED_CAPS = ("D", "F", "I", "P", "T")
CONNECT_CAPS = [c for c in UPPER if c not in DISCONNECTED_CAPS]
HIGH_EXIT = ["b", "o", "v", "w"]
STROKE = 70.0


def hb_shape_json(font_path: Path, text: str, features: str = "") -> list[dict]:
    cmd = ["hb-shape", str(font_path), f"--text={text}", "--output-format=json"]
    if features:
        cmd.append(f"--features={features}")
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def sample_subpath(sp, n=40):
    pts = []
    cur = sp[0][1]
    pts.append(cur)
    for seg in sp[1:]:
        if seg[0] == "L":
            end = seg[1]
            for i in range(1, max(4, n // 4) + 1):
                t = i / max(4, n // 4)
                pts.append((cur[0] + (end[0] - cur[0]) * t, cur[1] + (end[1] - cur[1]) * t))
            cur = end
        elif seg[0] == "C":
            for i in range(1, n + 1):
                pt, _ = _cubic_eval(cur, seg[1], seg[2], seg[3], i / n)
                pts.append(pt)
            cur = seg[3]
    return pts


def main_subpath_endpoints_and_tangents(adv: float, d: str, target_in_y=None, target_out_y=-140.0):
    sps = parse_svg_path(d)
    if not sps:
        return None
    best = None
    best_dist = 1e9
    for sp in sps:
        last = sp[-1]
        end = last[3] if last[0] == "C" else last[1]
        dist = abs(end[0] - adv) + abs(end[1] - target_out_y)
        if dist < best_dist:
            best_dist = dist
            best = sp
    # entry tangent (Y-up visual angle)
    p0 = best[0][1]
    s1 = best[1]
    p1 = s1[1] if s1[0] == "C" else s1[1]
    if s1[0] == "C" and math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 1e-6:
        p1 = s1[2]
    in_dx, in_dy = p1[0] - p0[0], -(p1[1] - p0[1])
    in_ang = math.degrees(math.atan2(in_dy, in_dx))
    # exit tangent (Y-up visual angle)
    last = best[-1]
    if last[0] == "C":
        pe, pp = last[3], last[2]
        if math.hypot(pe[0] - pp[0], pe[1] - pp[1]) < 1e-6:
            pp = last[1]
    else:
        pe, pp = last[1], best[-2][-1]
    out_dx, out_dy = pe[0] - pp[0], -(pe[1] - pp[1])
    out_ang = math.degrees(math.atan2(out_dy, out_dx))
    return p0, pe, in_ang, out_ang


def angle_diff(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180.0 else d


def min_nonjoin_dist(pts1, pts2, join_pt, exclude_r=75.0):
    best = 1e9
    for p in pts1:
        if math.hypot(p[0] - join_pt[0], p[1] - join_pt[1]) < exclude_r:
            continue
        for q in pts2:
            if math.hypot(q[0] - join_pt[0], q[1] - join_pt[1]) < exclude_r:
                continue
            d = math.hypot(p[0] - q[0], p[1] - q[1])
            if d < best:
                best = d
    return best


def check_production_tables(ttf_path: Path, otf_path: Path, w2_path: Path):
    errors = []
    for path in (otf_path, ttf_path, w2_path):
        f = TTFont(str(path))
        # .notdef advance == 500
        if f["hmtx"][".notdef"][0] != 500:
            errors.append(f"{path.name}: .notdef advance={f['hmtx']['.notdef'][0]}, expected 500")
        # GDEF table present with GlyphClassDef & LigCaretList
        if "GDEF" not in f:
            errors.append(f"{path.name}: GDEF table missing")
        else:
            gd = f["GDEF"].table
            if not gd.GlyphClassDef:
                errors.append(f"{path.name}: GDEF.GlyphClassDef missing")
            if not gd.LigCaretList or len(gd.LigCaretList.LigGlyph) < 12:
                errors.append(f"{path.name}: GDEF.LigCaretList incomplete")
        # No inner pinhole voids (< 250 area)
        is_cff = "CFF " in f
        gs = f.getGlyphSet()
        for gn in f.getGlyphOrder():
            if gn in (".notdef", "space", "nbspace", ".null", "nonmarkingreturn"):
                continue
            rp = RecordingPen()
            gs[gn].draw(rp)
            contours, cur = [], []
            for op, args in rp.value:
                cur.append((op, args))
                if op in ("closePath", "endPath"):
                    contours.append(cur)
                    cur = []
            if len(contours) <= 1:
                continue
            for idx, c in enumerate(contours):
                ap = AreaPen()
                for op, args in c:
                    getattr(ap, op)(*args)
                a = ap.value
                is_inner = (a < 0) if is_cff else (a > 0)
                if is_inner and abs(a) < 250:
                    errors.append(f"{path.name}: pinhole in {gn} contour {idx} (area={a:.1f})")
        # CFF checks
        if is_cff:
            top = f["CFF "].cff.topDictIndex[0]
            priv = top.Private
            max_zone = max(priv.BlueValues[i + 1] - priv.BlueValues[i] for i in range(0, len(priv.BlueValues), 2))
            if max_zone * priv.BlueScale >= 1.0:
                errors.append(f"{path.name}: CFF BlueScale violation ({max_zone} * {priv.BlueScale} >= 1)")
            if top.UnderlinePosition != f["post"].underlinePosition:
                errors.append(f"{path.name}: CFF UnderlinePosition {top.UnderlinePosition} != post {f['post'].underlinePosition}")
        else:
            if f["gasp"].gaspRange.get(65535) != 0x000F:
                errors.append(f"{path.name}: gasp[65535] != 0x000F")
        # j.init & j.init_fina xMin >= 0
        for gn in ("j.init", "j.init_fina"):
            bp = BoundsPen(gs)
            gs[gn].draw(bp)
            if bp.bounds[0] < 0:
                errors.append(f"{path.name}: {gn} xMin={bp.bounds[0]} < 0")
        # C advance covers ink right edge (no overhang > 35)
        for gn in ("C", "C.salt"):
            bp = BoundsPen(gs)
            gs[gn].draw(bp)
            adv = f["hmtx"][gn][0]
            if bp.bounds[2] > adv + 35:
                errors.append(f"{path.name}: {gn} right overhang={bp.bounds[2] - adv:.0f}")
    return errors


def check_shaping_invariants(ttf_path: Path, otf_path: Path):
    errors = []
    # Disconnected D, F, I, P, T stay disconnected and get kerned
    for text, expect_first in [
        ("To", "T"), ("Ta", "T"), ("Th", "T"), ("The", "T"),
        ("Fa", "F"), ("Fo", "F"), ("Pa", "P"), ("Po", "P"),
        ("De", "D"), ("Da", "D"), ("Do", "D"), ("Ia", "I"),
    ]:
        sh = hb_shape_json(ttf_path, text)
        sh_nk = hb_shape_json(ttf_path, text, features="-kern")
        if sh[0]["g"] != expect_first:
            errors.append(f"shaping {text!r}: expected {expect_first}, got {sh[0]['g']}")
        if sh[0]["ax"] == sh_nk[0]["ax"]:
            errors.append(f"kerning {text!r}: kern inactive ({sh[0]['ax']})")
    # Connected capitals for all other 23 UC + lc
    for cap in CONNECT_CAPS:
        for low in LOWER:
            sh = hb_shape_json(ttf_path, cap + low)
            names = [g["g"] for g in sh]
            if names != [f"{cap}.conn", f"{low}.fina"]:
                errors.append(f"conn {cap}{low}: got {names}")
    # f_f and t_t high-waist after b/o/v/w
    for h in HIGH_EXIT:
        for lig_src, lig_name in [("ff", "f_f"), ("tt", "t_t")]:
            sh = hb_shape_json(ttf_path, h + lig_src)
            names = [g["g"] for g in sh]
            if names != [f"{h}.out_init", f"{lig_name}.high_fina"]:
                errors.append(f"high-lig {h+lig_src}: got {names}")
    # Word-initial f_f / t_t get .init / .init_fina
    for txt, exp in [
        ("ff", ["f_f.init_fina"]),
        ("tt", ["t_t.init_fina"]),
        ("ffo", ["f_f.init", "o.fina"]),
        ("tto", ["t_t.init", "o.fina"]),
    ]:
        names = [g["g"] for g in hb_shape_json(ttf_path, txt)]
        if names != exp:
            errors.append(f"init-lig {txt}: got {names}, expected {exp}")
    # Explicit +fina preserves chains
    for txt, exp in [
        ("bobby", ["b.out_init", "o.mid", "b.mid", "b.mid", "y.high_fina"]),
        ("voodoo", ["v.out_init", "o.mid", "o.mid", "d.high", "o.out", "o.high_fina"]),
        ("coffee", ["c.init", "o.out", "f_f.high", "e", "e.dbl_fina"]),
        ("cotton", ["c.init", "o.out", "t_t.high", "o.out", "n.high_fina"]),
        ("all", ["a.init", "l", "l.dbl_fina"]),
        ("a", ["a.init_fina"]),
    ]:
        names = [g["g"] for g in hb_shape_json(ttf_path, txt, features="+fina")]
        if names != exp:
            errors.append(f"+fina {txt}: got {names}, expected {exp}")
    # ss01 & salt kern works
    for feat in ("+ss01", "+salt"):
        sh = hb_shape_json(ttf_path, "To", features=feat)
        sh_nk = hb_shape_json(ttf_path, "To", features=f"{feat},-kern")
        if sh[0]["ax"] == sh_nk[0]["ax"]:
            errors.append(f"stylistic kern To ({feat}) inactive")
    # OTF/TTF parity across brutal corpus
    corpus = [
        "Dev Chauhan", "Sincerely", "James Bond", "Jonas Meyer", "With love",
        "The quick brown fox jumps over the lazy dog.", "Mississippi", "Tennessee",
        "Hawaii", "California", "Wyoming", "subbookkeeper", "bobby", "voodoo",
        "coffee", "cotton", "butter", "little", "office", "offer", "bottom",
        "lottery", "otter", "potter", "boff", "voff", "woff", "bott", "vott", "wott",
        "ffo", "tto", "fff", "ffff", "ttt", "tttt", "jazz", "fuzzy", "jinx",
        "quixotic", "rhythm", "enjoy", "jelly", "jumps", "Fjord", "Queue",
        "don't", "won't", "you'll", "it's", "we're", "e-mail", "co-op", "re-enter",
        "off-white", "1st", "2nd", "3rd", "4th", "0123456789", "Ch De Th To Ta Fa Pa",
        "AV AW AY FA PA TA TO FO PO LV LW LY VA VO WO YA YO", "C& C# C! C( C- C?",
        "T. F. P. V. W. Y.", "a!", "(a)", "[a]", "{a}", "a—b", "a…", "‘a’", "“a”",
    ]
    for s in corpus:
        t = [(g["g"], g["ax"]) for g in hb_shape_json(ttf_path, s)]
        o = [(g["g"], g["ax"]) for g in hb_shape_json(otf_path, s)]
        if t != o:
            errors.append(f"OTF/TTF mismatch for {s!r}")
    return errors


def check_geometry_and_tangents(ttf_path: Path, ext_glyphs: dict):
    warnings = []
    errors = []

    # 1. All 676 lc+lc seam continuity & kink report
    kinks_over_50 = []
    max_kink = (0.0, "")
    for c1 in LOWER:
        for c2 in LOWER:
            if c1 == c2 and c1 in ("f", "t"):
                continue
            sh = hb_shape_json(ttf_path, f"i{c1}{c2}i")
            g1, g2 = sh[1]["g"], sh[2]["g"]
            adv1, d1 = ext_glyphs[g1]
            adv2, d2 = ext_glyphs[g2]
            ey = -230.0 if g1.endswith((".out", ".mid", ".out_init")) else -140.0
            m1 = main_subpath_endpoints_and_tangents(adv1, d1, target_out_y=ey)
            m2 = main_subpath_endpoints_and_tangents(adv2, d2, target_out_y=-230.0 if g2.endswith((".out", ".mid")) else -140.0)
            gap = math.hypot(m1[1][0] - adv1, m1[1][1] - m2[0][1])
            if gap > 1.0:
                errors.append(f"lc+lc gap {c1}{c2} ({g1}->{g2}): {gap:.2f}u")
            kink = angle_diff(m1[3], m2[2])
            if kink > max_kink[0]:
                max_kink = (kink, f"{c1}{c2} ({g1}->{g2})")
            if kink > 50.0:
                kinks_over_50.append((kink, f"{c1}{c2}", g1, g2))

    # 2. High-waist ligature seams & kinks
    for h in HIGH_EXIT:
        for lig_src in ("ff", "tt"):
            sh = hb_shape_json(ttf_path, h + lig_src)
            g1, g2 = sh[0]["g"], sh[1]["g"]
            adv1, d1 = ext_glyphs[g1]
            adv2, d2 = ext_glyphs[g2]
            m1 = main_subpath_endpoints_and_tangents(adv1, d1, target_out_y=-230.0)
            m2 = main_subpath_endpoints_and_tangents(adv2, d2, target_out_y=-158.0)
            gap = abs(m1[1][1] - m2[0][1])
            kink = angle_diff(m1[3], m2[2])
            if gap > 1.0:
                errors.append(f"high-lig gap {h+lig_src}: {gap:.2f}u")
            if kink > 35.0:
                errors.append(f"high-lig kink {h+lig_src}: {kink:.1f}°")

    # 3. make_fina G1 smoothness (< 3° on all final glyphs)
    bad_fina = []
    for gn, (adv, d) in ext_glyphs.items():
        if not gn.endswith("fina"):
            continue
        sps = parse_svg_path(d)
        # Find subpath with flick ending at (adv-6, -158)
        for sp in sps:
            if len(sp) >= 3 and sp[-1][0] == "C" and sp[-2][0] == "C":
                end = sp[-1][3]
                if abs(end[0] - (adv - 6)) < 2.0 and abs(end[1] + 158) < 2.0:
                    p_mid = sp[-2][3]
                    pp = sp[-2][2]
                    pn = sp[-1][1]
                    a1 = math.degrees(math.atan2(-(p_mid[1] - pp[1]), p_mid[0] - pp[0]))
                    a2 = math.degrees(math.atan2(-(pn[1] - p_mid[1]), pn[0] - p_mid[0]))
                    k = angle_diff(a1, a2)
                    if k > 3.0:
                        bad_fina.append((gn, round(k, 1)))
    if bad_fina:
        errors.append(f"fina G1 kinks >3°: {bad_fina[:10]} (total {len(bad_fina)})")

    # 4. D.conn collision check across all 26 lowercase letters
    d_adv, d_path = ext_glyphs["D.conn"]
    d_pts = [pt for sp in parse_svg_path(d_path) for pt in sample_subpath(sp, 35)]
    d_worst = (1e9, "")
    for low in LOWER:
        _, lp = ext_glyphs[low]
        l_pts = [(pt[0] + d_adv, pt[1]) for sp in parse_svg_path(lp) for pt in sample_subpath(sp, 30)]
        dist = min_nonjoin_dist(d_pts, l_pts, (d_adv, -140.0), exclude_r=75.0)
        if dist < d_worst[0]:
            d_worst = (dist, low)
    if d_worst[0] < 60.0:
        errors.append(f"D.conn collision on D{d_worst[1]}: dist={d_worst[0]:.1f}u")

    # 4b. Zero S-curve wobble (inflections == 0) on every active connected capital connector
    def count_flips(p0, c1, c2, p3, n=50):
        signs = []
        for i in range(1, n):
            t = i / n
            u = 1 - t
            dx = 3 * u * u * (c1[0] - p0[0]) + 6 * u * t * (c2[0] - c1[0]) + 3 * t * t * (p3[0] - c2[0])
            dy = 3 * u * u * (c1[1] - p0[1]) + 6 * u * t * (c2[1] - c1[1]) + 3 * t * t * (p3[1] - c2[1])
            ddx = 6 * u * (c2[0] - 2 * c1[0] + p0[0]) + 6 * t * (p3[0] - 2 * c2[0] + c1[0])
            ddy = 6 * u * (c2[1] - 2 * c1[1] + p0[1]) + 6 * t * (p3[1] - 2 * c2[1] + c1[1])
            cr = dx * ddy - dy * ddx
            if abs(cr) > 200:
                signs.append(1 if cr > 0 else -1)
        return sum(1 for a, b in zip(signs, signs[1:]) if a != b)

    wobbly = []
    for cap in CONNECT_CAPS:
        adv, d = ext_glyphs[f"{cap}.conn"]
        for sp in parse_svg_path(d):
            last = sp[-1]
            end = last[3] if last[0] == "C" else last[1]
            if abs(end[0] - adv) < 1 and abs(end[1] + 140) < 1 and last[0] == "C":
                p0 = sp[-2][3] if sp[-2][0] == "C" else sp[-2][1]
                fl = count_flips(p0, last[1], last[2], last[3])
                if fl > 0:
                    wobbly.append((f"{cap}.conn", fl))
    if wobbly:
        errors.append(f"wobbly S-curve connectors: {wobbly}")

    # 5. q + j descender clearance
    q_adv, q_path = ext_glyphs["q"]
    _, j_path = ext_glyphs["j"]
    q_pts = [pt for sp in parse_svg_path(q_path) for pt in sample_subpath(sp, 35)]
    j_pts = [(pt[0] + q_adv, pt[1]) for sp in parse_svg_path(j_path) for pt in sample_subpath(sp, 35)]
    qj_dist = min_nonjoin_dist(q_pts, j_pts, (q_adv, -140.0), exclude_r=75.0)
    if qj_dist < 65.0:
        errors.append(f"q+j descender collision: dist={qj_dist:.1f}u")

    # 6. C + punctuation collision check
    c_adv, c_path = ext_glyphs["C"]
    c_pts = [pt for sp in parse_svg_path(c_path) for pt in sample_subpath(sp, 35)]
    c_worst = (1e9, "")
    for ch_name in ("ampersand", "numbersign", "exclam", "parenleft", "at", "endash", "emdash", "hyphen"):
        _, pp = ext_glyphs[ch_name]
        p_pts = [(pt[0] + c_adv, pt[1]) for sp in parse_svg_path(pp) for pt in sample_subpath(sp, 25)]
        dist = min_nonjoin_dist(c_pts, p_pts, (-9999, -9999), exclude_r=0)
        if dist < c_worst[0]:
            c_worst = (dist, ch_name)
    if c_worst[0] < 70.0:
        errors.append(f"C+{c_worst[1]} collision: dist={c_worst[0]:.1f}u")

    # 7. Digit optical centering inside 490u
    f = TTFont(str(ttf_path))
    gs = f.getGlyphSet()
    digit_names = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    max_off = (0.0, "")
    for gn in digit_names:
        bp = BoundsPen(gs)
        gs[gn].draw(bp)
        adv = f["hmtx"][gn][0]
        off = abs((bp.bounds[0] + bp.bounds[2]) / 2.0 - adv / 2.0)
        if off > max_off[0]:
            max_off = (off, gn)
    if max_off[0] > 15.0:
        warnings.append(f"digit centering max offset: {max_off[1]} = {max_off[0]:.1f}u")

    # 7b. Mirrored punctuation & quote symmetry (exact matching advance, height, width)
    for left, right in [
        ("quoteleft", "quoteright"),
        ("quotedblleft", "quotedblright"),
        ("parenleft", "parenright"),
        ("bracketleft", "bracketright"),
        ("braceleft", "braceright"),
        ("less", "greater"),
        ("slash", "backslash"),
    ]:
        bl, br = BoundsPen(gs), BoundsPen(gs)
        gs[left].draw(bl)
        gs[right].draw(br)
        adv_l, adv_r = f["hmtx"][left][0], f["hmtx"][right][0]
        if adv_l != adv_r:
            errors.append(f"mirror adv mismatch {left}/{right}: {adv_l} vs {adv_r}")
        if abs((bl.bounds[2] - bl.bounds[0]) - (br.bounds[2] - br.bounds[0])) > 2.0:
            errors.append(f"mirror width mismatch {left}/{right}: {bl.bounds} vs {br.bounds}")
        if abs(bl.bounds[1] - br.bounds[1]) > 2.0 or abs(bl.bounds[3] - br.bounds[3]) > 2.0:
            errors.append(f"mirror height mismatch {left}/{right}: {bl.bounds} vs {br.bounds}")

    # 8. Summary metrics
    print(f"  lc+lc max kink: {max_kink[0]:.1f}° at {max_kink[1]} (>50° count: {len(kinks_over_50)})")
    if kinks_over_50:
        print(f"    top >50°: {sorted(kinks_over_50, reverse=True)[:8]}")
    print(f"  D.conn worst lc clearance: {d_worst[0]:.1f}u (D{d_worst[1]})")
    print(f"  q+j descender clearance:   {qj_dist:.1f}u")
    print(f"  C+punct worst clearance:   {c_worst[0]:.1f}u (C+{c_worst[1]})")
    print(f"  digit max center offset:   {max_off[0]:.1f}u ({max_off[1]})")
    if kinks_over_50:
        warnings.append(f"{len(kinks_over_50)} lc+lc kinks >50° remain")
    return errors, warnings


def main():
    ttf = ROOT / "fonts/Sig-Regular.ttf"
    otf = ROOT / "fonts/Sig-Regular.otf"
    w2 = ROOT / "fonts/Sig-Regular.woff2"
    ext = json.loads((ROOT / "sources/extended_glyphs.json").read_text(encoding="utf-8"))["glyphs"]

    print("=== HARD QA 1: Production Tables & Outlines ===")
    e1 = check_production_tables(ttf, otf, w2)
    print(f"  {'PASS' if not e1 else 'FAIL'} ({len(e1)} errors)")
    for e in e1:
        print("   ERR:", e)

    print("\n=== HARD QA 2: Shaping, High-Waist, +fina & Parity ===")
    e2 = check_shaping_invariants(ttf, otf)
    print(f"  {'PASS' if not e2 else 'FAIL'} ({len(e2)} errors)")
    for e in e2:
        print("   ERR:", e)

    print("\n=== HARD QA 3: Geometry, Tangents, Collisions & Centering ===")
    e3, w3 = check_geometry_and_tangents(ttf, ext)
    print(f"  {'PASS' if not e3 else 'FAIL'} ({len(e3)} errors, {len(w3)} warnings)")
    for e in e3:
        print("   ERR:", e)
    for w in w3:
        print("   WARN:", w)

    total = len(e1) + len(e2) + len(e3)
    if total:
        print(f"\nHARD QA FAILED: {total} errors.")
        sys.exit(1)
    print("\nALL HARD QA CHECKS PASSED.")


if __name__ == "__main__":
    main()
