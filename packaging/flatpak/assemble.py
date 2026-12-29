#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a relocatable Flatpak payload entirely from verified local inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ID = "org.labconsole.LabConsole"
BINDINGS = {m + ".abi3.so" for m in (
    "QtCore QtGui QtNetwork QtOpenGL QtDBus QtWidgets QtQml QtQuick QtQuickControls2 QtTest QtSvg"
).split()}
LAUNCH = """#!/usr/bin/python3 -I
from pathlib import Path
import os, sys
os.environ["PYSIDE_DISABLE_INTERNAL_QT_CONF"]="1"
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]/"lib"/"lab-console"
sys.path[:0]=[str(root),str(root/"packages")]
from main import main
sys.exit(main())
"""


def copy(src, dest, mode=0o644):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dest)
    dest.chmod(mode)


def wheels(folder, target):
    entries = json.loads(Path(__file__).with_name("wheels.json").read_text())
    for item in entries:
        archive = folder / item["dest-filename"]
        with archive.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != item["sha256"]:
                raise ValueError(f"Unexpected digest for {archive.name}")
        with ZipFile(archive) as z:
            for info in z.infolist():
                p = Path(info.filename)
                if p.is_absolute() or ".." in p.parts or stat.S_ISLNK(info.external_attr >> 16):
                    raise ValueError("Invalid archive entry")
                if info.is_dir() or p.parts[0].endswith(".data") or p.name == "RECORD":
                    continue
                # Use Qt, platform plugins and QML from the KDE runtime only.
                if p.parts[0] == "PySide6" and not (
                    len(p.parts) == 2 and (
                        p.name in BINDINGS or p.name.startswith("libpyside6") or
                        p.name in ("__init__.py", "_config.py", "_git_pyside_version.py")
                    )
                ):
                    continue
                destination = target / p
                destination.parent.mkdir(exist_ok=True, parents=True)
                with z.open(info) as src, destination.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
    if any(not (target/"PySide6"/m).is_file() for m in BINDINGS):
        raise ValueError("Incomplete PySide installation")


def assemble(prefix, folder, git):
    lib = prefix/"lib/lab-console"
    app = lib/"labconsole"
    share = prefix/"share"
    wheels(folder, lib/"packages")
    copy(ROOT/"main.py", lib/"main.py")
    for f in (ROOT/"labconsole").glob("*.py"):
        if f.name != "runner.py":
            copy(f, app/f.name)
    (app/"flatpak.marker").touch()
    shutil.copytree(ROOT/"labconsole/qml", app/"qml")
    copy(ROOT/"labconsole/lab-tunnel", app/"lab-tunnel", 0o755)
    copy(git, prefix/"bin/git", 0o755)
    launcher = prefix/"bin/lab-console"
    launcher.write_text(LAUNCH)
    launcher.chmod(0o755)
    for folder, suffix in (("applications", ".desktop"),("metainfo", ".metainfo.xml")):
        copy(ROOT/"packaging"/(ID+suffix), share/folder/(ID+suffix))
    copy(app/"qml/lab-console.svg", share/"icons/hicolor/scalable/apps"/(ID+".svg"))
    docs = share/"doc"/ID
    for name in ("README.md", "LICENSE"):
        copy(ROOT/name, docs/name)
    for name in ("docs", "examples", "licenses"):
        shutil.copytree(ROOT/name, docs/name, ignore=shutil.ignore_patterns("__pycache__"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for opt in ("--prefix","--wheels","--git"):
        parser.add_argument(opt, type=Path, required=True)
    args = parser.parse_args()
    assemble(args.prefix, args.wheels, args.git)
