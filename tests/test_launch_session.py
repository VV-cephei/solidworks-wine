"""Launch ownership checks without Wine or any user document."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
from solidworks_wine.launch import launch, launch_environment, running_applications


class LaunchSessionTests(unittest.TestCase):
    def test_panel_rendering_fallback_is_process_local_and_preserves_overrides(self):
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(launch_environment(Path('/missing/bin/wine'))['WINE_D3D_CONFIG'],
                             'renderer=no3d')
            self.assertNotIn('WINE_D3D_CONFIG', os.environ)
            for override in ('', 'renderer=gl', 'renderer=vulkan,csmt=0'):
                with self.subTest(override=override), \
                        patch.dict('os.environ', {'WINE_D3D_CONFIG': override}):
                    self.assertEqual(launch_environment(Path('/missing/bin/wine'))['WINE_D3D_CONFIG'],
                                     override)

    def test_bitmap_policy_requires_validation_and_preserves_overrides(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict('os.environ', {}, clear=True):
            root = Path(folder)
            wine = root / 'bin/wine'
            marker = root / 'bitmap-renderer-validated.json'
            self.assertNotIn('GALLIUM_DRIVER', launch_environment(wine))
            marker.write_text('{"validated": false, "renderer": "softpipe"}')
            self.assertNotIn('GALLIUM_DRIVER', launch_environment(wine))
            marker.write_text('{"validated": true, "renderer": "softpipe"}')
            self.assertEqual(launch_environment(wine)['GALLIUM_DRIVER'], 'softpipe')
            with patch.dict('os.environ', {'GALLIUM_DRIVER': 'llvmpipe'}):
                self.assertEqual(launch_environment(wine)['GALLIUM_DRIVER'], 'llvmpipe')

    def test_process_scan_ignores_other_prefixes_and_zombies(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            prefix = base / 'prefix'
            for pid, state, selected in ((1, 'S', prefix), (2, 'Z', prefix),
                                         (3, 'S', base / 'other')):
                proc = base / str(pid)
                proc.mkdir()
                (proc / 'comm').write_text('SLDWORKS.exe\n')
                (proc / 'stat').write_text(f'{pid} (SLDWORKS.exe) {state} 1 0')
                (proc / 'environ').write_bytes(b'WINEPREFIX=' + str(selected).encode() + b'\0')
            self.assertEqual(running_applications(prefix, base), [1])

    def test_duplicate_start_does_not_spawn_another_application(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch('solidworks_wine.launch.subprocess.Popen') as spawn, \
                patch('solidworks_wine.launch.running_applications', return_value=[42]):
            prefix = Path(folder)
            self.assertEqual(launch(Path('/wine'), Path('/app'), [], prefix,
                                    prefix / 'private.log', reuse=True), 0)
            spawn.assert_not_called()

    def test_simultaneous_start_preserves_existing_startup(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch('solidworks_wine.launch.subprocess.Popen') as spawn:
            prefix = Path(folder)
            with (prefix / '.solidworks-launch.lock').open('a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertEqual(launch(Path('/wine'), Path('/app'), [], prefix,
                                        prefix / 'private.log', reuse=True), 0)
            spawn.assert_not_called()

    def test_welcome_helper_only_runs_for_new_empty_launches(self):
        for arguments in ([], ['/m'], ['part.SLDPRT'], ['/m', 'macro.swp']):
            with self.subTest(arguments=arguments), tempfile.TemporaryDirectory() as folder, \
                    patch('solidworks_wine.launch.subprocess.Popen') as spawn:
                prefix = Path(folder)
                helper = prefix / 'window-tool.exe'
                helper.touch()
                spawn.return_value.pid = 123
                spawn.return_value.wait.return_value = 0
                self.assertEqual(launch(Path('/wine'), Path('/app'), arguments, prefix,
                                        prefix / 'private.log', helper=helper,
                                        dismiss_welcome=True), 0)
                self.assertEqual(spawn.call_count, 2 if arguments in ([], ['/m']) else 1)
                if spawn.call_count == 2:
                    self.assertEqual(spawn.call_args.args[0],
                                     ['/wine', str(helper), 'dismiss-startup-welcome'])
                    self.assertTrue(spawn.call_args.kwargs['start_new_session'])

    def test_welcome_helper_does_not_touch_reused_application(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch('solidworks_wine.launch.subprocess.Popen') as spawn, \
                patch('solidworks_wine.launch.running_applications', return_value=[42]):
            prefix = Path(folder)
            self.assertEqual(launch(Path('/wine'), Path('/app'), [], prefix,
                                    prefix / 'private.log', reuse=True,
                                    dismiss_welcome=True), 0)
            spawn.assert_not_called()

    def test_missing_welcome_helper_refuses_before_starting_cad(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch('solidworks_wine.launch.subprocess.Popen') as spawn:
            prefix = Path(folder)
            self.assertEqual(launch(Path('/wine'), Path('/app'), [], prefix,
                                    prefix / 'private.log', dismiss_welcome=True), 1)
            spawn.assert_not_called()

    def test_explicit_second_launch_preserves_existing_welcome_screen(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch('solidworks_wine.launch.subprocess.Popen') as spawn, \
                patch('solidworks_wine.launch.running_applications', return_value=[42]):
            prefix = Path(folder)
            spawn.return_value.pid = 123
            spawn.return_value.wait.return_value = 0
            self.assertEqual(launch(Path('/wine'), Path('/app'), [], prefix,
                                    prefix / 'private.log', dismiss_welcome=True), 0)
            spawn.assert_called_once()

    def test_new_gui_is_isolated_from_the_callers_process_group(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prefix = root / 'prefix'
            prefix.mkdir()
            (prefix / 'system.reg').touch()
            app = root / 'SLDWORKS.exe'
            app.touch()
            wine = root / 'wine'
            wine.write_text('#!' + sys.executable + '\n'
                'import os,json,signal,sys\nfrom pathlib import Path\n'
                'signal.signal(signal.SIGUSR1,lambda *args: sys.exit(0))\n'
                'Path(os.environ["TEST_CAD_PID"]).write_text(str(os.getpid()))\n'
                'signal.pause()\n')
            wine.chmod(0o700)
            # The isolated supervisor adopts/reaps the fake GUI if its launcher
            # dies. Its subreaper setting affects only this test process tree.
            supervisor = r'''
import ctypes, json, os, signal, subprocess, sys, time
from pathlib import Path
assert ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0
script, wine, app, prefix, pid_file, logs = sys.argv[1:]
env = dict(os.environ, WINEPREFIX=prefix, WINE_BIN=wine,
           SOLIDWORKS_LOG_DIR=logs, TEST_CAD_PID=pid_file)
caller = subprocess.Popen(['bash', script, '--exe', app], env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          start_new_session=True)
child = None
try:
    deadline = time.monotonic() + 5
    while not Path(pid_file).exists():
        assert time.monotonic() < deadline, 'fake GUI did not start'
        time.sleep(.01)
    child = int(Path(pid_file).read_text())
    separate = os.getpgid(child) != caller.pid
    os.killpg(caller.pid, signal.SIGTERM)
    parent_status = caller.wait(timeout=2)
    try:
        os.kill(child, 0)
        survived = Path(f'/proc/{child}/stat').read_text().split()[2] != 'Z'
    except (ProcessLookupError, FileNotFoundError):
        survived = False
    print(json.dumps({'separate_group':separate, 'gui_survived':survived,
                      'parent_returncode':parent_status}))
finally:
    if caller.poll() is None:
        os.killpg(caller.pid, signal.SIGTERM)
        caller.wait(timeout=2)
    if child is not None and child != caller.pid:
        try: os.kill(child, signal.SIGUSR1)
        except ProcessLookupError: pass
        try: os.waitpid(child, 0)
        except ChildProcessError: pass
'''
            result = subprocess.run([sys.executable, '-c', supervisor,
                str(Path(__file__).resolve().parents[1] / 'bin/run-solidworks.sh'),
                str(wine), str(app), str(prefix), str(root / 'pid'), str(root / 'logs')],
                text=True, capture_output=True, timeout=10, check=True)
            evidence = json.loads(result.stdout)
            self.assertTrue(evidence['separate_group'])
            self.assertTrue(evidence['gui_survived'])
            self.assertEqual(evidence['parent_returncode'], -15)


if __name__ == '__main__':
    unittest.main()
