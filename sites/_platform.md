# Platform (shared by all satellites)

Knowledge that applies to every Drupal satellite, not to one project.
Loaded in every session under `~/projects`. Knowledge for one satellite
goes in `sites/<project>.md`, deploy knowledge in `deploy/platform.md`.
Name the exceptions when something does not hold everywhere. The standup
reports every satellite in `~/projects` that is missing from the line
below. Keep it on one line, the script reads it.

Satellites checked: cms, crd, iws, oea, pnp, trx, zloket.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## Shared modules

- Shared modules follow a fixed pattern: repository
  `drupal-<module-with-hyphens>` in the Acerta-Starters-en-Zelfstandigen
  GitHub organisation, composer package `drupal/<module>` (not `acerta/`)
  served through Satis, placed in `docroot/modules/acerta/` through
  `installer-paths` in `composer.json`. Project specific modules live in
  `docroot/modules/custom`. Exception: `webform_alter` lives in
  `drupal-webform_alter`.
  [verified 2026-12-02: composer.json of all 7 satellites, composer
  remotes of all 56 modules in OEA] [team candidate]
- A new module must first be added to `satis.json` in the satis
  repository, under both `repositories` and `require`, through a PR.
  `trigger_satis.yaml` in a module only rebuilds entries that already exist
  there. Satis publishes tags and every branch (`dev-main`,
  `dev-feature/...`), and also rebuilds everything nightly at 4:00.
  [verified 2026-12-02: satis.json, .github/workflows/pages.yml, satis PR
  #15, p2/drupal/rest_logger~dev.json] [team candidate]
- A change to a shared module gets bumped in every satellite that runs
  that module, also when the change does not apply to that satellite.
  Check which satellites run it with `module-facts.py <module>`.
  [verified 2026-12-02: David, DRUPAL-5134] [team candidate]
- `api_client_base` gives every API client a timeout of 10 seconds unless
  the client config sets `timeout`. The connect timeout reads the same
  `timeout` key, so a separate `connect_timeout` setting is ignored.
  [verified 2026-12-02: CommonClientConfigurationTrait.php lines 36-37 in
  4.3.0 and 4.4.6]
- KBO lookups go browser > `POST /api/cbe/consult/entity` (`kbo_rest`) >
  `kbo` service > `{{api_gateway_base_uri}}/WSConsultKBO/8.0/`. Successful
  replies are cached for 10 minutes per enterprise number. KBO errors log in
  channel `cbe`. `kbo_rest` runs in oea, trx, iws and zloket.
  [verified 2026-12-02: ConsultKBOService.php line 93 in kbo 2.3.1 to
  3.0.6, kbo.services.yml, composer.lock]

## Configuration per environment

- Config splits per environment: `local`, `test`, `accept`, `production`
  (iws uses `tst`, `acc`, `prd`). Enabling a module on some environments
  only goes through the `module:` list of that split. PNP has no splits.
  [verified 2026-12-02: config/sync of all 7 satellites]
- API connection settings per environment (API gateway, CRD client,
  messenger transports, OpenID) live in the `acerta_apis_<env>` splits.
  cms has no `acerta_apis_local`.
  [verified 2026-12-02: config/sync and config/splits]

## Queues and messages

- The `crd` messenger transports (`crd`, `crd_consumer_1` to `_4`) use
  RabbitMQ locally (`amqp+bunny:` DSN, trx uses plain `amqp:`), and Azure
  Service Bus on test, accept and production: topic subscriptions with SQL
  filter rules on `lane`, DSN set through environment variables.
  Applies to crd, oea, trx, iws and zloket.
  [verified 2026-12-02: config/splits/acerta_apis_<env>, core.extension.yml]

## Logs for investigating incidents

- `rest_log` (contrib) logs every REST resource call in table `rest_log`
  (status, duration in ms, uri, payload). Enabled in crd, oea, pnp, trx and
  zloket. Kept 30 days, except crd: 180 days.
  [verified 2026-12-02: rest_log.settings.yml maximum_lifetime]
- `dblog` row limit is 1,000,000 in crd, oea, pnp and trx, 10,000 in iws
  and zloket.
  [verified 2026-12-02: dblog.settings.yml]
- In CRD `rest_log`, prefer searching by `id` or a narrow `created`
  window. An open period with `request_uri LIKE '%...%'` can't use an
  index and is very slow on production (a 3-day window did finish, after
  a long wait). Leave `request_header` and `request_cookie` out of the
  output, they can hold tokens.
  [verified 2026-12-03: CRD prd-2]

## Local testing

- Every satellite (and activity-api) has `ddev dupdate`. Always use that
  command, never call the script behind it directly. Use it whenever the
  local database is out of step with the code, and always right after a
  database import. It runs updb, imports config_ignore and the split
  configs first, then `cim`, deploy hooks and translations, which plain
  `drush deploy` skips. iwp-rabbitmq and iwp-servicebus do not have it.
  [verified 2026-12-02: .ddev/commands/web/dupdate identical in all 8
  (calls bash/updates/update_local.sh), David]
- When David says "update my projects", he means per project:
  `git fetch && git pull`, then `ddev composer install && ddev drush cr`.
  Run `ddev restart` first when `.ddev/config.yaml` changed in the pull.
  [verified 2026-12-02: David]
- Local database dumps of test environments live in
  `~/databases/import-ddev/` as `<site>-tst-2-<id>.sql.gz.zip`. Unzip
  first, then `ddev import-db --file=<file>.sql.gz`, then `ddev dupdate`.
  [verified 2026-12-02: zloket dump, given by David]

## Cypress

- `docker/cypress/Dockerfile` runs `npm ci` itself, so the Cypress version
  in CI comes from `package-lock.json`, not from the image tag
  `cypress/included:<version>`. A small difference between the two is fine.
  [verified 2026-12-03: oea/docker/cypress/Dockerfile before DRUPAL-5044,
  same file in crd] [team candidate]
- ddev runs Node 18 in crd, oea, pnp and zloket, Node 22 in cms and iws.
  Cypress 15.21 and 16 need Node 20 or higher, so `npm ci` shows
  EBADENGINE warnings there. Cypress itself runs on its own bundled Node.
  [verified 2026-12-03: ddev exec node -v, npm view cypress engines]
- The Cypress cronjob in `aks-helm-charts-drupal` (`kubernetes-1.44.0`,
  also older tags) sets `CYPRESS_TAGS` but checks `CYPRESS_INCLUDE_TAGS`.
  A tag from A05 or C03 never arrives, every run executes all tests.
  [verified 2026-12-03: templates/cronjob_cypress.yaml lines 54 and 63]
  [team candidate]
- Tags in Cypress: iwp-testing uses `@cypress/grep` (`--expose grepTags`
  in its own workflow). crd used `cypress-tags` without any tagged test,
  removed in DRUPAL-5131.
  [verified 2026-12-03: iwp-testing package.json and execute-tests.yaml,
  crd commit 063aaaa4d]

## Dependency updates

- The team skill for Drupal, Symfony and npm updates is `drupal-upgrade`
  in the composer package `acerta/ai-toolkit`, in each project at
  `vendor/acerta/ai-toolkit/skills/drupal-upgrade/SKILL.md`. Step 3c
  updates the root `package.json` only, step 3d audits all
  `package-lock.json` files without changing them.
  [verified 2026-12-02: vendor/ of crd, trx, oea, pnp] [team candidate]
- Symfony 8 cannot be installed while `drupal/core-recommended` pins
  Symfony to 7.4 (`symfony/serializer: ~v7.4.23`), and several packages
  require `^7.0`. Renovate PRs with Symfony 8 bumps can only go in with a
  Drupal core upgrade.
  [verified 2026-12-02 in crd only: composer.lock] [team candidate]
- `cweagans/composer-patches` 1.x does not notice when the content of a
  patch file changes. Delete the package folder and run `composer install`
  again, otherwise the old patch stays applied.
  [verified 2026-12-03 in cms only: composer-patches 1.7.3]
  [team candidate]
- Removing a module that comes in through composer takes two releases:
  first uninstall it through `core.extension.yml` (`cim` does the rest),
  then remove the code. Drupal needs the module code to uninstall it.
  [verified 2026-12-03: webhook_receiver in crd and iws, DRUPAL-5131]
  [team candidate]
- Legacy `allowed_formats` settings in `third_party_settings` only remain
  on `field_product_description` (product type default) in crd, oea and
  trx. The core setting there is empty, so allowed_formats 3.0.1 and 3.0.2
  behave the same.
  [verified 2026-12-03: config/sync and drush cget]
- npm security fixes without major bumps: `ddev exec npm audit fix
  --package-lock-only`, never `--force`. Only the lock changes, npm also
  updates a `yarn.lock` next to it (activity-api). A lock in format v1
  (iws) gets rewritten to v3, which gives a big diff.
  [verified 2026-12-03: DRUPAL-5131] [team candidate]
- iws and zloket v2 (`develop-2`) run Symfony 6.4 on an old Drupal core
  (10.6.1 and 10.3.1). Updating only `symfony/*` fails there:
  `drupal/core-recommended` pins a `symfony/polyfill-intl-idn` that
  composer blocks because of a security advisory. Update Drupal core
  first. Their v1 production runs core 10.6.21.
  [verified 2026-12-03: composer update --dry-run in iws and zloket,
  composer.lock of the prd tags]

## Pitfalls

- Symfony deprecations (`trigger_deprecation()`, which uses
  `@trigger_error()`) never reach the watchdog on any environment.
  `_drupal_error_handler_real()` only logs when
  `$error_level & error_reporting()` matches, and inside `@` PHP returns
  4437 (fatal errors only). `error_level: verbose` does not change this.
  This is Drupal core behaviour, so it applies to every satellite.
  [verified 2026-12-01: core/includes/errors.inc line 58, test script in
  the OEA container] [team candidate]
- PHPStan with `phpstan-deprecation-rules` does not report runtime
  deprecations that depend on how code is called, such as passing an
  options array to a Symfony `Constraint` (`Constraint.php` line 122).
  It only sees code marked `@deprecated`.
  [verified 2026-12-01 in OEA only: phpstan run on
  validation/src/Plugin/Validation/Constraint]
- A Drush listener in a module (`src/Drush/Listeners`) is only added during
  `ConsoleCommandEvent`, so it never hears that event for the running
  command. To run code at startup for both web and drush, use the
  `.module` file: it is loaded in `DrupalKernel::preHandle()`, which Drush
  also calls.
  [verified 2026-12-02: drush 13.7.6 DrupalBoot8.php line 206, debug test
  in OEA] [team candidate]
- Under drush the active error handler is not Drupal's but
  `Drush\Runtime\ErrorHandler`. It writes PHP notices to the drush output,
  not to the watchdog.
  [verified 2026-12-02: drush ev in OEA, drush 13.7.6]

## Open questions

