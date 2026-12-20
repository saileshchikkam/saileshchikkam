"""Refresh ORBIT from public GitHub and DOTS data. Python 3.10+."""
import datetime as dt
import json
import os
import re
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path

OWNER = "saileshchikkam"
API = "https://api.github.com/"
OUT = Path("docs/orbit")
OUT.mkdir(parents=True, exist_ok=True)
TODAY = dt.datetime.now(dt.timezone.utc).date()


def get(url):
    headers = {"User-Agent": "orbit-profile"}
    if url.startswith(API) and os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as response:
        return response.read().decode()


def pages(path):
    for page in range(1, 101):
        batch = json.loads(get(f"{API}{path}?per_page=100&page={page}"))
        yield from batch
        if len(batch) < 100:
            break


def label(x, y, value, size=24, color="#c6baff"):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}">{escape(str(value))}</text>'


def save(name, height, body):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 {height}" width="1080" height="{height}" font-family="Arial, sans-serif">
<rect width="1080" height="{height}" rx="22" fill="#101017"/>
{chr(10).join(body)}
</svg>
"""
    (OUT / (name + ".svg")).write_text(svg, encoding="utf-8")


def dashboard():
    repos = [r for r in pages(f"users/{OWNER}/repos") if not r["fork"] and not r["private"]]
    releases = [r for r in pages(f"repos/{OWNER}/SideDock/releases") if not r["draft"] and not r["prerelease"]]
    downloads = sum(a["download_count"] for r in releases for a in r["assets"] if a["name"].lower().endswith(".exe"))
    languages = Counter(r["language"] for r in repos if r["language"])
    latest = max(releases, key=lambda r: r["published_at"])
    cards = [("Public originals", len(repos)), ("Stars", sum(r["stargazers_count"] for r in repos)),
             ("SideDock EXEs", downloads), ("Latest release", latest["tag_name"])]
    body = [label(35, 44, "PUBLIC REPOSITORIES  /  FORKS EXCLUDED", 21), label(916, 44, TODAY, 21)]
    for i, (title, number) in enumerate(cards):
        x = 35 + 263*i
        body += [label(x, 122, number, 54, "#ffed56"), label(x, 160, title, 25, "#faf7ed")]
    body.append(label(35, 219, "Primary languages   /   " + "    ".join(f"{n}  {v}" for n, v in languages.most_common(4)), 24))
    save("dashboard", 249, body)
    selected = {"SideDock", "COUNTER-037", "DSA_Quick_Prep", "SaileshDevLogs", "OptiForge.Ai",
                "Agentic_PharmaCo_Intelligence_Platform_APIP", "signal-ai", "VisionLensAi"}
    recent = sorted((r for r in repos if r["name"] in selected), key=lambda r: r["pushed_at"], reverse=True)
    lines = ["- [" + r["name"].replace("Agentic_PharmaCo_Intelligence_Platform_APIP", "APIP") +
             "](" + r["html_url"] + "/commits/" + r["default_branch"] + ") · pushed " + r["pushed_at"][:10] for r in recent[:4]]
    return lines


def calendar():
    html = get(f"https://github.com/users/{OWNER}/contributions")
    cells = re.findall(r'data-date="([0-9-]+)" id="([^"]+)" data-level="(\d)"', html)
    counts = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>(No|[\d,]+) contributions? on', html))
    if len(cells) < 350 or not all(key in counts for _, key, _ in cells):
        raise ValueError("Incomplete GitHub calendar")
    days = sorted((dt.date.fromisoformat(d), int(level), int(counts[key].replace("No","0").replace(",",""))) for d,key,level in cells)
    first = days[0][0]
    start = first - dt.timedelta(days=(first.weekday()+1)%7)
    streak = best = 0
    months = Counter()
    body = []
    for date, level, count in days:
        streak = streak + 1 if count else 0
        best = max(streak, best)
        months[date.strftime("%Y-%m")] += count
        x = 32 + (date-start).days//7*19
        y = 87 + (date.weekday()+1)%7*19
        color = ["#272433","#534879","#8571c3","#beaaff","#ffed56"][level]
        body.append(f'<rect x="{x}" y="{y}" width="15" height="15" rx="4" fill="{color}"/>')
    body += [label(32, 52, f"{sum(months.values()):,} contributions", 31, "#faf7ed"),
             label(480, 52, f"Best streak  /  {best} days", 24), label(864,52,days[-1][0],24)]
    for i, (month, value) in enumerate(list(months.items())[-12:]):
        x = 34 + i*85
        height = round(65*value/max(1,max(months.values())))
        body += [f'<rect x="{x}" y="{327-height}" width="57" height="{height}" rx="5" fill="#a899ff"/>',
                 label(x, 319-height, value, 20, "#ffed56"), label(x, 359, dt.date.fromisoformat(month+"-01").strftime("%b"), 21)]
    save("calendar", 382, body)


if __name__ == "__main__":
    readme = Path("README.md")
    content = readme.read_text(encoding="utf-8")
    updates = {"pushes": dashboard()}
    calendar()
    try:
        articles = json.loads(get("https://dots-007.vercel.app/api/v1/ink/articles?limit=3"))["articles"]
        links = []
        for article in articles[:3]:
            if re.fullmatch(r"[a-zA-Z0-9-]+", article["slug"]):
                title = "".join(c if c.isalnum() or c in " ,:.!?—’'-" else " " for c in article["title"][:110])
                links.append(f'- [{title}](https://dots-007.vercel.app/ink/{article["slug"]})')
        if links:
            updates["ink"] = links
    except (OSError, KeyError, ValueError, TypeError):
        print("Keeping previous INK links")
    for key, lines in updates.items():
        left, right = f"<!-- {key} -->", f"<!-- /{key} -->"
        before, rest = content.split(left)
        _, after = rest.split(right)
        content = before + left + "\n\n" + "\n".join(lines) + "\n\n" + right + after
    readme.write_text(content, encoding="utf-8")
