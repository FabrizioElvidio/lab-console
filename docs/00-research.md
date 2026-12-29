# Homelab management research

**27 December 2026 · Research behind Lab Console 1.0**

The design target was an operator’s workstation that can bring up an offline lab, observe infrastructure while it recovers, review changes and follow GitOps reconciliation. A dashboard living inside the affected cluster cannot be the only way to do this. The same operator may also administer one NAS or a second cluster on a different network.

## Existing products and the build decision

I reviewed upstream repositories, product documentation and integration catalogs. This was a documentation comparison, with no side-by-side installation or penetration testing of those products. “Closest” means the best overlap in documented workflows. Absence of a published feature does not prove that no plugin exists.

| Candidate and primary source | Useful overlap | What remains for this use case |
|---|---|---|
| [Klustr](https://github.com/SametKUM/klustr) | Closest Kubernetes and GitOps desktop fit. Direct Kubernetes API, multiple contexts, Argo CD, Flux, Helm and troubleshooting. | Wails and React use a web view. The whole-host startup, manual, Proxmox and private peer workflow still needs a client. |
| [Headlamp](https://headlamp.dev/) and its [source](https://github.com/kubernetes-sigs/headlamp) | Desktop or web Kubernetes UI with a plugin ecosystem. Strong existing choice for extending the Kubernetes experience. | A cluster-centric extension does not cover bringing up the hypervisor before the API exists. Unrestricted UI plugins increase the code trusted with the session. |
| [Freelens](https://github.com/freelensapp/freelens) and [Flathub listing](https://flathub.org/apps/app.freelens.Freelens) | Desktop Kubernetes IDE, practical managed install, integrated workflows. | Different UI stack and operational scope. Useful alongside Lab Console for advanced Kubernetes inspection. |
| [Termix](https://termix.site/) | The reference for organized SSH access, remote server workflows and connection management. | Carry the connection-centric interaction into a native desktop that also understands reconciler resources. |
| [Cockpit](https://cockpit-project.org/applications) | Linux administration, storage and host extensions. | Its web console and host services serve a different deployment model. Keep shell access in the operator’s existing terminal. |
| [Proxmox Datacenter Manager](https://www.proxmox.com/en/products/proxmox-datacenter-manager/overview) and [ProxUI](https://github.com/greenlogles/ProxUI) | Central management across Proxmox deployments. Useful for the distinction between inventory, remote actions and task status. | Keep these for advanced virtualization, migration and backup operations. The desktop needs only a scoped API client for routine use. |
| [Podman Desktop](https://podman-desktop.io/docs/extensions) | Container workflows, Kubernetes and a mature extension model. | Extensibility is a good precedent. This app deliberately avoids requiring local daemon socket access. |
| [Komodo](https://komo.do/docs/intro) and [Pulse](https://github.com/rcourtman/Pulse) | Management of container deployments or infrastructure monitoring across multiple machines. | A central server can maintain history and schedules. The target here is self-contained, interactive and available during cluster outages. |
| [Homepage](https://gethomepage.dev/widgets/services/) and [Homarr](https://homarr.dev/docs/integrations/proxmox/) | Broad service discovery by category and practical summaries for many self-hosted tools. | Extract a small number of useful fields from each API. Keep control operations separate and reviewable. |
| [kubewall](https://github.com/kubewall/kubewall) | Another consolidated multi-cluster Kubernetes experience. | Useful for comparison with a server-hosted dashboard. The operator’s workstation also needs access to local files before Kubernetes starts. |

**Finding.** No reviewed product documented the full combination of a system-PySide6 Kirigami UI, independent WireGuard peer, Proxmox and SSH access, local Git and manual workflows, and multiple GitOps controllers. The new implementation reuses established protocol and UI libraries. It copies no product frontend or proprietary code. The comparison is independent of vendor pricing or a “free” tier.

## Service landscape

The categories draw on [Awesome Selfhosted](https://awesome-selfhosted.net/), [Awesome Sysadmin](https://github.com/awesome-foss/awesome-sysadmin), [Homepage widgets](https://gethomepage.dev/widgets/services/) and the service documentation linked below. They describe practical candidates for administration. They are neither an endorsement of every named product’s license nor a claim that every example has an adapter. See the [executable catalog](03-providers.md) for precise support.

| Domain | Examples to account for | Shipped coverage and next boundary |
|---|---|---|
| Virtualization | Proxmox VE, Incus, libvirt, XCP-ng, VMware | VE inventory, guest controls and Incus reads. Migration, console and other hypervisors require more adapters. |
| Linux and edge | Debian, Fedora, Rocky, Raspberry Pi, Radxa, OpenWrt, systemd | SSH, SFTP listing, filesystems, units and optional terminal. No unattended OS patcher. |
| Container engines | Docker, Podman, Portainer, Dockge, Yacht, Compose | Engine collections via protected HTTPS, SSH inventory and Portainer environments. No Docker socket mounted. |
| Orchestration | K3s, RKE2, upstream Kubernetes, Talos, MicroK8s, Nomad | Kubernetes resource lists with native actions and Nomad reads. Distribution bootstrap stays with runbooks. |
| Delivery | Argo CD, Flux, Rancher Fleet, Helm, Kustomize, Argo Rollouts, Tekton | Argo sync and refresh, Flux reconciliation, Fleet inventory. Helm release CRs are Flux resources. Stand-alone Helm and rollout management are separate work. |
| Source and CI | Forgejo, Gitea, GitLab, GitHub, Woodpecker, Jenkins, Drone, Renovate | Hosted repository metadata and local Git. CI approval and pipeline reruns remain with the forge. |
| Registry and artifacts | Harbor, Distribution, Nexus, Verdaccio, Zot | Harbor health/projects, container image inventory. Signing and promotion need provenance and a policy decision. |
| Edge routing | Traefik, NGINX, Caddy, HAProxy, Nginx Proxy Manager, Envoy Gateway | Traefik HTTP inventory, Kubernetes Ingress and certificate records. Dynamic proxy edits are excluded. |
| DNS and firewalls | PowerDNS, AdGuard Home, Pi-hole, OPNsense, pfSense, Unbound, Kea | PowerDNS zones, AdGuard summaries, OPNsense firmware. Session-based or router-specific workflows need dedicated support. |
| Connectivity | WireGuard, OpenVPN, NetworkManager, Headscale, Tailscale, NetBird, Nebula | App-private WireGuard TCP transport plus host NetworkManager controls. No mesh network management or automatic route edits. |
| NAS and volumes | ZFS, NFS, Samba, TrueNAS, OpenMediaVault, Longhorn, Ceph, Rook, CSI | ZFS listing, filesystems, PVE storage and Kubernetes volumes/claims. A bound claim says nothing about an application’s I/O. |
| Backups | Proxmox Backup Server, Restic, Borg, Kopia, Velero, Sanoid, MinIO | PVE backup job list, scripts and compatible health checks. Never infer restore readiness from a listing. |
| Observability | Prometheus, Grafana, Loki, Alertmanager, VictoriaMetrics, Netdata, Uptime Kuma, Zabbix, OpenTelemetry | Target/alert reads, dashboards, Kubernetes logs, events, metrics and HTTPS checks. No long-term scraper or TSDB. |
| Identity and secrets | authentik, Keycloak, Authelia, LDAP, FreeIPA, Vaultwarden, OpenBao, Sealed Secrets, cert-manager | authentik metadata, certificate status, project and admission visibility. No vault export or Kubernetes Secret viewer. |
| Databases and streams | PostgreSQL, MariaDB, Valkey, Redis, etcd, InfluxDB, MongoDB, RabbitMQ, NATS, Kafka | etcd health and supported HTTP checks. Database-native clients, shell access and actual data remain separate. |
| Search and indexing | Meilisearch, Elasticsearch, OpenSearch, Solr, Typesense | Selected health and index metadata. Search contents are outside the default dashboard. |
| Office and collaboration | Nextcloud, Syncthing, Seafile, Paperless-ngx, ONLYOFFICE, Collabora, BookStack, Wiki.js | Server status, folder and document metadata, local manual reader. No editing or document export. |
| Photos and media | Immich, Jellyfin, Navidrome, Audiobookshelf, Kavita, Plex, Emby | Immich stats/albums and Jellyfin info/counts. No playback or media harvesting. |
| Automation and downloads | Sonarr, Radarr, Prowlarr, Bazarr, qBittorrent, Transmission, SABnzbd, Jellyseerr | Selected library, health and indexer metadata. No control over downloads. |
| Home and IoT | Home Assistant, Frigate, Mosquitto, Zigbee2MQTT, ESPHome, Node-RED, openHAB | Home Assistant states, Frigate metrics and n8n automation metadata. Actuation, locks and cameras need their own consent model. |
| Communication | Matrix, ntfy, Gotify, Mattermost, Zulip, Mailcow, Mailu, Stalwart, Listmonk | Protocol and health information for Matrix and ntfy. No private message access or automatic sending. |
| AI and inference | Ollama, Bifrost, Open WebUI, Paperclip, LibreChat, LocalAI, vLLM, OpenCode | Model inventory on supported interfaces. Kubernetes and service views show infrastructure only. No prompts, billing or agent lifecycle actions. |
| Personal tools | Miniflux, FreshRSS, Karakeep, Linkding, Grocy, Mealie, Actual Budget, Firefly III | Feed metadata, optional JSON adapters or availability probes. Avoid collecting financial records and saved content. |

## Why the integration methods differ

- A readiness endpoint answers a narrow question. Structured API collections expose operational fields without coupling the desktop to HTML or a UI login flow. Versioned Kubernetes APIs can share a transport but need per-resource semantics.
- Requesting reconciliation differs from editing desired state. Keep repository changes reviewable and distinguish the Git server, the controller and the deployed workload.
- A generic REST browser with arbitrary methods or an unrestricted extension can become as powerful as every credential in the vault. The shipped manifest describes bounded reads. Sensitive operations are explicit backend functions.
- A client with no long-running server is useful in an outage and cannot continuously monitor when closed. Historical data belongs in the existing monitoring and backup systems.
- A hosted dashboard session, machine-wide VPN and application-owned peer have different trust boundaries. The last option is useful on a trusted laptop where unrelated applications should not inherit the route.

## Protocol and implementation sources

- [Kirigami with Python](https://develop.kde.org/docs/getting-started/kirigami/setup-python/), [KDE ApplicationWindow](https://api.kde.org/qml-org-kde-kirigami-applicationwindow.html), [Fedora PySide6](https://packages.fedoraproject.org/pkgs/python-pyside6/python3-pyside6/) and [Fedora Kirigami](https://packages.fedoraproject.org/pkgs/kf6-kirigami/kf6-kirigami/).
- [Kubeconfig trust](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/), [K3s access](https://docs.k3s.io/cluster-access), [Kubernetes API concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) and [resource metrics](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/).
- [Argo CD REST](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/), [Swagger schema](https://github.com/argoproj/argo-cd/blob/master/assets/swagger.json), [Argo sync via Kubernetes](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-kubectl/), [Flux Kustomizations](https://fluxcd.io/flux/components/kustomize/kustomizations/) and [Fleet](https://fleet.rancher.io/how-tos-for-users/bundle-add).
- [Proxmox API viewer](https://pve.proxmox.com/pve-docs/api-viewer/), [VE administration](https://pve.proxmox.com/pve-docs/pve-admin-guide.pdf), [Incus API](https://linuxcontainers.org/incus/docs/main/rest-api-spec/), [Nomad jobs](https://developer.hashicorp.com/nomad/api-docs/jobs) and [Docker access security](https://docs.docker.com/engine/security/protect-access/).
- [WireGuard networking](https://www.wireguard.com/netns/), [upstream Go netstack example](https://git.zx2c4.com/wireguard-go/tree/tun/netstack/examples/http_server.go), [NetworkManager CLI](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nmcli.html), [Linux seccomp](https://docs.kernel.org/userspace-api/seccomp_filter.html) and [libseccomp rules](https://man7.org/linux/man-pages/man3/seccomp_rule_add.3.html).
- [Authenticated encryption](https://cryptography.io/en/latest/hazmat/primitives/aead/), [password KDFs](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/), [Flatpak permissions](https://docs.flatpak.org/en/latest/sandbox-permissions.html) and [Paramiko SSH client](https://docs.paramiko.org/en/stable/api/client.html).
- [Forgejo](https://forgejo.org/docs/latest/user/api/usage/), [GitLab](https://docs.gitlab.com/api/projects/), [Harbor](https://goharbor.io/docs/main/working-with-projects/using-api-explorer/), [Traefik](https://doc.traefik.io/traefik/v3.2/operations/api/), [Portainer](https://docs.portainer.io/api/examples) and [PowerDNS](https://doc.powerdns.com/authoritative/http-api/server.html).
- [Prometheus](https://prometheus.io/docs/prometheus/latest/querying/api/), [Grafana](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/other/), [OPNsense](https://docs.opnsense.org/development/api/core/firmware.html), [Syncthing](https://docs.syncthing.net/rest/), [Immich](https://docs.immich.app/administration/server-stats/), [Home Assistant](https://developers.home-assistant.io/docs/api/rest/), [Frigate](https://docs.frigate.video/integrations/api/stats-stats-get/) and [Ollama](https://docs.ollama.com/api/tags).

These are research references. Only the tested paths in the verification report have local runtime evidence. Provider versions, endpoint names, licensing and packaging can change. Inspect the specific release before deploying third-party software.
