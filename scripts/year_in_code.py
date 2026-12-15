#!/usr/bin/env python3
"""Draws a 3D isometric 'year in code' city (one building per day) with stat cards
and a language donut, as a single SVG.

Usage:  GITHUB_TOKEN=... python scripts/year_in_code.py <username> [out.svg]
        python scripts/year_in_code.py --demo        (fake data, for testing)
"""
import os, sys, json, math, random, datetime, urllib.request

API = "https://api.github.com/graphql"
Q_USER = """query($login:String!){user(login:$login){
 contributionsCollection{totalCommitContributions totalPullRequestContributions
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
 repositories(privacy:PUBLIC, ownerAffiliations:OWNER){totalCount}}}"""
Q_REPOS = """query($login:String!,$after:String){user(login:$login){
 repositories(first:100, after:$after, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false){
  pageInfo{hasNextPage endCursor}
  nodes{stargazerCount forkCount
   languages(first:10, orderBy:{field:SIZE, direction:DESC}){edges{size node{name color}}}}}}}"""

def gql(query, variables, token):
    req = urllib.request.Request(API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "year-in-code"})
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]

def fetch(login, token):
    u = gql(Q_USER, {"login": login}, token)
    cc = u["contributionsCollection"]
    stars = forks = 0
    langs, colors, after = {}, {}, None
    while True:
        r = gql(Q_REPOS, {"login": login, "after": after}, token)["repositories"]
        for n in r["nodes"]:
            stars += n["stargazerCount"]; forks += n["forkCount"]
            for e in n["languages"]["edges"]:
                nm = e["node"]["name"]
                langs[nm] = langs.get(nm, 0) + e["size"]
                colors[nm] = e["node"]["color"] or "#8b949e"
        if not r["pageInfo"]["hasNextPage"]:
            break
        after = r["pageInfo"]["endCursor"]
    stats = {"commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
             "stars": stars, "forks": forks, "repos": u["repositories"]["totalCount"]}
    return cc["contributionCalendar"], stats, langs, colors

def demo():
    random.seed(7)
    today = datetime.date.today()
    day = today - datetime.timedelta(days=364)
    day -= datetime.timedelta(days=(day.weekday() + 1) % 7)
    weeks = []
    while day <= today:
        days = []
        for _ in range(7):
            if day <= today:
                n = 0 if random.random() < .5 else int(random.random() ** 2.2 * 40) + 1
                days.append({"date": day.isoformat(), "contributionCount": n})
            day += datetime.timedelta(days=1)
        weeks.append({"contributionDays": days})
    total = sum(d["contributionCount"] for w in weeks for d in w["contributionDays"])
    cal = {"totalContributions": total, "weeks": weeks}
    stats = {"commits": 190, "prs": 127, "stars": 20, "forks": 4, "repos": 45}
    langs = {"Python": 489, "JavaScript": 160, "TypeScript": 127, "CSS": 114, "Jupyter Notebook": 56, "HTML": 30, "Shell": 14, "Java": 10}
    colors = {"Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "CSS": "#7c3aed",
              "Jupyter Notebook": "#DA5B0B", "HTML": "#e34c26", "Shell": "#89e051", "Java": "#b07219"}
    return cal, stats, langs, colors

def hue_at(t):            # green -> yellow -> orange -> red -> pink -> purple -> blue
    return (110 - 250 * t) % 360

