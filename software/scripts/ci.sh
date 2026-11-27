#!/bin/sh
# What CI runs (and what to run before a release): build the firmware, test the host
# crates, run the virtual-TOH demo against the fresh firmware, and package the RPMs.
#   scripts/ci.sh
# Needs rustup and Docker (and the Sailfish SDK, if installed, for the RPMs).
set -eu
cd "$(dirname "$0")/.."
echo "== formatting"
(cd host && cargo fmt -p toh-client -p toh-templated -p toh-virtual --check)   # not the vendored crates
(cd firmware && cargo fmt --check)
echo "== firmware"
firmware/scripts/build.sh
echo "== host tests"
(cd host && cargo test --locked --workspace)
echo "== virtual TOH demo"
(cd host && cargo run --locked --release -p toh-templated --features virtual-toh --bin toh-template-ctl -- \
    --virtual ../firmware/dist/toh-template.bin demo)
echo "== packages"
scripts/package.sh
