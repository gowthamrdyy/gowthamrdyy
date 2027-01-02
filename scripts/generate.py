"""Draw a profile from public GitHub activity. Standard library only."""
import argparse
import collections
import datetime as dt
import html
import json
import math
import random
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USER = "gowthamrdyy"
CREAM, ACCENT, MUTED = "#fff6e9", "#ff804a", "#bdc2ce"
MONO = "ui-monospace, SFMono-Regular, Consolas, Liberation Mono, monospace"


class Calendar(HTMLParser):
    """Join each calendar cell to its tooltip by ID, independent of attribute order."""

    def __init__(self):
        super().__init__()
        self.cells = {}
        self.tips = collections.defaultdict(str)
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-date") and a.get("id"):
            self.cells[a["id"]] = a["data-date"]
        if tag == "tool-tip":
            self.current = a.get("for")

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.current = None

    def handle_data(self, data):
        if self.current:
            self.tips[self.current] += data

    def days(self):
        result = {}
        for key, date in self.cells.items():
            match = re.search(r"\b(No|[0-9,]+)\s+contributions?\b", self.tips[key], re.I)
            if not match:
                raise ValueError(f"Missing contribution count for {date}")
            count = match[1].replace(",", "")
            result[date] = 0 if count.lower() == "no" else int(count)
        return sorted(result.items())


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "gowthamrdyy-profile",
                                               "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=35) as response:
        return response.read().decode("utf-8")


def collect():
    calendar = Calendar()
    calendar.feed(fetch(f"https://github.com/users/{USER}/contributions"))
    calendar.close()
    endpoint = f"https://api.github.com/users/{USER}"
    profile = json.loads(fetch(endpoint))
    repos = {}
    for page in range(1, 51):
        batch = json.loads(fetch(f"{endpoint}/repos?type=owner&per_page=100&page={page}"))
        for repo in batch:
            if not repo["private"] and not repo["fork"]:
                repos[repo["id"]] = repo
        if len(batch) < 100:
            break
    else:
        raise ValueError("Unexpected repository pagination")
    languages = collections.Counter(r["language"] for r in repos.values() if r["language"])
    return dict(days=calendar.days(), public_repositories=profile["public_repos"],
                stars_on_owned_repositories=sum(r["stargazers_count"] for r in repos.values()),
                followers=profile["followers"], primary_language_repo_counts=dict(languages))


def summarize(data):
    days = data["days"]
    dates = [dt.date.fromisoformat(d) for d, _ in days]
    if not (365 <= len(days) <= 371 and all(b-a == dt.timedelta(days=1)
                                            for a, b in zip(dates, dates[1:]))):
        raise ValueError("Incomplete GitHub calendar. Keeping the previous profile.")
    if any(type(n) is not int or n < 0 for _, n in days):
        raise ValueError("Invalid contribution count")
    longest = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        longest = max(longest, run)
    # Today's count may still be zero while a streak through yesterday is active.
    streak = run
    if not days[-1][1]:
        for _, n in reversed(days[:-1]):
            if not n:
                break
            streak += 1
    peak = max(days, key=lambda d: d[1])
    return dict(period_start=days[0][0], period_end=days[-1][0],
                contributions=sum(n for _, n in days), active_days=sum(n > 0 for _, n in days),
                current_streak=streak, longest_streak_in_period=longest,
                peak_day=peak[0] if peak[1] else None, peak_count=peak[1],
                last_30_days=sum(n for _, n in days[-30:]),
                public_repositories=data["public_repositories"],
                stars_on_owned_repositories=data["stars_on_owned_repositories"],
                followers=data["followers"],
                primary_language_repo_counts=dict(sorted(data["primary_language_repo_counts"].items(),
                                                         key=lambda item: (-item[1], item[0]))),
                days=days)


def date_label(date, year=False):
    return dt.date.fromisoformat(date).strftime("%d %b %Y" if year else "%d %b").lstrip("0")


def text(x, y, value, size, color=CREAM, weight=400, *, space=0, align="start", mono=False):
    font = f' font-family="{MONO}"' if mono else ""
    return (f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}"{font}'
            f' font-weight="{weight}" letter-spacing="{space}" fill="{color}">'
            f'{html.escape(str(value))}</text>')


def canvas(height, label, elements):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {height}" '
            f'width="1200" height="{height}" font-family="Arial,Helvetica,sans-serif" role="img">\n'
            f'<title>{html.escape(label)}</title>\n' + "\n".join(elements) + "\n</svg>\n")


