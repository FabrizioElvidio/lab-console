# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional TCP isolation for the private workspace. Applied before starting Qt."""
import ctypes as C
import errno
import ipaddress
import socket
from .security import Problem


class Compare(C.Structure):
    _fields_ = [
        ("arg", C.c_uint),
        ("op", C.c_int),
        ("a", C.c_uint64),
        ("b", C.c_uint64),
    ]


def restrict_sockets():
    # libseccomp public C API. Require synchronization across existing threads.
    lib = C.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = C.c_void_p
    lib.seccomp_init.argtypes = [C.c_uint32]
    lib.seccomp_attr_set.argtypes = [C.c_void_p, C.c_int, C.c_uint32]
    lib.seccomp_rule_add_array.argtypes = [
        C.c_void_p,
        C.c_uint32,
        C.c_int,
        C.c_uint,
        C.POINTER(Compare),
    ]
    lib.seccomp_syscall_resolve_name.argtypes = [C.c_char_p]
    lib.seccomp_load.argtypes = [C.c_void_p]
    lib.seccomp_release.argtypes = [C.c_void_p]
    lib.seccomp_release.restype = None
    allow = 0x7FFF0000
    deny = 0x00050000 | errno.EPERM
    ctx = lib.seccomp_init(allow)
    if not ctx:
        raise Problem("Socket isolation unavailable.")

    def check(code):
        if code != 0:
            raise Problem("Private socket isolation failed. No vault was opened.")

    try:
        # SCMP_FLTATR_CTL_TSYNC. SCMP_CMP_EQ=4, SCMP_CMP_MASKED_EQ=7.
        check(lib.seccomp_attr_set(ctx, 4, 1))
        syscall = lib.seccomp_syscall_resolve_name(b"socket")
        for family in (socket.AF_INET, socket.AF_INET6):
            for kind in (socket.SOCK_STREAM, socket.SOCK_RAW, socket.SOCK_SEQPACKET):
                rules = (Compare * 2)(
                    Compare(0, 4, family, 0), Compare(1, 7, 0xF, kind)
                )
                check(lib.seccomp_rule_add_array(ctx, deny, syscall, 2, rules))
        # No async ring is needed for either the Python client or Go UDP helper.
        check(
            lib.seccomp_rule_add_array(
                ctx, deny, lib.seccomp_syscall_resolve_name(b"io_uring_setup"), 0, None
            )
        )
        check(lib.seccomp_load(ctx))
    finally:
        lib.seccomp_release(ctx)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
            raise Problem("Isolation self-test failed.")
    except PermissionError:
        pass


def private_profile(p):
    from .localtools import MANUAL, LOCAL_VIEWS

    if p["kind"] == MANUAL:
        return
    if p["kind"] in LOCAL_VIEWS or not p.get("wg"):
        raise Problem(
            "This workspace requires an app-only peer. Host tools are disabled."
        )
    try:
        ipaddress.ip_address(p["wg"]["Endpoint"].rsplit(":", 1)[0].strip("[]"))
    except ValueError:
        raise Problem(
            "Private mode requires a numeric public peer IP to avoid host DNS."
        )
