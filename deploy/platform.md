# Deploy platform (shared by all satellites)

Knowledge about how the Drupal satellites are built and deployed. Facts that
change per release come from `~/agent-work/bin/deploy-facts.py`, not from
this file. Notes for one satellite only go in `deploy/<project>.md`.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## Where things come from

- Most workflows in `.github/workflows` are generated from the template repo
  https://github.com/Acerta-Starters-en-Zelfstandigen/github-template-workflows-drupal
  (the header still names its old name `github-actions-template-drupal`,
  GitHub redirects). A change to a generated workflow belongs upstream,
  otherwise it is overwritten. deploy-facts.py marks these as "template".
  [verified 2026-12-01: workflow headers, gh repo view] [team candidate]
- The generated workflows call reusable workflows in
  https://github.com/Acerta-Starters-en-Zelfstandigen/shared-gh-actions,
  pinned per satellite to a version tag. The versions differ per
  satellite, see `deploy-facts.py --all`.
  [verified 2026-12-01: workflow files]
- The Helm charts come from
  https://github.com/Acerta-Starters-en-Zelfstandigen/aks-helm-charts-drupal.
  The shared deploy workflow checks it out on every deploy, at the tag in
  the `aks_branch` input of the satellite's deploy workflow (for example
  `kubernetes-1.44.0`). [verified 2026-12-01: shared-gh-actions deploy.yml@4.7.8]

## Helm layout

- On deploy, `helm/templates-<env>/` of the satellite is copied into
  `helm/templates/` first, then the shared templates, both with `cp -n`.
  A file the satellite already has always wins, so a satellite with its own
  `http_route.yaml` does not get changes to the shared one.
  [verified 2026-12-01: shared-gh-actions deploy.yml@4.7.8] [team candidate]
- `helm/disabled/` is never copied and never deployed.
  [verified 2026-12-01: shared-gh-actions deploy.yml@4.7.8]
- One values file per environment: `values-<env>.yaml`.
  [verified 2026-12-01: deploy-facts.py]

## Environments

- Every satellite has `tst`, `acc` and `prd`. `crd`, `iws`, `oea`, `pnp`,
  `trx` and `zloket` also have `tst-2`, `acc-2` and `prd-2`, with their own
  deploy workflows. [verified 2026-12-01: deploy-facts.py --all,
  zloket deploy-prd-2.yml and deploy-facts.py zloket --envs]
- The `-2` environments are a newer platform. Production of `crd`, `oea`,
  `pnp` and `trx` already runs on `prd-2`; `iws` and `zloket` still serve
  production from `prd`. Check the current state with
  `deploy-facts.py --all --envs`, it changes over time.
  [verified 2026-12-01: GitHub deployment records, newest tag per environment]
