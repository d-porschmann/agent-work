# Handleiding: dagelijks werken met de agents

Start OpenCode altijd in het project waar je aan werkt:

```bash
cd ~/projects/trx && opencode
```

Dan laden vanzelf: je persoonlijke regels, Drupal-regels, de Acerta-werklaag,
de teaminstructies uit ai-toolkit en de kennis van die satelliet.

## Wat typ je?

| Je wil | Typ | Wie doet het |
|---|---|---|
| Gewoon werken aan een ticket | je vraag, zoals altijd | `build` (je gekozen model) |
| Weten hoe iets werkt in een satelliet | `@satellite hoe loopt X van trx naar crd?` | `satellite` (Sonnet, high) |
| Weten wat waar draait, een run volgen, een mislukte build begrijpen | `@deploy waarom faalde de deploy van oea?` | `deploy` (Haiku, high), kan nooit zelf deployen |
| Security advisory: zijn we geraakt, moeten we patchen? | `@security moeten we patchen?` | `security` (Sonnet, high), patcht lokaal op vraag, commit nooit. Rapport staat elke woensdag om 20:00 klaar in `~/security/` |
| Snappen hoe de infrastructuur werkt | `@infra hoe komt een request van zelfstandigenloket.be bij drupal?` | `infra` (Sonnet, high), legt eenvoudig uit, leest repo's en Confluence, verandert nooit iets |
| Gedeelde module nakijken | `welke satellieten gebruiken kbo, en welke versie draait live?` | `build` met `module-facts.py` |
| Code laten nalezen | `@reviewer kijk mijn wijzigingen na` | `reviewer` (Sonnet, high) |
| QA afronden en releasen | wissel met **Tab** naar `qa`, kies Sonnet | `qa`, vraagt bij elke stap toestemming |
| Ochtendoverzicht | `standup` | skill, leest `~/standup/<datum>.md` |
| HTTP-verkeer bekijken | `neem verkeer op`, reproduceer, `klaar` | skill `charles-proxy`, gemaskeerd |
| Alle projecten bijwerken | `update projecten` | skill `update-projecten` |
| Retro voorbereiden of verwerken | `bereid de retro voor` | skill `sprint-retros` |

Zonder `@` kan `build` de juiste hulpagent ook zelf inschakelen, maar met `@`
is het zeker.

## Wanneer de AI iets wil onthouden

Na een taak waarin iets nieuws geleerd werd, krijg je een **Kennisvoorstel**.

- Akkoord: zeg "ok, schrijf maar bij". OpenCode vraagt dan nog toestemming om
  het bestand te wijzigen.
- Niet akkoord of fout: zeg wat er niet klopt. Zo wordt een fout niet als
  feit bewaard.

## Bij een bug: welke omgeving?

Zeg erbij waar het probleem zich voordoet (productie, acceptatie, test of
lokaal). Lokaal loopt ver voor op productie, dus de AI leest dan de code van
de tag die daar draait.

## Toestemmingen die je kan krijgen

- Workflows starten, `helm` of `kubectl`: het vangnet vraagt altijd eerst.
- Kennisbestanden wijzigen: alleen na jouw akkoord.

## Handig om te weten

- Na het toevoegen van een agent of skill in `~/agent-work`: typ `/reload`.
- Nakijken wat geladen is: `opencode debug agents` in een projectmap.
- Feiten zonder AI: `~/agent-work/bin/*.py --help`, bijvoorbeeld
  `deploy-facts.py --all --envs`.
