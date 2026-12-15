#!/usr/bin/env python3
"""Generate the contribution city from GitHub's public contribution calendar."""

from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
import re
import urllib.request
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "contribution-city.svg"
USERNAME = "sainaik0"
WIDTH = 600
HEIGHT = 560
START_X = 48
START_Y = 300
STEP_X = 10
STEP_Y = 25
CELL_W = 7
CELL_H = 14
COLORS = {
    0: "#0b2232",
    1: "#155e75",
    2: "#0891b2",
    3: "#22d3ee",
    4: "#a5f3fc",
}


def attr(attributes: str, name: str) -> str:
    match = re.search(rf'\b{re.escape(name)}="([^"]*)"', attributes)
    if not match:
        raise ValueError(f"Contribution calendar is missing {name!r}")
    return unescape(match.group(1))


def get_contributions(today: date) -> tuple[date, dict[date, tuple[int, int]]]:
    start = today - timedelta(days=364)
    request = urllib.request.Request(
        f"https://github.com/users/{USERNAME}/contributions",
        headers={"User-Agent": f"{USERNAME}-profile-art-generator"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        document = response.read().decode("utf-8")

    pattern = re.compile(
        r'<td\b([^>]*\bdata-date="([^"]+)"[^>]*)>.*?</td>\s*'
        r'<tool-tip\b([^>]*)>(.*?)</tool-tip>',
        re.DOTALL,
    )
    contributions: dict[date, tuple[int, int]] = {}
    for cell_attributes, day_text, tip_attributes, tooltip in pattern.findall(document):
        cell_id = attr(cell_attributes, "id")
        if attr(tip_attributes, "for") != cell_id:
            raise ValueError(f"Mismatched contribution tooltip for {day_text}")
        day = date.fromisoformat(day_text)
        if not start <= day <= today:
            continue

        label = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", tooltip))).strip()
        if label.startswith("No contributions"):
            count = 0
        else:
            count_match = re.search(r"(\d+)\s+contribution", label)
            if not count_match:
                raise ValueError(f"Could not read contribution count: {label!r}")
            count = int(count_match.group(1))
        level = int(attr(cell_attributes, "data-level"))
        contributions[day] = (count, level)

    expected_days = (today - start).days + 1
    missing = [
        start + timedelta(days=offset)
        for offset in range(expected_days)
        if start + timedelta(days=offset) not in contributions
    ]
    if missing:
        raise ValueError(
            "GitHub returned an incomplete contribution calendar; "
            f"missing {len(missing)} dates, including {missing[0]}"
        )
    return start, contributions


def streaks(start: date, end: date, contributions: dict[date, tuple[int, int]]) -> tuple[int, int]:
    active_days = 0
    best = current = 0
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        if contributions[day][0] > 0:
            active_days += 1
            current += 1
            best = max(best, current)
        else:
            current = 0
    return active_days, best


def city_cell(day: date, grid_start: date) -> tuple[int, int]:
    offset = (day - grid_start).days
    return offset // 7, offset % 7


def longest_empty_route(
    start: date, end: date, grid_start: date, contributions: dict[date, tuple[int, int]]
) -> list[date]:
    routes: list[list[date]] = []
    route: list[date] = []
    route_week = -1
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        week, _ = city_cell(day, grid_start)
        if contributions[day][0] == 0 and week == route_week:
            route.append(day)
        else:
            if route:
                routes.append(route)
            route = [day] if contributions[day][0] == 0 else []
            route_week = week
    if route:
        routes.append(route)
    if not routes:
        return []
    chosen = max(routes, key=lambda days: (len(days), days[-1]))
    return chosen[-7:]


def svg_text(x: int, y: int, value: str, size: int, color: str, weight: int = 400) -> str:
    return (
        f'<text x="{x}" y="{y}" fill="{color}" font-family="Inter,Segoe UI,Arial,sans-serif" '
        f'font-size="{size}" font-weight="{weight}">{escape(value)}</text>'
    )


def render(
    today: date,
    start: date,
    contributions: dict[date, tuple[int, int]],
) -> str:
    total = sum(count for count, _ in contributions.values())
    active_days, best_streak = streaks(start, today, contributions)
    grid_start = start - timedelta(days=(start.weekday() + 1) % 7)
    columns = ((today - grid_start).days // 7) + 1
    route = longest_empty_route(start, today, grid_start, contributions)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="{HEIGHT}" viewBox="0 0 600 {HEIGHT}" role="img" aria-labelledby="title description">',
        "<title id=\"title\">Sai Naik's contribution city</title>",
        "<desc id=\"description\">A 3D contribution calendar for the last 365 days. The animated fish swims only through zero-contribution days.</desc>",
        "<defs>",
        '<linearGradient id="background" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#07131f"/><stop offset=".55" stop-color="#0b2031"/><stop offset="1" stop-color="#10283a"/></linearGradient>',
        '<linearGradient id="panel" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#10293b"/><stop offset="1" stop-color="#0b1c2b"/></linearGradient>',
        '<filter id="glow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="3" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>',
        "</defs>",
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="28" fill="url(#background)"/>',
        '<circle cx="545" cy="50" r="88" fill="#22d3ee" opacity=".08"/>',
        '<circle cx="45" cy="530" r="100" fill="#22d3ee" opacity=".045"/>',
        svg_text(30, 36, "SAI NAIK  /  CONTRIBUTION CITY", 12, "#a5d9e7", 700),
        svg_text(30, 62, "A year of small things, built up.", 19, "#f2faff", 650),
        '<rect x="24" y="78" width="552" height="104" rx="18" fill="url(#panel)" stroke="#67e8f9" stroke-opacity=".2"/>',
        svg_text(44, 104, "THE LAST 365 DAYS", 10, "#9dc1d0", 700),
        svg_text(44, 154, f"{total:,}", 42, "#f2faff", 700),
        svg_text(44, 172, "contributions", 10, "#9dc1d0"),
        '<path d="M202 101V160" stroke="#67e8f9" stroke-opacity=".18"/>',
        svg_text(224, 135, f"{active_days}", 24, "#67e8f9", 700),
        svg_text(224, 158, "active days", 11, "#b2c7d4"),
        '<path d="M368 101V160" stroke="#67e8f9" stroke-opacity=".18"/>',
        svg_text(390, 135, f"{best_streak}", 24, "#67e8f9", 700),
        svg_text(390, 158, "best active-day streak", 11, "#b2c7d4"),
        svg_text(450, 172, f"Updated {today.isoformat()} UTC", 9, "#7795a8"),
        '<rect x="24" y="194" width="552" height="342" rx="18" fill="url(#panel)" stroke="#67e8f9" stroke-opacity=".2"/>',
        svg_text(44, 222, "THE CITY", 11, "#e4f7fc", 700),
        svg_text(126, 222, f"{columns} weeks · each tower is a day", 10, "#9dc1d0"),
    ]

    month_labels: set[tuple[int, str]] = set()
    for offset in range((today - start).days + 1):
        day = start + timedelta(days=offset)
        week, weekday = city_cell(day, grid_start)
        x = START_X + week * STEP_X
        y = START_Y + weekday * STEP_Y
        if day.day == 1 or day == start:
            month_labels.add((week, day.strftime("%b").upper()))

        count, level = contributions[day]
        if count == 0:
            parts.append(
                f'<rect x="{x}" y="{y}" width="{CELL_W}" height="{CELL_H}" rx="2.5" '
                'fill="#081724" stroke="#1b4358" stroke-width=".8"/>'
            )
        else:
            height = 5 + min(level, 4) * 5
            color = COLORS.get(level, COLORS[4])
            parts.extend(
                [
                    f'<path d="M{x} {y}h{CELL_W}l2 2v{CELL_H}l-2 -2z" fill="#071521" opacity=".9"/>',
                    f'<path d="M{x + CELL_W} {y}l2 2v{CELL_H}l-2 -2z" fill="#0b1d2b"/>',
                    f'<rect x="{x}" y="{y - height}" width="{CELL_W}" height="{height}" rx="2.5" fill="{color}"/>',
                    f'<path d="M{x + CELL_W} {y - height}l2 2v{height}l-2 -2z" fill="#0e7490"/>',
                    f'<path d="M{x} {y - height}h{CELL_W}l2 2h-{CELL_W}z" fill="#cffafe" opacity=".42"/>',
                ]
            )

    for week, label in sorted(month_labels):
        parts.append(svg_text(START_X + week * STEP_X, 270, label, 8, "#82aabd", 600))

    if route:
        points = []
        for day in route:
            week, weekday = city_cell(day, grid_start)
            points.append((START_X + week * STEP_X + CELL_W / 2, START_Y + weekday * STEP_Y + CELL_H / 2))
        route_path = " ".join(
            ("M" if index == 0 else "L") + f"{x:g},{y:g}"
            for index, (x, y) in enumerate(points)
        )
        fish_x, fish_y = points[0]
        parts.append(f'<path d="{route_path}" fill="none" stroke="#22d3ee" stroke-width="1.5" stroke-dasharray="2 4" opacity=".4"/>')
        fish = (
            '<g transform="translate(-7,-4)" filter="url(#glow)">'
            '<path d="M1 4C4 0 11 0 14 4C11 8 4 8 1 4Z" fill="#22d3ee"/>'
            '<path d="M2 4L-2 1V7Z" fill="#a5f3fc"/>'
            '<circle cx="11" cy="3" r="0.8" fill="#08202c"/>'
            "</g>"
        )
        if len(points) > 1:
            relative_path = " ".join(
                ("M" if index == 0 else "L")
                + f"{x - fish_x:g},{y - fish_y:g}"
                for index, (x, y) in enumerate(points)
            )
            parts.append(
                f'<g transform="translate({fish_x:g} {fish_y:g})">'
                f'<animateMotion dur="12s" repeatCount="indefinite" '
                f'path="{relative_path}" rotate="auto"/>{fish}</g>'
            )
        else:
            parts.append(f'<g transform="translate({fish_x:g} {fish_y:g})">{fish}</g>')
        route_label = "Fish lane: zero-contribution days only"
    else:
        route_label = "No empty days yet — the fish is taking a breather."

    parts.extend(
        [
            svg_text(44, 492, route_label, 10, "#67e8f9"),
            svg_text(44, 512, "Quiet days stay quiet. The fish never touches a tower.", 9, "#82aabd"),
            '<circle cx="457" cy="516" r="4" fill="#081724" stroke="#1b4358"/>',
            svg_text(467, 520, "quiet", 8, "#9dc1d0"),
            '<circle cx="520" cy="516" r="4" fill="#22d3ee"/>',
            svg_text(530, 520, "active", 8, "#9dc1d0"),
            "</svg>",
        ]
    )
    return "\n".join(parts)


def main() -> None:
    today = datetime.now(timezone.utc).date()
    start, contributions = get_contributions(today)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(today, start, contributions), encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)} using {len(contributions)} days.")


if __name__ == "__main__":
    main()
