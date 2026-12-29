# SPDX-License-Identifier: GPL-3.0-or-later
"""Proxmox VE and pinned SSH server access."""
import logging
import time
import re
from contextlib import contextmanager
from pathlib import Path
import paramiko
from . import platforms
from .model import fields, ensure, row, clean
from .security import Problem, safe_id

PVE_VIEWS = {
    "Guests": "cluster/resources?type=vm",
    "Hosts": "nodes",
    "Storage": "cluster/resources?type=storage",
    "Recent tasks": "cluster/tasks",
    "HA status": "cluster/ha/status/current",
    "Backup jobs": "cluster/backup",
}
POWER = {
    "Start guest": "start",
    "Graceful shutdown": "shutdown",
    "Reboot guest": "reboot",
}
PVE = "/api2/json/"
SSH_VIEWS = {
    "System": "uname -srm; uptime; free -h",
    "Filesystems": "df -hPT -x tmpfs -x devtmpfs",
    "Failed units": "systemctl --failed --no-pager --no-legend --plain",
    "Services": "systemctl list-units --type=service --no-pager --no-legend --plain --all",
    "Podman": "podman ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}'",
    "Docker": "docker ps -a --format '{{.Names}}\t{{.Image}}\t{{.Status}}'",
    "ZFS pools": "zpool list -Hp -o name,health,size,alloc,free",
    "Home directory": None,
}
SHELL = "Open in Konsole"


def mib(n):
    return f"{n / (1024**2):,.0f} MiB" if isinstance(n, (float, int)) else "—"


def proxmox(p, title, client):
    results = client.request(PVE + PVE_VIEWS[title], header="pve")["data"]
    rows = []
    for r in results:
        detail = fields(
            r,
            [
                "id",
                "node",
                "type",
                "name",
                "vmid",
                "storage",
                "content",
                "uptime",
                "pool",
                "maxcpu",
                "tags",
                "level",
                "starttime",
                "endtime",
                "schedule",
                "enabled",
                "sid",
                "state",
            ],
        )
        name = (
            r.get("name") or r.get("storage") or r.get("id") or r.get("node") or title
        )
        kind = r.get("type", title)
        note = r.get("node", "")
        status = r.get("status", r.get("state", ""))
        actions, ref = [], None
        if title == "Guests":
            note += "  ·  VMID " + str(r["vmid"])
            if (
                p.get("writes")
                and kind in ("qemu", "lxc")
                and not r.get("template")
                and not r.get("lock")
            ):
                if status == "running":
                    actions = list(POWER)[1:]
                elif status == "stopped":
                    actions = ["Start guest"]
                ref = {k: r.get(k) for k in ("node", "vmid", "name", "type", "status")}
        elif title == "Recent tasks":
            name = r.get("type", title) + "  " + str(r.get("id", ""))
            status = status or "Running"
        elif title == "Hosts":
            note = f'{r.get("maxcpu","—")} CPUs'
        if "maxmem" in r:
            detail += "\nMemory    " + mib(r.get("mem")) + " / " + mib(r["maxmem"])
            note += "  ·  " + mib(r.get("mem"))
        if "maxdisk" in r:
            detail += "\nDisk    " + mib(r.get("disk")) + " / " + mib(r["maxdisk"])
        if "cpu" in r:
            detail += f'\nCPU    {float(r["cpu"])*100:.1f}%'
        rows.append(row(name, kind, status, note, detail, actions=actions, ref=ref))
    return rows


def power(p, item, action, client):
    ensure(
        p.get("writes") and action in POWER and action in item["actions"],
        "Power action unavailable.",
    )
    ref = item["_ref"]
    ensure(
        any(
            r["_ref"] == ref and action in r["actions"]
            for r in proxmox(p, "Guests", client)
        ),
        "Guest moved, changed state or became locked. Refresh first.",
    )
    path = (
        PVE
        + "nodes/"
        + safe_id(ref["node"])
        + "/"
        + ref["type"]
        + "/"
        + str(int(ref["vmid"]))
        + "/status/"
        + POWER[action]
    )
    job = client.request(path, "POST", header="pve").get("data")
    ensure(
        isinstance(job, str) and job.startswith("UPID:"),
        "Unrecognized reply. Check Proxmox task history.",
    )
    return "Accepted by Proxmox. Check Recent tasks for the outcome.\n" + clean(job)


def ssh_identity(value, user):
    ensure(
        re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9._-]{0,62}", user)
        and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?::[0-9]{1,5})?", value),
        "Use host or host:port and a separate SSH username.",
    )
    host, _, port = value.partition(":")
    port = int(port or 22)
    ensure(0 < port <= 65535, "Invalid SSH port.")
    return host, port


