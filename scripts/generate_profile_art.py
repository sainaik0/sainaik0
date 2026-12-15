#!/usr/bin/env python3
"""Draws your last-year contribution calendar as an animated fish tank SVG.
Usage:  GITHUB_TOKEN=... python scripts/fish_tank.py <username> [out.svg]
        python scripts/fish_tank.py --demo            (fake data, for testing)
"""
import os, sys, json, math, random, datetime, urllib.request

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "fish-tank"})
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]

def demo():
    random.seed(7)
    start = datetime.date.today() - datetime.timedelta(days=370)
    weeks, day = [], start - datetime.timedelta(days=(start.weekday() + 1) % 7)
    while day <= datetime.date.today():
        days = []
        for _ in range(7):
            if day <= datetime.date.today():
                n = 0 if random.random() < .55 else random.randint(1, 12)
                days.append({"date": day.isoformat(), "contributionCount": n})
            day += datetime.timedelta(days=1)
        weeks.append({"contributionDays": days})
    return weeks

def render(weeks):
    P, C = 18, 14                      # grid pitch / cell size
    X0, Y0 = 44, 62
    W = X0 * 2 + 53 * P - (P - C)
    H = Y0 + 7 * P + 62
    counts = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    total, active = sum(counts), sum(1 for c in counts if c)
    empty, peak = len(counts) - active, max(counts + [1])
    ramp = ["#2f4a12", "#4c7a16", "#78b01a", "#b5e61d"]

    cells = []
    for wi, w in enumerate(weeks[-53:]):
        for d in w["contributionDays"]:
            row = (datetime.date.fromisoformat(d["date"]).weekday() + 1) % 7
            x, y, n = X0 + wi * P, Y0 + row * P, d["contributionCount"]
            if n:
                lvl = min(3, math.ceil(n / peak * 4) - 1)
                cells.append(f'<rect x="{x}" y="{y}" width="{C}" height="{C}" rx="3" fill="{ramp[lvl]}"/>')
            else:
                cells.append(f'<circle cx="{x + C/2}" cy="{y + C/2}" r="1.6" fill="#9fd8ff" opacity=".35"/>')

    gy = Y0 + 3.5 * P
    bubbles = "".join(
        f'<circle cx="{random.randint(60, W-60)}" r="{random.choice([2,3,4])}" fill="none" stroke="#bfe6ff" stroke-opacity=".5">'
        f'<animate attributeName="cy" from="{H-10}" to="20" dur="{random.randint(9,18)}s" begin="-{random.randint(0,14)}s" repeatCount="indefinite"/></circle>'
        for _ in range(9))

    path = (f"M-40,{gy} C {W*.25},{gy-55} {W*.45},{gy+55} {W*.7},{gy} S {W*.95},{gy-30} {W+40},{gy}")
    fish = f'''<g>
      <animateMotion dur="22s" repeatCount="indefinite" rotate="auto" path="{path}"/>
      <path d="M-14,0 L-30,-10 L-30,10 Z" fill="#ff7a1a"><animateTransform attributeName="transform" type="rotate" values="-12 -14 0;12 -14 0;-12 -14 0" dur=".6s" repeatCount="indefinite"/></path>
      <ellipse rx="19" ry="11" fill="#ff9a2e"/>
      <path d="M-2,-10 Q4,-20 10,-9 Z" fill="#ff7a1a"/>
      <circle cx="10" cy="-2" r="3.2" fill="#fff"/><circle cx="11" cy="-2" r="1.5" fill="#10142e"/>
    </g>'''

    mono = "font-family=\"'JetBrains Mono','Fira Code',Consolas,monospace\""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Contribution fish tank: {total} contributions, {active} active days">
<defs>
  <linearGradient id="w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0d2247"/><stop offset="1" stop-color="#07112b"/></linearGradient>
  <linearGradient id="ray" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7fd0ff" stop-opacity=".18"/><stop offset="1" stop-color="#7fd0ff" stop-opacity="0"/></linearGradient>
  <clipPath id="c"><rect width="{W}" height="{H}" rx="22"/></clipPath>
</defs>
<g clip-path="url(#c)">
  <rect width="{W}" height="{H}" fill="url(#w)"/>
  <polygon points="{W*.2},0 {W*.27},0 {W*.18},{H} {W*.08},{H}" fill="url(#ray)"/>
  <polygon points="{W*.62},0 {W*.7},0 {W*.64},{H} {W*.52},{H}" fill="url(#ray)"/>
  {bubbles}
  {"".join(cells)}
  {fish}
  <text x="{X0}" y="38" {mono} font-size="17" font-weight="700" fill="#c6f21d">~/fish-tank</text>
  <text x="{W-X0}" y="38" text-anchor="end" {mono} font-size="13" fill="#8ea4cc">the fish only eats empty days. the commits stay.</text>
  <text x="{X0}" y="{H-22}" {mono} font-size="13" fill="#8ea4cc">{active} active days · {total:,} contributions · {empty} empty days of fish food</text>
  <text x="{W-X0}" y="{H-22}" text-anchor="end" {mono} font-size="13" fill="#8ea4cc">refilled daily</text>
</g>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="21.5" fill="none" stroke="#fff" stroke-opacity=".12"/>
</svg>'''

if __name__ == "__main__":
    if "--demo" in sys.argv:
        weeks, out = demo(), "fish-tank-demo.svg"
    else:
        user = sys.argv[1]
        out = sys.argv[2] if len(sys.argv) > 2 else "assets/fish-tank.svg"
        weeks = fetch(user, os.environ["GITHUB_TOKEN"])
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w", encoding="utf-8").write(render(weeks))
    print("wrote", out)
