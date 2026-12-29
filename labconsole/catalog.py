# SPDX-License-Identifier: GPL-3.0-or-later
"""Versioned read-only HTTP providers. One request per selected view."""
import json
import re
from .model import at, row, fields, ensure, clean
from .security import Problem, local

SCHEMES = [
    "",
    "Bearer",
    "token",
    "Basic",
    "X-Api-Key",
    "Private-Token",
    "X-Emby-Token",
    "X-Auth-Token",
    "X-Consul-Token",
    "X-Nomad-Token",
    "X-N8N-API-KEY",
]
VIEW_KEYS = {"title", "path", "items", "name", "status", "fields"}
FIELD = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){0,7}")
PATH = re.compile(r"/[A-Za-z0-9._~/?&=,+-]{0,255}")


def validate(spec):
    err = (
        "Invalid service definition. Check the version, fields and relative GET paths."
    )
    ensure(
        isinstance(spec, dict) and set(spec) == {"version", "name", "auth", "views"},
        err,
    )
    ensure(
        type(spec["version"]) is int
        and spec["version"] == 1
        and spec["auth"] in SCHEMES
        and type(spec["name"]) is str
        and 0 < len(spec["name"]) <= 64,
        err,
    )
    vs = spec["views"]
    ensure(type(vs) is list and 1 <= len(vs) <= 24, err)
    for v in vs:
        ensure(
            type(v) is dict and set(v) == VIEW_KEYS and isinstance(v["fields"], list),
            err,
        )
        ensure(all(isinstance(v[k], str) for k in VIEW_KEYS - {"fields"}), err)
        path = v["path"]
        ensure(
            PATH.fullmatch(path)
            and "//" not in path
            and ".." not in path
            and "#" not in path
            and not re.search(r"(?i)(pass|auth|token|key|secret)[^&?]*=", path),
            err,
        )
        ensure(0 < len(v["title"]) <= 48 and len(v["fields"]) <= 24, err)
        for k in [v["name"], v["status"], v["items"], *v["fields"]]:
            ensure(
                isinstance(k, str) and len(k) <= 100 and (not k or FIELD.fullmatch(k)),
                err,
            )
            ensure(
                not re.search(
                    r"(?i)password|secret|token|cookie|privatekey|api_?key|authorization|credential",
                    k,
                ),
                err,
            )
    ensure(len({v["title"] for v in vs}) == len(vs), err)
    return spec


def read_plugin(path):
    try:
        return validate(json.loads(local(path, 32768)))
    except (ValueError, KeyError, TypeError, RecursionError):
        raise Problem("Invalid service JSON file.") from None


def view(title, path, items="", name="", status="", *more):
    return {
        "title": title,
        "path": path,
        "items": items,
        "name": name,
        "status": status,
        "fields": list(more),
    }


CATALOG = {}


def service(name, auth, *views):
    CATALOG[name] = validate(dict(version=1, name=name, auth=auth, views=list(views)))


