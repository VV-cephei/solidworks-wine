"""Early checks for a new checkout. Never run Wine, Winetricks or an installer."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

from .media import missing_media_files, missing_toolbox_files

ROOT = Path(__file__).resolve().parents[2]
# Link only. In particular, do not run a new executable on the user's desktop.
LIBRARIES = (
    ('multilib', '', ()),
    ('X11', 'X11/Xlib.h', ('-lX11',)),
    ('OpenGL', 'GL/gl.h', ('-lGL',)),
    ('FreeType', 'ft2build.h', ('-lfreetype',)),
    ('GnuTLS', 'gnutls/gnutls.h', ('-lgnutls',)),
)


def missing_verbs(executable, required):
    """Inspect a standard Winetricks script without running it or touching a prefix."""
    try:
        with Path(executable).open(errors='replace') as stream:
            verbs = set(re.findall(r'^w_metadata\s+(\S+)', stream.read(4 * 1024 * 1024), re.M))
    except OSError:
        return None
    # A launcher wrapper may not contain the recipes. Do not reject it.
    return sorted(set(required) - verbs) if verbs else None


def require_verbs(executable, *required):
    missing = missing_verbs(executable, required)
    if missing:
        raise SystemExit('Winetricks lacks ' + ', '.join(missing)
                         + '. See docs/INSTALL.md before prefix setup.')


def link_failures(bits):
    flags = []
    if shutil.which('pkg-config'):
        result = subprocess.run(['pkg-config', '--cflags', 'freetype2'], capture_output=True,
                                text=True, timeout=10)
        if result.returncode == 0:
            flags = shlex.split(result.stdout)
    with tempfile.TemporaryDirectory(prefix='wine-link-') as directory:
        for name, header, libraries in LIBRARIES:
            source = (f'#include <{header}>\n' if header else '') + 'int main(void) { return 0; }\n'
            command = ['gcc', f'-m{bits}', '-x', 'c', '-', '-o', str(Path(directory) / 'check'),
                       '-Wl,--no-as-needed', *(flags if name == 'FreeType' else []), *libraries]
            if subprocess.run(command, input=source, text=True, capture_output=True,
                              timeout=15).returncode:
                yield name
                if name == 'multilib':
                    return


def check_build(manifest):
    errors = []
    deps = manifest['host_dependencies']
    version = tuple(map(int, deps['python_minimum'].split('.')))
    if sys.version_info[:2] < version:
        errors.append('Use Python ' + deps['python_minimum'] + ' or newer.')
    if platform.system() != 'Linux' or platform.machine() != 'x86_64':
        errors.append('This recipe targets x86_64 Linux with 32-bit userspace.')
    missing = [tool for tool in deps['tools'] if tool != 'winetricks' and not shutil.which(tool)]
    if missing:
        errors.append('Missing commands: ' + ', '.join(missing))
    else:
        print('PASS  Source, compiler and helper commands found.')
    winetricks = shutil.which(os.environ.get('WINETRICKS_BIN') or 'winetricks')
    if not winetricks:
        errors.append('Winetricks missing. Set WINETRICKS_BIN to an executable script.')
    else:
        verbs = missing_verbs(winetricks, [*manifest['prefix_prerequisites'], 'fontsmooth=rgb'])
        if verbs is None:
            print('WARN  Cannot inspect this Winetricks wrapper. Check its verbs before prefix setup.')
        elif verbs:
            errors.append('Winetricks lacks ' + ', '.join(verbs) + '. See docs/INSTALL.md for a local version.')
        else:
            print('PASS  Winetricks declares all required prerequisite verbs.')
    if 'gcc' not in missing:
        for bits in (64, 32):
            try:
                failed = list(link_failures(bits))
            except (OSError, ValueError, subprocess.TimeoutExpired):
                errors.append(f'{bits}-bit compiler probe could not finish. Check gcc, pkg-config and TMPDIR.')
                continue
            if failed:
                errors.append(f'{bits}-bit compile/link failed: ' + ', '.join(failed)
                              + '. Check development packages and library paths.')
            else:
                print(f'PASS  {bits}-bit compiler links X11, OpenGL, FreeType and GnuTLS.')
    if '/nix/store/' in os.environ.get('LD_LIBRARY_PATH', ''):
        print('WARN  Mixed Nix and host libraries can break linking. See docs/TROUBLESHOOTING.md.')
    if shutil.disk_usage(ROOT).free < 60 * 1024**3:
        print('WARN  Under 60 GiB free at the checkout. Plan space for the build, media and prefix.')
    if not os.environ.get('DISPLAY'):
        print('WARN  No X11 display in this shell. Use a graphical X11 session for setup and launch.')
    return errors


def check_media(media):
    fixed = missing_media_files(media)
    errors = ['Missing or empty: ' + name for name in fixed]
    if 'sldim/sldim.xml' not in fixed:
        try:
            missing = missing_toolbox_files(media)
        except ValueError:
            errors.append('Invalid sldim/sldim.xml or Toolbox list. Check the complete media download.')
        else:
            if missing:
                errors.append(f'{len(missing)} catalogued Toolbox archive(s) missing or empty. '
                              'Complete the vendor download including Toolbox.')
    if not errors:
        print('PASS  Expected media layout and catalogued Toolbox files present.')
        print('      Run the MSI plan after prefix setup to check the release and features.')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, prog='check-host.sh')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preflight', action='store_true')
    mode.add_argument('--media', action='store_true')
    args = parser.parse_args()
    try:
        if args.media:
            errors = check_media(Path(os.environ.get('SOLIDWORKS_FULL_MEDIA_DIR', ROOT / 'full-media')))
        else:
            errors = check_build(json.loads((ROOT / 'reproducibility.json').read_text()))
    except OSError:
        errors = ['Cannot read a required file or directory. Check paths and permissions.']
    for error in errors:
        print('FAIL  ' + error)
    if errors:
        print('Review docs/INSTALL.md before continuing.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
