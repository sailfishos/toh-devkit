#!/bin/sh
# Build everything the phone needs and package it as RPMs in dist/rpm/:
#   toh-templated          the template service (release build)
#   toh-templated-virtual  the virtual TOH for it (development phones)
#   harbour-toh-template   the template app
#
#   scripts/package.sh
#
# Needs: rustup (the firmware's toolchain file adds the RP2350 target itself),
# Docker (the phone binaries, scripts/build-phone.sh) and the Sailfish SDK
# (sfdk, for the RPMs). Without sfdk the RPMs are built with rpmbuild in Docker
# instead (any host architecture: the binaries are prebuilt and already stripped):
# same spec files, for CI or a machine without the SDK.
#
# SFDK_TARGET picks the SDK build target (default: the newest aarch64 one).
set -eu
cd "$(dirname "$0")/.."
sw=$PWD
version=$(sed -n 's/^Version: *//p' host/rpm/toh-templated.spec)
app_version=$(sed -n 's/^Version: *//p' app/rpm/harbour-toh-template.spec)

echo "== firmware"
firmware/scripts/build.sh
mkdir -p host/firmware
cp firmware/dist/toh-template.bin host/firmware/

echo "== TOH memory image (the cover's JTOH descriptor, for toh_writer)"
(cd host && cargo run --locked --release -q -p toh-templated --bin toh-template-ctl -- eeprom-image firmware/toh-template-eeprom.bin)
(cd host && cargo run --locked --release -q -p toh-templated --bin toh-template-ctl -- eeprom-image firmware/toh-template-eeprom-pi.bin power-input)
for d in host app; do rm -rf $d/LICENSES; cp -R ../LICENSES $d/; done

echo "== phone binaries"
docker info >/dev/null 2>&1 || { echo "package.sh needs Docker running (it builds the phone's binaries in a container): start Docker and try again"; exit 1; }
host/scripts/build-phone.sh

out=$sw/dist/rpm
rm -rf "$out"
mkdir -p "$out"

if command -v sfdk >/dev/null 2>&1; then
    echo "== RPMs with the Sailfish SDK"
    target=${SFDK_TARGET:-$(sfdk engine exec sdk-assistant list 2>/dev/null \
        | grep -o 'SailfishOS-[0-9.]*-aarch64' | sort -V | tail -1)}
    [ -n "$target" ] || { echo "no aarch64 build target in the Sailfish SDK (set SFDK_TARGET)"; exit 1; }
    echo "   target $target"
    (cd host && sfdk -c target="$target" -c output-dir="$out" build)
    (cd app && sfdk -c target="$target" -c output-dir="$out" build)
else
    echo "== RPMs with rpmbuild in Docker (no sfdk found)"
    export COPYFILE_DISABLE=1   # macOS tar: no AppleDouble / xattr entries (rpmbuild's tar warns about them)
    stage=$(mktemp -d)
    trap 'rm -rf "$stage"' EXIT
    # Source tarballs as the specs expect them: <name>-<version>/...
    mkdir -p "$stage/SOURCES"
    # (a copy under the name the specs expect: portable between GNU and BSD tar)
    mkdir -p "$stage/src/toh-templated-$version" "$stage/src/harbour-toh-template-$app_version"
    (cd host && tar -cf - --exclude ./target --exclude ./vendor .) | tar -C "$stage/src/toh-templated-$version" -xf -
    (cd app && tar -cf - .) | tar -C "$stage/src/harbour-toh-template-$app_version" -xf -
    tar -C "$stage/src" -cjf "$stage/SOURCES/toh-templated-$version.tar.bz2" "toh-templated-$version"
    tar -C "$stage/src" -cjf "$stage/SOURCES/harbour-toh-template-$app_version.tar.bz2" "harbour-toh-template-$app_version"
    cp host/rpm/toh-templated.spec app/rpm/harbour-toh-template.spec "$stage/SOURCES/"
    docker run --rm -e OWNER="$(id -u):$(id -g)" -v "$stage:/rpm" fedora:41 sh -ec '
        dnf -q -y install rpm-build bzip2 >/tmp/dnf.log 2>&1 || { cat /tmp/dnf.log; exit 1; }
        for spec in /rpm/SOURCES/*.spec; do
            # rpmbuild traces every step on stderr: keep it in a log, show it only on failure
            rpmbuild -bb --define "_topdir /rpm" --define "__strip /bin/true" --target aarch64 "$spec" \
                >/rpm/rpmbuild.log 2>&1 || { cat /rpm/rpmbuild.log; exit 1; }
        done
        chown -R "$OWNER" /rpm'
    find "$stage/RPMS" -name '*.rpm' -exec cp {} "$out/" \;
fi
echo "== done: the phone packages are in software/dist/rpm/"
ls -1 "$out" | sed 's/^/   /'
