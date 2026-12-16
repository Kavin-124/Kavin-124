#!/usr/bin/env python3
"""Self-hosted GitHub stats card (no third-party image API).

Usage:  GITHUB_TOKEN=... python scripts/generate_stats.py [username]
Writes: assets/stats.svg

Safety: if any API call fails, the script exits non-zero and does NOT touch the
existing SVG, so a broken card is never committed.
Set MOCK=1 to render with sample data (for local preview).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

USER = sys.argv[1] if len(sys.argv) > 1 else "Kavin-124"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "stats.svg")
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"

COLORS = {
    "Java": "#F89820", "JavaScript": "#F7DF1E", "TypeScript": "#3178C6",
    "Python": "#3776AB", "HTML": "#E34F26", "CSS": "#9D5BD2", "SCSS": "#C6538C",
    "Shell": "#89E051", "C": "#9AA0A6", "C++": "#F34B7D", "PLpgSQL": "#336791",
}


def api(url, data=None):
    req = urllib.request.Request(url, data=data)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "profile-stats-generator")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def collect():
    user = api(f"https://api.github.com/users/{USER}")
    repos = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
    repos = [r for r in repos if not r["fork"]]
    langs = {}
    for r in repos:
        for k, v in api(r["languages_url"]).items():
            langs[k] = langs.get(k, 0) + v
    stars = sum(r["stargazers_count"] for r in repos)
    contrib = None
    if TOKEN:
        q = {"query": "query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions}}}}",
             "variables": {"l": USER}}
        try:
            res = api("https://api.github.com/graphql", json.dumps(q).encode())
            contrib = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        except Exception as e:  # contributions are optional
            print("contributions unavailable:", e, file=sys.stderr)
    return {
        "name": user.get("name") or USER, "repos": len(repos), "followers": user["followers"],
        "stars": stars, "contrib": contrib, "langs": langs,
    }


def mock():
    return {"name": "Kavin R", "repos": 8, "followers": 3, "stars": 0, "contrib": 338,
            "langs": {"JavaScript": 52000, "TypeScript": 31000, "Java": 24000, "HTML": 15000, "CSS": 11000}}


def render(d):
    total = sum(d["langs"].values()) or 1
    top = sorted(d["langs"].items(), key=lambda x: -x[1])[:5]
    stats = [("Public repos", d["repos"])]
    if d["contrib"] is not None:
        stats.insert(0, ("Contributions (last year)", d["contrib"]))
    stats.append(("Followers", d["followers"]))
    stats.append(("Languages used", len(d["langs"])))

    rows = ""
    for i, (k, v) in enumerate(stats):
        y = 92 + i * 34
        rows += (f'<g class="r" style="animation-delay:{.15*i:.2f}s"><circle cx="38" cy="{y-5}" r="4" fill="#22D3EE"/>'
                 f'<text x="52" y="{y}" class="k">{k}</text><text x="330" y="{y}" text-anchor="end" class="v">{v:,}</text></g>')

    bars = ""
    for i, (k, v) in enumerate(top):
        pct = v / total * 100
        y = 78 + i * 30
        c = COLORS.get(k, "#64748B")
        bw = max(4, 2.2 * pct)
        bars += (f'<g class="r" style="animation-delay:{.15*i:.2f}s"><text x="380" y="{y}" class="k">{k}</text>'
                 f'<text x="640" y="{y}" text-anchor="end" class="k">{pct:.1f}%</text>'
                 f'<rect x="380" y="{y+7}" width="260" height="7" rx="3.5" fill="#1E293B"/>'
                 f'<rect x="380" y="{y+7}" width="{bw:.1f}" height="7" rx="3.5" fill="{c}" class="b" style="animation-delay:{.2+.12*i:.2f}s"/></g>')

    stamp = datetime.now(timezone.utc).strftime("%d %b %Y")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="680" height="250" viewBox="0 0 680 250" role="img" aria-label="GitHub stats for {d["name"]}">
<style>
.h{{font:700 18px {FONT};fill:#67E8F9}}
.k{{font:500 13.5px {FONT};fill:#CBD5E1}}
.v{{font:700 15px {FONT};fill:#F8FAFC}}
.m{{font:400 11px {FONT};fill:#64748B}}
.r{{opacity:0;animation:in .6s ease-out forwards}}
.b{{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:g 1s ease-out forwards}}
@keyframes in{{from{{opacity:0;transform:translateX(-8px)}}to{{opacity:1;transform:none}}}}
@keyframes g{{to{{transform:scaleX(1)}}}}
</style>
<rect x="1" y="1" width="678" height="248" rx="16" fill="#0B1120" stroke="#1D4ED8" stroke-opacity=".6" stroke-width="2"/>
<text x="30" y="40" class="h">GitHub Snapshot</text>
<text x="380" y="40" class="h">Top Languages</text>
<line x1="355" y1="22" x2="355" y2="212" stroke="#1E293B"/>
{rows}{bars}
<text x="30" y="236" class="m">Auto-updated daily - {stamp}</text>
</svg>'''


if __name__ == "__main__":
    data = mock() if os.environ.get("MOCK") else collect()
    svg = render(data)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(svg)
    print("wrote", os.path.abspath(OUT))
