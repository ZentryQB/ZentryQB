"""Generate theme-aware GitHub Overview SVG cards (dark & light) using only public profile data."""
from __future__ import annotations

import datetime as dt
import json
import os
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER") or os.environ.get("GITHUB_USER") or "ZentryQB"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = Path(os.environ.get("OUT_DIR", "dist"))


def fetch_public_stats(username: str, token: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        followers { totalCount }
        repositories(first: 100, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazerCount
            isFork
          }
        }
        contributionsCollection {
          contributionCalendar {
            totalContributions
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "ZentryQB-profile-stats",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request("https://api.github.com/graphql", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    user = data["data"]["user"]
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    years = max(1, (now - created).days // 365)
    repos = user["repositories"]["totalCount"]
    total_stars = sum(n["stargazerCount"] for n in user["repositories"]["nodes"])
    contributions = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    followers = user["followers"]["totalCount"]

    return {
        "username": username,
        "since": created.strftime("%b %Y"),
        "years": years,
        "public_repos": repos,
        "stars": total_stars,
        "contributions": contributions,
        "followers": followers,
        "updated": now.strftime("%b %d, %Y"),
    }


def render_svg(stats: dict, theme: str) -> str:
    if theme == "dark":
        c = {
            "bg": "#0B1120",
            "card_bg": "#0F172A",
            "border": "#1E293B",
            "title": "#818CF8",
            "label": "#94A3B8",
            "value": "#F8FAFC",
            "accent": "#22D3EE",
            "accent2": "#6366F1",
            "muted": "#64748B",
            "glow_opacity": "0.14",
        }
    else:
        c = {
            "bg": "#FFFFFF",
            "card_bg": "#F8FAFC",
            "border": "#CBD5E1",
            "title": "#4F46E5",
            "label": "#475569",
            "value": "#0F172A",
            "accent": "#0891B2",
            "accent2": "#4F46E5",
            "muted": "#64748B",
            "glow_opacity": "0.08",
        }

    metrics = [
        ("Contributions (1Y)", f"{stats['contributions']:,}", c["accent"]),
        ("Public Repos", f"{stats['public_repos']:,}", c["accent2"]),
        ("Member Since", stats["since"], c["accent"]),
        ("Years on GitHub", f"{stats['years']}+", c["accent2"]),
    ]

    tiles = []
    positions = [(24, 62), (242, 62), (24, 126), (242, 126)]
    for (label, value, dot_color), (x, y) in zip(metrics, positions):
        tiles.append(
            f"""
    <g transform="translate({x}, {y})">
      <rect width="204" height="52" rx="10" fill="{c['card_bg']}" stroke="{c['border']}" stroke-width="1"/>
      <circle cx="16" cy="20" r="3.2" fill="{dot_color}"/>
      <text x="26" y="23.5" fill="{c['label']}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="11.5" font-weight="500">{label}</text>
      <text x="16" y="42" fill="{c['value']}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="16" font-weight="700" letter-spacing="-0.2">{value}</text>
    </g>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="470" height="196" viewBox="0 0 470 196" fill="none">
  <defs>
    <radialGradient id="glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(80 0) scale(260 120)">
      <stop offset="0%" stop-color="{c['accent2']}" stop-opacity="{c['glow_opacity']}"/>
      <stop offset="100%" stop-color="{c['accent2']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accentLine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{c['accent2']}"/>
      <stop offset="100%" stop-color="{c['accent']}"/>
    </linearGradient>
    <clipPath id="clip">
      <rect width="470" height="196" rx="14"/>
    </clipPath>
  </defs>
  <g clip-path="url(#clip)">
    <rect width="470" height="196" fill="{c['bg']}"/>
    <rect width="470" height="196" fill="url(#glow)"/>
    <rect x="0" y="0" width="470" height="2.5" fill="url(#accentLine)" opacity="0.9"/>

    <text x="24" y="34" fill="{c['title']}" font-family="ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif" font-size="15.5" font-weight="700" letter-spacing="-0.2">GitHub Overview</text>
    <text x="446" y="33" text-anchor="end" fill="{c['muted']}" font-family="ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace" font-size="10.5">@{stats['username']}</text>
    <line x1="24" y1="47" x2="446" y2="47" stroke="{c['border']}" stroke-width="1"/>
    {''.join(tiles)}
  </g>
  <rect x="0.6" y="0.6" width="468.8" height="194.8" rx="13.4" stroke="{c['border']}" stroke-width="1.2"/>
</svg>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stats = fetch_public_stats(USERNAME, TOKEN)
    for theme in ("dark", "light"):
        svg = render_svg(stats, theme)
        (OUT_DIR / f"github-stats-{theme}.svg").write_text(svg, encoding="utf-8")
    print(f"Generated stats SVGs for {USERNAME}: {stats}")


if __name__ == "__main__":
    main()
