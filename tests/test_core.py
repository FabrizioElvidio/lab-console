# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import subprocess as sp
import tempfile
import unittest
from unittest.mock import patch
import yaml
from labconsole.security import Vault, Problem, import_kube, parse_wireguard, endpoint
from labconsole import (
    catalog,
    providers as pr,
    localtools as lt,
    cluster,
    servers,
    demo,
)
from labconsole.isolation import private_profile


class Temp(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)


class Safety(Temp):
    def test_vault_round_trip_lock_tamper(self):
        f = self.root / "vault"
        v = Vault(f)
        password = "a new long passphrase"
        with self.assertRaises(Problem):
            v.open("short", True)
        v.open(password, True)
        self.addCleanup(v.close)
        expected = [{"token": "needle-in-haystack"}]
        v.save(expected)
        one = f.read_bytes()
        v.save(expected)
        self.assertNotEqual(one, f.read_bytes())
        self.assertNotIn(b"needle-in-haystack", one)
        self.assertEqual(f.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(Problem):
            Vault(f).open(password)
        v.close()
        with self.assertRaises(Problem):
            v.open("wrong password")
        self.assertEqual(v.open(password), expected)
        v.close()
        f.write_bytes(one[:-1] + bytes([one[-1] ^ 1]))
        with self.assertRaises(Problem):
            v.open(password)
        with self.assertRaises(Problem):
            v.open(password, True)

    def test_addresses(self):
        for s in [
            "http://lab",
            "https://u:pw@lab",
            "https://lab/foo?token=abc",
            "https://lab:0",
            "https://lab:66666",
            "https://lab/..",
            "https://lab\\host",
            "https://lab\n",
            "//lab",
        ]:
            with self.assertRaises(Problem, msg=s):
                endpoint(s)
        self.assertEqual(endpoint("https://lab:8006/foo").port, 8006)
        for host in ["-ProxyCommand", "127.0.0.1;exit", "x:0"]:
            with self.assertRaises(Problem):
                servers.ssh_identity(host, "root")

    def test_import_never_exec(self):
        path = self.root / "config"
        u = {"token": "test"}
        c = {"server": "https://k3s:6443"}
        data = {
            "current-context": "lab",
            "contexts": [
                {"name": "lab", "context": {"cluster": "local", "user": "observer"}}
            ],
            "clusters": [{"name": "local", "cluster": c}],
            "users": [{"name": "observer", "user": u}],
        }
        path.write_text(yaml.safe_dump(data))
        self.assertEqual(import_kube(str(path))["url"], c["server"])
        for obj, key in [
            (u, "exec"),
            (u, "tokenFile"),
            (u, "auth-provider"),
            (u, "client-key"),
            (c, "insecure-skip-tls-verify"),
            (c, "proxy-url"),
        ]:
            obj[key] = "do-not-run"
            path.write_text(yaml.safe_dump(data))
            with self.assertRaises(Problem):
                import_kube(str(path))
            del obj[key]

    def test_private_fail_closed(self):
        cfg = "[Interface]\nPrivateKey = test\nAddress = 10.1.1.1/32\n[Peer]\nPublicKey=x\nEndpoint = public.example:51820\nAllowedIPs=10.1.0.0/16\n"
        import base64

        cfg = cfg.replace(
            "= test", "= " + base64.b64encode(b"x" * 32).decode()
        ).replace("=x\n", "=" + base64.b64encode(b"y" * 32).decode() + "\n")
        with self.assertRaises(Problem):
            parse_wireguard(cfg + "PostUp = forbidden")
        with self.assertRaises(Problem):
            parse_wireguard(cfg + "[Peer]\n")
        with self.assertRaises(Problem):
            private_profile(dict(kind=pr.KUBE, wg=parse_wireguard(cfg)))
        with self.assertRaises(Problem):
            private_profile(dict(kind=lt.GIT))
        private_profile(
            dict(
                kind=pr.KUBE,
                wg=parse_wireguard(cfg.replace("public.example", "192.0.2.2")),
            )
        )

    def test_plugin_boundaries(self):
        for path in [
            "https://example.test/",
            "//foreign",
            "/../admin",
            "/a%0db",
            "/foo?token=x",
            "/api\n",
        ]:
            with self.assertRaises(Problem):
                catalog.validate(
                    dict(version=1, name="no", auth="", views=[catalog.view("x", path)])
                )
        for bad in [{"script": "touch file"}, {"version": 2}, {"auth": "Cookie"}]:
            with self.assertRaises(Problem):
                catalog.validate({**catalog.CATALOG["Nextcloud"], **bad})
        invalid = catalog.view("no", "/api", "data", "password")
        with self.assertRaises(Problem):
            catalog.validate(dict(name="no", version=1, auth="", views=[invalid]))
        with self.assertRaises(Problem):
            catalog.fetch(
                catalog.CATALOG["Grafana"],
                "Database",
                demo.Reply({"anything": "wrong"}),
            )

    def test_catalog_all(self):
        count = 0
        for kind, spec in catalog.CATALOG.items():
            catalog.validate(spec)
            for view in spec["views"]:
                count += 1
                obj = {}
                for path in filter(
                    None, [view["name"], view["status"], *view["fields"]]
                ):
                    ptr = obj
                    for part in path.split(".")[:-1]:
                        ptr = ptr.setdefault(part, {})
                    ptr[path.split(".")[-1]] = "value"
                obj["secret"] = "never-project"
                data = [obj]
                if view["items"]:
                    for k in reversed(view["items"].split(".")):
                        data = {k: data}
                out = catalog.fetch(spec, view["title"], demo.Reply(data))
                self.assertEqual(len(out), 1)
                self.assertNotIn("never-project", str(out))
                self.assertEqual(out[0]["actions"], [])
        self.assertGreater(count, 40)


class Local(Temp):
    def test_manual(self):
        path = self.root / "Notes.md"
        path.write_text(
            "# Start\nread\n\x60\x60\x60sh\n# Comment\n\x60\x60\x60\n## Step 2\nwait"
        )
        pieces = lt.read_manual(str(path))
        self.assertEqual(len(pieces), 2)
        self.assertIn("# Comment", pieces[0]["detail"])

    def test_pinned_script_verified_in_terminal(self):
        script = self.root / "lifecycle.sh"
        script.write_text('printf "switch %s\\n" "$1"\n')
        p = pr.create(
            dict(
                label="Start",
                kind=lt.SCRIPT,
                file=str(script),
                args="--start --verify",
                writes=True,
            )
        )
        items = lt.load(p, "Commands")
        with patch.object(lt, "launch", side_effect=lambda c: c):
            cmd = lt.perform(p, "Commands", items[1], lt.BASH)
        self.assertEqual(sp.check_output(cmd, text=True).strip(), "switch --verify")
        script.write_text("echo CHANGED")
        self.assertNotEqual(sp.run(cmd, capture_output=True).returncode, 0)
        with self.assertRaises(Problem):
            lt.load(p, "Commands")
        with self.assertRaises(Problem):
            pr.create(
                dict(
                    label="x",
                    kind=lt.SCRIPT,
                    file=str(script),
                    args="--check; id",
                    writes=True,
                )
            )

    def test_real_git(self):
        git = lambda *a: sp.check_call(
            ["/usr/bin/git", "-C", str(self.root), *a], stdout=sp.DEVNULL
        )
        git("init", "-b", "main")
        f = self.root / "example"
        f.write_text("v1")
        git("add", "example")
        git(
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.test",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "Initial",
        )
        git("remote", "add", "origin", str(self.root / "origin"))
        p = pr.create(dict(kind=lt.GIT, label="repo", file=str(self.root), writes=True))
        self.assertEqual(lt.load(p, "History")[0]["name"], "Initial")
        self.assertEqual(lt.load(p, "Branches")[0]["name"], "main")
        current = lt.load(p, "Working tree")[0]
        self.assertEqual(current["status"], "Clean")
        with patch.object(lt, "launch", side_effect=lambda c: c):
            push = lt.perform(p, "Working tree", current, lt.PUSH)
        self.assertRegex(push[-1], r"^[a-f0-9]{40}:refs/heads/main$")
        f.write_text("v2")
        git("add", "example")
        item = lt.load(p, "Staged patch")[0]
        self.assertIn("+v2", item["detail"])
        self.assertIn(lt.COMMIT, item["actions"])
        f.write_text("v3")
        git("add", "example")
        with self.assertRaises(Problem):
            lt.perform(p, "Staged patch", item, lt.COMMIT)

    def test_network_manager(self):
        fixture = "00000000-0000-0000-0000-000000000001:wireguard:yes:Home VPN"
        with patch.object(lt, "output", return_value=fixture), patch.object(
            lt, "launch", side_effect=lambda c: c
        ):
            p = dict(kind=lt.VPN, writes=True)
            r = lt.vpn_rows(p)[0]
            cmd = lt.perform(p, "VPN profiles", r, lt.DISC)
            self.assertEqual(cmd[-3:], ["down", "uuid", fixture.split(":")[0]])


class Cluster(unittest.TestCase):
    def test_all_views(self):
        for title in cluster.GROUPS:
            result = cluster.project(
                dict(metadata=dict(name="lab", namespace="test")), title
            )
            self.assertEqual(result["name"], "lab")
            self.assertFalse(result["actions"])

    def test_protected_and_logs(self):
        meta = {
            "name": "r",
            "uid": "abcd",
            "resourceVersion": "9",
            "namespace": "argocd",
        }
        obj = dict(
            metadata=meta,
            spec={"project": "homelab-security", "source": {"path": "x"}},
            status={
                "health": {"status": "Healthy"},
                "sync": {"status": "OutOfSync", "revision": "a" * 40},
            },
        )
        item = cluster.project(obj, "Argo CD · Applications", True)
        self.assertEqual(item["actions"], [])
        self.assertEqual(item["tone"], "warn")
        pod = cluster.project(
            dict(
                metadata=meta,
                spec={"containers": [{"name": "sidecar"}]},
                status={"phase": "Running"},
            ),
            "Pods",
            False,
        )
        self.assertEqual(pod["actions"], [cluster.LOG])
        self.assertEqual(pod["tone"], "warn")
        obj["spec"]["project"] = "lab"
        obj["spec"]["sources"] = [{}]
        self.assertNotIn(
            cluster.SYNC,
            cluster.project(obj, "Argo CD · Applications", True)["actions"],
        )

    def test_namespace_and_pages(self):
        from unittest.mock import Mock

        client = Mock()
        client.request.side_effect = [
            {"metadata": {"continue": "x?&"}, "items": []},
            {"items": []},
        ]
        cluster.fetch({"namespace": "apps"}, "Deployments", client)
        self.assertIn("/namespaces/apps/deployments?", client.request.call_args.args[0])
        self.assertIn("continue=x%3F%26", client.request.call_args.args[0])
        self.assertEqual(cluster.path_for("Nodes", "test"), "/api/v1/nodes")

    def test_flux_and_restart(self):
        from unittest.mock import Mock

        for title, action in (
            ("Flux · Kustomizations", cluster.FLUX),
            ("Deployments", cluster.RESTART),
        ):
            obj = dict(
                metadata=dict(
                    name="demo", namespace="lab", resourceVersion="1", uid="x"
                ),
                spec={"replicas": 1},
            )
            item = cluster.project(obj, title, True)
            client = Mock()
            client.request.return_value = obj
            cluster.perform({"writes": True}, item, action, client)
            self.assertEqual(client.request.call_count, 3)
            self.assertIn("dryRun=All", client.request.call_args_list[1].args[0])
            self.assertEqual(
                client.request.call_args.args[2]["metadata"]["resourceVersion"], "1"
            )
            with self.assertRaises(Problem):
                cluster.perform({"writes": False}, item, action, client)
        obj["metadata"]["labels"] = {"argocd.argoproj.io/instance": "demo"}
        self.assertEqual(cluster.project(obj, "Deployments", True)["actions"], [])

    def test_native_argo(self):
        from unittest.mock import Mock

        o = dict(
            metadata=dict(
                name="media", namespace="argocd", uid="x", resourceVersion="9"
            ),
            spec=dict(project="lab", source=dict(path="apps/media")),
            status={
                "resources": [
                    dict(kind="Deployment", name="server", status="OutOfSync")
                ],
                "health": {"status": "Healthy"},
                "sync": {"status": "OutOfSync", "revision": "e" * 40},
            },
        )
        c = Mock()
        c.request.side_effect = [{"items": [o]}, o, o, o, o]
        p = dict(writes=True)
        a = cluster.argo_list(p, c)[0]
        self.assertIn("Deployment", a["detail"])
        cluster.argo_action(p, a, cluster.SYNC, c)
        self.assertEqual(c.request.call_args.args[0], "/api/v1/applications/media/sync")
        self.assertFalse(c.request.call_args.args[2]["prune"])
        cluster.argo_action(p, a, cluster.REFRESH, c)
        self.assertIn("&refresh=hard", c.request.call_args.args[0])

    def test_host_token_boundaries(self):
        with self.assertRaises(Problem):
            pr.create(
                dict(kind=pr.PVE, label="VE", address="https://ve:8006", token="oops")
            )
        p = pr.create(
            dict(
                kind=pr.PVE,
                label="VE",
                address="https://ve:8006",
                token="observer@pve!scope=value",
            )
        )
        self.assertFalse(p["writes"])
        obj = {
            "data": [
                dict(type="qemu", node="pve", vmid=222, name="lab", status="running")
            ]
        }
        self.assertFalse(servers.proxmox(p, "Guests", demo.Reply(obj))[0]["actions"])
        with self.assertRaises(Problem):
            pr.create(
                dict(
                    kind="Nextcloud",
                    label="Cloud",
                    address="https://cloud",
                    token="hidden",
                )
            )

    def test_catalog_examples(self):
        spec = catalog.read_plugin(
            str((Path(__file__).parent.parent / "examples" / "health.json").resolve())
        )
        out = catalog.fetch(
            spec,
            "Indexes",
            demo.Reply({"results": [{"uid": "local", "primaryKey": "_uid"}]}),
        )
        self.assertEqual(out[0]["name"], "local")
        self.assertIn("primaryKey", out[0]["detail"])
