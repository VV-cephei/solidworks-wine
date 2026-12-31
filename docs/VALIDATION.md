# Validation and support boundaries

## Which setup was tested?

The working application was **SOLIDWORKS Design 2026 SP03.2 English** on
Linux Mint 21.3, x86-64, Cinnamon/X11, AMD RX 5600-series. The original
Wine loader reports `wine-9.22-95-g96a94318125`. That installation evolved
through local module replacements. The later input candidate's source
manifest matches the WineHQ 9.22 archive checksum and the eight patch hashes
in this checkout. This does not establish that all historical binaries were
built from the release archive.

The public recipe starts from the **Wine 9.22 release tarball**. Keep the
following results separate. A clean build, a new unlicensed Wine test prefix
and a fresh licensed SOLIDWORKS installation answer different questions.

| Stage | What was observed | Limit |
| --- | --- | --- |
| Source and Wine patches | Independent source export under a path with spaces, helper compilation, verified archive, eight zero-fuzz patches. | The full Wine build uses a simple path. |
| Vendor media | Read-only plan found the four prerequisites, matching core and Login Manager packages, 141 selected features and no missing catalogued Toolbox archives. | A plan does not install or verify all cabinet contents. |
| Core installation on the historical host | MSI result 0, independent feature and file audit passed. Six SOURCE states were explained by a component-level [registry marker audit](ARCHITECTURE.md#how-the-msi-checks-work). | The original install and later work used the existing desktop setup. |
| Login Manager | Separate repair succeeded, with the expected product state, DLL and successful managed registration on the original host. | Installation records cannot confirm entitlement. |
| Activation | Each user must complete and confirm official activation. | No permanent activation claim. A title or grace-period launch cannot verify it. |
| Startup | Workspace, empty new part, Selawik fallback, no splash, welcome workaround, normal close. | Earlier intermittent exits are unresolved. |
| Interactive CAD | Mouse-driven sketch and extrusion, native save/reopen and a 25 mm offset plane. | One workflow on one desktop. See [input and panel checks](STABILITY.md#mouse-clicks-and-shared-input-memory-2026-10-14). |
| CAD via automation | Three-sketch bracket, one body, native reopen, STEP save. Separate tests covered assembly creation/save and a linked drawing view with PDF output. | The separate automation bridge and private models are unnecessary for the manual test below. |
| Graphics | PropertyManager labels persisted across redraws. Softpipe fixed a particular striped shaded PDF. | Padded 24-bit bitmap rows, intermittent flicker and other rendering configurations need more testing. |

### Source and runtime verification on Mint

- The September 4 source package passed 33 tests and compiled six helpers.
  The October 15 snapshot passed 46 toolkit tests. See [the notebook](PROGRESS.md)
  for the sequence of corrections.
- On December 31, 2026 (UTC), the source review checked a separate export
  in a directory with spaces. All 69 unit tests passed. The 14 maintained
  helpers compiled with warnings treated as errors, including the optional
  X11 event observer. The toolchain was Python 3.10.12, GCC 11.4,
  MinGW-w64 GCC 10 (win32) and ShellCheck 0.8.0.
- A fresh WineHQ download matched the pinned checksum. All eight patches
  applied without fuzz. The Wine build used simple paths, eight jobs, and
  separate, empty work and runtime directories. The shell's injected
  Nix graphics paths were removed for the build. This host lacked the
  unversioned i386 GL and GnuTLS linker names. A temporary build-only
  library path supplied them from the installed system libraries.
  For a new machine install the [development packages](INSTALL.md#2-install-host-dependencies).
  The package transaction was simulated locally. No system packages were
  changed.
- A full build attempt uncovered a 32-bit IDL target problem. The failing
  `actxprxy` source required `__RPC_WIN64__` even though GCC was compiling for
  i386. Removing the forced compiler flag let Wine set `-m32` on the compiler
  **and** its build tools. The clean rebuild produced a WIN32 proxy and a
  32-bit object. See [build recovery](TROUBLESHOOTING.md#wrong-platform-in-a-generated-proxy).
- Both architectures compiled and installed into the new private runtime.
  It reports `wine-9.22`. The installed MSI module is 32-bit Winelib and
  the 64-bit RPC module is PE. The build completed with warnings, including
  signedness and declaration placement in the input patch. Optional features
  such as 32-bit OSMesa and Vulkan were absent on this host.
- The isolated tests below passed against both the original input-fix
  runtime and the clean build. The latter reported Windows 11. The three
  [MSXML probes](ARCHITECTURE.md#inspect-the-xml-parser) loaded synthetic XML
  from text, files and rewound streams for all three built-in classes.
  A stream positioned at the end failed in each case.
- The clean build read both installer plans in a disposable prefix. It found
  all four prerequisite packages, the expected core release and Login
  Manager, 141 features and no missing listed media. As a negative control,
  `--verify` correctly rejected the empty prefix with zero of three required
  files present. No commercial installer, activation, live CAD launch or
  modification of the existing application prefix was part of this review.

**Still needed** — a full vendor prerequisite and licensed installation
from scratch with the published runtime, preferably on another machine.
VSTA is checked by bootstrapper exit only. Winetricks downloads and host
dependencies can change. The setup is not bit-for-bit reproducible.

| Environment | Current status |
| --- | --- |
| Original Mint 21.3 / Cinnamon X11 | Historical application and CAD results above. |
| Fresh Mint 21.x or Ubuntu 22.04 | Package guidance and reproduction target. Needs an independent end-to-end report. |
| Ubuntu 24.04, 26.04 and other x86-64 Linux | Source CI or porting targets. No vendor application certification. |
| Wayland-only, ARM, other Wine releases or SOLIDWORKS service packs | Outside the validated baseline. |
| Large assemblies, simulation, PDM, all add-ins and production workloads | Unproven. Test your own workflows on disposable copies. |

## Test Wine without SOLIDWORKS

First build the [private runtime and helpers](INSTALL.md#3-build-private-patched-wine).
On Ubuntu or Mint the additional packages are `xvfb` and `xauth`. Then run

```bash
./tests/runtime-smoke.sh
```

This defaults to `wine-runtime/bin/wine`. For another private build, prefix
the command with `WINE_BIN=/absolute/path/to/bin/wine`. A new test directory
under `build/runtime-smoke-*/` contains a private synthetic home, prefix and
log. The runner ignores the normal `WINEPREFIX`, starts Xvfb on an available
display, disables Wine's HTML and Mono installers in the test, and leaves
the directory available for local diagnosis. Each run consumes space. Never
use a test prefix as the application prefix.

| Probe | Passing behavior |
| --- | --- |
| Loader and minimal setup | Expected version family and a new win64 prefix through `setup-prefix.sh --minimal`, including the Windows 11 setting. |
| Font configuration | The checksummed Selawik files install and the GDI probe finds the Segoe UI alias. |
| 32-bit MSI helper | The Windows Installer API reports an unknown product for a null test identifier. |
| Common control | A valid header layout works and three invalid pointers are rejected. |
| Repaint | A zero-flag child TOPMOST call preserves geometry and avoids a parent erase. |
| Shared input | Caret ownership and cursor readback succeed after 600 temporary desktops with client recovery disabled. |
| Window selection | Hidden and minimized model frames restore, ambiguous frames are refused, unrelated dialogs are left alone. |
| RPC controls | The stale endpoint returns the same error faster when enabled. Live, unrelated and disabled controls retain their normal waits. |
| Journal and shutdown | A private journal and preference backup are created in the test prefix and the server becomes idle. |

Two fixtures test exact executable-name matching. The runner copies the
project's own probes into separate temporary directories under the name
`SLDWORKS.exe`. No vendor binaries or CAD models are used. Do not run the
fixtures manually in a working prefix.

### Compare bitmap renderers

If a shaded export has stripes, run this separate diagnostic. It requires
GLX on the virtual display and Wine built with 64-bit OSMesa support.
The [bitmap probe](../native/dib-opengl-test.c) draws neutral gray into
small offscreen bitmaps and checks the bytes before and after conversion.

```bash
./tests/runtime-smoke.sh --bitmaps
```

This creates another isolated prefix. It runs 48 cases with default
rendering and repeats them with `GALLIUM_DRIVER=softpipe` in a new process.
Counts are **failures / cases**, grouped by pixel depth and row padding.
Exit 0 means both sets passed, 1 means rendering errors were detected,
and 2 indicates an incomplete comparison. Known failures are excluded
from the ordinary smoke test.

These results were identical on the original input-fix runtime and the
clean rebuild using Mint's Mesa 23.2.1 under Xvfb.

| Bitmap backend | 24-bit aligned | 24-bit padded | 32-bit |
| --- | ---: | ---: | ---: |
| Default (llvmpipe) | 4 / 6 | 16 / 18 | 0 / 24 |
| softpipe | 0 / 6 | 12 / 18 | 0 / 24 |

If no samples are produced, check `xvfb-run -a glxinfo -B` (the
`mesa-utils` package) and the 64-bit Wine configure log for OSMesa.
One Xvfb build on the test machine had no GLX visuals. The distribution's
Xvfb supplied them. See [bitmap results](STABILITY.md#shaded-pdf-diagnosis)
and [the per-launch comparison](TROUBLESHOOTING.md#stripes-in-a-shaded-pdf).

## Check a real CAD workflow

Once you have installed and activated the application with your own license,
use a **new local test folder** and only disposable files.

1. Open a new part in millimeters. Check the template font and the mouse
   response on the Sketch and Features tabs. Resize the window and check that
   the Rectangle PropertyManager labels remain visible.
2. Draw and dimension a 40 × 30 mm rectangle. Extrude it 10 mm with no draft,
   thin feature or cuts. Rebuild. Under Evaluate → Mass Properties, expect
   a volume of **12,000 mm³** for one solid body.
3. Save as a native part, close it normally, reopen and recheck the volume.
   Try exporting STEP and independently opening the result.
4. Select Front Plane, then Reference Geometry → Plane. Check that the panel
   is populated. Make a plane offset by **25 mm** and confirm the distance.
5. If relevant, insert the part in a disposable assembly and create a drawing
   with a linked model view. Save and reopen both. Inspect a shaded PDF for
   stripes, missing text and altered dimensions.
6. Close normally, restart and check settings and the saved files. Record
   failures separately, including the exact step where they first appeared.

## Community result checklist

Use the [compatibility issue template](https://github.com/VV-cephei/solidworks-wine/issues/new?template=compatibility.md).
Successes and partial results both help. Include the source revision,
distribution, architecture, display session, GPU and driver, Wine build,
Winetricks version, language, and fresh versus reused prefix. Mark each
stage PASS, FAIL or NOT RUN. Report only whether the user confirmed official
activation, without any identifying details.

Share sanitized summaries only. Remove account names, local paths, license
information and URLs containing session data. Never attach raw logs, registry
exports, activation screens, vendor media or CAD documents. See [security](SECURITY.md).
