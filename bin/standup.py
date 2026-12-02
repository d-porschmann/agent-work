#!/usr/bin/env python3
"""Write the morning standup report: sprint board, stuck tickets, status
changes, failed GitHub runs, deploys, open PRs and local work in progress.

Usage: standup.py [--days N]
  Looks back to the start of the previous working day, or N days.
  Writes ~/standup/<date>.md and prints its path.

Only reads: Jira through its REST API, GitHub through gh, local git.
"""

import base64
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from acerta_env import GITHUB_ORG, PROJECTS, checked, live, repository, satellites, systems

JIRA_PROJECT = "DRUPAL"
OUTPUT = Path.home() / "standup"
MAIN_BRANCHES = {"develop-2", "develop", "main", "master"}
FAILED = {"failure", "timed_out", "startup_failure"}
STUCK_AFTER_WORKDAYS = 3

# Board order. Unknown statuses are added at the end.
STATUS_ORDER = [
    "Open", "Analysis in Progress", "Ready", "In Progress",
    "To Test in Development", "To Test in Test", "To Release in Accept",
    "To Test in Accept", "To Release in Production", "On Hold",
    "Done", "Closed", "Rejected",
]
NOT_STUCK = {"Open", "On Hold", "Done", "Closed", "Rejected"}


# Helpers

