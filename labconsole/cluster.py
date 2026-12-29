# SPDX-License-Identifier: GPL-3.0-or-later
"""Kubernetes and reconcilers. Opaque object identity and optimistic concurrency."""
from datetime import datetime, timezone
from urllib.parse import urlencode
from .model import at, row, ensure, clean, fields
from .security import Problem, safe_id

# (API prefix, endpoint, cluster scoped)
CORE = "/api/v1"
APPS = "/apis/apps/v1"
ARGO = "/apis/argoproj.io/v1alpha1"
FLEET = "/apis/fleet.cattle.io/v1alpha1"
NET = "/apis/networking.k8s.io/v1"
GROUPS = {
    "Nodes": (CORE, "nodes", True),
    "Namespaces": (CORE, "namespaces", True),
    "Pods": (CORE, "pods", False),
    "Deployments": (APPS, "deployments", False),
    "StatefulSets": (APPS, "statefulsets", False),
    "DaemonSets": (APPS, "daemonsets", False),
    "Services": (CORE, "services", False),
    "Ingresses": (NET, "ingresses", False),
    "Volume claims": (CORE, "persistentvolumeclaims", False),
    "Volumes": (CORE, "persistentvolumes", True),
    "Events": (CORE, "events", False),
    "Jobs": ("/apis/batch/v1", "jobs", False),
    "CronJobs": ("/apis/batch/v1", "cronjobs", False),
    "Certificates": ("/apis/cert-manager.io/v1", "certificates", False),
    "Network policies": (NET, "networkpolicies", False),
    "Cilium policies": ("/apis/cilium.io/v2", "ciliumnetworkpolicies", False),
    "Quotas": (CORE, "resourcequotas", False),
    "Argo CD · Applications": (ARGO, "applications", False),
    "Argo CD · Projects": (ARGO, "appprojects", False),
    "Argo CD · ApplicationSets": (ARGO, "applicationsets", False),
    "Flux · Kustomizations": (
        "/apis/kustomize.toolkit.fluxcd.io/v1",
        "kustomizations",
        False,
    ),
    "Flux · Helm releases": ("/apis/helm.toolkit.fluxcd.io/v2", "helmreleases", False),
    "Flux · Git sources": (
        "/apis/source.toolkit.fluxcd.io/v1",
        "gitrepositories",
        False,
    ),
    "Flux · OCI sources": (
        "/apis/source.toolkit.fluxcd.io/v1",
        "ocirepositories",
        False,
    ),
    "Fleet · Git repos": (FLEET, "gitrepos", False),
    "Fleet · Bundles": (FLEET, "bundles", False),
    "Fleet · Clusters": (FLEET, "clusters", False),
    "Node metrics": ("/apis/metrics.k8s.io/v1beta1", "nodes", True),
    "Pod metrics": ("/apis/metrics.k8s.io/v1beta1", "pods", False),
    "Admission policies": (
        "/apis/admissionregistration.k8s.io/v1",
        "validatingadmissionpolicies",
        True,
    ),
    "Admission bindings": (
        "/apis/admissionregistration.k8s.io/v1",
        "validatingadmissionpolicybindings",
        True,
    ),
}
LOG = "Read recent logs"
REFRESH = "Hard refresh"
SYNC = "Sync without pruning"
FLUX = "Request reconciliation"
RESTART = "Roll out restart"


def path_for(title, ns=""):
    prefix, resource, cluster = GROUPS[title]
    return (
        prefix
        + ("/namespaces/" + safe_id(ns) if ns and not cluster else "")
        + "/"
        + resource
    )


def condition(o):
    conds = {c.get("type"): c.get("status") for c in at(o, "status.conditions", [])}
    if "Ready" not in conds:
        return ""
    return {"True": "Ready", "False": "Unavailable"}.get(conds["Ready"], "Unknown")


