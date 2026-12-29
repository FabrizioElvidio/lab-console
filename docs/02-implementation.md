# 02 · Decisions made during implementation

> Historical 1.0 design and verification record. See [the 1.2.0 review](lab-console-1.2.0-review.md) for the current interface, packaging and test scope.

Read [01](01-initial-architecture.md) for the architecture recorded before development. These decisions arose while coding and testing the application.

| Problem observed | Decision and consequence |
|---|---|
| A Kubernetes reader can be allowed to list applications in one namespace but denied node access. | Each profile can start at a chosen collection. Namespace scope applies to namespaced calls. Cluster-scoped views still require explicit rights. |
| Reading an Argo CR and calling the Argo API enforce different authorities. | Expose both paths. The review identifies the target and warns about Kubernetes patch rights. A sync pins a single Git revision. Multi-source and chart sync are excluded. `homelab-security` remains view-only in both Argo paths. |
| An object can be replaced while its confirmation dialog is open. | Re-fetch identity and version. Kubernetes uses a server dry run and conditional merge patch. Proxmox and Argo REST recheck immediately before the action. Those two APIs still have a race between read and submission. |
| The host has useful lifecycle scripts with their own ordering and confirmations. | Store path, hash and separate allowed flags. Verify the bytes in the launched terminal and execute a sealed in-memory copy with stdin available. Do not copy secrets into a script or the terminal command line. |
| A process-global Qt event filter crashed while Qt built accessible objects in the test runtime. | Move input tracking to the main window. Exercise the real demo, editor, confirmation and lock paths using mouse events. |
| Desktop style, fonts and layout sizing vary. | Bind inventory delegates to an explicitly named view, use native controls, give the result columns stable sizes and allow the content panes to scroll. |
| A system WireGuard interface would grant a route to other programs. A loopback SOCKS port would be another local trust boundary. | The private helper accepts a configuration via an inherited Unix socket pair. Each TCP stream gets a separate descriptor passed with SCM_RIGHTS. No local proxy port or system route. A shared peer key is reused only for identical settings. |
| The official WireGuard Linux implementation can request a route monitor unavailable in a restricted environment. | Wrap its ordinary datagram bind through the public connection interface. Run a userspace TCP/IP stack. There is no dependency on TUN, kernel route administration or a private DNS listener. |
| A successful echo hid an HTTPS shutdown bug. | A short TLS response lost its final bytes if the proxy closed both ends when the first copy finished. Forward half-closes and allow a bounded drain. Regression test the packaged helper against a real second peer, an HTTPS server and a forced helper exit. |
| A per-profile route is a code-level promise. | Offer a separate `--private` mode with its own vault and a seccomp filter installed before Qt. Require numeric peer endpoints and remove local command providers. This only constrains a subset of networking operations. See [security](04-security.md). |
| Server-specific extensions need to be useful without acquiring the user’s session. | Use the same versioned GET projection engine for built-ins and custom definitions. The custom manifest cannot register an action, host, token source, code module or request body. |
| The user prefers Flatpak and also wants to use host PySide6, Git, SSH, Konsole and existing scripts. | Ship a distro-linked RPM and a source RPM. Defer a separate restricted Flatpak. Granting a general host-command bridge would obscure the security boundary. |
| Rust was optional and the bindings are Python. | Keep code that handles profiles, API formats and UI in Python. Use upstream WireGuard Go and gVisor for the packet path. A Rust layer here would add another compiler and interface without replacing either requirement. |

## Ownership map

| Path | Responsibility |
|---|---|
| `main.py`, `labconsole/qml/` | QApplication, Kirigami window, profile editor, tables, details, confirmations |
| `labconsole/session.py` | Vault state, activity, search, worker dispatch and rejecting obsolete results |
| `labconsole/security.py`, `isolation.py` | Local storage and validation, private-mode syscall filter |
| `labconsole/providers.py`, `catalog.py`, `model.py` | Connection forms, capability dispatch, safe field projection and plugin format |
| `labconsole/cluster.py` | Kubernetes API groups, controller-specific interpretation and conditional actions |
| `labconsole/servers.py` | Proxmox reads and guest actions, agent-authenticated SSH and SFTP listing |
| `labconsole/localtools.py`, `runner.py` | Manual extraction, Git, host VPN, terminal and pinned runbooks |
| `labconsole/transport.py`, `tunnel/` | HTTPS, client authentication, session routes, private WireGuard helper |
| `tests/`, `tunnel/*_test.go` | Isolated protocol, transport, fixture and UI tests |
| `packaging/` | Desktop actions, AppStream metadata, launcher and RPM recipe |

## Operation lifecycle

A connection selection schedules a worker for one collection. The provider returns a list of projected rows. The controller keeps internal references away from the QML row model. A reviewed action is bound to the selected object in Python. Navigation cancels the proposal. Accepted requests are reported as submissions, and a fresh read is required to see controller progress. Lock invalidates outstanding results. A job that already reached a server can still finish.

## Future work

1. Test the RPM on fresh Fedora KDE 44 and 45 machines, including a real user session, NetworkManager, KWallet interactions from other programs and display scaling. Establish a signed distribution channel before unattended rollout.
2. Run opt-in compatibility suites against pinned upstream service releases. Extend pagination, API discovery and capabilities for services whose responses vary. Add a dedicated conflict and diff viewer for reconciliation.
3. Add richer event timelines and graphs, streaming logs with redaction, SSH transfers, restore verification and a full-fidelity PDF viewer. Current logs are bounded and PDF display is text-only.
4. Evaluate a separate Flatpak limited to API profiles and document portals, with no arbitrary host process execution. A private peer still needs the desktop to protect decrypted data.
5. Seek independent review of the credential boundary and release supply chain. Maintain vendored wireguard-go, gVisor and Go toolchain updates separately from Fedora library updates.
