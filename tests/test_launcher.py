"""Exercise launch argument forwarding without starting Wine or SOLIDWORKS."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def test_downloader_keeps_private_output_waits_and_preserves_exit_status(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for directory in ('bin', 'download-prefix', 'runtime', 'build', 'browser'):
                (root / directory).mkdir()
            for script in ('common.sh', 'configure-download-prefix.sh', 'download-media.sh'):
                shutil.copy(ROOT / 'bin' / script, root / 'bin')
            (root / 'lib').symlink_to(ROOT / 'lib', target_is_directory=True)
            (root / 'download-prefix/system.reg').touch()
            (root / 'build/com-probe.exe').touch()
            (root / 'browser/msedgewebview2.exe').touch()
            wine = root / 'runtime/wine'
            wine.write_text('#!/bin/sh\ncase "$1" in */com-probe.exe) exit 0;; esac\n'
                            'echo private-message >&2\nexit 37\n')
            server = root / 'runtime/wineserver'
            server.write_text('#!/bin/sh\necho "$@" >> "$WINEPREFIX/server-args"\n')
            wine.chmod(0o700)
            server.chmod(0o700)
            env = dict(os.environ, WINE_BIN=str(wine), WINEPREFIX=str(root / 'ordinary-prefix'),
                       SOLIDWORKS_WEBVIEW2_DIR=str(root / 'browser'),
                       SOLIDWORKS_LOG_DIR=str(root / 'logs'))
            result = subprocess.run([str(root / 'bin/download-media.sh')], env=env, text=True,
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 37)
            self.assertNotIn('private-message', result.stdout + result.stderr)
            log, = (root / 'logs').glob('*.private.log')
            self.assertEqual(log.stat().st_mode & 0o777, 0o600)
            self.assertIn('private-message', log.read_text())
            self.assertEqual((root / 'download-prefix/server-args').read_text().strip(), '-w')
            self.assertFalse((root / 'ordinary-prefix').exists())

    def test_webview_debugging_requires_installer_opt_in_and_respects_overrides(self):
        script = ('source "$1"; shift; if [[ -n "$1" ]]; then prepare_web_installer_environment "$1"; '
                  'else prepare_wine_environment; fi; '
                  'printf "%s" "$WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"')
        env = os.environ.copy()
        env.pop('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', None)
        for name in ('LIBGL_DRIVERS_PATH', 'LD_LIBRARY_PATH', 'GBM_BACKENDS_PATH'):
            env.pop(name, None)
        for port in ('', '9222', '9223'):
            command = ['bash', '-c', script, 'test', str(ROOT / 'bin/common.sh'), port]
            flags = subprocess.check_output(command, env=env, text=True, timeout=5)
            self.assertIn('--disable-direct-composition', flags)
            if port:
                self.assertIn('--remote-debugging-port=' + port, flags)
            else:
                self.assertNotIn('--remote-debugging', flags)
            explicit = dict(env, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--user-override')
            self.assertEqual(subprocess.check_output(command, env=explicit, text=True, timeout=5),
                             '--user-override')

    def launch(self, options, arguments=(), extra_source='', expected_status=0, timeout=10):
        with tempfile.TemporaryDirectory(prefix='solidworks-launch-test-') as folder:
            base = Path(folder)
            prefix = base / 'prefix'
            prefix.mkdir()
            (prefix / 'system.reg').touch()
            application = base / 'Installed CAD' / 'SLDWORKS.exe'
            application.parent.mkdir()
            application.touch()
            wine = base / 'wine'
            wine.write_text('#!/usr/bin/env python3\nimport json, sys\n'
                            'print(json.dumps(sys.argv[1:]), flush=True)\n' + extra_source)
            wine.chmod(0o700)
            env = os.environ.copy()
            env.update(WINEPREFIX=str(prefix), WINE_BIN=str(wine),
                       SOLIDWORKS_LOG_DIR=str(base / 'logs'))
            result = subprocess.run(
                ['bash', str(ROOT / 'bin/run-solidworks.sh'), *options,
                 '--exe', str(application), '--', *arguments],
                env=env, text=True, capture_output=True, timeout=timeout, check=False,
            )
            self.assertEqual(result.returncode, expected_status)
            logs = list((base / 'logs').glob('solidworks-*.log'))
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs[0].stat().st_mode & 0o777, 0o600)
            self.assertNotIn('["', result.stdout)
            invocation = json.loads(next(line for line in logs[0].read_text().splitlines()
                                         if line.startswith('["')))
            self.assertEqual(invocation[0], str(application))
            return invocation[1:]

    def test_normal_launch_has_no_extra_mode(self):
        self.assertEqual(self.launch([]), [])

    def test_no_splash_passes_only_empty_macro_switch(self):
        self.assertEqual(self.launch(['--no-splash']), ['/m'])

    def test_document_uses_normal_mode_not_macro_mode(self):
        document = r'C:\Models\Example Part.SLDPRT'
        self.assertEqual(self.launch(['--no-splash'], [document]), [document])

    def test_normal_launch_preserves_explicit_macro_arguments(self):
        arguments = ['/m', r'C:\Macros\Example.swp']
        self.assertEqual(self.launch([], arguments), arguments)

    def test_no_splash_does_not_change_explicit_macro_arguments(self):
        arguments = ['/m', r'C:\Macros\Example.swp']
        self.assertEqual(self.launch(['--no-splash'], arguments), arguments)

    def test_reuse_existing_keeps_empty_no_splash_semantics(self):
        self.assertEqual(self.launch(['--no-splash', '--reuse-existing']), ['/m'])

    def test_reuse_existing_forwards_document_in_normal_mode(self):
        document = r'C:\Models\Example Part.SLDPRT'
        self.assertEqual(self.launch(['--no-splash', '--reuse-existing'], [document]), [document])

    def test_service_inheriting_stdout_does_not_hide_exit_or_crash_status(self):
        started = time.monotonic()
        self.launch([], extra_source=(
            'import os, time\n'
            'if os.fork() == 0:\n'
            '    time.sleep(3)\n'
            '    os._exit(0)\n'
            'sys.exit(37)\n'
        ), expected_status=37, timeout=2)
        self.assertLess(time.monotonic() - started, 2)


if __name__ == '__main__':
    unittest.main()
