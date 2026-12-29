# SPDX-License-Identifier: GPL-3.0-or-later
"""Real Qt event loop and mouse interaction. Designed for the offscreen platform."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Fusion")
import tempfile
import time
from pathlib import Path
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt, QObject, QPointF
from PySide6.QtTest import QTest
from PySide6.QtGui import QPdfWriter, QPainter
from PySide6.QtWidgets import QApplication
from main import window
from labconsole.session import Session
from labconsole.localtools import read_manual


class DesktopSetup:
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["lab-tests"])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.s = Session(path=self.path / "test-vault")
        self.engine = window(self.app, self.s, self.path / "display.ini")
        self.root = self.engine.rootObjects()[0]
        self.warnings = []
        self.engine.warnings.connect(
            lambda lines: self.warnings.extend(v.toString() for v in lines)
        )
        self.wait()

    def tearDown(self):
        self.s.shutdown()
        self.root.close()
        self.root = None
        self.engine = None
        self.temp.cleanup()
        self.assertEqual(self.warnings, [])

    def wait(self):
        QTest.qWait(80)
        end = time.monotonic() + 10
        while self.s.busy and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.015)
        QTest.qWait(80)
        self.assertFalse(self.s.busy)

    def pick(self, name):
        def match(x):
            if x.objectName() == name:
                return x
            for y in x.childItems():
                z = match(y)
                if z is not None:
                    return z

        m = match(self.root.contentItem())
        if m is None:
            m = self.root.findChild(QObject, name)
        self.assertIsNotNone(m, name)
        return m

    def click(self, name):
        item = self.pick(name)
        self.assertTrue(item.isVisible() and item.isEnabled(), name)
        pos = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseClick(self.root, Qt.LeftButton, Qt.NoModifier, pos)
        self.wait()

    def create(self):
        for k in ("pass", "confirm"):
            self.pick(k).setProperty("text", "new vault password")
        self.click("unlock")
        self.assertEqual(self.s.mode, "vault", self.s.error)



class Desktop(DesktopSetup, unittest.TestCase):
    def test_navigate_demo_and_lock(self):
        with patch("labconsole.transport.Network.route", side_effect=AssertionError):
            self.click("demo")
            self.assertEqual(self.s.mode, "demo")
            self.assertFalse(self.s.vault.path.exists())
            self.click("card-0")
            self.assertEqual(self.s.view, "Nodes")
            self.assertIn("orchard-01", self.s.rows()[0]["name"])
            self.pick("filter").setProperty("text", "orchard-02")
            self.wait()
            self.assertIn("10.44.0.12", self.pick("details").property("text"))
            for p in self.s.profiles:
                for v in p["demo"]:
                    self.assertTrue(
                        self.s.command("select", {"key": p["id"], "view": v})
                    )
                    self.assertTrue(self.s.rows())
                    self.assertTrue(all(not r["actions"] for r in self.s.rows()))
                    QTest.qWait(8)
            self.root.resize(880, 620)
            self.click("activity")
            self.click("lock")
            self.assertEqual(self.s.mode, "locked")
            self.assertFalse(self.s.profiles)
            self.assertFalse(self.s.cache)

    def test_add_and_reopen(self):
        self.create()
        f = self.path / "Manual.md"
        f.write_text("# Start\nStorage first\n## Stop\nDrain nodes first.")
        self.click("add")
        self.pick("catalogSearch").setProperty("text", "Manual")
        self.wait()
        self.click("pick-Manual")
        self.pick("profileName").setProperty("text", "My notes")
        self.pick("file").setProperty("path", str(f))
        self.click("save")
        self.assertEqual(len(self.s.profiles), 1, self.s.error)
        key = self.s.profiles[0]["id"]
        self.click("card-" + key)
        self.assertIn("Storage first", self.pick("details").property("text"))
        self.click("lock")
        self.pick("pass").setProperty("text", "new vault password")
        self.click("unlock")
        self.assertEqual(self.s.mode, "vault")
        self.assertEqual(self.s.state["checked"], 0)
        self.assertEqual(self.s.profiles[0]["label"], "My notes")
        self.assertNotIn("Manual.md", str(self.s.state))
        self.assertTrue(self.s.command("remove", {"key": key}))
        self.assertEqual(self.s.profiles, [])
        self.assertTrue(f.exists())

    def test_qt_pdf(self):
        f = self.path / "sample.pdf"
        writer = QPdfWriter(str(f))
        painter = QPainter(writer)
        painter.drawText(300, 300, "Storage first")
        painter.end()
        del writer
        self.assertIn("Storage", read_manual(str(f))[0]["detail"])

    def test_action_and_idle(self):
        self.create()
        script = self.path / "start.sh"
        script.write_text("echo test")
        self.assertTrue(
            self.s.command(
                "save",
                dict(
                    label="start",
                    kind="Bash runbook",
                    file=str(script),
                    args="--start",
                    writes=True,
                ),
            )
        )
        key = self.s.profiles[0]["id"]
        self.s.command("select", {"key": key})
        self.wait()
        with patch("labconsole.localtools.launch", return_value="fixture") as launch:
            self.assertTrue(
                self.s.command("plan", dict(index=0, action="Run in Konsole"))
            )
            self.wait()
            launch.assert_not_called()
            self.click("apply")
            launch.assert_called_once()
            self.assertFalse(self.s.command("apply", {}))
        self.s.touch = time.monotonic() - 910
        self.s.idle()
        self.wait()
        self.assertEqual(self.s.mode, "locked")

    def test_old_result_after_lock(self):
        import threading

        self.create()
        f = self.path / "book.md"
        f.write_text("Test")
        self.s.command("save", dict(label="lab", kind="Manual", file=str(f)))
        gate = threading.Event()
        started = threading.Event()

        def slow(*args):
            started.set()
            gate.wait(3)
            return [], "obsolete"

        with patch("labconsole.session.run_read", side_effect=slow):
            self.s.command("select", {"key": self.s.profiles[0]["id"]})
            self.assertTrue(started.wait(1))
            self.s.lock()
            gate.set()
            self.wait()
        self.assertEqual(self.s.mode, "locked")
        self.assertFalse(self.s.cache)
        self.assertFalse(self.s.events)
