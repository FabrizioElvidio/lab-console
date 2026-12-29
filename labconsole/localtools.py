# SPDX-License-Identifier: GPL-3.0-or-later
"""Local documents, trusted repositories, NetworkManager and reviewed command handoff."""
import hashlib
import os
import re
import subprocess as sp
from pathlib import Path
from . import platforms
from .model import row, ensure
from .security import Problem, local

MANUAL = "Manual"
GIT = "Git repository"
SCRIPT = "Bash runbook"
VPN = "NetworkManager VPN"
LOCAL_VIEWS = {
    MANUAL: ["Sections"],
    GIT: ["Working tree", "History", "Branches", "Staged patch"],
    SCRIPT: ["Commands"],
    VPN: ["VPN profiles"],
}
COMMIT = "Sign staged commit"
PUSH = "Push branch to origin"
FETCH = "Fetch origin"
PULL = "Update fast-forward only"
VERIFY = "Verify commit signature"
CONN = "Connect host VPN"
DISC = "Disconnect host VPN"
BASH = "Run in Konsole"
RUNNER = Path(__file__).with_name("runner.py")
GIT_BIN = platforms.GIT_BIN


def read_manual(path):
    if path.lower().endswith(".pdf"):
        if platforms.FLATPAK:
            from io import BytesIO
            from pypdf import PdfReader
            from pypdf.errors import PdfReadError
            try:
                doc = PdfReader(BytesIO(local(path, 32 * 1024 * 1024)))
                ensure(not doc.is_encrypted and 0 < len(doc.pages) <= 1000,
                       "Select a searchable, unencrypted PDF with 1–1,000 pages.")
                out = []
                for i, page in enumerate(doc.pages):
                    text = (page.extract_text() or "").strip()
                    out.append(row("Page " + str(i + 1), "PDF", "Text", text[:120],
                                   text or "No text layer on this page."))
                return out
            except PdfReadError:
                raise Problem("Unable to read this PDF.") from None
        from PySide6.QtPdf import QPdfDocument
        from PySide6.QtCore import QBuffer, QIODevice

        buf = QBuffer()
        buf.setData(local(path, 32 * 1024 * 1024))
        buf.open(QIODevice.ReadOnly)
        doc = QPdfDocument(None)
        doc.load(buf)
        ensure(
            doc.pageCount() > 0 and doc.pageCount() <= 1000,
            "Select a searchable PDF with 1–1,000 pages.",
        )
        out = []
        for i in range(doc.pageCount()):
            text = doc.getAllText(i).text().strip()
            out.append(
                row(
                    "Page " + str(i + 1),
                    "PDF",
                    "Text",
                    text[:120],
                    text or "No text layer on this page.",
                )
            )
        doc.close()
        return out
    text = local(path).decode("utf-8-sig")
    parts = []
    name = Path(path).name
    lines = []
    fenced = False
    for line in text.splitlines():
        if line.startswith(("\x60\x60\x60", "~~~")):
            fenced = not fenced
        if not fenced and re.match(r"^#{1,4} +", line):
            if lines or parts:
                parts.append((name, "\n".join(lines).strip()))
            name = line.lstrip("# ").strip()
            lines = []
        else:
            lines.append(line)
    parts.append((name, "\n".join(lines).strip()))
    result = []
    for i, (name, section) in enumerate(parts):
        for start in range(0, max(1, len(section)), 100000):
            chunk = section[start : start + 100000]
            result.append(row(name, "Section", str(i + 1), chunk[:120], chunk or name))
    ensure(len(result) <= 5000, "Use a manual with fewer than 5,000 sections.")
    return result


