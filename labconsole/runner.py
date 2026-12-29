# SPDX-License-Identifier: GPL-3.0-or-later
"""Recheck the file in Konsole, then execute only the bytes hashed here."""
import hashlib
import os
import sys
import re
import fcntl


def run(path, sha, arg):
    if arg and not re.fullmatch(r"--[a-zA-Z0-9_-]+", arg):
        raise SystemExit("Unapproved argument")
    with open(path, "rb") as f:
        data = f.read(4 * 1024**2 + 1)
    if len(data) > 4 * 1024**2 or hashlib.sha256(data).hexdigest() != sha:
        raise SystemExit("Digest changed. Inspect and import the script again.")
    fd = os.memfd_create("lab-runbook", os.MFD_ALLOW_SEALING)
    with os.fdopen(fd, "wb", closefd=False) as file:
        file.write(data)
    fcntl.fcntl(
        fd,
        fcntl.F_ADD_SEALS,
        fcntl.F_SEAL_SHRINK
        | fcntl.F_SEAL_GROW
        | fcntl.F_SEAL_WRITE
        | fcntl.F_SEAL_SEAL,
    )
    os.set_inheritable(fd, True)
    os.chdir(os.path.dirname(path))
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS")
    }
    os.execve(
        "/usr/bin/bash",
        ["bash", "--noprofile", "--norc", f"/proc/self/fd/{fd}"]
        + ([arg] if arg else []),
        env,
    )


if __name__ == "__main__":
    run(*sys.argv[1:])
