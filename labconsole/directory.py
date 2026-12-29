# SPDX-License-Identifier: GPL-3.0-or-later
"""Display metadata, separate from API contracts, permissions and user data."""
from . import providers as pr

GROUPS = {
    "Infrastructure": ("server", 0, [pr.KUBE, pr.PVE, pr.SSH, "Docker / Podman", "Incus", "Nomad", "Portainer", "etcd"]),
    "Development": ("git", 1, [pr.lt.GIT, "Argo CD API", "Forgejo / Gitea", "GitHub", "GitLab", "Harbor"]),
    "Monitoring": ("pulse", 2, ["Prometheus", "Grafana", "Alertmanager", pr.PROBE, "ntfy"]),
    "Network": ("globe", 3, [pr.lt.VPN, "AdGuard Home", "Consul", "OPNsense", "PowerDNS", "Traefik", "authentik"]),
    "Data & AI": ("db", 4, ["Bifrost / OpenAI API", "Ollama", "Open WebUI", "Meilisearch", "OpenSearch / Elasticsearch"]),
    "Home & media": ("home", 5, ["Home Assistant", "Frigate", "Immich", "Jellyfin", "Miniflux", "Prowlarr", "Radarr", "Sonarr"]),
    "Tools": ("box", 6, [pr.lt.MANUAL, pr.lt.SCRIPT, pr.PLUGIN, "Matrix", "Nextcloud", "Paperless-ngx", "Syncthing", "n8n"]),
}
STYLES = {
    pr.KUBE: ("wheel", 0, "Clusters, workloads, Argo CD and Flux", "k8s k3s kubeconfig gitops"),
    pr.PVE: ("nodes", 2, "Virtual machines, containers and hosts", "pve qemu lxc"),
    pr.SSH: ("terminal", 4, "System, storage and service checks", "linux terminal"),
    pr.lt.GIT: ("git", 1, "Local branches, history and staged changes", "gitops checkout"),
    pr.lt.MANUAL: ("book", 3, "Search Markdown, text and PDF manuals", "docs documentation notes md"),
    pr.lt.SCRIPT: ("code", 2, "Pin a reviewed script and its switches", "shell start shutdown"),
    pr.lt.VPN: ("shield", 3, "Host VPN and WireGuard profiles", "network vpn"),
    pr.PLUGIN: ("puzzle", 6, "Import a read-only JSON definition", "custom plugin manifest"),
    pr.PROBE: ("pulse", 4, "Check TLS and the HTTP response", "availability monitor"),
    "Harbor": ("box", 5, "Registry components and status", "containers"),
    "Prometheus": ("pulse", 2, "Scrape targets and their health", "metrics monitoring"),
    "Grafana": ("chart", 2, "Browse dashboards", "charts"),
    "Argo CD API": ("sync", 5, "Inspect applications via the Argo API", "argocd gitops sync"),
    "Bifrost / OpenAI API": ("spark", 1, "List visible model metadata", "regolo llm"),
    "Nextcloud": ("cloud", 0, "Server status", "cloud files"),
    "Forgejo / Gitea": ("git", 3, "Browse hosted repositories", "git gitops"),
}
INDEX = {kind: (name, icon, tint) for name, (icon, tint, kinds) in GROUPS.items() for kind in kinds}


def describe(kind):
    category, icon, tint = INDEX.get(kind, ("Tools", "box", 6))
    views = [] if kind == pr.PLUGIN else pr.views({"kind": kind})
    icon, tint, description, aliases = STYLES.get(kind, (icon, tint, " · ".join(views[:3]), ""))
    return dict(kind=kind, category=category, icon=icon, tint=tint, description=description,
                keywords=" ".join([kind, category, aliases, description, *views]).lower(),
                capability=("Review actions" if pr.form(kind)["writes"] else "Read only"))


# Only present structured fields when the existing text projection is unambiguous.
# Keep the raw projection available for operators who need exact API field names.
LABELS = {
    "metadata.creationTimestamp": "Created",
    "status.nodeInfo.kubeletVersion": "Kubelet",
    "status.nodeInfo.osImage": "Operating system",
    "status.nodeInfo.containerRuntimeVersion": "Container runtime",
    "status.allocatable.cpu": "Allocatable CPU",
    "status.allocatable.memory": "Allocatable memory",
    "status.allocatable.pods": "Pod capacity",
    "status.capacity.storage": "Storage capacity",
    "spec.source.targetRevision": "Target revision",
    "spec.source.path": "Source path",
    "spec.storageClassName": "Storage class",
    "spec.nodeName": "Node",
    "vmid": "VM ID",
    "maxcpu": "CPU limit",
}


def field_list(kind, text):
    import re
    if kind in pr.lt.LOCAL_VIEWS or kind == pr.SSH or len(text) > 16000:
        return []
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition("    ")
        if not sep or not value.strip() or len(key) > 70 or not key or len(rows) >= 70:
            return []
        words = re.sub("([a-z])([A-Z])", r"\1 \2", key.rsplit(".", 1)[-1]).replace("_", " ")
        title = LABELS.get(key) or words[0:1].upper() + words[1:]
        rows.append(dict(title=title, path=key, value=value.strip()))
    return rows
