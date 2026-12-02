#!/usr/bin/env python3
"""Security report for every Drupal satellite: which advisories hit the code
that runs on each environment, and whether the fix already waits on a branch.

Usage: security-facts.py [<project> ...] [--days N]
  Checks every satellite, or only the given ones.
  Writes ~/security/<date>.md and prints its path.

Only reads: GitHub deployment records through gh, git fetch, composer audit
and the drupal.org security feeds. The checks themselves live in the
drupal-security skill of ~/agent-system.
"""

import argparse
import contextlib
import importlib.util
import io
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from acerta_env import ENVIRONMENTS, PROJECTS, deployed, live, satellites

SA_CHECK = Path.home() / "agent-system/skills/drupal-security/scripts/sa-check.py"
OUTPUT = Path.home() / "security"
BRANCHES = ["develop-2", "develop", "main"]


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


def check_project(sa, name, feed):
    root = PROJECTS / name
    git(root, "fetch", "--quiet", "--tags", "origin")
    refs = refs_to_check(root)
    audits = {}
    results = []
    for label, ref, env, shown in refs:
        result = sa.check_ref(root, label, ref, feed, audits)
        result.update(env=env, shown=shown)
        results.append(result)
    return name, results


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


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("projects", nargs="*")
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args()

    sa = load_sa_check()
    feed = sa.feed_advisories(args.days)
    feed_ids = {a["id"] for a in feed}
    names = args.projects or satellites()

    with ThreadPoolExecutor(max_workers=4) as pool:
        checked = list(pool.map(lambda name: check_project(sa, name, feed), names))

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        print(f"# Security report {date.today()}\n")
        print(f"Feed window: last {args.days} days. New in that window:\n")
        for a in feed:
            mark = ", exploited" if a["exploited"] else ""
            print(f"- [{a['id']}]({a['link']}) {a['date']}, {a['risk']}{mark}: {a['title']}")
        print("\n## Environments (Drupal advisories only)\n")
        print("| Project | Environment | Core | Worst risk | Exploited | New in window |")
        print("|---|---|---|---|---|---|")
        for name, results in checked:
            for row in summary_rows(name, results, feed_ids):
                print(row)
        print("\n## Branches: is the fix waiting for a release?\n")
        print("| Project | Branch | Core | Open Drupal advisories | First few |")
        print("|---|---|---|---|---|")
        for name, results in checked:
            for row in branch_rows(name, results):
                print(row)
        print()
        for name, results in checked:
            sa.print_markdown(PROJECTS / name, results, feed, args.days)

    OUTPUT.mkdir(exist_ok=True)
    report = OUTPUT / f"{date.today()}.md"
    report.write_text(out.getvalue())
    print(report)


if __name__ == "__main__":
    main()