v = view
service(
    "Forgejo / Gitea",
    "token",
    v(
        "Repositories",
        "/api/v1/user/repos?limit=50",
        "",
        "full_name",
        "default_branch",
        "description",
        "updated_at",
        "open_issues_count",
        "private",
        "archived",
    ),
    v(
        "Organizations",
        "/api/v1/user/orgs?limit=50",
        "",
        "username",
        "",
        "description",
        "visibility",
    ),
    v("Version", "/api/v1/version", "", "", "version"),
)
service(
    "GitLab",
    "Private-Token",
    v(
        "Projects",
        "/api/v4/projects?membership=true&per_page=100",
        "",
        "path_with_namespace",
        "default_branch",
        "visibility",
        "description",
        "last_activity_at",
    ),
    v(
        "Groups",
        "/api/v4/groups?per_page=100",
        "",
        "full_path",
        "visibility",
        "description",
    ),
)
service(
    "GitHub",
    "Bearer",
    v(
        "Repositories",
        "/user/repos?per_page=100",
        "",
        "full_name",
        "default_branch",
        "description",
        "updated_at",
        "open_issues_count",
        "private",
    ),
    v("Organizations", "/user/orgs", "", "login", "", "description"),
)
service(
    "Harbor",
    "Basic",
    v("Components", "/api/v2.0/health", "components", "name", "status", "error"),
    v(
        "Projects",
        "/api/v2.0/projects?page_size=100",
        "",
        "name",
        "repo_count",
        "creation_time",
        "metadata.public",
    ),
)
service(
    "Docker / Podman",
    "Bearer",
    v(
        "Containers",
        "/containers/json?all=true",
        "",
        "Names.0",
        "State",
        "Image",
        "Status",
        "Id",
        "Created",
    ),
    v("Images", "/images/json", "", "RepoTags.0", "", "Size", "Id", "Created"),
    v("Networks", "/networks", "", "Name", "Driver", "Scope", "Internal", "Id"),
    v("Volumes", "/volumes", "Volumes", "Name", "Driver", "Scope", "CreatedAt"),
)
service(
    "Portainer",
    "X-Api-Key",
    v("Environments", "/api/endpoints", "", "Name", "Status", "Type", "GroupId", "Id"),
)
service(
    "Traefik",
    "Basic",
    v(
        "Routers",
        "/api/http/routers",
        "",
        "name",
        "status",
        "rule",
        "service",
        "provider",
        "priority",
    ),
    v("Services", "/api/http/services", "", "name", "status", "type", "provider"),
    v("Entry points", "/api/entrypoints", "", "name", "", "address"),
)
service(
    "Prometheus",
    "Bearer",
    v(
        "Targets",
        "/api/v1/targets?state=active",
        "data.activeTargets",
        "labels.instance",
        "health",
        "labels.job",
        "lastScrape",
        "lastScrapeDuration",
    ),
    v(
        "Alerts",
        "/api/v1/alerts",
        "data.alerts",
        "labels.alertname",
        "state",
        "labels.severity",
        "labels.instance",
        "activeAt",
    ),
    v(
        "Rules",
        "/api/v1/rules",
        "data.groups",
        "name",
        "",
        "interval",
        "lastEvaluation",
    ),
)
service(
    "Alertmanager",
    "Bearer",
    v(
        "Alerts",
        "/api/v2/alerts",
        "",
        "labels.alertname",
        "status.state",
        "labels.severity",
        "startsAt",
        "endsAt",
        "labels.instance",
    ),
    v("Silences", "/api/v2/silences", "", "id", "status.state", "startsAt", "endsAt"),
)
service(
    "Grafana",
    "Bearer",
    v("Database", "/api/health", "", "", "database", "version", "commit"),
    v(
        "Dashboards",
        "/api/search?type=dash-db",
        "",
        "title",
        "type",
        "folderTitle",
        "uid",
    ),
    v("Data sources", "/api/datasources", "", "name", "type", "uid", "isDefault"),
)
service(
    "Nextcloud",
    "",
    v(
        "Server",
        "/status.php",
        "",
        "productname",
        "versionstring",
        "installed",
        "maintenance",
        "needsDbUpgrade",
        "edition",
    ),
)
service(
    "Paperless-ngx",
    "token",
    v(
        "Recent documents",
        "/api/documents/?ordering=-created&page_size=30",
        "results",
        "title",
        "created",
        "id",
        "page_count",
        "added",
    ),
    v("Tags", "/api/tags/", "results", "name", "document_count", "id"),
)
service(
    "Immich",
    "X-Api-Key",
    v(
        "Server statistics",
        "/api/server/statistics",
        "",
        "",
        "photos",
        "videos",
        "usage",
        "usagePhotos",
        "usageVideos",
    ),
    v("Albums", "/api/albums", "", "albumName", "assetCount", "createdAt", "updatedAt"),
)
service(
    "Jellyfin",
    "X-Emby-Token",
    v(
        "Server",
        "/System/Info/Public",
        "",
        "ServerName",
        "Version",
        "ProductName",
        "StartupWizardCompleted",
    ),
    v(
        "Library",
        "/Items/Counts",
        "",
        "",
        "",
        "MovieCount",
        "SeriesCount",
        "EpisodeCount",
        "SongCount",
        "AlbumCount",
    ),
)
service(
    "Home Assistant",
    "Bearer",
    v(
        "Entities",
        "/api/states",
        "",
        "entity_id",
        "state",
        "attributes.friendly_name",
        "attributes.unit_of_measurement",
        "last_changed",
    ),
)
service(
    "Syncthing",
    "X-Api-Key",
    v(
        "System",
        "/rest/system/status",
        "",
        "",
        "uptime",
        "alloc",
        "sys",
        "cpuPercent",
        "goroutines",
    ),
    v(
        "Folders",
        "/rest/config/folders",
        "",
        "label",
        "type",
        "id",
        "paused",
        "devices.0.deviceID",
    ),
)
service(
    "Meilisearch",
    "Bearer",
    v("Health", "/health", "", "", "status"),
    v(
        "Indexes",
        "/indexes",
        "results",
        "uid",
        "",
        "primaryKey",
        "createdAt",
        "updatedAt",
    ),
)
service("etcd", "", v("Health", "/health", "", "", "health", "reason"))
service("ntfy", "", v("Health", "/v1/health", "", "", "healthy"))
service(
    "Sonarr",
    "X-Api-Key",
    v(
        "Series",
        "/api/v3/series",
        "",
        "title",
        "status",
        "year",
        "monitored",
        "statistics.episodeCount",
    ),
    v("Health", "/api/v3/health", "", "source", "type", "message"),
)
service(
    "Radarr",
    "X-Api-Key",
    v("Movies", "/api/v3/movie", "", "title", "status", "year", "monitored", "hasFile"),
    v("Health", "/api/v3/health", "", "source", "type", "message"),
)
service(
    "Prowlarr",
    "X-Api-Key",
    v("Indexers", "/api/v1/indexer", "", "name", "protocol", "enable", "priority"),
)
service(
    "OpenSearch / Elasticsearch",
    "Basic",
    v(
        "Cluster",
        "/_cluster/health",
        "",
        "cluster_name",
        "status",
        "number_of_nodes",
        "active_shards",
        "unassigned_shards",
    ),
    v(
        "Indices",
        "/_cat/indices?format=json",
        "",
        "index",
        "health",
        "status",
        "uuid",
        "pri",
        "rep",
    ),
)
service(
    "Matrix",
    "",
    v(
        "Client protocol",
        "/_matrix/client/versions",
        "",
        "",
        "versions.0",
        "versions.1",
        "versions.2",
        "versions.3",
    ),
)
service(
    "Miniflux",
    "X-Api-Key",
    v(
        "Feeds",
        "/v1/feeds",
        "",
        "title",
        "parsing_error_count",
        "checked_at",
        "category.title",
    ),
)
service(
    "AdGuard Home",
    "Basic",
    v(
        "DNS",
        "/control/status",
        "",
        "",
        "version",
        "running",
        "protection_enabled",
        "dns_port",
    ),
    v(
        "Statistics",
        "/control/stats",
        "",
        "",
        "num_dns_queries",
        "num_blocked_filtering",
        "avg_processing_time",
    ),
)
service(
    "Bifrost / OpenAI API",
    "Bearer",
    v("Visible models", "/v1/models", "data", "id", "owned_by", "object", "created"),
)
service(
    "Incus",
    "",
    v(
        "Instances",
        "/1.0/instances?recursion=1",
        "metadata",
        "name",
        "status",
        "type",
        "location",
        "architecture",
        "created_at",
    ),
    v(
        "Storage pools",
        "/1.0/storage-pools?recursion=1",
        "metadata",
        "name",
        "status",
        "driver",
        "description",
    ),
    v(
        "Networks",
        "/1.0/networks?recursion=1",
        "metadata",
        "name",
        "status",
        "type",
        "description",
    ),
)
service(
    "Nomad",
    "X-Nomad-Token",
    v("Jobs", "/v1/jobs", "", "Name", "Status", "Namespace", "Type", "Priority"),
    v(
        "Nodes",
        "/v1/nodes",
        "",
        "Name",
        "Status",
        "Datacenter",
        "SchedulingEligibility",
        "Version",
    ),
)
service(
    "Consul",
    "X-Consul-Token",
    v("Nodes", "/v1/catalog/nodes", "", "Node", "Datacenter", "Address", "ID"),
    v(
        "Critical checks",
        "/v1/health/state/critical",
        "",
        "Name",
        "Status",
        "ServiceName",
        "Node",
        "CheckID",
    ),
)
service(
    "PowerDNS",
    "X-Api-Key",
    v("Servers", "/api/v1/servers", "", "id", "type", "version", "daemon_type"),
    v(
        "Zones",
        "/api/v1/servers/localhost/zones",
        "",
        "name",
        "kind",
        "serial",
        "dnssec",
    ),
)
service(
    "OPNsense",
    "Basic",
    v(
        "Firmware",
        "/api/core/firmware/status",
        "",
        "product.product_name",
        "status",
        "product.product_version",
        "product.product_abi",
        "last_check",
        "upgrade_major_version",
    ),
)
service(
    "Ollama",
    "Bearer",
    v(
        "Local models",
        "/api/tags",
        "models",
        "name",
        "details.quantization_level",
        "details.family",
        "details.parameter_size",
        "size",
        "modified_at",
    ),
    v(
        "Loaded models",
        "/api/ps",
        "models",
        "name",
        "details.family",
        "expires_at",
        "size_vram",
    ),
)
service(
    "Open WebUI",
    "Bearer",
    v("Models", "/api/models", "data", "id", "owned_by", "name", "object"),
)
service(
    "n8n",
    "X-N8N-API-KEY",
    v(
        "Workflows",
        "/api/v1/workflows?limit=100",
        "data",
        "name",
        "active",
        "id",
        "updatedAt",
    ),
    v(
        "Executions",
        "/api/v1/executions?limit=50",
        "data",
        "id",
        "status",
        "workflowId",
        "startedAt",
        "stoppedAt",
    ),
)
service(
    "authentik",
    "Bearer",
    v(
        "Applications",
        "/api/v3/core/applications/",
        "results",
        "name",
        "slug",
        "group",
        "provider",
    ),
    v(
        "Groups",
        "/api/v3/core/groups/",
        "results",
        "name",
        "",
        "is_superuser",
        "num_pk",
    ),
)
service(
    "Frigate",
    "Bearer",
    v(
        "Detector service",
        "/api/stats",
        "",
        "",
        "service.version",
        "service.uptime",
        "detection_fps",
        "service.latest_version",
    ),
)
service(
    "Argo CD API",
    "Bearer",
    v(
        "Applications",
        "/api/v1/applications",
        "items",
        "metadata.name",
        "status.health.status",
        "spec.project",
        "status.sync.status",
        "status.sync.revision",
        "spec.destination.namespace",
    ),
    v("Projects", "/api/v1/projects", "items", "metadata.name", "", "spec.description"),
)


