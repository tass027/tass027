"""Draw the live cards of the profile from public GitHub data.

Usage: GITHUB_TOKEN=... python live_cards.py <login> <output folder>
Writes activity.svg (a city built from contributions) and languages.svg. Standard library only.
"""

import json
import os
import sys
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name
        pushedAt
        languages(first: 20, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""

WEEKS = 10  # length of the city
TILE = (34, 17)  # half width and half height of a tile
FONT = "font-family=\"Poppins,'Segoe UI',Helvetica,Arial,sans-serif\""
COLORS = ["#FBE4D8", "#F2A9C4", "#C79BE8", "#E58FB0", "#B9A3F5", "#F7C59F", "#854F6C"]
DEFS = """<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#190019"/><stop offset=".55" stop-color="#2B124C"/><stop offset="1" stop-color="#522B5B"/></linearGradient>
<style>.p{animation:p 2.4s ease-in-out infinite}@keyframes p{50%{opacity:.35}}@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>
</defs>"""


def fetch(login: str, token: str) -> dict:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors") or not body.get("data", {}).get("user"):
        raise SystemExit(f"GitHub returned no data: {body.get('errors')}")
    return body["data"]["user"]


def text(x, y, value, size, color="#FBE4D8", weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" {FONT} font-size="{size}" font-weight="{weight}" '
        f'fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def card(height: int, label: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {height}" width="1000" '
        f'height="{height}" role="img" aria-label="{escape(label)}">{DEFS}'
        f'<rect x="1" y="1" width="998" height="{height - 2}" rx="18" fill="url(#bg)" '
        f'stroke="#854F6C" stroke-width="1.5"/>{body}</svg>'
    )


def polygon(points, color, extra=""):
    shape = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return f'<polygon points="{shape}" fill="{color}"{extra}/>'


def building(x: float, y: float, height: float, seed: int) -> str:
    """One block of the city. (x, y) is the top corner of its tile on the ground."""
    w, h = TILE
    roof = y - height
    body = polygon([(x - w, roof + h), (x, roof + 2 * h), (x, y + 2 * h), (x - w, y + h)], "#854F6C")
    body += polygon([(x + w, roof + h), (x, roof + 2 * h), (x, y + 2 * h), (x + w, y + h)], "#522B5B")
    body += polygon([(x, roof), (x + w, roof + h), (x, roof + 2 * h), (x - w, roof + h)], "#F2A9C4")
    for floor in range(int((height - 6) // 15)):
        for side in (-1, 1):
            for column in (0.28, 0.66):
                seed = (seed * 73 + 41) % 997
                left, right = x + side * w * column, x + side * w * (column + 0.18)
                top = roof + 2 * h + 7 + floor * 15
                y1, y2 = top - h * column, top - h * (column + 0.18)
                lit = seed % 3 > 0
                blink = f' class="p" style="animation-delay:-{seed % 24 / 10}s"' if seed % 7 == 0 else ""
                body += polygon(
                    [(left, y1), (right, y2), (right, y2 + 7), (left, y1 + 7)],
                    "#FFE3A3" if lit else "#2B124C",
                    blink,
                )
    return body


def tree(x: float, y: float) -> str:
    base = y + TILE[1]
    return (
        f'<path d="M{x:.0f},{base + 3:.0f}v-8" stroke="#DFB6B2" stroke-width="2.5"/>'
        f'<circle cx="{x:.0f}" cy="{base - 11:.0f}" r="8" fill="#6B3F7A"/>'
        f'<circle cx="{x - 2:.0f}" cy="{base - 13:.0f}" r="4" fill="#9A62A8"/>'
    )


def activity_card(user: dict, repos: list[dict]) -> str:
    """Draw the last weeks as a city at night: one tile per day, one building per active day."""
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in calendar["weeks"]][-WEEKS:]
    peak = max(d["contributionCount"] for week in weeks for d in week) or 1
    languages = {e["node"]["name"] for r in repos for e in r["languages"]["edges"]}
    figures = [
        (calendar["totalContributions"], "contributions in a year"),
        (len(repos), "public projects"),
        (len(languages), "languages in my code"),
    ]
    body = '<circle class="p" cx="42" cy="44" r="6" fill="#34d399"/>'
    body += text(58, 51, "My code city", 24, weight=700)
    body += text(964, 51, f"Updated {date.today():%d %b %Y}", 16, "#DFB6B2", anchor="end")
    for i in range(46):
        body += f'<circle cx="{300 + i * 149 % 670}" cy="{74 + i * 83 % 210}" r="{1 + i % 3 * 0.4:.1f}" fill="#FBE4D8" opacity="{0.25 + i % 4 * 0.15:.2f}"/>'
    body += '<path d="M884,84 a38,38 0 1 0 34,56 a31,31 0 1 1 -34,-56z" fill="#FBE4D8" opacity=".9"/>'
    for i, (value, label) in enumerate(figures):
        y = 136 + i * 92
        body += text(36, y, f"{value:,}", 46, weight=700) + text(36, y + 27, label, 18, "#DFB6B2")

    w, h = TILE
    left, top = 520, 178
    days = [(c, r, day["contributionCount"]) for c, week in enumerate(weeks) for r, day in enumerate(week)]
    for c, r, count in sorted(days, key=lambda d: (d[0] + d[1], d[0])):
        x, y = left + (c - r) * w, top + (c + r) * h
        corners = [(x, y), (x + w, y + h), (x, y + 2 * h), (x - w, y + h)]
        body += polygon(corners, "#2B124C", ' stroke="#854F6C" stroke-opacity=".5"')
        if count:
            body += building(x, y, 24 + 112 * (count / peak) ** 0.5, c * 7 + r + 1)
        elif (c * 5 + r * 3) % 4 == 0:
            body += tree(x, y)
    for c in range(0, len(weeks), 3):
        day = date.fromisoformat(weeks[c][0]["date"])
        body += text(left + (c - 7) * w - 8, top + (c + 7) * h + 24, f"{day:%d %b}", 15, "#DFB6B2", anchor="end")
    body += text(36, 438, "One building = one active day", 16, "#DFB6B2")
    body += text(36, 462, "Taller = more contributions", 16, "#DFB6B2")
    body += text(36, 512, "Latest: " + "  ·  ".join(r["name"] for r in repos[:2]), 17, weight=600)
    return card(536, "GitHub activity drawn as a city at night", body)


def languages_card(repos: list[dict]) -> str:
    """Average the share of each language per project, so one big project does not hide the others."""
    shares: dict[str, float] = {}
    counted = 0
    for repo in repos:
        edges = repo["languages"]["edges"]
        total = sum(e["size"] for e in edges)
        if not total:
            continue
        counted += 1
        for edge in edges:
            name = edge["node"]["name"]
            shares[name] = shares.get(name, 0) + edge["size"] / total
    ranked = sorted(((n, s / counted) for n, s in shares.items()), key=lambda item: -item[1])
    top = ranked[:6]
    rest = 1 - sum(s for _, s in top)
    if rest >= 0.005:
        top.append(("Other", rest))

    body = text(36, 51, "Languages I use", 22, weight=700)
    body += text(964, 51, f"Average share across {counted} public projects", 16, "#DFB6B2", anchor="end")
    body += '<clipPath id="bar"><rect x="36" y="78" width="928" height="26" rx="13"/></clipPath><g clip-path="url(#bar)">'
    x = 36.0
    for (_, share), color in zip(top, COLORS):
        width = 928 * share
        body += f'<rect x="{x:.1f}" y="78" width="{max(0, width - 2):.1f}" height="26" fill="{color}"/>'
        x += width
    body += "</g>"
    for i, ((name, share), color) in enumerate(zip(top, COLORS)):
        cx, cy = 36 + (i % 4) * 236, 144 + (i // 4) * 38
        body += f'<circle cx="{cx + 7}" cy="{cy - 6}" r="7" fill="{color}"/>'
        body += text(cx + 24, cy, f"{name}  {share:.0%}", 18, weight=600)
    return card(210, "Languages used across public projects", body)


def main() -> None:
    login, folder = sys.argv[1], Path(sys.argv[2])
    user = fetch(login, os.environ["GITHUB_TOKEN"])
    repos = [r for r in user["repositories"]["nodes"] if r["name"].lower() != login.lower()]
    if not repos:
        raise SystemExit("No public project found")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "activity.svg").write_text(activity_card(user, repos), encoding="utf-8")
    (folder / "languages.svg").write_text(languages_card(repos), encoding="utf-8")


if __name__ == "__main__":
    main()
