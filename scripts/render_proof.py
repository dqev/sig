#!/usr/bin/env python3
"""Render centerline proof sheets from centerline JSON with exact guide lines and tangent diagnostics."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.path import Path as MplPath
import matplotlib.patches as mpatches


TOKEN_RE = re.compile(r"[MLC]|-?\d+(?:\.\d+)?")

SAMPLE_STRINGS = [
    "Dev Chauhan",
    "minimum",
    "nununu",
    "bobby voodoo",
    "off effort",
    "The quick brown fox jumps over the lazy dog",
    "HAMBURGEFONSTIV 0123456789",
]


def parse_svg_path(d: str):
    """Return list of subpaths; each subpath is a list of ('M', pt) / ('L', pt) / ('C', p1, p2, p3)."""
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
        else:
            raise ValueError(f"Unexpected token {tokens[i]!r} in {d!r}")
    return subpaths


def subpath_to_mpl(subpath, ox=0.0, oy=0.0, scale=1.0):
    verts = []
    codes = []
    for seg in subpath:
        op = seg[0]
        if op == "M":
            x, y = seg[1]
            verts.append((ox + x * scale, oy - y * scale))
            codes.append(MplPath.MOVETO)
        elif op == "L":
            x, y = seg[1]
            verts.append((ox + x * scale, oy - y * scale))
            codes.append(MplPath.LINETO)
        elif op == "C":
            for (x, y) in seg[1:]:
                verts.append((ox + x * scale, oy - y * scale))
                codes.append(MplPath.CURVE4)
    return MplPath(verts, codes)


def draw_glyph(ax, d: str, ox: float, oy: float, scale: float, stroke_px_pts: float, color="#1a1a1a"):
    subpaths = parse_svg_path(d)
    for sp in subpaths:
        # Matplotlib drops zero-length or tiny segments with round caps sometimes;
        # draw short dot lines explicitly as circles when length < 3 font units
        if len(sp) == 2 and sp[0][0] == "M" and sp[1][0] == "L":
            x0, y0 = sp[0][1]
            x1, y1 = sp[1][1]
            if math.hypot(x1 - x0, y1 - y0) <= 3.0:
                cx = ox + (x0 + x1) * 0.5 * scale
                cy = oy - (y0 + y1) * 0.5 * scale
                r = (stroke_px_pts / 2.0)  # placeholder replaced by data units below
                # Draw using a scatter/circle in data units:
                continue
        path = subpath_to_mpl(sp, ox=ox, oy=oy, scale=scale)
        patch = mpatches.PathPatch(
            path,
            facecolor="none",
            edgecolor=color,
            linewidth=stroke_px_pts,
            capstyle="round",
            joinstyle="round",
            antialiased=True,
        )
        ax.add_patch(patch)


def draw_glyph_exact_dots(ax, d: str, ox: float, oy: float, scale: float, stroke_units: float, lw_pts: float, color="#1a1a1a"):
    draw_glyph(ax, d, ox, oy, scale, lw_pts, color=color)
    for sp in parse_svg_path(d):
        if len(sp) == 2 and sp[0][0] == "M" and sp[1][0] == "L":
            x0, y0 = sp[0][1]
            x1, y1 = sp[1][1]
            if math.hypot(x1 - x0, y1 - y0) <= 3.0:
                cx = ox + (x0 + x1) * 0.5 * scale
                cy = oy - (y0 + y1) * 0.5 * scale
                ax.add_patch(mpatches.Circle((cx, cy), radius=stroke_units * 0.5 * scale, facecolor=color, edgecolor="none"))


def render_sheet(glyphs_path: Path, out_path: Path, title: str = "Sig Centerline Proof"):
    data = json.loads(glyphs_path.read_text(encoding="utf-8"))
    glyphs = data["glyphs"]
    stroke_w = data.get("strokeWidth", 55)
    baseline = data.get("baseline", 0)
    x_height = data.get("xHeight", -400)
    cap_height = data.get("capHeight", -720)
    ascender = data.get("ascender", -780)
    descender = data.get("descender", 300)

    # Order glyphs: a-z, A-Z, 0-9, punctuation (excluding space from grid or showing empty box)
    lower = [chr(c) for c in range(ord("a"), ord("z") + 1)]
    upper = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    digits = [str(d) for d in range(10)]
    punct = [k for k in glyphs.keys() if k not in lower and k not in upper and k not in digits]
    ordered = lower + upper + digits + punct

    cols = 10
    rows = math.ceil(len(ordered) / cols)

    cell_w = 960.0
    cell_h = 1350.0
    grid_w = cols * cell_w
    grid_h = rows * cell_h

    # Strings area below grid
    strings_h = len(SAMPLE_STRINGS) * 1450.0 + 600.0
    total_w = grid_w + 600.0
    total_h = grid_h + strings_h + 700.0

    fig_w_in = 16.0
    fig_h_in = fig_w_in * (total_h / total_w)
    fig = plt.figure(figsize=(fig_w_in, fig_h_in), dpi=140, facecolor="#faf9f6")
    ax = fig.add_axes([0, 0, 1, 1], facecolor="#faf9f6")
    ax.set_xlim(0, total_w)
    ax.set_ylim(0, total_h)
    ax.set_aspect("equal")
    ax.axis("off")

    pts_per_unit = (fig_w_in * 72.0) / total_w
    lw_pts = stroke_w * pts_per_unit

    # Title
    ax.text(300, total_h - 260, f"{title}  (strokeWidth={stroke_w}, UPM={data['unitsPerEm']}, {len(glyphs)} glyphs)",
            fontsize=15, fontweight="bold", color="#1a1a1a", va="center", family="sans-serif")
    ax.text(300, total_h - 460,
            "Guides: baseline (red, 0) | x-height (blue, 400) | cap-height (green, 720) | asc/desc (light gray, 780 / -300) | join dots (0,100) & (adv,100) in orange",
            fontsize=9.5, color="#555555", va="center", family="sans-serif")

    # Draw glyph grid (top down)
    grid_top = total_h - 650.0
    for idx, ch in enumerate(ordered):
        r = idx // cols
        c = idx % cols
        adv, d = glyphs[ch]
        cx0 = 300.0 + c * cell_w
        cy_top = grid_top - r * cell_h
        cy_base = cy_top - 860.0  # room above for ascender (780) + label

        # Cell border
        ax.add_patch(mpatches.Rectangle(
            (cx0 + 18, cy_top - cell_h + 24), cell_w - 36, cell_h - 48,
            facecolor="#ffffff", edgecolor="#e4e2dc", linewidth=0.8
        ))

        # Horizontal guides inside cell
        gx0, gx1 = cx0 + 40, cx0 + cell_w - 40
        ax.plot([gx0, gx1], [cy_base - ascender, cy_base - ascender], color="#e5e5e5", lw=0.6)
        ax.plot([gx0, gx1], [cy_base - descender, cy_base - descender], color="#e5e5e5", lw=0.6)
        ax.plot([gx0, gx1], [cy_base - cap_height, cy_base - cap_height], color="#9fd3a8", lw=0.7, ls="--")
        ax.plot([gx0, gx1], [cy_base - x_height, cy_base - x_height], color="#9ec1e6", lw=0.7, ls="--")
        ax.plot([gx0, gx1], [cy_base - baseline, cy_base - baseline], color="#e8a0a0", lw=0.8)

        # Center glyph horizontally by advance width
        ox = cx0 + (cell_w - adv) * 0.5
        # Advance width guides
        ax.plot([ox, ox], [cy_base - descender, cy_base - ascender], color="#eceae4", lw=0.6)
        ax.plot([ox + adv, ox + adv], [cy_base - descender, cy_base - ascender], color="#eceae4", lw=0.6)

        # Draw centerline faintly over thick stroke? Draw thick stroke first, then thin centerline?
        draw_glyph_exact_dots(ax, d, ox=ox, oy=cy_base, scale=1.0, stroke_units=stroke_w, lw_pts=lw_pts, color="#1f2328")

        # Show join dots for lowercase
        if ch in lower:
            ax.plot([ox, ox + adv], [cy_base + 100, cy_base + 100], "o", color="#e85d04", markersize=2.6, alpha=0.85)

        # Label
        disp = "SP" if ch == " " else ch
        ax.text(cx0 + 55, cy_top - 80, disp, fontsize=10.5, fontweight="bold", color="#222222", va="center", family="monospace")
        ax.text(cx0 + cell_w - 55, cy_top - 80, f"w={adv}", fontsize=8.0, color="#777777", va="center", ha="right", family="monospace")

    # Draw sample strings section
    strings_top = grid_top - grid_h - 320.0
    ax.plot([300, total_w - 300], [strings_top + 180, strings_top + 180], color="#d0cdc6", lw=1.0)
    ax.text(300, strings_top + 260, "Connected Specimen Strings (actual advance widths, zero side-bearing lowercase joins)",
            fontsize=11.5, fontweight="bold", color="#1a1a1a", va="center", family="sans-serif")

    max_line_w = total_w - 700.0
    for s_idx, text in enumerate(SAMPLE_STRINGS):
        # Compute natural width
        nat_w = sum(glyphs[ch][0] for ch in text if ch in glyphs)
        scale = min(1.0, max_line_w / max(nat_w, 1.0))
        cy_base = strings_top - s_idx * 1450.0 - 920.0

        # Background strip
        ax.add_patch(mpatches.Rectangle(
            (300, cy_base - 360 * scale - 80), total_w - 600, 1280,
            facecolor="#ffffff", edgecolor="#ebe9e3", linewidth=0.8
        ))
        # Caption
        ax.text(350, cy_base + 820 * max(scale, 0.72) + 80 if scale < 1 else cy_base + 860,
                f"{text}   (scale={scale:.2f})", fontsize=8.2, color="#666666", va="center", family="sans-serif")

        # Guides
        gx0, gx1 = 340, total_w - 340
        ax.plot([gx0, gx1], [cy_base - cap_height * scale, cy_base - cap_height * scale], color="#a8d8b0", lw=0.7, ls="--")
        ax.plot([gx0, gx1], [cy_base - x_height * scale, cy_base - x_height * scale], color="#a8c9ea", lw=0.7, ls="--")
        ax.plot([gx0, gx1], [cy_base - baseline * scale, cy_base - baseline * scale], color="#eba8a8", lw=0.8)

        x_cur = 380.0
        s_lw = lw_pts * scale
        for ch in text:
            if ch not in glyphs:
                x_cur += 260 * scale
                continue
            adv, d = glyphs[ch]
            draw_glyph_exact_dots(ax, d, ox=x_cur, oy=cy_base, scale=scale, stroke_units=stroke_w, lw_pts=s_lw, color="#171717")
            x_cur += adv * scale

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=140, facecolor="#faf9f6")
    plt.close(fig)
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")


def analyze_paths(glyphs_path: Path):
    """Print tangent kink diagnostics, join alignment, and bounding info."""
    data = json.loads(glyphs_path.read_text(encoding="utf-8"))
    glyphs = data["glyphs"]
    lower = set(chr(c) for c in range(ord("a"), ord("z") + 1))

    def vec(a, b):
        return (b[0] - a[0], b[1] - a[1])

    def angle_deg(v1, v2):
        l1 = math.hypot(*v1)
        l2 = math.hypot(*v2)
        if l1 < 1e-6 or l2 < 1e-6:
            return 0.0
        dot = (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)
        dot = max(-1.0, min(1.0, dot))
        return math.degrees(math.acos(dot))

    print("\n=== GEOMETRY & TANGENT DIAGNOSTICS ===")
    for ch, (adv, d) in glyphs.items():
        issues = []
        subpaths = parse_svg_path(d)
        if ch in lower:
            if not subpaths:
                issues.append("empty")
            else:
                first_pt = subpaths[0][0][1]
                last_seg = subpaths[0][-1]
                last_pt = last_seg[-1]
                if (round(first_pt[0]), round(first_pt[1])) != (0, -100):
                    issues.append(f"start={first_pt}!= (0,-100)")
                if (round(last_pt[0]), round(last_pt[1])) != (adv, -100):
                    issues.append(f"end={last_pt}!= ({adv},-100)")

        for si, sp in enumerate(subpaths):
            for i in range(1, len(sp) - 1):
                prev_s = sp[i]
                next_s = sp[i + 1]
                if prev_s[0] == "C":
                    in_v = vec(prev_s[2], prev_s[3])
                    p_join = prev_s[3]
                elif prev_s[0] == "L":
                    p0 = sp[i - 1][-1]
                    in_v = vec(p0, prev_s[1])
                    p_join = prev_s[1]
                else:
                    continue
                if next_s[0] == "C":
                    out_v = vec(p_join, next_s[1])
                elif next_s[0] == "L":
                    out_v = vec(p_join, next_s[1])
                else:
                    continue
                ang = angle_deg(in_v, out_v)
                if ang > 25:
                    issues.append(f"sp{si}@({p_join[0]:.0f},{p_join[1]:.0f}) kink={ang:.0f}°")
        if issues:
            print(f"  {ch!r:4s} (w={adv:3d}): " + "; ".join(issues))


if __name__ == "__main__":
    g_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sources/glyphs-v2.json")
    o_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("specimen/sig_centerline_proof.png")
    t_str = sys.argv[3] if len(sys.argv) > 3 else "Sig Centerline Proof"
    render_sheet(g_path, o_path, title=t_str)
    analyze_paths(g_path)
