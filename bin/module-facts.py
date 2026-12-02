#!/usr/bin/env python3
"""Show which shared Acerta modules run in which satellite, and in which
version.

Usage:
  module-facts.py                 modules used by 2 or more satellites
  module-facts.py --drift         only modules with different versions
  module-facts.py <module>        one module in every satellite
Where to read composer.lock from (default: the local checkout):
  --remote       the default branch on origin, as last fetched
  --env live     what runs in production now (newest of prd and prd-2)
  --env <env>    what was last deployed to that environment, e.g. acc-2

Only reads files.
"""

import json
import subprocess
import sys
from pathlib import Path

from acerta_env import PROJECTS, deployed, live, satellites as all_satellites


def satellites():
    return [s for s in all_satellites() if (PROJECTS / s / "docroot" / "modules" / "acerta").is_dir()]


def default_branch(root):
    out = subprocess.run(["git", "-C", str(root), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
                         capture_output=True, text=True).stdout.strip()
    return out or "origin/main"


def source_ref(root, source):
    """Git ref to read composer.lock from, or None for the working copy."""
    if source == "local":
        return None
    if source == "remote":
        return default_branch(root)
    record = live(root)[1] if source == "live" else deployed(root, source)
    return record["sha"] if record else ""


def lock_versions(root, source):
    ref = source_ref(root, source)
    if ref == "":
        return None
    if ref:
        result = subprocess.run(["git", "-C", str(root), "show", f"{ref}:composer.lock"],
                                capture_output=True, text=True)
        if result.returncode != 0:
            return None
        lock = json.loads(result.stdout)
    else:
        lock = json.loads((root / "composer.lock").read_text())
    return {p["name"]: p["version"] for p in lock.get("packages", []) + lock.get("packages-dev", [])}


def collect(source):
    # Acerta modules are the ones composer installs in docroot/modules/acerta
    # in any satellite. Contrib modules also use "drupal/", so filter on this.
    acerta = {d.name for site in satellites()
              for d in (PROJECTS / site / "docroot" / "modules" / "acerta").iterdir() if d.is_dir()}
    modules = {}
    for site in satellites():
        versions = lock_versions(PROJECTS / site, source)
        if versions is None:
            print(f"Note: skipped {site}: no deploy to {source}, or its tag is not "
                  f"fetched yet (git fetch --tags)", file=sys.stderr)
            continue
        for name, version in versions.items():
            short = name.split("/", 1)[1]
            if name.startswith("drupal/") and short in acerta:
                modules.setdefault(short, {})[site] = version
    return modules


def main():
    args = sys.argv[1:]
    source = "local"
    if "--remote" in args:
        source = "remote"
        args.remove("--remote")
    if "--env" in args:
        position = args.index("--env")
        source = args[position + 1]
        del args[position:position + 2]
    modules = collect(source)

    if args and args[0] != "--drift":
        name = args[0]
        if name not in modules:
            sys.exit(f"{name} not found in any satellite ({source})")
        print(f"# {name} ({source})\n")
        for site, version in sorted(modules[name].items()):
            print(f"- {site}: {version}")
        return

    shared = {m: s for m, s in modules.items() if len(s) > 1}
    if args == ["--drift"]:
        shared = {m: s for m, s in shared.items() if len(set(s.values())) > 1}

    sites = satellites()
    print(f"# Shared modules ({source}), {len(shared)} found\n")
    print("| Module | " + " | ".join(sites) + " |")
    print("|---" * (len(sites) + 1) + "|")
    for name in sorted(shared):
        row = [shared[name].get(site, "") for site in sites]
        print(f"| {name} | " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()
