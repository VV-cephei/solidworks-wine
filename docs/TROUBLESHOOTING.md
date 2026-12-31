# Troubleshooting

Use the section for the **first step that failed**. Save documents and close
applications normally before repairs. Preserve the runtime, prefix, journals
and logs. A second installer, a forced Wine shutdown or an activation reset
can make recovery harder. Read [security](SECURITY.md) before inspecting logs.

| Symptom | Start here |
| --- | --- |
| Missing development files, Winetricks verbs or wrong Wine | [Host and build](#compiler-errors-or-incompatible-wine) |
| Missing payload, rollback, MSI 1603 or only Task Scheduler installed | [Media and MSI](#msi-success-without-a-working-application) |
| Black installer window | [Optional web installer](#black-installation-manager) |
| Repeated Login Manager or license prompt | [Prerequisite and activation](#login-manager-missing-or-registration-type-keeps-returning) |
| Frozen splash, exit after about a minute, journal warning | [Startup](#startup-and-journals) |
| Missing desktop shortcut or helper | [Desktop](#shortcut-does-not-launch) |
| Missing Segoe UI font | [Fonts](#segoe-ui-unavailable) |
| Mouse stops responding, missing text or blank Plane panel | [Input and panels](#mouse-clicks-and-blank-controls) |
| Colored stripes in exports | [Shaded PDF](#stripes-in-a-shaded-pdf) |
| Flicker, unexplained exit or slow models | [Observation and diagnostics](#graphics-failures-or-slow-viewport) |

## Compiler errors or incompatible Wine

Run `./bin/check-host.sh --preflight` from the checkout. If 64-bit checks
pass but 32-bit checks fail, check multilib and the **i386 development**
packages for each missing library. An installed graphics driver or versioned
runtime library alone does not supply all linker files. For missing
`vcrun2022`, see [the local Winetricks option](INSTALL.md#if-winetricks-lacks-vcrun2022).

Read the first failure in `build/repro-wine/step-N.log` and the corresponding
`build64/config.log` or `build32/config.log`. If an ordinary Mint compiler
finds a different environment's GL libraries, you may see a false
“no OpenGL library found” and unresolved GLIBC symbols. This occurred on
the test host with a Nix-injected `LD_LIBRARY_PATH`. If that matches your
setup, compare in a normal host terminal, or try just the link check with

```bash
env -u LD_LIBRARY_PATH -u LIBGL_DRIVERS_PATH -u GBM_BACKENDS_PATH ./bin/check-host.sh --preflight
```

Use a consistent toolchain for the build. Avoid changing global library
paths or disabling X11, TLS or OpenGL. The same one-command environment can
wrap the documented build if it resolves a confirmed library mismatch.

A cached tree may have a different patch set or an interrupted extraction.
A nonempty runtime may be a working installation. Choose [new work and
runtime paths](USAGE.md#updating-an-existing-installation) in either case.
`wine --version` alone does not prove that any patches are installed.
Use the [isolated tests](VALIDATION.md#test-wine-without-solidworks).

### Wrong platform in a generated proxy

If `dlls/actxprxy/*_p.c` fails with “Invalid build platform for this proxy”,
check the 32-bit Makefile's `TARGETFLAGS`. On x86-64 it must include `-m32`.
Older instructions passed `CC="gcc -m32"` at configure time, which made
Wine treat the host as i686. Its 64-bit IDL compiler then generated Win64
proxies. The updated builder lets Wine configure the C and C++ compilers,
IDL tools and 32-bit library search path together. Use the updated script
from a native x86-64 shell without compiler overrides forcing 32-bit mode.
Use a **new** work directory to avoid stale generated files. Do not modify
the generated platform checks.

## MSI success without a working application

1. Source your local config and run `./bin/check-host.sh --media`. Check the
   [case-sensitive layout](INSTALL.md#1-clone-and-choose-paths) and the
   catalogued Toolbox files. A missing `sldim/sldim.xml` means the catalog
   is absent or you selected the wrong directory.
2. With helpers and prefix ready, run `./bin/install-solidworks-direct.sh --plan`.
   Resolve any wrong release, missing Login Manager, transform or archives.
   Do not edit product codes or force an `ADDLOCAL` list.
3. For an existing install, run `./bin/install-solidworks-direct.sh --verify`.
   Keep the matching MSI and transform available. Check the real executable,
   selected features and component audit. A registered product can still
   lack the main program. See the [feature audit](ARCHITECTURE.md#how-the-msi-checks-work).

**MSI 1603** is a final failure code. Identify the first failed action
in a locally redacted log before retrying. The original investigation found
different causes on separate attempts.

| Failure or symptom | What to check |
| --- | --- |
| Registration XML or Toolbox XML resource | Keep built-in MSXML on the direct MSI and Login Manager paths. Remove a diagnostic `SOLIDWORKS_MSI_XML_MODE=prefix` override for the next direct attempt. The web installer needs native MSXML. |
| `SldToolboxUpdater` | Include the complete `toolbox/` directory. A known successful update took about three minutes. Check progress before concluding that it is stuck. |
| `InstallSpatialIOP` or `CopySpatialIOP` | Check the matching `swwi/data/spatialiop.zip`, free space, 7-Zip and the all-member audit. Never export a pre-extracted flag manually. |
| Task Scheduler registration | Check `swwi/data/i386_B~1.cab` for the two English resources. Use the direct controller to stage them under its lock. |
| Timeout or another controller holds the lock | Inspect the private run's `state.json` and active processes. Wait for a live installer to finish. The lock file may remain on disk after its owner exits. Do not remove it to start another installer. |
| Startup crash in `COMCTL32` / `HEADER_Layout` | Confirm the patched Wine binary and run the isolated header-layout test. The recorded startup fault was a null layout pointer. |

If only Toolbox is missing, first complete the vendor download.
`bin/download-toolbox.py` and `bin/extract-toolbox.py` support [authorized
catalog recovery](PROGRESS.md#black-window-evidence-and-authorized-missing-media-recovery)
with a fresh wizard session. They do not grant access. Keep all session URLs
and logs private.

## Startup and journals

Try the [standard empty launch](USAGE.md#launch-the-workspace). A splash
warning appeared while Cinnamon waited for startup. The launcher adds the
undocumented `/m` workaround only when no document or macro arguments are
supplied. It leaves desktop hang detection unchanged. Initialization still
takes time. The [RPC patch](DESKTOP_STARTUP.md) addresses one specific
five-second pause when an older local endpoint is still busy.

**Workspace closes after 51–54 seconds.** The original host reproduced a
self-exit with the welcome screen left open. `--dismiss-welcome` closes
only that modeless screen on a new empty launch. Rebuild helpers if
`window-tool.exe` is missing. This does not fix all unexplained exits.

**Journal warning or second session.** An invalid journal folder or surviving
workers from an older process can block startup. Use `--reuse-existing`
to avoid duplicate empty launches and `--isolated-journal` for a fresh folder.
Review [journal recovery](USAGE.md#journals-and-recovery) before changing
the saved preference. Preserve existing journals and autorecovery files.

## Mouse clicks and blank controls

- **New, Sketch or toolbar buttons ignore clicks.** In older 9.22 builds
  the server lost shared-memory offsets after the pool grew. Install the
  [input patch](STABILITY.md#mouse-clicks-and-shared-input-memory-2026-10-14)
  by rebuilding the runtime. Let the old server exit naturally after saving
  and closing work. Updating the launcher alone does not update the server.
- **Rectangle PropertyManager labels disappear after resizing.** Confirm the
  repaint patch and the launcher's default
  `SOLIDWORKS_WINE_PRESERVE_CONTROL_TEXT=1`. The [redraw test](STABILITY.md#disappearing-control-text)
  covers persistent missing text. Brief flicker remains under investigation.
- **Plane preview appears but the panel is blank.** The launcher now defaults
  to `WINE_D3D_CONFIG=renderer=no3d` for WPF. An explicit value wins, even
  an empty one. For the normal renderer comparison, close the app and use
  `WINE_D3D_CONFIG= ./bin/run-solidworks.sh --no-splash --dismiss-welcome`.
  This is separate from forcing the OpenGL viewport onto the CPU.
  [The offset-plane test](STABILITY.md#blank-plane-propertymanager-2026-10-15)
  verified a 25 mm offset.
- **A large task pane hides the model.** Check whether the app-level task
  pane is covering the document and toggle it from the application menu.
  A normal narrow pane can also report itself visible. The
  [layout investigation](PROGRESS.md#oversized-app-task-pane-diagnosed-2026-09-06-utc)
  explains how the two cases were distinguished.

## Stripes in a shaded PDF

On one Mesa setup, 24-bit bitmap output had spurious colors. You can run
[`./tests/runtime-smoke.sh --bitmaps`](VALIDATION.md#compare-bitmap-renderers)
without any vendor software or model. For an application test, close the app
and compare a disposable export in a fresh process.

```bash
GALLIUM_DRIVER=softpipe ./bin/run-solidworks.sh --no-splash --dismiss-welcome --reuse-existing --isolated-journal
```

The original host saw an improvement for an aligned 648 × 607 image.
**Padded 24-bit rows can still be wrong.** Visually inspect exports and
measurements before using them. The override is per process and can slow
software rendering. Fresh builds do not contain the original host's private
bitmap policy. See [bitmap test results and the rejected experiment](STABILITY.md#shaded-pdf-diagnosis).

## Segoe UI unavailable

Close SOLIDWORKS and run `./bin/configure-fonts.sh`, then restart. Build helpers
first if `font-probe.exe` is missing. The fix uses unmodified OFL Selawik fonts
and a Wine-only missing-family alias; it is not proprietary Segoe UI. Documents,
templates, and warning preferences are unchanged. Review typography before
using generated drawings. Do not download random proprietary font copies.

## Login Manager missing or registration type keeps returning

First confirm that all launches use the same `WINEPREFIX` and private runtime.
Generate the shortcut with `./bin/install-desktop-shortcut.sh`. Close the app,
then run `./bin/repair-login-manager.sh` if its prerequisite warning returns.
Complete official activation with your own license. Repeated prompts may be
an entitlement/activation problem rather than a setting; consult your school
or vendor. Never copy another user's registration or suppress license checks.

## Black Installation Manager

The preferred core install uses complete media and `install-solidworks-direct.sh`.
The web installer can render internally but fail to paint its native window.
A black body alone does not prove a hang. The optional bridge observes that
page; it is not a native-window rendering fix.

If complete media is unavailable, prefer an authorized download on supported
Windows. The experimental Linux downloader requires its own prefix, native
MSXML, .NET, VC++, and WebView2. Its tested WebView2 version was 119.0.2151.97,
which is old and should not be treated as a secure general browser. Newer
vendor runtimes require testing. Do not fetch old binaries from random mirrors.

Optional setup from the clone, with the private Wine runtime already built:

```bash
WINEPREFIX="$PWD/download-prefix" ./bin/setup-prefix.sh
WINEPREFIX="$PWD/download-prefix" ./bin/install-solidworks.sh --extract-only
python3 -m venv .venv
.venv/bin/pip install websocket-client==1.8.0
```

Install the WebView2 runtime provided by your authorized matching media into
that download prefix using its normal vendor installer. This may download a
newer runtime and is not independently validated. Set `SOLIDWORKS_WEBVIEW2_DIR`
to the absolute directory containing `msedgewebview2.exe` if auto-discovery
cannot choose exactly one runtime. Do not source/copy the application prefix's
registry wholesale. Build helpers before starting the downloader.

```bash
./bin/download-media.sh
```

While it runs, a second terminal can inspect the local page:

```bash
SOLIDWORKS_CDP_URL=http://127.0.0.1:9223 .venv/bin/python bin/installer-bridge.py status
umask 077
mkdir -p logs
capture_dir="$(mktemp -d "$PWD/logs/wizard-XXXXXXXX")"
SOLIDWORKS_CDP_URL=http://127.0.0.1:9223 .venv/bin/python bin/installer-bridge.py capture "$capture_dir/page.png"
```

Page text and screenshots can contain credentials. Keep them private. The bridge
has `--help` and accepts serial input privately through stdin. Do not put a
serial in command arguments. Wizard interactions and acceptance of terms remain
the user's responsibility. Do not expose the debugging port or keep unrelated
browser content open. The downloader is bounded and isolated from the main
prefix; do not restart an active download because a bridge call times out.

## Graphics failures or slow viewport

For a one-off diagnostic, try `./bin/run-solidworks.sh --software-rendering`.
CPU rendering is slower and not a performance fix. Inspect matching host/32-bit
graphics drivers; don't change system GPU/desktop settings automatically.
`./bin/diagnose.sh` writes local host/path details requiring privacy review.

For a read-only observation of a visible window, run

```bash
python3 bin/observe-solidworks.py --seconds 60
```

This selects the sole healthy SolidWorks process in `WINEPREFIX` and records
numeric X11 focus, map, resize, expose and destruction events into private logs.
It reports whether the window and application main thread survived. It performs
no GUI interaction. With multiple instances, specify `--pid LINUX_PID`; this is
different from the Windows process ID used by MCP. The optional native helper
is built by `bin/build-helpers.sh` when X11 headers and `pkg-config` are available.
Pixel-only flicker may not produce these events; the trace does not replace a
visual reproduction.

For process IDs and exception details in a future Wine launch, first save work
and close SolidWorks normally, then use:

```bash
WINEDEBUG=-all,+timestamp,+pid,+seh ./bin/run-solidworks.sh --no-splash --dismiss-welcome --reuse-existing --isolated-journal
```

Debug channels apply when a process starts; reusing an existing application
does not change its channels. This is a temporary diagnostic setting and can
produce substantial private output. The next ordinary desktop launch retains
normal logging. Inspect logs with the redaction command in [SECURITY.md](SECURITY.md).

## Shortcut does not launch

Use an absolute private `WINE_BIN`, confirm the prefix exists, and regenerate
the shortcut after a move. Wine build paths may also require a rebuild. Trust
the desktop file using the desktop UI if required. Some desktops do not display
desktop icons; the shell launcher remains available. Do not use an old `.lnk`
that points at another Wine prefix. If the shortcut references missing or
outdated helpers, run `./bin/build-helpers.sh` first. See [upgrades](USAGE.md#updating-an-existing-installation)
before replacing an existing shortcut.

## Optional Forge bridge recovery

This applies only to users of the separate SOLIDWORKS Forge MCP bridge in
Codex. No bridge is needed for desktop use.

The MCP bridge and the SolidWorks application have independent lifetimes. A COM
disconnect or uncertain request poisons the bridge to prevent accidental retries.
Restarting only SolidWorks does not reset that protection.

Inspect the application and any unsaved work first. From your separate
`solidworks-forge-mcp` checkout, inside the current Codex session, run:

```bash
uv run solidworks-forge reload-codex-mcp
```

This uses Forge's existing cooperative handoff and Codex reload mechanism; it
does not kill SolidWorks or wineserver. It updates the Forge generation setting
for loaded Codex threads and records a private configuration backup. An active
CAD operation blocks handoff. Verify `code_reloaded: true` and then call
`get_runtime_status`: the server PID/generation should change and `poisoned`
should be false. If refresh is queued, inspect with `--status-only` at the next
safe boundary instead of repeatedly requesting reloads.

Use `connect_solidworks(launch=false)` to attach to an existing application.
If none is running, use `launch=true`. Inspect open documents before continuing;
never blindly repeat the mutation that lost its connection.

Recovery validation, 2026-11-11: a poisoned live connector was replaced using
this command. A new SolidWorks 34.3.2 session created and saved a 40 x 30 x 10 mm
block with clean feature health and volume 12000 mm³. Native reopen and bridge
detach/reattach preserved that volume and the same application process. This
verifies recovery, not a root-cause fix for the earlier application exits.