def output(cmd, error):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C.UTF-8"}
    if platforms.FLATPAK:
        ensure(cmd[0] == GIT_BIN, "Host programs are unavailable in Flatpak.")
        env = {k: v for k, v in env.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                   GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    try:
        proc = sp.run(
            cmd,
            stdin=sp.DEVNULL,
            stdout=sp.PIPE,
            stderr=sp.DEVNULL,
            timeout=16,
            check=True,
            env=env,
        )
        ensure(len(proc.stdout) <= 2_000_000, "Local response exceeds 2 MB.")
        return proc.stdout.decode(errors="replace").rstrip("\n")
    except (OSError, sp.SubprocessError):
        raise Problem(error) from None


def git(path, *args):
    return output(
        [
            GIT_BIN,
            "--no-pager",
            "--no-optional-locks",
            "-C",
            path,
            "-c",
            "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
            *args,
        ],
        "Git command failed. Select a trusted working tree with an initial commit.",
    )


def git_rows(p, title):
    path = p["path"]
    if platforms.FLATPAK:
        dotgit = Path(path) / ".git"
        ensure(dotgit.is_dir() and not dotgit.is_symlink(),
               "Choose a trusted repository root with its own .git directory.")
        p = dict(p, writes=False)
    if title == "History":
        data = git(path, "log", "-n", "120", "--date=short", "--format=%H%x09%ad%x09%s")
        return [
            row(
                subject,
                "Commit",
                date,
                sha[:12],
                f"{sha}\n\n{subject}",
                actions=[VERIFY] if p.get("writes") else [],
                ref=sha,
            )
            for sha, date, subject in (
                line.split("\t", 2) for line in data.splitlines()
            )
        ]
    if title == "Branches":
        data = git(
            path,
            "branch",
            "-a",
            "--no-color",
            "--format=%(HEAD)%(refname:short)%09%(objectname:short)",
        )
        return [
            row(
                line[1:].split("\t")[0],
                "Branch",
                "Current" if line.startswith("*") else "Ref",
                line.split("\t")[-1],
                line,
            )
            for line in data.splitlines()
        ]
    status = git(path, "status", "--short", "--branch")
    branch = git(path, "branch", "--show-current")
    sha = git(path, "rev-parse", "HEAD")
    patch = git(
        path, "diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-color"
    )
    ensure(
        len(patch) < 155000,
        "Staged patch exceeds the review limit. Review in your editor.",
    )
    actions = []
    if p.get("writes") and branch:
        if title == "Staged patch" and patch:
            actions = [COMMIT]
        elif title == "Working tree" and "origin" in git(path, "remote").splitlines():
            actions = [FETCH]
            if "\n" not in status:
                actions.append(PULL)
            actions.append(PUSH)
    return [
        row(
            branch or "Detached HEAD",
            "Git",
            "Modified" if "\n" in status else "Clean",
            sha[:12],
            (
                (patch or "No staged changes.")
                if title == "Staged patch"
                else status + "\n\nHEAD    " + sha
            ),
            actions=actions,
            ref=(sha, branch, hashlib.sha256(patch.encode()).hexdigest()),
        )
    ]


def vpn_rows(p):
    data = output(
        [
            "/usr/bin/nmcli",
            "--terse",
            "--escape",
            "no",
            "--fields",
            "UUID,TYPE,ACTIVE,NAME",
            "connection",
            "show",
        ],
        "NetworkManager unavailable. Install nmcli and check your session.",
    )
    result = []
    for line in data.splitlines():
        parts = line.split(":", 3)
        if len(parts) != 4 or parts[1] not in ("vpn", "wireguard"):
            continue
        uuid, kind, active, name = parts
        ensure(re.fullmatch(r"[a-fA-F0-9-]{36}", uuid))
        action = DISC if active == "yes" else CONN
        result.append(
            row(
                name,
                kind,
                "Connected" if active == "yes" else "Inactive",
                "Host routing",
                uuid + "\nThis connection affects the entire workstation.",
                actions=[action] if p.get("writes") else [],
                ref=uuid,
            )
        )
    return result


def fingerprint(path):
    return hashlib.sha256(local(path)).hexdigest()


def script_rows(p):
    note = ("Review only. Launch from a host terminal after checking this digest."
            if platforms.FLATPAK else "Runs interactively as your local account. Inspect all dependencies.")
    ensure(
        fingerprint(p["path"]) == p["sha"],
        "Script changed. Inspect it and reimport to approve the new digest.",
    )
    return [
        row(
            Path(p["path"]).name,
            "Bash",
            arg or "No arguments",
            p["path"],
            f'{p["path"]} {arg}\n\nPinned SHA-256\n{p["sha"]}\n\n{note}',
            actions=[BASH] if not platforms.FLATPAK and p.get("writes") else [],
            ref=arg,
        )
        for arg in p["args"]
    ]


def load(p, title):
    return {
        MANUAL: lambda: read_manual(p["path"]),
        GIT: lambda: git_rows(p, title),
        SCRIPT: lambda: script_rows(p),
        VPN: lambda: vpn_rows(p),
    }[p["kind"]]()


def launch(cmd):
    ensure(not platforms.FLATPAK, "Host commands are disabled in Flatpak.")
    try:
        sp.Popen(
            ["/usr/bin/konsole", "--noclose", "-e", *cmd],
            stdin=sp.DEVNULL,
            stdout=sp.DEVNULL,
            stderr=sp.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        raise Problem(
            "Konsole could not be opened. Check your KDE installation."
        ) from None
    return "Handed off to Konsole. Check its output for the result. Locking does not end the terminal."


def perform(p, title, item, action):
    ensure(not platforms.FLATPAK, "Host commands are disabled in Flatpak.")
    ensure(
        p.get("writes") and not p.get("wg") and action in item["actions"],
        "Action unavailable.",
    )
    current = load(p, title)
    ensure(
        any(v["_ref"] == item["_ref"] and action in v["actions"] for v in current),
        "Local state changed. Refresh first.",
    )
    if action == BASH:
        return launch(
            [
                "/usr/bin/python3",
                "-I",
                "-B",
                str(RUNNER),
                p["path"],
                p["sha"],
                item["_ref"] or "",
            ]
        )
    if action in (CONN, DISC):
        return launch(
            [
                "/usr/bin/nmcli",
                "--ask",
                "connection",
                "up" if action == CONN else "down",
                "uuid",
                item["_ref"],
            ]
        )
    if action == VERIFY:
        return launch([GIT_BIN, "-C", p["path"], "verify-commit", item["_ref"]])
    sha, branch, _ = item["_ref"]
    if action == FETCH:
        return launch([GIT_BIN, "-C", p["path"], "fetch", "origin"])
    if action == PULL:
        return launch(
            [
                GIT_BIN,
                "-C",
                p["path"],
                "pull",
                "--ff-only",
                "--no-rebase",
                "origin",
                "refs/heads/" + branch,
            ]
        )
    if action == COMMIT:
        return launch([GIT_BIN, "-C", p["path"], "commit", "-S"])
    if action == PUSH:
        return launch(
            [GIT_BIN, "-C", p["path"], "push", "origin", sha + ":refs/heads/" + branch]
        )
    raise Problem("Action unavailable.")
