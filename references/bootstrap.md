# Bootstrap

Scan first. Install only what is missing for this workflow. If they already have Herdr and one coding CLI, skip install and go to work.

Always run the helper with a detected Python launcher. Do not treat `scripts/bench.py` as an executable.

```text
python3 /absolute/path/to/this-folder/scripts/bench.py scan
python /absolute/path/to/this-folder/scripts/bench.py scan
py -3 /absolute/path/to/this-folder/scripts/bench.py scan
```

Try `python3`, then `python`, then `py -3`. If none exist, install Python 3.9+ with the OS package manager (`winget`, `apt`, `brew`) or the installer from python.org. Then rerun scan with that same launcher. Do not invent a `python` command that is not on PATH.

## 1. Scan

`scan` reports OS, what is on PATH, the Python launcher, Herdr dialect and a missing list. It does not install.

Need, at most:

- Python 3.9+ (to run the helper)
- Herdr (to split panes)
- One coding CLI they already use: `codex` (GPT), `claude`, or `agent` (Cursor Agent)

Do not install extra CLIs so they have options. Do not install Homebrew, Node or project packages unless this task needs them. A binary on PATH is not proof they are signed in.

## 2. Install only the gaps

If the user asked to set up the bench, that covers routine missing required tools: Python, Herdr, and one CLI they already use.

Pause and ask for:

- OS elevation or App Management
- Account sign-in
- A new paid product they do not already have

Do not pause for each routine package once setup was requested. Do not install a second provider unless they choose to spend.

If Herdr is already installed, do not run `herdr update` unless they asked.

## 3. If they are already in Herdr

The pane they are talking to is consult. Clone if the files are not accessible locally. Claim this pane: `python3 scripts/bench.py claim`. Staff from the task. Do not start another consult. Do not make a new Husbandry workspace just to host a new agent. Do not reinstall what scan said is present.

## 4. If they are not in Herdr yet

After required tools exist: start Herdr, open this folder, talk in the first pane. That pane is consult. Do not start a second agent to be consult. Do not drive some other focused Herdr session from outside.

Read installed `herdr agent` and `herdr pane`. Those flags win.

## 5. Prove it

One harmless scout ticket: name the project entry point, write it to a handoff file under this package. Consult reads that file. Then do their real task.

Record facts in `scaffold/BOOTSTRAP.md` with no secrets.