def metrics(items, y, mobile=False):
    out = []
    for i, (number, title) in enumerate(items):
        x = int(1100 / len(items) * (i + .5) + 50)
        if i:
            left = round(1100 / len(items) * i + 50)
            out.append(f'<path d="M{left} {y-(54 if mobile else 40)}v{96 if mobile else 72}" stroke="#38363e" stroke-width="2"/>')
        out.append(text(x, y, number, 78 if mobile else 56, CREAM, 700, space=-2, align="middle"))
        out.append(text(x, y+(54 if mobile else 40), title, 38 if mobile else 25, MUTED, align="middle"))
    return "".join(out)


# Hand-lettered wordmark. Keep the name legible even if the viewer disables motion.
WORDMARK = """<g fill="#fff5e3" fill-rule="evenodd" transform="translate(52 128) scale(.94)">
<path d="M101 34H75C71 25 64 21 53 21C35 21 26 35 26 54S35 86 54 86C68 86 76 79 78 68H53V49H103V59Q103 108 53 108C20 108 0 86 0 54S21 0 53 0C79 0 96 12 101 34Z"/>
<path d="M150 26C175 26 192 43 192 67S175 108 150 108S108 91 108 67S125 26 150 26ZM150 46C139 46 133 54 133 67S139 88 150 88S167 80 167 67S161 46 150 46Z"/>
<path d="M189 28H214L225 79L238 28H260L273 79L284 28H308L286 106H261L249 60L236 106H211Z"/>
<path d="M320 8H344V28H361V47H344V77Q344 88 356 86L361 85V105Q320 115 320 81V47H307V28H320Z"/>
<path d="M369 2H393V38C399 30 407 26 418 26Q446 26 446 58V106H422V62Q422 47 409 47Q393 47 393 65V106H369Z"/>
<path d="M454 53Q457 26 492 26Q527 26 527 56V106H504V97Q497 108 479 108Q452 108 452 84Q452 62 483 59L503 57V54Q503 44 490 44Q479 44 477 53ZM503 72L487 74Q476 75 476 83Q476 91 487 91Q503 91 503 74Z"/>
<path d="M536 28H559V38Q567 26 583 26Q600 26 606 40Q616 26 633 26Q660 26 660 56V106H636V62Q636 47 624 47Q610 47 610 64V106H586V62Q586 47 574 47Q560 47 560 64V106H536Z"/>
<circle cx="682" cy="93" r="14" fill="#ff643c"/></g>"""


