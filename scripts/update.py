"""Redraws the contribution graph and the "last worked on" line. Runs daily from GitHub Actions."""
import json, os, re, sys, urllib.request
from datetime import date
from html import escape
from pathlib import Path

USER = "AryanKanani"
WEEKS = 26
# Show my own copy of a team project instead of the original.
SHOW_AS = {"DHR2206/Pixel_Alchemists_PS01": "AryanKanani/speckless-image-restoration"}
ROOT = Path(__file__).resolve().parent.parent
THEMES = {
    "dark": (["#22241f", "#4c5540", "#75835f", "#9fad83", "#c8d7ab"], "#8d9184"),
    "light": (["#e7e7de", "#b9c49f", "#8fa06b", "#677a3f", "#465723"], "#6b6e62"),
}
QUERY = """query($user:String!){user(login:$user){contributionsCollection{
  contributionCalendar{weeks{contributionDays{date weekday contributionLevel}}}
  commitContributionsByRepository(maxRepositories:50){repository{nameWithOwner isPrivate}
    contributions(first:1,orderBy:{field:OCCURRED_AT,direction:DESC}){nodes{occurredAt}}}}}}"""


def fetch():
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"user": USER}}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-readme"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub returned an error: {body['errors']}")
    return body["data"]["user"]["contributionsCollection"]


# GitHub picks the shade, so this graph always matches the one on the profile.
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]


def graph(weeks, colours, label):
    cells, months, previous, last_label = [], [], None, -9
    for column, week in enumerate(weeks):
        month = date.fromisoformat(week["contributionDays"][0]["date"]).strftime("%b")
        if month != previous and column - last_label > 2:
            months.append(f'<text x="{column * 32 + 4}" y="14">{month}</text>')
            last_label = column
        previous = month
        for day in week["contributionDays"]:
            step = LEVELS.index(day["contributionLevel"])
            extra = f' class="on" style="animation-delay:{column * 0.12:.2f}s"' if step else ""
            cells.append(f'<rect x="{column * 32 + 4}" y="{day["weekday"] * 32 + 24}" width="26" height="26" rx="4" fill="{colours[step]}"{extra}/>')
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 250" role="img" aria-label="Contributions over the last six months">'
        "<style>.on{animation:p 6s ease-in-out infinite}@keyframes p{0%,24%,100%{opacity:1}12%{opacity:.35}}"
        "@media(prefers-reduced-motion:reduce){.on{animation:none}}"
        f"text{{font:15px ui-monospace,Consolas,Menlo,monospace;fill:{label}}}</style>" + "".join(months + cells) + "</svg>\n"
    )


def last_worked_on(repositories):
    latest = max(
        ((r["contributions"]["nodes"][0]["occurredAt"][:10], r["repository"]["nameWithOwner"]) for r in repositories
         if not r["repository"]["isPrivate"] and r["repository"]["nameWithOwner"] != f"{USER}/{USER}"),
        default=None,
    )
    if not latest:
        return None
    day, name = date.fromisoformat(latest[0]), SHOW_AS.get(latest[1], latest[1])
    return f'last worked on <a href="https://github.com/{escape(name)}">{escape(name.split("/")[1])}</a>, {day.day} {day:%b %Y}'


def main():
    data = fetch()
    weeks = data["contributionCalendar"]["weeks"][-WEEKS:]
    for theme, (colours, label) in THEMES.items():
        (ROOT / "assets" / f"graph-{theme}.svg").write_text(graph(weeks, colours, label), encoding="utf-8", newline="\n")
    line = last_worked_on(data["commitContributionsByRepository"])
    if line:
        readme = ROOT / "README.md"
        text, found = re.subn(r"(<!--last-->).*?(<!--/last-->)", lambda m: m[1] + line + m[2], readme.read_text(encoding="utf-8"), flags=re.S)
        if not found:
            sys.exit("README.md has lost its <!--last--> markers")
        readme.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
