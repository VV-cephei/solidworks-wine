#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
source "$SCRIPT_DIR/common.sh"
if [[ "${1:-}" == '--help' ]]; then
    printf 'Usage: build-helpers.sh\nBuild the installer, launcher and diagnostic helpers in build/.\n'
    exit 0
fi
[[ $# -eq 0 ]] || die 'Unexpected argument. Use --help.'
for compiler in gcc i686-w64-mingw32-gcc x86_64-w64-mingw32-gcc; do
    command -v "$compiler" >/dev/null || die "$compiler is required."
done
mkdir -p "$PROJECT_ROOT/build"
i686-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/msi-tool.c" -o "$PROJECT_ROOT/build/msi-tool.exe" -lmsi
note 'Built build/msi-tool.exe'
i686-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/window-tool.c" -o "$PROJECT_ROOT/build/window-tool.exe" -luser32 -lgdi32
note 'Built build/window-tool.exe'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/window-tool-test.c" -o "$PROJECT_ROOT/build/window-tool-test.exe" -luser32 -lgdi32
note 'Built build/window-tool-test.exe (isolated synthetic probe)'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/dead-rpc-test.c" -o "$PROJECT_ROOT/build/dead-rpc-test.exe" -lrpcrt4
note 'Built build/dead-rpc-test.exe (isolated synthetic probe)'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/shared-input-test.c" -o "$PROJECT_ROOT/build/shared-input-test.exe" -luser32
note 'Built build/shared-input-test.exe (hidden input-state probe)'
i686-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/com-probe.c" -o "$PROJECT_ROOT/build/com-probe.exe" -lole32 -luuid
note 'Built build/com-probe.exe'
gcc -std=c11 -O2 -Wall -Wextra -Werror \
    "$PROJECT_ROOT/native/media-checksum.c" -o "$PROJECT_ROOT/build/solidworks-checksum"
note 'Built build/solidworks-checksum'
if command -v pkg-config >/dev/null 2>&1 && pkg-config --exists x11; then
    read -r -a solidworks_x11_flags <<< "$(pkg-config --cflags --libs x11)"
    gcc -std=c11 -O2 -Wall -Wextra -Werror "$PROJECT_ROOT/native/window-events.c" \
        -o "$PROJECT_ROOT/build/window-events" "${solidworks_x11_flags[@]}"
    note 'Built build/window-events (read-only X11 observer)'
else
    warn 'Skipping optional window-events: X11 development headers/pkg-config are unavailable.'
fi
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror \
    "$PROJECT_ROOT/native/header-layout-test.c" -o "$PROJECT_ROOT/build/header-layout-test.exe" -lcomctl32 -luser32
note 'Built build/header-layout-test.exe'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/font-probe.c" -o "$PROJECT_ROOT/build/font-probe.exe" -lgdi32
note 'Built build/font-probe.exe'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/menu-probe.c" -o "$PROJECT_ROOT/build/menu-probe.exe" -luser32
note 'Built build/menu-probe.exe'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror -municode \
    "$PROJECT_ROOT/native/journal-tool.c" -o "$PROJECT_ROOT/build/journal-tool.exe" -lshell32 -lole32 -ladvapi32
note 'Built build/journal-tool.exe'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror \
    "$PROJECT_ROOT/native/control-paint-test.c" -o "$PROJECT_ROOT/build/control-paint-test.exe" -luser32
note 'Built build/control-paint-test.exe'
x86_64-w64-mingw32-gcc -std=c11 -O2 -Wall -Wextra -Werror \
    "$PROJECT_ROOT/native/dib-opengl-test.c" -o "$PROJECT_ROOT/build/dib-opengl-test.exe" -lopengl32 -lgdi32
note 'Built build/dib-opengl-test.exe'
