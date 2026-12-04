# agent-work

My own AI instructions for work at Acerta. Private repository, because it
holds work information. Personal rules that are not tied to work live in
`~/agent-system`.

## How it is linked

| Link | Target | Effect |
|---|---|---|
| `~/projects/AGENTS.md` | `AGENTS.md` | Loaded in every session under `~/projects` |
| `~/projects/.opencode` | `opencode/` | Agents, skills and config for `~/projects` |

OpenCode looks for `AGENTS.md` and `.opencode` in every folder from the
working directory up to the home folder, so everything under `~/projects`
picks this up.

Because `~/projects/.opencode` is a symlink, the background service does
not always notice new files in it. Run `/reload` in OpenCode after adding an
agent or skill. Check with `opencode debug agents` from a project folder.
Changing an existing agent file needs `/reload` too: a subagent kept its
old `permissions` until then, while `opencode run --standalone` already
used the new ones. [verified 2026-12-04: phpstorm permissions of infra]

Agents with `mode: all` can also be started by another agent as a subagent.
The subagent keeps its own permissions, so a read-only agent stays read
only. This only works in sessions under `~/projects`, like the agents
themselves. [verified 2026-12-02: https://opencode.ai/docs/agents]

In the V2 TUI, `@` only searches files, so `@infra` does not start an
agent. Pick an agent with `Shift+Tab`, `/agents` or `Ctrl+X A`, or ask the
current agent in plain text to use a subagent.
[verified 2026-12-02: https://opencode.ai/docs/cli/tui]

## Contents

| Path | What |
|---|---|
| `AGENTS.md` | Always loaded at work: production read only, module layout, QA test data |
| `opencode/opencode.jsonc` | Team instructions workaround, knowledge plugin, deploy safety net |
| `opencode/agents/qa.md` | Finishes QA and releases a module, step by step |
| `opencode/agents/satellite.md` | Expert per satellite: modules, traffic, queues, flows |
| `opencode/agents/deploy.md` | Deploy expert for all satellites: Helm, workflows, GitHub runs. Read only, enforced |
| `opencode/agents/security.md` | Security expert: after a Drupal advisory, are we hit per environment, can a WAF help, patch locally on request. Never commits or deploys, enforced |
| `opencode/agents/infra.md` | Infrastructure guide: Front Door, F5, gateway, clusters, pods, explained simply. Reads repos, Confluence and public DNS. Read only, enforced (Atlassian write tools and kubectl blocked) |
| `sites/<site>.md` | Knowledge per satellite, loaded automatically in that project (also from a module folder inside it) |
| `sites/_platform.md` | Knowledge shared by all satellites, loaded in every session under `~/projects` |
| `sites/_template.md` | Structure for a new satellite |
| `deploy/platform.md` | Deploy knowledge shared by all satellites |
| `deploy/<site>.md` | Deploy knowledge for one satellite, created when needed |
| `security/platform.md` | Security knowledge for all satellites: mitigations, WAF, open questions |
| `infra/platform.md` | Infrastructure knowledge for all satellites: request path, clusters, open questions |
| `bin/security-facts.py [<project> ...]` | Which security advisories hit each environment and branch, writes `~/security/<date>.md`. Uses the `drupal-security` skill of `~/agent-system` |
| `bin/site-facts.py <site>` | Facts that change per release: modules, versions, APIs, queues |
| `bin/deploy-facts.py <site> [--runs N]` / `--all` | Helm, environments, workflows, upstream versions, recent runs |
| `bin/deploy-facts.py <site> --envs` / `--all --envs` | Which tag runs on which environment, and how far local is ahead |
| `bin/module-facts.py [<module>] [--drift] [--remote \| --env live]` | Which shared module runs where, in which version |
| `bin/acerta_env.py` | Shared helper: real deploys per environment from GitHub deployment records |
| `bin/standup.py` | Morning report in `~/standup/<date>.md`, runs on working days at 8:30 |
| `bin/dashboard.py` | Personal dashboard `~/dashboard/index.html`: security, deploys, GitHub, Jira, local work. Reuses the sections of the scripts above, runs every hour on working days |
| `bin/dashboard-serve.py [--ensure]` | Serves the dashboard on http://localhost:8765 (127.0.0.1 only). `--ensure` starts it in the background, called from `~/.zshrc` and the dashboard job |
| `modules/<module>.md` | Knowledge per shared module, structure in `modules/_template.md` |
| `opencode/skills/standup` | Summarizes the standup report and proposes today's focus |
| `opencode/skills/update-projecten` | Updates all projects in `~/projects` |
| `opencode/skills/sprint-retros` | Prepares and processes sprint retros in `~/retros` |

## How knowledge grows

Facts that change with every release come from the scripts in `bin/`, so
they never go stale. Knowledge that a script cannot find (why, how,
pitfalls) lives in `sites/` and `deploy/`. Agents propose additions at the
end of a task, following `~/agent-system/rules/knowledge.md`, and only write
after approval. The `project-knowledge` plugin from `~/agent-system` loads
`sites/_platform.md` into every session, and `sites/<project>.md` into every
session in that project. It finds the project by walking up from the
session folder, so a session started in
`~/projects/oea/docroot/modules/acerta/<module>` still gets `oea.md`.

No script keeps a list of projects. `satellites()` and `systems()` in
`bin/acerta_env.py` look in `~/projects` every run: a system is a repository
of the Acerta organisation, a satellite is a system with a Helm chart and
Drupal core. The standup lists every one that is missing from "Satellites
checked" in `sites/_platform.md` or "Systems checked" in
`infra/platform.md`. The `satellite` or `infra` agent then checks it,
proposes what to add, and writes only after David approves.

Adding a new satellite: clone it into `~/projects`, the standup does the
rest. A knowledge file `sites/<project>.md` follows `_template.md` and is
only created when there is something to remember.
Adding a new kind of expert: one agent file, one knowledge folder, and a
facts script when part of the knowledge can be read from files.

## Safety

- The standup job is an OpenCode automation (shell, no AI): working days at
  8:30 Europe/Brussels, runs `bin/standup.py`. Manage it by asking OpenCode
  to list, pause or delete automations.
- The security job is an OpenCode automation too (shell, no AI): Wednesdays
  at 20:00 Europe/Brussels, runs `bin/security-facts.py`. It only writes a
  report, it never patches.
- The dashboard job is an OpenCode automation (shell, no AI): working days
  every hour from 8:00 to 18:00 Europe/Brussels, runs `bin/dashboard.py`.
  It also refreshes `~/security/<date>.md`. Created from `~/projects`.
- The security feed job is an OpenCode automation (code, no AI unless
  something is new): every 15 minutes it reads the drupal.org core, contrib
  and PSA feeds. Only for a new item it starts the `security` agent, which
  writes `~/security/<date>-briefing.md` and never patches.
- Automations belong to the folder of the session that created them, and
  `automation.list` only shows those of the current folder. To see them
  all: `opencode api get "/api/experimental/automation?location[directory]=<folder>"`.
  [verified 2026-12-02: automation.list in ~/projects against the API]
- Every agent in `~/projects` must ask before starting a workflow or
  changing a deploy, cluster or secret (`permissions` in
  `opencode/opencode.jsonc`).
- The deploy agent cannot do any of that at all, and can only write in
  `deploy/`. Verified on 2026-12-01 with `opencode run --auto`.
- The satellite agent can only write in `sites/`.
- The read only agents (deploy, infra, security, satellite) only get the
  PhpStorm debugger tools that read. Stepping, evaluating and changing
  breakpoints is denied, see `~/agent-system/skills/phpstorm-debug`.

## Relation to the team toolkit

The team shares instructions, skills and agents through the composer
package `acerta/ai-toolkit` (`vendor/acerta/ai-toolkit`). Facts about
Acerta and its sites belong there. This repository only holds my own way of
working. Do not copy team rules into it.

## Open points for the team toolkit

- `bin/sync-skills.sh` links the shared instructions as `agents.md` in
  lower case. OpenCode only looks for `AGENTS.md`, so on Linux the team
  instructions were never loaded (verified on 2026-12-01 with a test session
  in `trx`). `opencode/opencode.jsonc` works around this locally. The real
  fix belongs in ai-toolkit, and needs care for `pnp`, which already tracks
  its own `AGENTS.md`.
- `shared/AGENTS.md` refers to `.ai-toolkit/transcripts/`, but the package
  is installed in `vendor/acerta/ai-toolkit`.
- `shared/AGENTS.md` asks at the start of every session whether a transcript
  should be saved. Now that the file is loaded, that question will show up.
