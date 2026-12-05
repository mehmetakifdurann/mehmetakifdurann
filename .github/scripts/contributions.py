"""Render the GitHub contribution calendar as static light/dark SVGs.

Usage: GITHUB_TOKEN=... python contributions.py <login> <out_dir>
       python contributions.py --self-test
"""
import datetime
import json
import os
import sys
import urllib.request

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays {
    date contributionCount contributionLevel weekday } } } } } }"""

LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
THEMES = {
    "light": {"cells": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"], "text": "#57606a"},
    "dark": {"cells": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"], "text": "#8b949e"},
}
CELL, GAP, LEFT, TOP = 11, 3, 30, 20
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        body = json.load(resp)
    if "errors" in body:
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def render(cal, theme):
    colors, text = THEMES[theme]["cells"], THEMES[theme]["text"]
    step = CELL + GAP
    weeks = cal["weeks"]
    width = LEFT + len(weeks) * step + 4
    height = TOP + 7 * step + 22
    font = 'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="10"'
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    last_month = None
    for x, week in enumerate(weeks):
        days = week["contributionDays"]
        month = int(days[0]["date"][5:7])
        # label a month at its first full week, skipping a cramped label in the first column
        if month != last_month and x < len(weeks) - 2 and (x > 0 or days[0]["weekday"] == 0):
            out.append(f'<text x="{LEFT + x * step}" y="12" fill="{text}" {font}>{MONTHS[month - 1]}</text>')
        last_month = month
        for d in days:
            fill = colors[LEVELS.index(d["contributionLevel"])]
            out.append(
                f'<rect x="{LEFT + x * step}" y="{TOP + d["weekday"] * step}" width="{CELL}" height="{CELL}" '
                f'rx="2" fill="{fill}"><title>{d["contributionCount"]} on {d["date"]}</title></rect>'
            )
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(f'<text x="0" y="{TOP + row * step + 9}" fill="{text}" {font}>{name}</text>')
    out.append(f'<text x="{LEFT}" y="{height - 4}" fill="{text}" {font}>'
               f'{cal["totalContributions"]} contributions in the last year</text>')
    out.append("</svg>")
    return "\n".join(out)


def self_test():
    start = datetime.date(2025, 12, 7)  # a Sunday
    weeks = [{"contributionDays": [
        {"date": str(start + datetime.timedelta(w * 7 + d)), "contributionCount": (w + d) % 5,
         "contributionLevel": LEVELS[(w + d) % 5], "weekday": d} for d in range(7)]} for w in range(53)]
    svg = render({"totalContributions": 42, "weeks": weeks}, "dark")
    import xml.etree.ElementTree as ET
    root = ET.fromstring(svg)
    assert len(root.findall("{http://www.w3.org/2000/svg}rect")) == 53 * 7
    assert "42 contributions" in svg
    print("ok")
    return svg


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        sys.exit()
    login, out_dir = sys.argv[1], sys.argv[2]
    cal = fetch(login, os.environ["GITHUB_TOKEN"])
    os.makedirs(out_dir, exist_ok=True)
    for theme, name in (("light", "contributions.svg"), ("dark", "contributions-dark.svg")):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(render(cal, theme))
