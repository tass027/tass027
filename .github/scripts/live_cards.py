"""Draw the live cards of the profile from public GitHub data.

Usage: GITHUB_TOKEN=... python live_cards.py <login> <output folder>
Writes activity.svg and languages.svg. Standard library only.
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

FONT = "font-family=\"Poppins,'Segoe UI',Helvetica,Arial,sans-serif\""
COLORS = ["#FBE4D8", "#F2A9C4", "#C79BE8", "#E58FB0", "#B9A3F5", "#F7C59F", "#854F6C"]
DEFS = """<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#190019"/><stop offset=".55" stop-color="#2B124C"/><stop offset="1" stop-color="#522B5B"/></linearGradient>
<linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#DFB6B2" stop-opacity=".65"/><stop offset="1" stop-color="#854F6C" stop-opacity=".05"/></linearGradient>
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


def longest_streak(counts: list[int]) -> int:
    best = run = 0
    for count in counts:
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def activity_card(user: dict, repos: list[dict]) -> str:
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in calendar["weeks"]]
    counts = [d["contributionCount"] for week in weeks for d in week]
    totals = [sum(d["contributionCount"] for d in week) for week in weeks]
    figures = [
        (calendar["totalContributions"], "contributions"),
        (sum(1 for c in counts if c), "active days"),
        (longest_streak(counts), "days, best streak"),
        (len(repos), "public projects"),
    ]
    body = '<circle class="p" cx="42" cy="44" r="6" fill="#34d399"/>'
    body += text(58, 51, "Activity, last 12 months", 22, weight=700)
    body += text(964, 51, f"Updated {date.today():%d %b %Y}", 16, "#DFB6B2", anchor="end")
    for i, (value, label) in enumerate(figures):
        x = 36 + i * 240
        body += text(x, 116, f"{value:,}", 42, weight=700) + text(x, 144, label, 17, "#DFB6B2")

    left, right, top, bottom = 36, 964, 196, 300
    step = (right - left) / max(1, len(totals) - 1)
    peak = max(totals) or 1
    points = [(left + i * step, bottom - (bottom - top) * t / peak) for i, t in enumerate(totals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    body += f'<polygon points="{left},{bottom} {line} {right},{bottom}" fill="url(#area)"/>'
    body += f'<polyline points="{line}" fill="none" stroke="#FBE4D8" stroke-width="2.5" stroke-linejoin="round"/>'
    best = totals.index(max(totals))
    x, y = points[best]
    label_x = min(max(round(x), 100), 900)
    body += f'<circle class="p" cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#F2A9C4"/>'
    body += text(label_x, round(y - 14), f"Best week: {peak}", 16, "#FBE4D8", 600, "middle")
    previous, last_x = None, -100
    for i, week in enumerate(weeks):
        month = date.fromisoformat(week[0]["date"])
        x = left + i * step
        if month.month != previous and x - last_x > 60 and x < 940:
            body += text(round(x), 326, f"{month:%b}", 15, "#DFB6B2")
            last_x = x
        previous = month.month
    recent = "   ·   ".join(r["name"] for r in repos[:3])
    body += text(36, 366, "Last updated projects:", 17, "#DFB6B2") + text(226, 366, recent, 17, weight=600)
    return card(392, "GitHub activity over the last 12 months", body)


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
    if rest > 0.001:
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
