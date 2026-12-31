"""New-checkout checks using a synthetic layout and no Windows installation."""
import argparse
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib'))
from solidworks_wine.media import CORE_FILES, LOGIN_PACKAGE, VENDOR_PACKAGES, missing_toolbox_files
from solidworks_wine.msi import MSI
from solidworks_wine.preflight import link_failures, missing_verbs

SPEC = importlib.util.spec_from_file_location('install_controller', ROOT / 'bin/install-controller.py')
controller = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(controller)
TARGET = json.loads((ROOT / 'reproducibility.json').read_text())['target']


def populate(media):
    for name in [*CORE_FILES, *(path for _, path in VENDOR_PACKAGES), 'toolbox/a.zip']:
        path = media / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(b'fixture')
    (media / 'sldim/sldim.xml').write_text(
        '<Root><SourceFile><SourcePath>Toolbox</SourcePath>'
        '<FileName>a.zip</FileName></SourceFile></Root>')


class PreflightTests(unittest.TestCase):
    def test_implicit_runtime_and_missing_companions_never_use_host_wine(self):
        with tempfile.TemporaryDirectory(prefix='private runtime ') as temp:
            root = Path(temp)
            (root / 'bin').mkdir()
            shutil.copy(ROOT / 'bin/common.sh', root / 'bin')
            host = root / 'host'
            host.mkdir()
            names = ('wine', 'wine64', 'wineboot', 'winecfg', 'wineserver')
            for name in names:
                (host / name).write_text('#!/bin/sh\nexit 77\n')
                (host / name).chmod(0o700)
            env = dict(os.environ, PATH=str(host) + os.pathsep + os.environ['PATH'])
            env.pop('WINE_BIN', None)
            script = ('source "$1"; printf "%s\\n" "$WINE_BIN" "$WINE64_BIN" '
                      '"$WINEBOOT_BIN" "$WINECFG_BIN" "$WINESERVER_BIN"')
            for location in (root / 'wine-runtime/bin', root / 'custom/bin'):
                if location == root / 'custom/bin':
                    location.mkdir(parents=True)
                    shutil.copy(host / 'wine', location)
                    env['WINE_BIN'] = str(location / 'wine')
                commands = subprocess.check_output(
                    ['bash', '-c', script, 'test', str(root / 'bin/common.sh')],
                    env=env, text=True, timeout=5)
                self.assertEqual(commands.splitlines(), [str(location / name) for name in names])

    def test_vendor_plan_rejects_empty_prerequisite(self):
        with tempfile.TemporaryDirectory() as temp:
            media = Path(temp)
            populate(media)
            (media / VENDOR_PACKAGES[2][1]).write_bytes(b'')
            env = dict(os.environ, SOLIDWORKS_FULL_MEDIA_DIR=str(media), WINE_BIN='/missing/wine')
            result = subprocess.run([str(ROOT / 'bin/install-vendor-prerequisites.sh'), '--plan'],
                                    env=env, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertEqual([row['present'] for row in json.loads(result.stdout)],
                             [True, True, False, True])

    def test_media_check_never_runs_wine_or_requires_credentials(self):
        with tempfile.TemporaryDirectory(prefix='private media ') as temp:
            root = Path(temp)
            wine = root / 'wine'
            wine.write_text('#!/bin/sh\ntouch "$WINEPREFIX"\nexit 77\n')
            wine.chmod(0o700)
            env = dict(os.environ, WINE_BIN=str(wine), WINEPREFIX=str(root / 'must-not-exist'),
                       SOLIDWORKS_SERIAL_FILE=str(root / 'no-serial'),
                       SOLIDWORKS_FULL_MEDIA_DIR=str(root / 'media'))
            command = [str(ROOT / 'bin/check-host.sh'), '--media']
            for case, expected in (('absent', 1), ('complete', 0), ('empty', 1), ('bad XML', 1)):
                with self.subTest(case=case):
                    if case == 'complete':
                        populate(root / 'media')
                    elif case == 'empty':
                        (root / 'media/toolbox/a.zip').write_bytes(b'')
                    elif case == 'bad XML':
                        (root / 'media/sldim/sldim.xml').write_text('<bad')
                    result = subprocess.run(command, env=env, text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, expected)
                    self.assertNotIn(temp, result.stdout + result.stderr)
                    self.assertNotIn('Traceback', result.stderr)
                    self.assertFalse((root / 'must-not-exist').exists())
                    self.assertFalse((root / 'no-serial').exists())

    def test_toolbox_catalog_requires_safe_flat_names(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            populate(root)
            catalog = root / 'sldim/sldim.xml'
            text = catalog.read_text()
            for unsafe in ('', '../a.zip', '/a.zip', r'..\a.zip', 'a.exe'):
                catalog.write_text(text.replace('a.zip', unsafe))
                with self.assertRaises(ValueError):
                    missing_toolbox_files(root)

    def test_old_winetricks_stops_before_existing_or_new_prefix_changes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ('wine', 'wine64', 'wineboot', 'winecfg', 'wineserver', 'winetricks'):
                program = root / name
                program.write_text('#!/bin/sh\ntouch "$TEST_MARKER"\nexit 77\nw_metadata corefonts fonts\n')
                program.chmod(0o700)
            env = dict(os.environ, WINE_BIN=str(root / 'wine'), WINETRICKS_BIN=str(root / 'winetricks'),
                       TEST_MARKER=str(root / 'invoked'), SOLIDWORKS_LOG_DIR=str(root / 'logs'),
                       WINEPREFIX=str(root / 'prefix'))
            for initialized in (False, True):
                if initialized:
                    (root / 'prefix').mkdir()
                    (root / 'prefix/system.reg').touch()
                result = subprocess.run([str(ROOT / 'bin/setup-prefix.sh')], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('vcrun2022', result.stderr)
                self.assertFalse((root / 'invoked').exists())
                self.assertEqual((root / 'prefix').exists(), initialized)
                self.assertFalse((root / 'logs').exists())

    def test_winetricks_wrapper_is_not_mistaken_for_missing_recipes(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / 'custom'
            script.write_text('#!/bin/sh\nexec another-winetricks "$@"\n')
            self.assertIsNone(missing_verbs(script, ['vcrun2022']))
            script.write_text('w_metadata vcrun2022 dlls\n')
            self.assertEqual(missing_verbs(script, ['vcrun2022']), [])

    def test_compiler_probe_detects_missing_multilib_and_individual_libraries(self):
        def compile_only(command, **kwargs):
            self.assertEqual(command[0], 'gcc')
            self.assertIn('timeout', kwargs)
            return Mock(returncode=int('-m32' in command or '-lGL' in command))
        with patch('solidworks_wine.preflight.shutil.which', return_value=None), \
                patch('solidworks_wine.preflight.subprocess.run', side_effect=compile_only):
            self.assertEqual(list(link_failures(32)), ['multilib'])
            self.assertEqual(list(link_failures(64)), ['OpenGL'])


class PlanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.media = self.root / 'media'
        populate(self.media)
        self.msi = Mock()
        self.msi.plan.return_value = {
            'product': {'ProductCode': TARGET['core_product_code'], 'ProductVersion': TARGET['msi_version']},
            'features': [],
        }

    def invoke(self, command):
        args = argparse.Namespace(command=command)
        with redirect_stdout(io.StringIO()) as output:
            rc = controller.run_msi(args, self.msi, self.root, self.media, self.root / 'absent-serial')
        return rc, json.loads(output.getvalue())

    def test_plan_checks_login_manager_and_returns_failure_for_incomplete_media(self):
        rc, plan = self.invoke('plan')
        self.assertEqual(rc, 0)
        self.assertEqual(plan['missing_media'], [])
        self.msi.check_login_manager.assert_called_once_with(self.media / LOGIN_PACKAGE, TARGET)
        (self.media / 'toolbox/a.zip').unlink()
        (self.media / LOGIN_PACKAGE).unlink()
        rc, plan = self.invoke('plan')
        self.assertEqual(rc, 1)
        self.assertEqual(len(plan['missing_media']), 2)

    def test_install_refuses_bad_login_package_before_reading_serial_or_preparing_payloads(self):
        self.msi.check_login_manager.side_effect = ValueError('wrong product')
        with patch.object(controller, 'read_serial') as read, \
                patch.object(controller.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'wrong product'):
                self.invoke('install')
            read.assert_not_called()
            run.assert_not_called()

    def test_missing_serial_does_not_stage_any_payload(self):
        with patch.object(controller.subprocess, 'run') as run:
            with self.assertRaises(FileNotFoundError):
                self.invoke('install')
            run.assert_not_called()

    def test_wrong_release_is_refused_by_plan_install_and_verify(self):
        self.msi.plan.return_value['product']['ProductVersion'] = 'other'
        for command in ('plan', 'install', 'verify'):
            with self.assertRaisesRegex(ValueError, 'Unsupported MSI'):
                self.invoke(command)

    def test_verification_does_not_require_download_catalog_or_serial(self):
        (self.media / 'sldim/sldim.xml').unlink()
        with patch.object(controller, 'verify', return_value={'verified': True}):
            self.assertEqual(self.invoke('verify'), (0, {'verified': True}))

    def test_exact_login_manager_product_is_required(self):
        msi = MSI.__new__(MSI)
        msi.wine, msi.helper = 'wine', 'helper'
        with patch('solidworks_wine.msi.helper_output') as output:
            output.return_value.stdout = 'ProductCode\t' + TARGET['login_manager_product_code'].lower() + '\n'
            msi.check_login_manager(self.media / LOGIN_PACKAGE, TARGET)
            for response in ('', 'ProductCode\tother\n', 'ProductCode\tx\nProductCode\ty\n'):
                output.return_value.stdout = response
                with self.assertRaises(ValueError):
                    msi.check_login_manager(self.media / LOGIN_PACKAGE, TARGET)


if __name__ == '__main__':
    unittest.main()
