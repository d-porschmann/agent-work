---
name: update-projecten
description: Bring every project in ~/projects up to date (main branch, pull, composer install, updb, cim, cr) so David can start a new ticket clean. Use when David says "update projecten" or similar.
---

# Workflow: "update projecten"

When David says "update projecten" (or similar), bring every project in
`~/projects` fully up to date so he can start a new ticket clean.

Per project:

- Check first: uncommitted changes or unpushed commits? Then skip that
  project and report it. Never stash, reset or delete anything.
- Check out the main branch of the project, read from git:
  `git -C <project> symbolic-ref --short refs/remotes/origin/HEAD`
  (for example `origin/develop-2`), then `git pull --ff-only`.
- Drupal projects: `ddev composer install`, `ddev drush updb -y`,
  `ddev drush cim -y`, `ddev drush cr`.
- End with a short table: project, branch, commit, result.
