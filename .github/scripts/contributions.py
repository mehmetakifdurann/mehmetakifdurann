"""Render the GitHub contribution calendar as static light/dark SVGs.

Usage: python contributions.py <login> <out_dir>
       python contributions.py --self-test
"""
import datetime
import json
import os
import re
import sys
import urllib.request

LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
THEMES = {
    "light": {"cells": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"], "text": "#57606a"},
    "dark": {"cells": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"], "text": "#8b949e"},
}
CELL, GAP, LEFT, TOP = 11, 3, 30, 20
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def fetch(login):
    # Same calendar the profile page renders, so private contributions are counted
    # (GITHUB_TOKEN's GraphQL view only sees public ones).
    req = urllib.request.Request(f"https://github.com/users/{login}/contributions",
                                 headers={"User-Agent": "contribution-graph"})
    with urllib.request.urlopen(req) as resp:
        return parse(resp.read().decode())


def parse(html):
    counts = {}
    for tip_for, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        m = re.match(r"\s*(\d+)", text)
        counts[tip_for] = int(m.group(1)) if m else 0
    days = []
    for td in re.findall(r"<td[^>]*ContributionCalendar-day[^>]*>", html):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', td))
        if "data-date" not in attrs:
            continue
        date = datetime.date.fromisoformat(attrs["data-date"])
        days.append({"date": attrs["data-date"], "contributionCount": counts.get(attrs.get("id"), 0),
                     "contributionLevel": LEVELS[int(attrs.get("data-level", 0))],
                     "weekday": (date.weekday() + 1) % 7})  # Sunday = 0, like GitHub
    days.sort(key=lambda d: d["date"])
    if len(days) < 300:
        raise SystemExit(f"Only parsed {len(days)} days; GitHub markup probably changed")
    weeks = []
    for d in days:
        if not weeks or d["weekday"] == 0:
            weeks.append({"contributionDays": []})
        weeks[-1]["contributionDays"].append(d)
    m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    total = int(m.group(1).replace(",", "")) if m else sum(d["contributionCount"] for d in days)
    return {"totalContributions": total, "weeks": weeks}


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
        # label a month only if it spans 3+ columns, so neighbouring labels never overlap
        if month != last_month and x < len(weeks) - 2 and int(weeks[x + 2]["contributionDays"][0]["date"][5:7]) == month:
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
               f'{cal["totalContributions"]:,} contributions in the last year</text>')
    lx = width - 4 - 5 * step - 28
    out.append(f'<text x="{lx - 26}" y="{height - 4}" fill="{text}" {font}>Less</text>')
    for i, c in enumerate(colors):
        out.append(f'<rect x="{lx + i * step}" y="{height - 4 - CELL + 1}" width="{CELL}" height="{CELL}" rx="2" fill="{c}"/>')
    out.append(f'<text x="{lx + 5 * step + 2}" y="{height - 4}" fill="{text}" {font}>More</text>')
    out.append("</svg>")
    return "\n".join(out)


def self_test():
    start = datetime.date(2025, 11, 30)  # a Sunday
    cells = []
    for i in range(371):
        d = start + datetime.timedelta(i)
        cid = f"contribution-day-component-{i % 7}-{i // 7}"
        cells.append(f'<td tabindex="0" data-ix="{i // 7}" style="width: 10px" data-date="{d}" id="{cid}" '
                     f'data-level="{i % 5}" role="gridcell" class="ContributionCalendar-day"></td>'
                     f'<tool-tip id="t{i}" for="{cid}" popover="manual" class="sr-only">'
                     f'{"No contributions" if i % 5 == 0 else f"{i % 5} contributions"} on a day.</tool-tip>')
    html = '<h2 class="f4">\n  1,208\n  contributions\n    in the last year\n</h2>' + "".join(cells)
    cal = parse(html)
    assert cal["totalContributions"] == 1208
    assert len(cal["weeks"]) == 53 and cal["weeks"][0]["contributionDays"][0]["weekday"] == 0
    assert cal["weeks"][0]["contributionDays"][3]["contributionCount"] == 3
    svg = render(cal, "dark")
    import xml.etree.ElementTree as ET
    assert len(ET.fromstring(svg).findall("{http://www.w3.org/2000/svg}rect")) == 371 + 5
    print("ok")
    return svg


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        sys.exit()
    login, out_dir = sys.argv[1], sys.argv[2]
    cal = fetch(login)
    os.makedirs(out_dir, exist_ok=True)
    for theme, name in (("light", "contributions.svg"), ("dark", "contributions-dark.svg")):
        with open(os.path.join(out_dir, name), "w") as f:
            f.write(render(cal, theme))
