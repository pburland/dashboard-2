"""Builds the Taper logo files from the outlined wordmark and the symbol (all real paths)."""
import re
def paths(p):
    s = open(p).read()
    return re.findall(r'<path[^>]*\sd="([^"]+)"', s)
TEAL, DEEP, INK, PAPER = "#2fd3b0", "#007e67", "#00140e", "#eff8f5"
sym, wm = paths("logo/symbol.svg"), paths(".work/wm-dot.svg")
letters, dot = wm[:-1], wm[-1]
CAP, BASE = 137.6, 0.0
# symbol content runs y 4..62 in its 64 box; scale so it stands 1.05 x the cap height on the baseline
s = CAP * 1.05 / 58
sx = -(64 * s) - 34            # gap of about a stem and a counter
sy = BASE - 62 * s
x0, x1 = sx + 2 * s, 372.0
y0, y1 = BASE - 58 * s - 0.5, 40.0  # the p's descender
vb = f"{x0 - 4:.1f} {y0 - 4:.1f} {x1 - x0 + 8:.1f} {y1 - y0 + 8:.1f}"
def lockup(sym_fill, word_fill, dot_fill):
    g = "".join(f'<path d="{d}"/>' for d in sym)
    w = "".join(f'<path d="{d}"/>' for d in letters)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="Taper">'
            f'<g fill="{sym_fill}" transform="translate({sx:.2f} {sy:.2f}) scale({s:.4f})">{g}</g>'
            f'<g fill="{word_fill}">{w}</g><path fill="{dot_fill}" d="{dot}"/></svg>\n')
open("logo/primary.svg", "w").write(lockup(DEEP, INK, DEEP))          # on light grounds
open("logo/reversed.svg", "w").write(lockup(TEAL, PAPER, TEAL))       # on Night (the app)
open("logo/mono.svg", "w").write(lockup("currentColor", "currentColor", "currentColor"))
open("logo/wordmark.svg", "w").write(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -142 384 186" fill="currentColor" role="img" aria-label="Taper">'
    + "".join(f'<path d="{d}"/>' for d in wm) + "</svg>\n")
# favicon: its own drawing, three heavier bars and the dot on a Night plate
fav = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Taper">'
       f'<rect width="64" height="64" rx="14" fill="{INK}"/><g fill="{TEAL}">'
       '<rect x="9" y="10" width="11" height="44" rx="1.5"/><rect x="23" y="22" width="11" height="32" rx="1.5"/>'
       '<rect x="37" y="34" width="11" height="20" rx="1.5"/><circle cx="53.5" cy="49" r="5"/></g></svg>\n')
open("logo/favicon.svg", "w").write(fav)
print("viewBox", vb)