def fetch(spec, title, client):
    v = next(x for x in spec["views"] if x["title"] == title)
    reply = client.request(v["path"], header=spec["auth"])
    values = at(reply, v["items"], None)
    ensure(isinstance(values, (list, dict)))
    if isinstance(values, dict):
        values = [values]
    ensure(len(values) <= 5000, "More than 5,000 results. Select a smaller API window.")
    out = []
    for i, obj in enumerate(values):
        ensure(type(obj) is dict)
        name = clean(at(obj, v["name"])) or (
            spec["name"] if len(values) == 1 else f"{title} · {i+1}"
        )
        status = clean(at(obj, v["status"]))
        detail = fields(obj, v["fields"])
        ensure(
            detail or status or (v["name"] and clean(at(obj, v["name"]))),
            "No configured fields matched this response.",
        )
        note = detail.splitlines()[0] if detail else spec["name"]
        tone = None
        if spec["name"] in ("ntfy", "etcd"):
            tone = "good" if status.lower() == "true" else "bad"
        if spec["name"] == "Nextcloud" and (
            obj.get("maintenance") or obj.get("needsDbUpgrade")
        ):
            tone = "warn"
        if spec["name"] == "OpenSearch / Elasticsearch":
            tone = {"green": "good", "red": "bad", "yellow": "warn"}.get(status)
        out.append(row(name, title, status, note, detail, tone=tone))
    return out
