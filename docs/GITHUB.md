# GitHub workflow and source backups

The public upstream is [VV-cephei/solidworks-wine](https://github.com/VV-cephei/solidworks-wine).
Use [installation](INSTALL.md) for a new setup or
[everyday use and upgrades](USAGE.md) for a machine that already runs the
application. You can clone the public repository without signing in.

## What Git saves

Git tracks the maintainable toolkit, patches, tests, documentation, license
notices and unmodified Selawik fonts. A clone **cannot restore an installed
application or its licensing state**. Back up your own state and models
separately using private, recoverable storage. Read [security](SECURITY.md)
before staging or inspecting logs.

The [Actions workflow](https://github.com/VV-cephei/solidworks-wine/actions/workflows/source-checks.yml)
audits the Git index, checks source and compiles helpers on Ubuntu runners.
One job downloads the pinned public Wine source and checks the patch set.
No commercial media, activation, license secrets or compiled artifacts are
needed for CI. See [validation](VALIDATION.md) for application-level evidence.

## Contribute from a fresh source checkout

1. [Fork the repository](https://github.com/VV-cephei/solidworks-wine/fork)
   and clone your fork into a separate directory. Review the changes on a
   branch. If you have direct write access, you can branch in the upstream
   checkout. Use an account and commit identity you control. Consider GitHub's
   [email privacy options](https://docs.github.com/en/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address).
2. Follow [the contribution checklist](../CONTRIBUTING.md). For a documentation
   change, a typical sequence is

   ```bash
   git switch -c clarify-installation
   # Edit the guide, then run the relevant checks.
   ./tests/static-check.sh
   python3 -m unittest discover -s tests -p 'test_*.py' -v
   git status --short --ignored
   git add -- docs/INSTALL.md
   git diff --cached --name-status
   python3 bin/audit-repository.py --staged
   git diff --cached --check
   git diff --cached
   ```

3. Review the staged content locally. If the audit fails, unstage the
   affected file with `git restore --staged -- PATH`. Keep the private file
   local. Never force-add ignored files. If you find a secret already in
   history, stop and follow [security guidance](SECURITY.md#publishing-checklist).
4. After the audit and review pass, commit and verify the intended destination
   and visibility before publishing. Do not put authentication credentials in
   a remote URL. Use [SSH](https://docs.github.com/en/authentication/connecting-to-github-with-ssh)
   or HTTPS with a supported credential manager.

   ```bash
   git commit -m "Clarify the installation guide"
   git show --stat --oneline HEAD
   git status --short --branch
   python3 bin/audit-repository.py --staged
   git push -u origin clarify-installation
   ```

5. Open a pull request against `VV-cephei/solidworks-wine:main` with the
   problem, change, tests actually run and remaining limitations. Review CI.
   A sanitized [compatibility report](https://github.com/VV-cephei/solidworks-wine/issues/new?template=compatibility.md)
   also helps without a code change.

## Maintain a separate public mirror

Prefer a fork to retain history and attribution. If creating an independent
mirror from an audited Git checkout, create an empty repository with your
chosen visibility and add it as a separate remote. Confirm that the entire
history is safe to publish. An audit of the current index cannot sanitize
older commits. Never replace an existing remote or force-push over other work.

For a **reviewed source archive with no Git history**, initialize a repository
in its own clean directory. Include only the maintained root files,
`.github/`, `assets/`, `bin/`, `docs/`, `lib/`, `licenses/`, `native/`,
`patches/` and `tests/`. Review the staged file list, run the same audit
and inspect the diff before the first commit. A Git clone is preferable to
re-importing a ZIP because it retains history and executable modes.

When maintaining a public project, keep the exact service pack and experimental
status visible. Preserve the [MIT, LGPL and OFL notices](../LICENSE.md). Keep
CI read-only and free of license secrets. Do not execute contributor code with
privileged pull-request credentials.

## Offline source backup

After reviewing your committed history, you can save and verify an offline
bundle of the current branch. Choose a new filename for each backup.

```bash
mkdir -p dist
bundle="dist/solidworks-wine-$(git rev-parse --short HEAD).bundle"
git bundle create "$bundle" HEAD
git bundle verify "$bundle"
```

This includes history reachable from HEAD. Uncommitted edits, ignored files
and unrelated branches are outside the bundle. Treat it as private until its
history has been reviewed.
