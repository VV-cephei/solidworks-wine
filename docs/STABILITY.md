# Stability, input and graphics on the Mint desktop

These are October 14–15, 2026 observations on the original installation.
Local runtime names below identify experiments. Their binaries, validation
markers, checkpoints, CAD documents, logs and screenshots are private.
The [installation guide](INSTALL.md) builds the maintained patches together.
For current controls and recovery see [everyday use](USAGE.md) and
[troubleshooting](TROUBLESHOOTING.md).

Several tests used a separate SOLIDWORKS Forge automation bridge through
the Model Context Protocol (MCP). This toolkit works without that bridge.
See [desktop startup](DESKTOP_STARTUP.md) for the separate five-second
RPC wait and [validation](VALIDATION.md) for what other users can repeat.

## Mixed workload

A bounded stress test with the bridge recorded 893
MCP calls on one SolidWorks process without a CAD crash or unexpected connection
loss. Twelve part cycles, four connection handoffs, assembly/drawing/bracket
workloads, 24 real frame resizes and eight hide/show cycles passed their final
checks. All five Rectangle PropertyManager labels remained visible in the 24
captured frames. This was one session on one installation. Separate runs
had unexplained exits. The original runtime and the earlier shortcut were
preserved before these experiments.

## Launcher and journal recovery

The desktop entry uses `--no-splash --dismiss-welcome --reuse-existing --isolated-journal`.
An empty repeated desktop launch reuses a healthy instance; simultaneous starts
are serialized. Explicit document and macro arguments retain their normal
meaning. The GUI starts in its own process group, so a caller's group timeout
does not also send SIGTERM to SolidWorks. Exit status goes into the private log.