def trusted_key(host, port, path=None):
    path = Path(path) if path else Path.home() / ".ssh" / "known_hosts"
    label = host if port == 22 else f"[{host}]:{port}"
    try:
        hosts = paramiko.HostKeys(str(path))
        entries = hosts.lookup(label)
        if entries:
            return dict(entries)
    except (OSError, ValueError, paramiko.SSHException):
        pass
    raise Problem(
        "No usable host pin in known_hosts. Verify and enroll the server outside Lab Console."
    )


@contextmanager
def ssh_session(p, network):
    keys = trusted_key(p["host"], p["port"], p.get("path"))
    client = paramiko.SSHClient()
    label = p["host"] if p["port"] == 22 else f'[{p["host"]}]:{p["port"]}'
    for key in keys.values():
        client.get_host_keys().add(label, key.get_name(), key)
    # Pin checking must precede any authentication attempt.
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    client.set_log_channel("labconsole.paramiko")
    logging.getLogger("labconsole.paramiko").setLevel(logging.CRITICAL)
    sock = network.route(p).connect(p["host"], p["port"])
    try:
        client.connect(
            p["host"],
            port=p["port"],
            username=p["user"],
            sock=sock,
            timeout=12,
            banner_timeout=10,
            auth_timeout=15,
            channel_timeout=12,
            allow_agent=True,
            look_for_keys=False,
        )
        yield client
    except paramiko.BadHostKeyException:
        raise Problem("SSH host key changed. Verify the server out of band.")
    except (paramiko.SSHException, EOFError):
        raise Problem(
            "SSH failed. Check host pin, SSH agent, key and server permissions."
        )
    finally:
        client.close()
        sock.close()


def ssh_rows(p, title, network):
    with ssh_session(p, network) as client:
        if title == "Home directory":
            with client.open_sftp() as sftp:
                sftp.get_channel().settimeout(12)
                items = []
                for f in sftp.listdir_iter("."):
                    ensure(len(items) < 2000, "Home listing exceeds 2,000 entries.")
                    items.append(
                        row(
                            f.filename, "SFTP", mib(f.st_size), "Home directory", str(f)
                        )
                    )
                return items
        stdin, stdout, stderr = client.exec_command(SSH_VIEWS[title], timeout=15)
        stdin.close()
        ch = stdout.channel
        output = bytearray()
        deadline = time.monotonic() + 18
        while True:
            ensure(time.monotonic() < deadline, "Remote command timed out.")
            if ch.recv_ready():
                output.extend(ch.recv(16384))
                ensure(len(output) <= 256000, "Remote response too large.")
            elif ch.recv_stderr_ready():
                ch.recv_stderr(16384)
            elif ch.exit_status_ready():
                break
            else:
                time.sleep(0.025)
        ensure(
            ch.recv_exit_status() == 0,
            "Remote command failed. Check installation and account access.",
        )
    text = output.decode(errors="replace").strip()
    if title in ("Podman", "Docker", "ZFS pools"):
        result = []
        for line in text.splitlines():
            parts = line.split("\t")
            ensure(len(parts) >= 3)
            if title == "ZFS pools":
                result.append(
                    row(
                        parts[0],
                        "ZFS",
                        parts[1],
                        "Bytes · size, allocated, free",
                        "    ".join(parts[2:]),
                    )
                )
            else:
                result.append(row(parts[0], title, parts[2], parts[1], line))
        return result
    if title in ("Services", "Failed units"):
        result = []
        for line in text.splitlines():
            parts = line.split(None, 4)
            if len(parts) >= 4:
                result.append(row(parts[0], "systemd", parts[2], parts[3], line))
        return result
    options = (
        [SHELL] if title == "System" and not platforms.FLATPAK and p.get("writes") and not p.get("wg") else []
    )
    return [
        row(
            p["host"],
            title,
            "Connected",
            p["user"] + " · SSH agent",
            text,
            actions=options,
        )
    ]


def ssh_terminal(p):
    ensure(
        not p.get("wg") and p.get("writes"),
        "External terminals require host routing and write approval.",
    )
    trusted_key(p["host"], p["port"])
    return [
        "/usr/bin/ssh",
        "-F",
        "/dev/null",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "ForwardAgent=no",
        "-o",
        "UpdateHostKeys=no",
        "-p",
        str(p["port"]),
        p["user"] + "@" + p["host"],
    ]
