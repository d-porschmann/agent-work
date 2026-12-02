# trx

Knowledge about this satellite that is not in the code at first sight.
Facts that change with every release come from
`~/agent-work/bin/site-facts.py trx`, not from this file. Knowledge shared
by all satellites is in `sites/_platform.md`.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## Purpose

- TRX (Transacties Boekhouder, "Order Entry Accountants") is the channel
  where accountants create, view, change and finalize requests (dossiers).
  [verified 2026-12-01: ai-toolkit docs/architecture.md]

## Modules

- `trx_angular_app` only contains an `.info.yml` and a README, no code.
  [verified 2026-12-01: docroot/modules/custom/trx_angular_app]

## Traffic between systems

- Calls to CRD go through `crd_api_client`, with base URI
  `{{api_crd_base_uri}}/api/v1/`. The real URL per environment comes from
  the `acerta_apis_<env>` config splits.
  [verified 2026-12-01: config/sync/crd_api_client.client.yml, config/splits]

## Queues and messages

- Locally the `crd` transports use a plain `amqp:` DSN, where the other
  satellites use `amqp+bunny:`.
  [verified 2026-12-02: config/splits/acerta_apis_local]

## Flows and forms

- No webforms in `config/sync`. [verified 2026-12-01: site-facts.py]

## Pitfalls

## Open questions

- The team Copilot file `.github/copilot-instructions.md` (DRUPAL-4886,
  present in the other satellites) is missing in TRX on every remote
  branch. Forgotten, or on purpose?
  [verified 2026-12-02: remote branches, PRs #1207, #1210, #1213]
- `docroot/modules/acerta/iwp_autosave` exists as a git repository, but is
  not in `composer.json`, `composer.lock` or `core.extension.yml`. Leftover,
  or work in progress?
- Where does the Angular SPA live, and how is its build deployed?
- Which flows run through the exposed REST resources?
- How does David run drush on prd-2 for trx?
