"""Bounded observation of a visible SolidWorks window without interacting with it."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from .launch import running_applications


def main(root):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path,
                        default=Path(os.environ.get('WINEPREFIX', root / 'prefix')))
    parser.add_argument('--pid', type=int, help='Linux PID, required if several healthy instances exist')
    parser.add_argument('--seconds', type=int, default=60, help='Observation duration, 1–60 seconds')
    args = parser.parse_args()
    if not 1 <= args.seconds <= 60:
        parser.error('--seconds must be between 1 and 60')
    applications = running_applications(args.prefix)
    if args.pid is not None:
        if args.pid not in applications:
            parser.error('--pid must identify a healthy SolidWorks instance in this prefix')
        pid = args.pid
    elif len(applications) == 1:
        pid = applications[0]
    else:
        parser.error('Expected one healthy instance; supply --pid if several are running')
    native = root / 'build/window-events'
    if not native.is_file() or not os.access(native, os.X_OK):
        parser.error('Build window-events with bin/build-helpers.sh (requires X11 headers/pkg-config)')
    log_root = Path(os.environ.get('SOLIDWORKS_LOG_DIR', root / 'logs'))
    log_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='window-events-', dir=log_root))
    event_log, error_log = directory / 'events.jsonl', directory / 'stderr.private.log'

    def opener(path, flags):
        return os.open(path, flags, 0o600)

    with open(event_log, 'x', opener=opener) as out, open(error_log, 'x', opener=opener) as err:
        try:
            result = subprocess.run([str(native), str(pid), str(args.seconds * 1000)],
                                    stdout=out, stderr=err, timeout=args.seconds + 5, check=False)
        except subprocess.TimeoutExpired:
            print(json.dumps({'error': 'Observer timed out', 'event_log': str(event_log)}))
            return 1
    try:
        records = [json.loads(line) for line in event_log.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        records = []
    complete = (len(records) == 2 and all(isinstance(item, dict) for item in records)
                and records[0].get('linux_pid') == pid and 'window_exists' in records[1])
    report = {'linux_pid': pid, 'prefix': str(args.prefix.resolve()),
              'event_log': str(event_log), 'native_exit': result.returncode,
              'main_thread_alive': pid in running_applications(args.prefix),
              'summary': records[-1] if complete else None}
    if result.returncode:
        report['error'] = 'No observable mapped window, unavailable X11 display, or native observer failure'
    elif not complete:
        report['error'] = 'Incomplete observer output for the selected process'
    print(json.dumps(report, indent=2))
    return int('error' in report)
