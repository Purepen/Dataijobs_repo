#!/usr/bin/env bash
# PLAN 11.6 step 1: the unvibe audit's code search over frontend/src. Exits 1 on any hit that is not listed in
# ALLOWED (each allowed hit is justified in PROGRESS). Run from frontend/: bash scripts/unvibe-grep.sh
cd "$(dirname "$0")/.." || exit 2
PATTERN='linear-gradient|radial-gradient|background-clip: *text|border-left: *[3-9]px|<hr|transition: *all|animation:[^;]*infinite|outline: *none|·|•|\b(Inter|Roboto|Poppins|Montserrat|Open Sans|Lato|Archivo|DM Sans|Manrope|Plus Jakarta|Space Grotesk|Geist|Funnel|Instrument Serif|Playfair|Fraunces)\b|text-transform: *uppercase|\b(Unlock|Empower|Seamless|Elevate|Supercharge|Revolutioni[sz]e|cutting-edge|world-class|premium|Oops|Click here)\b|>\s*0[1-9]\s*<'
# Justified: focus ring drawn on the wrapper instead (.field:focus-within, .card:has(.card-link:focus-visible)).
ALLOWED='globals.css:.*\.field input:focus, \.field select:focus \{ outline: none; \}|globals.css:.*\.card-link:focus-visible \{ outline: none; \}'
hits=$(grep -rnE "$PATTERN" src --include=*.css --include=*.tsx --include=*.ts | grep -vE "$ALLOWED")
img=$(grep -rn "<img" src --include=*.tsx | grep -v "width=" )
motion=$(grep -c "prefers-reduced-motion" src/app/globals.css)
[ -n "$hits" ] && echo "$hits"
[ -n "$img" ] && echo "img without width/height: $img"
[ "$motion" -lt 1 ] && echo "missing prefers-reduced-motion"
if [ -z "$hits" ] && [ -z "$img" ] && [ "$motion" -ge 1 ]; then echo "unvibe grep: clean (2 justified outline:none)"; exit 0; fi
exit 1
