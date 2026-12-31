"""Serialize empty desktop starts and preserve CAD when its caller disconnects."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time


def launch_environment(wine):
    env = os.environ.copy()
    # Wine 9.22's D3D path leaves SOLIDWORKS' WPF Plane panel blank. Let WPF
    # fall back to software rendering without changing the prefix registry.
    # Native OpenGL model views still work. Preserve explicit D3D overrides,
    # including an empty value for the runtime's normal renderer selection.
    env.setdefault('WINE_D3D_CONFIG', 'renderer=no3d')
    marker = wine.parent.parent / 'bitmap-renderer-validated.json'
    try:
        policy = json.loads(marker.read_text())
    except (OSError, ValueError):
        policy = {}
    if isinstance(policy, dict) and policy.get('validated') is True and policy.get('renderer') == 'softpipe':
        # This selects the software bitmap backend; the host's hardware GLX
        # renderer remains available. Honor an explicit renderer override.
        env.setdefault('GALLIUM_DRIVER', 'softpipe')
    return env


def running_applications(prefix, proc_root=Path('/proc')):
    result = []
    for proc in proc_root.iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            if (proc / 'comm').read_text().strip().casefold() != 'sldworks.exe':
                continue
            status = (proc / 'stat').read_text()
            if status[status.rfind(')') + 2:].split()[0] == 'Z':
                continue
            env = (proc / 'environ').read_bytes().split(b'\0')
            value = next((v[11:] for v in env if v.startswith(b'WINEPREFIX=')), None)
            if value and Path(os.fsdecode(value)).resolve() == prefix.resolve():
                result.append(int(proc.name))
        except (OSError, ValueError, IndexError):
            continue
    return result


def launch(wine, executable, arguments, prefix, log_path, reuse=False, helper=None, journal=None,
           dismiss_welcome=False):
    lock = None
    env = launch_environment(wine)
    try:
        if reuse:
            lock = (prefix / '.solidworks-launch.lock').open('a')
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print('[solidworks-wine] A desktop launch is already starting.', flush=True)
                return 0
            existing = running_applications(prefix)
            if existing:
                print('[solidworks-wine] Reusing the running SOLIDWORKS session.', flush=True)
                if len(existing) == 1 and helper and helper.is_file():
                    with log_path.open('a') as log:
                        try:
                            subprocess.run([str(wine), str(helper), 'show-existing'],
                                           stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                           timeout=5, check=False, start_new_session=True, env=env)
                        except subprocess.TimeoutExpired:
                            pass
                return 0
        empty = not arguments or arguments == ['/m']
        if dismiss_welcome and empty and running_applications(prefix):
            # An explicit second launch must not dismiss another session's UI.
            dismiss_welcome = False
        if dismiss_welcome and empty and (helper is None or not helper.is_file()):
            print('[solidworks-wine] Build window-tool.exe before using --dismiss-welcome.',
                  flush=True)
            return 1
        welcome_process = None
        with log_path.open('a') as log:
            log.write(json.dumps({'event': 'solidworks_launch',
                                  'bitmap_renderer': env.get('GALLIUM_DRIVER', 'automatic')}) + '\n')
            log.flush()
            if journal:
                if not journal.is_file():
                    print('[solidworks-wine] Build journal-tool.exe before using --isolated-journal.',
                          flush=True)
                    return 1
                try:
                    prepared = subprocess.run([str(wine), str(journal), 'prepare'],
                                              stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                              timeout=15, check=False, start_new_session=True, env=env)
                except subprocess.TimeoutExpired:
                    return 1
                if prepared.returncode:
                    return prepared.returncode
            # A timeout or a closed MCP client must not send its process-group
            # SIGTERM to the GUI. Never impose a lifetime timeout on CAD itself.
            child = subprocess.Popen([str(wine), str(executable), *arguments],
                                     stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                     start_new_session=True, env=env)
            if dismiss_welcome and empty:
                # This bounded helper closes only swWelcomeScreen on the new
                # frame. It runs beside startup, without delaying COM discovery
                # or imposing any lifetime limit on CAD.
                try:
                    welcome_process = subprocess.Popen(
                        [str(wine), str(helper), 'dismiss-startup-welcome'],
                        stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                        start_new_session=True, env=env)
                except OSError:
                    log.write('Could not start the welcome-screen helper; CAD was left running.\n')
        if lock:
            while child.poll() is None and not running_applications(prefix):
                time.sleep(0.05)
            lock.close()
            lock = None
        status = child.wait()
        if welcome_process:
            welcome_process.poll()  # Reap an already completed helper only.
        with log_path.open('a') as log:
            log.write(json.dumps({'event': 'solidworks_exit', 'launcher_pid': child.pid,
                                  'returncode': status}) + '\n')
        return status if status >= 0 else 128 - status
    finally:
        if lock:
            lock.close()
