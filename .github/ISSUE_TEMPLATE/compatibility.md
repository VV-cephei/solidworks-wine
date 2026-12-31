---
name: Compatibility report or bug
about: Share a successful setup or isolate a failure at a specific step
title: ""
labels: ""
assignees: ""
---

<!-- Read docs/SECURITY.md. Never attach a serial, activation data, registry,
vendor URL, logs, screenshot with personal details, media, binaries or CAD files.
Summarize errors in your own words and remove usernames and local paths. -->

## What happened?

What were you trying to do? What worked, or where did it first fail?
Include minimal steps with sanitized commands and the expected result.

## Environment

- Toolkit revision (`git rev-parse --short HEAD`)
- Distro, release, CPU architecture, desktop and X11 or Wayland
- GPU and driver
- Wine version, clean build or existing runtime, patch set and overrides
- Winetricks version, fresh or existing prefix
- SOLIDWORKS release, service pack and language

## Results

Replace each entry with PASS, FAIL, or NOT RUN. A partial report is useful.

| Check | Result |
| --- | --- |
| Preflight and media layout | NOT RUN |
| Source tests and helper build | NOT RUN |
| Pinned Wine archive and patch application | NOT RUN |
| Wine 64-bit build and 32-bit build | NOT RUN |
| Synthetic Xvfb tests | NOT RUN |
| Prefix setup and Winetricks | NOT RUN |
| Vendor prerequisites | NOT RUN |
| Core MSI and file/feature audit | NOT RUN |
| Login Manager | NOT RUN |
| Official activation confirmed by user (no identifiers) | NOT RUN |
| Launch, fonts, new part and normal exit | NOT RUN |
| Mouse input, sketch, extrusion and save/reopen | NOT RUN |
| Drawing, assembly or export checks | NOT RUN |

For intermittent problems, include frequency and whether the issue also occurs
with a disposable model after a normal restart. Do not share private artifacts.
