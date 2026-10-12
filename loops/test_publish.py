import fcntl
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='polestar-publish-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / 'work'
        self.remote = self.base / 'remote.git'
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_TERMINAL_PROMPT='0', POLESTAR_ROOT=str(self.root))
        self.git(self.base, 'init', '--bare', '--initial-branch=main', str(self.remote))
        self.git(self.base, 'init', '--initial-branch=main', str(self.root))
        self.configure(self.root)
        self.put('loops/.gitignore', (ROOT / 'loops/.gitignore').read_text())
        for path in ('loops/outbox/base.json', 'loops/inbox/README.md',
                     'loops/L1-test/ledger.jsonl', 'loops/L1-test/state.json', 'metrics/operating.jsonl'):
            self.put(path, '{}\n')
        self.put('outside.txt', 'baseline\n')
        self.git(self.root, 'add', '--', '.')
        self.git(self.root, 'commit', '-m', 'baseline')
        self.git(self.root, 'remote', 'add', 'origin', str(self.remote))
        self.git(self.root, 'push', '-u', 'origin', 'main')
        self.before = self.git(self.root, 'rev-parse', 'HEAD')

    def configure(self, root):
        self.git(root, 'config', 'user.name', 'Synthetic Test')
        self.git(root, 'config', 'user.email', 'test@example.invalid')

    def git(self, root, *args):
        result = subprocess.run(['git', '-C', str(root), *args], env=self.env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def put(self, path, content):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def execute(self, code=0):
        result = subprocess.run([str(ROOT / 'bin/polestar-publish')], env=self.env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stderr)
        log = json.loads((self.root / 'loops/publish.log').read_text().splitlines()[-1])
        self.assertEqual(set(log), {'ts', 'committed', 'commit', 'pushed', 'error'})
        self.assertTrue(log['ts'].endswith('+09:00'))
        return log

    def module(self):
        loader = importlib.machinery.SourceFileLoader('publisher', str(ROOT / 'bin/polestar-publish'))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        with patch.dict(os.environ, self.env):
            loader.exec_module(module)
        return module

    def test_no_changes(self):
        log = self.execute()
        self.assertEqual(self.git(self.root, 'rev-parse', 'HEAD'), self.before)
        self.assertEqual((log['committed'], log['commit'], log['pushed'], log['error']),
                         (False, None, False, None))

    def test_publish_only_allowed_paths_and_preserve_index(self):
        self.put('outside.txt', 'staged\n')
        self.git(self.root, 'add', '--', 'outside.txt')
        self.put('outside.txt', 'unstaged after staged\n')
        self.put('untracked.txt', 'not published\n')
        self.put('loops/deep/nested/state.json', 'not a direct loop\n')
        index = self.git(self.root, 'diff', '--cached', '--binary')
        expected = ['loops/outbox/new.json', 'loops/inbox/decision.md',
                    'loops/L1-test/ledger.jsonl', 'loops/L1-test/state.json', 'metrics/operating.jsonl']
        for path in expected:
            self.put(path, 'changed\n')
        log = self.execute()
        self.assertEqual((log['committed'], log['pushed'], log['error']), (True, True, None))
        self.assertEqual(self.git(self.root, 'rev-list', '--count', self.before + '..HEAD'), '1')
        self.assertEqual(self.git(self.remote, 'rev-parse', 'main'), self.git(self.root, 'rev-parse', 'HEAD'))
        self.assertEqual(set(self.git(self.root, 'diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD').splitlines()), set(expected))
        self.assertEqual(self.git(self.root, 'diff', '--cached', '--binary'), index)
        self.assertEqual((self.root / 'outside.txt').read_text(), 'unstaged after staged\n')
        self.assertTrue((self.root / 'untracked.txt').exists())
        self.assertEqual(self.execute()['committed'], False)

    def test_remote_ahead_rejected_and_retried(self):
        peer = self.base / 'peer'
        self.git(self.base, 'clone', str(self.remote), str(peer))
        self.configure(peer)
        (peer / 'remote-only').write_text('remote change\n')
        self.git(peer, 'add', '--', 'remote-only')
        self.git(peer, 'commit', '-m', 'remote advanced')
        self.git(peer, 'push', 'origin', 'main')
        remote_head = self.git(self.remote, 'rev-parse', 'main')
        self.put('loops/outbox/new.json', '{}\n')
        log = self.execute(4)
        self.assertTrue(log['committed'])
        self.assertFalse(log['pushed'])
        self.assertEqual(log['error'], 'push_failed')
        local = self.git(self.root, 'rev-parse', 'HEAD')
        self.assertNotEqual(local, self.before)
        again = self.execute(4)
        self.assertFalse(again['committed'])
        self.assertEqual(self.git(self.root, 'rev-parse', 'HEAD'), local)
        self.assertEqual(self.git(self.remote, 'rev-parse', 'main'), remote_head)

    def test_pending_commit_pushed_after_remote_recovers(self):
        hook = self.remote / 'hooks/pre-receive'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(0o755)
        self.put('loops/outbox/new.json', '{}\n')
        self.execute(4)
        head = self.git(self.root, 'rev-parse', 'HEAD')
        self.assertEqual(self.git(self.remote, 'rev-parse', 'main'), self.before)
        hook.unlink()
        log = self.execute()
        self.assertEqual((log['committed'], log['commit'], log['pushed']), (False, None, True))
        self.assertEqual(self.git(self.remote, 'rev-parse', 'main'), head)
        self.assertEqual(self.git(self.root, 'rev-parse', 'HEAD'), head)

    def test_non_main(self):
        self.git(self.root, 'switch', '-c', 'other')
        self.put('loops/outbox/new.json', '{}\n')
        index = self.git(self.root, 'ls-files', '--stage')
        log = self.execute(5)
        self.assertEqual(log['error'], 'not_main')
        self.assertEqual(self.git(self.root, 'rev-parse', 'HEAD'), self.before)
        self.assertEqual(self.git(self.root, 'ls-files', '--stage'), index)

    def test_deleted_and_missing_paths(self):
        shutil.rmtree(self.root / 'loops/outbox')
        shutil.rmtree(self.root / 'loops/inbox')
        (self.root / 'loops/L1-test/state.json').unlink()
        self.assertTrue(self.execute()['pushed'])
        self.assertEqual(self.git(self.remote, 'ls-tree', '-r', '--name-only', 'main', 'loops/outbox'), '')
        self.assertFalse(self.execute()['committed'])

    def test_commit_failure(self):
        hook = self.root / '.git/hooks/pre-commit'
        hook.write_text('#!/bin/sh\necho synthetic-private-error >&2\nexit 1\n')
        hook.chmod(0o755)
        self.put('loops/outbox/new.json', '{}\n')
        log = self.execute(6)
        self.assertEqual(log['error'], 'commit_failed')
        self.assertFalse(log['committed'])
        self.assertEqual(self.git(self.remote, 'rev-parse', 'main'), self.before)
        self.assertNotIn('synthetic-private-error', (self.root / 'loops/publish.log').read_text())

    def test_git_command_environment_and_timeouts(self):
        module = self.module()
        with patch.object(module.subprocess, 'run') as run:
            for args, timeout in [(('status',), 30), (('push', 'origin', 'main'), 60)]:
                module.git(*args)
                self.assertEqual(run.call_args.args[0], ['git', '-C', str(self.root), *args])
                self.assertEqual(run.call_args.kwargs['timeout'], timeout)
                self.assertEqual(run.call_args.kwargs['env']['GIT_TERMINAL_PROMPT'], '0')

    def test_publish_lock_timeout(self):
        module = self.module()
        with (self.root / 'loops/.publish.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch.object(module.time, 'monotonic', side_effect=[0, 61]), patch.object(module, 'git') as git:
                self.assertEqual(module.main(), 6)
                git.assert_not_called()
        log = json.loads((self.root / 'loops/publish.log').read_text())
        self.assertEqual(log['error'], 'lock_timeout')

    def test_push_timeout(self):
        module = self.module()
        self.put('loops/outbox/new.json', '{}\n')
        original = module.git
        def git(*args):
            if args[0] == 'push':
                raise subprocess.TimeoutExpired('git', 60)
            return original(*args)
        with patch.object(module, 'git', side_effect=git), patch.object(module.sys, 'argv', ['polestar-publish']):
            self.assertEqual(module.main(), 4)
        log = json.loads((self.root / 'loops/publish.log').read_text())
        self.assertEqual(log['error'], 'push_timeout')
        self.assertTrue(log['committed'])
        self.assertFalse(log['pushed'])
