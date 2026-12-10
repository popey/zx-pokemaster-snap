# ZX Pokemaster snap

[![Build and smoke test snap](https://github.com/popey/zx-pokemaster-snap/actions/workflows/build.yml/badge.svg)](https://github.com/popey/zx-pokemaster-snap/actions)

ZX Pokemaster is a ZX Spectrum collection sorting and `.POK` companion tool.

This repository contains the snap packaging for [ZX-Pokemaster](https://github.com/ladyeklipse/ZX-Pokemaster).

This snap is a community-maintained unofficial build maintained by Alan Pope using the configuration in this repository.

The packaging in this repository is MIT-licensed. The snap metadata declares GPL-3.0 because that reflects the upstream application's license.

## Collection regression checks

The packaging applies a small patch to the pinned upstream sorter: failed copies
preserve original inputs, duplicate-file cleanup uses each duplicate's own sidecar
path, and POK-subfolder export initializes its bookkeeping before appending.

`python3 scripts/collection-test.py --results PATH` runs inside the installed snap's
shell. It checks the reviewed application hashes, creates a temporary database
using only the packaged schema, and seeds two original test records plus generated
file bytes. It verifies sorting/renaming, deduplication, exact POK output in both
placements, copy-mode preservation, successful deletion and preservation of every
input when the destination cannot be written. It never uses a user's collection
or catalogue records. Results and generated outputs are retained under `PATH`.
For native development, pass `--native --source PATH_TO_PATCHED_UPSTREAM`.

CI builds and reviews the snap, installs it strictly, runs those collection checks,
and requires a rendered main window, survival, clean closing and reopening under
X11 with the real user D-Bus session. Desktop screenshots and logs accompany the
collection evidence. This replaces the previous best-effort launch step, which
ignored launch failures. The collection regression exercises the installed sorting
engine; it does not automate every GUI dialog or validate Spectrum emulation.
