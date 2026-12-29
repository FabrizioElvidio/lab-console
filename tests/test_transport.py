# SPDX-License-Identifier: GPL-3.0-or-later
"""Loopback system tests. No private lab, host identities or external API needed."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess as sp
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import paramiko
from labconsole import servers, cluster, providers as pr
from labconsole.security import Problem
from labconsole.transport import Client, Network


class Api(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.calls.append(
            (
                self.command,
                self.path,
                self.headers.get("Authorization"),
                self.rfile.read(int(self.headers.get("Content-Length", 0))),
            )
        )
        code = 200
        if self.path.startswith("/api2/"):
            value = {
                "data": (
                    "UPID:fixture" if self.command == "POST" else [self.server.guest]
                )
            }
        elif self.path.startswith("/apis/"):
            value = self.server.argo
            if "/applications?" in self.path:
                value = dict(items=[value])
            if self.server.deny and self.command == "PATCH":
                code = 403
        elif self.path == "/foo/ready":
            value = dict(tunnel="ok")
        elif self.path == "/redirect":
            value = {}
            code = 302
        elif self.path == "/status.php":
            value = dict(productname="Nextcloud", versionstring="32", installed=True)
        else:
            code = 404
            value = {}
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        if code == 302:
            self.send_header("Location", "https://127.0.0.1/forbidden")
        self.end_headers()
        self.wfile.write(json.dumps(value).encode())

    do_POST = do_PATCH = do_GET


class HTTPS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        path = Path(cls.tmp.name)
        crt = path / "crt.pem"
        key = path / "key.pem"
        sp.check_call(
            [
                "openssl",
                "req",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-x509",
                "-days",
                "1",
                "-subj",
                "/CN=test",
                "-addext",
                "subjectAltName=IP:127.0.0.1,IP:10.32.0.1",
                "-keyout",
                str(key),
                "-out",
                str(crt),
            ],
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
        )
        cls.cert = crt.read_text()
        cls.key = key.read_text()
        http = ThreadingHTTPServer(("127.0.0.1", 0), Api)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(crt, key)
        ctx.verify_mode = ssl.CERT_OPTIONAL
        ctx.load_verify_locations(crt)
        http.socket = ctx.wrap_socket(http.socket, server_side=True)
        cls.address = "https://127.0.0.1:" + str(http.server_port)
        cls.http = http
        cls.worker = threading.Thread(target=http.serve_forever)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.worker.join()
        cls.tmp.cleanup()

    def setUp(self):
        self.net = Network()
        self.addCleanup(self.net.close)
        self.p = dict(
            label="Lab",
            id="demo",
            url=self.address,
            token="test",
            writes=True,
            ca=self.cert,
        )
        self.client = Client(self.p, self.net)
        self.http.calls = []
        self.http.guest = dict(
            type="qemu", node="pve", vmid=222, name="lab", status="stopped"
        )
        self.http.argo = dict(
            metadata=dict(
                name="media", namespace="argocd", uid="x", resourceVersion="9"
            ),
            spec=dict(project="ordinary", source={"path": "apps/media"}),
            status={
                "health": {"status": "Healthy"},
                "sync": {"status": "OutOfSync", "revision": "e" * 40},
            },
        )
        self.http.deny = False

    def test_tls_and_auth(self):
        self.assertEqual(self.client.request("/foo/ready"), {"tunnel": "ok"})
        self.assertEqual(self.http.calls[0][2], "Bearer test")
        self.p.update(cert=self.cert, key=self.key)
        self.assertEqual(self.client.request("/foo/ready", mode="status"), 200)
        with self.assertRaisesRegex(Problem, "redirect refused"):
            self.client.request("/redirect")
        self.assertEqual(len(self.http.calls), 3)
        self.p.pop("ca")
        with self.assertRaises(ssl.SSLError):
            self.client.request("/foo/ready")
        self.p.update(ca=self.cert, url=self.address.replace("127.0.0.1", "localhost"))
        with self.assertRaises(ssl.SSLError):
            self.client.request("/foo/ready")

    def test_exact_probe_and_service(self):
        self.p.update(kind=pr.PROBE, url=self.address + "/foo/ready")
        self.assertEqual(pr.load(self.p, "Availability", self.net)[0]["tone"], "good")
        self.p.update(kind="Nextcloud", url=self.address)
        self.assertEqual(pr.load(self.p, "Server", self.net)[0]["status"], "32")
        self.assertIsNone(self.http.calls[-1][2])

    def test_pve_revalidation(self):
        guest = servers.proxmox(self.p, "Guests", self.client)[0]
        self.assertEqual(guest["actions"], ["Start guest"])
        self.assertIn(
            "Accepted", servers.power(self.p, guest, "Start guest", self.client)
        )
        self.assertEqual(
            self.http.calls[-1][:3],
            ("POST", "/api2/json/nodes/pve/qemu/222/status/start", "PVEAPIToken=test"),
        )
        self.http.guest["status"] = "running"
        with self.assertRaises(Problem):
            servers.power(self.p, guest, "Start guest", self.client)
        self.assertEqual(sum(r[0] == "POST" for r in self.http.calls), 1)

    def test_argo_operation(self):
        a = cluster.fetch(self.p, "Argo CD · Applications", self.client)[0]
        cluster.perform(self.p, a, cluster.SYNC, self.client)
        patch = json.loads(self.http.calls[-1][3])
        self.assertEqual(
            patch["operation"]["sync"], {"revision": "e" * 40, "prune": False}
        )
        self.assertEqual(patch["metadata"]["resourceVersion"], "9")
        self.assertEqual(self.http.calls[-2][1], self.http.calls[-1][1] + "?dryRun=All")
        self.http.deny = True
        with self.assertRaisesRegex(Problem, "Permission denied"):
            cluster.perform(self.p, a, cluster.REFRESH, self.client)
        self.assertIn("dryRun", self.http.calls[-1][1])
        self.http.argo["metadata"]["resourceVersion"] = "10"
        with self.assertRaisesRegex(Problem, "changed"):
            cluster.perform(self.p, a, cluster.SYNC, self.client)
        self.assertEqual(self.http.calls[-1][0], "GET")

    def test_private_path_end_to_end(self):
        # The web server's OS listener only binds loopback. The app has no OS TCP sockets.
        peer = Path(__file__).with_name("peer")
        self.assertTrue(peer.exists(), "Build fixture first with make check")
        with sp.Popen(
            [str(peer), "-test.run=^TestFixturePeer$"],
            stdout=sp.PIPE,
            stdin=sp.PIPE,
            env=dict(os.environ, LAB_TEST_HTTPS=str(self.http.server_port)),
        ) as server:
            try:
                line = server.stdout.readline()
                cfg = json.loads(line)
                profile = dict(self.p, url="https://10.32.0.1/foo", wg=cfg)
                program = """
