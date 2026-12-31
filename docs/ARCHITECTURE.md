# Architecture and patch map

The toolkit has three distinct parts. **Source** is shared through Git.
The **runtime** contains Wine built for the host. The **prefix** is private
Windows application state. Rebuilding the runtime leaves the prefix alone.
Starting Wine against that prefix can update it.

```text
WineHQ archive + manifest + patches  →  private 64-bit and 32-bit Wine
native C sources                    →  installer, desktop and test helpers
user's complete media               →  file layout check
                                        ↓
dedicated prefix + prerequisites    →  MSI plan and release checks
private user input over stdin       →  payload staging and bounded install
                                        ↓
product + features + files          →  separate Login Manager repair
fonts and shortcut                  →  user activation and CAD tests
```

## Source map

| Location | Responsibility |
| --- | --- |
| [Manifest](../reproducibility.json) | Release identifiers, Wine checksum, ordered patches, workflow and evidence |
| [Shared shell environment](../bin/common.sh) | Path selection, per-process Wine overrides, staging and bounded server wait |
| [Preflight](../lib/solidworks_wine/preflight.py) | Compiler link probes, Winetricks verb inspection and offline media checks |
| [Wine builder](../bin/build-wine-runtime.py) | Source verification, patch application and bounded compilation |
| [Helper build](../bin/build-helpers.sh) | Host utilities and MinGW probes from [native/](../native) |
| [Prefix setup](../bin/setup-prefix.sh) | Winetricks and reported Windows 11 version |
| [Vendor prerequisites](../bin/install-vendor-prerequisites.py) | VBA, English resources, VSTA and CEF |
| [Direct installer](../bin/install-solidworks-direct.sh) and [controller](../bin/install-controller.py) | Installer-only MSXML overrides, planning, staging, verification and [Login Manager repair](../bin/repair-login-manager.py) |
| [Native MSI helper](../native/msi-tool.c) and [MSI queries](../lib/solidworks_wine/msi.py) | 32-bit Windows Installer API calls, exact release checks and feature selection |
| [Media](../lib/solidworks_wine/media.py) and [downloads](../lib/solidworks_wine/downloads.py) | Toolbox, Spatial IOP and optional authorized download recovery |
| [Supervisor](../lib/solidworks_wine/supervisor.py) and [verification](../lib/solidworks_wine/verification.py) | Prefix lock, busy check, watchdog, feature states and required files |
| [Credentials](../lib/solidworks_wine/credentials.py) and [publication audit](../bin/audit-repository.py) | Private input, serial redaction and whole-index checks |
| [Font configuration](../bin/configure-fonts.sh) | Checksummed Selawik files and prefix-local missing-family replacement |
| [Launcher](../bin/run-solidworks.sh), [session management](../lib/solidworks_wine/launch.py) and [desktop entry](../lib/solidworks_wine/desktop.py) | Startup flags, session reuse, journal preparation, rendering and desktop quoting |
| [Observer](../lib/solidworks_wine/observe.py) and [X11 event helper](../native/window-events.c) | Bounded numeric event summaries for an existing window |
| [Synthetic tests](../tests/runtime-smoke.sh) | Private Xvfb display, new unlicensed prefix, no vendor program |

Older probes in `tests/*.c`, `tests/*.cpp`, `tests/*.vbs` and `bin/*.c`
are investigation references. They are outside the maintained helper build.

## Why each Wine patch exists

The build applies these in manifest order to the **9.22 release tarball**.
See [historical installation evidence](PROGRESS.md),
[stability](STABILITY.md) and [desktop startup](DESKTOP_STARTUP.md)
for reproductions and control experiments.

