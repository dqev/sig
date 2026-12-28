#!/usr/bin/env python3
"""Stages 4 & 5: Finalize OTF, TTF, and WOFF2 fonts with fontTools.

Sets exact vertical metrics (ascender 900, descender -440, lineGap 0, USE_TYPO_METRICS),
proper family/style names (Sig), OS/2 weights (300/400/700), OFL 1.1 metadata, compiles
OpenType features (init, fina, calt, liga, kern, ss01, salt), and writes OTF, TTF, WOFF2.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeatures
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram


WEIGHT_META = {
    "Light": {"usWeightClass": 300, "panoseWeight": 4, "fsSelection": 0x00C0, "macStyle": 0},
    "Regular": {"usWeightClass": 400, "panoseWeight": 5, "fsSelection": 0x00C0, "macStyle": 0},
    "Bold": {"usWeightClass": 700, "panoseWeight": 8, "fsSelection": 0x00A0, "macStyle": 1},
}

ASCENDER = 900
DESCENDER = -440
LINE_GAP = 0


def set_names(font: TTFont, style: str):
    name = font["name"]
    family = "Sig"
    ps_name = f"Sig-{style}"
    full_name = family if style == "Regular" else f"{family} {style}"
    rib_family = family if style in ("Regular", "Bold") else f"{family} {style}"
    rib_sub = style if style in ("Regular", "Bold") else "Regular"
    version = "Version 1.000"
    unique_id = f"1.000;SIG ;{ps_name}"
    copyright_str = "Copyright 2026 Dev Chauhan. Licensed under the SIL Open Font License 1.1."
    desc = "Original monoline connected signature-style cursive script font with automatic contextual joins."
    lic = (
        "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
        "This license is available with a FAQ at: https://openfontlicense.org"
    )
    lic_url = "https://openfontlicense.org"

    vendor_url = "https://sig.devc.in"
    designer_url = "https://github.com/dqev/sig"

    records = {
        0: copyright_str,
        1: rib_family,
        2: rib_sub,
        3: unique_id,
        4: full_name,
        5: version,
        6: ps_name,
        8: "Dev Chauhan",
        9: "Dev Chauhan",
        10: desc,
        11: vendor_url,
        12: designer_url,
        13: lic,
        14: lic_url,
        16: family,
        17: style,
    }
    # Rebuild clean standard Windows BMP Unicode + English (0x0409) records
    name.names = []
    for name_id, text in records.items():
        name.setName(text, name_id, platformID=3, platEncID=1, langID=0x0409)
    return family, full_name, ps_name


def set_cff_names(font: TTFont, style: str, family: str, full_name: str, ps_name: str):
    """Keep CFF top dict, FontName, Private alignment zones, and Underline metrics in sync."""
    if "CFF " not in font:
        return
    cff = font["CFF "].cff
    cff.fontNames = [ps_name]
    top = cff.topDictIndex[0]
    top.FamilyName = family
    top.FullName = full_name
    top.Weight = style
    top.Notice = "Copyright 2026 Dev Chauhan. Licensed under the SIL Open Font License 1.1."
    top.UnderlinePosition = -120
    top.UnderlineThickness = 50
    # Valid PostScript alignment zones (max zone height = 40; 40 * 0.02 = 0.80 < 1.0)
    priv = top.Private
    priv.BlueValues = [-35, 0, 300, 339, 720, 760]
    priv.OtherBlues = [-373, -340]
    priv.BlueScale = 0.02
    priv.BlueFuzz = 1
    priv.StdHW = 70
    priv.StdVW = 70


def remove_pinhole_contours(font: TTFont, max_area: float = 250.0):
    """Drop tiny inner void pinholes left inside tight monoline crossings."""
    from fontTools.pens.areaPen import AreaPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    def split_contours(rec_ops):
        contours = []
        cur = []
        for op, args in rec_ops:
            cur.append((op, args))
            if op in ("closePath", "endPath"):
                contours.append(cur)
                cur = []
        if cur:
            contours.append(cur)
        return contours

    def replay(pen, contour):
        for op, args in contour:
            getattr(pen, op)(*args)

    def contour_area(contour):
        ap = AreaPen()
        replay(ap, contour)
        return ap.value

    def is_pinhole(area, is_cff):
        # Outer contours: CFF is CCW (+), TTF is CW (-). Inner holes have opposite sign.
        if is_cff:
            return area < 0 and abs(area) < max_area
        return area > 0 and abs(area) < max_area

    if "glyf" in font:
        glyf = font["glyf"]
        glyphset = font.getGlyphSet()
        for gn in font.getGlyphOrder():
            gl = glyf[gn]
            if gl.isComposite() or gl.numberOfContours <= 1:
                continue
            rp = RecordingPen()
            glyphset[gn].draw(rp)
            contours = split_contours(rp.value)
            kept = [c for c in contours if not is_pinhole(contour_area(c), is_cff=False)]
            if len(kept) < len(contours):
                tp = TTGlyphPen(glyphset)
                for c in kept:
                    replay(tp, c)
                glyf[gn] = tp.glyph()
    elif "CFF " in font:
        top = font["CFF "].cff.topDictIndex[0]
        cs = top.CharStrings
        hmtx = font["hmtx"]
        glyphset = font.getGlyphSet()
        for gn in font.getGlyphOrder():
            if gn == ".notdef":
                continue
            rp = RecordingPen()
            glyphset[gn].draw(rp)
            contours = split_contours(rp.value)
            if len(contours) <= 1:
                continue
            kept = [c for c in contours if not is_pinhole(contour_area(c), is_cff=True)]
            if len(kept) < len(contours):
                adv = hmtx[gn][0]
                t2p = T2CharStringPen(adv, glyphset)
                for c in kept:
                    replay(t2p, c)
                new_cs = t2p.getCharString(private=top.Private, globalSubrs=font["CFF "].cff.GlobalSubrs)
                cs[gn] = new_cs


def sync_otf_glyph_names(otf: TTFont, ttf_path: Path):
    """Restore exact custom glyph names (e.g. a.init, D.conn, f_f) in FontForge-generated OTFs
    using the matching TTF's post v2.0 glyph order (identical minus .null/nonmarkingreturn)."""
    if "CFF " not in otf:
        return
    ttf = TTFont(str(ttf_path))
    target_names = [g for g in ttf.getGlyphOrder() if g not in (".null", "nonmarkingreturn")]
    old_names = otf.getGlyphOrder()
    if len(target_names) != len(old_names):
        raise ValueError(f"Glyph count mismatch: OTF={len(old_names)} vs TTF(filtered)={len(target_names)}")
    if target_names == old_names:
        return
    rename_map = dict(zip(old_names, target_names))
    otf.setGlyphOrder(target_names)

    # Rebuild hmtx metrics map
    hmtx = otf["hmtx"]
    hmtx.metrics = {rename_map[k]: v for k, v in hmtx.metrics.items()}

    # Update cmap tables
    for table in otf["cmap"].tables:
        if table.isUnicode() or table.format in (0, 4, 6, 12, 13):
            table.cmap = {cp: rename_map.get(gn, gn) for cp, gn in table.cmap.items()}

    # Update CFF charset & CharStrings dict
    cff_font = otf["CFF "].cff.topDictIndex[0]
    cff_font.charset = target_names
    cs = cff_font.CharStrings
    cs.charStrings = {rename_map[k]: v for k, v in cs.charStrings.items()}


