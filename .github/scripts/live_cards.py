"""Draw the live cards of the profile from public GitHub data.

Usage: GITHUB_TOKEN=... python live_cards.py <login> <output folder>
Writes languages.svg and city.json (the data of the 3D city, see .github/city). Standard library only.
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

MAX_BUILDINGS = 24
FONT = "font-family=\"Poppins,'Segoe UI',Helvetica,Arial,sans-serif\""
COLORS = ["#FBE4D8", "#F2A9C4", "#C79BE8", "#E58FB0", "#B9A3F5", "#F7C59F", "#854F6C"]
DEFS = """<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#190019"/><stop offset=".55" stop-color="#2B124C"/><stop offset="1" stop-color="#522B5B"/></linearGradient>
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


def city_data(user: dict, repos: list[dict]) -> dict:
    """What the 3D city needs: a few figures and the active days, the oldest first."""
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    active = [{"date": d["date"], "count": d["contributionCount"]} for d in days if d["contributionCount"]]
    return {
        "contributions": calendar["totalContributions"],
        "projects": len(repos),
        "languages": len({e["node"]["name"] for r in repos for e in r["languages"]["edges"]}),
        "updated": f"{date.today():%d %b %Y}",
        "days": active[-MAX_BUILDINGS:],
    }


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
    (folder / "city.json").write_text(json.dumps(city_data(user, repos)), encoding="utf-8")
    (folder / "languages.svg").write_text(languages_card(repos), encoding="utf-8")


if __name__ == "__main__":
    main()
