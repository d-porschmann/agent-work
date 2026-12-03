"""Shared helpers for the facts scripts: which version runs where.

GitHub keeps a deployment record per environment. The newest record tells
which git ref (tag or branch) runs there now.
"""

import json
import re
import subprocess
from pathlib import Path

PROJECTS = Path.home() / "projects"
GITHUB_ORG = "Acerta-Starters-en-Zelfstandigen"
KNOWLEDGE = Path.home() / "agent-work"

# Order used in reports. "-2" is the newer platform, see deploy/platform.md.
ENVIRONMENTS = ["prd-2", "prd", "acc-2", "acc", "tst-2", "tst"]
VERSION_TAG = re.compile(r"^\d+(\.\d+)+$")


def repository(root):
    url = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"],
                         capture_output=True, text=True).stdout.strip()
    return re.sub(r"^.*github\.com[:/]|\.git$", "", url)


def systems():
    """Every project in ~/projects that is a repository of the Acerta
    organisation, so a new one is noticed without changing any list."""
    return sorted(p.name for p in PROJECTS.iterdir()
                  if (p / ".git").exists() and repository(p).startswith(GITHUB_ORG + "/"))


def satellites():
    """The Drupal sites: systems with a Helm chart and Drupal core."""
    return [name for name in systems()
            if (PROJECTS / name / "helm" / "Chart.yaml").exists()
            and "drupal/core" in (PROJECTS / name / "composer.json").read_text(errors="ignore")]


def checked(knowledge_file, label):
    """Names on the line "<label>: a, b, c." in a knowledge file: the
    systems an agent has already looked at for that file."""
    text = (KNOWLEDGE / knowledge_file).read_text()
    match = re.search(rf"^{label}:\s*(.*?)\.?\s*$", text, re.M)
    names = match.group(1).split(",") if match else []
    return {n.strip() for n in names if n.strip() and n.strip() != "none"}


def deployed(root, environment):
    """Newest real deploy on an environment: dict with ref, sha, date, or None.

    Other workflows that run against an environment (drush commands,
    reports) also create deployment records, with a branch as ref. Real
    deploys to acc and prd always use a version tag, so only those count
    there. On tst a branch deploy is normal, so that is less precise.
    """
    result = subprocess.run(
        ["gh", "api", f"repos/{repository(root)}/deployments?environment={environment}&per_page=50"],
        capture_output=True, text=True)
    if result.returncode != 0:
        return None
    needs_tag = environment.startswith(("prd", "acc"))
    for record in json.loads(result.stdout):
        if needs_tag and not VERSION_TAG.match(record["ref"]):
            continue
        return {"ref": record["ref"], "sha": record["sha"], "date": record["created_at"][:10]}
    return None


def deployed_from_main(repo, environment):
    """Newest real deploy for a repository (owner/name) that always deploys
    from main and passes the tag as workflow input, such as contenthub and
    my-acerta. The deployment record then only says "main", so the tag
    comes from the log of the deploy job the record points to. Records
    without a tag there (drush commands, nightly tst builds) only count on
    tst, like in deployed()."""
    result = subprocess.run(
        ["gh", "api", f"repos/{repo}/deployments?environment={environment}&per_page=10"],
        capture_output=True, text=True)
    if result.returncode != 0:
        return None
    needs_tag = environment.startswith(("prd", "acc"))
    for record in json.loads(result.stdout):
        tag = deployed_tag(repo, record["id"])
        if tag:
            sha = subprocess.run(["gh", "api", f"repos/{repo}/commits/{tag}", "-q", ".sha"],
                                 capture_output=True, text=True).stdout.strip()
            return {"ref": tag, "sha": sha or tag, "date": record["created_at"][:10]}
        if not needs_tag:
            return {"ref": record["ref"], "sha": record["sha"], "date": record["created_at"][:10]}
    return None


def deployed_tag(repo, deployment_id):
    """The "version" input that the deploy job printed, or None."""
    statuses = subprocess.run(
        ["gh", "api", f"repos/{repo}/deployments/{deployment_id}/statuses", "-q", ".[0].target_url"],
        capture_output=True, text=True).stdout.strip()
    job = re.search(r"/job/(\d+)$", statuses)
    if not job:
        return None
    log = subprocess.run(["gh", "api", f"repos/{repo}/actions/jobs/{job.group(1)}/logs"],
                         capture_output=True, text=True).stdout
    match = re.search(r"^\S+Z\s+version: (\S+)\s*$", log, re.M)
    return match.group(1) if match and VERSION_TAG.match(match.group(1)) else None


def live(root):
    """Environment name and deployment that serve production now: the newest
    of prd and prd-2."""
    found = [(env, deployed(root, env)) for env in ("prd", "prd-2")]
    found = [(env, d) for env, d in found if d]
    return max(found, key=lambda item: item[1]["date"]) if found else (None, None)


def commits_ahead(root, ref):
    """How many commits the local checkout has that the ref does not have."""
    result = subprocess.run(["git", "-C", str(root), "rev-list", "--count", f"{ref}..HEAD"],
                            capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "? (fetch tags first)"
