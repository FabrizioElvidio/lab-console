# SPDX-License-Identifier: GPL-3.0-or-later
"""Provider dispatch, explicit imports and action boundaries."""
import base64
import re
from pathlib import Path
from uuid import uuid4
from . import platforms, catalog, cluster, localtools as lt, servers
from .security import local, endpoint, import_kube, parse_wireguard, safe_id
from .model import row, ensure
from .transport import Client, tls_context

KUBE = "Kubernetes / GitOps"
PVE = "Proxmox VE"
SSH = "SSH server"
PROBE = "HTTPS probe"
PLUGIN = "Custom service"
KINDS = [KUBE, PVE, SSH, lt.GIT, lt.MANUAL, lt.SCRIPT, lt.VPN, PROBE, PLUGIN] + sorted(
    catalog.CATALOG
)
ICONS = {
    KUBE: "network-server",
    PVE: "computer",
    SSH: "utilities-terminal",
    lt.GIT: "vcs-branch",
    lt.MANUAL: "help-contents",
    lt.VPN: "network-vpn",
    lt.SCRIPT: "system-run",
    "Prometheus": "office-chart-line",
    "Forgejo / Gitea": "vcs-branch",
    "Grafana": "office-chart-bar",
    "Nextcloud": "folder-cloud",
    "Home Assistant": "go-home",
    "Harbor": "package-x-generic",
}
HINTS = {
    KUBE: "Import one trusted kubeconfig context. Static inline credentials only. An empty namespace lists across the cluster.",
    PVE: "Use the VE base URL, typically https://pve.example:8006. Use a scoped API token with separate privileges.",
    SSH: "Use an SSH agent and an existing, verified host pin in ~/.ssh/known_hosts. No password or TOFU fallback.",
    lt.GIT: "Choose a trusted Git working tree. Git configuration, hooks and signing tools can execute local code.",
    lt.MANUAL: "Select a UTF-8 Markdown or text file, or a searchable PDF. Documents stay on disk and are shown as plain text.",
    lt.SCRIPT: "Choose a reviewed Bash script. Add independent switches separated by spaces. Each becomes a separate command. Leave blank for no arguments.",
    lt.VPN: "View NetworkManager WireGuard and VPN profiles. Changing a profile affects the whole system.",
    PLUGIN: "Import a reviewed JSON manifest. It selects GET paths and visible fields for the server you specify.",
    PROBE: "Enter the final HTTPS URL including any health path. Redirects are rejected. Only HTTP success is checked.",
}


def form(kind):
    auth = "pve" if kind == PVE else catalog.CATALOG.get(kind, {}).get("auth", "")
    result = dict(
        addr=kind not in lt.LOCAL_VIEWS and kind != KUBE,
        file=kind in (lt.GIT, lt.MANUAL, lt.SCRIPT, KUBE, PLUGIN),
        folder=kind == lt.GIT,
        user=kind == SSH,
        kube=kind == KUBE,
        script=kind == lt.SCRIPT,
        auth=bool(auth) or kind == PLUGIN,
        scheme=auth,
        hint=HINTS.get(
            kind,
            "Use a trusted HTTPS base URL and a read-only service account. API paths are appended to this URL.",
        ),
        ca=kind not in (SSH, KUBE) and kind not in lt.LOCAL_VIEWS,
        network=kind not in lt.LOCAL_VIEWS,
        writes=kind in (SSH, KUBE, PVE, lt.GIT, lt.SCRIPT, lt.VPN, "Argo CD API"),
        placeholder={"Basic": "user:password", "pve": "user@realm!tokenid=secret"}.get(
            auth, "Raw credential, without header prefix"
        ),
    )

    if platforms.FLATPAK:
        if kind in (SSH, lt.GIT, lt.SCRIPT, lt.VPN):
            result["writes"] = False
        if kind == SSH:
            result["file"] = True
            result["hint"] = "Select verified known_hosts. Launch with the Flatpak --socket=ssh-auth option for agent access."
        if kind == lt.GIT:
            result["hint"] = "Inspect a trusted repository with its own .git folder. Filters can run code inside the sandbox."
        if kind == lt.SCRIPT:
            result["hint"] = "Review the pinned script and switches here. Run it in your host terminal."
    return result


