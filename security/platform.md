# Security (shared by all satellites)

Security knowledge for every Drupal satellite: mitigations, what sits in
front of the sites, which environments are really reachable. Which
advisories hit which environment comes from
`~/agent-work/bin/security-facts.py`, not from this file.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.

## Mitigations

## Checking and patching

- `drush pm:security` no longer exists in Drush 13. `composer audit`
  replaces it and knows SA-CORE and SA-CONTRIB through packages.drupal.org.
  [verified 2026-12-02: drush LegacyCommands.php, composer audit on cms]
  [team candidate]
- Core is required differently per satellite: oea and pnp pin an exact
  version (`11.4.14`), cms, iws and zloket use a range (`^11.3`, `^10.3`).
  With an exact pin a security update also needs a `composer.json` change.
  [verified 2026-12-02: composer.json of those satellites]

## Open questions

- Are the old v1 environments (`prd`, `acc`) of satellites that already run
  live on `prd-2` still reachable from the internet? They still get
  deploys and run older core versions.
- WAF questions live in `~/agent-work/infra/platform.md`.