def finalize_one(src_path: Path, out_path: Path, style: str, fea_path: Path, export_woff2: bool = False, ref_ttf: Path | None = None):
    font = TTFont(str(src_path))
    if ref_ttf is not None:
        sync_otf_glyph_names(font, ref_ttf)
    meta = WEIGHT_META[style]

    # 0. Guarantee exact unitsPerEm=1000 and exact advance widths from extended_glyphs.json
    assert font["head"].unitsPerEm == 1000, f"Unexpected UPM: {font['head'].unitsPerEm}"
    ext_data = json.loads(Path("sources/extended_glyphs.json").read_text(encoding="utf-8"))
    ext_glyphs = ext_data["glyphs"]
    hmtx = font["hmtx"]
    for gname, (adv, _) in ext_glyphs.items():
        if gname in hmtx.metrics:
            _, lsb = hmtx.metrics[gname]
            hmtx.metrics[gname] = (int(round(adv)), lsb)
    if ".notdef" in hmtx.metrics:
        _, nd_lsb = hmtx.metrics[".notdef"]
        hmtx.metrics[".notdef"] = (500, nd_lsb)
    # Remove tiny inner pinhole voids inside tight crossings before bounds/export
    remove_pinhole_contours(font, max_area=250.0)

    # 1. Exact vertical metrics — zero clipping across all glyphs & apps
    font["hhea"].ascent = ASCENDER
    font["hhea"].descent = DESCENDER
    font["hhea"].lineGap = LINE_GAP

    os2 = font["OS/2"]
    os2.version = 4
    os2.usWeightClass = meta["usWeightClass"]
    os2.usWidthClass = 5
    os2.sTypoAscender = ASCENDER
    os2.sTypoDescender = DESCENDER
    os2.sTypoLineGap = LINE_GAP
    # Compute actual bbox safety margin for winAscent / winDescent
    head = font["head"]
    actual_ymax = max(head.yMax, ASCENDER)
    actual_ymin = min(head.yMin, DESCENDER)
    os2.usWinAscent = actual_ymax
    os2.usWinDescent = abs(actual_ymin)
    os2.sxHeight = 300
    os2.sCapHeight = 720
    # USE_TYPO_METRICS (bit 7 = 0x80) + REGULAR (0x40) or BOLD (0x20)
    os2.fsSelection = meta["fsSelection"]
    os2.fsType = 0  # Installable embedding (OFL 1.1)
    os2.achVendID = "SIG "
    # Panose: Script -> Handwritten -> Monoline
    os2.panose.bFamilyType = 3
    os2.panose.bSerifStyle = 0
    os2.panose.bWeight = meta["panoseWeight"]
    os2.panose.bProportion = 0
    os2.panose.bContrast = 2
    os2.panose.bStrokeVariation = 1
    os2.panose.bArmStyle = 0
    os2.panose.bLetterForm = 9
    os2.panose.bMidline = 0
    os2.panose.bXHeight = 3

    head.macStyle = meta["macStyle"]
    head.fontRevision = 1.0

    # Ensure post format 2.0 (keeps glyph names for TTF debugging & tools)
    if "glyf" in font:
        font["post"].formatType = 2.0
    font["post"].italicAngle = 0.0
    font["post"].underlinePosition = -120
    font["post"].underlineThickness = 50

    # 2. Family/style names & OFL metadata (including CFF top dict / FontName)
    family, full_name, ps_name = set_names(font, style)
    set_cff_names(font, style, family, full_name, ps_name)

    # 3. Compile OpenType features (init, fina, liga, calt, kern, ss01, salt)
    addOpenTypeFeatures(font, str(fea_path))

    # 3b. Bake lean production font: keep only default calt + liga + kern features,
    # drop dormant stylistic alternates (.ss01, .salt) and unreachable disconnected .conn
    # caps, drop unused debug glyph names (post v3.0 on TTF), and retain all Unicode & metadata.
    from fontTools.subset import Options, Subsetter

    drop_glyphs = {
        n
        for n in font.getGlyphOrder()
        if n.endswith((".ss01", ".salt"))
        or n in ("D.conn", "F.conn", "I.conn", "P.conn", "T.conn")
    }
    keep_glyphs = [n for n in font.getGlyphOrder() if n not in drop_glyphs]
    opts = Options()
    opts.layout_features = ["calt", "liga", "kern"]
    opts.name_IDs = ["*"]
    opts.name_legacy = True
    opts.name_languages = ["*"]
    opts.notdef_glyph = True
    opts.notdef_outline = True
    opts.glyph_names = False
    opts.hinting = False
    opts.desubroutinize = False
    opts.drop_tables = ["FFTM", "DSIG"]
    subsetter = Subsetter(options=opts)
    subsetter.populate(glyphs=keep_glyphs)
    subsetter.subset(font)

    # 4. Ensure TrueType smart dropout prep program + optimal ClearType/DirectWrite gasp
    if "glyf" in font:
        font["post"].formatType = 3.0
        prep = newTable("prep")
        prep.program = ttProgram.Program()
        prep.program.fromBytecode([0xB8, 0x01, 0xFF, 0x85, 0xB0, 0x04, 0x8D])
        font["prep"] = prep
        gasp = newTable("gasp")
        gasp.gaspRange = {65535: 0x000F}
        font["gasp"] = gasp

    # Re-apply exact CFF metadata after subsetting (keep BlueValues/FontName intact)
    set_cff_names(font, style, family, full_name, ps_name)

    # 5. Drop empty/useless tables if present
    for tbl in ("FFTM", "DSIG"):
        if tbl in font:
            del font[tbl]

    # 6. Update average char width
    hmtx = font["hmtx"]
    widths = [w for g, (w, _) in hmtx.metrics.items() if w > 0 and g != ".notdef"]
    if widths:
        os2 = font["OS/2"]
        os2.xAvgCharWidth = int(round(sum(widths) / len(widths)))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    font.save(str(out_path))
    print(f"Saved {out_path} ({out_path.stat().st_size:,} bytes, {len(font.getGlyphOrder())} glyphs, winAsc={os2.usWinAscent}, winDesc={os2.usWinDescent})")

    if export_woff2:
        w2_path = out_path.with_suffix(".woff2")
        font.flavor = "woff2"
        font.save(str(w2_path))
        print(f"Saved {w2_path} ({w2_path.stat().st_size:,} bytes)")


def main():
    raw_otf = Path(sys.argv[1])
    raw_ttf = Path(sys.argv[2])
    style = sys.argv[3]
    fea_path = Path("sources/features.fea")

    out_otf = Path(f"fonts/Sig-{style}.otf")
    out_ttf = Path(f"fonts/Sig-{style}.ttf")

    finalize_one(raw_otf, out_otf, style, fea_path, export_woff2=False, ref_ttf=raw_ttf)
    finalize_one(raw_ttf, out_ttf, style, fea_path, export_woff2=True, ref_ttf=None)


if __name__ == "__main__":
    main()
