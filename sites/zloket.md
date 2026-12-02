# zloket

Knowledge about this satellite that is not in the code at first sight.
Facts that change with every release come from
`~/agent-work/bin/site-facts.py zloket`, not from this file.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## Pitfalls

- `crd_frontend_registration` uses the service
  `pnp_client_registration.product_registration_service`, but does not
  list `pnp_client_registration` as a dependency in its info.yml. When that
  module is off in the local database, Drupal no longer starts: every
  drush command, `drush cr` included, fails on
  `crd_frontend_registration.service_downsyncer`. Happened after a QA that
  left the local database behind. Fix: import a fresh test database and
  run `ddev dupdate`.
  [verified 2026-12-02: crd_frontend_registration.services.yml line 261,
  info.yml, key_value system.schema, David]

## Open questions
