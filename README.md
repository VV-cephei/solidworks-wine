# SOLIDWORKS 2026 on Linux with Wine

[![Source checks](https://github.com/VV-cephei/solidworks-wine/actions/workflows/source-checks.yml/badge.svg)](https://github.com/VV-cephei/solidworks-wine/actions/workflows/source-checks.yml)

Build a private copy of Wine, install SOLIDWORKS Design from your own media,
and use a desktop launcher that keeps the same Wine prefix between sessions.
This repository contains the eight Wine patches, installer and verification
tools, desktop fixes, and tests used to investigate the Linux setup.

**Target** — English **SOLIDWORKS 2026 SP03.2**, Wine **9.22**, x86-64 Linux
with 32-bit libraries and X11. The working desktop was Linux Mint 21.3,
Cinnamon/X11, with an AMD RX 5600-series GPU.

**You need complete vendor media including Toolbox, a valid license and official
activation.** Eligible student licenses are welcome. No SOLIDWORKS software,
keys, installed prefixes or activation data are distributed. This is an
independent experiment outside the vendor's [supported configurations](https://www.solidworks.com/support/system-requirements).
Keep a supported Windows installation available for work you depend on.

## Get started

| What you want to do | Where to start |
| --- | --- |
| Install on a new machine | [Installation guide](docs/INSTALL.md) · [What has been tested](docs/VALIDATION.md) |
| Launch, update or roll back a working setup | [Everyday use and upgrades](docs/USAGE.md) |
| Fix startup, input, rendering, media or install errors | [Troubleshooting by symptom](docs/TROUBLESHOOTING.md) |
| Check a Wine build without vendor media | [Synthetic runtime tests](docs/VALIDATION.md#test-wine-without-solidworks) |
| Report a result or help develop a fix | [Contributing](CONTRIBUTING.md) · [Compatibility report](https://github.com/VV-cephei/solidworks-wine/issues/new?template=compatibility.md) |

### New checkout

With Git, Bash and Python 3.10+ installed, start as a normal desktop user.

```bash
git clone https://github.com/VV-cephei/solidworks-wine.git
cd solidworks-wine
./bin/check-host.sh --preflight
```

This checks tools and compiles tiny 32-bit and 64-bit link tests. It does
not start Wine, download packages or ask for a serial. Missing dependencies
are expected on a new machine. Follow the [installation guide](docs/INSTALL.md)
for the package list, a Winetricks version with `vcrun2022`, and the build.
After setting `SOLIDWORKS_FULL_MEDIA_DIR`, run `./bin/check-host.sh --media`
to catch missing inputs before a long compile.

### Already installed

Keep the working runtime and prefix. Source your local configuration if you
use custom paths. After [building the helpers](docs/USAGE.md#updating-an-existing-installation),
this is the same empty launch the generated desktop shortcut uses.

```bash
./bin/run-solidworks.sh --no-splash --dismiss-welcome --reuse-existing --isolated-journal
```

The launcher reuses an existing instance, avoids a startup exit associated
with the welcome screen, and gives a new session its own recoverable journal
folder. The splash workaround uses undocumented `/m` behavior on an **empty**
command line. [Files, macros and launcher options](docs/USAGE.md) have
separate instructions. Updating the source alone does not install new Wine
patches.

## What has worked

**Clean Wine build, December 2026.** The patched Wine 9.22 release compiled
and installed locally on Mint 21.3. It passed the isolated runtime tests
and read the 141-feature installer plan. The separate [bitmap comparison](docs/VALIDATION.md#compare-bitmap-renderers)
still reproduces rendering errors. The application results below come from
the earlier installation.

| Stage | Evidence on the original Mint host |
| --- | --- |
| Installation | Core MSI completed, 141 selected features and required files audited, Login Manager repaired. |
| Interactive use | Workspace, new part, mouse-driven sketch and extrusion, save/reopen, a 25 mm offset plane, normal exit. |
| CAD and export | A modeled bracket survived native reopen. Separate tests covered STEP export, assembly save, a linked drawing view and PDF output. |
| Remaining issues | Intermittent exits and flicker, padded 24-bit bitmap rows, untested add-ins and workloads. No fresh end-to-end installation on another machine has been established. |

The original installation evolved through local module replacements.
[Validation](docs/VALIDATION.md) distinguishes those CAD results from a clean
Wine build, synthetic tests, and user-confirmed activation. Read the
[stability investigation](docs/STABILITY.md) and
[startup measurements](docs/DESKTOP_STARTUP.md) for reproductions and limits.

## Project reference

- [Architecture and patch map](docs/ARCHITECTURE.md), [version manifest](reproducibility.json)
  and [historical investigation](docs/PROGRESS.md)
- [Security and private logs](docs/SECURITY.md), [safe Git workflow](docs/GITHUB.md)
  and [agent instructions](AGENTS.md)
- [Licenses](LICENSE.md) cover original code and documentation (MIT), Wine
  patches (LGPL-2.1-or-later) and bundled Selawik fonts (OFL-1.1).
  No paid development tool, AI service or cloud account is required.
