"""Draws docs/example.svg from the two example studies. Run after `gt.py report`."""
import json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
h = json.load(open(f"{R}/skills/grounded-theory/examples/harbor/work/stats.json")); l = json.load(open(f"{R}/skills/grounded-theory/examples/lakeside/work/stats.json"))
hs = {c["id"]: c for c in h["categories"]}; ls = {c["id"]: c for c in l["categories"]}
rows = [(c["name"], c["share"], ls.get(k, {}).get("share", 0), False) for k, c in hs.items()]
rows += [(c["name"], 0, c["share"], True) for k, c in ls.items() if k not in hs]
rows.sort(key=lambda r: (r[3], -max(r[1], r[2])))
B1, B2, T1, T2, GRID, SURF = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6", "#ffffff"
W, LW, BW, RH, BH, TOP = 920, 400, 400, 38, 12, 96
H = TOP + RH * len(rows) + 40
mx = max(max(r[1], r[2]) for r in rows); scale = BW / (round(mx * 10 + 0.5) / 10)
esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif">',
     f'<rect width="{W}" height="{H}" fill="{SURF}"/>',
     f'<text x="24" y="36" font-size="20" font-weight="600" fill="{T1}">What runners talk about, two made-up marathons</text>',
     f'<text x="24" y="60" font-size="13" fill="{T2}">Share of coded talk by category. Lakeside was fitted to Harbor\'s categories; new ones are listed last.</text>',
     f'<rect x="{LW+24}" y="72" width="12" height="12" rx="2" fill="{B1}"/><text x="{LW+42}" y="82" font-size="13" fill="{T1}">Harbor (coded from scratch)</text>',
     f'<rect x="{LW+230}" y="72" width="12" height="12" rx="2" fill="{B2}"/><text x="{LW+248}" y="82" font-size="13" fill="{T1}">Lakeside (fitted)</text>']
x0 = LW + 24
for t in range(0, int(mx * 100) + 6, 10):
    x = x0 + t / 100 * scale
    if x > x0 + BW + 1: break
    o.append(f'<line x1="{x:.1f}" y1="{TOP-4}" x2="{x:.1f}" y2="{H-34}" stroke="{GRID}" stroke-width="1"/>')
    o.append(f'<text x="{x:.1f}" y="{H-16}" font-size="12" fill="{T2}" text-anchor="middle">{t}%</text>')
for i, (name, a, b, new) in enumerate(rows):
    y = TOP + i * RH
    o.append(f'<text x="{LW+12}" y="{y+RH/2+4:.1f}" font-size="13" fill="{T1}" text-anchor="end">{esc(name)}{" (new)" if new else ""}</text>')
    for j, (v, col) in enumerate(((a, B1), (b, B2))):
        by = y + 6 + j * (BH + 2)
        if v > 0:
            w = v * scale
            o.append(f'<path d="M{x0},{by} h{w-4:.1f} a4,4 0 0 1 4,4 v{BH-8} a4,4 0 0 1 -4,4 h-{w-4:.1f} z" fill="{col}"/>')
            o.append(f'<text x="{x0+w+6:.1f}" y="{by+BH-2}" font-size="11" fill="{T2}">{v*100:.0f}%</text>')
        else:
            o.append(f'<text x="{x0+4}" y="{by+BH-2}" font-size="11" fill="{T2}">not present</text>')
o.append("</svg>")
open(f"{R}/docs/example.svg", "w").write("\n".join(o))
print("wrote docs/example.svg", len(rows), "rows")
