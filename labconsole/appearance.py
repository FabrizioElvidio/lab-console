# SPDX-License-Identifier: GPL-3.0-or-later
"""One palette for the shell, delegates, popups and embedded form controls."""
import os
from pathlib import Path
from PySide6.QtCore import Qt, QObject, Signal, Slot, Property, QSettings, SLOT
from PySide6.QtGui import QGuiApplication, QPalette

MODES = ("System", "Light", "Dark", "Black")
KEYS = "bg rail panel inset hover line subtle ink muted soft accent onAccent active green amber red".split()
SCHEMES = {
    "Light": "f8f9fc eff2f7 ffffff f3f5f9 e9edf4 d8dee8 e7ebf1 1c293c 526177 61728b 006d63 ffffff d7eee9 07724c 985007 b12d47",
    "Dark":  "14181f 10141a 1c222c 222936 283141 354050 2a3340 f2f5fb b4c0d2 98a9c1 63debf 092921 183d38 6ce0ae ffc278 ff8da1",
    "Black": "000000 060606 0e0e0f 171719 202023 343436 262629 f7f7f8 c0c1c7 a1a3ae 65e4c3 08271f 10342c 71e5b3 ffc57b ff95a7",
}
PORTAL = "org.freedesktop.portal.Desktop"
OBJECT = "/org/freedesktop/portal/desktop"
INTERFACE = "org.freedesktop.portal.Settings"
APPEARANCE = "org.freedesktop.appearance"


def resolve(mode, portal, qt, fallback):
    if mode in MODES[1:]:
        return mode
    if portal in (1, 2):
        return "Dark" if portal == 1 else "Light"
    if qt in (Qt.ColorScheme.Dark, Qt.ColorScheme.Light):
        return "Dark" if qt == Qt.ColorScheme.Dark else "Light"
    return "Dark" if fallback else "Light"


class Appearance(QObject):
    changed = Signal()

    def __init__(self, parent=None, path=None):
        super().__init__(parent)
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        self.pref = QSettings(str(path or config / "lab-console" / "display.ini"), QSettings.IniFormat)
        value = self.pref.value("theme", "System")
        self.mode = value if value in MODES else "System"
        self.grid = self.pref.value("layout") == "grid"
        self.system_black = self.pref.value("systemDark") == "black"
        self.portal = 0
        self.name = None
        self.app = QGuiApplication.instance()
        self.app.styleHints().colorSchemeChanged.connect(self.update)
        self.app.paletteChanged.connect(self.update)
        self.watch_portal()
        self.update()

    def watch_portal(self):
        try:
            from PySide6.QtDBus import QDBus, QDBusMessage, QDBusConnection
            self.bus = QDBusConnection.sessionBus()
            if not self.bus.isConnected():
                return
            self.bus.connect(PORTAL, OBJECT, INTERFACE, "SettingChanged", self,
                             SLOT("portalChanged(QString,QString,QDBusVariant)"))
            for method in ("ReadOne", "Read"):
                msg = QDBusMessage.createMethodCall(PORTAL, OBJECT, INTERFACE, method)
                msg.setArguments([APPEARANCE, "color-scheme"])
                answer = self.bus.call(msg, QDBus.CallMode.Block, 300)
                if answer.type() == QDBusMessage.MessageType.ReplyMessage and answer.arguments():
                    self.portalChanged(APPEARANCE, "color-scheme", answer.arguments()[0])
                    break
        except (ImportError, RuntimeError, TypeError, AttributeError):
            # A minimal Qt installation can still supply platform style hints.
            return

    @Slot(str, str, "QDBusVariant")
    def portalChanged(self, namespace, key, value):
        if namespace != APPEARANCE or key != "color-scheme":
            return
        while callable(getattr(value, "variant", None)):
            value = value.variant()
        self.portal = value if value in (1, 2) else 0
        self.update()

    @Slot()
    def update(self):
        name = resolve(self.mode, self.portal, self.app.styleHints().colorScheme(),
                       self.app.palette().color(QPalette.Window).lightnessF() < .5)
        if self.mode == "System" and self.system_black and name == "Dark":
            name = "Black"
        if name != self.name:
            self.name = name
            self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def colors(self):
        bright = self.name == "Light"
        colors = {k: "#" + v for k, v in zip(KEYS, SCHEMES[self.name].split(), strict=True)}
        colors["tints"] = ["#" + v for v in (
            "3462c4 8048b6 b35b14 09775f 12728d c33f67 576682" if bright else
            "87abff c49af8 ffac62 63debf 60ceed ff91ac b3bdcf"
        ).split()]
        return dict(colors, mode=self.mode, effective=self.name, grid=self.grid, systemBlack=self.system_black, light=bright)

    @Slot(str)
    def choose(self, value):
        if value in MODES:
            self.mode = value
            self.pref.setValue("theme", value)
            self.pref.sync()
            self.update()
            self.changed.emit()

    @Slot(bool)
    def systemBlack(self, black):
        self.system_black = black
        self.pref.setValue("systemDark", "black" if black else "dark")
        self.pref.sync()
        self.update()
        self.changed.emit()

    @Slot(bool)
    def layout(self, grid):
        self.grid = grid
        self.pref.setValue("layout", "grid" if grid else "list")
        self.pref.sync()
        self.changed.emit()
