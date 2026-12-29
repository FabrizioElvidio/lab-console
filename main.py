#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Linux desktop entry point."""
import argparse
import os
from pathlib import Path
import resource
import sys
from PySide6.QtCore import QUrl
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQml import QQmlApplicationEngine

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from labconsole.session import Session
from labconsole.glyphs import Glyphs
from labconsole.appearance import Appearance
from labconsole import __version__


def window(app, session, display_path=None):
    app.setApplicationName("Lab Console")
    app.setDesktopFileName("org.labconsole.LabConsole")
    app.setApplicationVersion(__version__)
    qml = ROOT / "labconsole" / "qml"
    if not QIcon.themeName() or QIcon.themeName() == "hicolor":
        QIcon.setThemeSearchPaths(
            list(dict.fromkeys(QIcon.themeSearchPaths() + ["/usr/share/icons"]))
        )
        QIcon.setThemeName("breeze")
    app.setWindowIcon(QIcon(str(qml / "lab-console.svg")))
    engine = QQmlApplicationEngine()
    engine.appearance = Appearance(engine, path=display_path)
    engine.addImageProvider("glyph", Glyphs())
    engine.rootContext().setContextProperty("appearance", engine.appearance)
    engine.rootContext().setContextProperty("bridge", session)
    engine.load(QUrl.fromLocalFile(str(qml / "Main.qml")))
    if not engine.rootObjects() or not isinstance(
        engine.rootObjects()[0], QQuickWindow
    ):
        raise RuntimeError("Cannot load Kirigami 6 UI. Check the distro Qt modules.")
    engine.rootObjects()[0].installEventFilter(session)
    return engine


def main():
    parser = argparse.ArgumentParser(
        description="Lab Console · native KDE infrastructure workspace"
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="start in the isolated offline example workspace",
    )
    parser.add_argument(
        "--private",
        action="store_true",
        help="separate WireGuard-only workspace with host TCP socket restrictions",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--self-test", action="store_true", help="check the installed UI and offline service views")
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)
    if options.private:
        from labconsole.isolation import restrict_sockets

        try:
            restrict_sockets()
        except Exception:
            raise SystemExit(
                "Private mode requires Linux and libseccomp with thread synchronization. Vault remains locked."
            )
    app = QApplication([sys.argv[0]])
    session = Session(private=options.private)
    if options.demo or options.self_test:
        session.command("demo", {})
    engine = window(app, session)
    if options.self_test:
        for p in session.profiles:
            for view in p["demo"]:
                if not session.command("select", {"key": p["id"], "view": view}) or not session.rows():
                    raise RuntimeError("Demo view did not load.")
                app.processEvents()
        session.command("select", {"key": "plugins"})
        app.processEvents()
        print("PASS Lab Console", __version__, "offline views and plugin screen")
        status = 0
    else:
        status = app.exec()
    session.shutdown()
    del engine
    return status


if __name__ == "__main__":
    sys.exit(main())
