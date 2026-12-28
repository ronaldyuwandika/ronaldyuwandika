"""Render the profile README's SVG cards from GitHub's own API.

Standard library plus the `gh` CLI only, so there is no third-party card
service to go down. Run from the repo root: python3 scripts/cards.py
"""

import datetime as dt
import json
import pathlib
import subprocess
from html import escape

LOGIN = "ronaldyuwandika"
NAME = "Ronald Dimas Yuwandika"
OUT = pathlib.Path("assets")
MAX_LANGS = 6

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { languages(first: 20) { edges { size node { name color } } } }
    }
  }
}
"""

THEMES = {
    "dark": dict(bg="#0d1117", line="#30363d", text="#f0f6fc", muted="#9198a1", accent="#f0883e", track="#21262d"),
    "light": dict(bg="#ffffff", line="#d1d9e0", text="#1f2328", muted="#59636e", accent="#bc4c00", track="#eaeef2"),
}

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"


def fetch():
    result = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={LOGIN}"],
        check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)["data"]["user"]


def summarize(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [[d["contributionCount"] for d in w["contributionDays"]] for w in calendar["weeks"]]
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]

    longest = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        longest = max(longest, run)

    best = max(days, key=lambda d: d["contributionCount"])
    sizes, colors = {}, {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or "#8b949e"
    total = sum(sizes.values()) or 1
    ranked = sorted(sizes.items(), key=lambda kv: -kv[1])
    langs = [(n, s / total, colors[n]) for n, s in ranked[:MAX_LANGS]]

    return dict(
        total=calendar["totalContributions"],
        weekly=[sum(w) for w in weeks],
        active=sum(1 for d in days if d["contributionCount"]),
        longest=longest,
        best=best["contributionCount"],
        best_date=dt.date.fromisoformat(best["date"]),
        langs=langs,
    )


def svg(width, height, label, theme, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">
<style>
.s{{font-family:{SANS}}} .m{{font-family:{MONO}}}
.pulse{{transform-box:fill-box;transform-origin:center;animation:p 2.4s ease-out infinite}}
@keyframes p{{from{{transform:scale(1);opacity:.6}}to{{transform:scale(3.4);opacity:0}}}}
@media (prefers-reduced-motion:reduce){{.pulse{{animation:none;opacity:0}}}}
</style>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="10" fill="{theme['bg']}" stroke="{theme['line']}"/>
{body}
</svg>
"""


def banner(data, t):
    width, height, left, right, base, tall = 840, 270, 36, 804, 240, 100
    weekly = data["weekly"]
    peak = max(weekly) or 1
    step = (right - left) / max(len(weekly) - 1, 1)
    points = [(left + i * step, base - v / peak * tall) for i, v in enumerate(weekly)]
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points)
    end_x, end_y = points[-1]
    body = f"""<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="{t['accent']}" stop-opacity=".38"/><stop offset="1" stop-color="{t['accent']}" stop-opacity="0"/>
</linearGradient></defs>
<text class="s" x="{left}" y="68" font-size="44" font-weight="700" letter-spacing="-1" fill="{t['text']}">{escape(NAME)}</text>
<text class="s" x="{left}" y="104" font-size="21" fill="{t['muted']}"><tspan font-weight="600" fill="{t['accent']}">{data['total']:,}</tspan> contributions in the last year, week by week</text>
<line x1="{left}" x2="{right}" y1="{base}" y2="{base}" stroke="{t['line']}"/>
<path d="{path} L{right},{base} L{left},{base} Z" fill="url(#g)"/>
<path d="{path}" fill="none" stroke="{t['accent']}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
<circle class="pulse" cx="{end_x:.1f}" cy="{end_y:.1f}" r="5" fill="{t['accent']}"/>
<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="5" fill="{t['accent']}" stroke="{t['bg']}" stroke-width="2"/>"""
    return svg(width, height, f"{NAME}. {data['total']:,} contributions in the last year.", t, body)


def activity(data, t):
    best = data["best_date"]
    cells = [
        (f"{data['total']:,}", "contributions"),
        (f"{data['active']:,}", "active days"),
        (f"{data['longest']:,}", "longest streak, days"),
        (f"{data['best']:,}", f"best day, {best.day} {best:%b %Y}"),
    ]
    body = [f'<text class="s" x="24" y="38" font-size="17" font-weight="600" fill="{t["text"]}">Last 12 months</text>']
    for i, (value, label) in enumerate(cells):
        x, y = 24 + (i % 2) * 190, 92 + (i // 2) * 72
        color = t["accent"] if i == 0 else t["text"]
        body.append(f'<text class="m" x="{x}" y="{y}" font-size="30" font-weight="600" fill="{color}">{value}</text>')
        body.append(f'<text class="s" x="{x}" y="{y + 21}" font-size="14" fill="{t["muted"]}">{label}</text>')
    label = "Last 12 months: " + "; ".join(f"{v} {l}" for v, l in cells)
    return svg(410, 206, label, t, "\n".join(body))


def languages(data, t):
    body = [
        f'<text class="s" x="24" y="38" font-size="17" font-weight="600" fill="{t["text"]}">Languages in my public repos</text>',
        '<clipPath id="c"><rect x="24" y="58" width="362" height="12" rx="6"/></clipPath>',
        f'<g clip-path="url(#c)"><rect x="24" y="58" width="362" height="12" fill="{t["track"]}"/>',
    ]
    x = 24.0
    for _, share, color in data["langs"]:
        body.append(f'<rect x="{x:.1f}" y="58" width="{max(share * 362 - 2, 1):.1f}" height="12" fill="{color}"/>')
        x += share * 362
    body.append("</g>")
    for i, (name, share, color) in enumerate(data["langs"]):
        lx, ly = 24 + (i % 2) * 190, 106 + (i // 2) * 34
        body.append(f'<circle cx="{lx + 5}" cy="{ly - 5}" r="5" fill="{color}"/>')
        body.append(f'<text class="s" x="{lx + 18}" y="{ly}" font-size="14" fill="{t["text"]}">{escape(name)} <tspan fill="{t["muted"]}">{share:.1%}</tspan></text>')
    label = "Languages: " + ", ".join(f"{n} {s:.1%}" for n, s, _ in data["langs"])
    return svg(410, 206, label, t, "\n".join(body))


def main():
    data = summarize(fetch())
    OUT.mkdir(exist_ok=True)
    for theme_name, theme in THEMES.items():
        for card in (banner, activity, languages):
            (OUT / f"{card.__name__}-{theme_name}.svg").write_text(card(data, theme), encoding="utf-8")
    print({k: v for k, v in data.items() if k != "weekly"})


if __name__ == "__main__":
    main()
