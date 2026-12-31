# Everyday use and upgrades

These commands assume you have [installed](INSTALL.md) the application. Run
them from the checkout. If you use nondefault paths, run
`source ./config.local.sh` in each new terminal. Keep your existing
`WINEPREFIX` and use one runtime at a time. A prefix holds the Windows files,
settings, journals and local licensing state. Keep it private.

## Launch the workspace

```bash
./bin/run-solidworks.sh --no-splash --dismiss-welcome --reuse-existing --isolated-journal
```

To create a desktop shortcut with those options, run
`./bin/install-desktop-shortcut.sh` once. The shortcut stores absolute paths
to the launcher, runtime and prefix. It does not source a shell config or
include your serial. If the desktop asks, mark the file trusted after reviewing
it. Some desktops don't display icons. The shell command works independently.

| Option | What changes |
| --- | --- |
| `--no-splash` | Adds `/m` only to an otherwise empty launch. This avoids Cinnamon's startup hang prompt on the tested release. Initialization still takes time. |
| `--dismiss-welcome` | On a new empty launch the helper waits about a minute for the uniquely owned modeless welcome screen. It leaves other dialogs, preferences and existing sessions alone. |
| `--reuse-existing` | Serializes empty starts. If a matching process is already running in this prefix, it tries to show the single model frame. A second click during startup does not create another instance. |
| `--isolated-journal` | Before a new process starts, writes the journal-folder preference and saves its previous value. See below. |
| `--software-rendering` | Sets `LIBGL_ALWAYS_SOFTWARE=1` for troubleshooting. Expect slower graphics. |
| `--exe PATH` | Selects a specific installed `SLDWORKS.exe` when automatic discovery would be ambiguous. |

Use the menu to open a model in a running instance. To start with a file or
an explicit macro argument, use a **Windows path inside this prefix** after
`--`. These are examples. Replace the names and run only macros you trust.

```bash
./bin/run-solidworks.sh -- 'C:\Models\Example Part.SLDPRT'
./bin/run-solidworks.sh -- /m 'C:\Macros\MyMacro.swp'
```

The wrapper forwards supplied arguments unchanged. It suppresses its own
splash, welcome and reuse behavior for them. An explicitly requested isolated
journal still applies. Use `./bin/run-solidworks.sh --help` for the full syntax.

## Journals and recovery

The default shortcut sets **SolidWorks Journal Folders** to a fresh directory
under `%APPDATA%\SOLIDWORKS\SOLIDWORKS 2026\WineJournals`. Each directory
contains `previous-journal.reg` for that change. Older journals and recovery
data remain in place. A reused session keeps its current journal. The setting
persists after exit, so omitting the flag stops rotation but does not undo a
previous change.

If a previous session failed, protect unsaved work and use the application's
recovery tools first. Review the private launch log for the new folder and the
corresponding backup. The vendor documents this setting under
`HKEY_CURRENT_USER → Software → SOLIDWORKS → SOLIDWORKS 2026 → ExtReferences`.
To restore it, close the application first and use only the reviewed backup
for that specific change in the same prefix. Reverting to an invalid path
will bring the warning back. Never import someone else's registry data.
See the
[vendor's journal guidance](https://help.solidworks.com/2026/english/SolidWorks/sldworks/c_Preventative_File_Management.htm).

## Updating an existing installation

1. Save and close documents normally. Wait for the application and installers
   to finish. Keep a private recoverable backup of your own state, including
   models stored outside the prefix. A Git clone contains only the toolkit.
2. Record the current source revision and the exact runtime and prefix used
   by your shortcut. Fetching source does not change the checkout.

   ```bash
   git status --short --branch
   git rev-parse HEAD
   git fetch origin
   git log --oneline HEAD..origin/main
   git diff --stat HEAD...origin/main
   ```

3. Review the changes. If your checkout has local edits or divergent history,
   preserve them and reconcile them first. On a clean tracking branch, update
   and rebuild the helpers. The newer desktop options need both
   `window-tool.exe` and `journal-tool.exe`.

   ```bash
   git merge --ff-only origin/main
   ./tests/static-check.sh
   python3 -m unittest discover -s tests -p 'test_*.py' -v
   ./bin/build-helpers.sh
   ```

4. To keep using the old runtime, keep its `WINE_BIN`. For new Wine patches,
   build beside the old runtime using **unused** paths. Here the revision
   distinguishes builds. Use a different suffix if a path already exists.

   ```bash
   revision="$(git rev-parse --short HEAD)"
   candidate="$PWD/wine-runtime-$revision"
   python3 bin/build-wine-runtime.py --build --jobs 4 \
     --work-dir "$PWD/build/wine-$revision" --runtime-dir "$candidate"
   WINE_BIN="$candidate/bin/wine" ./tests/runtime-smoke.sh
   ```

5. After checking the [test results](VALIDATION.md), and with the old
   prefix idle and backed up, try the new runtime explicitly. Wine may update
   prefix internals when switching builds. A runtime switch alone cannot
   roll back those changes.

   ```bash
   export WINE_BIN="$candidate/bin/wine"
   ./bin/check-host.sh
   ./bin/run-solidworks.sh --no-splash --dismiss-welcome --reuse-existing --isolated-journal
   ```

   Test your own disposable model, save, reopen and exit. If satisfied,
   update the `WINE_BIN` line in ignored `config.local.sh`. For a different
   existing shortcut, `./bin/install-desktop-shortcut.sh --replace` backs up
   the previous file under `$SOLIDWORKS_LOG_DIR/desktop-backups/` (default
   `logs/desktop-backups/`) before replacing it.

## Return to the earlier runtime

Close the application normally and allow the prefix's Wine server to exit.
Set `WINE_BIN` back to the exact earlier absolute path in your local config,
source it, check the selected runtime with `./bin/check-host.sh`, and rerun
the launcher. Regenerate the shortcut with `--replace` only if it was changed.
Do not switch individual DLLs in a running runtime. Never reset activation,
delete a prefix or force a server shutdown to resolve a launch problem.

If you moved the checkout, inspect the absolute paths and rebuild Wine at the
new location if needed. A source update does not require reinstalling
SOLIDWORKS, entering another serial or re-running the vendor prerequisites.
See [troubleshooting](TROUBLESHOOTING.md) if the issue persists.
