#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
if [[ "${1:-}" == --help || "${1:-}" == -h ]]; then
    cat <<'HELP'
Usage: [WINE_BIN=/absolute/path/to/bin/wine] ./tests/runtime-smoke.sh [--bitmaps]

Test Wine and synthetic helpers on a private Xvfb display. Defaults to
wine-runtime/bin/wine. A new disposable prefix and logs are kept under build/.
No vendor software, serial, existing prefix or desktop session is used.

  --bitmaps   Run only the 24/32-bit bitmap comparison, first with default
              rendering and then with Mesa softpipe. Pixel errors return 1.
              Known failures are described in docs/STABILITY.md.
HELP
    exit 0
fi
[[ $# -eq 0 || ( $# -eq 1 && $1 == --bitmaps ) ]] || { echo 'Unexpected argument. Use --help.' >&2; exit 2; }
for tool in xvfb-run Xvfb xauth; do
    command -v "$tool" >/dev/null || { echo "Missing $tool. Install Xvfb and xauth." >&2; exit 1; }
done
export WINE_BIN="${WINE_BIN:-$root/wine-runtime/bin/wine}"
unset DISPLAY WAYLAND_DISPLAY XAUTHORITY
exec xvfb-run -a env SOLIDWORKS_TEST_DISPLAY=1 python3 "$root/tests/runtime_smoke.py" "$@"
