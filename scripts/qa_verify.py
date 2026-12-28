#!/usr/bin/env python3
"""Production QA for Sig Regular: metadata, tables, coverage, outlines, shaping, kerning & proofs."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "specimen"
OUT_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED_EXTRA = "‘’“”‚„–—…•·\u00a0"
SHAPE_CASES = {
    "a": ["a.init_fina"],
    "b": ["b.init_fina"],
    "To": ["T", "o.init_fina"],
    "Ta": ["T", "a.init_fina"],
    "Tb": ["T", "b.init_fina"],
    "It": ["I", "t.init_fina"],
    "see": ["s.init", "e", "e.dbl_fina"],
    "off": ["o.out_init", "f_f.high_fina"],
    "off.": ["o.out_init", "f_f.high_fina", "period"],
    "Th": ["T", "h.init_fina"],
    "The": ["T", "h.init", "e.fina"],
    "The off.": ["T", "h.init", "e.fina", "space", "o.out_init", "f_f.high_fina", "period"],
    "llama": ["l.init", "l.dbl", "a", "m", "a.fina"],
    "coffee": ["c.init", "o.out", "f_f.high", "e", "e.dbl_fina"],
    "Coffee": ["C.conn", "o.out", "f_f.high", "e", "e.dbl_fina"],
    "success": ["s.init", "u", "c", "c.dbl", "e", "s", "s.dbl_fina"],
    "bobby": ["b.out_init", "o.mid", "b.mid", "b.mid", "y.high_fina"],
    "voodoo": ["v.out_init", "o.mid", "o.mid", "d.high", "o.out", "o.high_fina"],
    "brown": ["b.out_init", "r.high", "o.out", "w.mid", "n.high_fina"],
    "over": ["o.out_init", "v.mid", "e.high", "r.fina"],
    "Ch": ["C.conn", "h.fina"],
    "Cha": ["C.conn", "h", "a.fina"],
    "Cbo": ["C.conn", "b.out", "o.high_fina"],
    "Cff": ["C.conn", "f_f.fina"],
    "(a)": ["parenleft", "a.init_fina", "parenright"],
    "a!": ["a.init_fina", "exclam"],
    "ff": ["f_f.init_fina"],
    "tt": ["t_t.init_fina"],
    "eyyy": ["e.init", "y", "y", "y.fina"],
    "yoyo": ["y.init", "o.out", "y.high", "o.fina"],
}
UPPER = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
DISCONNECTED_CAPS = ("D", "F", "I", "P", "T")
LOWER = [chr(c) for c in range(ord("a"), ord("z") + 1)]
KERN_CASES = {"AV": -48, "AW": -40, "AY": -52, "LT": -42, "LV": -82, "TA": -130}
CALT_OFF_KERN_CASES = {"To": -130, "De": -35, "Fa": -105, "Pa": -85}


def run_hb_shape(font_path: Path, text: str, features: str = "") -> str:
    cmd = ["hb-shape", str(font_path), f"--text={text}"]
    if features:
        cmd.append(f"--features={features}")
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def parse_hb_shape(output: str) -> list[tuple[str, int]]:
    return [(name, int(adv)) for name, adv in re.findall(r"([^\s\[\]|=]+)=\d+\+(-?\d+)", output)]


def run_hb_view(font_path: Path, text: str, out_png: Path, font_size: int = 96, margin: int = 24, features: str = "", fg: str = "18181b", bg: str = "faf9f6"):
    cmd = [
        "hb-view",
        str(font_path),
        f"--font-size={font_size}",
        f"--margin={margin}",
        f"--foreground=#{fg}",
        f"--background=#{bg}",
        f"--output-file={out_png}",
    ]
    if features:
        cmd.append(f"--features={features}")
    cmd.append(text)
    subprocess.run(cmd, check=True)


def check_font_tables(font_path: Path, ext_glyphs: dict):
    f = TTFont(str(font_path))
    head = f["head"]
    os2 = f["OS/2"]
    hhea = f["hhea"]
    name = f["name"]
    cmap = f.getBestCmap()
    glyphs = set(f.getGlyphOrder())

    assert head.unitsPerEm == 1000, f"{font_path.name}: UPM {head.unitsPerEm}"
    assert (hhea.ascent, hhea.descent, hhea.lineGap) == (900, -440, 0), f"{font_path.name}: hhea metrics"
    assert (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap) == (900, -440, 0), f"{font_path.name}: typo metrics"
    assert os2.usWinAscent >= head.yMax and -os2.usWinDescent <= head.yMin, f"{font_path.name}: win metrics clip outline"
    assert (os2.sxHeight, os2.sCapHeight, os2.usWeightClass) == (300, 720, 400), f"{font_path.name}: xHeight/capHeight/weight"
    assert os2.fsSelection == 0x00C0, f"{font_path.name}: fsSelection 0x{os2.fsSelection:04x}"
    assert os2.fsType == 0, f"{font_path.name}: fsType {os2.fsType}"

    expected_names = {1: "Sig", 2: "Regular", 3: "1.000;SIG ;Sig-Regular", 4: "Sig", 5: "Version 1.000", 6: "Sig-Regular", 16: "Sig", 17: "Regular"}
    for name_id, expected in expected_names.items():
        actual = name.getDebugName(name_id)
        assert actual == expected, f"{font_path.name}: nameID {name_id} = {actual!r}, expected {expected!r}"
    assert os2.achVendID == "SIG ", f"{font_path.name}: vendor {os2.achVendID!r}"
    assert "OFL" in (name.getDebugName(0) or "") or "Open Font License" in (name.getDebugName(0) or ""), f"{font_path.name}: copyright/license name"

    if "CFF " in f:
        cff = f["CFF "].cff
        top = cff.topDictIndex[0]
        assert cff.fontNames == ["Sig-Regular"], f"{font_path.name}: CFF fontNames {cff.fontNames}"
        assert top.FamilyName == "Sig" and top.FullName == "Sig" and top.Weight == "Regular", f"{font_path.name}: CFF top dict names"
        assert "Open Font License" in (top.Notice or ""), f"{font_path.name}: CFF Notice"
        assert list(top.charset) == f.getGlyphOrder(), f"{font_path.name}: CFF charset != glyph order"

    required_chars = "".join(chr(c) for c in range(0x20, 0x7F)) + REQUIRED_EXTRA
    missing = [f"U+{ord(ch):04X}" for ch in required_chars if ord(ch) not in cmap]
    assert not missing, f"{font_path.name}: missing Unicode {missing}"
    assert cmap.get(0xFB00) == "f_f", f"{font_path.name}: fb00 f_f ligature missing"
    assert len(cmap) == 108, f"{font_path.name}: cmap count {len(cmap)}"
    for gname, (adv, _) in ext_glyphs.items():
        assert gname in f["hmtx"].metrics, f"{font_path.name}: missing generated glyph {gname}"
        assert f["hmtx"][gname][0] == int(round(adv)), f"{font_path.name}: advance mismatch for {gname}"

    gsub_feats = {fr.FeatureTag for fr in f["GSUB"].table.FeatureList.FeatureRecord} if "GSUB" in f else set()
    gpos_feats = {fr.FeatureTag for fr in f["GPOS"].table.FeatureList.FeatureRecord} if "GPOS" in f else set()
    assert {"calt", "fina", "init", "liga", "ss01", "salt"} <= gsub_feats, f"{font_path.name}: GSUB features {sorted(gsub_feats)}"
    assert "kern" in gpos_feats, f"{font_path.name}: GPOS kern missing"

    allowed_empty = {"space", "nbspace", ".null", "nonmarkingreturn"}
    glyphset = f.getGlyphSet()
    empty = []
    for gname in f.getGlyphOrder():
        if gname in allowed_empty or gname == ".notdef":
            continue
        pen = BoundsPen(glyphset)
        glyphset[gname].draw(pen)
        if pen.bounds is None:
            empty.append(gname)
    assert not empty, f"{font_path.name}: empty outlines {empty}"

    is_cff = "CFF " in f
    expected_count = len(ext_glyphs) + (1 if is_cff else 3)
    assert len(glyphs) == expected_count, f"{font_path.name}: glyph count {len(glyphs)}, expected {expected_count}"

    print(f"\n[{font_path.name}]")
    print(f"  glyphs={len(glyphs)}, cmap={len(cmap)}, outlines_checked={len(glyphs) - len(allowed_empty) - 1}")
    print(f"  bbox=({head.xMin},{head.yMin})..({head.xMax},{head.yMax}); win=({os2.usWinAscent},-{os2.usWinDescent})")
    print(f"  metrics hhea=({hhea.ascent},{hhea.descent},{hhea.lineGap}) typo=({os2.sTypoAscender},{os2.sTypoDescender},{os2.sTypoLineGap})")
    print(f"  names={name.getDebugName(1)!r}/{name.getDebugName(6)!r}, vendor={os2.achVendID!r}, weightClass={os2.usWeightClass}, xHeight={os2.sxHeight}, capHeight={os2.sCapHeight}, fsSelection=0x{os2.fsSelection:04x}")
    print(f"  GSUB={sorted(gsub_feats)} GPOS={sorted(gpos_feats)}")


def check_shaping(ttf: Path, otf: Path, ext_glyphs: dict):
    from generate_glyph_set import parse_svg_path

    print("\n=== HARFBUZZ SHAPING REGRESSION CHECKS ===")
    for cap in UPPER:
        adv, path = ext_glyphs[f"{cap}.conn"]
        sps = parse_svg_path(path)
        endpoints = []
        for sp in sps:
            last = sp[-1]
            endpoints.append(last[3] if last[0] == "C" else last[1])
        assert any(abs(x - adv) < 0.6 and abs(y + 140.0) < 0.6 for x, y in endpoints), (
            f"{cap}.conn does not end at its advance on the baseline join: {endpoints[-2:]}"
        )

    for text, expected in SHAPE_CASES.items():
        out = run_hb_shape(ttf, text)
        actual = [name for name, _ in parse_hb_shape(out)]
        assert actual == expected, f"shaping {text!r}: got {actual}, expected {expected} ({out})"
        print(f"  {text!r:12s} -> {out}")

    for cap in UPPER:
        for low in LOWER:
            text = cap + low
            out = run_hb_shape(ttf, text)
            actual = [name for name, _ in parse_hb_shape(out)]
            if cap in DISCONNECTED_CAPS:
                exp = [cap, f"{low}.init_fina"]
            else:
                exp = [f"{cap}.conn", f"{low}.fina"]
            assert actual == exp, (
                f"capital join {text!r}: got {actual}, expected {exp} ({out})"
            )
    print(f"  all {len(UPPER) * len(LOWER)} capital+lowercase joins verified (21 connected + 5 disconnected)")

    for text in SHAPE_CASES:
        ttf_tokens = parse_hb_shape(run_hb_shape(ttf, text))
        otf_tokens = parse_hb_shape(run_hb_shape(otf, text))
        assert ttf_tokens == otf_tokens, f"OTF/TTF shaping mismatch for {text!r}: {otf_tokens} vs {ttf_tokens}"

    for text, expected_delta in KERN_CASES.items():
        kerned = parse_hb_shape(run_hb_shape(ttf, text))[0][1]
        unkerned = parse_hb_shape(run_hb_shape(ttf, text, features="-kern"))[0][1]
        assert kerned - unkerned == expected_delta, f"kern {text!r}: delta {kerned - unkerned}, expected {expected_delta}"
        print(f"  kern {text!r}: {unkerned} -> {kerned} ({expected_delta:+d})")

    for text, expected_delta in CALT_OFF_KERN_CASES.items():
        kerned = parse_hb_shape(run_hb_shape(ttf, text, features="-calt"))[0][1]
        unkerned = parse_hb_shape(run_hb_shape(ttf, text, features="-calt,-kern"))[0][1]
        assert kerned - unkerned == expected_delta, (
            f"-calt kern {text!r}: delta {kerned - unkerned}, expected {expected_delta}"
        )
        print(f"  -calt kern {text!r}: {unkerned} -> {kerned} ({expected_delta:+d})")


def make_waterfall(font_path: Path, out_path: Path):
    sizes = [16, 24, 48, 96, 200]
    sample = "Dev Chauhan — The quick brown fox jumps over the lazy dog"
    strips = []
    for sz in sizes:
        txt = sample if sz <= 96 else "Dev Chauhan"
        tmp = OUT_DIR / f"_wf_{sz}.png"
        run_hb_view(font_path, txt, tmp, font_size=sz, margin=16)
        im = Image.open(tmp).convert("RGB")
        tmp.unlink(missing_ok=True)
        label_h = 26
        canvas = Image.new("RGB", (max(im.width, 1200), im.height + label_h), (250, 249, 246))
        draw = ImageDraw.Draw(canvas)
        draw.text((16, 6), f"{sz} px — {font_path.name} (calt + liga + kern ON)", fill=(110, 110, 110))
        canvas.paste(im, (0, label_h))
        strips.append(canvas)

    w = max(s.width for s in strips)
    h = sum(s.height + 12 for s in strips) + 24
    out = Image.new("RGB", (w, h), (250, 249, 246))
    y = 12
    for s in strips:
        out.paste(s, (0, y))
        y += s.height + 12
    out.save(out_path)
    print(f"Wrote {out_path.relative_to(ROOT)} ({out.size[0]}x{out.size[1]})")


def make_comparison_sheet(items: list[tuple[str, Path, str, int, str]], out_path: Path):
    strips = []
    for idx, (label, fpath, text, sz, feats) in enumerate(items):
        tmp = OUT_DIR / f"_cmp_{idx}.png"
        run_hb_view(fpath, text, tmp, font_size=sz, margin=18, features=feats)
        im = Image.open(tmp).convert("RGB")
        tmp.unlink(missing_ok=True)
        canvas = Image.new("RGB", (max(im.width, 1300), im.height + 30), (250, 249, 246))
        draw = ImageDraw.Draw(canvas)
        draw.text((18, 8), label, fill=(95, 95, 95))
        canvas.paste(im, (0, 30))
        strips.append(canvas)
    w = max(s.width for s in strips)
    h = sum(s.height + 10 for s in strips) + 20
    out = Image.new("RGB", (w, h), (250, 249, 246))
    y = 10
    for s in strips:
        out.paste(s, (0, y))
        y += s.height + 10
    out.save(out_path)
    print(f"Wrote {out_path.relative_to(ROOT)} ({out.size[0]}x{out.size[1]})")


def make_glyph_grid(font_path: Path, out_path: Path):
    rows = [
        "a b c d e f g h i j k l m",
        "n o p q r s t u v w x y z",
        "A B C D E F G H I J K L M",
        "N O P Q R S T U V W X Y Z",
        "0 1 2 3 4 5 6 7 8 9",
        "! \" # $ % & ' ( ) * + , - . /",
        ": ; < = > ? @ [ \\ ] ^ _ `",
        "{ | } ~ ‘ ’ “ ” ‚ „ • · … – — ﬀ",
    ]
    strips = []
    for i, row in enumerate(rows):
        tmp = OUT_DIR / f"_gr_{i}.png"
        run_hb_view(font_path, row, tmp, font_size=64, margin=20, features="-calt,-liga")
        im = Image.open(tmp).convert("RGB")
        tmp.unlink(missing_ok=True)
        strips.append(im)
    w = max(s.width for s in strips)
    h = sum(s.height + 8 for s in strips) + 24
    out = Image.new("RGB", (w, h), (250, 249, 246))
    y = 12
    for s in strips:
        out.paste(s, (0, y))
        y += s.height + 8
    out.save(out_path)
    print(f"Wrote {out_path.relative_to(ROOT)} ({out.size[0]}x{out.size[1]})")


def main():
    reg_ttf = ROOT / "fonts/Sig-Regular.ttf"
    reg_otf = ROOT / "fonts/Sig-Regular.otf"
    reg_w2 = ROOT / "fonts/Sig-Regular.woff2"

    ext_data = json.loads((ROOT / "sources/extended_glyphs.json").read_text(encoding="utf-8"))
    ext_glyphs = ext_data["glyphs"]
    assert len(ext_glyphs) == 359, f"unexpected generated glyph count {len(ext_glyphs)}"

    for p in (reg_otf, reg_ttf, reg_w2):
        check_font_tables(p, ext_glyphs)

    check_shaping(reg_ttf, reg_otf, ext_glyphs)

    make_glyph_grid(reg_ttf, OUT_DIR / "qa_regular_glyphs.png")
    make_waterfall(reg_ttf, OUT_DIR / "qa_waterfall.png")
    make_comparison_sheet([
        ("Default ON (calt + liga + kern): live auto-cursive", reg_ttf, "Dev Chauhan  bobby voodoo  off effort  The letter", 86, ""),
        ("Features OFF (-calt -liga -kern): raw base glyphs", reg_ttf, "Dev Chauhan  bobby voodoo  off effort  The letter", 86, "-calt,-liga,-kern"),
        ("Stylistic Set 01 (ss01): simple clean capitals", reg_ttf, "Dev Chauhan  HAMBURGEFONSTIV  The quick brown fox", 80, "+ss01"),
        ("Stylistic Alternates (salt): swash capitals", reg_ttf, "Dev Chauhan  Signature Script  The quick brown fox", 80, "+salt"),
        ("Connected capitals: Ch De Th To Ta Yo Va Wa", reg_ttf, "Ch De Th To Ta Yo Va Wa", 96, ""),
        ("Ligatures & capital joins: The off effort letter", reg_ttf, "The off effort letter", 96, ""),
    ], OUT_DIR / "qa_features.png")
    make_comparison_sheet([
        ("Edge cases: single letters, ligatures, doubled letters, connected capitals", reg_ttf, "a b To Tb It see off Th The llama coffee success Ch De Cha Cbo Cff (a) a!", 74, ""),
        ("Missing ASCII symbols added in this release", reg_ttf, "# $ % * < > [ \\ ] ^ _ ` { | } ~", 88, ""),
        ("Typography extras: low quotes, bullet, middle dot, dashes, ellipsis", reg_ttf, "‚ „ • · … – — ‘ ’ “ ”", 88, ""),
    ], OUT_DIR / "qa_edges.png")

    print("\nAll QA checks passed.")


if __name__ == "__main__":
    main()
