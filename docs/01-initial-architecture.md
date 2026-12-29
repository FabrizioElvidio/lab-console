# 01 · Initial architecture decisions

> Historical 1.0 design and verification record. See [the 1.2.0 review](lab-console-1.2.0-review.md) for the current interface, packaging and test scope.

Recorded before writing the application. This document states design intent. The implementation record and acceptance results describe what shipped.

## Product boundary

Lab Console is a local KDE workstation application for people who run more than one kind of infrastructure. One encrypted workspace contains named connections, each with a provider and an explicit route. No service is installed on a cluster. No central account, remote catalog, usage report, discovery sweep, or hosted control plane. Network operations target configured endpoints. Start with an offline training workspace.

## Decisions at the start

1. **Native desktop.** Use distribution PySide6, Qt Quick Controls and Kirigami 6 with KDE icons and palettes. Use Python for presentation logic and API translation. Rust was a candidate for performance-sensitive components. For the only required packet-processing component use Go to call the official WireGuard Go implementation with its userspace network stack. Avoid an embedded browser and a second Qt distribution.
2. **Profiles and views.** Give each endpoint several named resource collections with a shared search, status, detail and action model. Keep the Kubernetes API independent of a particular reconciler. Treat Argo CD, Flux and Fleet as consumers of cluster resources. Keep Git history and working copies distinct from reconciled state.
3. **No permanent superuser daemon.** Network reads go to documented APIs. Keep operating-system administration with trusted local programs, including SSH, Git and the owner's existing lifecycle scripts. Require separate opt-in for writes, bind an action to the reviewed target and revalidate it. Preserve all runbook safety checks and shutdown order. No automatic retries of writes.
4. **Extension model.** Allow private service definitions as bounded declarative data. No arbitrary Python imports, QML, shell commands, callback URLs or writes from third parties. Privileged provider changes belong in reviewed application code. Prefer structured responses to arbitrary HTML.
5. **At rest.** Use established password-based key derivation and authenticated encryption. Keep credentials out of argv, URLs, logs and field lists. Rely on filesystem permissions and an explicit lock. Separate encrypted profiles from the user's existing Git repositories, manuals and credential files.
6. **Network boundary.** Support host routing and a separate application-private WireGuard route. A peer and address must be provisioned for the app. Preserve TLS and SSH identity checking over either route. Private mode must fail closed if the tunnel dies. Host commands cannot silently inherit a private route. A compromised workstation can still read process memory or capture keyboard input. This cannot make a hostile operating system trustworthy.
7. **Packaging.** Deliver an ordinary managed package with source, license, tests and documented dependencies. A full desktop build needs trusted local tools. Do not silently grant a Flatpak general host execution. Evaluate whether the restricted client can be packaged separately.
8. **Testing.** Exercise the actual QML engine, profile safety, malformed responses, action plans, transport isolation, and real disposable services wherever possible. Use synthetic data, ephemeral keys and loopback fixtures. No production tests, cloud accounts or paid calls.

## Data flow

A user selects a stored connection. A worker reads a collection through its provider. The transport selects the profile route and authenticates the server. Providers project results to display fields, retaining only enough metadata for explicit operations. The GUI discards obsolete responses after a profile change or lock. A separate path presents a proposed action before execution. The activity list is session-local.

## Acceptance criteria

A fresh installation can run offline, create a password-protected workspace, attach heterogeneous endpoints, inspect resources without an agent, use a second GitOps implementation, read a manual, inspect a local repository and run a pinned lifecycle script. A user can restrict a supported connection to a private peer without changing the host's route table. A failed operation is visible. An unavailable integration cannot appear healthy. Every integration must state its real scope.