| Patch | Problem and scope |
| --- | --- |
| [wine-windows-ui-text-scale.patch](../patches/wine-windows-ui-text-scale.patch) | Windows UISettings needs IAgileObject support and a normal text scale for the web installer. |
| [wine-urlmon-msxml-stream.patch](../patches/wine-urlmon-msxml-stream.patch) | Makes streams readable to native MSXML. The synchronous binding behavior is opt-in. |
| [wine-wininet-response-seek.patch](../patches/wine-wininet-response-seek.patch) | Keeps prefetched HTTP bytes when a response stream is rewound. |
| [wine-msi-solidworks-actions.patch](../patches/wine-msi-solidworks-actions.patch) | Handles specific registration failures, replaces dead custom-action servers and guards Spatial IOP staging. |
| [wine-comctl32-header-layout.patch](../patches/wine-comctl32-header-layout.patch) | Rejects invalid header layout pointers that previously crashed startup. |
| [wine-solidworks-control-repaint.patch](../patches/wine-solidworks-control-repaint.patch) | Preserves child geometry on zero-flag HWND_TOPMOST calls to avoid erasing PropertyManager labels. |
| [wine-solidworks-dead-rpc.patch](../patches/wine-solidworks-dead-rpc.patch) | Returns the same busy-pipe error immediately for an identified SOLIDWORKS OLE endpoint whose owner thread has exited. Live or uncertain owners retain the normal wait. |
| [wine-shared-input-offset.patch](../patches/wine-shared-input-offset.patch) | Includes the segment base in server offsets after shared memory grows. An optional client fallback checks exact object IDs on an older server. |

### How the MSI checks work

The [manifest](../reproducibility.json) fixes the exact core ProductCode,
version and Login Manager ProductCode. The main feature tree starts with
`SolidWorks` and seven additional roots, then recursively selects descendants
with levels 1–100. An earlier hand-written list installed Task Scheduler
without the main executable. The audit therefore checks every selected
feature plus `SLDWORKS.exe`, `sldappu.dll` and `lang/english/sldresu.dll`.

The scoped MSI workaround accepts access violations or debugger-inactive
results for four named registration actions on the two exact products.
The direct installer pre-extracts Spatial IOP and checks every archive
member's existence and size before the Wine guard can skip the matching
extraction actions. Scheduler resources are staged from `i386_B~1.cab`.
Keep the product and action guards narrow. A registration workaround can hide
a real registration failure. Verify the relevant application behavior.

