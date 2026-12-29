# Provider catalog · Lab Console

There are 47 selectable profile types including Custom service and HTTPS probe. The 124 built-in views comprise 31 Kubernetes views and additional server, local and application views. A view is a named collection, not an entire service administration interface. These counts describe the host build. The standard Flatpak catalog has 46 choices and 123 views, excluding NetworkManager. Host commands, script execution and Git writes are unavailable in the Flatpak. See [the 1.2.0 review](lab-console-1.2.0-review.md).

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
|---|---|---|
| Nodes | Cluster | `/api/v1/nodes` |
| Namespaces | Cluster | `/api/v1/namespaces` |
| Pods | Namespace | `/api/v1/pods` |
| Deployments | Namespace | `/apis/apps/v1/deployments` |
| StatefulSets | Namespace | `/apis/apps/v1/statefulsets` |
| DaemonSets | Namespace | `/apis/apps/v1/daemonsets` |
| Services | Namespace | `/api/v1/services` |
| Ingresses | Namespace | `/apis/networking.k8s.io/v1/ingresses` |
| Volume claims | Namespace | `/api/v1/persistentvolumeclaims` |
| Volumes | Cluster | `/api/v1/persistentvolumes` |
| Events | Namespace | `/api/v1/events` |
| Jobs | Namespace | `/apis/batch/v1/jobs` |
| CronJobs | Namespace | `/apis/batch/v1/cronjobs` |
| Certificates | Namespace | `/apis/cert-manager.io/v1/certificates` |
| Network policies | Namespace | `/apis/networking.k8s.io/v1/networkpolicies` |
| Cilium policies | Namespace | `/apis/cilium.io/v2/ciliumnetworkpolicies` |
| Quotas | Namespace | `/api/v1/resourcequotas` |
| Argo CD · Applications | Namespace | `/apis/argoproj.io/v1alpha1/applications` |
| Argo CD · Projects | Namespace | `/apis/argoproj.io/v1alpha1/appprojects` |
| Argo CD · ApplicationSets | Namespace | `/apis/argoproj.io/v1alpha1/applicationsets` |
| Flux · Kustomizations | Namespace | `/apis/kustomize.toolkit.fluxcd.io/v1/kustomizations` |
| Flux · Helm releases | Namespace | `/apis/helm.toolkit.fluxcd.io/v2/helmreleases` |
| Flux · Git sources | Namespace | `/apis/source.toolkit.fluxcd.io/v1/gitrepositories` |
| Flux · OCI sources | Namespace | `/apis/source.toolkit.fluxcd.io/v1/ocirepositories` |
| Fleet · Git repos | Namespace | `/apis/fleet.cattle.io/v1alpha1/gitrepos` |
| Fleet · Bundles | Namespace | `/apis/fleet.cattle.io/v1alpha1/bundles` |
| Fleet · Clusters | Namespace | `/apis/fleet.cattle.io/v1alpha1/clusters` |
| Node metrics | Cluster | `/apis/metrics.k8s.io/v1beta1/nodes` |
| Pod metrics | Namespace | `/apis/metrics.k8s.io/v1beta1/pods` |
| Admission policies | Cluster | `/apis/admissionregistration.k8s.io/v1/validatingadmissionpolicies` |
| Admission bindings | Cluster | `/apis/admissionregistration.k8s.io/v1/validatingadmissionpolicybindings` |

## Proxmox VE

Use a PVE API token with the full `user@realm!tokenid=secret` credential and a certificate matching the base URL. Inventory is filtered by server privileges.

| Collection | GET path |
|---|---|
| Guests | `/api2/json/cluster/resources?type=vm` |
| Hosts | `/api2/json/nodes` |
| Storage | `/api2/json/cluster/resources?type=storage` |
| Recent tasks | `/api2/json/cluster/tasks` |
| HA status | `/api2/json/cluster/ha/status/current` |
| Backup jobs | `/api2/json/cluster/backup` |

## Application services

The table describes request paths, not a compatibility guarantee for every upstream version. These endpoints can depend on privileges and reverse proxy configuration. The client displays the returned page only. Arrange a scoped, authenticated HTTPS endpoint where needed. Never expose a raw container engine or unauthenticated admin endpoint just to populate this table.

