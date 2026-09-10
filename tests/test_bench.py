"""Behavior checks using a simulated Herdr API. Never touches live panes."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('bench', Path(__file__).resolve().parents[1] / 'scripts/bench.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

ARGV = {
    'start': 'argv',
    'prompt_wait': False,
    'wait': 'status',
    'pane_current': False,
    'pane_split_needs_id': True,
    'source': 'test',
}


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bench test ')
        self.root = Path(self.temp.name)
        self.root_patch = patch.object(b, 'ROOT', self.root)
        self.root_patch.start()
        self.dialect_patch = patch.object(b, 'DIALECT', ARGV)
        self.dialect_patch.start()
        self.env = patch.dict(os.environ, {
            'HERDR_ENV': '1',
            'HERDR_PANE_ID': 'w1:p1',
            'HERDR_WORKSPACE_ID': 'w1',
        })
        self.env.start()
        self.calls = []
        self.live = [{'name': None, 'pane_id': 'w1:p1', 'workspace_id': 'w1', 'agent_status': 'idle'}]
        self.fail_prompt = False
        self.fail_start = False
        self.counter = 1
        self.call_patch = patch.object(b, 'call', side_effect=self.api)
        self.call_patch.start()
        self.path_patch = patch.object(b.shutil, 'which', return_value='/mock/tool')
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.call_patch.stop()
        self.env.stop()
        self.dialect_patch.stop()
        self.root_patch.stop()
        self.temp.cleanup()

    def api(self, *args, **kwargs):
        self.calls.append(args)
        if args[:2] == ('pane', 'current'):
            raise AssertionError('Do not use pane current on this dialect')
        if args == ('agent', 'list'):
            return {'agents': self.live}
        if args[:2] == ('pane', 'list'):
            return {'panes': [{'pane_id': a['pane_id']} for a in self.live]}
        if args[:2] == ('agent', 'rename'):
            self.live[0]['name'] = args[3]
            return {}
        if args[:2] == ('pane', 'split'):
            raise AssertionError('argv dialect starts with --split, no separate pane split')
        if args[:2] == ('agent', 'start'):
            self.assertNotIn('--kind', args)
            self.assertIn('--split', args)
            self.assertIn('--', args)
            binary = args[args.index('--') + 1]
            self.counter += 1
            pane = 'w1:p' + str(self.counter)
            self.live.append({
                'name': None if self.fail_start else args[2],
                'pane_id': pane,
                'workspace_id': 'w1',
                'agent_status': 'idle',
                'agent': binary,
            })
            if self.fail_start:
                raise RuntimeError('agent start failed')
            return {'pane': {'pane_id': pane}}
        if args[:2] == ('agent', 'prompt'):
            if self.fail_prompt:
                raise RuntimeError('identity failed')
            self.assertNotIn('--wait', args)
            return {}
        if args[:2] == ('agent', 'wait'):
            self.assertIn('--status', args)
            self.assertNotIn('--until', args)
            return {'agent_status': 'idle'}
        raise AssertionError('Unexpected call: ' + str(args))

    def staff(self, seats='builder,scout'):
        return b.staff(type('Args', (), {
            'seats': seats,
            'cwd': str(self.root),
            'builder_kind': None,
            'scout_kind': None,
        })())

    def test_bootstrap_without_herdr(self):
        with patch.dict(os.environ, {'HERDR_ENV': '', 'HERDR_PANE_ID': '', 'HERDR_WORKSPACE_ID': ''}):
            self.assertEqual(b.whoami(), 'bootstrap')
            self.assertFalse(b.scan()['inside_herdr'])
        self.assertEqual(self.calls, [])

    def test_unregistered_pane_is_not_consult(self):
        self.assertEqual(b.whoami(), 'unassigned')
        with self.assertRaises(RuntimeError):
            self.staff()

    def test_explicit_claim_then_staff_uses_live_dialect(self):
        b.claim()
        result = self.staff()
        self.assertEqual(result['status'], 'HANDOFFS_SETTLED')
        self.assertEqual(result['started'], ['builder', 'scout'])
        starts = [c for c in self.calls if c[:2] == ('agent', 'start')]
        self.assertEqual(len(starts), 2)
        self.assertIn('--', starts[0])
        prompts = [c for c in self.calls if c[:2] == ('agent', 'prompt')]
        self.assertEqual(len(prompts), 2)
        waits = [c for c in self.calls if c[:2] == ('agent', 'wait')]
        self.assertEqual(len(waits), 2)
        self.assertIn('You are builder', prompts[0][3])
        self.assertFalse(any('send-keys' in c for c in self.calls))
        self.assertFalse(any(c[:2] == ('pane', 'current') for c in self.calls))

    def test_workspace_isolation(self):
        self.live.append({'name': 'builder', 'pane_id': 'w10:p2', 'workspace_id': 'w10', 'agent_status': 'idle'})
        b.claim()
        self.staff('builder')
        self.assertFalse(b.matches(self.live[1], 'w1'))
        roster = b.roster()
        self.assertNotIn('w10:p2', Path(roster['path']).read_text())

    def test_identity_failure_is_not_ready(self):
        b.claim()
        self.fail_prompt = True
        with self.assertRaisesRegex(RuntimeError, 'identity failed'):
            self.staff('builder')
        self.assertNotIn('handshake', b.load('w1')['seats']['builder'])

    def test_custom_role_starts(self):
        b.claim()
        self.assertEqual(self.staff('reviewer')['started'], ['reviewer'])

    def test_repeat_does_not_duplicate_workers_or_identity(self):
        b.claim()
        self.staff()
        self.calls.clear()
        self.staff()
        self.assertFalse(any(c[:2] in [('agent', 'start'), ('agent', 'prompt'), ('pane', 'split')] for c in self.calls))

    def test_busy_worker_is_not_reused(self):
        b.claim()
        self.staff('builder')
        self.live[-1]['agent_status'] = 'working'
        with self.assertRaisesRegex(RuntimeError, 'occupied'):
            self.staff('builder')

    def test_missing_project_rejected_before_creation(self):
        b.claim()
        args = type('Args', (), {
            'seats': 'builder',
            'cwd': str(self.root / 'missing'),
            'builder_kind': None,
            'scout_kind': None,
        })()
        with self.assertRaisesRegex(RuntimeError, 'does not exist'):
            b.staff(args)
        self.assertFalse(any(c[:2] == ('agent', 'start') for c in self.calls))

    def test_existing_skill_preserved(self):
        dest = self.root.parent / (self.root.name + '-destination')
        dest.mkdir()
        marker = dest / 'keep'
        marker.write_text('original')
        try:
            with self.assertRaisesRegex(RuntimeError, 'Destination exists'):
                b.install_skill(dest)
            self.assertEqual(marker.read_text(), 'original')
        finally:
            marker.unlink()
            dest.rmdir()

    def test_incomplete_startup_does_not_leak_more_panes(self):
        b.claim()
        state = b.load('w1')
        state['seats']['builder'] = {
            'name': b.role_name('w1', 'builder'),
            'pane_id': 'w1:p9',
            'project': str(self.root),
        }
        b.save('w1', state)
        with self.assertRaisesRegex(RuntimeError, 'Previous startup is incomplete'):
            self.staff('builder')
        self.assertFalse(any(c[:2] == ('agent', 'start') for c in self.calls))

    def test_argv_start_failure_records_the_leaked_pane(self):
        b.claim()
        self.fail_start = True
        with self.assertRaisesRegex(RuntimeError, 'agent start failed'):
            self.staff('builder')
        saved = b.load('w1')['seats']['builder']
        self.assertEqual(saved['pane_id'], 'w1:p2')
        self.assertNotIn('handshake', saved)
        self.calls.clear()
        with self.assertRaisesRegex(RuntimeError, 'Previous startup is incomplete'):
            self.staff('builder')
        self.assertFalse(any(c[:2] == ('agent', 'start') for c in self.calls))

    def test_reuse_rejects_a_different_project(self):
        other = self.root / 'project-b'
        other.mkdir()
        b.claim()
        self.staff('builder')
        self.calls.clear()
        args = type('Args', (), {
            'seats': 'builder',
            'cwd': str(other),
            'builder_kind': None,
            'scout_kind': None,
        })()
        with self.assertRaisesRegex(RuntimeError, 'different project'):
            b.staff(args)
        self.assertFalse(any(c[:2] == ('agent', 'start') for c in self.calls))

    def test_recovery_rejects_a_different_project(self):
        other = self.root / 'project-b'
        other.mkdir()
        b.claim()
        self.fail_start = True
        with self.assertRaisesRegex(RuntimeError, 'agent start failed'):
            self.staff('builder')
        self.calls.clear()
        args = type('Args', (), {
            'seats': 'builder',
            'cwd': str(other),
            'builder_kind': None,
            'scout_kind': None,
        })()
        with self.assertRaisesRegex(RuntimeError, 'different project'):
            b.staff(args)
        self.assertFalse(any(c[:2] in [('agent', 'start'), ('pane', 'split')] for c in self.calls))

    def test_names_differ_by_workspace(self):
        self.assertNotEqual(b.role_name('w1', 'builder'), b.role_name('w10', 'builder'))

    def test_scan_lists_missing_and_does_not_install(self):
        with patch.object(b.shutil, 'which', return_value=None):
            report = b.scan()
        self.assertTrue(any(item['id'] == 'herdr' for item in report['missing']))
        self.assertTrue(any(item['id'] == 'python' for item in report['missing']))
        cli_gap = next(item for item in report['missing'] if item['id'] == 'coding-cli')
        self.assertIn('how', cli_gap)
        self.assertNotIn('ask', cli_gap)
        self.assertIn('elevation', report['install_policy'].lower())
        self.assertNotIn('confirm each', report['install_policy'].lower())
        self.assertEqual(self.calls, [])

    def test_staff_prefers_the_consult_cli(self):
        self.live[0]['agent'] = 'codex'
        b.claim()
        self.staff('builder')
        starts = [c for c in self.calls if c[:2] == ('agent', 'start')]
        self.assertEqual(starts[0][starts[0].index('--') + 1], 'codex')

    def test_argv_cannot_attach_to_a_saved_pane(self):
        with self.assertRaisesRegex(RuntimeError, 'cannot attach'):
            b.start_worker_on_pane('n', 'cursor', 'w1:p9', self.root)

    def test_python_launcher_rejects_old_version(self):
        with patch.object(b.shutil, 'which', side_effect=lambda name: '/x' if name == 'python' else None):
            with patch.object(b.subprocess, 'run') as run:
                run.return_value = type('R', (), {'returncode': 1})()
                self.assertIsNone(b.python_launcher())

    def test_w1_does_not_match_w10_pane_prefix(self):
        self.assertFalse(b.matches({'pane_id': 'w10:p2', 'workspace_id': 'w10'}, 'w1'))
        self.assertTrue(b.matches({'pane_id': 'w1:p2', 'workspace_id': 'w1'}, 'w1'))

    def test_agents_accepts_a_bare_list(self):
        listed = [{'name': 'x', 'pane_id': 'w1:p2', 'workspace_id': 'w1'}]
        with patch.object(b, 'call', return_value=listed):
            self.assertEqual(b.agents(), listed)


class DialectDetectTests(unittest.TestCase):
    def tearDown(self):
        b.DIALECT = None

    def test_detects_argv_and_status_from_help(self):
        b.DIALECT = None

        def help_text(*args, **kwargs):
            joined = ' '.join(args)
            if joined == 'agent':
                return 'herdr agent start <name> [--split right|down] -- <argv...>\nherdr agent prompt <target> <text>\nherdr agent wait <target> --status <idle|working|blocked|unknown>'
            if joined.startswith('agent wait'):
                return 'missing required --status'
            if joined == 'pane':
                return 'herdr pane split <pane_id> --direction right|down'
            return ''

        with patch.object(b, 'herdr_text', side_effect=help_text):
            dialect = b.detect_dialect()
        self.assertEqual(dialect['start'], 'argv')
        self.assertFalse(dialect['prompt_wait'])
        self.assertEqual(dialect['wait'], 'status')

    def test_detects_kind_and_until_from_help(self):
        b.DIALECT = None

        def help_text(*args, **kwargs):
            joined = ' '.join(args)
            if joined == 'agent':
                return 'herdr agent start <name> --kind <kind> --pane <pane>\nherdr agent prompt <target> <text> --wait\nherdr agent wait <target> --until <idle|blocked>'
            if joined.startswith('agent wait'):
                return 'herdr agent wait <target> --until idle'
            if joined == 'pane':
                return 'herdr pane split --current --direction right'
            return ''

        with patch.object(b, 'herdr_text', side_effect=help_text):
            dialect = b.detect_dialect()
        self.assertEqual(dialect['start'], 'kind')
        self.assertTrue(dialect['prompt_wait'])
        self.assertEqual(dialect['wait'], 'until')


KIND = {
    'start': 'kind',
    'prompt_wait': True,
    'wait': 'until',
    'pane_current': False,
    'pane_split_needs_id': True,
    'source': 'test',
}


class KindStartupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bench kind ')
        self.root = Path(self.temp.name)
        self.root_patch = patch.object(b, 'ROOT', self.root)
        self.root_patch.start()
        self.dialect_patch = patch.object(b, 'DIALECT', KIND)
        self.dialect_patch.start()
        self.env = patch.dict(os.environ, {
            'HERDR_ENV': '1',
            'HERDR_PANE_ID': 'w1:p1',
            'HERDR_WORKSPACE_ID': 'w1',
        })
        self.env.start()
        self.calls = []
        self.live = [{'name': None, 'pane_id': 'w1:p1', 'workspace_id': 'w1', 'agent_status': 'idle'}]
        self.panes = [{'pane_id': 'w1:p1'}]
        self.fail_start = False
        self.counter = 1
        self.call_patch = patch.object(b, 'call', side_effect=self.api)
        self.call_patch.start()
        self.path_patch = patch.object(b.shutil, 'which', return_value='/mock/tool')
        self.path_patch.start()

    def tearDown(self):
        self.path_patch.stop()
        self.call_patch.stop()
        self.env.stop()
        self.dialect_patch.stop()
        self.root_patch.stop()
        self.temp.cleanup()

    def api(self, *args, **kwargs):
        self.calls.append(args)
        if args == ('agent', 'list'):
            return {'agents': self.live}
        if args[:2] == ('pane', 'list'):
            return {'panes': list(self.panes)}
        if args[:2] == ('agent', 'rename'):
            self.live[0]['name'] = args[3]
            return {}
        if args[:2] == ('pane', 'split'):
            self.counter += 1
            pane = 'w1:p' + str(self.counter)
            self.panes.append({'pane_id': pane})
            return {'pane': {'pane_id': pane}}
        if args[:2] == ('agent', 'start'):
            self.assertIn('--kind', args)
            self.assertIn('--pane', args)
            self.assertNotIn('--split', args)
            pane = args[args.index('--pane') + 1]
            if self.fail_start:
                raise RuntimeError('agent start failed')
            self.live.append({
                'name': args[2],
                'pane_id': pane,
                'workspace_id': 'w1',
                'agent_status': 'idle',
            })
            return {}
        if args[:2] == ('agent', 'prompt'):
            return {}
        if args[:2] == ('agent', 'wait'):
            return {'agent_status': 'idle'}
        raise AssertionError('Unexpected call: ' + str(args))

    def staff_builder(self):
        return b.staff(type('Args', (), {
            'seats': 'builder',
            'cwd': str(self.root),
            'builder_kind': None,
            'scout_kind': None,
        })())

    def test_kind_split_is_saved_before_start_failure(self):
        b.claim()
        self.fail_start = True
        with self.assertRaisesRegex(RuntimeError, 'agent start failed'):
            self.staff_builder()
        saved = b.load('w1')['seats']['builder']
        self.assertEqual(saved['pane_id'], 'w1:p2')
        self.assertNotIn('handshake', saved)
        splits = [c for c in self.calls if c[:2] == ('pane', 'split')]
        self.assertEqual(len(splits), 1)

    def test_kind_retry_does_not_split_another_pane(self):
        b.claim()
        self.fail_start = True
        with self.assertRaisesRegex(RuntimeError, 'agent start failed'):
            self.staff_builder()
        self.calls.clear()
        self.fail_start = False
        self.staff_builder()
        splits = [c for c in self.calls if c[:2] == ('pane', 'split')]
        starts = [c for c in self.calls if c[:2] == ('agent', 'start')]
        self.assertEqual(splits, [])
        self.assertEqual(len(starts), 1)
        self.assertEqual(starts[0][starts[0].index('--pane') + 1], 'w1:p2')

    def test_kind_recovery_rejects_a_different_project(self):
        other = self.root / 'project-b'
        other.mkdir()
        b.claim()
        self.fail_start = True
        with self.assertRaisesRegex(RuntimeError, 'agent start failed'):
            self.staff_builder()
        self.calls.clear()
        self.fail_start = False
        args = type('Args', (), {
            'seats': 'builder',
            'cwd': str(other),
            'builder_kind': None,
            'scout_kind': None,
        })()
        with self.assertRaisesRegex(RuntimeError, 'different project'):
            b.staff(args)
        self.assertFalse(any(c[:2] in [('agent', 'start'), ('pane', 'split')] for c in self.calls))
        saved = b.load('w1')['seats']['builder']
        self.assertEqual(Path(saved['project']).resolve(), self.root.resolve())
        self.assertNotIn('handshake', saved)


class SplitDialectTests(unittest.TestCase):
    def tearDown(self):
        b.DIALECT = None

    def test_split_uses_current_when_help_has_no_pane_id(self):
        b.DIALECT = {
            'start': 'kind',
            'prompt_wait': True,
            'wait': 'until',
            'pane_current': True,
            'pane_split_needs_id': False,
            'source': 'test',
        }
        calls = []

        def fake(*args, **kwargs):
            calls.append(args)
            return {'pane': {'pane_id': 'w1:p2'}}

        with patch.object(b, 'call', side_effect=fake):
            pane = b.split_worker_pane('w1:p1', Path('/tmp'), 'right')
        self.assertEqual(pane, 'w1:p2')
        self.assertIn('--current', calls[0])
        self.assertNotIn('w1:p1', calls[0])

    def test_split_passes_pane_id_when_help_requires_it(self):
        b.DIALECT = {
            'start': 'kind',
            'prompt_wait': True,
            'wait': 'until',
            'pane_current': False,
            'pane_split_needs_id': True,
            'source': 'test',
        }
        calls = []

        def fake(*args, **kwargs):
            calls.append(args)
            return {'pane': {'pane_id': 'w1:p2'}}

        with patch.object(b, 'call', side_effect=fake):
            b.split_worker_pane('w1:p1', Path('/tmp'), 'right')
        self.assertIn('w1:p1', calls[0])
        self.assertNotIn('--current', calls[0])


if __name__ == '__main__':
    unittest.main()
