# Husbandry

A Herdr consult bench. First pane is consult. It scans, then staffs from the task.

## Get it

Clone it. Or let the agent clone it. The files have to be accessible locally. Herdr has to open that folder.

```text
git clone https://github.com/moollc/husbandry
```

Then open that folder in Herdr, not only in an IDE. In the first pane say:

> Set this up for my project at `<path>`. Goal: `<goal>`.

Or, already in Herdr:

> Set this up from https://github.com/moollc/husbandry for my project at `<path>`. Goal: `<goal>`.

That second line is fine if consult clones first, then claims in that folder. Do not skip the clone. Cursor "open repo" is a clone with extra UI. Same thing.

You need Herdr, Python 3.9+, and one coding CLI you already use. If those are missing and you asked to set it up, consult installs only the gaps. It stops for sudo, a login window, or a new paid app. It does not install a stack just in case.

If you only open this folder in Cursor or VS Code, it can scan and install. It cannot staff builder and scout until the folder is open inside Herdr.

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
