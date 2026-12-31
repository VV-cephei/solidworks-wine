# Installing SOLIDWORKS 2026 SP03.2 on Linux

This guide reproduces the English SOLIDWORKS Design setup on x86-64 Linux
with X11 and 32-bit userspace. It builds Wine 9.22 in your checkout. The
[validation record](VALIDATION.md) separates the historical Mint installation
from clean source builds and synthetic tests. A fresh end-to-end vendor
installation using this exact recipe still needs independent testing.

**Already have a working installation?** Use [everyday use and upgrades](USAGE.md)
to preserve it. These steps are for a new runtime and dedicated prefix.

## Before you start

- Plan for a long compile, a graphical session and substantial free space.
  Start with **60 GiB or more** for source, build trees, media and the prefix.
  Check each filesystem separately and allow extra room for models and backups.
- Obtain your own valid license, serial and **complete English 2026 SP03.2
  media**, including Toolbox and Login Manager. A bootstrapper alone is
  insufficient. Use your school or vendor's authorized channel. The
  [official installation guide](https://files.solidworks.com/Supportfiles/SW_Installation_Guide/2026/English/install_guide.pdf)
  describes downloading installation files on Windows. There is also an
  [experimental Linux downloader](TROUBLESHOOTING.md#black-installation-manager).
- Review vendor terms before running unattended prerequisite and MSI commands.
  You make all license and activation decisions. Use a normal desktop account.
  Run only host package management with administrator privileges.
- Read [security](SECURITY.md). Wine can access host files. The WebView2
  compatibility flags disable sandbox features. The optional web installer
  and downloader request debugging ports. Keep them local and use only
  trusted media, documents and macros.
- Stop on any failed command. Do not delete a prefix, overwrite a working
  runtime, or force an application closed. Save work and close all programs
  in the target prefix before setup, installation or repair.

## 1. Clone and choose paths

Use a permanent directory on a local Linux filesystem. Start with a simple
path without spaces for Wine's upstream build tools. Media paths can contain
spaces. Skip the clone if you already have the repository.

```bash
git clone https://github.com/VV-cephei/solidworks-wine.git
cd solidworks-wine
cp -n config.example.sh config.local.sh
```

Edit `config.local.sh` to set `SOLIDWORKS_FULL_MEDIA_DIR` to the **directory
containing** `sldim/`, `swwi/`, `toolbox/` and `PreReqs/`. Do not store a
serial there. Run all commands from the checkout and source this file in
each new terminal. It is ignored by Git and never loaded automatically.

```bash
source ./config.local.sh
./bin/check-host.sh --media
```

This read-only layout check needs Python 3.10+ and Bash. It checks for
nonempty files and reads the Toolbox list from the XML catalog without
starting Wine or requesting credentials. Fix missing inputs before installing.
To build and test Wine alone, skip the media configuration, `--media`
and the post-build `./bin/check-host.sh` check that looks for vendor files.
Use `--preflight` and the isolated tests at the end of step 3.

<details>
<summary>Expected layout on a case-sensitive filesystem</summary>

```text
your-media-directory/
  PreReqs/VBA/vba71.msi
  PreReqs/VBA/vba71_1033.msi
  PreReqs/VSTA17/vsta_setup.exe
  sldim/sldim.xml
  swcef/CEF for SOLIDWORKS Applications.msi
  swloginmgr/SOLIDWORKS Login Manager.msi
  swwi/data/solidworks.msi
  swwi/data/1033.mst
  swwi/data/spatialiop.zip
  swwi/data/i386_B~1.cab
  swwi/data/... remaining vendor cabinets and payloads ...
  toolbox/... ZIP archives listed in sldim.xml ...
```

The original catalog listed 19 Toolbox archives. The check follows **your**
catalog. It cannot authenticate the media, verify every cabinet or confirm
the MSI version. The later MSI plan checks the product and feature tables.

</details>

Default locations are `wine-runtime/`, `prefix/`, `full-media/`, `serial.txt`
and `logs/` in the checkout. A Wine prefix is a directory with its own
Windows files and registry. Use a new dedicated one. Check for inherited
`WINEPREFIX` and `WINE_BIN` settings in your shell. Use absolute paths for
[overrides](ARCHITECTURE.md#configuration-contract).

## 2. Install host dependencies

The starting package list below is for **Ubuntu 22.04 and Mint 21.x**.
Review the package manager's proposed changes before accepting. Keep the
matching 32-bit graphics runtimes for your GPU. Do not replace a working
proprietary driver just to follow a Mesa example.

```bash
sudo dpkg --add-architecture i386
sudo apt update
sudo apt install build-essential gcc-multilib g++-multilib \
  gcc-mingw-w64-i686 gcc-mingw-w64-x86-64 \
  git ripgrep python3 python3-venv p7zip-full unzip patch flex bison pkg-config \
  winetricks cabextract curl xz-utils util-linux \
  xdg-user-dirs libglib2.0-bin desktop-file-utils python3-gi \
  libx11-dev libx11-dev:i386 libxext-dev libxext-dev:i386 \
  libxrender-dev libxrender-dev:i386 libxrandr-dev libxrandr-dev:i386 \
  libxi-dev libxi-dev:i386 libxcursor-dev libxcursor-dev:i386 \
  libxfixes-dev libxfixes-dev:i386 libxinerama-dev libxinerama-dev:i386 \
  libfreetype-dev libfreetype-dev:i386 libosmesa6-dev \
  libgl-dev libgl-dev:i386 libgnutls28-dev libgnutls28-dev:i386 \
  libasound2-dev libasound2-dev:i386 libpulse-dev libpulse-dev:i386 \
  libdbus-1-dev libdbus-1-dev:i386 libfontconfig-dev libfontconfig-dev:i386
```

Optional tests use `shellcheck`, `xvfb` and `xauth`. For newer releases or
other distributions, map these to the corresponding multilib, development
and MinGW packages. Those platforms are porting targets. This recipe needs
classic WoW64 with a 32-bit Unix build. New WoW64 and a stock distribution
Wine have different behavior. See the [Wine build documentation](https://gitlab.winehq.org/wine/wine/-/wikis/Building-Wine).

```bash
./bin/check-host.sh --preflight
```

This tests the tool list, Winetricks verbs, and 32/64-bit linking against X11,
OpenGL, FreeType and GnuTLS. It never starts Wine or runs the compiled tests.
Read warnings about disk space and displays separately. The full Wine
configure check still determines which optional features are present.

### If Winetricks lacks vcrun2022

The Ubuntu 22.04 `20210206` script lacks this verb. One option is a local
checkout of the upstream [20260125 release](https://github.com/Winetricks/winetricks/releases/tag/20260125).
It contains the required verbs. This verifies the script source only.
Redistributable downloads can change or fail.

```bash
git clone --depth 1 --branch 20260125 https://github.com/Winetricks/winetricks.git downloads/winetricks-20260125
echo '431f82fc74000e6c864409f1d8fb495d696c03928808e3e8acffc45179312a7b  downloads/winetricks-20260125/src/winetricks' | sha256sum --check
```

Stop on a checksum mismatch. After reviewing the script, add this line to
`config.local.sh` if needed, source the file again and repeat preflight.

```bash
export WINETRICKS_BIN="$PWD/downloads/winetricks-20260125/src/winetricks"
```

## 3. Build private patched Wine

```bash
./tests/static-check.sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
./bin/build-helpers.sh
python3 bin/build-wine-runtime.py --prepare-only
```

Preparation downloads Wine 9.22 from WineHQ into `downloads/`, checks its
[SHA-256](../reproducibility.json), applies all **eight** patches with zero
fuzz, and prints the build commands. To use a local archive, add
`--source-archive /absolute/path/to/wine-9.22.tar.xz` to both preparation and
build commands. The same checksum is required. Preparation alone compiles
nothing. When you are ready for a potentially hours-long build, run

```bash
python3 bin/build-wine-runtime.py --build --jobs 4
./wine-runtime/bin/wine --version
./bin/check-host.sh
```

Expect `wine-9.22` and check that the selected path is the new private
runtime. A warning about an uninitialized prefix is expected at this stage.
The builder compiles 64-bit PE modules followed by 32-bit Unix/Winelib modules
with `--with-wine64` and `--without-mingw`. It installs both in the new
directory and refuses an existing nonempty runtime. Configure requires X11,
OpenGL, FreeType and GnuTLS. Review warnings in `build/repro-wine/step-N.log`.

Each build step has a two-hour default timeout. Adjust `--step-timeout` or
`--jobs` deliberately on slower machines. The cached source stamp identifies
a recipe, not arbitrary manual edits. For a new build use unused
[`--work-dir` and `--runtime-dir` paths](USAGE.md#updating-an-existing-installation).
Keep the original runtime intact.

**Optional checkpoint** — [test Wine without SOLIDWORKS](VALIDATION.md#test-wine-without-solidworks)
with `./tests/runtime-smoke.sh`. This uses Xvfb and a separate disposable
prefix. Never use that test prefix for installation.

## 4. Initialize the application prefix

```bash
./bin/setup-prefix.sh
```

On a new setup this creates the dedicated 64-bit prefix. On an existing
prefix it would perform an update. Winetricks installs corefonts, VC++ 2010
and 2022, MSXML 3 and 6, and .NET 4.8. The script sets Windows 11 mode after
the prerequisites. The working installation used .NET **4.8** even though
some media contain 4.8.1. Follow normal Wine Gecko prompts as appropriate.

`--minimal` and `--no-dotnet` are for diagnostics. A successful minimal
prefix is insufficient for SOLIDWORKS. Inspect any download, checksum or
timeout error before retrying. Do not substitute DLLs from unofficial sites.

## 5. Check both installer plans

```bash
./bin/install-vendor-prerequisites.sh --plan
./bin/install-solidworks-direct.sh --plan
```

The first checks for four vendor packages. The second uses Wine and the
read-only MSI API. Wine may start services. No serial is needed for either.
The plan includes local paths, so keep it private. Before proceeding require

- ProductCode `{6172DDB3-98E6-46E1-A0C1-DB8FD05063EF}` and ProductVersion
  `34.132.0003` for **2026 SP03.2**.
- A matching Login Manager package and an empty `missing_media` list.
- The `SolidWorks` feature and its descendants. The reference plan selected
  141 features. A registration record alone can represent Task Scheduler only.

Stop on a different release, an incomplete download or a failed query.
Do not rename other media to fit the recipe.

## 6. Install vendor prerequisites and set the serial

After reviewing the license terms and closing programs in this prefix, run

```bash
./bin/install-vendor-prerequisites.sh --install
python3 bin/set-serial.py
```

VBA x64, VBA English resources, VSTA 2022 and CEF install in sequence with
a prefix lock and private logs. Require successful MSI results and product
states. VSTA is checked only by bootstrapper exit. The original installation
had VBA 7.1.11.35, VSTA 17.0.33529 and CEF 147.0.34792.0. A clean installation
of the full prerequisite sequence needs further validation.

Type your own serial into the hidden terminal prompt. The file is mode 0600.
Existing files are preserved unless you explicitly choose `--replace`.
Never include a real serial in arguments, a shell variable, a screenshot or
an issue. Format checks do not confirm entitlement.

## 7. Install and verify the core application

```bash
./bin/install-solidworks-direct.sh
./bin/install-solidworks-direct.sh --verify
```

Without flags, the first command starts the installation. It stages Task
Scheduler resources and pre-extracts Spatial IOP. It checks every Spatial
archive member for existence and size before enabling the specific Wine
workaround. The serial reaches the helper over stdin. The direct MSI and
Login Manager use Wine's built-in MSXML. Keep native MSXML for the web
installer and leave application defaults unchanged.

The installer reports progress and writes private evidence in
`logs/install-TIMESTAMP/`. The default limits are 30 minutes overall,
four minutes without observed progress and 256 MiB of monitored logs.
It uses up to four CPUs with reduced priority. The Toolbox updater alone
took about three minutes in one successful run. A watchdog timeout can stop
this prefix's Wine server. Investigate before changing `--timeout SECONDS`
or `--idle-timeout SECONDS`.

After a successful core audit the controller releases its lock and runs the
separate Login Manager repair. Require a successful repair and a
`"verified": true` core report. The latter checks the product, selected
features, component paths and required files. It does not retest Login
Manager or confirm activation. If only that prerequisite failed, see
[Login Manager recovery](TROUBLESHOOTING.md#login-manager-missing-or-registration-type-keeps-returning).

## 8. Fonts, desktop and first launch

```bash
./bin/configure-fonts.sh
./bin/install-desktop-shortcut.sh
./bin/run-solidworks.sh --no-splash --dismiss-welcome --reuse-existing --isolated-journal
```

Font setup checks the bundled Selawik files, backs up registration settings
and sets a prefix-local missing-family alias for Segoe UI. A genuine Segoe UI
installation takes precedence. Review typography on drawings. No template
edits are needed.

The shortcut uses the XDG desktop directory. If discovery fails, supply
`--desktop-dir /absolute/desktop/path` or use the shell launcher. The
[launcher reference](USAGE.md) explains the journal-folder change, controls
and replacement policy.

Handle license agreements, registration and **official activation** yourself.
The welcome helper leaves license and error dialogs alone. A visible main
window is insufficient evidence of permanent activation.

## 9. Check the result

Create an empty part, confirm the missing-font warning is gone, exit normally
and reopen. Test a [small disposable model](VALIDATION.md#check-a-real-cad-workflow),
including native save/reopen and any exports or add-ins you need. Keep the
working prefix and private backups. Report only sanitized results using the
[compatibility checklist](VALIDATION.md#community-result-checklist).
