# Infrastructure (shared by all satellites)

How the infrastructure behind the satellites fits together: what sits in
front, clusters, gateway, namespaces, environments. What runs where comes
from `~/agent-work/bin/deploy-facts.py --all --envs`, how code gets there
from `~/agent-work/deploy/platform.md`.

Status per entry: `[verified YYYY-MM-DD: <source>]` or `[hypothesis]`.
Never store secrets, license keys, phone numbers or names of people.

Besides the satellites, `~/projects` holds other repositories of the Acerta
organisation (message brokers, test suites, tools). The standup reports
every one that is missing from the line below, also when it turned out not
to be a running system. Keep it on one line, the script reads it.

Systems checked: none.

## Request path

- Public sites go internet → Azure Front Door → F5 BIG-IP → cluster.
  zelfstandigenloket.be and labelcms.acerta.be answer with an
  `x-azure-ref` header (Front Door) and a `BIGipServer~PRD~...` cookie (F5).
  [verified 2026-12-02: response headers of the home page]
- F5 (module ASM) is the WAF for public websites. Azure Front Door
  gradually takes over that role. The page is marked deprecated and points
  to the EA space.
  [verified 2026-12-02: https://acerta.atlassian.net/wiki/spaces/ACEARCH/pages/745373781]
- Inside the cluster, the shared chart links every site through an
  HTTPRoute to the gateway `acerta-io-http-gateway` (namespace
  `envoy-gateway-system`) on `ingress_hostname`, and sends traffic to
  varnish, then nginx, then php-fpm.
  [verified 2026-12-02: aks-helm-charts-drupal templates/http_route.yaml@kubernetes-1.44.0]
  [team candidate]

## Clusters and environments

- The internal hostnames `*.prd.iwsz.acerta.io` resolve to a private IP
  address (for example `10.220.15.250`), so they are only reachable from
  the internal network. varnish and nginx answer there.
  [verified 2026-12-02: getent and headers of oea-v2.prd.iwsz.acerta.io]
- The satellites run on the AKS clusters `aks-ace-acc-iwsz` and
  `aks-ace-prd-iwsz`.
  [hypothesis: named on https://acerta.atlassian.net/wiki/spaces/IPOSTEAM/pages/1489797141, not seen in code yet]

## Open questions

- Which WAF rules are active in blocking mode for the satellites, on Front
  Door and/or F5? Known so far: `install.php` and `update.php` are blocked
  [verified 2026-12-02: confirmed to David]. Still open: on which layer,
  for which hosts, and does it also cover the internal hostnames? Ask:
  I&P Infrastructuur (Confluence space IPOSTEAM).
- `oea.acerta.be` and `crd.acerta.be` (`ingress_hostname_public` in the
  values files) do not resolve in public DNS. Are these apps internal only,
  or published under another name?
- Where do the Terraform repositories live (`tf-drupal-iwsz`,
  `tf-rancher-aks-v2`, named on Confluence page "Recurring tasks")? They are
  not in the Acerta-Starters-en-Zelfstandigen GitHub organisation.
- What is the status of the Harvester / Rancher cluster migration for the
  iwsz clusters (Confluence: "Harvester - AKS cluster migration -
  Procedures")?
