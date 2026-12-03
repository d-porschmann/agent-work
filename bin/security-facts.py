#!/usr/bin/env python3
"""Security report for every Drupal satellite: which advisories hit the code
that runs on each environment, and whether the fix already waits on a branch.

Usage: security-facts.py [<project> ...] [--days N]
  Checks every satellite and the sites in OTHER_TEAMS, or only the given
  ones. Sites of other teams are read from GitHub, without a checkout.
  Writes ~/security/<date>.md and prints its path.

Only reads: GitHub deployment records and deploy logs through gh, git
fetch, composer audit and the drupal.org security feeds. The checks
themselves live in the drupal-security skill of ~/agent-system.
"""

import argparse
import contextlib
import importlib.util
import io
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from acerta_env import (ENVIRONMENTS, GITHUB_ORG, PROJECTS, deployed, deployed_from_main, live,
                        satellites)

SA_CHECK = Path.home() / "agent-system/skills/drupal-security/scripts/sa-check.py"
OUTPUT = Path.home() / "security"
BRANCHES = ["develop-2", "develop", "main"]
# Drupal sites of other teams. We do not work on them, but want to know when
# an advisory hits them, so they are read straight from GitHub.
OTHER_TEAMS = ["contenthub", "my-acerta"]
OTHER_ENVIRONMENTS = ["prd", "acc", "tst"]


def load_sa_check():
    spec = importlib.util.spec_from_file_location("sa_check", SA_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def refs_to_check(root):
    """Every environment with its deployed commit, then the main branches."""
    live_env, _ = live(root)
    refs = []
    for env in ENVIRONMENTS:
        deploy = deployed(root, env)
        if deploy:
            label = f"{env}{' (live)' if env == live_env else ''} {deploy['ref']}"
            refs.append((label, deploy["sha"], env, deploy["ref"]))
    for branch in BRANCHES:
        if git(root, "rev-parse", "--verify", "--quiet", f"origin/{branch}").returncode == 0:
            refs.append((f"branch {branch}", f"origin/{branch}", None, branch))
    return refs


def other_team_refs(name):
    """Same as refs_to_check(), for a site of another team: it deploys from
    main, and prd is its live environment."""
    refs = []
    for env in OTHER_ENVIRONMENTS:
        deploy = deployed_from_main(f"{GITHUB_ORG}/{name}", env)
        if deploy:
            label = f"{env}{' (live)' if env == 'prd' else ''} {deploy['ref']}"
            refs.append((label, deploy["sha"], env, deploy["ref"]))
    refs.append(("branch main", "main", None, "main"))
    return refs


def check_project(sa, name, feed):
    if name in OTHER_TEAMS:
        root = f"{sa.GITHUB}{GITHUB_ORG}/{name}"
        refs = other_team_refs(name)
    else:
        root = PROJECTS / name
        git(root, "fetch", "--quiet", "--tags", "origin")
        refs = refs_to_check(root)
    audits = {}
    results = []
    for label, ref, env, shown in refs:
        result = sa.check_ref(root, label, ref, feed, audits)
        result.update(env=env, shown=shown)
        if name in OTHER_TEAMS:
            newest_only(result, feed)
        results.append(result)
    return name, root, results


def newest_only(result, feed):
    """Sites of other teams only get the advisories of the newest release
    day in the feed, not the older ones they have not fixed yet."""
    newest = max((a["date"] for a in feed), default=None)
    result["hits"] = [a for a in result["hits"] if a["date"] == newest]
    result["clear"] = [a for a in result["clear"] if a["date"] == newest]


def drupal_hits(result):
    return [a for a in result["hits"] if a["package"].startswith("drupal/")]


def summary_rows(name, results, feed_ids):
    for result in results:
        if result["env"] is None:
            continue
        if result["error"]:
            yield f"| {name} | {result['label']} | error: {result['error']} | | | |"
            continue
        hits = drupal_hits(result)
        worst = hits[0]["risk"] if hits else "none"
        exploited = sorted(a["id"] for a in hits if a.get("exploited"))
        new = sorted(a["id"] for a in hits if a["id"] in feed_ids)
        yield (f"| {name} | {result['label']} | {result['core'] or '?'} | {worst} | "
               f"{', '.join(exploited) or '-'} | {', '.join(new) or '-'} |")


def branch_rows(name, results):
    for result in results:
        if result["env"] is not None:
            continue
        ids = sorted(a["id"] for a in drupal_hits(result))
        yield f"| {name} | {result['shown']} | {result['core'] or '?'} | {len(ids)} | {', '.join(ids[:6]) or '-'} |"


def summary(checked, feed, days):
    """The top of the report: the feed, and one row per environment and
    branch. The dashboard shows only this part."""
    feed_ids = {a["id"] for a in feed}
    newest = max((a["date"] for a in feed), default="-")
    lines = [f"Other teams, report only, advisories of {newest} only: {', '.join(OTHER_TEAMS)}.\n",
             f"Feed window: last {days} days. New in that window:\n"]
    for a in feed:
        mark = ", exploited" if a["exploited"] else ""
        lines.append(f"- [{a['id']}]({a['link']}) {a['date']}, {a['risk']}{mark}: {a['title']}")
    lines += ["\n## Environments (Drupal advisories only)\n",
              "| Project | Environment | Core | Worst risk | Exploited | New in window |",
              "|---|---|---|---|---|---|"]
    for name, _, results in checked:
        lines += summary_rows(name, results, feed_ids)
    lines += ["\n## Branches: is the fix waiting for a release?\n",
              "| Project | Branch | Core | Open Drupal advisories | First few |",
              "|---|---|---|---|---|"]
    for name, _, results in checked:
        lines += branch_rows(name, results)
    return lines


def write_report(names, days):
    """Check the sites and write ~/security/<date>.md. Returns the path,
    the summary lines and the results per site (name, root, results)."""
    sa = load_sa_check()
    feed = sa.feed_advisories(days)

    with ThreadPoolExecutor(max_workers=4) as pool:
        checked = list(pool.map(lambda name: check_project(sa, name, feed), names))

    lines = summary(checked, feed, days)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        for _, root, results in checked:
            sa.print_markdown(root, results, feed, days)

    OUTPUT.mkdir(exist_ok=True)
    report = OUTPUT / f"{date.today()}.md"
    report.write_text("\n".join([f"# Security report {date.today()}\n", *lines, ""]) + "\n" + out.getvalue())
    return report, lines, checked


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("projects", nargs="*")
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args()
    report, _, _ = write_report(args.projects or satellites() + OTHER_TEAMS, args.days)
    print(report)


if __name__ == "__main__":
    main()
