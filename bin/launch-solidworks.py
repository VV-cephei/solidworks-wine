#!/usr/bin/env python3
"""Internal launcher; environment/argument policy lives in run-solidworks.sh."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'lib'))
from solidworks_wine.launch import launch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wine', type=Path, required=True)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--prefix', type=Path, required=True)
    parser.add_argument('--log', type=Path, required=True)
    parser.add_argument('--reuse-existing', action='store_true')
    parser.add_argument('--isolated-journal', action='store_true')
    parser.add_argument('--dismiss-welcome', action='store_true')
    parser.add_argument('arguments', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    arguments = args.arguments[1:] if args.arguments[:1] == ['--'] else args.arguments
    return launch(args.wine, args.exe, arguments, args.prefix, args.log,
                  args.reuse_existing, ROOT / 'build/window-tool.exe',
                  ROOT / 'build/journal-tool.exe' if args.isolated_journal else None,
                  args.dismiss_welcome)


if __name__ == '__main__':
    raise SystemExit(main())