def run(command):
    result = subprocess.run(command, capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def workdays_between(start, end):
    days, current = 0, start
    while current < end:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days += 1
    return days


def previous_workday(today):
    day = today - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


# Jira

def jira_credentials():
    values = dict(os.environ)
    env_file = Path.home() / ".jira-env"
    if "JIRA_API_TOKEN" not in values and env_file.exists():
        for line in env_file.read_text().splitlines():
            match = re.match(r"\s*export\s+(\w+)=['\"]?([^'\"]*)", line)
            if match:
                values[match.group(1)] = match.group(2)
    try:
        return values["JIRA_URL"].rstrip("/"), values["JIRA_USERNAME"], values["JIRA_API_TOKEN"]
    except KeyError:
        sys.exit("Jira credentials missing, expected in the environment or ~/.jira-env")


def jira_get(path, params=None):
    url, user, token = jira_credentials()
    query = "?" + urllib.parse.urlencode(params) if params else ""
    auth = base64.b64encode(f"{user}:{token}".encode()).decode()
    request = urllib.request.Request(f"{url}{path}{query}",
                                     headers={"Authorization": f"Basic {auth}", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read())


def sprint_issues():
    issues, token = [], None
    while True:
        params = {"jql": f"project = {JIRA_PROJECT} AND sprint in openSprints() ORDER BY key",
                  "fields": "status,summary,assignee,issuetype,created",
                  "expand": "changelog", "maxResults": 100}
        if token:
            params["nextPageToken"] = token
        page = jira_get("/rest/api/3/search/jql", params)
        issues += page["issues"]
        token = page.get("nextPageToken")
        if page.get("isLast", True) or not token:
            return issues


def status_changes(issue):
    changes = []
    for history in issue.get("changelog", {}).get("histories", []):
        for item in history["items"]:
            if item["field"] == "status":
                changes.append((datetime.fromisoformat(history["created"]),
                                item.get("fromString"), item.get("toString")))
    return sorted(changes)


def jira_section(since, today):
    base_url = jira_credentials()[0]
    me = jira_get("/rest/api/3/myself")["accountId"]
    rows = []
    for issue in sprint_issues():
        fields = issue["fields"]
        changes = status_changes(issue)
        entered = changes[-1][0] if changes else datetime.fromisoformat(fields["created"])
        rows.append({
            "key": issue["key"],
            "url": f"{base_url}/browse/{issue['key']}",
            "summary": fields["summary"],
            "status": fields["status"]["name"],
            "assignee": (fields.get("assignee") or {}).get("displayName", "unassigned"),
            "mine": (fields.get("assignee") or {}).get("accountId") == me,
            "days": workdays_between(entered.date(), today),
            "recent": [c for c in changes if c[0].date() >= since],
        })

    order = STATUS_ORDER + sorted({r["status"] for r in rows} - set(STATUS_ORDER))
    link = lambda r: f"[{r['key']}]({r['url']})"
    lines = [f"## Jira: sprint {JIRA_PROJECT} ({len(rows)} tickets)\n"]

    mine = [r for r in rows if r["mine"]]
    lines.append("### My tickets\n")
    lines += [f"- {link(r)} **{r['status']}** ({r['days']} wd): {r['summary']}" for r in
              sorted(mine, key=lambda r: order.index(r["status"]))] or ["- none"]

    stuck = [r for r in rows if r["status"] not in NOT_STUCK and r["days"] >= STUCK_AFTER_WORKDAYS]
    lines.append(f"\n### Stuck: {STUCK_AFTER_WORKDAYS}+ working days in the same status\n")
    lines += [f"- {link(r)} {r['status']}, {r['days']} wd, {r['assignee']}: {r['summary']}" for r in
              sorted(stuck, key=lambda r: -r["days"])] or ["- none"]

    lines.append(f"\n### Status changes since {since}\n")
    changed = [(c, r) for r in rows for c in r["recent"]]
    lines += [f"- {link(r)} {c[1]} -> **{c[2]}** ({r['assignee']}): {r['summary']}" for c, r in
              sorted(changed, key=lambda x: x[0][0])] or ["- none"]

    lines.append("\n### Board\n")
    for status in order:
        group = [r for r in rows if r["status"] == status]
        if not group:
            continue
        lines.append(f"**{status}** ({len(group)})\n")
        lines += [f"- {link(r)} {r['assignee']}{' (me)' if r['mine'] else ''}: {r['summary']}" for r in group]
        lines.append("")
    return lines


# GitHub

def satellite_repos():
    return {repository(PROJECTS / name): PROJECTS / name for name in systems()}


def runs_since(repo, since):
    output = run(["gh", "run", "list", "-R", repo, "--created", f">={since}", "-L", "200", "--json",
                  "workflowName,conclusion,status,headBranch,event,url,createdAt,displayTitle"])
    return json.loads(output) if output else []


def github_section(since):
    repos = satellite_repos()
    with ThreadPoolExecutor(max_workers=8) as pool:
        runs = dict(zip(repos, pool.map(lambda r: runs_since(r, since), repos)))
        production = dict(zip(repos, pool.map(lambda r: live(repos[r]), repos)))

    name = lambda repo: repos[repo].name
    lines = [f"## GitHub since {since}\n", "### Failed runs on main branches\n"]
    main_failed = [(name(repo), r) for repo, items in runs.items() for r in items
                   if r["conclusion"] in FAILED and r["headBranch"] in MAIN_BRANCHES]
    lines += [f"- {site}: [{r['workflowName']}]({r['url']}) on {r['headBranch']} ({r['createdAt'][:16]})"
              for site, r in main_failed] or ["- none"]

    lines.append("\n### Deploys\n")
    deploys = [(name(repo), r) for repo, items in runs.items() for r in items
               if re.match(r"D0\d|A0[01] Build \+ Deploy", r["workflowName"])]
    lines += [f"- {site}: [{r['workflowName']}]({r['url']}) {r['conclusion'] or r['status']} "
              f"({r['createdAt'][:16]})" for site, r in deploys] or ["- none"]

    lines.append("\n### Production runs\n")
    for repo in repos:
        env, record = production[repo]
        if record:
            lines.append(f"- {name(repo)}: {record['ref']} on {env}, deployed {record['date']}")

    lines.append("\n### Other failed runs (feature and Renovate branches)\n")
    other = {}
    for repo, items in runs.items():
        for r in items:
            if r["conclusion"] in FAILED and r["headBranch"] not in MAIN_BRANCHES:
                key = (name(repo), r["headBranch"])
                other.setdefault(key, []).append(r)
    lines += [f"- {site} [{branch}]: {len(items)} failed, latest [{items[0]['workflowName']}]({items[0]['url']})"
              for (site, branch), items in sorted(other.items())] or ["- none"]

    lines.append("\n### My open pull requests\n")
    output = run(["gh", "search", "prs", "--author=@me", "--state=open", f"--owner={GITHUB_ORG}",
                  "--json", "repository,number,title,url", "-L", "50"])
    prs = json.loads(output) if output else []
    with ThreadPoolExecutor(max_workers=8) as pool:
        details = list(pool.map(lambda p: run(["gh", "pr", "view", p["url"], "--json",
                                               "statusCheckRollup,reviewDecision,isDraft"]), prs))
    for pr, detail in zip(prs, details):
        info = json.loads(detail) if detail else {}
        checks = info.get("statusCheckRollup") or []
        failing = sum(1 for c in checks if (c.get("conclusion") or c.get("state")) in
                      ("FAILURE", "ERROR", "TIMED_OUT", "STARTUP_FAILURE"))
        pending = sum(1 for c in checks if c.get("status") in ("IN_PROGRESS", "QUEUED", "PENDING"))
        state = f"{failing} failing" if failing else (f"{pending} running" if pending else "checks ok")
        review = (info.get("reviewDecision") or "no review").lower().replace("_", " ")
        draft = ", draft" if info.get("isDraft") else ""
        lines.append(f"- [{pr['repository']['name']}#{pr['number']}]({pr['url']}) {pr['title']} "
                     f"({state}, {review}{draft})")
    if not prs:
        lines.append("- none")
    return lines


# Local work

def git_repositories():
    """Project checkouts plus the module repositories inside them."""
    for project in sorted(PROJECTS.iterdir()):
        if not (project / ".git").exists():
            continue
        yield project.name, project
        acerta = project / "docroot" / "modules" / "acerta"
        for module in sorted(acerta.iterdir()) if acerta.is_dir() else []:
            if (module / ".git").exists():
                yield module.name, module


def my_work_section(since, until):
    """Commits by me in the period, per repository, and whether they reached
    a remote branch (pushed)."""
    authors = [run(["git", "config", "--global", "user.email"]) or "", "d-porschmann"]
    author_args = [f"--author={a}" for a in authors if a]
    seen, lines = set(), []
    for name, path in git_repositories():
        output = run(["git", "-C", str(path), "log", "--all", "--no-merges", *author_args,
                      f"--since={since} 00:00", f"--until={until} 00:00", "--format=%H%x09%s"])
        commits = [line.split("\t", 1) for line in (output or "").splitlines()]
        # The same module repository sits in several projects, count it once.
        commits = [(sha, subject) for sha, subject in commits if sha not in seen]
        if not commits:
            continue
        seen.update(sha for sha, _ in commits)
        unpushed = [sha for sha, _ in commits
                    if not run(["git", "-C", str(path), "branch", "-r", "--contains", sha])]
        branches = (run(["git", "-C", str(path), "branch", "--contains", commits[0][0],
                         "--format=%(refname:short)"]) or "").splitlines()
        branches = [b for b in branches if not b.startswith("(")]
        merged = [b for b in branches if b in MAIN_BRANCHES]
        where = ", ".join([b for b in branches if b not in MAIN_BRANCHES][:2]) or "no local branch"
        if merged:
            where += f", already in {merged[0]}"
        pushed = "all pushed" if not unpushed else f"{len(unpushed)} not pushed"
        subjects = list(dict.fromkeys(subject for _, subject in commits))
        shown = "; ".join(subjects[:3]) + (f"; +{len(subjects) - 3} more" if len(subjects) > 3 else "")
        count = f"{len(commits)} commit{'s' if len(commits) > 1 else ''}"
        lines.append(f"- **{name}** ({where}): {count}, {pushed}. {shown}")
    return [f"## My work from {since} until {until}\n"] + (lines or ["- no commits"])


def local_section():
    lines = ["## Local work in progress\n"]
    for project in sorted(PROJECTS.iterdir()):
        if not (project / ".git").exists():
            continue
        branch = run(["git", "-C", str(project), "branch", "--show-current"]) or "detached"
        dirty = len((run(["git", "-C", str(project), "status", "--porcelain"]) or "").splitlines())
        ahead = run(["git", "-C", str(project), "rev-list", "--count", "@{u}..HEAD"])
        notes = [f"{dirty} uncommitted" if dirty else "", f"{ahead} unpushed" if ahead not in (None, "0") else ""]
        modules = []
        acerta = project / "docroot" / "modules" / "acerta"
        for module in sorted(acerta.iterdir()) if acerta.is_dir() else []:
            if not (module / ".git").exists():
                continue
            module_branch = run(["git", "-C", str(module), "branch", "--show-current"])
            module_dirty = len((run(["git", "-C", str(module), "status", "--porcelain"]) or "").splitlines())
            if module_branch or module_dirty:
                modules.append(f"{module.name} ({module_branch or 'tag'}"
                               f"{f', {module_dirty} uncommitted' if module_dirty else ''})")
        details = ", ".join(n for n in notes if n)
        lines.append(f"- **{project.name}**: {branch}{f' ({details})' if details else ''}")
        if modules:
            lines.append(f"  - modules in progress: {', '.join(modules)}")
    return lines


# Knowledge coverage

def coverage_section():
    lines = ["## Not checked by the agents yet\n"]
    drupal = satellites()
    new_sites = sorted(set(drupal) - checked("sites/_platform.md", "Satellites checked"))
    new_systems = sorted(set(systems()) - set(drupal) - checked("infra/platform.md", "Systems checked"))
    lines += [f"- satellite **{name}**: not in \"Satellites checked\" of sites/_platform.md" for name in new_sites]
    lines += [f"- system **{name}**: not in \"Systems checked\" of infra/platform.md" for name in new_systems]
    return lines if len(lines) > 1 else lines + ["- none"]


def main():
    today = date.today()
    since = today - timedelta(days=int(sys.argv[sys.argv.index("--days") + 1])) \
        if "--days" in sys.argv else previous_workday(today)

    sections = [f"# Standup {today}\n", f"Looking back to {since}.\n"]
    for build in (lambda: my_work_section(since, today), lambda: jira_section(since, today),
                  lambda: github_section(since), local_section, coverage_section):
        try:
            sections += build() + [""]
        except Exception as error:  # One failing source should not block the rest.
            sections += [f"(section failed: {error})", ""]

    OUTPUT.mkdir(exist_ok=True)
    report = OUTPUT / f"{today}.md"
    report.write_text("\n".join(sections))
    print(report)


if __name__ == "__main__":
    main()