def project(o, title, writes=False):
    meta = o["metadata"]
    name = safe_id(meta["name"])
    ns = meta.get("namespace", "")
    prefix, resource, cluster = GROUPS[title]
    if not cluster:
        safe_id(ns)
    path = path_for(title, ns) + "/" + name
    ref = dict(url=path, uid=meta.get("uid"), rv=meta.get("resourceVersion"), ns=ns)
    status = at(o, "status.phase") or condition(o)
    details = [
        "metadata.creationTimestamp",
        "metadata.generation",
        "status.observedGeneration",
    ]
    note = ns or "Cluster wide"
    options = []
    tone = None
    if title == "Nodes":
        details += [
            "status.nodeInfo.kubeletVersion",
            "status.nodeInfo.osImage",
            "status.nodeInfo.kernelVersion",
            "status.nodeInfo.containerRuntimeVersion",
            "status.allocatable.cpu",
            "status.allocatable.memory",
            "status.allocatable.pods",
        ]
        note = next(
            (
                v["address"]
                for v in at(o, "status.addresses", [])
                if v["type"] == "InternalIP"
            ),
            "",
        )
        if at(o, "spec.unschedulable"):
            status = "Cordoned"
            tone = "warn"
        if any(
            c.get("type", "").endswith("Pressure") and c.get("status") == "True"
            for c in at(o, "status.conditions", [])
        ):
            status, tone = "Resource pressure", "bad"
    elif title == "Pods":
        cs = at(o, "status.containerStatuses", [])
        count = len(at(o, "spec.containers", []))
        ready = sum(bool(c.get("ready")) for c in cs)
        restarts = sum(c.get("restartCount", 0) for c in cs)
        reason = next(
            (
                at(c, "state.waiting.reason")
                for c in cs
                if at(c, "state.waiting.reason")
            ),
            None,
        )
        if reason:
            status = reason
        elif status == "Running" and ready != count:
            status = "Partial"
        note += f"  ·  {ready}/{count} ready  ·  {restarts} restarts"
        details += [
            "spec.nodeName",
            "status.podIP",
            "status.startTime",
            "status.qosClass",
        ]
        if count:
            ref["container"] = safe_id(at(o, "spec.containers.0.name"))
            options = [LOG]
    elif title in ("Deployments", "StatefulSets", "DaemonSets"):
        daemon = title == "DaemonSets"
        have = at(o, "status.numberReady" if daemon else "status.readyReplicas", 0)
        expect = at(
            o,
            "status.desiredNumberScheduled" if daemon else "spec.replicas",
            0 if daemon else 1,
        )
        status = (
            "Scaled down" if not expect else ("Ready" if have == expect else "Partial")
        )
        note += f"  ·  {have}/{expect} ready"
        details += [
            "status.updatedReplicas",
            "status.availableReplicas",
            "spec.strategy.type",
            "spec.template.spec.serviceAccountName",
        ]
        if (
            writes
            and title == "Deployments"
            and expect
            and not meta.get("ownerReferences")
            and not any(
                "argocd.argoproj.io" in k
                or "toolkit.fluxcd.io" in k
                or "fleet.cattle.io" in k
                for section in ("annotations", "labels")
                for k in (meta.get(section) or {})
            )
        ):
            options = [RESTART]
    elif title.startswith("Argo CD"):
        if resource == "applications":
            health = at(o, "status.health.status", "Unknown")
            sync = at(o, "status.sync.status", "Unknown")
            status = f"{health} · {sync}"
            note += (
                "  ·  "
                + clean(at(o, "spec.project"))
                + "  →  "
                + clean(at(o, "spec.destination.namespace") or "cluster")
            )
            details += [
                "spec.project",
                "spec.source.path",
                "spec.source.targetRevision",
                "spec.source.chart",
                "spec.destination.namespace",
                "status.sync.revision",
                "status.operationState.phase",
                "status.reconciledAt",
            ]
            if (
                writes
                and at(o, "spec.project") != "homelab-security"
                and not o.get("operation")
                and at(o, "status.operationState.phase")
                not in ("Running", "Terminating")
            ):
                options.append(REFRESH)
                rev = at(o, "status.sync.revision")
                # Pin the reviewed Git commit. Exclude multi-source and chart apps.
                import re

                if (
                    sync == "OutOfSync"
                    and at(o, "spec.source.path")
                    and not at(o, "spec.sources")
                    and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", rev)
                ):
                    ref["revision"] = rev
                    options.append(SYNC)
        elif resource == "appprojects":
            note += f"  ·  {len(at(o,'spec.destinations',[]))} destinations"
            details += [
                "spec.description",
                "spec.clusterResourceWhitelist.0.kind",
                "spec.clusterResourceWhitelist.1.kind",
            ]
        else:
            details += ["spec.template.spec.project", "status.resources.0.status"]
    elif title.startswith("Flux"):
        details += [
            "spec.interval",
            "spec.path",
            "spec.sourceRef.name",
            "spec.suspend",
            "spec.prune",
            "status.lastAppliedRevision",
            "status.lastAttemptedRevision",
            "status.artifact.revision",
            "status.lastHandledReconcileAt",
        ]
        if at(o, "spec.suspend", False):
            status = "Suspended"
        elif writes:
            options = [FLUX]
    elif title.startswith("Fleet"):
        details += [
            "spec.branch",
            "spec.targetNamespace",
            "status.commit",
            "status.display.state",
            "status.display.readyBundleDeployments",
            "status.summary.ready",
            "status.summary.desiredReady",
            "status.desiredReadyClusters",
            "status.readyClusters",
        ]
        status = at(o, "status.display.state") or status
    elif title == "Events":
        note += "  ·  " + clean(at(o, "reason"))
        status = at(o, "type")
        details += [
            "involvedObject.name",
            "involvedObject.kind",
            "reason",
            "count",
            "lastTimestamp",
            "message",
        ]
    elif title == "Quotas":
        for k in (
            "requests.memory",
            "limits.memory",
            "count/pods",
            "persistentvolumeclaims",
            "services",
        ):
            noteval = at(o, "status.used", {}).get(k, "—")
            if k in at(o, "spec.hard", {}):
                details.append("quota." + k.replace(".", "_").replace("/", "_"))
                o.setdefault("quota", {})[details[-1][6:]] = (
                    str(noteval) + " / " + str(o["spec"]["hard"][k])
                )
    else:
        details += [
            "spec.type",
            "spec.clusterIP",
            "spec.ports.0.port",
            "spec.rules.0.host",
            "spec.volumeName",
            "spec.storageClassName",
            "status.capacity.storage",
            "spec.schedule",
            "spec.suspend",
            "status.lastScheduleTime",
            "status.succeeded",
            "status.failed",
            "status.notAfter",
            "spec.issuerRef.name",
            "spec.policyName",
            "spec.failurePolicy",
            "spec.validationActions.0",
            "spec.policyTypes.0",
            "spec.policyTypes.1",
        ]
    if meta.get("deletionTimestamp"):
        status, options = "Terminating", []
    if not ref["uid"] or not ref["rv"]:
        options = []
    text = fields(o, details)
    if title == "Nodes":
        text = "Internal IP    " + note + "\n" + text
    if resource == "applications":
        children = at(o, "status.resources", [])
        if children:
            text += "\n\nManaged resources (" + str(len(children)) + ")"
            for child in children[:250]:
                text += "\n" + "  ".join(
                    clean(x)
                    for x in (
                        child.get("kind"),
                        child.get("namespace"),
                        child.get("name"),
                        child.get("status"),
                        at(child, "health.status"),
                    )
                    if x
                )
            if len(children) > 250:
                text += "\nFirst 250 resources shown."
        for cond in at(o, "status.conditions", [])[:5]:
            if clean(cond.get("type")).endswith("Error"):
                tone = "bad"
                text += (
                    "\n\n"
                    + clean(cond.get("type"))
                    + "\n"
                    + clean(cond.get("message"), 2000)
                )
    for c in at(o, "spec.containers", []) or at(o, "spec.template.spec.containers", []):
        text += "\n\n" + fields(
            c, ["name", "image", "resources.requests.memory", "resources.limits.memory"]
        )
    for c in at(o, "status.conditions", [])[:12]:
        text += (
            "\n"
            + clean(c.get("type"))
            + "    "
            + clean(c.get("status"))
            + "  "
            + clean(c.get("reason"))
        )
    return row(
        name,
        title.split(" · ")[-1],
        status,
        note,
        text.strip(),
        actions=options,
        ref=ref,
        tone=tone,
    )


