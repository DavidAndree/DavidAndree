#!/usr/bin/env python3
"""Generate assets/readme.svg from live GitHub data (needs the `gh` CLI, authenticated).

Tech icons are fetched once from devicon, cached in scripts/icons/ and embedded as data URIs
(GitHub does not load external images inside an SVG).
"""
import base64
import collections
import datetime as dt
import json
import re
import subprocess
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USER = "DavidAndree"
ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "assets" / "readme.svg"
ICONS = ROOT / "icons"

BG, FG, DIM, MUTED, LINE, SHADOW = "#0a0a0a", "#ededed", "#5f5f5f", "#a1a1a1", "#2a2a2a", "#4d4d4d"
ACC, VIOLET = "#39d353", "#a78bfa"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
W = 850
CODE_COLORS = {"JS": "#f1e05a", "PY": "#5b9bd5", "TS": "#3b82f6"}

PROJECTS = [
    ("ebb", "JS", "plan your day by energy, not time"),
    ("plainly", "JS", "confusing letter in, plain version out"),
    ("rungs", "PY", "career-move graph, runs in your browser"),
    ("termradar", "JS", "see your crunch weeks before they hit"),
    ("r64-chess-engine", "PY", "chess bot that finds where you lose"),
    ("BMate", "TS", "BMW OBD-II telemetry + diagnostics"),
]

# (label, [(icon folder, file, display name)])
STACK = [
    ("languages", [("python", "python-original"), ("javascript", "javascript-original"),
                   ("typescript", "typescript-original"), ("swift", "swift-original"), ("c", "c-original"),
                   ("bash", "bash-original"), ("html5", "html5-original"), ("css3", "css3-original")]),
    ("frameworks", [("react", "react-original"), ("threejs", "threejs-original"), ("vitejs", "vitejs-original"),
                    ("tailwindcss", "tailwindcss-original"), ("django", "django-plain"),
                    ("bootstrap", "bootstrap-original"), ("jquery", "jquery-original")]),
    ("data + ml", [("postgresql", "postgresql-original"), ("sqlite", "sqlite-original"), ("neo4j", "neo4j-original"),
                   ("opencv", "opencv-original"), ("anaconda", "anaconda-original")]),
    ("tools", [("linux", "linux-original"), ("git", "git-original"), ("github", "github-original"),
               ("xcode", "xcode-original"), ("apple", "apple-original"), ("slack", "slack-original")]),
]

FONT = {  # 5x7 pixel font for the name
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    " ": ["000"] * 7,
}


def fetch():
    q = """{user(login:"%s"){repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount}
    contributionsCollection{totalCommitContributions totalPullRequestContributions
    contributionCalendar{totalContributions weeks{contributionDays{contributionCount date weekday}}}}}}""" % USER
    return json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", f"query={q}"]))["data"]["user"]


def icon_uri(folder, name):
    """Cached devicon -> data URI. Very dark fills are lightened so they show on the black card."""
    ICONS.mkdir(exist_ok=True)
    f = ICONS / f"{name}.svg"
    if not f.exists():
        url = f"https://cdn.jsdelivr.net/gh/devicons/devicon/icons/{folder}/{name}.svg"
        f.write_bytes(urllib.request.urlopen(url, timeout=30).read())
    svg = f.read_text()

    def lighten(m):
        h = m.group(2).lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        return m.group(0) if (0.299 * r + 0.587 * g + 0.114 * b) > 70 else f'{m.group(1)}"#e6e6e6"'

    svg = re.sub(r'(fill=)"(#[0-9a-fA-F]{3,6})"', lighten, svg)
    # icons with no explicit fill default to black
    if "fill=" not in svg.split(">", 1)[0] and not re.search(r'fill="#', svg):
        svg = svg.replace("<svg ", '<svg fill="#e6e6e6" ', 1)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def pixel_text(text, x, y, cell):
    d, cx = [], x
    for ch in text:
        rows = FONT[ch]
        for r, row in enumerate(rows):
            c = 0
            while c < len(row):
                if row[c] == "1":
                    s = c
                    while c < len(row) and row[c] == "1":
                        c += 1
                    d.append(f"M{cx + s * cell} {y + r * cell}h{(c - s) * cell}v{cell}h-{(c - s) * cell}z")
                else:
                    c += 1
        cx += (len(rows[0]) + 1) * cell
    return " ".join(d)


