# SPDX-License-Identifier: GPL-3.0-or-later
"""Encrypted workspace. Only local trusted files are imported, never executed here."""
import base64
import fcntl
import json
import ipaddress
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
import yaml
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


class Problem(Exception):
    """Messages suitable for display without secrets."""


class Vault:
    MAGIC = b"LAB-CONSOLE\x00\x01"

    def __init__(self, path):
        self.path = Path(path)
        self.disabled = set()
        self.key = self.salt = self.handle = None

    def open(self, password, create=False):
        if self.handle:
            raise Problem("Lock the current workspace first.")
        if create and len(password) < 12:
            raise Problem(
                "Use at least 12 characters. A longer unique passphrase is better."
            )
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.handle = os.open(
            str(self.path) + ".lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600
        )
        try:
            try:
                fcntl.flock(self.handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Problem("Another window has this workspace open.")
            if create == self.path.exists() or self.path.is_symlink():
                raise Problem(
                    "Workspace changed on disk. Check its location before opening."
                )
            raw = b"" if create else self.path.read_bytes()
            if not create and (
                not raw.startswith(self.MAGIC) or len(raw) < len(self.MAGIC) + 44
            ):
                raise Problem(
                    "Unknown or truncated workspace. Restore your encrypted backup."
                )
            blob = raw[len(self.MAGIC) :]
            self.salt = os.urandom(16) if create else blob[:16]
            self.key = Scrypt(salt=self.salt, length=32, n=2**17, r=8, p=1).derive(
                password.encode()
            )
            if create:
                self.save([])
                return []
            result = json.loads(
                AESGCM(self.key).decrypt(blob[16:28], blob[28:], self.MAGIC + self.salt)
            )
            # Old vaults stored a list. A policy-bearing vault must fail closed
            # in an old client that cannot enforce its off switches.
            if isinstance(result, dict) and result.get("schema") == 2:
                disabled = result["disabled"]
                if not isinstance(disabled, list) or not all(isinstance(v, str) for v in disabled):
                    raise Problem("Invalid plugin settings.")
                self.disabled = set(disabled)
                result = result["profiles"]
            if not isinstance(result, list):
                raise Problem("Invalid workspace.")
            return result
        except Exception as exc:
            self.close()
            if isinstance(exc, InvalidTag):
                raise Problem("Incorrect passphrase or damaged workspace.") from None
            raise

    def save(self, data, disabled=None):
        if not self.key:
            raise Problem("Workspace locked.")
        disabled = set(self.disabled if disabled is None else disabled)
        if disabled or any(isinstance(p, dict) and p.get("enabled") is False for p in data):
            data = dict(schema=2, profiles=data, disabled=sorted(disabled))
        header = self.MAGIC + self.salt
        nonce = os.urandom(12)
        blob = (
            header
            + nonce
            + AESGCM(self.key).encrypt(nonce, json.dumps(data).encode(), header)
        )
        fd, tmp = tempfile.mkstemp(dir=self.path.parent)
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(blob)
                file.flush()
                os.fsync(file.fileno())
            os.replace(tmp, self.path)
            directory = os.open(self.path.parent, os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
            self.disabled = disabled
        finally:
            Path(tmp).unlink(missing_ok=True)

    def close(self):
        self.disabled = set()
        if self.handle is not None:
            os.close(self.handle)
        self.handle = self.salt = self.key = None


def local(path, maximum=4 * 1024 * 1024):
    p = Path(path).expanduser()
    if not p.is_absolute() or not p.is_file():
        raise Problem("Choose an existing local file using its absolute path or ~/…")
    with p.open("rb") as f:
        data = f.read(maximum + 1)
    if len(data) > maximum:
        raise Problem("File exceeds the size limit for this view.")
    return data


def endpoint(addr):
    try:
        u = urlsplit(addr)
        if (
            u.scheme != "https"
            or not u.hostname
            or u.username is not None
            or not u.port
            and u.port is not None
            or u.query
            or u.fragment
            or any(x.isspace() for x in addr)
            or "\\" in addr
            or ".." in u.path.split("/")
        ):
            raise ValueError
        return u
    except ValueError:
        raise Problem(
            "Use an HTTPS base URL without credentials, query, whitespace or fragment."
        )


def import_kube(path, context=""):
    """Read static, inline kubeconfig data. Never load referenced programs or files."""
    try:
        raw = yaml.safe_load(local(path, 1024 * 1024))
        ctx = context or raw["current-context"]

        def lookup(group, name, key):
            matches = [item[key] for item in raw[group] if item["name"] == name]
            if len(matches) != 1:
                raise Problem(
                    "Kubeconfig context, cluster or user is missing or ambiguous."
                )
            return matches[0]

        c = lookup("contexts", ctx, "context")
        server = lookup("clusters", c["cluster"], "cluster")
        user = lookup("users", c["user"], "user")
        url = server["server"]
        endpoint(url)
        if set(user) & {
            "exec",
            "auth-provider",
            "tokenFile",
            "username",
            "password",
            "client-certificate",
            "client-key",
            "as",
            "as-groups",
        } or any(k.startswith("as-") for k in user):
            raise Problem(
                "Use a trusted static kubeconfig with inline credentials. Exec, impersonation and file references are disabled."
            )
        if server.get("insecure-skip-tls-verify") or set(server) & {
            "certificate-authority",
            "proxy-url",
            "tls-server-name",
        }:
            raise Problem(
                "Use a verified server name and inline CA. Insecure TLS and proxy overrides are refused."
            )

        def decode(item, key):
            return base64.b64decode(
                "".join(item.get(key, "").split()), validate=True
            ).decode("ascii")

        token = user.get("token", "")
        cert, key = decode(user, "client-certificate-data"), decode(
            user, "client-key-data"
        )
        if not ((token and not cert and not key) or (cert and key and not token)):
            raise Problem(
                "Choose exactly one inline bearer token or client certificate pair."
            )
        return dict(
            url=url.rstrip("/"),
            context=ctx,
            ca=decode(server, "certificate-authority-data"),
            token=token,
            cert=cert,
            key=key,
        )
    except (
        AttributeError,
        TypeError,
        KeyError,
        ValueError,
        yaml.YAMLError,
        RecursionError,
    ):
        raise Problem(
            "Cannot parse this kubeconfig. Use trusted inline credentials."
        ) from None


def parse_wireguard(contents):
    """Parse a single-peer wg-quick subset. Reject routing directives and hooks."""
    sections = {"Interface": {}, "Peer": {}}
    allowed = {
        "Interface": {"PrivateKey", "Address", "DNS", "MTU"},
        "Peer": {
            "PublicKey",
            "PresharedKey",
            "Endpoint",
            "AllowedIPs",
            "PersistentKeepalive",
        },
    }
    section = None
    seen = set()
    for line in contents.splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            if section not in sections or section in seen:
                raise Problem("Expected one [Interface] and one [Peer].")
            seen.add(section)
            continue
        name, sep, value = line.partition("=")
        name = name.strip()
        if (
            not sep
            or not section
            or name not in allowed[section]
            or name in sections[section]
        ):
            raise Problem(
                "Unsupported WireGuard setting. Remove hooks, routing directives or duplicate entries."
            )
        sections[section][name] = value.strip()
    i, p = sections.values()
    try:
        split = lambda s: [v.strip() for v in s.split(",") if v.strip()]
        # No network or handshake on import. The helper also validates every field.
        for value in (i["PrivateKey"], p["PublicKey"], p.get("PresharedKey", None)):
            if value is not None:
                key = base64.b64decode(value, validate=True)
                if len(key) != 32 or not any(key):
                    raise ValueError
        addresses = [ipaddress.ip_interface(x) for x in split(i["Address"])]
        prefixes = [
            ipaddress.ip_network(x, strict=False) for x in split(p["AllowedIPs"])
        ]
        if (
            not addresses
            or not prefixes
            or any("/" not in x for x in split(i["Address"]) + split(p["AllowedIPs"]))
        ):
            raise ValueError
        for ip in split(i.get("DNS", "")):
            if not any(ipaddress.ip_address(ip) in a for a in prefixes):
                raise Problem("Tunnel DNS must fall within AllowedIPs.")
        peer = urlsplit("//" + p["Endpoint"])
        if (
            not peer.hostname
            or not peer.port
            or peer.username
            or peer.path
            or peer.query
            or peer.fragment
        ):
            raise ValueError
        if (
            not 1280 <= int(i.get("MTU", 1380)) <= 1500
            or not 0 <= int(p.get("PersistentKeepalive", 0)) <= 65535
        ):
            raise Problem("Choose MTU 1280–1500 and keepalive 0–65535.")
        return dict(
            Private=i["PrivateKey"],
            Public=p["PublicKey"],
            Psk=p.get("PresharedKey", ""),
            Addresses=split(i["Address"]),
            Endpoint=p["Endpoint"],
            DNS=split(i.get("DNS", "")),
            Allowed=split(p["AllowedIPs"]),
            MTU=int(i.get("MTU", 1380)),
            Keepalive=int(p.get("PersistentKeepalive", 0)),
        )
    except (KeyError, ValueError):
        raise Problem(
            "Check the base64 keys, CIDRs, numeric DNS addresses and peer host:port."
        )


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,252}", value
    ):
        raise Problem("Invalid resource name.")
    return value