The historical audit found six features reported as SOURCE. For those,
the verifier checks component paths and permits the Wine registry-marker
case only with the registry attribute, the expected root syntax and no
unexpected keypaths. A real source-file path still fails the audit. The
[installation investigation](PROGRESS.md#core-msi-success-and-separate-startup-failure)
has the details.

### Inspect the XML parser

Three older 32-bit probes can distinguish malformed XML from file or stream
handling problems. To build just those probes on Mint, the extra compiler
package is `g++-mingw-w64-i686`. The executables stay in the ignored build
directory.

```bash
mkdir -p build/research
for tool in msxml-parse msxml-load-file msxml-load-stream; do
  i686-w64-mingw32-g++ -std=c++11 -O2 -Wall -Wextra -Werror -static -municode \
    "tests/$tool.cpp" -o "build/research/$tool.exe" -lole32 -loleaut32 -luuid || break
done
```

- [msxml-parse](../tests/msxml-parse.cpp) creates a synthetic document and
  checks XPath selection. Look for `loaded=-1` and `node=yes`.
- [msxml-load-file](../tests/msxml-load-file.cpp) takes a Windows path to a
  small local XML fixture and checks the root name length.
- [msxml-load-stream](../tests/msxml-load-stream.cpp) uses the same fixture
  in a memory stream. It compares loading at end of stream and after rewinding.

Use synthetic input in a separate, unlicensed [test prefix](VALIDATION.md#test-wine-without-solidworks).
Each probe reports the unversioned, 3.0 and 6.0 classes separately. Inspect
the results even when the program exits successfully. For direct MSI tests
the relevant per-process override is `msxml3,msxml6=b`. Native MSXML is
needed by the graphical Installation Manager. Testing the built-in parsers
alone cannot validate the manager's URLMon or WebView2 behavior.

## Configuration contract

Use absolute paths in ignored `config.local.sh`. Source it explicitly from
the checkout. The desktop entry stores the runtime and prefix paths only.

| Variable | Default or effect |
| --- | --- |
| `WINE_BIN` | Explicit selection wins. A fresh clone uses `wine-runtime/bin/wine` once built. |
| `WINEPREFIX` | `<clone>/prefix`. Keep stable across launches. |
| `SOLIDWORKS_FULL_MEDIA_DIR` | `<clone>/full-media`, the complete matching vendor media. |
| `SOLIDWORKS_INSTALLER` | `$HOME/Downloads/SolidWorksSetup.exe`, optional bootstrapper. |
| `SOLIDWORKS_MEDIA_DIR` | `<clone>/media`, bootstrapper extraction. |
| `SOLIDWORKS_SERIAL_FILE` | `<clone>/serial.txt`, private input file. |
| `SOLIDWORKS_LOG_DIR` | `<clone>/logs`, including evidence and backups. |
| `WINETRICKS_BIN` | Host Winetricks or absolute [local script path](INSTALL.md#if-winetricks-lacks-vcrun2022). |
| `SOLIDWORKS_MSI_XML_MODE` | `builtin` for the core direct MSI. `prefix` is diagnostic. Login Manager always uses built-in MSXML. |
| `SOLIDWORKS_WEBVIEW2_DIR` | Explicit WebView2 directory for the optional downloader. |
| `SOLIDWORKS_CDP_URL` | Loopback bridge endpoint, port 9222 for the web installer or 9223 for the downloader. |
| `SOLIDWORKS_WINE_WAIT_TIMEOUT` | 180-second Wine server idle wait. |
| `SOLIDWORKS_PREREQUISITE_TIMEOUT` | 3600-second Winetricks bound. |
| `SOLIDWORKS_DOWNLOAD_TIMEOUT` | 1200-second optional graphical downloader bound. |

For compatibility with the original development checkout, the shared shell
looks for executable runtimes with local marker files in this priority order:
`wine-runtime-input/`, `wine-runtime-startup/`, `wine-runtime-stability/`,
then `wine-runtime/`. Neither the candidate directories nor their markers
are distributed. Do not create markers to select a build. Use `WINE_BIN`.
The selected loader, server, `wine64`, `wineboot` and `winecfg` must come
from the same `bin/` directory. Missing tools do not fall back to the host
Wine on `PATH`.

The environment sets `WINEARCH=win64`, matching companion binaries, menu and
debugger overrides, `SOLIDWORKS_URLMON_SYNC_BINDTOSTORAGE=1` and
`SOLIDWORKS_MSI_IGNORE_REGISTRATION_DEBUGGER_INACTIVE=1`. WebView2 flags
include a disabled sandbox. Only the graphical installer and downloader
request a debugging port by default. Read [security](SECURITY.md).

### Launch settings

| Setting | Behavior |
| --- | --- |
| `SOLIDWORKS_WINE_PRESERVE_CONTROL_TEXT=1` | Enable the targeted repaint patch for application launch. |
| `SOLIDWORKS_WINE_FAST_DEAD_RPC=1` | Enable the stale OLE endpoint check. |
| `SOLIDWORKS_WINE_RECOVER_SHARED_INPUT=1` | Enable client recovery against an already running older Wine server. The server offset fix is unconditional. |
| `WINE_D3D_CONFIG=renderer=no3d` | Default WPF fallback for the blank Plane panel. Explicit overrides, including an empty value, win. |
| `GALLIUM_DRIVER` | Inherited unless a local validated bitmap policy selects softpipe and the variable is unset. No policy marker ships in Git. |

Set an individual patch opt-in above to `0` for a controlled comparison.
Restart the application normally for a changed environment to take effect.
See [troubleshooting](TROUBLESHOOTING.md) before changing graphics settings.

## Concurrency and evidence

Installers and repair use `.solidworks-install.lock` plus live process
checks. Empty launches with reuse enabled use `.solidworks-launch.lock`.
These coordinate different operations. Never start CAD during maintenance.
The GUI runs in its own process group, directing output to a private file.
Wine services can retain a pipe after the application has exited.

The installer supervisor records elapsed time, status and any stop reason.
MSI results 0 and 3010 require independent product checks. VSTA currently
has a weaker bootstrapper-exit check. The layout and vendor prerequisite
plans do not run Wine. Core `--plan` and `--verify` query Wine APIs, which
may start services. Neither requests a product install or repair.
