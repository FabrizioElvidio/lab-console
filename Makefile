# SPDX-License-Identifier: GPL-3.0-or-later
PYTHON ?= /usr/bin/python3
VERSION = 1.2.0
.PHONY: build check demo source clean flatpak
build:
	cd tunnel && CGO_ENABLED=0 go build -mod=vendor -buildvcs=false -trimpath -ldflags="-s -w" -o ../labconsole/lab-tunnel .
check: build
	cd tunnel && CGO_ENABLED=0 go test -mod=vendor -buildvcs=false -timeout 25s ./...
	cd tunnel && CGO_ENABLED=0 go test -mod=vendor -buildvcs=false -c -o ../tests/peer .
	trap 'rm -f tests/peer' EXIT; QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QUICK_CONTROLS_STYLE=Fusion $(PYTHON) -B -m unittest discover -s tests -v
	desktop-file-validate packaging/org.labconsole.LabConsole.desktop
demo: build
	$(PYTHON) -I -B main.py --demo
source:
	mkdir -p dist
	tar --sort=name --owner=0 --group=0 --numeric-owner --mtime='2026-12-28T00:00:00Z' --transform='s,^,lab-console-$(VERSION)/,' --exclude='__pycache__' --exclude='lab-tunnel' --exclude='tests/peer' --exclude='*.pyc' -czf dist/lab-console-$(VERSION).tar.gz Makefile org.labconsole.LabConsole.json README.md LICENSE licenses main.py labconsole docs examples packaging tests tunnel
clean:
	rm -f tests/peer labconsole/lab-tunnel


flatpak:
	mkdir -p dist
	flatpak-builder --arch=x86_64 --force-clean --state-dir=dist/builder --repo=dist/repo dist/flatpak org.labconsole.LabConsole.json
	flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo dist/repo dist/lab-console-$(VERSION)-x86_64.flatpak org.labconsole.LabConsole stable
