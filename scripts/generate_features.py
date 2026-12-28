#!/usr/bin/env python3
"""Generate sources/features.fea for Sig.

Includes:
  - init: explicit word-initial lowercase forms
  - fina: explicit word-final lowercase forms
  - liga: flowing connected ligatures (f_f, t_t)
  - calt: ALWAYS-ON auto-cursive engine (capital exit connectors, word-start
          lead-in, high-waist joins after b/o/v/w including chains like
          bobby/voodoo/brown/over, organic doubled-letter variation, and
          word-end finishing flick)
  - kern: Capital + lowercase kerning (To Ta Ch De Yo Va Wa + ~130 natural pairs)
  - ss01: Simple clean capitals
  - salt: Expressive swash capitals
"""

from __future__ import annotations

from pathlib import Path


LOWER = [chr(c) for c in range(ord("a"), ord("z") + 1)]
UPPER = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
# Only D, F, I, P, T stay disconnected (D belly stub, F/I/T stem crossings, P->R).
# All other 21 capitals connect with zero-inflection single-arc strokes (including S, N, O, V, W).
DISCONNECTED_CAPS = ("D", "F", "I", "P", "T")
CONNECT_CAPS = [c for c in UPPER if c not in DISCONNECTED_CAPS]
HIGH_EXIT = ["b", "o", "v", "w"]
DOUBLED_STD = ["c", "d", "e", "g", "l", "m", "n", "p", "r", "s"]  # b/o via high-waist; f/t via liga
LIGATURES = ["f_f", "t_t"]
JOINING_LIGATURES = ["f_f", "t_t"]


def build_kern_pairs() -> list[tuple[str, str, int]]:
    pairs: list[tuple[str, str, int]] = []

    def add(caps: str, lowers: str, val: int):
        for c in caps:
            for l in lowers:
                pairs.append((c, l, val))

    # Overhang / disconnected capitals: T, F, P, V, W, Y
    add("T", "oacegs", -115)
    add("T", "rnuvwmyz", -85)
    add("T", "idbkl", -45)
    add("F", "oacegs", -95)
    add("F", "rnuwm", -70)
    add("F", "i", -30)
    add("P", "oacegs", -75)
    add("P", "rnuwm", -50)
    add("P", "iy", -25)
    add("V", "oacegs", -70)
    add("V", "rnuwm", -50)
    add("V", "iy", -24)
    add("W", "oacegs", -60)
    add("W", "rnuwm", -44)
    add("W", "iy", -20)
    add("N", "oacegs", -36)
    add("N", "rnuwm", -22)
    add("O", "oacegs", -30)
    add("O", "rnuwm", -20)
    add("I", "oacegs", -22)
    add("I", "rnuwm", -15)
    add("S", "oacegs", -24)
    add("S", "iyrnuwm", -16)
    add("Y", "oacegs", -65)
    add("Y", "rnuwm", -45)
    add("Y", "i", -20)

    # Refined lowercase pairs (tuned so -calt and disconnected F/P/T never collide)
    explicit = [
        ("T", "o", -130),
        ("T", "a", -125),
        ("T", "e", -115),
        ("T", "h", -35),
        ("T", "j", -25),
        ("F", "o", -110),
        ("F", "a", -105),
        ("F", "e", -95),
        ("F", "h", -20),
        ("P", "o", -90),
        ("P", "a", -85),
        ("P", "e", -75),
        ("D", "e", -35),
        ("D", "o", -32),
        ("D", "a", -32),
        ("D", "i", -20),
        ("D", "u", -25),
        ("D", "h", -15),
        ("Y", "o", -78),
        ("V", "a", -75),
        ("V", "o", -72),
        ("V", "e", -68),
        ("W", "a", -65),
        ("W", "o", -62),
        ("W", "e", -58),
        ("B", "e", -16),
        ("B", "o", -18),
        ("B", "a", -16),
        ("A", "v", -28),
        ("A", "w", -24),
        ("A", "y", -24),
        ("K", "o", -10),
        ("K", "e", -10),
        ("K", "i", -8),
        ("L", "o", -12),
        ("L", "e", -10),
        ("L", "y", -12),
        ("O", "n", -20),
        ("O", "v", -22),
        ("O", "r", -20),
        ("S", "e", -18),
        ("S", "o", -20),
        ("S", "a", -18),
        # Existing + comprehensive missing UC+UC kerning pairs
        ("A", "T", -65),
        ("A", "V", -48),
        ("A", "W", -40),
        ("A", "Y", -52),
        ("D", "A", -45),
        ("E", "A", -75),
        ("E", "Z", -75),
        ("F", "A", -135),
        ("F", "E", -60),
        ("F", "F", -50),
        ("F", "J", -60),
        ("F", "O", -70),
        ("G", "A", -50),
        ("G", "Y", -55),
        ("J", "A", -75),
        ("K", "A", -35),
        ("K", "O", -18),
        ("L", "A", -60),
        ("L", "I", -28),
        ("L", "J", -95),
        ("L", "L", -28),
        ("L", "T", -42),
        ("L", "V", -82),
        ("L", "W", -78),
        ("L", "Y", -88),
        ("L", "Z", -70),
        ("O", "A", -42),
        ("P", "A", -120),
        ("P", "J", -45),
        ("P", "O", -52),
        ("P", "T", -45),
        ("P", "Z", -45),
        ("R", "A", -35),
        ("S", "A", -65),
        ("T", "A", -130),
        ("T", "F", -50),
        ("T", "J", -60),
        ("T", "O", -80),
        ("T", "T", -50),
        ("T", "V", -42),
        ("T", "W", -42),
        ("T", "Y", -42),
        ("T", "Z", -60),
        ("V", "A", -82),
        ("V", "O", -48),
        ("W", "A", -52),
        ("W", "O", -32),
        ("Y", "A", -52),
        ("Y", "O", -42),
        ("Y", "V", -28),
        ("Y", "W", -28),
    ]
    seen = {}
    for c, l, v in pairs:
        seen[(c, l)] = v
    for c, l, v in explicit:
        seen[(c, l)] = v
    # Add ligature kerns for overhang caps (T, F, P, V, W, Y)
    for c, v in [("T", -55), ("F", -40), ("P", -25), ("V", -25), ("W", -22), ("Y", -25)]:
        for lig in LIGATURES:
            seen[(c, lig)] = v
    return [(c, l, v) for (c, l), v in sorted(seen.items())]


