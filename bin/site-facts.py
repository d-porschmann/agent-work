#!/usr/bin/env python3
"""Print the facts about a satellite that can be read from its files.

These facts change with every release, so they are never copied into the
knowledge files. The satellite agent runs this script instead.

Usage: site-facts.py <project>   (a folder name in ~/projects)

Only reads files. Shows names only, never the contents of API client
config, because that can hold credentials.
"""

import json
import re
import subprocess
import sys
from pathlib import Path


def ddev_settings(root):
    config = root / ".ddev" / "config.yaml"
    if not config.exists():
        return {}
    found = {}
    for line in config.read_text().splitlines():
        match = re.match(r"^(name|type|php_version):\s*\"?([^\"#]+)\"?", line)
        if match:
            found[match.group(1)] = match.group(2).strip()
    return found


def default_branch(root):
    result = subprocess.run(
        ["git", "-C", str(root), "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
        capture_output=True, text=True,
    )
    return result.stdout.strip().removeprefix("origin/") or "unknown"


def locked_packages(root):
    lock = root / "composer.lock"
    if not lock.exists():
        return {}
    data = json.loads(lock.read_text())
    packages = data.get("packages", []) + data.get("packages-dev", [])
    return {p["name"]: p["version"] for p in packages}


def config_names(sync, prefix):
    if not sync.is_dir():
        return []
    return sorted(
        f.name[len(prefix):-len(".yml")]
        for f in sync.glob(prefix + "*.yml")
    )


def split_names(root, prefix):
    splits = root / "config" / "splits"
    names = set()
    for f in splits.glob("*/config_split.patch." + prefix + "*.yml"):
        names.add(f.name[len("config_split.patch." + prefix):-len(".yml")])
    return sorted(names)


def bullet_list(title, items):
    print(f"\n## {title} ({len(items)})\n")
    for item in items or ["none found"]:
        print(f"- {item}")


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: site-facts.py <project>")

    root = Path.home() / "projects" / sys.argv[1]
    if not root.is_dir():
        sys.exit(f"No project folder at {root}")

    sync = root / "config" / "sync"
    ddev = ddev_settings(root)
    packages = locked_packages(root)

    print(f"# Facts for {sys.argv[1]}\n")
    print(f"- ddev name: {ddev.get('name', 'unknown')}")
    print(f"- ddev type: {ddev.get('type', 'unknown')}")
    print(f"- PHP: {ddev.get('php_version', 'unknown')}")
    print(f"- Drupal core: {packages.get('drupal/core', 'unknown')}")
    print(f"- Default branch: {default_branch(root)}")

    acerta_dir = root / "docroot" / "modules" / "acerta"
    modules = sorted(d.name for d in acerta_dir.iterdir() if d.is_dir()) if acerta_dir.is_dir() else []
    bullet_list("Acerta modules (docroot/modules/acerta)",
                [f"{name} {packages.get('drupal/' + name, 'version unknown')}" for name in modules])

    acerta = [f"{name} {version}" for name, version in sorted(packages.items())
              if name.startswith("acerta/")]
    bullet_list("Acerta libraries (vendor/acerta)", acerta)

    custom = root / "docroot" / "modules" / "custom"
    bullet_list("Custom modules", sorted(d.name for d in custom.iterdir() if d.is_dir())
                if custom.is_dir() else [])

    bullet_list("Outgoing API clients (config/sync/*.client.yml)",
                sorted(f.stem for f in sync.glob("*.client.yml")) if sync.is_dir() else [])
    bullet_list("Exposed REST resources", config_names(sync, "rest.resource."))
    bullet_list("Advanced queues", config_names(sync, "advancedqueue.advancedqueue_queue."))
    bullet_list("Messenger transports (sync and splits)",
                sorted(set(config_names(sync, "symfony_messenger.messenger_transport."))
                       | set(split_names(root, "symfony_messenger.messenger_transport."))))
    bullet_list("Webforms", config_names(sync, "webform.webform."))


if __name__ == "__main__":
    main()
