"""Builds the stats, streak and graph SVGs. Exits on any API error, keeping the old files."""
import json, os, sys, urllib.request
from datetime import date
from html import escape

USER = "kmanjunathswamy"
NAVY, CARD, CYAN, TEAL, TEXT, MUTED = "#0A1120", "#111C30", "#22D3EE", "#2DD4BF", "#F1F7FB", "#9DB0C6"
QUERY = """query($u:String!){user(login:$u){
 contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions
  contributionCalendar{totalContributions weeks{contributionDays{contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount nodes{name
  languages(first:10){edges{size node{name}}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"})
    body = json.load(urllib.request.urlopen(req, timeout=30))
    if body.get("errors"):
        sys.exit(str(body["errors"]))
    return body["data"]["user"]


def text(x, y, value, size, fill=TEXT, weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}">'
            f'{escape(str(value))}</text>')


def card(height, label, parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" '
            f'font-family="Segoe UI,Helvetica,Arial,sans-serif" role="img" aria-label="{label}">'
            f'<rect width="900" height="{height}" rx="16" fill="{CARD}"/>' + "".join(parts) + "</svg>")


def numbers(items):
    out = []
    for i, (value, label) in enumerate(items):
        x = 36 + i * 216
        out += [text(x, 72, value, 38, CYAN, 800), text(x, 100, label, 17, MUTED)]
    return out


def streaks(days):
    longest = run = 0
    for n in days:
        run = run + 1 if n else 0
        longest = max(longest, run)
    # A day with no contributions yet does not break the current streak.
    tail = days[:-1] if days and not days[-1] else days
    current = 0
    for n in reversed(tail):
        if not n:
            break
        current += 1
    return current, longest


def render(user):
    col = user["contributionsCollection"]
    cal = col["contributionCalendar"]
    weeks = [[d["contributionCount"] for d in w["contributionDays"]] for w in cal["weeks"]]
    days = [n for w in weeks for n in w]
    stamp = f"Updated {date.today().isoformat()} · last 12 months"

    sizes = {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"] != USER:
            for e in repo["languages"]["edges"]:
                sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    total = sum(sizes.values()) or 1
    stats = numbers([(cal["totalContributions"], "contributions"), (col["totalCommitContributions"], "commits"),
                     (col["totalPullRequestContributions"], "pull requests"),
                     (user["repositories"]["totalCount"], "public repositories")])
    stats.append(text(36, 138, "Most used languages by code size in public repositories", 15, MUTED))
    x = 36.0
    for i, (name, size) in enumerate(sorted(sizes.items(), key=lambda kv: -kv[1])[:4]):
        color = [CYAN, TEAL, TEXT, MUTED][i]
        width = 828 * size / total
        stats.append(f'<rect x="{x:.1f}" y="152" width="{width:.1f}" height="12" fill="{color}"/>')
        x += width
        stats.append(f'<circle cx="{42 + i * 216}" cy="194" r="6" fill="{color}"/>')
        stats.append(text(56 + i * 216, 200, f"{name} {100 * size / total:.1f}%", 17))
    stats.append(text(36, 232, stamp, 13, MUTED))

    current, longest = streaks(days)
    streak = numbers([(current, "day current streak"), (longest, "day longest streak"),
                      (sum(1 for n in days if n), "active days")])
    streak.append(text(36, 130, stamp, 13, MUTED))

    totals = [sum(w) for w in weeks]
    peak = max(totals, default=0)
    step = 828 / max(len(totals) - 1, 1)
    points = " ".join(f"{36 + i * step:.1f},{190 - 120 * n / (peak or 1):.1f}" for i, n in enumerate(totals))
    graph = [text(36, 40, "Contributions per week", 20, TEXT, 700), text(690, 40, f"Peak week: {peak}", 15, MUTED)]
    if len(totals) > 1:
        graph.append(f'<polygon points="36,190 {points} 864,190" fill="{CYAN}" opacity=".15"/>')
        graph.append(f'<polyline points="{points}" fill="none" stroke="{TEAL}" stroke-width="3"/>')
    graph.append(text(36, 220, stamp, 13, MUTED))
    return {"stats": card(250, "GitHub statistics", stats),
            "streak": card(150, "Contribution streak", streak),
            "graph": card(240, "Weekly contribution graph", graph)}


if __name__ == "__main__":
    for name, svg in render(fetch()).items():
        with open(f"assets/{name}.svg", "w", encoding="utf-8") as f:
            f.write(svg)
