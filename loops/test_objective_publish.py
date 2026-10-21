"""Verify the monthly-input publish scope without invoking git or publishing."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


class ObjectivePublishTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=HERE, prefix='.test-objective-publish-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        loader = importlib.machinery.SourceFileLoader('objective_publisher', str(ROOT / 'bin/polestar-publish'))
        self.module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(self.module)
        self.module.ROOT = self.root

    def mocked_publish(self, tracked):
        def response(*args):
            output = {'symbolic-ref': b'main\n', 'ls-files': tracked,
                      'status': b'?? loops/inputs/monthly-cashflow.jsonl\0',
                      'rev-parse': b'abc123\n', 'rev-list': b'0\n'}.get(args[0], b'')
            return subprocess.CompletedProcess(args, 0, stdout=output, stderr=b'')

        result = dict(committed=False, commit=None, pushed=False, error=None)
        with patch.object(self.module, 'git', side_effect=response) as mocked_git, \
                patch.object(self.module.subprocess, 'run', side_effect=AssertionError('No commands allowed')):
            self.assertEqual(self.module.publish(result), 0)
        self.assertEqual(result, dict(committed=True, commit='abc123', pushed=False, error=None))
        calls = [call.args for call in mocked_git.call_args_list]
        self.assertIn('loops/inputs', next(args for args in calls if args[0] == 'ls-files'))
        self.assertFalse(any(args[0] == 'push' for args in calls))
        return calls

    def test_monthly_inputs_directory_is_in_publish_scope(self):
        folder = self.root / 'loops/inputs'
        folder.mkdir(parents=True)
        (folder / 'monthly-cashflow.jsonl').write_text('')
        (self.root / 'unrelated.txt').write_text('do not publish')
        calls = self.mocked_publish(b'')
        for command in ('status', 'add', 'commit'):
            args = next(args for args in calls if args[0] == command)
            self.assertIn('loops/inputs', args)
            self.assertNotIn('unrelated.txt', args)

    def test_tracked_monthly_input_deletion_is_in_publish_scope(self):
        path = 'loops/inputs/monthly-cashflow.jsonl'
        calls = self.mocked_publish(path.encode() + b'\0')
        for command in ('status', 'add', 'commit'):
            self.assertIn(path, next(args for args in calls if args[0] == command))


if __name__ == '__main__':
    unittest.main()