import sys,json,socket
from labconsole.isolation import restrict_sockets
from labconsole.transport import Network,Client
from labconsole.security import Problem
restrict_sockets()
p=json.load(sys.stdin)
n=Network()
try:
    c=Client(p,n)
    assert c.request("/ready")=={"tunnel":"ok"}
    r=n.route(p)
    assert n.route(dict(p,id="another")) is r
    try:r.connect("127.0.0.1",8080)
    except Problem:pass
    else:raise AssertionError("Outside AllowedIPs")
    r.child.kill()
    r.child.wait()
    try:c.request("/ready")
    except Problem:pass
    else:raise AssertionError("Tunnel bypass")
    for fam in (socket.AF_INET,socket.AF_INET6):
        try: socket.socket(fam,socket.SOCK_STREAM|socket.SOCK_NONBLOCK)
        except PermissionError:pass
        else:raise AssertionError("OS TCP socket open")
finally:n.close()
"""
                sp.run(
                    [sys.executable, "-c", program],
                    input=json.dumps(profile),
                    text=True,
                    timeout=22,
                    check=True,
                )
            finally:
                server.stdin.close()
                server.wait(timeout=8)
        self.assertEqual(len(self.http.calls), 1)


class Host(unittest.TestCase):
    def test_pinned_ssh_over_real_transport(self):
        key = paramiko.RSAKey.generate(2048)
        userkey = paramiko.RSAKey.generate(2048)
        done = threading.Event()
        client_sock, server_sock = socket.socketpair()

        class Environment(paramiko.ServerInterface):
            def get_allowed_auths(self, u):
                return "publickey"

            def check_auth_publickey(self, u, k):
                return (
                    paramiko.AUTH_SUCCESSFUL
                    if u == "lab" and k == userkey
                    else paramiko.AUTH_FAILED
                )

            def check_channel_request(self, k, i):
                return paramiko.OPEN_SUCCEEDED

            def check_channel_exec_request(self, ch, cmd):
                if cmd.decode() != servers.SSH_VIEWS["System"]:
                    return False
                done.set()
                return True

        def serve():
            with paramiko.Transport(server_sock) as server:
                server.add_server_key(key)
                server.start_server(server=Environment())
                ch = server.accept(8)
                if ch and done.wait(8):
                    ch.sendall(b"Linux test 6")
                    ch.send_exit_status(0)
                    ch.shutdown_write()
                    ch.close()
                    server.join(1)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        p = dict(host="lab.test", port=2222, user="lab", id="ssh")
        with patch(
            "labconsole.servers.trusted_key", return_value={key.get_name(): key}
        ), patch("labconsole.transport.Route.connect", return_value=client_sock), patch(
            "paramiko.client.Agent"
        ) as agent:
            agent.return_value.get_keys.return_value = [userkey]
            result = servers.ssh_rows(p, "System", Network())
        self.assertEqual(result[0]["detail"], "Linux test 6")
        thread.join(3)
        self.assertFalse(thread.is_alive())
