"""Synthetic tests of a private build. Run only through runtime-smoke.sh."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]


def bitmap_results(raw):
    """Count failed render cases, refusing incomplete or duplicated samples."""
    expected = {(width, depth, draw)
                for width in (64, 65, 66, 67, 648, 649, 650, 651)
                for depth in (24, 32) for draw in range(3)}
    failures = {'24-bit aligned': 0, '24-bit padded': 0, '32-bit': 0}
    try:
        for line in raw.splitlines():
            if not line.startswith(b'{'):
                continue
            row = json.loads(line)
            if 'window_renderer' in row:
                continue
            width, depth = row['width'], row['bpp']
            expected.remove((width, depth, row['draw']))
            group = '32-bit' if depth == 32 else ('24-bit padded' if width % 4 else '24-bit aligned')
            if row['raw_bad'] or row['converted_bad'] or row['gl_error'] or row['lines'] != 8:
                failures[group] += 1
    except (ValueError, KeyError, TypeError):
        return None
    return None if expected else failures


def compare_bitmaps(wine, work, env):
    status = 0
    for driver in ('default', 'softpipe'):
        selected = dict(env)
        if driver == 'softpipe':
            selected['GALLIUM_DRIVER'] = driver
        log = work / f'bitmap-{driver}.private.log'
        with log.open('xb') as out:
            try:
                proc = subprocess.run([wine, ROOT / 'build/dib-opengl-test.exe'],
                                      cwd=work, env=selected, stdin=subprocess.DEVNULL,
                                      stdout=out, stderr=subprocess.STDOUT, timeout=90)
            except subprocess.TimeoutExpired:
                print(f'FAIL  {driver} timed out. Inspect {log} locally.')
                status = 2
                continue
        failures = bitmap_results(log.read_bytes())
        if failures is None or proc.returncode not in (0, 1):
            print(f'FAIL  {driver} probe incomplete. Check GLX and OSMesa. Inspect {log} locally.')
            status = 2
            continue
        counts = ', '.join(f'{group} {count}/{size}' for (group, count), size
                           in zip(failures.items(), (6, 18, 24)))
        print(f'{driver} failed cases: {counts}', flush=True)
        status = max(status, proc.returncode, int(any(failures.values())))
    return status


def test_environment(wine, work):
    # Never inherit a real WINEPREFIX, loader override, session bus or home directory.
    home = work / 'home'
    home.mkdir(mode=0o700)
    env = {name: os.environ[name] for name in ('DISPLAY', 'XAUTHORITY', 'PATH', 'LANG')
           if name in os.environ}
    env.update(HOME=str(home), WINEPREFIX=str(work / 'prefix'), WINEARCH='win64',
               WINE_BIN=str(wine), SOLIDWORKS_LOG_DIR=str(work / 'logs'),
               WINE=str(wine), WINE64=str(wine.with_name('wine64')),
               WINESERVER=str(wine.with_name('wineserver')), WINEDEBUG='-all',
               WINEDLLOVERRIDES='winemenubuilder.exe,winedbg.exe,mscoree,mshtml=d',
               SOLIDWORKS_WINE_PRESERVE_CONTROL_TEXT='1',
               SOLIDWORKS_WINE_RECOVER_SHARED_INPUT='0')
    return env


def main():
    if os.environ.get('SOLIDWORKS_TEST_DISPLAY') != '1' or not os.environ.get('DISPLAY'):
        raise SystemExit('Use ./tests/runtime-smoke.sh for an isolated Xvfb display.')
    os.umask(0o077)
    wine = Path(os.environ['WINE_BIN'])
    if not wine.is_absolute() or not os.access(wine, os.X_OK) or not all(
            os.access(wine.with_name(name), os.X_OK)
            for name in ('wine64', 'wineboot', 'winecfg', 'wineserver')):
        raise SystemExit('Build the private runtime first or set an absolute WINE_BIN.')
    build = ROOT / 'build'
    helpers = ('header-layout-test', 'control-paint-test', 'shared-input-test',
               'dead-rpc-test', 'window-tool-test', 'msi-tool', 'journal-tool', 'font-probe')
    bitmaps = sys.argv[1:] == ['--bitmaps']
    if bitmaps:
        helpers = ('dib-opengl-test',)
    if not all((build / (name + '.exe')).is_file() for name in helpers):
        raise SystemExit('Run ./bin/build-helpers.sh first.')
    work = Path(tempfile.mkdtemp(prefix='runtime-smoke-', dir=build))
    env = test_environment(wine, work)
    log = work / 'smoke.private.log'
    print('Isolated test directory:', work, flush=True)

    def run(name, *command, expected=0, contains=None, timeout=60):
        with log.open('ab') as out:
            out.write(('\n--- ' + name + ' ---\n').encode())
            out.flush()
            offset = out.tell()
            try:
                result = subprocess.run(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=subprocess.STDOUT, timeout=timeout)
            except subprocess.TimeoutExpired:
                raise SystemExit(f'FAIL  {name} timed out. Inspect {log} locally.') from None
        if result.returncode != expected or (contains and contains not in log.read_bytes()[offset:]):
            raise SystemExit(f'FAIL  {name} (exit {result.returncode}). Inspect {log} locally.')
        print('PASS ', name, flush=True)

    # Two of the probes explicitly test SLDWORKS.exe name matching. Use copies
    # of our own fixtures in different directories, never a real application.
    def synthetic_frame(name):
        folder = work / name
        folder.mkdir()
        return shutil.copyfile(build / (name + '.exe'), folder / 'SLDWORKS.exe')

    run('Wine 9.22 loader', wine, '--version', contains=b'wine-9.22')
    run('new win64 prefix and Windows 11 mode', ROOT / 'bin/setup-prefix.sh', '--minimal',
        contains=b'Prefix setup complete.', timeout=300)
    if bitmaps:
        status = compare_bitmaps(wine, work, env)
        run('Wine server idle', wine.with_name('wineserver'), '-w', timeout=90)
        return status
    run('Selawik installation and Segoe UI alias', ROOT / 'bin/configure-fonts.sh', timeout=120)
    run('32-bit Windows Installer API', wine, build / 'msi-tool.exe', 'verify',
        '{' + str(UUID(int=0)) + '}', expected=1, contains=b'product\t-1')
    run('header layout', wine, build / 'header-layout-test.exe')
    run('child control repaint', wine, build / 'control-paint-test.exe')
    run('shared input after 600 desktops, client recovery off', wine,
        build / 'shared-input-test.exe', '--isolated-grow')
    run('model frame and welcome screen selection', wine, synthetic_frame('window-tool-test'))
    rpc = synthetic_frame('dead-rpc-test')
    run('RPC wait with workaround off', wine, rpc, '0')
    run('RPC dead owner and live controls', wine, rpc, '1')
    run('RPC unrelated executable', wine, build / 'dead-rpc-test.exe', '2')
    run('journal preparation', wine, build / 'journal-tool.exe', 'prepare')
    if not any((work / 'prefix/drive_c/users').glob(
            '*/AppData/Roaming/SOLIDWORKS/SOLIDWORKS 2026/WineJournals/*/previous-journal.reg')):
        raise SystemExit('FAIL  Journal preference backup missing.')
    run('Wine server idle', wine.with_name('wineserver'), '-w', timeout=90)
    print('Synthetic checks passed. SOLIDWORKS installation, activation and CAD remain separate checks.')


if __name__ == '__main__':
    raise SystemExit(main())