- Two code lines: v1 is branch `develop` (deploys to `tst`, `acc`, `prd`),
  v2 is branch `develop-2` (deploys to the `-2` environments). A fix for a
  satellite with a live v1 environment gets a separate branch
  `feature/<TICKET>-v1`, branched from `develop`, with its pull request
  against `develop`. Never branch it from `develop-2` or open its PR
  against `develop-2`: GitHub then shows the whole v1/v2 difference.
  [verified 2026-12-01: David, crd PR #1141]
- A fix that must reach every satellite (for example a security fix) needs
  a pull request on both lines for each satellite that has both: `crd`,
  `iws`, `oea` and `zloket`. The v2 fix gets branch `feature/<TICKET>-v2`
  from `develop-2`. In DRUPAL-5059 the v2 fix for `iws` and `zloket` was
  forgotten at first. This is for fixes that follow the normal release. A
  hotfix for production starts from the production tag, see "Deploying". [verified 2026-12-01: git branches, DRUPAL-5059]
  [team candidate]
- Exceptions: pnp has no `develop-2`, its only line is `develop`, which
  deploys to `prd-2`. cms and activity-api only have `main`. trx still has
  a `develop` branch, but its v1 environment is no longer live (oeb-v1
  answers 404, last v1 deploy 2025-09-30), so it needs no v1 fix.
  [verified 2026-12-01: git branches, deployment records, live check]
- GitHub keeps a deployment record per environment, but other workflows
  (drush commands, reports) create records too, with a branch as ref. Only
  records with a version tag are real deploys on acc and prd.
  `acerta_env.py` filters on this.
  [verified 2026-12-01: zloket prd record of "C08b monthly production sales report"]
  [team candidate]
- contenthub and my-acerta (Drupal sites of other teams, only checked by
  `security-facts.py`) start their acc and prd deploys from `main` with the
  tag as `version` input. Their deployment record then says `ref: main`
  with the `main` commit of that moment, not the tag commit (my-acerta prd:
  record `e15bc0b2`, tag 2.10.2 is `c86bdcb0`). The running tag is only in
  the log of the deploy job the record links to; `deployed_from_main()` in
  `acerta_env.py` reads it there. Environments: `prd`, `acc`, `tst`, `dev`,
  `devtst`, no `-2`.
  [verified 2026-12-03: my-acerta deploy-prd.yml, run 44741202886,
  contenthub deploy job logs]
- The local checkout runs far ahead of production (trx: 219 commits ahead of
  the prd-2 tag on 2026-12-01). [verified 2026-12-01: deploy-facts.py trx --envs]

## Deploying

- Nothing goes to production without approval from Jan. This also holds
  for security fixes. Agents never start, propose to start or prepare a
  production deploy as if approval were given.
  [verified 2026-12-02: David] [team candidate]
- Every hotfix (any fix that must reach production before the next normal
  release, not only security fixes) works the same way: it starts from the
  release tag that runs on production now (`deploy-facts.py <project>
  --envs`, the "Production" column), never from `develop` or `develop-2`.
  Those branches hold unreleased work that would then go live with it. The
  approach per security Wednesday can differ and is decided on the day,
  but the start point is always the production tag.
  [verified 2026-12-02: David] [team candidate]
- The documented hotfix flow, same for v1 and v2:
  1. `git checkout <prod tag>`, then `git checkout -b hotfix/<JIRA-TICKET>`.
  2. When there is no release branch yet, create it from the same prod tag:
     `release/<MONTH-YEAR>` (for example `release/DECEMBER-2026`).
  3. Open a PR against the release branch, and a second PR against
     `develop` / `develop-2` so it is tested on tst.
  4. Tag the release branch, deploy that tag to acc, test, then to prd.
  5. Merge the release branch back into `develop` / `develop-2`.
  [verified 2026-12-02: https://acerta.atlassian.net/wiki/spaces/DRUPAL/pages/871366871,
  updated 2026-07-16]
- In practice the names vary. trx 2.0.6 and oea 3.3.56 were made this way
  but with the release branch named `hotfix/<what>-from-<tag>` (for example
  `hotfix/translation-fixes-from-2.0.5`) and ticket branches
  `feature/<TICKET>-hotfix` merged into it. The PR of the same ticket
  branch to `develop-2` (trx #1175, oea #1183) is still open, so the merge
  back was not done there. Several `hotfix/php` branches went straight into
  `develop` / `develop-2`, which is not the documented flow. Follow the
  Confluence names unless the team agrees otherwise.
  [verified 2026-12-02: git merge-base and tags in trx and oea, PR lists]

- Deploys to acc and prd are manual `workflow_dispatch` runs ("D02", "D03")
  with a git tag as `version` and a `deploy-type`: `schema-deploy` (default)
  or `rolling-deploy`. [verified 2026-12-01: trx deploy-prd.yml]
- "A05 Build Tag" builds the images for a tag, "A01" builds and deploys the
  latest code to tst. [verified 2026-12-01: workflow names in trx]
- After `helm upgrade`, a `schema-deploy` runs
  `bash/updates/update_k8s_<env>.sh` in the drush pod (`drush updb`, `cim`,
  `deploy:hook`). Database updates never go through the web page
  `update.php`. [verified 2026-12-01: shared-gh-actions deploy.yml@4.7.8,
  oea update_k8s_prd-2.sh]

## Building images

- Helm never runs composer. The images are built by the shared workflows
  `build-image-php-fpm.yml` and `build-image-nginx.yml`: `composer install
  --no-dev` (without `--no-scripts`, so `post-install-cmd` runs), then
  "Remove test fixtures", then `docker build`, which copies `docroot/` and
  `vendor/` into the image. To leave a file out of production, remove it in
  a composer script, so local and production behave the same.
  [verified 2026-12-01: shared-gh-actions build-image-*.yml@4.7.8]
- `docroot/core/install.php` is part of the `drupal/core` package, so
  scaffold cannot skip it, a composer script has to delete it.
  `docroot/update.php` is a scaffold file, skipped with
  `"[web-root]/update.php": false`. A scaffold `false` does not delete a
  copy that already exists, so the satellites also run
  `rm -f docroot/update.php`. [verified 2026-12-01: drupal/core
  composer.json, local test in trx] [team candidate]

## Composer lock files

- Changing `extra` in `composer.json` (for example scaffold `file-mapping`)
  changes the `content-hash` in `composer.lock`. Changing `scripts` does
  not. [verified 2026-12-01: composer validate in trx]
- The lock files are written with composer 2.9 (`plugin-api-version`
  2.9.0), ddev runs 2.11. Running `composer update --lock` with 2.11 adds
  noise (`published-time`, `plugin-api-version`). In crd and cms even
  `update --lock` with 2.9 added packages, because their lock files do not
  fully match what composer would resolve today. Safest way to refresh only
  the hash: compute it with
  `Composer\Package\Locker::getContentHash(file_get_contents('composer.json'))`
  from a composer 2.9 phar and replace that one line.
  [verified 2026-12-01: same hash as `update --lock` in trx] [team candidate]
- In `iws` and `zloket` on `develop-2`, `update --lock` fails completely,
  because of an existing conflict (`drupal/toolbar` wants a newer core).
  The `getContentHash()` route works there. Inside ddev, copy the composer
  binary to a `.phar` file first (`cp $(which composer) /tmp/c.phar`),
  otherwise PHP cannot load it. Check the method first: the hash of the
  unchanged `composer.json` must equal the hash already in the lock.
  [verified 2026-12-01: DRUPAL-5059 v2 in iws and zloket] [team candidate]

## Pull request checks

- `lint / sniffer`, `run-tests / testing` and `run-sonarqube / Tests` fail
  on most pull requests, also on the main branches. David ignores them. The
  Sonar failures are configuration errors ("mandatory properties
  sonar.projectKey", "Automatic Analysis is enabled").
  [verified 2026-12-01: DRUPAL-5059 PRs, David]

## Following GitHub

- `gh` on this machine can read runs of the Acerta repositories.
  [verified 2026-12-01: gh run list on transactions-2]
- There is no kubectl context on this machine, so cluster state cannot be
  read locally. [verified 2026-12-01: kubectl config get-contexts]

## Open questions

- What exactly is the difference between `schema-deploy` and
  `rolling-deploy`? (look in shared-gh-actions deploy.yml)
- When will `iws` and `zloket` move production to `prd-2`, and when is the
  old `prd` switched off?
