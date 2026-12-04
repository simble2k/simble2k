"""Generate custom GitHub activity and language breakdown SVGs for simble2k."""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "simble2k")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
      }
    }
    repositories(first: 100, ownerAffiliations: [OWNER, COLLABORATOR], isFork: false) {
      totalCount
      nodes {
        name
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
  }
}
"""

FALLBACK_COLORS = {
    "Python": "#3572A5",
    "C++": "#f34b7d",
    "Kotlin": "#A97BFF",
    "TypeScript": "#3178c6",
    "JavaScript": "#f1e05a",
    "C": "#555555",
    "HTML": "#e34c26",
    "CSS": "#663399",
}


def fetch_github_data() -> dict:
    """Query the GitHub GraphQL API for user contributions and repository languages."""
    if not TOKEN:
        raise RuntimeError("Missing GH_TOKEN or GITHUB_TOKEN environment variable.")

    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "simble2k-profile-stats",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def escape_xml(text: str) -> str:
    """Escape characters unsafe in XML/SVG text nodes."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_stats_svg(user: dict) -> str:
    """Render the GitHub Activity card SVG."""
    contrib = user["contributionsCollection"]
    total_contrib = contrib["contributionCalendar"]["totalContributions"]
    prs = contrib["totalPullRequestContributions"]
    issues = contrib["totalIssueContributions"]
    repo_count = user["repositories"]["totalCount"]

    rows = [
        ("Contributions (12m)", f"{total_contrib:,}", "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm1 5v5.2l3.6 2.1-.8 1.3L11.5 13V7H13Z"),
        ("Pull Requests", f"{prs:,}", "M6 3a3 3 0 1 0 1 5.83v6.34a3.001 3.001 0 1 0 2 0V8.83A3.001 3.001 0 0 0 6 3Zm12 10.17V9a4 4 0 0 0-4-4h-1.17l1.59-1.59L13 2l-4 4 4 4 1.41-1.41L12.83 7H14a2 2 0 0 1 2 2v4.17a3.001 3.001 0 1 0 2 0Z"),
        ("Issues Opened", f"{issues:,}", "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm0 18a8 8 0 1 1 0-16 8 8 0 0 1 0 16Zm-1-13h2v6h-2V7Zm0 8h2v2h-2v-2Z"),
        ("Active Repositories", f"{repo_count:,}", "M4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Zm1 2v14h14V5H5Zm2 3h10v2H7V8Zm0 4h7v2H7v-2Z"),
    ]

    row_svg = []
    start_y = 66
    for idx, (label, value, icon_path) in enumerate(rows):
        y = start_y + idx * 28
        row_svg.append(
            f'<g transform="translate(24, {y})">'
            f'<svg width="16" height="16" viewBox="0 0 24 24" y="-12">'
            f'<path fill="#58A6FF" d="{icon_path}"/></svg>'
            f'<text x="26" y="0" class="label">{escape_xml(label)}</text>'
            f'<text x="392" y="0" text-anchor="end" class="value">{escape_xml(value)}</text>'
            f"</g>"
        )

    return f"""<svg width="440" height="178" viewBox="0 0 440 178" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub Activity for {escape_xml(USERNAME)}">
  <style>
    .title {{ font: 600 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #E6EDF3; }}
    .sub {{ font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #8B949E; }}
    .label {{ font: 500 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #C9D1D9; }}
    .value {{ font: 700 13px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #58A6FF; }}
  </style>
  <rect x="0.5" y="0.5" width="439" height="177" rx="10" fill="#0D1117" stroke="#30363D"/>
  <text x="24" y="34" class="title">GitHub Activity</text>
  <text x="416" y="34" text-anchor="end" class="sub">@{escape_xml(USERNAME)}</text>
  <line x1="24" y1="45" x2="416" y2="45" stroke="#21262D"/>
  {"".join(row_svg)}
</svg>
"""


def render_langs_svg(user: dict) -> str:
    """Render the Top Languages card SVG across owned and collaborated repositories."""
    totals: dict[str, int] = {}
    colors: dict[str, str] = {}

    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            size = edge["size"]
            if name in {"TeX", "Jupyter Notebook"}:
                continue
            totals[name] = totals.get(name, 0) + size
            colors[name] = edge["node"]["color"] or FALLBACK_COLORS.get(name, "#8B949E")

    sorted_langs = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:6]
    grand_total = sum(size for _, size in sorted_langs) or 1

    bar_width = 392.0
    x_offset = 0.0
    bar_segments = []
    for idx, (name, size) in enumerate(sorted_langs):
        seg_w = (size / grand_total) * bar_width
        if idx == len(sorted_langs) - 1:
            seg_w = max(0.0, bar_width - x_offset)
        bar_segments.append(
            f'<rect x="{x_offset:.2f}" y="0" width="{seg_w:.2f}" height="10" fill="{colors[name]}"/>'
        )
        x_offset += seg_w

    legend_items = []
    for idx, (name, size) in enumerate(sorted_langs):
        pct = (size / grand_total) * 100
        col = idx % 2
        row = idx // 2
        lx = 24 + col * 202
        ly = 98 + row * 26
        legend_items.append(
            f'<g transform="translate({lx}, {ly})">'
            f'<circle cx="5" cy="-4" r="4.5" fill="{colors[name]}"/>'
            f'<text x="16" y="0" class="label">{escape_xml(name)}</text>'
            f'<text x="184" y="0" text-anchor="end" class="pct">{pct:.1f}%</text>'
            f"</g>"
        )

    return f"""<svg width="440" height="178" viewBox="0 0 440 178" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Top Languages for {escape_xml(USERNAME)}">
  <style>
    .title {{ font: 600 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #E6EDF3; }}
    .sub {{ font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #8B949E; }}
    .label {{ font: 500 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #C9D1D9; }}
    .pct {{ font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: #8B949E; }}
  </style>
  <defs>
    <clipPath id="bar-clip">
      <rect x="0" y="0" width="392" height="10" rx="5"/>
    </clipPath>
  </defs>
  <rect x="0.5" y="0.5" width="439" height="177" rx="10" fill="#0D1117" stroke="#30363D"/>
  <text x="24" y="34" class="title">Top Languages</text>
  <text x="416" y="34" text-anchor="end" class="sub">by codebase</text>
  <line x1="24" y1="45" x2="416" y2="45" stroke="#21262D"/>
  <g transform="translate(24, 62)" clip-path="url(#bar-clip)">
    {"".join(bar_segments)}
  </g>
  {"".join(legend_items)}
</svg>
"""


def main() -> None:
    """Fetch stats and write updated SVGs to assets/."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    user = fetch_github_data()
    (ASSETS_DIR / "stats.svg").write_text(render_stats_svg(user), encoding="utf-8")
    (ASSETS_DIR / "langs.svg").write_text(render_langs_svg(user), encoding="utf-8")
    print(f"Generated stats.svg and langs.svg for @{USERNAME}")


if __name__ == "__main__":
    main()
