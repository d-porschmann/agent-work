# Acerta work layer

These rules only apply to work projects in `~/projects`. They add to the
personal rules, they never replace them.

The team keeps its own shared instructions, skills and agents in the
`acerta/ai-toolkit` composer package (`vendor/acerta/ai-toolkit`). Facts
about Acerta, its sites and its features belong there. This file only holds
David's own way of working. Do not repeat rules from the team toolkit here.

---

# QA test data

When David tests a ticket, the ready-to-use test data includes national
numbers (rijksregisternummers) and users that work locally.

---

# Hard rule: QA steps in a ticket

QA in a ticket always follows this shape. QA always happens locally first
and then on Test, so never mention environments, deploy steps or
preconditions such as "the branch is on TST". This rule has no exceptions.

Always start with:

```
QA:
- Check out branch feature/<TICKET> in <project> and/or <module>.
- Run ddev composer install && ddev drush cr
- Run <ddev drush updb, ddev drush cim, ...> (only what this ticket needs)
```

Then:

- Explain every test step needed to test this ticket, each with what the
  tester should see.
- Give concrete test data: company numbers, national numbers, users, URLs.
  Look them up in David's local environment (read only). His colleagues
  have the same local data.

Never:

- Mention TST, TST 2, ACC or any other environment, or how code gets there.
- Leave test data as a placeholder when it can be looked up locally.

---

# Investigating an issue: which code is running there?

The local checkout runs ahead of production, often by hundreds of commits.
Test (`tst`, `tst-2`) usually follows `develop-2` closely, acceptance
(`acc`, `acc-2`) runs the next release tag, production (`prd`, `prd-2`) the
released tag. Investigating the wrong version leads to wrong conclusions.

Always:

- First find out where the issue happens: production, acceptance, test or
  local. Use the ticket (environment, status, description). Ask when it is
  unclear and it matters.
- For an issue on production or acceptance, run
  `~/agent-work/bin/deploy-facts.py <project> --envs` to see which tag runs
  there, and read the code of that tag: `git show <tag>:<path>`, and
  `git diff <tag>..HEAD -- <path>` to see what changed since.
- For shared modules, check the version that runs there with
  `~/agent-work/bin/module-facts.py <module> --env live` (or `--env acc-2`),
  and read the module code at that version tag in its own repository.
- Check whether the fix already exists in `develop-2` or locally but is not
  deployed yet. Then the answer is "waiting for a release", not a new fix.
- Match the ticket status: "To Test in Test" means tst, "To Test in
  Accept" means acc, a production incident means the live tag.
- For new work and features, the local checkout is the reference.

---

# Transcripts

The team instructions ask at the start of every session whether to keep a
transcript. David's preference: only offer it for work that spans several
repositories or a ticket that will take more than one session. Do not ask
for small tasks.

---

# Hard rule: ignore SonarQube and tests on pull requests

When checking a pull request, ignore the SonarQube/SonarCloud checks and
the test checks (unit, kernel and other test runs). This rule has no
exceptions.

Always:

- Check the content of the pull request: base branch, changed files and
  commits.
- Check the remaining checks, such as lint and build.

Never:

- Investigate, report or propose fixes for SonarQube or test checks,
  also not when they fail or ask for coverage.

---

# Hard rule: production is read only

David can run drush on production (for example through the CRD GitHub Action
"A00 Drush command"). Anything aimed at production, or at an environment
whose name contains `prd`, must only read. This rule has no exceptions.

Always:

- Give only commands that read: `sqlq` with `SELECT`, `status`, `cget`,
  `ev` or `php:eval` that only loads and prints, and similar.
- Check every suggested production command for side effects before giving it,
  and say explicitly that it only reads.
- Prefer aggregated output (counts, dates) over personal data.
- Ask David first when it is unclear whether a command writes.

Never:

- Suggest or run anything that writes on production: `INSERT`, `UPDATE`,
  `DELETE`, `cset`, `cim`, `updb`, `cr`, `cron`, `queue:run`, `entity:save`,
  `--save` options, sending messages to CKB or other APIs, or any custom drush
  command that is not verified to be read only.

---

# Project and module layout

David works in `~/projects/<project>`, one ddev environment per project:
`trx` (transacties-20), `oea` (order-entry-acertaan), `cms`, `crd`, `iws`,
`pnp`, `zloket`, `activity-api`, `iwp-rabbitmq`. Run `ddev list` to confirm.

Custom Acerta modules live inside the project at
`docroot/modules/acerta/<module>`. Almost all of them are composer
source installs, so each module folder is its own git repository with full
history and a remote named `composer` instead of `origin`. They sit on a
detached HEAD at the released tag.

David tracks these module repositories in PhpStorm through VCS directory
mappings in `.idea/vcs.xml`. He works on any module directly inside the
project folder. This is his normal workflow.

Always:

- Work in the project folder, for example `~/projects/trx`, not in the
  standalone clones under `~/modules`.
- Treat `docroot/modules/acerta/<module>` as a real git repository and run
  git commands there, not in the project root.
- Use the remote name `composer` when a remote is needed.
- Fetch before reading history, because the checkout sits on a tag and can
  be behind the remote.
- Check `composer.json` of the project to see which module version actually
  runs, since a merge on the module `main` changes nothing until the tag
  is bumped there.
- Remember that Angular modules ship a committed `dist/` folder, and Drupal
  serves `dist/`, not `angular/src/`. A change in `src` is invisible in the
  browser until the build is regenerated.

Never:

- Conclude that a module change is missing or untracked because the project
  root ignores `docroot/modules/acerta/*` in `.gitignore`. That ignore rule
  only hides the files from the project repository, not from the module's
  own repository or from PhpStorm.
- Assume `~/modules/<module>` reflects what the project runs. Those clones
  are often stale.

