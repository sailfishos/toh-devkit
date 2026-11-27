# The binaries are built before packaging, by scripts/build-phone.sh (Docker,
# static aarch64 musl binaries with current Rust): the vendored RP2350
# emulator needs Rust 1.88, and the Sailfish SDK ships 1.75. This spec only
# packages them, so it builds with the Sailfish SDK (sfdk build) or plain
# rpmbuild alike: see ../scripts/package.sh.
%global debug_package %{nil}
# Your cover's vendor and product IDs (as in toh-client/src/lib.rs), in hex:
# they name the TOH config directory, packaging/toh/<vendor>/<product>/.
%global toh_vendor 0000
%global toh_product 0001

Name:           toh-templated
Version:        0.1.0
Release:        1
Summary:        The Other Half devkit template service
License:        BSD-3-Clause
URL:            https://github.com/sailfishos/toh-designs
Source0:        %{name}-%{version}.tar.bz2

ExclusiveArch:  aarch64

Requires:       symbiosis >= 0.2.2
Requires(post): systemd
Requires(postun): systemd

%description
The Other Half devkit's template service: talks to a cover running the
template firmware on the I2C bus Symbiosis lends, and offers
its commands and events to apps on D-Bus (org.sailfishos.TohTemplate1).
Also installs the cover's TOH memory image (its JTOH descriptor), to write
into the board's EEPROM once with Symbiosis's toh_writer.

%package virtual
Summary:        Virtual TOH for The Other Half devkit template service
Requires:       %{name} = %{version}-%{release}

%description virtual
Lets the template service run a virtual TOH instead of the real cover: the
cover's Pico 2 firmware in an RP2350 emulator, with a simulated button and
LED. Develop without the kit. Installs the template firmware and the RP2350
boot ROM, makes the service start on demand from D-Bus, and lets any caller
switch it to a virtual cover: for development phones only. Remove this
package to get the release service back.

%prep
%autosetup -n %{name}-%{version}

%build
# Nothing to build: see the top of this file.

%install
install -D -m0755 dist/aarch64/toh-templated %{buildroot}%{_libexecdir}/toh/toh-templated
install -D -m0755 dist/aarch64/toh-template-ctl %{buildroot}%{_bindir}/toh-template-ctl
install -D -m0644 packaging/toh-templated.service %{buildroot}%{_prefix}/lib/systemd/system/toh-templated.service
install -D -m0644 packaging/toh/%{toh_vendor}/%{toh_product}/10-template.yaml %{buildroot}%{_datadir}/tohd-1/tohs/%{toh_vendor}/%{toh_product}/10-template.yaml
install -D -m0644 packaging/org.sailfishos.TohTemplate1.conf %{buildroot}%{_sysconfdir}/dbus-1/system.d/org.sailfishos.TohTemplate1.conf
install -D -m0644 firmware/toh-template-eeprom.bin %{buildroot}%{_datadir}/toh-templated/toh-template-eeprom.bin
install -D -m0644 firmware/toh-template-eeprom-pi.bin %{buildroot}%{_datadir}/toh-templated/toh-template-eeprom-pi.bin
# virtual
install -D -m0755 dist/aarch64/toh-templated-virtual %{buildroot}%{_libexecdir}/toh/toh-templated-virtual
install -D -m0644 packaging/toh/%{toh_vendor}/%{toh_product}/20-development.yaml %{buildroot}%{_datadir}/tohd-1/tohs/%{toh_vendor}/%{toh_product}/20-development.yaml
install -D -m0755 dist/aarch64/toh-template-ctl-virtual %{buildroot}%{_bindir}/toh-template-ctl-virtual
install -D -m0644 packaging/virtual/50-virtual.conf %{buildroot}%{_prefix}/lib/systemd/system/toh-templated.service.d/50-virtual.conf
install -D -m0644 packaging/virtual/org.sailfishos.TohTemplate1.service %{buildroot}%{_datadir}/dbus-1/system-services/org.sailfishos.TohTemplate1.service
install -D -m0644 firmware/toh-template.bin %{buildroot}%{_datadir}/toh-templated/toh-template.bin
install -D -m0644 roms/rp2350/bootrom-combined.bin %{buildroot}%{_datadir}/toh-templated/rp2350-bootrom.bin

%post
systemctl daemon-reload || :

%postun
systemctl daemon-reload || :

%post virtual
systemctl daemon-reload || :
systemctl try-restart toh-templated.service || :

%postun virtual
systemctl daemon-reload || :
systemctl try-restart toh-templated.service || :

%files
%license LICENSES/BSD-3-Clause.txt LICENSES/THIRD-PARTY.txt
%{_bindir}/toh-template-ctl
%{_libexecdir}/toh/toh-templated
%{_prefix}/lib/systemd/system/toh-templated.service
%dir %{_datadir}/tohd-1
%dir %{_datadir}/tohd-1/tohs
%dir %{_datadir}/tohd-1/tohs/%{toh_vendor}
%dir %{_datadir}/tohd-1/tohs/%{toh_vendor}/%{toh_product}
%{_datadir}/tohd-1/tohs/%{toh_vendor}/%{toh_product}/10-template.yaml
%config %{_sysconfdir}/dbus-1/system.d/org.sailfishos.TohTemplate1.conf
%dir %{_datadir}/toh-templated
%{_datadir}/toh-templated/toh-template-eeprom.bin
%{_datadir}/toh-templated/toh-template-eeprom-pi.bin

%files virtual
%license roms/rp2350/LICENSE.TXT
%{_bindir}/toh-template-ctl-virtual
%{_libexecdir}/toh/toh-templated-virtual
%{_datadir}/tohd-1/tohs/%{toh_vendor}/%{toh_product}/20-development.yaml
%dir %{_prefix}/lib/systemd/system/toh-templated.service.d
%{_prefix}/lib/systemd/system/toh-templated.service.d/50-virtual.conf
%{_datadir}/dbus-1/system-services/org.sailfishos.TohTemplate1.service
%{_datadir}/toh-templated/toh-template.bin
%{_datadir}/toh-templated/rp2350-bootrom.bin