def available(kind):
    return kind in KINDS and not (platforms.FLATPAK and kind == lt.VPN)


def enforce_platform(profile):
    kind = profile["kind"]
    ensure(available(kind), "This connection needs the host edition.")
    if platforms.FLATPAK:
        if kind in (SSH, lt.GIT, lt.SCRIPT):
            profile["writes"] = False
        if kind == SSH:
            ensure(profile.get("path"), "SSH needs a selected known_hosts file.")


def create(data):
    kind = data["kind"]
    ensure(available(kind), "Provider unavailable in this edition.")
    label = data["label"].strip()
    ensure(
        0 < len(label) <= 65 and label.isprintable(),
        "Use a display name of 1–65 printable characters.",
    )
    opts = form(kind)
    p = dict(
        id=uuid4().hex,
        kind=kind,
        label=label,
        writes=bool(data.get("writes") and opts["writes"]),
    )
    if opts["file"]:
        path = Path(data.get("file", "")).expanduser()
        ensure(
            path.is_absolute()
            and (path.is_dir() if opts["folder"] else path.is_file()),
            "Choose a valid absolute path or ~/…",
        )
        p["path"] = str(path.resolve(strict=True))
    if kind == KUBE:
        p.update(import_kube(p["path"], data.get("context", "").strip()))
        ns = data.get("namespace", "").strip()
        p["namespace"] = safe_id(ns) if ns else ""
    if kind == SSH:
        p["user"] = data["user"].strip()
        p["host"], p["port"] = servers.ssh_identity(data["address"].strip(), p["user"])
        servers.trusted_key(p["host"], p["port"], p.get("path"))
    if kind == lt.SCRIPT:
        args = data.get("args", "").split()
        ensure(
            len(args) <= 20
            and all(re.fullmatch(r"--[a-zA-Z0-9_-]+", arg) for arg in args),
            "Use separate long switches such as --status --verify --start.",
        )
        p["args"] = list(dict.fromkeys(args)) or [""]
        p["sha"] = lt.fingerprint(p["path"])
    if opts["ca"]:
        url = data["address"].strip()
        endpoint(url)
        p["url"] = url
        if data.get("ca", "").strip():
            p["ca"] = local(data["ca"].strip(), 1024 * 1024).decode("ascii")
        if data.get("clientCert", "") or data.get("clientKey", ""):
            p["cert"] = local(data.get("clientCert", "").strip(), 1024 * 1024).decode(
                "ascii"
            )
            p["key"] = local(data.get("clientKey", "").strip(), 1024 * 1024).decode(
                "ascii"
            )
        scheme = opts["scheme"]
        if kind == PLUGIN:
            p["spec"] = catalog.read_plugin(p["path"])
            scheme = p["spec"]["auth"]
        token = data.get("token", "")
        if scheme == "Basic" and token:
            ensure(":" in token, "Enter username:password for Basic authentication.")
            token = base64.b64encode(token.encode()).decode()
        if scheme == "pve":
            ensure(
                re.fullmatch(r"[^!\s=]+@[^!\s=]+![^!=\s]+=[^\s]+", token),
                "Enter the scoped PVE credential in user@realm!tokenid=secret form.",
            )
        ensure(
            not token or (scheme and token.isascii() and token.isprintable()),
            "Unsupported credential or authentication scheme.",
        )
        p["token"] = token
    if "url" in p:
        tls_context(p)
    if opts["network"] and data.get("private"):
        p["wg"] = parse_wireguard(local(data["wg"].strip(), 16384).decode())
        ensure(
            not (kind == SSH and p["writes"]),
            "Private SSH does not allow external terminals. Disable actions.",
        )
    if data.get("preferred") in views(p):
        p["preferred"] = data["preferred"]
    enforce_platform(p)
    return p


def views(p):
    kind = p["kind"]
    if kind == KUBE:
        return list(cluster.GROUPS)
    if kind == PVE:
        return list(servers.PVE_VIEWS)
    if kind == SSH:
        return list(servers.SSH_VIEWS)
    if kind in lt.LOCAL_VIEWS:
        return lt.LOCAL_VIEWS[kind]
    if kind == PROBE:
        return ["Availability"]
    return [v["title"] for v in (p.get("spec") or catalog.CATALOG[kind])["views"]]


