# SPDX-License-Identifier: GPL-3.0-or-later
"""Write a Markdown capability matrix from the exact provider registry."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from labconsole import catalog, providers as pr, cluster, servers

count = sum(len(pr.views({"kind": k})) for k in pr.KINDS if k != pr.PLUGIN)
out = [
    f"""# Provider catalog · Lab Console

There are {len(pr.KINDS)} selectable profile types including Custom service and HTTPS probe. The {count} built-in views comprise {len(cluster.GROUPS)} Kubernetes views and additional server, local and application views. A view is a named collection, not an entire service administration interface. These counts describe the host build. The standard Flatpak catalog has 46 choices and 123 views, excluding NetworkManager. Host commands, script execution and Git writes are unavailable in the Flatpak. See [the 1.2.0 review](lab-console-1.2.0-review.md).

All service URLs must be HTTPS. Base paths are preserved. In the credential field enter the raw token. For Basic, enter `user:password`. Client certificates are optional for service profiles. An empty credential omits that header. The generic probe reads the exact configured URL and reports only HTTP 2xx. All other HTTP collections append the path below.

## Operations by profile

| Provider | Inspection | Available action after opt-in and review |
|---|---|---|
| Kubernetes / GitOps | Inventory below, first-container log tail by request | Conditional Deployment restart where no recognized controller owns it, Argo application refresh or sync and Flux reconciliation. Fleet is read-only. |
| Argo CD API | Applications, managed resource summaries and projects via Argo server | Hard refresh or sync of an eligible, single-source Git application without pruning, using Argo API authority. |
| Proxmox VE | Guests, hosts, storage, HA status, recent tasks, backup jobs | Start a stopped QEMU or LXC guest, graceful shutdown or reboot a running guest. No forced stop. |
| SSH server | System, filesystems, failed units, services, Docker, Podman, ZFS, SFTP home listing | Host mode only, launch OpenSSH in Konsole. SSH agent and known host entry required. |
| Git repository | Working tree, latest 120 commits, branches, staged patch | Fetch origin, fast-forward a clean checkout, verify commit signature, sign staged changes, push a reviewed commit to the same named branch on origin. |
| Bash runbook | Approved switch list and SHA-256 | One reviewed invocation in an independent Konsole window. |
| Manual | Local Markdown sections, plain text, PDF text pages | Read and search only. |
| NetworkManager VPN | Configured WireGuard and VPN profiles | Start or stop a host profile by UUID through nmcli. |
| HTTPS probe and custom service | Status or declarative field projections | Read only. |
| Other services | API collections below | Read only. |

## Kubernetes collection paths

The paths below use all namespaces. A configured namespace adds `/namespaces/<name>` before the final resource for namespaced collections only. The client follows continuation tokens up to its configured bound. CRDs require the version shown to be served. The metrics views use the v1beta1 route common on K3s 1.36.

| Collection | Scope | GET path |
|---|---|---|"""
]
for title, (_, _, global_) in cluster.GROUPS.items():
    out.append(
        f"| {title} | {'Cluster' if global_ else 'Namespace'} | `{cluster.path_for(title)}` |"
    )
out.append(
    """
## Proxmox VE

Use a PVE API token with the full `user@realm!tokenid=secret` credential and a certificate matching the base URL. Inventory is filtered by server privileges.

| Collection | GET path |
|---|---|"""
)
for title, path in servers.PVE_VIEWS.items():
    out.append(f"| {title} | `{servers.PVE+path}` |")
out.append(
    """
## Application services

The table describes request paths, not a compatibility guarantee for every upstream version. These endpoints can depend on privileges and reverse proxy configuration. The client displays the returned page only. Arrange a scoped, authenticated HTTPS endpoint where needed. Never expose a raw container engine or unauthenticated admin endpoint just to populate this table.

| Provider | Auth scheme | View | Relative GET path |
|---|---|---|---|"""
)
for kind, spec in sorted(catalog.CATALOG.items(), key=lambda i: i[0].lower()):
    for v in spec["views"]:
        out.append(
            f"| {kind} | {spec['auth'] or 'No header'} | {v['title']} | `{v['path']}` |"
        )
out.append(
    """
## Interpretation

- **Read OK** describes the last response and simple state heuristics. It is not a service-level objective or a data-integrity check. Review details even on a successful read.
- A 401 or 403 usually means the endpoint cannot accept the supplied identity or that the collection is outside its access. Use narrower views or server-side grants for the intended resource. Avoid adding blanket administrator access.
- A 404 can indicate a missing controller, incorrect API version, wrong base path or proxy rewrite. A 3xx is deliberately refused. Set the canonical HTTPS endpoint.
- Some services require login exchanges, cookie sessions, native sockets, SSH jumps, HTTP proxies or provider-specific OAuth. This release has no generic flow for those. Use a scoped upstream token or a supported endpoint.
- Use `/usr/bin/python3 -I packaging/catalogue.py` from the source directory to regenerate this file.
"""
)
(ROOT / "docs" / "03-providers.md").write_text("\n".join(out), encoding="utf-8")
