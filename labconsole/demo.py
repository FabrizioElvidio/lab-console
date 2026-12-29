# SPDX-License-Identifier: GPL-3.0-or-later
"""Deterministic offline examples. These objects never enter the vault or network."""
from .model import row
from . import providers as pr, cluster as k, servers, localtools as lt, catalog

DATA = [
    (
        "Orchard",
        pr.KUBE,
        [
            "Nodes",
            "Pods",
            "Argo CD · Applications",
            "Flux · Kustomizations",
            "Volume claims",
        ],
    ),
    ("Atlas", pr.PVE, ["Guests", "Hosts"]),
    ("Foundry", "Forgejo / Gitea", ["Repositories"]),
    ("Signals", "Prometheus", ["Targets"]),
    ("Registry", "Harbor", ["Components"]),
    ("Infrastructure", lt.GIT, ["Working tree", "History"]),
    ("Field notes", lt.MANUAL, ["Sections"]),
]


class Reply:
    def __init__(self, result):
        self.result = result

    def request(self, *args, **kwargs):
        return self.result


def profiles():
    return [
        dict(
            id=str(n),
            label=a,
            kind=b,
            demo=v,
            writes=False,
            exampleRoute=(
                "Private WireGuard"
                if n in (0, 1, 3)
                else "Local" if b in lt.LOCAL_VIEWS else "Host network"
            ),
        )
        for n, (a, b, v) in enumerate(DATA)
    ]


def resources(entries, title):
    values = []
    for i, (name, ns, spec, status) in enumerate(entries):
        obj = dict(
            metadata=dict(
                name=name, namespace=ns, creationTimestamp="2026-12-03T11:24:26Z"
            ),
            spec=spec,
            status=status,
        )
        values.append(k.project(obj, title))
    return values


def load(p, title):
    if title == "Nodes":
        return resources(
            [
                (
                    f"orchard-0{i}",
                    "",
                    {},
                    dict(
                        addresses=[dict(type="InternalIP", address=f"10.44.0.{i+10}")],
                        conditions=[dict(type="Ready", status="True")],
                        nodeInfo=dict(
                            kubeletVersion="v1.36.4+k3s1",
                            osImage="Debian 13",
                            kernelVersion="6.12",
                            containerRuntimeVersion="containerd",
                        ),
                        allocatable=dict(cpu="6", memory="7 GiB", pods="110"),
                    ),
                )
                for i in [1, 2, 3]
            ],
            title,
        )
    if title == "Pods":
        return resources(
            [
                (
                    name,
                    ns,
                    dict(
                        containers=[dict(name="app", image=name + ":stable")],
                        nodeName="orchard-02",
                    ),
                    dict(
                        phase="Running",
                        containerStatuses=[dict(ready=True, restartCount=i)],
                    ),
                )
                for i, (name, ns) in enumerate(
                    [
                        ("argocd-server", "argocd"),
                        ("coredns", "kube-system"),
                        ("syncthing", "storage"),
                        ("gateway", "inference"),
                        ("cert-manager", "cert-manager"),
                    ]
                )
            ],
            title,
        )
    if title.startswith("Argo"):
        return resources(
            [
                (
                    name,
                    "argocd",
                    dict(
                        project="platform",
                        source=dict(path="apps/" + name, targetRevision="main"),
                        destination=dict(namespace=name),
                    ),
                    dict(
                        health=dict(status="Healthy"),
                        sync=dict(
                            status="OutOfSync" if name == "monitoring" else "Synced",
                            revision="47b9ad1",
                        ),
                    ),
                )
                for name in (
                    "storage",
                    "media",
                    "monitoring",
                    "inference",
                    "networking",
                )
            ],
            title,
        )
    if title.startswith("Flux"):
        return resources(
            [
                (
                    n,
                    "flux-system",
                    dict(interval="10m", path="./clusters/orchard/" + n),
                    dict(
                        conditions=[
                            dict(
                                type="Ready",
                                status="True",
                                reason="ReconciliationSucceeded",
                            )
                        ]
                    ),
                )
                for n in ("apps", "infrastructure")
            ],
            title,
        )
    if title == "Volume claims":
        return resources(
            [
                (
                    n,
                    "storage",
                    dict(storageClassName="nfs-retain"),
                    dict(phase="Bound", capacity=dict(storage="25Gi")),
                )
                for n in ("library", "documents", "photos")
            ],
            title,
        )
    if title == "Guests":
        return servers.proxmox(
            p,
            title,
            Reply(
                {
                    "data": [
                        dict(
                            name=name,
                            node="atlas",
                            vmid=i + 200,
                            status="running",
                            type="qemu",
                            maxmem=8 * 2**30,
                            mem=4 * 2**30,
                            cpu=0.07,
                        )
                        for i, name in enumerate(
                            ("nas", "orchard-01", "orchard-02", "orchard-03")
                        )
                    ]
                }
            ),
        )
    if title == "Hosts":
        return servers.proxmox(
            p,
            title,
            Reply(
                {
                    "data": [
                        dict(
                            node="atlas",
                            status="online",
                            maxcpu=16,
                            maxmem=48 * 2**30,
                            mem=31 * 2**30,
                        )
                    ]
                }
            ),
        )
    if title == "Working tree":
        return [
            row(
                "main",
                "Git",
                "Clean",
                "47b9ad1",
                "## main...origin/main\nNo changes to commit.",
            )
        ]
    if title == "History":
        return [
            row(x, "Commit", "2026-12-20", "example", x)
            for x in (
                "Update chart pins",
                "Add storage policy",
                "Rotate service certificate",
            )
        ]
    if title == "Sections":
        return [
            row(name, "Section", str(i + 1), text, text)
            for i, (name, text) in enumerate(
                [
                    (
                        "Start the lab",
                        "Bring up storage first. Verify shared mounts and check the API before opening access.",
                    ),
                    (
                        "GitOps recovery",
                        "Check the pinned revision and the last reconciliation. Review unexpected changes before a sync.",
                    ),
                    (
                        "Private access",
                        "Use a dedicated WireGuard peer and keep the workstation route unchanged.",
                    ),
                ]
            )
        ]
    if title == "Repositories":
        reply = [
            dict(
                full_name="orchard/" + n,
                default_branch="main",
                private=True,
                open_issues_count=i,
            )
            for i, n in enumerate(("platform", "apps", "runbooks"))
        ]
    elif title == "Targets":
        reply = dict(
            data=dict(
                activeTargets=[
                    dict(
                        labels=dict(instance=host, job="node"),
                        health="down" if host == "backups" else "up",
                        lastScrapeDuration=0.04,
                    )
                    for host in (
                        "atlas",
                        "nas",
                        "orchard-01",
                        "orchard-02",
                        "orchard-03",
                        "backups",
                    )
                ]
            )
        )
    else:
        reply = dict(
            components=[
                dict(name=n, status="healthy")
                for n in ("core", "registry", "redis", "jobservice")
            ]
        )
    return catalog.fetch(catalog.CATALOG[p["kind"]], title, Reply(reply))
