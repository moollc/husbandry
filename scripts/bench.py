#!/usr/bin/env python3
"""Portable bench helpers. Standard library only. Speaks the installed Herdr."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
KINDS = {
    'cursor': 'agent',
    'codex': 'codex',
    'claude': 'claude',
    'grok': 'grok',
    'gemini': 'gemini',
    'opencode': 'opencode',
}
# Tests may set this. Live runs detect from `herdr agent`.
DIALECT = None


def emit(value):
    print(json.dumps(value, indent=2))


def herdr_text(*args, timeout=15):
    result = subprocess.run(['herdr', *args], capture_output=True, text=True, timeout=timeout)
    return (result.stdout or '') + (result.stderr or '')


def detect_dialect():
    global DIALECT
    if DIALECT is not None:
        return DIALECT
    try:
        agent = herdr_text('agent')
        wait = herdr_text('agent', 'wait')
        pane = herdr_text('pane')
    except (OSError, subprocess.TimeoutExpired):
        agent, wait, pane = '', '', ''
    start = 'argv' if '-- <argv' in agent or '<argv...>' in agent else 'kind' if '--kind' in agent else 'unknown'
    DIALECT = {
        'start': start,
        'prompt_wait': '--wait' in agent,
        'wait': 'status' if '--status' in (agent + wait) else 'until' if '--until' in (agent + wait) else 'unknown',
        'pane_current': 'pane current' in pane,
        'pane_split_needs_id': 'pane split <pane_id>' in pane or 'pane split <pane' in pane,
        'source': 'herdr agent / herdr pane help',
    }
    return DIALECT


def call(*args, timeout=45):
    if os.environ.get('HERDR_ENV') != '1':
        raise RuntimeError('Live pane control needs a Herdr pane. Run scan first. Do not drive another session from outside.')
    result = subprocess.run(['herdr', *args], capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or 'Herdr command failed')
    try:
        data = json.loads(result.stdout)
    except ValueError:
        raise RuntimeError('Expected Herdr JSON, got: ' + result.stdout[:300])
    if data.get('error') or data.get('ok') is False or data.get('success') is False:
        raise RuntimeError(str(data))
    return data.get('result', data)


def context():
    pane = os.environ.get('HERDR_PANE_ID')
    ws = os.environ.get('HERDR_WORKSPACE_ID')
    if pane and ws:
        return pane, ws
    if detect_dialect().get('pane_current'):
        result = call('pane', 'current', '--current')
        body = result.get('pane', result)
        pane = body.get('pane_id')
        ws = body.get('workspace_id') or result.get('workspace_id')
        if pane and ws:
            return pane, ws
    raise RuntimeError('This pane did not expose HERDR_PANE_ID and HERDR_WORKSPACE_ID. Open the folder inside Herdr and retry.')


def agents():
    listed = call('agent', 'list')
    if isinstance(listed, list):
        return listed
    if isinstance(listed, dict):
        inner = listed.get('agents', [])
        return inner if isinstance(inner, list) else []
    return []


def python_launcher():
    for cmd in (['python3'], ['python'], ['py', '-3']):
        if not shutil.which(cmd[0]):
            continue
        try:
            result = subprocess.run(
                [*cmd, '-c', 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)'],
                capture_output=True,
                timeout=10,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0:
            return cmd
    return None


def kind_from_label(label):
    if not label:
        return None
    key = str(label).strip().lower()
    if key in KINDS:
        return key
    for kind, binary in KINDS.items():
        if binary == key:
            return kind
    return None


def workspace_pane_ids(ws):
    result = call('pane', 'list', '--workspace', ws)
    if isinstance(result, list):
        panes = result
    elif isinstance(result, dict):
        panes = result.get('panes', result.get('items', []))
        if not isinstance(panes, list):
            panes = []
    else:
        panes = []
    ids = set()
    for item in panes:
        if isinstance(item, str):
            ids.add(item)
        elif isinstance(item, dict) and item.get('pane_id'):
            ids.add(item['pane_id'])
    return ids


def record_seat(ws, state, seat, **fields):
    entry = dict(state['seats'].get(seat) or {})
    entry.update(fields)
    entry['seat'] = seat
    state['seats'][seat] = entry
    save(ws, state)
    return entry


def state_path(ws):
    return ROOT / 'scaffold' / ('runtime-' + hashlib.sha256(ws.encode()).hexdigest()[:10] + '.json')


def load(ws):
    path = state_path(ws)
    return json.loads(path.read_text()) if path.exists() else {'workspace_id': ws, 'seats': {}}


def save(ws, state):
    path = state_path(ws)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(state, indent=2) + '\n')
    temp.replace(path)


def matches(agent, ws):
    if agent.get('workspace_id') == ws:
        return True
    pid = agent.get('pane_id') or ''
    return pid == ws or pid.startswith(ws + '-') or pid.startswith(ws + ':')


def role_name(ws, seat):
    return 'b' + hashlib.sha256(ws.encode()).hexdigest()[:8] + '-' + seat


def whoami():
    if os.environ.get('HERDR_ENV') != '1':
        return 'bootstrap'
    pane, ws = context()
    live = agents()
    for seat, entry in load(ws)['seats'].items():
        if any(a.get('pane_id') == pane and a.get('name') == entry['name'] and matches(a, ws) for a in live):
            return seat
    return 'unassigned'


def claim():
    pane, ws = context()
    state = load(ws)
    live = agents()
    me = next((a for a in live if a.get('pane_id') == pane and matches(a, ws)), None)
    if not me:
        raise RuntimeError('Current agent is not detected yet. Do not claim another pane.')
    previous = state['seats'].get('consult')
    if previous and any(a.get('name') == previous['name'] and a.get('pane_id') != pane for a in live):
        raise RuntimeError('A consult is already live for this workspace.')
    for role, entry in state['seats'].items():
        if role != 'consult' and entry.get('pane_id') == pane:
            raise RuntimeError('A worker cannot become consult by calling claim.')
    name = me.get('name') or role_name(ws, 'consult')
    if not me.get('name'):
        call('agent', 'rename', pane, name)
    state['seats']['consult'] = {'name': name, 'pane_id': pane}
    save(ws, state)
    return state


def entry_for(seat):
    _, ws = context()
    entry = load(ws)['seats'].get(seat)
    if not entry:
        raise RuntimeError('Seat is not recorded: ' + seat)
    live = next((a for a in agents() if a.get('name') == entry['name'] and matches(a, ws)), None)
    if not live:
        raise RuntimeError('Seat is no longer live: ' + seat)
    return ws, entry, live


def ready(agent):
    return agent.get('agent_status', agent.get('status')) in ('idle', 'done')


def wait_args(name, status, timeout_ms):
    dialect = detect_dialect()
    cmd = ['agent', 'wait', name]
    if dialect['wait'] == 'status':
        cmd += ['--status', status]
    elif dialect['wait'] == 'until':
        cmd += ['--until', status]
    else:
        raise RuntimeError('Cannot wait: installed herdr agent wait dialect is unknown. Read herdr agent.')
    if timeout_ms:
        cmd += ['--timeout', str(timeout_ms)]
    return cmd


def prompt_worker(name, text, timeout_ms=120000):
    dialect = detect_dialect()
    args = ['agent', 'prompt', name, text]
    if dialect['prompt_wait']:
        args += ['--wait', '--timeout', str(timeout_ms)]
        call(*args, timeout=timeout_ms / 1000 + 15)
        return
    call(*args, timeout=45)
    wait_cmd = wait_args(name, 'idle', timeout_ms)
    call(*wait_cmd, timeout=timeout_ms / 1000 + 15)


def identify(seat):
    if whoami() != 'consult':
        raise RuntimeError('Only consult identifies workers.')
    ws, entry, live = entry_for(seat)
    if not ready(live):
        raise RuntimeError('Worker is not ready for identity handoff: ' + seat)
    state = load(ws)
    text = (
        f'You are {seat}. Live Herdr name: {entry["name"]}. Always call yourself {seat}. '
        f'Bench root: {ROOT}. Project root: {entry["project"]}. '
        f'Read {ROOT / "references/identity.md"} and {ROOT / "templates/prompt-ticket.md"}. '
        'Read the project instructions before project work. Do not claim consult. Do not spawn workers. '
        'Reply with your seat and both roots, then wait for a task. No project file edits during this handshake.'
    )
    prompt_worker(entry['name'], text)
    _, _, after = entry_for(seat)
    if not ready(after):
        raise RuntimeError('Identity handoff blocked or unfinished: ' + seat)
    state['seats'][seat]['handshake'] = 'settled; consult must read response'
    save(ws, state)
    return entry


def split_worker_pane(caller_pane, project, direction):
    dialect = detect_dialect()
    args = ['pane', 'split']
    if dialect.get('pane_split_needs_id') or not dialect.get('pane_current'):
        args.append(caller_pane)
    else:
        args += ['--current']
    args += ['--direction', direction, '--cwd', str(project), '--no-focus']
    split = call(*args)
    pane = (split.get('pane') or split).get('pane_id')
    if not pane:
        raise RuntimeError('Pane split did not return a pane_id.')
    return pane


def start_worker_on_pane(name, kind, pane, project):
    dialect = detect_dialect()
    if dialect['start'] == 'kind':
        return call('agent', 'start', name, '--kind', kind, '--pane', pane, timeout=90)
    if dialect['start'] == 'argv':
        raise RuntimeError(
            'This Herdr cannot attach an agent to an existing pane. Inspect pane '
            + pane + ' before retrying. No replacement pane was created.'
        )
    raise RuntimeError('Cannot start a worker: installed herdr agent start dialect is unknown. Read herdr agent.')


def start_worker_argv_split(name, kind, project, direction):
    binary = KINDS[kind]
    return call(
        'agent', 'start', name,
        '--split', direction,
        '--cwd', str(project),
        '--no-focus',
        '--', binary,
        timeout=90,
    )


def staff(args):
    requested = [] if args.seats == 'none' else [s.strip() for s in args.seats.split(',') if s.strip()]
    if len(requested) != len(set(requested)) or any(
        not re.fullmatch(r'[a-z][a-z0-9_-]{0,20}', s) or s == 'consult' for s in requested
    ):
        raise RuntimeError('Use distinct worker seat names of 1-21 lowercase letters, digits, _ or -.')
    project = Path(args.cwd).expanduser().resolve()
    if not project.is_dir():
        raise RuntimeError('Project directory does not exist: ' + str(project))
    if whoami() != 'consult':
        raise RuntimeError('Claim consult explicitly before staffing.')
    caller_pane, ws = context()
    state = load(ws)
    started = []
    for i, seat in enumerate(requested):
        live = agents()
        entry = state['seats'].get(seat)
        if entry:
            saved = entry.get('project')
            if not saved or Path(saved).expanduser().resolve() != project:
                raise RuntimeError('Existing seat belongs to a different project. Finish or release it before reassigning.')
            existing = next((a for a in live if a.get('name') == entry['name'] and matches(a, ws)), None)
            if existing:
                if not ready(existing):
                    raise RuntimeError('Existing seat is occupied or blocked: ' + seat)
                if not entry.get('handshake'):
                    identify(seat)
                    state = load(ws)
                continue
            if entry.get('pane_id') and not entry.get('handshake'):
                kind = entry.get('kind')
                name = entry.get('name') or role_name(ws, seat)
                dialect = detect_dialect()
                if kind and dialect['start'] == 'kind':
                    start_worker_on_pane(name, kind, entry['pane_id'], project)
                    identify(seat)
                    state = load(ws)
                    started.append(seat)
                    continue
                raise RuntimeError(
                    'Previous startup is incomplete in pane ' + entry['pane_id']
                    + '. Inspect that pane before retrying. No replacement pane was created.'
                )
        override = args.scout_kind if seat == 'scout' else args.builder_kind
        preference = ['codex', 'claude', 'cursor'] if seat == 'scout' else ['cursor', 'claude', 'codex']
        caller_agent = next((a for a in live if a.get('pane_id') == caller_pane), None)
        consult_kind = kind_from_label((caller_agent or {}).get('agent'))
        if consult_kind:
            preference = [consult_kind] + [k for k in preference if k != consult_kind]
        available = [k for k, binary in KINDS.items() if shutil.which(binary)]
        kind = override or next((k for k in preference + available if k in available), None)
        if kind not in available:
            raise RuntimeError(
                'No coding CLI on PATH for ' + seat
                + '. Scan, then install only the one CLI this user already uses if setup was requested.'
            )
        name = role_name(ws, seat)
        if any(a.get('name') == name for a in live):
            raise RuntimeError('Live name collision: ' + name + '. Inspect before reuse.')
        direction = 'right' if i == 0 else 'down'
        dialect = detect_dialect()
        if dialect['start'] == 'kind':
            pane = split_worker_pane(caller_pane, project, direction)
            record_seat(
                ws, state, seat,
                name=name, pane_id=pane, project=str(project),
                kind=kind, binary=KINDS[kind],
            )
            start_worker_on_pane(name, kind, pane, project)
        elif dialect['start'] == 'argv':
            before = workspace_pane_ids(ws)
            try:
                launched = start_worker_argv_split(name, kind, project, direction)
            except Exception:
                leaked = workspace_pane_ids(ws) - before
                if leaked:
                    record_seat(
                        ws, state, seat,
                        name=name, pane_id=sorted(leaked)[0], project=str(project),
                        kind=kind, binary=KINDS[kind],
                    )
                raise
            pane = None
            if isinstance(launched, dict):
                pane = (launched.get('pane') or {}).get('pane_id') or launched.get('pane_id')
            if not pane:
                created = workspace_pane_ids(ws) - before
                pane = sorted(created)[0] if created else ''
            record_seat(
                ws, state, seat,
                name=name, pane_id=pane, project=str(project),
                kind=kind, binary=KINDS[kind],
            )
        else:
            raise RuntimeError('Cannot start a worker: installed herdr agent start dialect is unknown. Read herdr agent.')
        identify(seat)
        state = load(ws)
        started.append(seat)
    result = {
        'status': 'HANDOFFS_SETTLED',
        'started': started,
        'seats': state['seats'],
        'dialect': detect_dialect(),
        'next': 'Read each identity reply. Then send a real ticket. A launched pane is not proof the work is correct.',
    }
    if project == ROOT:
        result['note'] = (
            'Project root is this bench folder. Pass --cwd <project> unless the task is to change the bench itself.'
        )
    return result


def roster():
    _, ws = context()
    state = load(ws)
    live = [a for a in agents() if matches(a, ws)]
    rows = ['# Roster', '', '| Seat | Call yourself | Live name | Pane | Status |', '|---|---|---|---|---|']
    for seat, entry in state['seats'].items():
        a = next((a for a in live if a.get('name') == entry['name']), {})
        rows.append(
            f"| {seat} | {seat} | {entry['name']} | {a.get('pane_id', 'absent')} | {a.get('agent_status', a.get('status', 'absent'))} |"
        )
    path = ROOT / 'scaffold' / ('roster-' + state_path(ws).stem + '.md')
    path.write_text('\n'.join(rows) + '\n')
    return {'path': str(path), 'workspace_id': ws}


def scan():
    clis = {k: shutil.which(v) for k, v in KINDS.items() if shutil.which(v)}
    herdr = shutil.which('herdr')
    missing = []
    if not herdr:
        missing.append({
            'id': 'herdr',
            'why': 'Needed to split panes and talk to other seats.',
            'how': 'Install Herdr for this OS if the user asked to set up the bench. Pause if the installer needs OS permission.',
        })
    if python_launcher() is None:
        missing.append({
            'id': 'python',
            'why': 'The helper needs Python 3.9+ (python3, python, or py -3).',
            'how': 'Use the OS package manager or the official python.org installer. Then rerun scan with that launcher.',
        })
    if not clis:
        missing.append({
            'id': 'coding-cli',
            'why': 'Need at least one of: Codex/GPT (codex), Claude (claude), or Cursor Agent (agent).',
            'how': 'Use the CLI they already pay for. Do not add a second provider unless they choose to spend.',
        })
    dialect = None
    if herdr:
        try:
            dialect = detect_dialect()
        except Exception as exc:
            dialect = {'error': str(exc)}
    return {
        'system': platform.system(),
        'architecture': platform.machine(),
        'python': sys.version.split()[0],
        'bench_root': str(ROOT),
        'inside_herdr': os.environ.get('HERDR_ENV') == '1',
        'herdr': herdr,
        'present_clis': clis,
        'package_managers': [v for v in ['brew', 'winget', 'scoop', 'apt-get', 'dnf', 'pacman', 'mise', 'nix'] if shutil.which(v)],
        'python_launcher': python_launcher(),
        'missing': missing,
        'install_policy': (
            'Scan first. If the user asked to set up the bench, install only missing required tools '
            '(Python if none, Herdr if none, one coding CLI they already use). Do not install extra CLIs. '
            'Pause for OS elevation, account sign-in, or a new paid product. Do not pause for each routine gap.'
        ),
        'authentication': 'A binary on PATH is not a signed-in account.',
        'dialect': dialect,
        'next': str(ROOT / 'references/bootstrap.md'),
    }


def doctor():
    return scan()


def install_skill(dest):
    dest = Path(dest).expanduser().resolve()
    if dest == ROOT:
        return {'status': 'already at destination'}
    if ROOT in dest.parents or dest in ROOT.parents:
        raise RuntimeError('Skill destination cannot contain or be inside the source package.')
    if dest.exists():
        raise RuntimeError('Destination exists. Keep it and pick a new folder: ' + str(dest))
    shutil.copytree(
        ROOT,
        dest,
        ignore=shutil.ignore_patterns(
            '.DS_Store', '__pycache__', '*.zip', 'runtime-*.json', 'roster-runtime-*.md', 'from-*.md', 'BOOTSTRAP.md'
        ),
    )
    return {'installed': str(dest)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ['doctor', 'scan', 'whoami', 'claim', 'roster']:
        sub.add_parser(name)
    staff_p = sub.add_parser('staff')
    staff_p.add_argument('--cwd', default=str(Path.cwd()))
    staff_p.add_argument('--seats', default='builder,scout')
    staff_p.add_argument('--builder-kind', choices=list(KINDS))
    staff_p.add_argument('--scout-kind', choices=list(KINDS))
    ident = sub.add_parser('identify')
    ident.add_argument('seat')
    wait = sub.add_parser('wait')
    wait.add_argument('seat')
    wait.add_argument('--status', choices=['idle', 'done', 'blocked', 'working', 'unknown'], default='idle')
    wait.add_argument('--timeout', type=int, default=120000)
    skill = sub.add_parser('install-skill')
    skill.add_argument('--dest', required=True)
    args = parser.parse_args()
    if args.command in ('doctor', 'scan'):
        emit(scan())
    elif args.command == 'whoami':
        print(whoami())
    elif args.command == 'claim':
        emit(claim())
    elif args.command == 'staff':
        emit(staff(args))
    elif args.command == 'identify':
        emit(identify(args.seat))
    elif args.command == 'roster':
        emit(roster())
    elif args.command == 'install-skill':
        emit(install_skill(args.dest))
    elif args.command == 'wait':
        _, entry, _ = entry_for(args.seat)
        status = 'idle' if args.status == 'done' and detect_dialect()['wait'] == 'status' else args.status
        emit(call(*wait_args(entry['name'], status, args.timeout), timeout=args.timeout / 1000 + 15))


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as e:
        print('ERROR: ' + str(e), file=sys.stderr)
        sys.exit(1)
