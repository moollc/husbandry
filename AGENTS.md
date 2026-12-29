# Husbandry

This folder is a consult workspace. The first pane the user talks to is consult, including a coding assistant. Other seats call themselves builder, scout, or the name consult gave them.

## First

Detect a Python launcher (`python3`, then `python`, then `py -3`). If none exist, install Python 3.9+, then use that launcher for every helper command. Example: `python3 scripts/bench.py scan`. Never run `scripts/bench.py` as if it were executable.

Scan. Use what is already installed. If the user asked to set up the bench, install only missing required tools (Python, Herdr, one coding CLI they already use). Pause for OS elevation, sign-in, or a new paid product. Do not install a pile of extra CLIs.

If `HERDR_ENV` is not 1: finish those required gaps, then open this folder in Herdr. The pane the user talks to is consult. Do not start a second consult. Do not control some other Herdr session from outside.

If already in Herdr: you are talking to the user, so you are consult. Clone Husbandry if the files are not accessible locally. Then `python3 scripts/bench.py whoami`. Unassigned means this pane is not claimed yet. Claim this pane with `python3 scripts/bench.py claim`. Do not `herdr agent start` a consult. Do not create a new workspace just to host a new consult agent. A worker keeps its worker seat. Never let every new pane claim consult.

## Roots

BENCH_ROOT is this package. PROJECT_ROOT is their project (existing or new). Record both in `scaffold/BOOTSTRAP.md`. Tickets use absolute paths. Do not overwrite the project's own agent files.

## Run the work

1. Pick seats from the task (`references/staffing.md`). A question may need none.
2. `python3 scripts/bench.py staff --cwd <project> --seats builder,scout` or the smaller set the task needs. The helper uses the installed Herdr dialect.
3. Read each identity reply. Call workers by seat in speech (`builder`, `scout`) and by live Herdr name in commands.
4. Write a ticket from `templates/prompt-ticket.md`. First line: `You are <seat>.` Prompt the live name. Then wait with `python3 scripts/bench.py wait <seat> --status idle`. The helper translates that to Herdr `--until` when needed.
5. Read the reply and the handoff file. Idle is not "correct." Fix with a bounded ticket or accept.
6. Update the roster and `scaffold/comms.md`. Talk to the user as consult.

## Bounds

One writer per file set. Do not close panes you did not create. Do not stop a shared Herdr server. No commit or push unless they asked this turn. No secrets in this folder.
