# Desktop startup — 2026-10-14

A separate runtime on the original Mint installation isolated a five-second
startup pause. The experiment kept the fonts, graphics workarounds,
application installation and CAD add-ins in place. The tested RPC patch is
included in the [current source recipe](ARCHITECTURE.md#why-each-wine-patch-exists).

## Measured delay

A `gio launch` benchmark of the installed shortcut reached
`StartupProcessCompleted` in 26.219 seconds. Module and CPU samples showed
SolidWorks sleeping early in startup. A bounded RPC trace attributed exactly
5.001 seconds to a busy OLE pipe owned by the stranded older SolidWorks session.
Its owner thread was already signaled as terminated, although surviving workers
kept the process and pipe registered.

`patches/wine-solidworks-dead-rpc.patch` checks that case before Wine's normal
busy-pipe wait. It requires an explicit opt-in, the exact Wine 9.22 local OLE
endpoint format, a queryable thread belonging to the encoded process, a
signaled thread handle and a SolidWorks server image. It returns the same
`RPC_S_SERVER_TOO_BUSY` result immediately. Live threads, MTA markers, other
endpoint formats, unrelated applications and uncertain owner queries keep
their original behavior. No process or endpoint is removed.

The launcher enables `SOLIDWORKS_WINE_FAST_DEAD_RPC=1`. Set it to `0` or
an empty value to disable the check. Runtimes without the patch ignore it.
The historical `startup-rpc-validated.json` marker selected a local candidate.
A fresh `wine-runtime/` built from this repository needs no marker.

## Timings and scope

| Desktop application-cold run | Readiness, seconds |
| --- | ---: |
| Previous runtime | 26.219 |
| Candidate, fast path enabled | 21.550 |
| Candidate, helper compilation running concurrently | 25.245 |
| Candidate, subsequent enabled run | 24.500 |
| Candidate, fast path disabled | 25.530 |
| Candidate, launcher defaults, before CAD checks | 20.631 |
| Updated installed desktop shortcut | 21.247 |

The fixed pause is removed: CEF module loading moved from 6.512 to about 1.5
seconds in all enabled runs. Total time still varies with the application's
.NET/WPF initialization. The best observed full-startup gain was 5.588 seconds;
these measurements do not support a fixed percentage for every launch.
Wine services and the host file cache were warm. A fresh boot with no stale
endpoint will not have this particular five-second delay to remove.

The enabled startup add-in is Automatic Drawings. Other optional add-ins were
already disabled at startup, so no add-in preference was changed. Part,
assembly and drawing creation remain available.

## Build, verification and rollback

Only `x86_64-windows/rpcrt4.dll` was rebuilt for `wine-runtime-startup/`, from
the checksum-verified Wine 9.22 archive. Other modules were retained from
the previous graphics and text experiments. The 32-bit RPC module was
unchanged. The seven patches present at this point applied without fuzz
and reproduced the compiled RPC source. The eighth patch, for
[shared input](STABILITY.md#mouse-clicks-and-shared-input-memory-2026-10-14),
was added later.

The isolated `native/dead-rpc-test.c` fixture recreated the occupied pipe and
terminated owner thread. With the check disabled, connection failure took
5.001 seconds; enabled, it took 0 ms with the same error 1723. Live-thread,
MTA and unrelated-pipe controls retained their approximately 200 ms configured
waits. The same dead-thread fixture under another executable name retained its
5-second wait. The fixture has its own lifetime bound and runs only in an
isolated test prefix; it does not use SolidWorks or licensing.

The separate Forge bridge passed 223 tests and lint checks, and this
toolkit passed 45 tests with static checks at that stage. Native helpers
built with warnings as errors. The [synthetic runtime test](VALIDATION.md#test-wine-without-solidworks)
now includes these RPC controls.

An 18-call live CAD check passed part extrusion and 12,000 mm³ volume/health
checks, native/STEP save, new assembly creation/save, and drawing creation with
a linked model view and native/PDF save. All three test documents closed cleanly
and no pre-existing document was modified.
The candidate also retained an empty visible window for a full 60-second
post-detach observation. Both projects passed all 268 source checks from a
separate source export. The installed shortcut was then backed up, regenerated
for the validated runtime and measured directly through `gio launch`.

The original experiment kept both earlier runtimes and a backup of the
shortcut. See [upgrade and rollback steps](USAGE.md) for doing this in your
own checkout. This optimization is independent of the [welcome screen and
flicker investigations](STABILITY.md).
