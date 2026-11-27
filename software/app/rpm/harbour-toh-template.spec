Name:       harbour-toh-template
Version:    0.1.0
Release:    1
Summary:    The Other Half devkit template app
License:    BSD-3-Clause
BuildArch:  noarch
Source0:    %{name}-%{version}.tar.bz2
Requires:   libsailfishapp-launcher
Requires:   sailfishsilica-qt5
Requires:   nemo-qml-plugin-dbus-qt5
Requires:   toh-templated

%description
Shows an Other Half devkit board running the template firmware: its inputs,
its LED and its events, through the template TOH service. With a development
build of the service it can switch to a virtual cover.

%prep
%autosetup -n %{name}-%{version}

%build

%install
mkdir -p %{buildroot}%{_datadir}/%{name}
cp -r qml %{buildroot}%{_datadir}/%{name}/
install -D -m0644 %{name}.desktop %{buildroot}%{_datadir}/applications/%{name}.desktop
install -D -m0644 permissions/TohTemplate.permission %{buildroot}%{_sysconfdir}/sailjail/permissions/TohTemplate.permission

%files
%license LICENSES/BSD-3-Clause.txt LICENSES/THIRD-PARTY.txt
%{_datadir}/%{name}
%{_datadir}/applications/%{name}.desktop
%{_sysconfdir}/sailjail/permissions/TohTemplate.permission