def build_punct_kerns() -> list[tuple[str, str, int]]:
    out = []
    for cap, v in [("T", -120), ("F", -110), ("P", -125), ("V", -90), ("W", -70), ("Y", -55)]:
        out.append((cap, "period", v))
        out.append((cap, "comma", v))
    out.append(("period", "quotesingle", -35))
    out.append(("period", "quotedbl", -35))
    out.append(("period", "quoteright", -30))
    out.append(("period", "quotedblright", -30))
    return out


def main():
    lc_std = " ".join(LOWER)
    lc_init = " ".join(f"{c}.init" for c in LOWER)
    lc_init_fina = " ".join(f"{c}.init_fina" for c in LOWER)
    lc_fina = " ".join(f"{c}.fina" for c in LOWER)
    lc_high = " ".join(f"{c}.high" for c in LOWER)
    lc_high_fina = " ".join(f"{c}.high_fina" for c in LOWER)
    lc_dbl = " ".join(f"{c}.dbl" for c in DOUBLED_STD)
    lc_dbl_fina = " ".join(f"{c}.dbl_fina" for c in DOUBLED_STD)
    liga_std = " ".join(LIGATURES)
    liga_init = " ".join(f"{name}.init" for name in LIGATURES)
    liga_init_fina = " ".join(f"{name}.init_fina" for name in LIGATURES)
    liga_fina = " ".join(f"{name}.fina" for name in LIGATURES)
    liga_high = " ".join(f"{name}.high" for name in LIGATURES)
    liga_high_fina = " ".join(f"{name}.high_fina" for name in LIGATURES)

    high_std = " ".join(HIGH_EXIT)
    high_init = " ".join(f"{c}.out_init" for c in HIGH_EXIT)
    high_out = " ".join(f"{c}.out" for c in HIGH_EXIT)
    high_mid = " ".join(f"{c}.mid" for c in HIGH_EXIT)

    uc_conn_src = " ".join(CONNECT_CAPS)
    uc_conn = " ".join(f"{c}.conn" for c in CONNECT_CAPS)

    # All following glyphs that trigger a high-waist exit on b/o/v/w
    joining_next = f"{lc_std} {lc_fina} {liga_std} {liga_fina}"
    # All forms that connect rightward (suppress init on the next letter)
    joins_right = (
        f"{lc_std} {lc_init} {high_out} {high_mid} {high_init} {lc_high} "
        f"{lc_dbl} {liga_std} {liga_init} {liga_high} {uc_conn}"
    )
    # All forms that connect leftward (suppress fina on the previous letter)
    joins_left = (
        f"{lc_std} {lc_fina} {lc_high} {lc_high_fina} {high_out} {high_mid} "
        f"{lc_dbl} {lc_dbl_fina} {liga_std} {liga_fina} {liga_high} {liga_high_fina}"
    )
    high_triggers = f"{high_out} {high_mid} {high_init}"

    uc_std = " ".join(UPPER)
    uc_ss01 = " ".join(f"{c}.ss01" for c in UPPER)
    uc_salt = " ".join(f"{c}.salt" for c in UPPER)

    kern_lines = []
    seen_kern = set()

    def add_kern(left, right, val):
        key = (left, right)
        if key not in seen_kern:
            seen_kern.add(key)
            kern_lines.append(f"  pos {left} {right} {val};")

    for c, l, v in build_kern_pairs():
        if l in LOWER:
            # Bare UC + lc (for -calt and disconnected F/P/T)
            add_kern(c, l, v)
            add_kern(c, f"{l}.init", v)
            add_kern(c, f"{l}.init_fina", v)
            if l in HIGH_EXIT and c in DISCONNECTED_CAPS:
                add_kern(c, f"{l}.out_init", v)
            # Mirror onto non-connecting stylistic capitals (.ss01 & .salt)
            add_kern(f"{c}.ss01", l, v)
            add_kern(f"{c}.ss01", f"{l}.init", v)
            add_kern(f"{c}.ss01", f"{l}.init_fina", v)
            add_kern(f"{c}.salt", l, v)
            add_kern(f"{c}.salt", f"{l}.init", v)
            add_kern(f"{c}.salt", f"{l}.init_fina", v)
        elif l in LIGATURES:
            add_kern(c, l, v)
            add_kern(c, f"{l}.init", v)
            add_kern(c, f"{l}.init_fina", v)
            add_kern(f"{c}.ss01", l, v)
            add_kern(f"{c}.salt", l, v)
        else:
            add_kern(c, l, v)

    for left, right, v in build_punct_kerns():
        add_kern(left, right, v)

    dbl_rules = "\n".join(
        f"    sub {c} {c}' by {c}.dbl;\n"
        f"    sub {c}.init {c}' by {c}.dbl;\n"
        f"    sub {c} {c}.fina' by {c}.dbl_fina;\n"
        f"    sub {c}.init {c}.fina' by {c}.dbl_fina;"
        for c in DOUBLED_STD
    )

    # GDEF definitions: base letters/digits/punct vs ligatures, plus caret midpoints
    base_list = (
        f"{uc_std} {uc_ss01} {uc_salt} {uc_conn} "
        f"{lc_std} {lc_init} {lc_init_fina} {lc_fina} {lc_high} {lc_high_fina} "
        f"{lc_dbl} {lc_dbl_fina} {high_out} {high_mid} {high_init}"
    )
    lig_all = f"{liga_std} {liga_init} {liga_init_fina} {liga_fina} {liga_high} {liga_high_fina}"
    lig_carets = "\n".join([
        "  LigatureCaretByPos f_f 325;",
        "  LigatureCaretByPos f_f.fina 351;",
        "  LigatureCaretByPos f_f.init 353;",
        "  LigatureCaretByPos f_f.init_fina 379;",
        "  LigatureCaretByPos f_f.high 325;",
        "  LigatureCaretByPos f_f.high_fina 351;",
        "  LigatureCaretByPos t_t 320;",
        "  LigatureCaretByPos t_t.fina 346;",
        "  LigatureCaretByPos t_t.init 348;",
        "  LigatureCaretByPos t_t.init_fina 374;",
        "  LigatureCaretByPos t_t.high 320;",
        "  LigatureCaretByPos t_t.high_fina 346;",
    ])

    fea = f"""languagesystem DFLT dflt;
languagesystem latn dflt;

@lc_std = [{lc_std}];
@lc_init = [{lc_init}];
@lc_init_fina = [{lc_init_fina}];
@lc_fina = [{lc_fina}];
@lc_high = [{lc_high}];
@lc_high_fina = [{lc_high_fina}];
@lc_dbl = [{lc_dbl}];
@lc_dbl_fina = [{lc_dbl_fina}];
@liga_std = [{liga_std}];
@liga_init = [{liga_init}];
@liga_init_fina = [{liga_init_fina}];
@liga_fina = [{liga_fina}];
@liga_high = [{liga_high}];
@liga_high_fina = [{liga_high_fina}];

@high_std = [{high_std}];
@high_init_src = [{" ".join(f"{c}.init" for c in HIGH_EXIT)}];
@high_out = [{high_out}];
@high_mid = [{high_mid}];
@high_out_init = [{high_init}];
@high_triggers = [{high_triggers}];

@joins_right = [{joins_right}];
@joins_left = [{joins_left}];

@uc_std = [{uc_std}];
@uc_ss01 = [{uc_ss01}];
@uc_salt = [{uc_salt}];
@uc_conn_src = [{uc_conn_src}];
@uc_conn = [{uc_conn}];

table GDEF {{
  GlyphClassDef [{base_list}], [{lig_all}], [], [];
{lig_carets}
}} GDEF;

# Stylistic Set 01: Simple clean monoline capitals
feature ss01 {{
  featureNames {{
    name "Simple clean monoline capitals";
  }};
  sub @uc_std by @uc_ss01;
}} ss01;

# Stylistic Alternates: Expressive swash capitals
feature salt {{
  sub @uc_std by @uc_salt;
}} salt;

# Connected capital exits, applied before lowercase init/fina lookups.
# F, P, T stay disconnected for legibility and use kerning instead.
feature calt {{
  lookup calt_conn {{
    sub @uc_conn_src' [@lc_std @lc_fina @liga_std @liga_fina] by @uc_conn;
  }} calt_conn;
}} calt;

# Standard flowing ligatures (always on)
feature liga {{
  sub f f by f_f;
  sub t t by t_t;
}} liga;

# Explicit positional features (for apps that let users toggle init/fina)
feature init {{
  ignore sub @joins_right @lc_std';
  sub @lc_std' by @lc_init;
  ignore sub @joins_right @liga_std';
  sub @liga_std' by @liga_init;
}} init;

feature fina {{
  ignore sub @lc_std' @joins_left;
  sub @lc_std' by @lc_fina;
  ignore sub @lc_init' @joins_left;
  sub @lc_init' by @lc_init_fina;
  ignore sub @liga_std' @joins_left;
  sub @liga_std' by @liga_fina;
  ignore sub @liga_init' @joins_left;
  sub @liga_init' by @liga_init_fina;
}} fina;

# Automatic live-cursive engine (ON by default in browsers, Figma, Word, HarfBuzz)
feature calt {{
  # 1. Word-initial lead-in stroke (only when NOT preceded by a connecting glyph)
  lookup calt_init {{
    ignore sub @joins_right @lc_std';
    ignore sub @joins_right @lc_fina';
    ignore sub @joins_right @liga_std';
    ignore sub @joins_right @liga_fina';
    sub @lc_std' by @lc_init;
    sub @lc_fina' by @lc_init_fina;
    sub @liga_std' by @liga_init;
    sub @liga_fina' by @liga_init_fina;
  }} calt_init;

  # 2. Organic variation on doubled letters so pairs never look stamped
  lookup calt_dbl {{
{dbl_rules}
  }} calt_dbl;

  # 3. High-waist exit on b, o, v, w when followed by any connecting lowercase or ligature
  lookup calt_high_exit {{
    sub @high_std' [{joining_next}] by @high_out;
    sub @high_init_src' [{joining_next}] by @high_out_init;
  }} calt_high_exit;

  # 4. High-waist entry immediately after any high-exit letter (chains seamlessly across bobby/voodoo/brown/over/off/cotton)
  lookup calt_high_entry {{
    sub @high_triggers @high_out' by @high_mid;
    sub @high_triggers @lc_std' by @lc_high;
    sub @high_triggers @lc_fina' by @lc_high_fina;
    sub @high_triggers @liga_std' by @liga_high;
    sub @high_triggers @liga_fina' by @liga_high_fina;
  }} calt_high_entry;

  # 5. Word-final graceful finishing flick (standard, initial-only, high-entry, dbl and ligature endings)
  lookup calt_fina {{
    ignore sub @lc_std' @joins_left;
    ignore sub @lc_init' @joins_left;
    ignore sub @lc_high' @joins_left;
    ignore sub @lc_dbl' @joins_left;
    ignore sub @liga_std' @joins_left;
    ignore sub @liga_init' @joins_left;
    ignore sub @liga_high' @joins_left;
    sub @lc_std' by @lc_fina;
    sub @lc_init' by @lc_init_fina;
    sub @lc_high' by @lc_high_fina;
    sub @lc_dbl' by @lc_dbl_fina;
    sub @liga_std' by @liga_fina;
    sub @liga_init' by @liga_init_fina;
    sub @liga_high' by @liga_high_fina;
  }} calt_fina;
}} calt;

# Kerning (Disconnected/Cap+Lowercase, UC+UC, stylistic caps, and punctuation)
feature kern {{
  lookup kern_pairs {{
{chr(10).join(kern_lines)}
  }} kern_pairs;
}} kern;
"""

    out_path = Path("sources/features.fea")
    out_path.write_text(fea, encoding="utf-8")
    print(f"Wrote {out_path} ({len(kern_lines)} kern rules)")


if __name__ == "__main__":
    main()
