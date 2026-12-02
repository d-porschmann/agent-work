# Security (shared by all satellites)

Security knowledge for every Drupal satellite: mitigations, what sits in
front of the sites, which environments are really reachable. Which
advisories hit which environment comes from
`~/agent-work/bin/security-facts.py`, not from this file.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## Mitigations

- SA-CORE-2026-017 and -019 go through `/core/install.php`. nginx blocks
  that path (`location ^~ /core/install.php { return 404; }`) in the live
  tags of cms (2.1.6), trx (2.0.21) and pnp (1.0.6), not yet in iws
  (5.27.7), zloket (4.25.6), crd, oea and activity-api. iws and zloket have
  the rule on `develop-2` only. crd and oea use the nginx config of the base
  image `nginx-hardened`, which does not block it up to 3.1.14. Whether
  Front Door or F5 blocks it is unknown, see `infra/platform.md`.
  [verified 2026-12-02: docker/nginx/fastcgi.conf per live tag,
  docker-base-images nginx-hardened/fastcgi.conf@3.1.14]
- The WAF blocks `install.php` and `update.php`. Which hosts it covers is
  not known yet. Internal hostnames (`*.iwsz.acerta.io`) do not pass
  Front Door, so the WAF probably does not protect access from inside the
  network; nginx does.
  [verified 2026-12-02: confirmed to David, scope not confirmed]
  [hypothesis: internal traffic bypasses the WAF]

## Checking and patching

- `drush pm:security` no longer exists in Drush 13. `composer audit`
  replaces it and knows SA-CORE and SA-CONTRIB through packages.drupal.org.
  [verified 2026-12-02: drush LegacyCommands.php, composer audit on cms]
  [team candidate]
- Core is required differently per satellite: oea and pnp pin an exact
  version (`11.4.14`), cms, iws and zloket use a range (`^11.3`, `^10.3`).
  With an exact pin a security update also needs a `composer.json` change.
  [verified 2026-12-02: composer.json of those satellites]
- Drupal core does not register Symfony's `ObjectNormalizer`; our own
  modules do (`ikwilstarten_api`, `crd_serializers`, `servicenow`). So a
  Symfony serializer advisory about `ObjectNormalizer` reaches us through
  our own code, not through core REST or JSON:API. None of that code has
  properties typed as `UploadedFile` or another `\SplFileInfo` subclass, so
  GHSA-h38r-xrmh-cwhr is not exploitable here.
  [verified 2026-12-02: grep core, modules/acerta, modules/custom in all 8
  local checkouts, not per live tag] [team candidate]
- No satellite uses a contrib login module (`openid_connect`, `samlauth`,
  `cas`). OpenID Connect goes through our own `openid_connect_api_client`
  in `modules/acerta`, so contrib advisories about login modules do not hit
  us; a flaw there would come from our own code.
  [verified 2026-12-02: composer.lock of every live, acc and tst ref of all
  8 satellites]
- `drupal/webhook_receiver` is pulled in by the `composer.json` of
  `pnp_client`, but `pnp_client` stopped using it in 1.0.0 (commit
  `397a5b1`); the P&P webhook now goes through `/api/v1/notify`. The module
  is enabled in crd and iws, but no module registers a webhook plugin, so
  advisories for it do not hit us in practice. Cleanup: drop the dependency
  from `pnp_client` and uninstall it in crd and iws.
  [verified 2026-12-02: pnp_client git log, core.extension.yml per live ref,
  grep for WebhookReceiverPluginAnnotation]

## Open questions

- `/api/v1/notify` in `pnp_client` (`_access: 'TRUE'`) checks no token,
  although the comment in `pnp_client.routing.yml` says it does. Anyone who
  knows the URL can queue sync jobs. Does Front Door, F5 or the network
  shield this path?
  [verified 2026-12-02: NotifyController::process() in pnp_client 1.7.21]
- Are the old v1 environments (`prd`, `acc`) of satellites that already run
  live on `prd-2` still reachable from the internet? They still get
  deploys and run older core versions.
- WAF questions live in `~/agent-work/infra/platform.md`.
