# CLI and helpers

Use a detected Python launcher and the absolute path to `scripts/bench.py`, for example `python3 scripts/bench.py scan`.

- `scan` / `doctor`: what is present vs missing. No installs.
- `whoami`: `bootstrap` outside Herdr; a recorded seat or `unassigned` inside it.
- `claim`: this pane becomes consult.
- `staff --cwd <project> --seats builder,scout`: start missing workers in this Herdr's dialect.
- `identify <seat>`: retry identity after a failed handshake.
- `wait <seat> --status idle --timeout 120000`: always pass `--status` to this helper. It translates to Herdr `--until` when that binary still uses it.
- `roster`: write this workspace roster.
- `install-skill --dest <new folder>`: copy the package. Will not overwrite.

Read installed `herdr agent` and `herdr pane` before live work. Help on the box wins.

A current Herdr often starts workers like:

```text
herdr agent start <live-name> --split right --cwd <project> --no-focus -- agent
```

Not `--kind` / `--pane` unless `herdr agent` still shows those flags.

Prompt is paste plus Enter:

```text
herdr agent prompt <live-name> <text>
herdr agent wait <live-name> --status idle
```

Do not add `--wait` on prompt unless help lists it. Do not send a second Enter unless the composer still holds the text.

Context comes from `HERDR_PANE_ID` and `HERDR_WORKSPACE_ID`. Do not guess IDs. Do not use the user's focused pane as a target.

Read with `herdr agent read <live-name> --source recent-unwrapped --lines 120`.
