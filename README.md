# Husbandry

A Herdr consult bench. First pane is consult. It scans, then staffs from the task.

Open this folder. Point Herdr at it. Talk in the first pane. That pane is consult.

If a required tool is missing, consult scans PATH and installs only that gap when you already asked to set this up. It stops for sudo, a login window, or a new paid app. It does not install a stack just in case.

Say:

> Read AGENTS.md in this folder. Scan what I already have. Set up the bench for my project at <path>. Goal: <goal>.

If you are already in Herdr on this folder, skip install and go.

Always run the helper with Python, for example `python3 scripts/bench.py scan`.

Consult talks to you. Builder and scout talk as those seats. Project files stay in the project. Bench notes stay here.

Ready means consult read a real worker handoff file, not that a pane appeared.

## Checks

From this folder:

```text
python3 -m unittest discover -s tests -v
```

Those tests fake Herdr. They do not install anything. They do not touch live panes.

Open `flow.html` for the instruction-to-outcome node map.

made by [moo](https://github.com/moollc)