def fetch(p, title, client):
    base = path_for(title, p.get("namespace", ""))
    result, token = [], ""
    for _ in range(25):
        query = {"limit": 250}
        if token:
            query["continue"] = token
        data = client.request(base + "?" + urlencode(query))
        ensure(isinstance(data.get("items"), list))
        result.extend(project(o, title, p.get("writes")) for o in data["items"])
        token = at(data, "metadata.continue")
        if not token:
            ensure(len(result) <= 5000, "Over 5,000 resources. Narrow the namespace.")
            return result
    raise Problem("Collection too large. Select a namespace.")


def perform(p, item, action, client):
    ref = item["_ref"]
    ensure(action in item["actions"], "Action unavailable.")
    obj = client.request(ref["url"])
    ensure(
        at(obj, "metadata.uid") == ref["uid"]
        and not at(obj, "metadata.deletionTimestamp"),
        "Resource replaced. Refresh.",
    )
    if action == LOG:
        return client.request(
            ref["url"]
            + "/log?"
            + urlencode(
                {
                    "container": ref["container"],
                    "tailLines": 100,
                    "limitBytes": 120000,
                    "timestamps": "true",
                }
            ),
            mode="text",
        )
    ensure(
        p.get("writes") and at(obj, "metadata.resourceVersion") == ref["rv"],
        "Write disabled or resource changed. Refresh first.",
    )
    stamp = (
        datetime.now(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )
    payload = {"metadata": {"resourceVersion": ref["rv"], "uid": ref["uid"]}}
    if action == REFRESH:
        payload["metadata"]["annotations"] = {"argocd.argoproj.io/refresh": "hard"}
    elif action == SYNC:
        ensure(
            not obj.get("operation")
            and at(obj, "status.sync.revision") == ref["revision"],
            "Application changed.",
        )
        payload["operation"] = {
            "initiatedBy": {"username": "lab-console"},
            "sync": {"revision": ref["revision"], "prune": False},
        }
    elif action == FLUX:
        payload["metadata"]["annotations"] = {"reconcile.fluxcd.io/requestedAt": stamp}
    elif action == RESTART:
        payload["spec"] = {
            "template": {
                "metadata": {
                    "annotations": {"kubectl.kubernetes.io/restartedAt": stamp}
                }
            }
        }
    else:
        raise Problem("Unknown operation.")
    for suffix in ("?dryRun=All", ""):
        result = client.request(
            ref["url"] + suffix, "PATCH", payload, mime="application/merge-patch+json"
        )
        ensure(
            at(result, "metadata.uid") == ref["uid"],
            "Unexpected response. Check the target before retrying.",
        )
    return "Request accepted. Refresh to check controller progress."


def argo_list(p, client):
    data = client.request("/api/v1/applications")
    items = data.get("items") or []
    ensure(isinstance(items, list) and len(items) <= 5000)
    out = []
    for obj in items:
        item = project(obj, "Argo CD · Applications", p.get("writes"))
        item["_ref"]["url"] = "/api/v1/applications/" + safe_id(item["name"])
        item["_ref"]["project"] = safe_id(at(obj, "spec.project") or "default")
        out.append(item)
    return out


def argo_action(p, item, action, client):
    ensure(
        p.get("writes") and action in item["actions"] and action in (SYNC, REFRESH),
        "Argo CD action unavailable.",
    )
    ref = item["_ref"]
    query = urlencode({"appNamespace": ref["ns"], "project": ref["project"]})
    path = ref["url"] + "?" + query
    current = client.request(path)
    fresh = project(current, "Argo CD · Applications", True)
    ensure(
        action in fresh["actions"]
        and fresh["_ref"]["uid"] == ref["uid"]
        and fresh["_ref"]["rv"] == ref["rv"]
        and fresh["_ref"].get("revision") == ref.get("revision")
        and fresh["_ref"]["ns"] == ref["ns"]
        and fresh["name"] == item["name"]
        and (at(current, "spec.project") or "default") == ref["project"],
        "Application changed. Refresh first.",
    )
    if action == REFRESH:
        result = client.request(path + "&refresh=hard")
    else:
        body = {
            "revision": ref["revision"],
            "appNamespace": ref["ns"],
            "project": ref["project"],
            "prune": False,
        }
        result = client.request(
            ref["url"] + "/sync", "POST", body, mime="application/json"
        )
    ensure(
        at(result, "metadata.uid") == ref["uid"],
        "Unexpected Argo CD reply. Check operation history.",
    )
    return "Argo CD accepted the request. Refresh to check the application."
