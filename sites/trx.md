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
- Upselling tiles: `<acerta-upselling-tiles>` is in the MyAcerta `main.js`
  that `acerta_webcomponent` already loads (inputs `language`, `appid`,
  `defaultCollapsed`). It calls `/myacerta/api/upselling-tiles?lang&referer
  &app-id` without a token, referer is `location.pathname + hash`. Old TRX
  uses `app-id=TRX` with page `/TRX/summary`. New TRX runs under `/TRXO` on
  the same host, so it needs its own tile groups (or app regex) in MyAcerta.
  [verified 2026-12-03: main.js on acerta-cdn.be, live API call,
  helm/templates-prd-2/http_route.yaml] [team candidate]

## Queues and messages

- Locally the `crd` transports use a plain `amqp:` DSN, where the other
  satellites use `amqp+bunny:`.
  [verified 2026-12-02: config/splits/acerta_apis_local]

## Flows and forms

- No webforms in `config/sync`. [verified 2026-12-01: site-facts.py]
- "Submit request" is the Drupal form `TrxFinalizeButtonForm` in
  `trx_registration`, not Angular. The button looks at `field_crd_state` of
  the registration, the click at the Commerce order (transition `place`).
  After `place`, `RequestStateChangeSubscriber` (`crd_frontend_registration`)
  sets the registration to `NEW`, and saving it sends it to CRD.
  [verified 2026-12-03: TrxFinalizeButtonForm.php,
  RequestStateChangeSubscriber.php 6.0.8] [team candidate]

## Pitfalls

- CRD `crd_request.field_comments` is a `string` of at most 255
  characters, TRX `registration.field_comments` is a `string_long`.
  Browsers send a line break in a textarea as `\r\n`, so 255 characters in
  the browser can be more on the server. CRD then answers 400 and the
  request stays in draft (DRUPAL-5127).
  [verified 2026-12-03: field storage config in crd and trx, rest_log on
  crd prd-2] [team candidate]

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
