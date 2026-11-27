#!/bin/sh
# Build the host tools for the Jolla Phone (aarch64) in Docker, as static musl
# binaries: they don't depend on the phone's glibc, and they use current Rust
# (the vendored emulator needs 1.88; the Sailfish SDK ships 1.75).
#
#   scripts/build-phone.sh
#
# Output, for rpm/toh-templated.spec:
#   dist/aarch64/toh-templated, toh-template-ctl   the release build
#   dist/aarch64/toh-templated-virtual             with the virtual TOH built in
#   dist/aarch64/toh-template-ctl-virtual
# Needs Docker, on any host architecture: the binaries are pure Rust, so the
# container cross-compiles and links them with rust-lld.
set -eu
cd "$(dirname "$0")/.."
image=rust:1.91-slim-bookworm
target=aarch64-unknown-linux-musl
out=target/phone/$target/release
mkdir -p target/phone dist/aarch64        # as the caller, so a root container doesn't own target/
docker run --rm \
    -v "$PWD:/src" -w /src \
    -v toh-cargo-registry:/usr/local/cargo/registry \
    -v toh-cargo-git:/usr/local/cargo/git \
    -e CARGO_TARGET_DIR=/src/target/phone \
    -e CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER=rust-lld \
    -e CARGO_PROFILE_RELEASE_STRIP=symbols \
    "$image" sh -ec "
        rustup target add $target >/dev/null
        cargo build --locked --release --target $target -p toh-templated --features virtual-toh
        mkdir -p dist/aarch64
        cp $out/toh-templated dist/aarch64/toh-templated-virtual
        cp $out/toh-template-ctl dist/aarch64/toh-template-ctl-virtual
        cargo build --locked --release --target $target -p toh-templated
        cp $out/toh-templated $out/toh-template-ctl dist/aarch64/
        chown -R $(id -u):$(id -g) target/phone dist"
ls -l dist/aarch64
