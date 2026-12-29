# SPDX-License-Identifier: GPL-3.0-or-later
"""One explicitly selected route. No redirects, host proxy inheritance or insecure TLS."""
import array
from http.client import HTTPSConnection
import json
import os
import socket
import ssl
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path
from .security import Problem, endpoint

TUNNEL = Path(__file__).with_name("lab-tunnel")


class Route:
    def __init__(self, config=None):
        self.private = bool(config)
        self.child = self.channel = None
        self.lock = threading.Lock()
        self.closed = False
        if config:
            self.channel, other = socket.socketpair(
                socket.AF_UNIX, socket.SOCK_SEQPACKET
            )
            try:
                self.child = subprocess.Popen(
                    [str(TUNNEL), str(other.fileno())],
                    pass_fds=(other.fileno(),),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env={"GOMAXPROCS": "2"},
                )
                other.close()
                self.channel.settimeout(9)
                self.channel.sendall(json.dumps(config).encode())
                if self.channel.recv(1) != b"\x01":
                    raise Problem(
                        "WireGuard initialization failed. Check peer settings and endpoint DNS."
                    )
            except Exception:
                other.close()
                self.close()
                raise Problem(
                    "Cannot start private WireGuard. Check the helper, configuration and peer hostname."
                ) from None

    def connect(self, host, port):
        if self.closed:
            raise Problem("Connection closed.")
        if not self.private:
            return socket.create_connection((host, port), timeout=12)
        client, remote = socket.socketpair()
        try:
            with remote, self.lock:
                if self.closed or self.child.poll() is not None:
                    raise Problem("WireGuard is offline. Reconnect this profile.")
                payload = json.dumps(dict(Host=host, Port=port)).encode()
                self.channel.sendmsg(
                    [payload],
                    [
                        (
                            socket.SOL_SOCKET,
                            socket.SCM_RIGHTS,
                            array.array("i", [remote.fileno()]),
                        )
                    ],
                )
            client.settimeout(13)
            if client.recv(1) != b"\x01":
                raise Problem(
                    "Private route failed. Check peer, AllowedIPs, address and tunnel DNS."
                )
            return client
        except Exception:
            client.close()
            raise

    def close(self):
        with self.lock:
            self.closed = True
            if self.channel:
                self.channel.close()
            if self.child and self.child.poll() is None:
                try:
                    self.child.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    self.child.kill()
                    self.child.wait()


class Network:
    """A session is invalidated as a unit on lock, reconnect or profile edit."""

    def __init__(self):
        self.routes = {}
        self.guard = threading.Lock()
        self.closed = False

    def retire(self):
        # Reject new operations even while existing workers are releasing sockets.
        self.closed = True

    def route(self, p):
        with self.guard:
            if self.closed:
                raise Problem("Workspace locked.")
            key = ("private", p["wg"]["Private"]) if p.get("wg") else ("direct",)
            if key not in self.routes:
                self.routes[key] = Route(p.get("wg"))
            if self.closed:
                raise Problem("Workspace locked.")
            return self.routes[key]

    def close(self):
        with self.guard:
            self.closed = True
            old, self.routes = self.routes, {}
        for route in old.values():
            route.close()


@contextmanager
def pem_file(contents):
    fd = os.memfd_create("lab-console", os.MFD_CLOEXEC)
    try:
        with os.fdopen(fd, "wb", closefd=False) as out:
            out.write(contents.encode())
        yield f"/proc/self/fd/{fd}"
    finally:
        os.close(fd)


def tls_context(p):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if p.get("ca"):
        ctx.load_verify_locations(cadata=p["ca"])
    else:
        ctx.load_default_certs()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2

    if p.get("cert"):
        with pem_file(p["cert"]) as crt, pem_file(p["key"]) as key:
            ctx.load_cert_chain(crt, key, password=lambda: b"")
    return ctx


class Client:
    def __init__(self, profile, network):
        self.p = profile
        self.network = network

    def request(
        self, path, method="GET", data=None, mode="json", header="Bearer", mime=None
    ):
        u = endpoint(self.p["url"])
        if (
            not path.startswith("/")
            or path.startswith("//")
            or any(ord(x) < 32 for x in path)
        ):
            raise Problem("Invalid relative API path.")
        ctx = tls_context(self.p)
        sock = self.network.route(self.p).connect(u.hostname, u.port or 443)
        http = HTTPSConnection(u.hostname, u.port or 443, timeout=15, context=ctx)
        try:
            http.sock = ctx.wrap_socket(sock, server_hostname=u.hostname)
            http.sock.settimeout(15)
            headers = {
                "Accept": "application/json" if mode == "json" else "*/*",
                "Connection": "close",
                "User-Agent": "LabConsole/1",
            }
            token = self.p.get("token", "")
            if token and header:
                if header in ("Bearer", "token", "Basic"):
                    headers["Authorization"] = f"{header} {token}"
                elif header == "pve":
                    headers["Authorization"] = "PVEAPIToken=" + token
                elif header in (
                    "X-Api-Key",
                    "Private-Token",
                    "X-Emby-Token",
                    "X-Auth-Token",
                    "X-Consul-Token",
                    "X-Nomad-Token",
                    "X-N8N-API-KEY",
                ):
                    headers[header] = token
                else:
                    raise Problem("Unsupported authentication scheme.")
            if mime:
                headers["Content-Type"] = mime
            content = json.dumps(data).encode() if data is not None else None
            http.request(
                method,
                (
                    (u.path or "/")
                    if self.p.get("kind") == "HTTPS probe"
                    else u.path.rstrip("/") + path
                ),
                content,
                headers,
            )
            reply = http.getresponse()
            if not 200 <= reply.status < 300:
                if 300 <= reply.status < 400:
                    raise Problem(
                        f"HTTP {reply.status} redirect refused. Use the final HTTPS endpoint."
                    )
                hint = {
                    401: "Check the credential.",
                    403: "Permission denied.",
                    404: "Check API path, resource or installed controller.",
                    409: "State changed. Refresh first.",
                    422: "Review resource version or admission policy.",
                }
                raise Problem(
                    f"HTTP {reply.status}. "
                    + hint.get(reply.status, "Request failed. Check the service.")
                )
            if mode == "status":
                return reply.status
            limit = 12 * 1024 * 1024 if mode == "json" else 256 * 1024
            body = reply.read(limit + 1)
            if len(body) > limit:
                raise Problem("Response too large. Narrow the scope.")
            if mode == "text":
                return body.decode(errors="replace")
            return json.loads(body) if body else {}
        finally:
            http.close()
            sock.close()
