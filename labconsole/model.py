# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared presentation types. Never expose raw provider objects through Qt."""
import re
from .security import Problem


def clean(value, size=300):
    if not isinstance(value, (str, int, float, bool)):
        return ""
    return re.sub(
        r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]", "", str(value)
    )[:size]


def at(data, path, default=""):
    if not path:
        return data
    for part in path.split("."):
        if isinstance(data, dict):
            if part not in data:
                return default
            data = data[part]
        elif isinstance(data, list) and part.isdigit() and int(part) < len(data):
            data = data[int(part)]
        else:
            return default
    return default if data is None else data


def shade(status):
    tokens = set(re.findall("[a-z]+", str(status).lower()))
    if tokens & {
        "unhealthy",
        "failed",
        "error",
        "degraded",
        "down",
        "crashloopbackoff",
        "unavailable",
        "imagepullbackoff",
        "errimagepull",
        "unreachable",
        "critical",
        "firing",
    }:
        return "bad"
    if tokens & {
        "pending",
        "warning",
        "stale",
        "blocked",
        "progressing",
        "outofsync",
        "unknown",
        "terminating",
        "partial",
        "paused",
        "suspended",
        "waiting",
        "modified",
        "restarting",
    }:
        return "warn"
    if tokens & {
        "running",
        "healthy",
        "synced",
        "online",
        "ok",
        "ready",
        "bound",
        "succeeded",
        "active",
        "up",
        "connected",
        "available",
        "enabled",
        "passed",
        "normal",
        "clean",
    }:
        return "good"
    return "neutral"


def row(name, kind, status="", note="", detail="", *, actions=(), ref=None, tone=None):
    status = clean(status, 70) or "Listed"
    return dict(
        name=clean(name),
        kind=clean(kind, 80),
        status=status,
        note=clean(note),
        detail=clean(detail, 160000),
        actions=list(actions),
        _ref=ref,
        tone=tone or shade(status),
    )


def ensure(
    condition,
    msg="The service returned an unexpected response. Check API version and scope.",
):
    if not condition:
        raise Problem(msg)


def fields(obj, names):
    return "\n".join(
        f"{key}    {clean(at(obj, key), 4096)}" for key in names if clean(at(obj, key))
    )
