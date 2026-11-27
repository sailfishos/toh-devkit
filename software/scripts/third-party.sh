#!/bin/sh
# Regenerate ../LICENSES/THIRD-PARTY.txt: the licences of everything the
# phone binaries, the firmware and the virtual TOH ship with. Run it after
# changing dependencies. Needs cargo-about (cargo install cargo-about --features cli).
set -eu
cd "$(dirname "$0")/.."
out=../LICENSES/THIRD-PARTY.txt
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
{
    echo "*** THIRD-PARTY LICENSES ***"
    echo
    echo "The Other Half devkit is BSD-3-Clause (LICENSES/BSD-3-Clause.txt). It ships with"
    echo "the third-party parts below."
    echo
    echo "------------------------------------------------------------------------"
    echo "Binary: the RP2350 boot ROM, for the virtual TOH (software/host/roms/rp2350)"
    echo "License: BSD 3-Clause \"New\" or \"Revised\" License"
    echo "SPDX-License-Identifier: BSD-3-Clause"
    echo
    sed '1,3d' host/roms/rp2350/LICENSE.TXT
    echo
    echo "========================================================================"
    echo "The service, the tools and the virtual TOH (software/host)"
    echo "========================================================================"
    (cd host && cargo about generate --fail third-party.hbs 2>/dev/null) | sed '1,2d'
    echo
    echo "========================================================================"
    echo "The firmware (software/firmware)"
    echo "========================================================================"
    (cd firmware && cargo about generate --fail third-party.hbs 2>/dev/null) | sed '1,2d'
} > "$tmp"
mv "$tmp" "$out"
trap - EXIT
grep -c '^Crate:' "$out" | sed 's/$/ licence sections for crates/'