def load(p, title, network):
    enforce_platform(p)
    ensure(title in views(p))
    kind = p["kind"]
    if kind in lt.LOCAL_VIEWS:
        return lt.load(p, title)
    if kind == SSH:
        return servers.ssh_rows(p, title, network)
    client = Client(p, network)
    if kind == KUBE:
        return cluster.fetch(p, title, client)
    if kind == "Argo CD API" and title == "Applications":
        return cluster.argo_list(p, client)
    if kind == PVE:
        return servers.proxmox(p, title, client)
    if kind == PROBE:
        code = client.request("/", mode="status")
        return [
            row(
                p["label"],
                "HTTPS",
                f"HTTP {code}",
                p["url"],
                "Verified TLS and HTTP 2xx. Application behavior is untested.",
                tone="good",
            )
        ]
    return catalog.fetch(p.get("spec") or catalog.CATALOG[kind], title, client)


def route_label(p):
    if p["kind"] in lt.LOCAL_VIEWS:
        return "Local"
    return "Private WireGuard" if p.get("wg") else "Host network"


def review(p, item, action):
    enforce_platform(p)
    ensure(
        action in item["actions"] and (p["writes"] or action == cluster.LOG),
        "Action disabled.",
    )
    ensure(action != cluster.LOG or p["kind"] == KUBE)
    ref = item["_ref"]
    target = p.get("url") or p.get("host") or p.get("path") or "NetworkManager"
    body = f'{p["label"]}  ·  {route_label(p)}\n{target}\n\n{item["name"]}   {item["note"]}\n'
    if action in servers.POWER:
        return (
            body
            + "\nThis acts on a single guest immediately. Check dependencies, guest shutdown support and quorum. Use your runbook for ordered cluster operations."
        )
    if action in (lt.CONN, lt.DISC):
        return body + item["detail"] + "\nThis may disconnect existing sessions."
    if action == servers.SHELL:
        return (
            body
            + "\nStarts a host SSH session outside this app. Locking the vault will not close it."
        )
    if action == lt.BASH:
        return (
            body + item["detail"] + "\n\nThis can change or shut down infrastructure."
        )
    if action == lt.COMMIT:
        return (
            body
            + "\nGit will sign the current index. Review the staged patch and keep the index unchanged until Git finishes."
        )
    if action == lt.VERIFY:
        return (
            body
            + "\nVerify the signature on "
            + ref
            + " using your configured Git verification tool."
        )
    if action == lt.FETCH:
        return body + "\nFetch origin. This updates local remote-tracking references."
    if action == lt.PULL:
        return (
            body
            + "\nFast-forward the clean checkout from origin/"
            + ref[1]
            + ". Review the remote and hooks. This updates local files."
        )
    if action == lt.PUSH:
        return (
            body
            + f"\nPush {ref[0]} to origin, branch {ref[1]}. Check your repository’s remote and hooks. This can trigger deployments."
        )
    if action == cluster.LOG:
        return (
            body
            + "\nRead up to 100 lines from "
            + ref["container"]
            + ". Logs may contain secrets."
        )
    body += ref["url"] + "\n"
    if p["kind"] == KUBE and action in (cluster.SYNC, cluster.REFRESH):
        body += (
            "This uses Kubernetes patch rights. Argo CD API permissions are separate.\n"
        )
    if p["kind"] == "Argo CD API" and action == cluster.REFRESH:
        return body + "Request a hard refresh from the Argo CD server."
    if action == cluster.SYNC:
        return (
            body
            + "\nApply Git revision "
            + ref["revision"]
            + ". No prune or force flag. Application hooks and configured sync options may run."
        )
    return (
        body
        + "\nApplies a Kubernetes patch after server dry run. This may trigger reconciliation or restart workloads."
    )


def act(p, title, item, action, network):
    review(p, item, action)
    if p["kind"] == KUBE:
        return cluster.perform(p, item, action, Client(p, network))
    if p["kind"] == "Argo CD API":
        return cluster.argo_action(p, item, action, Client(p, network))
    if p["kind"] == PVE:
        return servers.power(p, item, action, Client(p, network))
    if p["kind"] == SSH:
        return lt.launch(servers.ssh_terminal(p))
    return lt.perform(p, title, item, action)
