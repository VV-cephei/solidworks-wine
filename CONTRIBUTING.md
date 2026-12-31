# Contributing

Documentation corrections, translations, small source fixes, regression tests,
and honest compatibility reports are welcome. No paid tools, AI account, or
access to someone else's license is required. Treat contributors respectfully,
explain reproducible behavior, keep feedback about the work, and protect each
other's private data.

Read [README](README.md), [architecture](docs/ARCHITECTURE.md), and
[security](docs/SECURITY.md). AI assistants must also read [AGENTS.md](AGENTS.md).
Do not contribute vendor media, proprietary DLLs/fonts/icons, serials, activation
records, model files, raw logs, or authenticated URLs. Contributions to original
code use MIT. Wine-derived changes retain LGPL 2.1-or-later. Keep OFL fonts
unmodified with their license.

Use a branch and a small pull request explaining the issue, change, tests, and
remaining limitations. Add a regression test for changed behavior. Preserve
prefix isolation, credential privacy, timeout/process-group handling, argument
forwarding, and exact version/action gates. Do not broaden exception suppression
to hide a failure. Do not combine a source fix with a system-wide Wine/driver
change and claim the source fix alone resolved it.

## Check a change

Run the source checks from the top of the checkout. You can run all of
these without a SOLIDWORKS installation or license.

```bash
./tests/static-check.sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
./bin/build-helpers.sh
python3 bin/build-wine-runtime.py --prepare-only  # Required for Wine patch changes
# After staging intended source changes:
python3 bin/audit-repository.py --staged
git diff --cached --check
```

For Wine or desktop changes, the [isolated runtime tests](docs/VALIDATION.md#test-wine-without-solidworks)
exercise real Wine APIs against small synthetic programs. They require a
private Wine build, Xvfb and xauth. Full Wine compilation and application
tests are separate checks. See the [Git workflow](docs/GITHUB.md) for
staging and review.

## Share a result

Use the [compatibility report](https://github.com/VV-cephei/solidworks-wine/issues/new?template=compatibility.md)
to say which stages you actually tried. Fresh installations and other
distributions are especially useful. Include the first failing operation
and a minimal way to reproduce it. Share only manually reviewed summaries
with personal information and local paths removed. For a suspected sensitive
exposure, contact the owner privately and keep the affected file out of
public reports.