def t(x, y, s, fill=FG, size=13, weight=400, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{fill}" {extra}>{s}</text>')


def section(y, left, right=""):
    out = [f'<line x1="24" x2="{W - 24}" y1="{y}" y2="{y}" stroke="{LINE}" stroke-dasharray="4 3"/>',
           t(24, y + 24, escape(left), FG, 13, 700)]
    if right:
        out.append(t(W - 24, y + 24, right, DIM, 12, anchor="end"))
    return out


def streaks(days):
    counts = [d["contributionCount"] for d in days]
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1  # today may not have a contribution yet
    cur = 0
    while i >= 0 and counts[i]:
        cur += 1
        i -= 1
    return cur, best


def bars(o, x0, base, n_w, gap, vals, labels, color, height=80):
    top = max(vals) or 1
    for i, (v, lab) in enumerate(zip(vals, labels)):
        x = x0 + i * (n_w + gap)
        h = max(2, round(height * v / top)) if v else 2
        if v:
            o.append(f'<rect x="{x}" y="{base - h}" width="{n_w}" height="{h}" fill="{color}" opacity=".28"/>')
            o.append(f'<rect x="{x}" y="{base - h}" width="{n_w}" height="{h}" fill="url(#hatch)"/>')
            o.append(f'<rect x="{x}" y="{base - h}" width="{n_w}" height="2" fill="{color}"/>')
            o.append(t(x + n_w / 2, base - h - 5, str(v), MUTED, 10, anchor="middle"))
        else:
            o.append(f'<rect x="{x}" y="{base - 2}" width="{n_w}" height="2" fill="{LINE}"/>')
        o.append(t(x + n_w / 2, base + 15, lab, DIM, 10, anchor="middle"))


def contact_buttons():
    """Three flush tiles (widths sum to W) so they read as one row under the card."""
    globe = (f'<circle cx="17" cy="17" r="9" fill="none" stroke="{ACC}" stroke-width="1.6"/>'
             f'<ellipse cx="17" cy="17" rx="4" ry="9" fill="none" stroke="{ACC}" stroke-width="1.6"/>'
             f'<path d="M8 17h18M10 11.5h14M10 22.5h14" stroke="{ACC}" stroke-width="1.4" fill="none"/>')
    mail = ('<rect x="8" y="10.5" width="18" height="13" rx="2" fill="none" stroke="#ea4335" stroke-width="1.8"/>'
            '<path d="M8.5 11.5l8.5 7 8.5-7" fill="none" stroke="#ea4335" stroke-width="1.8"/>')
    li = f'<image x="8" y="8" width="18" height="18" href="{icon_uri("linkedin", "linkedin-original")}"/>'
    items = [("website", "davidalvaradoc.com", globe, 260),
             ("linkedin", "in/davidalvaradocontreras", li, 280),
             ("email", "davidalvaradoc0106@gmail.com", mail, 310)]
    for name, sub, icon, w in items:
        left = 24 if name == "website" else 8
        right = 24 if name == "email" else 8
        bx, bw = left, w - left - right
        svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="64" viewBox="0 0 {w} 64">',
               f'<rect width="{w}" height="64" fill="{BG}"/>',
               f'<rect x="{bx + .5}" y="4.5" width="{bw - 1}" height="48" fill="#101010" stroke="{LINE}" stroke-dasharray="4 3"/>',
               f'<g transform="translate({bx + 12} 11)"><rect x=".5" y=".5" width="33" height="33" rx="8" fill="#121212" stroke="{LINE}"/>{icon}</g>',
               t(bx + 58, 25, name, FG, 13, 700),
               t(bx + 58, 42, escape(sub), MUTED, 11),
               t(bx + bw - 14, 33, "&#8599;", DIM, 16, anchor="end"),
               f'<line x1="0" x2="{w}" y1="63.5" y2="63.5" stroke="{LINE}" stroke-dasharray="4 3" opacity="0"/>',
               '</svg>']
        (OUT.parent / f"contact-{name}.svg").write_text("\n".join(svg))


