---
name: standup
description: Morning standup for David. Summarizes the Jira sprint, his tickets, stuck tickets, failed GitHub runs, deploys, open PRs and local work in progress. Use when David says "standup", "waar zitten we", or asks what needs attention today.
---

# Standup

1. Run `~/agent-work/bin/standup.py`. It refreshes `~/standup/<today>.md`
   in about 15 seconds. A scheduled job also writes it every working day at
   8:30, but always refresh so the data is current.
2. Read the report. Do not paste it back, David can open it himself.
3. Give a short summary in Dutch, in this order, and only what needs
   attention:
   - **Gisteren gedaan**: two or three lines at most, per ticket rather than
     per repository (one ticket often touches many repositories). Mention
     commits that are not pushed yet.
   - **Jouw tickets**: status, and what the next step is for each.
   - **Blokkerend**: failed runs on `develop-2`, `develop` or `main`, with
     the likely cause in one line. Group repeating failures (for example the
     nightly kernel tests failing on every satellite) into one point, that
     usually means one shared cause.
   - **Jouw PR's**: which have failing checks or wait for review.
   - **Vastgelopen**: the few stuck tickets that matter most for the team,
     not the whole list.
   - **Wat veranderde**: tickets that moved to a test or release status,
     because someone may need to test or deploy them.
   - **Lokaal**: uncommitted work or unpushed commits David may have
     forgotten.
   - **Nog niet nagekeken**: a satellite or system from the section "Not
     checked by the agents yet". Propose to check it: for a satellite, the
     `satellite` agent verifies the entries of `sites/_platform.md` for it;
     for another system, the `infra` agent finds out what it is and how it
     connects. They propose additions and write only after David approves,
     then add the name to the "checked" line.
4. End with a proposal for today's focus (at most three points) and ask
   David what he wants to start with.

Every ticket, run and PR gets its full clickable URL. Investigate a failed
run only when David asks, then follow the deploy agent's approach.
