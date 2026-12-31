"""The observer must identify the selected application and keep private output."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib'))
from solidworks_wine import observe


class ObservationTests(unittest.TestCase):
    def test_reject_unrelated_or_ambiguous_pids_and_unbounded_observation(self):
        for options in (['--pid', '999'], [], ['--seconds', '61'], ['--seconds', '0']):
            with self.subTest(options=options), patch.object(sys, 'argv', ['observe', *options]), \
                    patch.object(observe, 'running_applications', return_value=[7, 8]), \
                    patch.object(observe.subprocess, 'run') as run, \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                observe.main(ROOT)
            self.assertEqual(error.exception.code, 2)
            run.assert_not_called()

    def invoke(self, directory, output):
        native = directory / 'build/window-events'
        native.parent.mkdir()
        native.write_text('#!' + sys.executable + '\nimport sys\n'
                          'assert sys.argv[1:] == ["7", "1000"]\n'
                          'print(' + repr(output) + ')\n')
        native.chmod(0o700)
        env = {'WINEPREFIX': str(directory / 'prefix'), 'SOLIDWORKS_LOG_DIR': str(directory / 'logs')}
        with patch.dict(os.environ, env), patch.object(observe, 'running_applications', return_value=[7, 8]), \
                patch.object(sys, 'argv', ['observe', '--pid', '7', '--seconds', '1']), \
                contextlib.redirect_stdout(io.StringIO()) as stdout:
            rc = observe.main(directory)
        return rc, json.loads(stdout.getvalue())

    def test_observer_uses_private_output_and_matching_pid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rc, report = self.invoke(root, '{"linux_pid":7}\n{"window_exists":true,"focus_changes":2}')
            self.assertEqual(rc, 0)
            self.assertEqual(report['summary']['focus_changes'], 2)
            event_log = Path(report['event_log'])
            self.assertEqual(event_log.parent.parent, root / 'logs')
            self.assertEqual(event_log.parent.stat().st_mode & 0o777, 0o700)
            self.assertEqual(event_log.stat().st_mode & 0o777, 0o600)
            self.assertEqual(event_log.with_name('stderr.private.log').stat().st_mode & 0o777, 0o600)

    def test_incomplete_output_or_wrong_pid_does_not_report_success(self):
        for output in ('', '{"linux_pid":7}\n{', '{"linux_pid":1}\n{"window_exists":true}'):
            with self.subTest(output=output), tempfile.TemporaryDirectory() as temp:
                rc, report = self.invoke(Path(temp), output)
                self.assertEqual(rc, 1)
                self.assertIsNone(report['summary'])
                self.assertIn('error', report)


if __name__ == '__main__':
    unittest.main()
