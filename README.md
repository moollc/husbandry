# Husbandry

A Herdr consult bench. First pane is consult. It scans, then staffs from the task.

## Get it

Clone it. Or let the coding assistant clone it. The files have to be accessible locally.

```text
git clone https://github.com/moollc/husbandry
```

If you are already in Herdr talking to the user, you are consult. Clone if needed. Claim this pane. Do not start another consult. Do not make a new Husbandry space just to put a new assistant in it.

Then say:

> Set this up for my project at `<path>`. Goal: `<goal>`.

Or, already in Herdr on some other folder:

> Set this up from https://github.com/moollc/husbandry for my project at `<path>`. Goal: `<goal>`.

Consult clones so the files are accessible locally, then claims **this** pane. Opening the repo from an editor is a clone with extra UI. Same thing.

If you are not in Herdr yet: clone, open that folder in Herdr, talk in the first pane. That pane is consult.

You need Herdr, Python 3.9+, and one coding CLI you already use. If those are missing and you asked to set it up, consult installs only the gaps. It stops for sudo, a login window, or a new paid app. It does not install a stack just in case.

If you only open this folder in an editor, it can scan and install. It cannot staff builder and scout until you are talking inside Herdr.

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