def main():
    u = fetch()
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    counts = sorted(d["contributionCount"] for d in days if d["contributionCount"])
    q = lambda p: counts[min(len(counts) - 1, int(len(counts) * p))] if counts else 1
    cuts = (q(0.33), q(0.66), q(0.9))
    level = lambda n: 0 if n == 0 else 1 if n <= cuts[0] else 2 if n <= cuts[1] else 3 if n <= cuts[2] else 4
    cur, best = streaks(days)

    by_month = collections.OrderedDict()
    by_wd = [0] * 7
    for d in days:
        by_month[d["date"][:7]] = by_month.get(d["date"][:7], 0) + d["contributionCount"]
        by_wd[d["weekday"]] += d["contributionCount"]
    months = list(by_month.items())[-12:]

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="@@W@@" height="@@H@@" viewBox="0 0 @@W@@ @@H@@">', '<defs>']
    o.append(f'<pattern id="d25" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{ACC}"/></pattern>')
    o.append(f'<pattern id="d50" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{ACC}"/><rect x="2" y="2" width="2" height="2" fill="{ACC}"/></pattern>')
    o.append(f'<pattern id="d75" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{ACC}"/><rect x="2" width="2" height="2" fill="{ACC}"/><rect y="2" width="2" height="2" fill="{ACC}"/></pattern>')
    o.append(f'<pattern id="sh" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="{SHADOW}"/><rect x="2" y="2" width="2" height="2" fill="{SHADOW}"/></pattern>')
    o.append('<pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="2" height="2" fill="#ffffff" fill-opacity=".35"/><rect x="2" y="2" width="2" height="2" fill="#ffffff" fill-opacity=".35"/></pattern>')
    o.append('<linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#22d3ee"/><stop offset=".5" stop-color="#a78bfa"/><stop offset="1" stop-color="#f472b6"/></linearGradient>')
    o.append('</defs>')
    o.append(f'<rect width="@@W@@" height="@@H@@" fill="{BG}"/>')

    # header + pixel name
    o.append(t(24, 23, "davidandree", FG, 13, 700))
    o.append(t(W - 24, 23, f'~/<tspan fill="{FG}">readme</tspan>', DIM, 13, anchor="end"))
    o.append(f'<line x1="0" x2="{W}" y1="36.5" y2="36.5" stroke="{LINE}" stroke-dasharray="4 3"/>')
    name = "DAVID ALVARADO"
    o.append(f'<path fill="url(#sh)" transform="translate(5 5)" d="{pixel_text(name, 24, 62, 6)}"/>')
    o.append(f'<path fill="url(#g)" d="{pixel_text(name, 24, 62, 6)}"/>')
    o.append(t(24, 142, "product-minded engineer", MUTED, 15))
    o.append(t(24, 164, "michigan  /  davidalvaradoc.com", DIM, 12))
    o.append(f'<rect x="{24 + 9 * 23 + 6}" y="128" width="8" height="15" fill="{ACC}">'
             '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1.1s" repeatCount="indefinite"/></rect>')

    # stack, with icons
    y = 190
    o += section(y, "stack", "what i build with")
    ry = y + 40
    for label, items in STACK:
        o.append(t(24, ry + 22, label, DIM, 12))
        for i, (folder, name_) in enumerate(items):
            x = 130 + i * 44
            o.append(f'<rect x="{x + .5}" y="{ry + .5}" width="35" height="35" rx="8" fill="#121212" stroke="{LINE}"/>')
            o.append(f'<image x="{x + 7}" y="{ry + 7}" width="22" height="22" href="{icon_uri(folder, name_)}"><title>{folder}</title></image>')
        ry += 46
    y = ry + 8

    # overview counters
    o += section(y, "overview", "last 12 months")
    stats = [(cal["totalContributions"], "contributions"), (cc["totalCommitContributions"], "commits"),
             (cc["totalPullRequestContributions"], "pull requests"), (u["repositories"]["totalCount"], "public repos"),
             (f"{cur}d", "current streak"), (f"{best}d", "longest streak")]
    cw = (W - 48) / len(stats)
    for i, (n, lab) in enumerate(stats):
        x = 24 + i * cw
        o.append(t(x, y + 68, str(n), "url(#g)", 28, 700))
        o.append(t(x, y + 88, lab, DIM, 11))
    y += 112

    # heatmap
    o += section(y, "activity", f'{cal["totalContributions"]} contributions')
    cell, gap, hx, hy = 11, 3, 24, y + 40
    for wi, w in enumerate(cal["weeks"]):
        for di, d in enumerate(w["contributionDays"]):
            x, yy, lv = hx + wi * (cell + gap), hy + di * (cell + gap), level(d["contributionCount"])
            tip = f'<title>{d["date"]}: {d["contributionCount"]}</title>'
            if lv == 0:
                o.append(f'<rect x="{x + .5}" y="{yy + .5}" width="{cell - 1}" height="{cell - 1}" fill="none" stroke="{LINE}">{tip}</rect>')
            else:
                fill = ["", "url(#d25)", "url(#d50)", "url(#d75)", ACC][lv]
                o.append(f'<rect x="{x}" y="{yy}" width="{cell}" height="{cell}" fill="{fill}">{tip}</rect>')
    y += 160

    # rhythm charts
    o += section(y, "rhythm", "commits by month  |  by weekday")
    base = y + 40 + 80 + 8
    mlabels = [dt.date.fromisoformat(k + "-01").strftime("%b").lower() for k, _ in months]
    bars(o, 24, base, 30, 14, [v for _, v in months], mlabels, ACC)
    o.append(f'<line x1="572" x2="572" y1="{y + 40}" y2="{base + 18}" stroke="{LINE}" stroke-dasharray="4 3"/>')
    bars(o, 600, base, 24, 10, by_wd, ["su", "mo", "tu", "we", "th", "fr", "sa"], VIOLET)
    y = base + 34

    # projects
    o += section(y, "shipped lately", "github.com/DavidAndree")
    for i, (n, lg, desc) in enumerate(PROJECTS):
        col, row = i % 2, i // 2
        x, yy = 24 + col * 410, y + 62 + row * 52
        o.append(f'<rect x="{x}" y="{yy - 14}" width="8" height="8" fill="{CODE_COLORS[lg]}"/>')
        o.append(t(x + 18, yy - 5, escape(n), FG, 13, 700))
        o.append(t(x + 18 + 8 * len(n) + 14, yy - 5, lg, CODE_COLORS[lg], 11, 700))
        o.append(t(x + 18, yy + 14, escape(desc), MUTED, 12))
    y += 62 + 3 * 52 + 4

    o += section(y, "contact", "say hi")
    H = y + 40
    o.append('</svg>')
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(o).replace("@@W@@", str(W)).replace("@@H@@", str(H)))
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes, height {H})")
    contact_buttons()


if __name__ == "__main__":
    main()
