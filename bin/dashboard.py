#!/usr/bin/env python3
"""Build a personal dashboard: security, deploys, GitHub, Jira sprint and
local work on one page.

Usage: dashboard.py
  Writes ~/dashboard/index.html and prints its path. Also refreshes
  ~/security/<date>.md, because the security check writes it.
  dashboard-serve.py serves the page on http://localhost:8765.

Reuses the sections of standup.py, deploy-facts.py and security-facts.py,
so the dashboard always shows the same facts as those reports. Only reads.
The tiles at the top count list items under the headings of those
sections, so renaming a heading there means updating TILES here.
"""

import contextlib
import html
import importlib.util
import io
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

import standup
from acerta_env import GITHUB_ORG, satellites

BIN = Path(__file__).resolve().parent
OUTPUT = Path.home() / "dashboard"
SECURITY = Path.home() / "security"
RISK_TONE = {"Highly critical": "red", "Critical": "orange", "Moderately critical": "amber",
             "Less critical": "blue", "Not critical": "green", "none": "green"}
# Sub sections that are long and rarely needed start folded.
FOLDED = ("Board", "Advisories in the feed", "Other failed runs", "Branches")


def load(script):
    """Import a script whose file name has a hyphen."""
    spec = importlib.util.spec_from_file_location(script.replace("-", "_"), BIN / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Collecting. Every section is markdown lines, like the standup sections.

def security_data():
    security = load("security-facts")
    report, lines, checked = security.write_report(satellites() + security.OTHER_TEAMS, 14)
    # Tables first, the long list of advisories in the feed last.
    tables = next(i for i, line in enumerate(lines) if line.startswith("\n## Environments"))
    shown = [f"Full report: [{report.name}](security/{report.name})\n", lines[0], *lines[tables:],
             "\n## Advisories in the feed\n", *lines[1:tables]]
    return shown, checked, security.OTHER_TEAMS


def deploys_section():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        load("deploy-facts").show_all_envs()
    # Drop the title, the card has its own.
    return out.getvalue().splitlines()[1:]


def collect():
    today = date.today()
    since = standup.previous_workday(today)
    builders = {
        "security": security_data,
        "deploys": deploys_section,
        "github": lambda: standup.github_section(since),
        "jira": lambda: standup.jira_section(since, today),
        "mywork": lambda: standup.my_work_section(since, today),
        "local": standup.local_section,
    }
    with ThreadPoolExecutor(max_workers=len(builders)) as pool:
        futures = {key: pool.submit(build) for key, build in builders.items()}
    data = {}
    for key, future in futures.items():
        try:
            data[key] = future.result()
        except Exception as error:  # One failing source should not block the rest.
            data[key] = error
    return data


# Markdown to HTML, only the parts our own reports use.

def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2" target="_blank">\1</a>', text)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)


def to_html(lines):
    """Headings inside a card become foldable sub sections."""
    parts, table, items, open_sub = [], [], [], False

    def flush():
        if table:
            head, *body = [row.strip("|").split("|") for row in table if not re.match(r"^\|[-|\s]+\|$", row)]
            parts.append('<div class="scroll"><table><tr>'
                         + "".join(f"<th>{inline(c.strip())}</th>" for c in head) + "</tr>"
                         + "".join("<tr>" + "".join(f"<td>{inline(c.strip())}</td>" for c in row) + "</tr>"
                                   for row in body) + "</table></div>")
            table.clear()
        if items:
            parts.append("<ul>" + "".join(f'<li class="{cls}">{inline(text)}</li>' for cls, text in items) + "</ul>")
            items.clear()

    for line in "\n".join(lines).splitlines():
        if line.startswith("|"):
            table.append(line)
            continue
        list_item = re.match(r"^(\s*)- (.*)$", line)
        if list_item:
            if table:
                flush()
            items.append(("sub" if list_item.group(1) else "", list_item.group(2)))
            continue
        flush()
        heading = re.match(r"^#+ (.*)$", line)
        if heading:
            title = heading.group(1)
            if open_sub:
                parts.append("</details>")
            folded = "" if title.startswith(FOLDED) else " open"
            parts.append(f'<details class="sub"{folded}><summary>{inline(title)}</summary>')
            open_sub = True
        elif line.strip():
            parts.append(f"<p>{inline(line)}</p>")
    flush()
    if open_sub:
        parts.append("</details>")
    return "\n".join(parts)


BADGES = re.compile(r"\b(Highly critical|Critical|Moderately critical|Less critical|exploited|"
                    r"failure|\d+ failing|checks ok|success|SA-CORE-\d{4}-\d+)\b")


def badge(match):
    word = match.group(1)
    tone = RISK_TONE.get(word) or ("green" if word in ("checks ok", "success") else "red")
    return f'<span class="badge {tone}">{word}</span>'


def with_badges(markup):
    """Colour the worst news, only in text, never inside tags or links."""
    return re.sub(r">([^<]+)<", lambda m: ">" + BADGES.sub(badge, m.group(1)) + "<", markup)


# The parts built from data instead of markdown.

def items_under(lines, heading):
    found, inside = [], False
    for line in "\n".join(lines).splitlines():
        if line.startswith("#"):
            inside = line.lstrip("#").strip().startswith(heading)
        elif inside and line.startswith("- ") and line != "- none":
            found.append(line)
    return found


def live_results(checked):
    for name, _, results in checked:
        for result in results:
            if "(live)" in result["label"] and not result["error"]:
                yield name, [a for a in result["hits"] if a["package"].startswith("drupal/")]


def tiles(data):
    """(label, number, tone, anchor) for the row of tiles at the top."""
    def lines(key):
        return [] if isinstance(data[key], Exception) else data[key]

    checked = [] if isinstance(data["security"], Exception) else data["security"][1]
    live = list(live_results(checked))
    exploited = sum(1 for _, hits in live if any(a.get("exploited") for a in hits))
    critical = sum(1 for _, hits in live if hits and hits[0]["risk"] in ("Highly critical", "Critical"))
    prs = items_under(lines("github"), "My open pull requests")
    failing_prs = sum(1 for p in prs if "failing" in p)
    uncommitted = sum(1 for line in lines("local") if line.startswith("- ") and "uncommitted" in line)
    found = [
        ("Live met misbruikt lek", exploited, "bad", "security"),
        ("Live met (Highly) critical", critical, "bad", "security"),
        ("Mislukte runs op main", len(items_under(lines("github"), "Failed runs on main")), "bad", "github"),
        ("Mijn open PR's", len(prs), "info", "github"),
        ("PR's met falende checks", failing_prs, "bad", "github"),
        ("Mijn tickets", len(items_under(lines("jira"), "My tickets")), "info", "jira"),
        ("Vastgelopen tickets", len(items_under(lines("jira"), "Stuck")), "warn", "jira"),
        ("Projecten met lokaal werk", uncommitted, "info", "local"),
    ]
    return "".join(
        f'<a class="tile {tone if number else "ok"}" href="#{anchor}">'
        f'<span class="number">{number}</span><span class="label">{label}</span></a>'
        for label, number, tone, anchor in found)


def env_cell(result):
    if result is None:
        return '<td class="empty">·</td>'
    if result["error"]:
        return '<td><span class="badge grey">error</span></td>'
    hits = [a for a in result["hits"] if a["package"].startswith("drupal/")]
    worst = hits[0]["risk"] if hits else "none"
    tip = html.escape(", ".join(a["id"] for a in hits) or "geen Drupal advisories")
    flag = '<span class="badge red pulse">misbruikt</span>' if any(a.get("exploited") for a in hits) else ""
    label = "ok" if worst == "none" else worst
    return (f'<td title="{tip}"><div class="ref">{html.escape(result["shown"])}</div>'
            f'<span class="dot {RISK_TONE.get(worst, "grey")}"></span>{label} {flag}</td>')


def matrix(checked, other_teams):
    """One row per site: live, acceptance, test, and the other production
    environment (v1 or v2) that still has a deploy but does not serve
    production."""
    rows = []
    for name, _, results in checked:
        by_env = {r["env"]: r for r in results if r["env"]}
        live = next((r for r in results if "(live)" in r["label"]), None)
        suffix = "-2" if live and live["env"].endswith("-2") else ""
        old = next((r for env, r in by_env.items() if env.startswith("prd") and r is not live), None)
        team = ' <span class="team">ander team</span>' if name in other_teams else ""
        rows.append(f'<tr><th><a href="https://github.com/{GITHUB_ORG}/{name}" target="_blank">{name}</a>{team}</th>'
                    + env_cell(live) + env_cell(by_env.get(f"acc{suffix}"))
                    + env_cell(by_env.get(f"tst{suffix}")) + env_cell(old) + "</tr>")
    return ('<div class="scroll"><table class="matrix"><tr><th>Site</th><th>Live</th><th>Acceptatie</th>'
            '<th>Test</th><th>Andere productie (niet live)</th></tr>' + "".join(rows) + "</table></div>")


CARDS = [("security", "Security"), ("deploys", "Deploys per omgeving"), ("github", "GitHub"),
         ("jira", "Jira sprint"), ("mywork", "Mijn werk"), ("local", "Lokaal werk")]


def card(key, title, value):
    if isinstance(value, Exception):
        body = f'<p class="error">Kon niet laden: {html.escape(str(value))}</p>'
    else:
        body = with_badges(to_html(value[0] if key == "security" else value))
    return f'<section class="card" id="{key}"><h2>{title}</h2>{body}</section>'


def page(data):
    built = datetime.now()
    security = data["security"]
    top = ("" if isinstance(security, Exception) else
           f'<section class="card wide" id="matrix"><h2>Security per site en omgeving</h2>'
           f'{matrix(security[1], security[2])}</section>')
    cards = "".join(card(key, title, data[key]) for key, title in CARDS)
    nav = "".join(f'<a href="#{key}">{title}</a>' for key, title in CARDS)
    return f"""<!doctype html>
<html lang="nl"><head><meta charset="utf-8"><meta http-equiv="refresh" content="600">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dashboard</title><style>{STYLE}</style></head>
<body>
<header>
  <div><h1>Dashboard</h1><span class="sub">Acerta satellites, voor David</span></div>
  <nav>{nav}</nav>
  <div class="age" id="age" data-built="{built.isoformat()}">{built:%H:%M}</div>
</header>
<div class="tiles">{tiles(data)}</div>
<main>{top}{cards}</main>
<script>
const age = document.getElementById("age");
const built = new Date(age.dataset.built);
function tick() {{
  const minutes = Math.round((Date.now() - built) / 60000);
  age.textContent = "bijgewerkt " + (minutes < 1 ? "zojuist" : minutes + " min geleden");
  age.classList.toggle("stale", minutes > 90);
}}
tick();
setInterval(tick, 30000);
</script>
</body></html>
"""


STYLE = """
:root { --bg: #0b1020; --card: #121a2e; --line: #1f2a44; --text: #e6e9f2; --muted: #8b95b0;
  --red: #ff5c7a; --orange: #ff9f43; --amber: #f7c948; --green: #3ddc97; --blue: #5aa9ff; --grey: #6b7590; }
* { box-sizing: border-box; }
body { margin: 0; background: radial-gradient(1200px 600px at 10% -10%, #1b2550, var(--bg)) fixed;
  color: var(--text); font: 14px/1.45 "Segoe UI", system-ui, sans-serif; }
a { color: var(--blue); text-decoration: none; }
a:hover { text-decoration: underline; }
header { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; gap: 24px;
  padding: 14px 28px; background: #0b1020cc; backdrop-filter: blur(10px); border-bottom: 1px solid var(--line); }
header h1 { margin: 0; font-size: 20px; background: linear-gradient(90deg, #8f7bff, #22d3ee);
  -webkit-background-clip: text; background-clip: text; color: transparent; }
header .sub { color: var(--muted); font-size: 12px; }
nav { display: flex; gap: 6px; flex-wrap: wrap; flex: 1; }
nav a { color: var(--muted); padding: 4px 10px; border-radius: 999px; border: 1px solid var(--line); }
nav a:hover { color: var(--text); border-color: #8f7bff; text-decoration: none; }
.age { color: var(--muted); font-size: 12px; white-space: nowrap; }
.age.stale { color: var(--amber); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; padding: 20px 28px 0; }
.tile { display: flex; flex-direction: column; gap: 2px; padding: 14px 16px; border-radius: 14px;
  background: var(--card); border: 1px solid var(--line); color: var(--text); transition: transform .15s; }
.tile:hover { transform: translateY(-2px); text-decoration: none; }
.tile .number { font-size: 30px; font-weight: 700; }
.tile .label { color: var(--muted); font-size: 12px; }
.tile.bad { border-color: #ff5c7a66; box-shadow: 0 0 24px #ff5c7a22; } .tile.bad .number { color: var(--red); }
.tile.warn .number { color: var(--amber); } .tile.info .number { color: var(--blue); }
.tile.ok .number { color: var(--green); }
main { display: grid; grid-template-columns: repeat(auto-fit, minmax(620px, 1fr)); gap: 16px; padding: 20px 28px 40px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 16px; padding: 16px 20px; min-width: 0;
  scroll-margin-top: 80px; }
.card.wide { grid-column: 1 / -1; }
.card h2 { margin: 0 0 8px; font-size: 16px; letter-spacing: .3px; }
details.sub { border-top: 1px solid var(--line); padding: 6px 0; }
details.sub > summary { cursor: pointer; color: var(--muted); font-weight: 600; font-size: 13px; padding: 4px 0; }
details.sub > summary:hover { color: var(--text); }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 13px; margin: 6px 0; }
th, td { border-bottom: 1px solid var(--line); padding: 6px 8px; text-align: left; vertical-align: top; }
th { color: var(--muted); font-weight: 600; }
tr:hover td { background: #ffffff06; }
.matrix th:first-child { width: 160px; }
.matrix td { min-width: 150px; }
.matrix .ref { font-family: ui-monospace, Consolas, monospace; color: var(--text); }
.matrix .empty { color: var(--grey); }
.team { font-size: 11px; color: var(--muted); border: 1px solid var(--line); border-radius: 6px; padding: 0 5px; }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; background: var(--grey); }
.dot.red { background: var(--red); box-shadow: 0 0 8px var(--red); } .dot.orange { background: var(--orange); }
.dot.amber { background: var(--amber); } .dot.green { background: var(--green); } .dot.blue { background: var(--blue); }
.badge { display: inline-block; padding: 0 7px; border-radius: 999px; font-size: 12px; font-weight: 600;
  background: #ffffff10; }
.badge.red { color: var(--red); background: #ff5c7a1f; } .badge.orange { color: var(--orange); background: #ff9f431f; }
.badge.amber { color: var(--amber); background: #f7c9481a; } .badge.green { color: var(--green); background: #3ddc971a; }
.badge.blue { color: var(--blue); background: #5aa9ff1a; } .badge.grey { color: var(--muted); }
.pulse { animation: pulse 2s infinite; }
@keyframes pulse { 50% { box-shadow: 0 0 0 4px #ff5c7a33; } }
ul { margin: 4px 0; padding-left: 18px; }
li { margin: 3px 0; }
li.sub { margin-left: 18px; list-style: circle; color: var(--muted); }
strong { color: #fff; }
p { margin: 6px 0; color: var(--muted); }
.error { color: var(--red); }
"""


def main():
    OUTPUT.mkdir(exist_ok=True)
    # The page links to the security reports, so they are served too.
    link = OUTPUT / "security"
    if not link.exists():
        link.symlink_to(SECURITY)
    target = OUTPUT / "index.html"
    # Write next to it first, so the browser never reads a half written page.
    temporary = target.with_suffix(".tmp")
    temporary.write_text(page(collect()))
    temporary.replace(target)
    print(target)


if __name__ == "__main__":
    main()