| Provider | Auth scheme | View | Relative GET path |
|---|---|---|---|
| AdGuard Home | Basic | DNS | `/control/status` |
| AdGuard Home | Basic | Statistics | `/control/stats` |
| Alertmanager | Bearer | Alerts | `/api/v2/alerts` |
| Alertmanager | Bearer | Silences | `/api/v2/silences` |
| Argo CD API | Bearer | Applications | `/api/v1/applications` |
| Argo CD API | Bearer | Projects | `/api/v1/projects` |
| authentik | Bearer | Applications | `/api/v3/core/applications/` |
| authentik | Bearer | Groups | `/api/v3/core/groups/` |
| Bifrost / OpenAI API | Bearer | Visible models | `/v1/models` |
| Consul | X-Consul-Token | Nodes | `/v1/catalog/nodes` |
| Consul | X-Consul-Token | Critical checks | `/v1/health/state/critical` |
| Docker / Podman | Bearer | Containers | `/containers/json?all=true` |
| Docker / Podman | Bearer | Images | `/images/json` |
| Docker / Podman | Bearer | Networks | `/networks` |
| Docker / Podman | Bearer | Volumes | `/volumes` |
| etcd | No header | Health | `/health` |
| Forgejo / Gitea | token | Repositories | `/api/v1/user/repos?limit=50` |
| Forgejo / Gitea | token | Organizations | `/api/v1/user/orgs?limit=50` |
| Forgejo / Gitea | token | Version | `/api/v1/version` |
| Frigate | Bearer | Detector service | `/api/stats` |
| GitHub | Bearer | Repositories | `/user/repos?per_page=100` |
| GitHub | Bearer | Organizations | `/user/orgs` |
| GitLab | Private-Token | Projects | `/api/v4/projects?membership=true&per_page=100` |
| GitLab | Private-Token | Groups | `/api/v4/groups?per_page=100` |
| Grafana | Bearer | Database | `/api/health` |
| Grafana | Bearer | Dashboards | `/api/search?type=dash-db` |
| Grafana | Bearer | Data sources | `/api/datasources` |
| Harbor | Basic | Components | `/api/v2.0/health` |
| Harbor | Basic | Projects | `/api/v2.0/projects?page_size=100` |
| Home Assistant | Bearer | Entities | `/api/states` |
| Immich | X-Api-Key | Server statistics | `/api/server/statistics` |
| Immich | X-Api-Key | Albums | `/api/albums` |
| Incus | No header | Instances | `/1.0/instances?recursion=1` |
| Incus | No header | Storage pools | `/1.0/storage-pools?recursion=1` |
| Incus | No header | Networks | `/1.0/networks?recursion=1` |
| Jellyfin | X-Emby-Token | Server | `/System/Info/Public` |
| Jellyfin | X-Emby-Token | Library | `/Items/Counts` |
| Matrix | No header | Client protocol | `/_matrix/client/versions` |
| Meilisearch | Bearer | Health | `/health` |
| Meilisearch | Bearer | Indexes | `/indexes` |
| Miniflux | X-Api-Key | Feeds | `/v1/feeds` |
| n8n | X-N8N-API-KEY | Workflows | `/api/v1/workflows?limit=100` |
| n8n | X-N8N-API-KEY | Executions | `/api/v1/executions?limit=50` |
| Nextcloud | No header | Server | `/status.php` |
| Nomad | X-Nomad-Token | Jobs | `/v1/jobs` |
| Nomad | X-Nomad-Token | Nodes | `/v1/nodes` |
| ntfy | No header | Health | `/v1/health` |
| Ollama | Bearer | Local models | `/api/tags` |
| Ollama | Bearer | Loaded models | `/api/ps` |
| Open WebUI | Bearer | Models | `/api/models` |
| OpenSearch / Elasticsearch | Basic | Cluster | `/_cluster/health` |
| OpenSearch / Elasticsearch | Basic | Indices | `/_cat/indices?format=json` |
| OPNsense | Basic | Firmware | `/api/core/firmware/status` |
| Paperless-ngx | token | Recent documents | `/api/documents/?ordering=-created&page_size=30` |
| Paperless-ngx | token | Tags | `/api/tags/` |
| Portainer | X-Api-Key | Environments | `/api/endpoints` |
| PowerDNS | X-Api-Key | Servers | `/api/v1/servers` |
| PowerDNS | X-Api-Key | Zones | `/api/v1/servers/localhost/zones` |
| Prometheus | Bearer | Targets | `/api/v1/targets?state=active` |
| Prometheus | Bearer | Alerts | `/api/v1/alerts` |
| Prometheus | Bearer | Rules | `/api/v1/rules` |
| Prowlarr | X-Api-Key | Indexers | `/api/v1/indexer` |
| Radarr | X-Api-Key | Movies | `/api/v3/movie` |
| Radarr | X-Api-Key | Health | `/api/v3/health` |
| Sonarr | X-Api-Key | Series | `/api/v3/series` |
| Sonarr | X-Api-Key | Health | `/api/v3/health` |
| Syncthing | X-Api-Key | System | `/rest/system/status` |
| Syncthing | X-Api-Key | Folders | `/rest/config/folders` |
| Traefik | Basic | Routers | `/api/http/routers` |
| Traefik | Basic | Services | `/api/http/services` |
| Traefik | Basic | Entry points | `/api/entrypoints` |

## Interpretation

- **Read OK** describes the last response and simple state heuristics. It is not a service-level objective or a data-integrity check. Review details even on a successful read.
- A 401 or 403 usually means the endpoint cannot accept the supplied identity or that the collection is outside its access. Use narrower views or server-side grants for the intended resource. Avoid adding blanket administrator access.
- A 404 can indicate a missing controller, incorrect API version, wrong base path or proxy rewrite. A 3xx is deliberately refused. Set the canonical HTTPS endpoint.
- Some services require login exchanges, cookie sessions, native sockets, SSH jumps, HTTP proxies or provider-specific OAuth. This release has no generic flow for those. Use a scoped upstream token or a supported endpoint.
- Use `/usr/bin/python3 -I packaging/catalogue.py` from the source directory to regenerate this file.
