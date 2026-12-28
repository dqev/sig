#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

mkdir -p build fonts specimen sources
rm -f fonts/Sig-Light.* fonts/Sig-Bold.* build/raw-Light.* build/raw-Bold.*

echo "=== 1. Generating extended auto-cursive glyph set from sources/glyphs-v2.json ==="
python3.11 scripts/generate_glyph_set.py

echo "=== 2. Generating OpenType features.fea ==="
python3.11 scripts/generate_features.py

echo "=== 3. Expanding strokes with FontForge (Regular 400, stroke=70) ==="
fontforge -script scripts/expand_and_build.py 70 Regular build/raw-Regular.otf build/raw-Regular.ttf

echo "=== 4. Finalizing OTF, TTF, WOFF2 with fontTools ==="
python3.11 scripts/finalize_fonts.py build/raw-Regular.otf build/raw-Regular.ttf Regular

echo "=== Build complete ==="
ls -lh fonts/
