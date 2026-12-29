# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression tests for the service browser and access gates, with disposable vaults."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess as sp
import paramiko
from PySide6.QtCore import QMetaObject, Q_ARG, Qt
from PySide6.QtDBus import QDBusVariant
from PySide6.QtTest import QTest
import test_ui
from labconsole import directory, platforms, providers as pr, servers, localtools
from labconsole.appearance import APPEARANCE, Appearance, resolve
from labconsole.glyphs import PATHS
from labconsole.security import Problem, Vault


class Architecture(unittest.TestCase):
    def test_metadata_coverage(self):
        self.assertEqual(len(pr.KINDS), 47)
        self.assertEqual(set(directory.INDEX), set(pr.KINDS))
        for kind in pr.KINDS:
            entry = directory.describe(kind)
            self.assertIn(entry["icon"], PATHS)
            self.assertTrue(entry["description"])
            self.assertIn(kind.lower(), entry["keywords"])
        for word in ("k8s", "k3s", "gitops", "flux"):
            self.assertIn(word, directory.describe(pr.KUBE)["keywords"])

    def test_theme_fallbacks(self):
        qt = Qt.ColorScheme
        self.assertEqual(resolve("Black", 2, qt.Light, False), "Black")
        self.assertEqual(resolve("System", 1, qt.Light, False), "Dark")
        self.assertEqual(resolve("System", 2, qt.Dark, True), "Light")
        self.assertEqual(resolve("System", 0, qt.Dark, False), "Dark")
        self.assertEqual(resolve("System", 0, qt.Unknown, True), "Dark")
        self.assertEqual(resolve("System", 0, qt.Unknown, False), "Light")

    def test_legacy_and_policy_vault(self):
        with tempfile.TemporaryDirectory() as d:
            vault = Vault(Path(d)/"vault")
            password = "temporary passphrase"
            vault.open(password, create=True)
            data = [dict(kind="Manual", label="Example", id="a")]
            vault.save(data)
            vault.close()
            self.assertEqual(data, vault.open(password))
            self.assertFalse(vault.disabled)
            vault.save(data, {"SSH server"})
            vault.close()
            self.assertNotIn(b"SSH server", vault.path.read_bytes())
            self.assertEqual(data, vault.open(password))
            self.assertEqual(vault.disabled, {"SSH server"})
            vault.close()

    def test_package_boundary(self):
        with patch.object(platforms,"FLATPAK",True):
            self.assertFalse(pr.available(localtools.VPN))
            for kind in (localtools.SCRIPT,localtools.GIT,pr.SSH):
                self.assertFalse(pr.form(kind)["writes"])
            with self.assertRaises(Problem):
                pr.enforce_platform({"kind":pr.SSH})
            with self.assertRaises(Problem):
                localtools.launch(["/bin/false"])

    def test_nonstandard_ssh_pin(self):
        with tempfile.TemporaryDirectory() as d:
            pin = Path(d)/"known_hosts"
            k = paramiko.RSAKey.generate(2048)
            pin.write_text("[lab.test]:2222 "+k.get_name()+" "+k.get_base64()+"\n")
            self.assertEqual(servers.trusted_key("lab.test",2222,pin)[k.get_name()],k)
            with self.assertRaises(Problem):
                servers.trusted_key("lab.test",22,pin)

    def test_git_inspection(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                sp.run(["git","-C",d,*args],check=True,capture_output=True)
            git("init","-b","main")
            (Path(d)/"README").write_text("hello")
            git("add","README")
            git("-c","user.name=Demo","-c","user.email=demo@example.invalid","commit","-m","Fixture")
            p = dict(path=d,kind=localtools.GIT, writes=False)
            for view in pr.views(p):
                rows=localtools.git_rows(p,view)
                self.assertTrue(rows)
                self.assertTrue(all(not r["actions"] for r in rows))


class Browser(test_ui.DesktopSetup, unittest.TestCase):

    def test_desktop_change_while_open(self):
        a = self.engine.appearance
        def emit(scheme):
            self.assertTrue(QMetaObject.invokeMethod(
                a,"portalChanged",Qt.DirectConnection,Q_ARG(str,APPEARANCE),
                Q_ARG(str,"color-scheme"),Q_ARG(QDBusVariant,QDBusVariant(scheme))))
            QTest.qWait(35)
        self.click("theme-System")
        emit(2)
        self.assertEqual(a.name, "Light")
        light = self.root.grabWindow().pixelColor(8,8)
        emit(1)
        self.assertEqual(a.name, "Dark")
        self.assertNotEqual(self.root.grabWindow().pixelColor(8,8),light)
        self.click("systemBlack")
        self.assertEqual(a.name, "Black")
        emit(2)
        self.assertEqual(a.name, "Light")
        self.click("theme-Black")
        emit(2)
        self.assertEqual(a.name, "Black")
        self.assertEqual(self.root.grabWindow().pixelColor(8,8).name(),"#000000")
        self.click("demo")
        self.click("grid")
        again = Appearance(self.engine,self.path/"display.ini")
        self.assertEqual(again.colors["effective"],"Black")
        self.assertTrue(again.grid)
        self.assertTrue(again.system_black)
        self.click("theme-System")
        self.assertEqual(a.name,"Light")

    def test_switch_and_filter(self):
        self.click("demo")
        self.click("plugins")
        self.pick("catalogSearch").setProperty("text","k3s")
        self.wait()
        self.click("toggle-"+pr.KUBE)
        self.assertIn(pr.KUBE,self.s.disabled)
        self.assertFalse(any(k[0]=="0" for k in self.s.cache))
        self.assertEqual(self.s.page, "plugins")
        self.assertFalse(self.s.command("select",{"key":"0"}))
        self.assertTrue(self.s.command("select",{"key":"overview"}))
        self.wait()
        self.click("show-Disabled")
        self.click("card-0")
        self.assertEqual(self.s.page,"plugins")
        self.click("toggle-"+pr.KUBE)
        self.assertNotIn(pr.KUBE,self.s.disabled)
        self.assertNotIn("0",self.s.last)
        self.click("overview")
        self.click("group-Production")
        self.click("show-Needs review")
        self.click("card-3")
        self.assertEqual(self.s.selected,"3")
        self.click("back")
        self.assertEqual(self.root.property("filter"),"Needs review")
        self.click("overview")
        self.click("grid")
        self.click("more-0")
        self.click("power-0")
        self.assertFalse(self.s.state["cards"][0]["active"])
        self.assertTrue(self.s.state["cards"][1]["active"])
        self.click("star-0")
        self.assertFalse(self.s.state["cards"][0]["starred"])
        self.click("lock")
        self.assertFalse(self.s.disabled)

    def test_no_disabled_requests_or_stale_reviews(self):
        self.create()
        f=self.path/"book.md"
        f.write_text("# Title\nBody")
        for label in ("First","Second"):
            self.assertTrue(self.s.command("save",dict(label=label,kind="Manual",file=str(f))))
        first,second=[p["id"] for p in self.s.profiles]
        self.assertTrue(self.s.command("power",dict(key=first,enabled=False)))
        with patch("labconsole.session.run_read",return_value=([],"")) as read:
            self.s.command("refresh",{})
            self.wait()
            self.assertEqual([c.args[0]["id"] for c in read.call_args_list],[second])
            self.assertTrue(self.s.command("select",dict(key=second)))
            self.s.proposal=("stale",)
            self.assertTrue(self.s.command("plugin",dict(kind="Manual",enabled=False)))
            self.assertIsNone(self.s.proposal)
            self.assertFalse(self.s.command("apply",{}))
            self.assertFalse(self.s.command("select",dict(key=second)))
            self.assertFalse(self.s.command("save",dict(label="Third",kind="Manual",file=str(f))))
            self.s.command("refresh",{})
            self.wait()
            self.assertEqual(read.call_count,1)
        self.assertFalse(self.s.cache)
        self.click("lock")
        self.pick("pass").setProperty("text","new vault password")
        self.click("unlock")
        self.assertEqual(self.s.disabled,{"Manual"})
        self.assertEqual(len(self.s.profiles),2)
        self.assertTrue(self.s.command("plugin",dict(kind="Manual",enabled=True)))
        self.assertEqual([v["active"] for v in self.s.state["cards"]],[False,True])
        self.assertFalse(self.s.cache)
        self.s.busy.add("simulated")
        self.assertFalse(self.s.command("plugin",dict(kind="Manual",enabled=False)))
        self.s.busy.clear()
        self.assertFalse(self.s.disabled)

    def test_refresh_respects_visible_scope(self):
        self.create()
        f = self.path / "book.md"
        f.write_text("# Title")
        for label, group in (("Main", "Lab"), ("Other", "Lab"), ("Third", "Office")):
            self.assertTrue(self.s.command("save", dict(label=label, group=group, kind="Manual", file=str(f))))
        self.wait()
        self.click("group-Lab")
        with patch("labconsole.session.run_read",return_value=([],"")) as read:
            self.click("refreshServices")
            self.assertCountEqual([c.args[0]["label"] for c in read.call_args_list], ["Main","Other"])
            read.reset_mock()
            self.pick("serviceSearch").setProperty("text","Main")
            self.wait()
            QTest.keyClick(self.root, Qt.Key_F5)
            self.wait()
            self.assertEqual([c.args[0]["label"] for c in read.call_args_list], ["Main"])
            read.reset_mock()
            self.click("show-Disabled")
            self.assertFalse(self.pick("refreshServices").isEnabled())
            QTest.keyClick(self.root, Qt.Key_F5)
            self.wait()
            self.assertFalse(read.called)

    def test_edit_delete_and_group(self):
        self.create()
        f=self.path/"doc.md"
        f.write_text("# Example")
        self.click("plugins")
        self.click("from-Manual")
        self.pick("profileName").setProperty("text","Docs")
        self.pick("serviceGroup").setProperty("text","Shelf")
        self.pick("file").setProperty("path",str(f))
        self.click("save")
        uid=self.s.profiles[0]["id"]
        self.click("group-Shelf")
        self.click("star-"+uid)
        self.click("more-"+uid)
        self.click("edit-"+uid)
        self.pick("profileName").setProperty("text","Manual")
        self.click("save")
        self.assertEqual((self.s.profiles[0]["id"],self.s.profiles[0]["label"]),(uid,"Manual"))
        self.assertTrue(self.s.profiles[0]["starred"])
        self.click("more-"+uid)
        self.click("remove-"+uid)
        self.click("confirmRemove")
        self.assertEqual(self.s.profiles,[])
        self.assertTrue(f.exists())

    def test_all_catalog_forms(self):
        self.click("demo")
        self.root.resize(860,610)
        self.wait()
        for p in self.s.plugins:
            self.root.add(p,"")
            QTest.qWait(12)
            self.assertFalse(self.pick("save").isEnabled())
            self.assertFalse(self.pick("profileName").isEnabled())
            self.root.cancelForm()
            QTest.qWait(8)
        self.assertFalse(self.s.vault.path.exists())

    def test_failed_write_preserves_settings(self):
        self.create()
        with patch.object(self.s.vault,"save",side_effect=OSError("test failure")):
            self.assertFalse(self.s.command("plugin",dict(kind=pr.KUBE,enabled=False)))
            self.assertNotIn(pr.KUBE,self.s.disabled)
        self.click("lock")
        self.assertFalse(self.s.error)

    def test_scrolled_catalog_toggle(self):
        self.click("demo")
        self.click("plugins")
        table=self.pick("directory")
        table.setProperty("contentY", 1176.0)
        self.wait()
        kind=self.s.plugins[15]["kind"]
        self.click("toggle-"+kind)
        self.assertIn(kind,self.s.disabled)
        self.assertAlmostEqual(table.property("contentY"),1176.0,delta=2)
        self.click("toggle-"+kind)
        self.assertNotIn(kind,self.s.disabled)

    def test_form_errors_and_lock(self):
        self.create()
        self.root.resize(860,610)
        self.wait()
        self.click("add")
        self.click("pick-Proxmox VE")
        self.click("save")
        self.assertTrue(self.pick("profileName").hasActiveFocus())
        self.pick("profileName").setProperty("text","Host")
        self.click("save")
        self.assertTrue(self.pick("address").hasActiveFocus())
        self.pick("address").setProperty("text","https://host.example")
        self.pick("credential").setProperty("text","wrong format")
        self.click("save")
        self.assertTrue(self.s.error)
        self.assertFalse(self.s.profiles)
        self.click("lock")
        self.assertFalse(self.s.error)
        self.assertEqual(self.s.mode,"locked")

    def test_field_and_text_views(self):
        self.click("demo")
        self.click("card-0")
        self.assertTrue(self.s.detailFields(0))
        self.assertFalse(self.pick("details").isVisible())
        self.click("format")
        self.assertTrue(self.pick("details").isVisible())
        self.assertIn("10.44.0.11",self.pick("details").property("text"))

    def test_custom_plugin_policy(self):
        self.create()
        f=self.path/"plugin.json"
        f.write_text('{"name":"Sample","version":1,"auth":"Bearer","views":[{"title":"Test","path":"/health","name":"","items":"","status":"status","fields":[]}]}')
        params=dict(kind=pr.PLUGIN,label="Sample",address="https://example.invalid",file=str(f),token="dummy-token")
        self.assertTrue(self.s.command("save",params), self.s.error)
        uid=self.s.profiles[0]["id"]
        self.assertNotIn(params["token"],str(self.s.editData(uid)))
        self.assertNotIn(params["token"],str(self.s.state))
        self.assertTrue(self.s.command("plugin",dict(kind=pr.PLUGIN,enabled=False)))
        with patch("labconsole.session.run_read",side_effect=AssertionError) as read:
            self.assertFalse(self.s.command("select",dict(key=uid)))
            self.assertFalse(self.s.command("save",dict(params,key=uid)))
            self.assertTrue(self.s.command("refresh",{}))
            self.assertFalse(read.called)
        self.assertTrue(self.s.command("plugin",dict(kind=pr.PLUGIN,enabled=True)))
        self.assertEqual(self.s.profiles[0]["token"],params["token"])