def terrain(days):
    """Seven weekday profiles across the calendar, with contour lines between them."""
    highest = math.log1p(max(1, max(n for _, n in days)))
    weeks = math.ceil(len(days) / 7)
    samples = [[math.log1p(n)/highest for _, n in days[i::7]] for i in range(7)]
    for row in samples:
        row += [0.] * (weeks - len(row))
    paths = []
    for line in range(49):
        depth = line / 48
        weekday = min(line // 8, 5)
        f = (line - weekday*8) / 8
        f = f*f*(3-2*f)
        series = [a*(1-f)+b*f for a, b in zip(samples[weekday], samples[weekday+1])]
        points = []
        for i, value in enumerate(series):
            # Soften very abrupt changes while preserving weekly positions.
            value = .72*value + .14*(series[max(0,i-1)] + series[min(weeks-1,i+1)])
            t = i / (weeks-1)
            x = 471 + 724*t + 43*depth + 60*math.sin(math.pi*t)
            value *= .55 + .45*min(1, max(0, (x-660)/100))
            y = 318 + 136*depth - (204 - 42*depth) * value
            points.append((round(x), round(y, 1)))
        points.append((points[-1][0]+32, round(316+143*depth, 1)))
        # Smooth only between adjacent weeks. The curve goes through every sample.
        path = [f"M395 {points[0][1]}H{points[0][0]}"]
        for i in range(1, len(points)):
            x0, y0 = points[i-1]
            x, y = points[i]
            a = round((y-points[max(0,i-2)][1]) / 6, 1)
            b = round((points[min(weeks,i+1)][1]-y0) / 6, 1)
            path.append(f"C{x0+6} {round(y0+a,1)} {x-6} {round(y-b,1)} {x} {y}")
        d = "".join(path)
        paths.append(f'<path d="{d}H1300V465H390Z" fill="#0e0e18" stroke="url(#wire)" stroke-width="1.7"/>')
    return paths


def landscape(info, mobile=False):
    height = 894 if mobile else 608
    date_range = "  —  ".join(date_label(info[k], True).upper() for k in ("period_start","period_end"))
    out = ['''<defs>
<radialGradient id="sky" cx=".77" cy=".41" r=".6">
 <stop stop-color="#ff8f4c"/><stop offset=".21" stop-color="#a23639"/>
 <stop offset=".46" stop-color="#421d30"/><stop offset=".75" stop-color="#1b1525"/>
 <stop offset="1" stop-color="#0e0e18"/>
</radialGradient>
<linearGradient id="sun" x2="0" y2="1">
 <stop stop-color="#fff4be"/><stop offset=".24" stop-color="#ffb350"/>
 <stop offset=".54" stop-color="#ff6536"/><stop offset="1" stop-color="#ea2356"/>
</linearGradient>
<linearGradient id="wire" gradientUnits="userSpaceOnUse" x1="0" y1="145" x2="0" y2="465">
 <stop stop-color="#fff7bf"/><stop offset=".28" stop-color="#ff9750"/>
 <stop offset=".59" stop-color="#fa4159"/><stop offset=".8" stop-color="#934176"/>
 <stop offset="1" stop-color="#25213e"/>
</linearGradient>
<linearGradient id="shade"><stop offset=".15" stop-color="#0e0e18"/>
 <stop offset=".365" stop-color="#0e0e18" stop-opacity=".99"/><stop offset=".59" stop-color="#0e0e18" stop-opacity="0"/>
</linearGradient>
<linearGradient id="fade" x2="0" y2="1"><stop stop-color="#0e0e18" stop-opacity="0"/><stop offset="1" stop-color="#0e0e18"/></linearGradient>
<linearGradient id="tail"><stop stop-color="#ffb266" stop-opacity="0"/><stop offset="1" stop-color="#fff5dd"/></linearGradient>
<clipPath id="frame"><rect width="1200" height="608" rx="24"/></clipPath>
</defs>
<style>
@keyframes fly{0%,55%{transform:translate(0,0);opacity:0}58%{opacity:1}72%,100%{transform:translate(-340px,136px);opacity:0}}
@keyframes shine{0%,100%{opacity:.24}50%{opacity:1}}
@keyframes drift{to{stroke-dashoffset:-360}}
@media(prefers-reduced-motion:no-preference){
 .shoot{animation:fly 9s linear infinite}.star{animation:shine 4s ease-in-out infinite}
 .orbit{animation:drift 32s linear infinite}
}
</style>
<g clip-path="url(#frame)"><rect width="1200" height="608" fill="#0e0e18"/>
<rect width="1200" height="475" fill="url(#sky)"/>''']
    out[0] = out[0].replace('height="608"', f'height="{height}"')
    rng = random.Random(17)
    for i in range(130):
        x, y = rng.randrange(6, 1200), rng.randrange(2, 340)
        r = rng.choice([.6, .9, 1.3, 1.8])
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#ffdfbf" opacity="{rng.randint(2,8)/10}"/>')
    out += ['''<g fill="none" stroke="#ffbd91">
 <circle cx="927" cy="227" r="192" opacity=".34"/>
 <circle cx="927" cy="227" r="207" opacity=".6" stroke-dasharray="1 9" stroke-width="3" class="orbit"/>
 <circle cx="927" cy="227" r="259" opacity=".18"/>
</g>
<path d="M0 0L-170 68" transform="translate(734 12)" stroke="#fcd2b7" stroke-opacity=".32"/>
<g class="shoot" opacity="0"><path d="M876 -55L720 8" stroke="url(#tail)" stroke-width="2"/><circle cx="720" cy="8" r="3" fill="#fff"/></g>
<circle cx="927" cy="227" r="159" fill="url(#sun)"/>''']
    out += terrain(info["days"])
    out.append('''<rect width="1200" height="475" fill="url(#shade)"/>
<rect width="1200" y="373" height="93" fill="url(#fade)"/>
<g stroke="#ff854d" stroke-width="4" transform="translate(72 74)">
<path d="M-21 0H21M0 -21V21M-15 -15L15 15M15 -15L-15 15"/></g>''')
    for x, y, r in [(646,88,9),(1122,61,7),(712,152,4),(1166,158,11),(838,41,5)]:
        out.append(f'<path class="star" style="animation-delay:-{x%5}s" transform="translate({x} {y})" fill="#fff3c6" d="M0 -{r}Q1 -1 {r} 0Q1 1 0 {r}Q-1 1 -{r} 0Q-1 -1 0 -{r}Z"/>')
    out.extend([
        text(114, 85, "ANANTAPUR", 32 if mobile else 23, "#ffd1ac", 700, space=2, mono=True),
        f'<path d="M{318 if mobile else 274} 74h63l-10 -10m10 10 -10 10" fill="none" stroke="#ff804a" stroke-width="3"/>',
        text(404 if mobile else 354, 85, "CHENNAI", 32 if mobile else 23, "#ffd1ac", 700, space=2, mono=True),
        WORDMARK,
        text(54, 295, "Software developer", 48 if mobile else 37, CREAM, 500, space=-.9),
        text(55, 350, "CSE  /  AI & ML  /  SRMIST", 30 if mobile else 25, MUTED, 400, mono=True),
        text(55, 438, date_range, 32 if mobile else 21, "#ffad7f", 600, mono=True),
        f'<rect y="466" width="1200" height="{height-466}" fill="#0e0e18"/>',
        '<path d="M54 466H1146" stroke="#403441" stroke-width="2"/>'])
    stats = [(f'{info["contributions"]:,}', "Contributions"), (info["active_days"], "Active days"),
             (str(info["current_streak"])+"d", "Current streak"),
             (str(info["longest_streak_in_period"])+"d", "Longest streak")]
    if mobile:
        out.extend([metrics(stats[:2], 568, True), metrics(stats[2:], 771, True)])
    else:
        out.append(metrics(stats, 532))
    out.append('</g>')
    return canvas(height, "Gowtham. GitHub contributions by week and weekday.", out)


def dashboard(info, mobile=False):
    """One loop per 24 seconds. With animation off, highlight the busiest day."""
    height = 790 if mobile else 462
    days = info["days"][-30:]
    peak = max(n for _, n in days)
    best = max(range(30), key=lambda i: days[i][1])
    window = " — ".join(date_label(d, True).upper() for d, _ in days[::29])
    out = ['''<defs>
<linearGradient id="bars" x2="0" y2="1"><stop stop-color="#ffbc69"/>
 <stop offset=".47" stop-color="#ff6547"/><stop offset="1" stop-color="#c73467"/></linearGradient>
<linearGradient id="under" x2="0" y2="1"><stop stop-color="#ae3347" stop-opacity=".17"/>
 <stop offset="1" stop-color="#ae3347" stop-opacity="0"/></linearGradient>
</defs>
<style>
@keyframes mark{0%,3.333333%{opacity:1}3.333334%,100%{opacity:0}}
@media(prefers-reduced-motion:no-preference){
 .rest{display:none}.playback{opacity:1}
 .sample{animation:mark 24s linear infinite}
}
</style>
<rect width="1200" height="462" rx="24" fill="#0e0e18"/>
<path d="M54 40v32l27-16Z" fill="#ff7846"/>''',
           text(101, 70, "30-DAY REPLAY", 39 if mobile else 27, CREAM, 700, space=2, mono=True),
           text(1147, 67, window, 31 if mobile else 21, MUTED, mono=True, align="end"),
           text(50, 216 if mobile else 213, f'{info["last_30_days"]:,}', 112, CREAM, 700, space=-5),
           text(55, 270 if mobile else 257, "Contributions", 40 if mobile else 29, MUTED)]
    out[0] = out[0].replace('height="462"', f'height="{height}"')
    baseline, top = (485, 315) if mobile else (262, 139)
    for y in (top+20, (baseline+top)//2, baseline):
        out.append(f'<path d="M{54 if mobile else 363} {y}H1146" stroke="#35313c" stroke-dasharray="4 7"/>')
    frames = []
    for i, (date, count) in enumerate(days):
        x = 62 + i*37 if mobile else 374 + i*26
        h = 5 if not count else round(10 + (baseline-top-23)*count/peak, 1)
        fill = "url(#bars)" if count else "#555263"
        out.append(f'<rect x="{x-8}" y="{baseline-h}" width="16" height="{h}" rx="4" fill="{fill}">'
                   f'<title>{date} · {count}</title></rect>')
        if i % 7 == 0:
            out.append(text(max(117, x), baseline+(57 if mobile else 36), date_label(date).upper(),
                            32 if mobile else 20, MUTED, align="middle", mono=True))
        label = 1140 if mobile else min(1055, max(435, x))
        frames.append(f'<rect x="{x-13}" y="{top}" width="26" height="{baseline-top}" fill="url(#under)"/>'
                      f'<path d="M{x} {top}V{baseline-h}" stroke="#ffba7d" stroke-width="2"/>'
                      f'<rect x="{x-8}" y="{baseline-h}" width="16" height="{h}" rx="4" fill="#fff1bf"/>'
                      + text(label, 211 if mobile else 125, f"{date_label(date).upper()}  /  {count}", 57 if mobile else 24,
                             "#ffb47f", 700, align="end" if mobile else "middle", mono=True))
    out.append(f'<g class="rest">{frames[best]}</g>')
    out.append('<g class="playback" opacity="0">')
    for i, content in enumerate(frames):
        # Negative delays keep all frames in phase on the first paint.
        delay = (i - 30) * .8
        out.append(f'<g class="sample day{i}" opacity="0" style="animation-delay:{delay:.1f}s">{content}</g>')
    out.extend([f'</g><path d="M54 {595 if mobile else 329}H1146" stroke="#403441" stroke-width="2"/>',
                metrics([(f'{info["public_repositories"]:,}', "Public repos"),
                         (f'{info["stars_on_owned_repositories"]:,}', "Stars earned"),
                         (f'{info["followers"]:,}', "Followers")], 696 if mobile else 391, mobile)])
    return canvas(height, "The last 30 days of contributions and public GitHub stats", out)


def breakdown(info):
    """Equivalent native text, including details the two animated views omit."""
    weekdays = [0] * 7
    for date, count in info["days"]:
        weekdays[dt.date.fromisoformat(date).weekday()] += count
    busiest = max(range(7), key=weekdays.__getitem__)
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    start, end = (date_label(info[k], True) for k in ("period_start", "period_end"))
    peak = info["peak_day"]
    fact = (f"**{names[busiest]}s** accounted for **{weekdays[busiest]:,}** contributions. "
            f"My busiest day was **{date_label(peak, True)}** with **{info['peak_count']:,}**."
            if peak else "There were no contributions in this period.")
    languages = " · ".join(f"**{html.escape(lang)}** {count}" for lang, count in
                           info["primary_language_repo_counts"].items()) or "No languages recorded."
    return f"""<details>
<summary><b>Which weekday has the most contributions?</b></summary>

{fact}

| {start} – {end} | Count |
| :--- | ---: |
| Contributions | {info['contributions']:,} |
| Active days | {info['active_days']} |
| Current streak | {info['current_streak']} days |
| Longest streak in this period | {info['longest_streak_in_period']} days |
| Contributions in the last 30 days | {info['last_30_days']:,} |

My public profile shows **{info['public_repositories']:,} repos**, **{info['followers']:,} followers** and **{info['stars_on_owned_repositories']:,} stars** on my own non-fork repos.

**Primary language by public repo** (excluding forks and repos without a detected language)

{languages}

</details>"""


def render(info, readme):
    start, end = "<!-- activity:start -->", "<!-- activity:end -->"
    if readme.count(start) != 1 or readme.count(end) != 1 or readme.index(end) < readme.index(start):
        raise ValueError("Missing or ambiguous README activity markers")
    updated = readme.partition(start)[0] + start + "\n" + breakdown(info) + "\n" + end + readme.partition(end)[2]
    files = {"data-summary.json": json.dumps(info, indent=2) + "\n", "README.md": updated}
    for name, draw in [("landscape", landscape), ("dashboard", dashboard)]:
        files[f"assets/{name}.svg"] = draw(info)
        files[f"assets/{name}-mobile.svg"] = draw(info, mobile=True)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="reuse a saved data-summary.json offline")
    parser.add_argument("--check", action="store_true", help="verify the files instead of writing")
    args = parser.parse_args()
    raw = json.loads(args.snapshot.read_text(encoding="utf-8")) if args.snapshot else collect()
    info = summarize(raw)
    files = render(info, (ROOT / "README.md").read_text(encoding="utf-8"))
    for name, content in files.items():
        target = ROOT / name
        if args.check:
            if target.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Refresh required for {name}")
        else:
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_text(content, encoding="utf-8")
    print(f"{len(info['days'])} calendar days, {info['contributions']} contributions.")


if __name__ == "__main__":
    main()