The existing-window helper now identifies the main frame by its direct
`swMdiClient` child. Live inspection found five thick-frame roots belonging to
one instance; hidden WPF, property-browser and Chromium helpers made the old
unique-root check refuse to bring the main window forward. The corrected check
found the single model frame. `native/window-tool-test.c`, run as a synthetic
`SLDWORKS.exe` in an isolated prefix/display, verified main-frame selection,
hidden/minimized restoration, untouched helper windows and refusal of ambiguous
model frames. Reproduce the synthetic case with [the runtime test](VALIDATION.md#test-wine-without-solidworks).

Live startup exposed a journal warning blocking initialization. The recorded
journal preference referred to a nonexistent folder, while a previous process
with a dead main thread retained the real journal through surviving workers.
The journal helper creates a fresh folder under the Wine user's application
data and changes only `SolidWorks Journal Folders`. Each folder contains an
exact `previous-journal.reg` rollback. Old journals and autorecovery data are
preserved. This implements the vendor's documented journal-folder setting:
[Preventive File Management](https://help.solidworks.com/2026/english/SolidWorks/sldworks/c_Preventative_File_Management.htm).

The separate bridge filtered PID-specific COM entries against live model frames
before binding and waited for native startup completion. Measured MCP readiness
fell from about 49 to 29–30 seconds with Wine services/file caches warm.

Later empty-window tests reproduced a self-exit with code 1 around 51–54 seconds
after launch, including normal startup without `/m` and no COM connection.
Opening a part or closing only the modeless `swWelcomeScreen` avoided that exit.
The latter empty instance survived 100 seconds after MCP detached. The new
`--dismiss-welcome` option starts a bounded helper beside startup, closes only
the unique welcome screen owned by the identified model frame, and changes no
saved preference. It refuses ambiguous frames/screens and leaves other dialogs
alone. Existing sessions and supplied document/macro arguments are excluded.
This workaround addresses one reproducible startup path. The internal
failure and other historical exits remain unresolved.

## Disappearing control text

`patches/wine-solidworks-control-repaint.patch` is an opt-in, Wine 9.22 backport
inspired by Denis Bonnenfant's [Wine MR11543](https://gitlab.winehq.org/wine/wine/-/merge_requests/11543),
bug 27403. It preserves Windows' no-move behavior for child `HWND_TOPMOST`
calls with zero flags, avoiding the parent erase that removes PropertyManager
headers. Set `SOLIDWORKS_WINE_PRESERVE_CONTROL_TEXT=1` to enable it in a runtime
built with this patch. It does not include the newer Wine focus changes.

The experiment used a separate local build named `wine-runtime-stability/`.
The [native test](../native/control-paint-test.c) on a private Xvfb display
produced these results.

| Runtime | Child rectangle unchanged | Parent erase count |
| --- | --- | --- |
| Original | false | 1 |
| Candidate, workaround enabled | true | 0 |

The candidate was compiled with X11, FreeType and OpenGL enabled. This isolated
test proves the targeted control behavior. Two real SolidWorks 23-call CAD runs
also passed, and the captured shaded viewport is clear. Broader flicker/focus
checks remain separate gates. Eight live frame resizes/redraws retained all five
Rectangle PropertyManager labels in every captured frame (OCR plus a visual
check), with no physical input detected by a raw X11 guard. The frames
show that text persisted after redraws. They cannot rule out transient flashes.

## CAD checks on the repaint build

Static checks and 41 toolkit tests passed at this stage, including a
process-group SIGTERM test proving the detached GUI child survived its
launcher's termination. Native helpers built with warnings as errors.
Two 23-call modeling, save, export and reopen sequences passed, including
the optimized API context. The bridge's native COM/STA fixture passed in an
isolated prefix. The cause of earlier process exits remains unresolved.

A larger practice bracket passed 87 MCP calls without tool errors. Three
fully defined sketches, three merged bosses, one body, clean feature
health, native and STEP save, close/reopen and geometry readback all
passed. Final volume was 24,032.34031318938 mm³. Total recorded API-call
time was 132.873 seconds.

## Shaded PDF diagnosis

The stripes were reproduced independently in 24-bit offscreen OpenGL bitmap
rendering with the host Mesa llvmpipe backend. Aligned-width 32-bit cases were
clean. Switching the software bitmap backend to softpipe removed the corrupt
colors in the aligned-width native tests and the actual shaded PDF. The same
648 × 607 raster went from 29,058 spurious colored pixels to zero; its shaded
geometry and native PDF output were retained. Export took 1.66 seconds.
The historical launcher selected softpipe from a local
`bitmap-renderer-validated.json` policy. The Radeon hardware GLX renderer
remained available. Fresh builds have no such marker. For a controlled
comparison, see [shaded PDF troubleshooting](TROUBLESHOOTING.md#stripes-in-a-shaded-pdf).

The final default-policy check launched SolidWorks without an explicit
`GALLIUM_DRIVER` override. The actual application environment selected softpipe
and enabled the control-text workaround. Automatic COM startup took 49.068
seconds; shaded PDF export took 1.641 seconds and its extracted bitmap again had
zero spurious colored pixels. The rendered PDF was visually checked.

The native probe also exposed a separate Wine 9.22 row-stride error for padded
24-bit DIB rows (widths 65 and 649): seven bytes differ over eight rows even with
softpipe. That case remains under investigation. All 32-bit cases pass. The
probe is [native/dib-opengl-test.c](../native/dib-opengl-test.c).

An isolated row-buffer experiment corrected all 48 padded/aligned bitmap cases,
but lost GDI-written pixels during a later no-op GL synchronization. The
baseline preserved those pixels. That experiment was rejected and removed
from the maintained patches and build manifest. Do not promote this
experiment based only on a passing raster test. The row-padding issue
is still open.

## Remaining fault and flicker evidence

A serial-redacted scan of 261 historical launch logs found 36 unhandled-fault
notices and 12 earlier SEH error lines. Most repeated fault addresses are
`0x140017ed9`, but those messages do not identify the executable. Historical
thread IDs have been reused, so querying their current owners cannot attribute
the old faults. No corresponding minidumps or CXPD reports remained. The
stranded session produced two `0x80004003` notices without a call site.
Neither the affected module nor the cause of thread exit was established.

A direct X11 observer recorded no focus, map/unmap, resize or expose events
during a 60-second idle observation of the current app. Its isolated positive
control detected eight resizes and eight exposes. The Windows event-hook
attempt was excluded after failing its positive control. This idle result does
not verify behavior during an unknown user action or detect pixel-only flashes.

`python3 bin/observe-solidworks.py --seconds 60` now provides the bounded,
read-only X11 observation during an active CAD/MCP workflow. It selects a healthy
process from the specified prefix, refuses unrelated PIDs and stores numeric
events in 0700/0600 logs. It was verified on the real app and with an isolated
resize/normal-exit control. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for
future exception logging that includes process IDs. The broader flicker and
earlier random-exit cause still require a reproducible action or new fault data.

## Mouse clicks and shared input memory (2026-10-14)

Real XTest mouse clicks reproduced New and CommandManager controls ignoring
clicks, even with MCP disconnected and `CommandInProgress=false`. Native
`GetCursorPos` failed, and Wine reported a shared-session object ID mismatch.
The Wine 9.22 server allocates later shared-memory segments but records each
object's offset relative to its segment, omitting the segment's file offset.
This breaks cursor, button and GUI focus readback after the shared pool grows.
The correction is also present in
[Wine 10.0's upstream mapping source](https://github.com/wine-mirror/wine/blob/wine-10.0/server/mapping.c).

`patches/wine-shared-input-offset.patch` corrects the server allocation. Its
64-bit client compatibility path also supports the already-running old server:
on an ID mismatch, it checks that server's deterministic segment bases in a
read-only mapping and accepts only the exact live object ID. The normal lookup
is unchanged. Recovery is opt-in through
`SOLIDWORKS_WINE_RECOVER_SHARED_INPUT=1`, enabled by the private launch environment.
Search is bounded to a 64 MiB session mapping; missing or invalid IDs still fail.
The client never changes the server's memory or terminates a process.

The local `wine-runtime-input/` experiment retained the startup candidate
and replaced only 64-bit `win32u.so` and `wineserver`. The older server
was allowed to keep running. The new server takes effect on the next
natural start. In that mixed build only the 64-bit client had the fallback.
A full source build applies the patch to both architectures.

The hidden native `shared-input-test.exe --isolated-grow` holds 600 temporary
desktops, then checks caret ownership and cursor readback on a new GUI thread.
Run grow mode only in an isolated, unlicensed test prefix. It reproduced failure
with the old client/server, passed with the fixed client and old server, and
passed with the corrected server while client recovery was disabled. Desktop
handles and the hidden window are closed normally; no input is injected.

The real GUI check used pointer movement and button events, with screenshots
between actions, to open New, create a part, select its plane, switch toolbar
tabs, enter a sketch, draw a rectangle and create Boss-Extrude1. No COM mutation
created the geometry. Subsequent COM inspection found one solid, six faces,
twelve edges, 13,059.147964622656 mm³ and no feature-health issues. The part was
saved and reopened, and the installed shortcut's final runtime passed mouse
checks for New/Cancel and Sketch/Features tabs. Commands can paint
asynchronously. Wait for visible UI changes before choosing another control.

All eight patches applied independently with zero fuzz. Compiled input/server
source matched that independent recipe. The experimental bitmap changes are
absent. At that point native helpers, static checks, 45 toolkit tests and 223
Forge checks passed. These results cover the listed workflow. They leave
rare exits and flicker open. [Rolling back a runtime](USAGE.md#return-to-the-earlier-runtime)
can bring back its previous input limitations.

## Blank Plane PropertyManager (2026-10-15)

Mouse clicks selected Front Plane and opened Reference Geometry → Plane, but
the Plane PropertyManager stayed blank while its model preview appeared.
The problem reproduced with the control-text repaint opt-in enabled and
disabled, with the default and widescreen workspaces, and after disabling the
simplified interface. Native cursor/focus readback worked. Window inspection
found a visible WPF host where the controls should have appeared; this alone
does not identify the underlying rendering defect.

A new process with `WINE_D3D_CONFIG=renderer=no3d` displayed the complete Plane
panel. Actual mouse clicks and keyboard input then created Plane1, offset
25 mm from Front Plane, in a new part. Read-only COM inspection confirmed
Front Plane as the parent, equal plane rotations, a 0.025 m translation and
`IRefPlaneFeatureData.Distance=0.025`. Model health reported no issues.
The part was saved privately.

The launch environment now defaults to `renderer=no3d`, allowing WPF's software
fallback without changing registry settings, the installed runtime or global
graphics settings. Desktop and MCP launches share this launcher. Explicit
`WINE_D3D_CONFIG` values, including an empty value, are preserved. To restore
normal Wine renderer selection for one launch, use
`WINE_D3D_CONFIG= ./bin/run-solidworks.sh`; an existing process must exit normally
before a changed rendering environment takes effect.

The saved extruded block still rendered through the application's OpenGL model
view. This checks the Plane workflow and that model view; it does not validate
every add-in, Direct3D feature, large-assembly performance or the separate rare
exits. A software fallback can affect features that use Direct3D.

Static checks and 46 toolkit tests passed, also from an audited source-only
export at a different path. A follow-up process inherited the new default with
no explicit renderer override. GUI revalidation of that launch stopped when
physical user input was detected; it remains an incomplete startup check. A
normal exit request did not close the extra instance immediately. No CAD
or Wine process was terminated.
