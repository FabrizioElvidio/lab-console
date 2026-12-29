# SPDX-License-Identifier: GPL-3.0-or-later
%global debug_package %{nil}
Name:           lab-console
Version:        1.2.0
Release:        1%{?dist}
Summary:        Native KDE infrastructure and GitOps workspace
License:        GPL-3.0-or-later AND MIT AND BSD-3-Clause AND Apache-2.0
Source0:        %{name}-%{version}.tar.gz
ExclusiveArch:  x86_64 aarch64
AutoReqProv:    no
BuildRequires:  golang >= 1.26
BuildRequires:  make
BuildRequires:  python3
BuildRequires:  desktop-file-utils
Requires:       /usr/bin/python3
Requires:       python3-pyside6 >= 6.8
Requires:       python3-cryptography
Requires:       python3-pyyaml
Requires:       python3-paramiko
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       kf6-kirigami
Requires:       kf6-qqc2-desktop-style
Requires:       breeze-icon-theme
Requires:       libseccomp
Requires:       ca-certificates
Requires:       git-core
Requires:       openssh-clients
Requires:       bash
Requires:       konsole
Recommends:     NetworkManager

%description
A Kirigami client for Kubernetes, GitOps, Proxmox VE, SSH, local manuals,
signed Git workflows and additional self-hosted services. Includes an
unprivileged WireGuard client and a separate private workspace.

%prep
%setup -q

%build
export GOTOOLCHAIN=local
export GOPROXY=off
export GOCACHE=$PWD/.gocache
make build

%check
desktop-file-validate packaging/org.labconsole.LabConsole.desktop
/usr/bin/python3 -m compileall -q labconsole main.py

%install
p=%{buildroot}%{_libexecdir}/%{name}
install -d "$p/labconsole/qml"
install -m 0644 main.py "$p/"
install -m 0644 labconsole/*.py "$p/labconsole/"
install -m 0644 labconsole/qml/*.qml labconsole/qml/*.svg "$p/labconsole/qml/"
install -m 0755 labconsole/lab-tunnel "$p/labconsole/"
install -Dm 0755 packaging/lab-console %{buildroot}%{_bindir}/lab-console
install -Dm 0644 packaging/org.labconsole.LabConsole.desktop %{buildroot}%{_datadir}/applications/org.labconsole.LabConsole.desktop
install -Dm 0644 packaging/org.labconsole.LabConsole.metainfo.xml %{buildroot}%{_datadir}/metainfo/org.labconsole.LabConsole.metainfo.xml
install -Dm 0644 labconsole/qml/lab-console.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/org.labconsole.LabConsole.svg
install -d %{buildroot}%{_datadir}/doc/%{name}
cp -r README.md docs examples %{buildroot}%{_datadir}/doc/%{name}/
install -d %{buildroot}%{_datadir}/licenses/%{name}
cp -r LICENSE licenses %{buildroot}%{_datadir}/licenses/%{name}/

%files
%{_bindir}/lab-console
%{_libexecdir}/lab-console
%{_datadir}/applications/org.labconsole.LabConsole.desktop
%{_datadir}/metainfo/org.labconsole.LabConsole.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/org.labconsole.LabConsole.svg
%doc %{_datadir}/doc/%{name}
%license %{_datadir}/licenses/%{name}

%changelog
* Mon Dec 28 2026 Lab Console maintainers <maintainers@example.invalid> - 1.2.0-1
- Add four themes, plugin settings and redesigned service browser
* Sun Dec 27 2026 Lab Console maintainers <maintainers@example.invalid> - 1.0.0-1
- First local release