def render(cal, stats, langs, colors):
    W, H = 1200, 720
    tw, th, ox, oy, hmax, g = 12, 6, 130, 292, 135, .07
    weeks = cal["weeks"][-53:]
    cells, peak = [], 1
    for i, w in enumerate(weeks):
        for d in w["contributionDays"]:
            dt = datetime.date.fromisoformat(d["date"])
            n = d["contributionCount"]
            cells.append((i, (dt.weekday() + 1) % 7, n, dt))
            peak = max(peak, n)

    def P(i, j, z=0):
        return (ox + (i - j) * tw, oy + (i + j) * th - z)
    def pts(*ps):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in ps)

    # ---- the city (painter's algorithm: back to front)
    bld, best = [], None
    for i, j, n, dt in sorted(cells, key=lambda c: (c[0] + c[1], c[0])):
        h = 0.8 if n == 0 else 6 + (n / peak) ** .75 * (hmax - 6)
        hue = hue_at(i / max(1, len(weeks) - 1))
        a, b = P(i + g, j + g), P(i + 1 - g, j + g)
        c, d = P(i + 1 - g, j + 1 - g), P(i + g, j + 1 - g)
        up = lambda p: (p[0], p[1] - h)
        if n:
            ct, cl, cr = (f"hsl({hue:.0f} 92% 62%)", f"hsl({hue:.0f} 88% 46%)", f"hsl({hue:.0f} 88% 34%)")
        else:
            ct, cl, cr = (f"hsl({hue:.0f} 40% 22%)", f"hsl({hue:.0f} 40% 17%)", f"hsl({hue:.0f} 40% 13%)")
        bld.append(f'<polygon points="{pts(up(a), up(b), up(c), up(d))}" fill="{ct}"/>'
                   f'<polygon points="{pts(d, c, up(c), up(d))}" fill="{cl}"/>'
                   f'<polygon points="{pts(b, c, up(c), up(b))}" fill="{cr}"/>')
        if n and (best is None or n > best[0]):
            best = (n, i, j, dt, h)

    # ---- best-day callout
    callout = ""
    if best:
        n, i, j, dt, h = best
        tx, ty = P(i + .5, j + .5, h)
        bx, by = min(tx + 36, 600), max(ty - 76, 150)
        label = dt.strftime("%-d %b %Y")
        callout = f'''
  <circle cx="{tx:.1f}" cy="{ty:.1f}" r="12" fill="#e8ff5a" opacity=".35"><animate attributeName="r" values="8;16;8" dur="2.4s" repeatCount="indefinite"/></circle>
  <circle cx="{tx:.1f}" cy="{ty:.1f}" r="4" fill="#f6ffb0"/>
  <line x1="{tx:.1f}" y1="{ty:.1f}" x2="{bx}" y2="{by+26}" stroke="#e8ff5a" stroke-dasharray="3 3" opacity=".8"/>
  <rect x="{bx}" y="{by}" width="206" height="52" rx="10" fill="#10143a" stroke="#e8ff5a" stroke-opacity=".7"/>
  <text x="{bx+14}" y="{by+21}" class="mono" font-size="13" fill="#e8ff5a">best day · {label}</text>
  <text x="{bx+14}" y="{by+41}" class="sans" font-size="16" font-weight="700" fill="#fff">{n} contributions</text>'''

    # ---- numbers
    days = sorted(cells, key=lambda c: c[3])
    total = cal["totalContributions"]
    active = sum(1 for c in days if c[2])
    streak = run = 0
    for c in days:
        run = run + 1 if c[2] else 0
        streak = max(streak, run)

    # ---- stat cards
    items = [("commits", f"{stats['commits']:,}", "12 months", True),
             ("pull requests", f"{stats['prs']:,}", "12 months", False),
             ("stars earned", f"{stats['stars']:,}", "all repos", False),
             ("forks", f"{stats['forks']:,}", "all repos", False),
             ("public repos", f"{stats['repos']:,}", "owned", False),
             ("best streak", f"{streak}", "days in a row", False)]
    cards = ""
    for k, (lab, val, sub, lime) in enumerate(items):
        x, y = 850 + (k % 2) * 160, 96 + (k // 2) * 100
        cards += f'''
  <rect x="{x}" y="{y}" width="148" height="88" rx="14" fill="#fff" fill-opacity=".05" stroke="#fff" stroke-opacity=".13"/>
  <text x="{x+16}" y="{y+24}" class="sans" font-size="14" fill="#c8cbe8">{lab}</text>
  <text x="{x+16}" y="{y+57}" class="sans" font-size="34" font-weight="800" fill="{'#c6f21d' if lime else '#fff'}">{val}</text>
  <text x="{x+16}" y="{y+76}" class="mono" font-size="11" fill="#7078a6">{sub}</text>'''

    # ---- language donut
    tot = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    other = tot - sum(v for _, v in top)
    segs = [(k, v / tot, colors.get(k, "#8b949e")) for k, v in top]
    if other > 0:
        segs.append(("Other", other / tot, "#6b7194"))
    r, cx, cy = 50, 906, 570
    circ, cum, ring, legend = 2 * math.pi * r, 0, "", ""
    for k, (nm, frac, col) in enumerate(segs):
        dash = max(0.1, frac * circ - 2)
        ring += (f'<circle r="{r}" cx="{cx}" cy="{cy}" fill="none" stroke="{col}" stroke-width="17" '
                 f'stroke-dasharray="{dash:.2f} {circ-dash:.2f}" stroke-dashoffset="{-cum:.2f}" transform="rotate(-90 {cx} {cy})"/>')
        cum += frac * circ
        ly = 520 + k * 24
        legend += (f'<circle cx="996" cy="{ly-4}" r="5" fill="{col}"/>'
                   f'<text x="1010" y="{ly}" class="sans" font-size="14" fill="#e3e6fa">{nm}</text>'
                   f'<text x="1158" y="{ly}" text-anchor="end" class="mono" font-size="13" fill="#e3e6fa">{frac*100:.1f}%</text>')

    # ---- sky
    random.seed(11)
    sky = ""
    for k in range(80):
        x, y, rr = random.randint(10, W - 10), random.randint(10, H - 10), random.choice([.6, .8, 1.1, 1.4])
        tw_ = (f'<animate attributeName="opacity" values=".25;.9;.25" dur="{random.randint(3,7)}s" begin="-{random.randint(0,6)}s" repeatCount="indefinite"/>'
               if k % 4 == 0 else "")
        sky += f'<circle cx="{x}" cy="{y}" r="{rr}" fill="#cfd6ff" opacity="{random.uniform(.25,.7):.2f}">{tw_}</circle>'

    today = datetime.date.today().strftime("%-d %b %Y")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Year in code: {total} contributions in the last 12 months across {active} active days">
<style>.mono{{font-family:'JetBrains Mono','Fira Code',Consolas,monospace}}.sans{{font-family:'Inter','Segoe UI',Helvetica,Arial,sans-serif}}</style>
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0c0f33"/><stop offset="1" stop-color="#04051a"/></linearGradient>
  <linearGradient id="ss" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>
  <clipPath id="clip"><rect width="{W}" height="{H}" rx="26"/></clipPath>
</defs>
<g clip-path="url(#clip)">
  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  {sky}
  <g><animateTransform attributeName="transform" type="translate" values="-120 -30;260 70" dur="9s" repeatCount="indefinite"/>
     <g opacity="0"><animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;.1;.4;.5;1" dur="9s" repeatCount="indefinite"/>
     <line x1="560" y1="120" x2="640" y2="145" stroke="url(#ss)" stroke-width="2" stroke-linecap="round"/></g></g>

  <text x="40" y="50" class="mono" font-size="16" font-weight="700" fill="#c6f21d">~/year-in-code</text>
  <text x="40" y="108" class="sans" font-size="58" font-weight="800" fill="#fff" letter-spacing="-1">{total:,}</text>
  <text x="40" y="138" class="sans" font-size="17" fill="#b4b9de">contributions in the last 12 months · {active} active days</text>

  {"".join(bld)}
  {callout}
  {cards}

  <text x="850" y="478" class="sans" font-size="16" font-weight="700" fill="#fff">Top languages</text>
  <text x="1158" y="478" text-anchor="end" class="mono" font-size="11" fill="#7078a6">by code size</text>
  {ring}
  <text x="{cx}" y="{cy+2}" text-anchor="middle" class="sans" font-size="24" font-weight="800" fill="#fff">{len(langs)}</text>
  <text x="{cx}" y="{cy+19}" text-anchor="middle" class="mono" font-size="10" fill="#9aa1cc">languages</text>
  {legend}

  <text x="40" y="694" class="mono" font-size="12" fill="#6a72a2">one building per day · taller = more contributions · updated {today}</text>
</g>
<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="25.5" fill="none" stroke="#fff" stroke-opacity=".12"/>
</svg>'''

if __name__ == "__main__":
    if "--demo" in sys.argv:
        data, out = demo(), "year-in-code-demo.svg"
    else:
        out = sys.argv[2] if len(sys.argv) > 2 else "assets/year-in-code.svg"
        data = fetch(sys.argv[1], os.environ["GITHUB_TOKEN"])
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w", encoding="utf-8").write(render(*data))
    print("wrote", out)
