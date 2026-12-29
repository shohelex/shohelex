"""Draw the contribution streak card from GitHub's own contribution calendar.

Run by .github/workflows/update-streak.yml every half hour. The card is saved on the separate
"streak" branch, because work outside the main branch doesn't count as a contribution: updating
the card can never lengthen the streak it shows.
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from update_papers import ACCENT, BOLD, FAINT, SANS

ACCOUNT = "shohelex"
DHAKA = timezone(timedelta(hours=6))
WIDTH, HEIGHT = 880, 170
LABEL, FLAME = "#36363b", "#a82a2a"
QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) { contributionsCollection(from: $from, to: $to) {
    contributionCalendar { weeks { contributionDays { date contributionCount } } } } } }"""
FIRST_YEAR = 2020


def ask(year, token):
    variables = {"login": ACCOUNT, "from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"}
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "User-Agent": ACCOUNT, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise ValueError(answer["errors"][0].get("message", "unknown error"))
    weeks = answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {date.fromisoformat(day["date"]): day["contributionCount"] for week in weeks for day in week["contributionDays"]}


def summarise(days, today):
    """Return the total, the current streak and the longest streak. A streak is (length, first day, last day)."""
    active = sorted(day for day, count in days.items() if count)
    if not active:
        return {"total": 0, "since": None, "current": (0, None, None), "longest": (0, None, None)}
    runs = []
    for day in active:
        if runs and day - runs[-1][1] == timedelta(days=1):
            runs[-1][1] = day
        else:
            runs.append([day, day])
    streaks = [((last - first).days + 1, first, last) for first, last in runs]
    # Today may still be empty, so a streak that reached yesterday is not broken yet.
    alive = streaks[-1][2] >= today - timedelta(days=1)
    return {
        "total": sum(days.values()),
        "since": active[0],
        "current": streaks[-1] if alive else (0, None, None),
        "longest": max(streaks, key=lambda streak: (streak[0], streak[2])),
    }


def show(day, year=False):
    return f"{day:%b} {day.day}" + (f", {day.year}" if year else "")


def span(streak, today):
    _, first, last = streak
    if not first:
        return "Starts with your next contribution"
    old = first.year != today.year or last.year != today.year
    return show(first, old) if first == last else f"{show(first, old)} – {show(last, old)}"


def text(x, y, size, colour, words, weight=400):
    return (
        f'<text x="{x}" y="{y}" text-anchor="middle" font-family="{SANS}" font-size="{size}" '
        f'font-weight="{weight}" fill="{colour}">{words}</text>'
    )


def card(stats, today):
    left, middle, right = WIDTH / 6, WIDTH / 2, WIDTH * 5 / 6
    since = f"{show(stats['since'], True)} – Present" if stats["since"] else "No contributions yet"
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">',
        f'<rect x=".5" y=".5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="14" fill="#ffffff" stroke="#dcdcdf"/>',
        f'<path d="M{WIDTH / 3:.1f} 22V148M{WIDTH * 2 / 3:.1f} 22V148" stroke="#dcdcdf"/>',
        text(left, 67, 28, BOLD, f"{stats['total']:,}", 700),
        text(left, 103, 14, LABEL, "Total Contributions"),
        text(left, 134, 12, FAINT, since),
        f'<circle cx="{middle}" cy="60" r="40" fill="none" stroke="{ACCENT}" stroke-width="5"/>',
        # A white edge lifts the flame off the ring.
        f'<path transform="translate({middle} 8)" d="M1 0C2 7 10 10 10 19A10 10 0 0 1-10 19C-10 14-7 12-6 8C-4 10-3 11-3 13C0 10 1 5 1 0Z" '
        f'fill="{FLAME}" stroke="#ffffff" stroke-width="5" stroke-linejoin="round" paint-order="stroke"/>',
        f'<path transform="translate({middle} 8)" d="M0 16C1 19 4 20 4 23A4 4 0 0 1-4 23C-4 20-1 19 0 16Z" fill="#ffffff"/>',
        text(middle, 70, 28, BOLD, stats["current"][0], 700),
        text(middle, 124, 14, BOLD, "Current Streak", 700),
        text(middle, 150, 12, FAINT, span(stats["current"], today)),
        text(right, 67, 28, BOLD, stats["longest"][0], 700),
        text(right, 103, 14, LABEL, "Longest Streak"),
        text(right, 134, 12, FAINT, span(stats["longest"], today)),
        "</svg>\n",
    ])


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is missing, so the card was not drawn.")
    today = datetime.now(DHAKA).date()
    days = {}
    try:
        for year in range(FIRST_YEAR, today.year + 1):
            days.update(ask(year, token))
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"GitHub did not answer, so the card was not changed: {error}")
    stats = summarise(days, today)
    target = Path(sys.argv[1] if len(sys.argv) > 1 else "streak.svg")
    target.write_text(card(stats, today), encoding="utf-8", newline="\n")
    print(f"Total {stats['total']}, current {stats['current'][0]}, longest {stats['longest'][0]}")


if __name__ == "__main__":
    main()
