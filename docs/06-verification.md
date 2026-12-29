# Verification record · Lab Console 1.0.0

> Historical 1.0 design and verification record. See [the 1.2.0 review](lab-console-1.2.0-review.md) for the current interface, packaging and test scope.

## What ran

Build and tests ran on an isolated Debian 13 x86-64 runner using distribution packages for Qt 6.8.2, PySide6 6.8.2.1, Kirigami 6, Python 3.13.5, Paramiko 3.5.1, cryptography 43.0.0 and PyYAML 6.0.2. Go 1.26.12 built the helper with CGO disabled. RPM tooling was 4.20.1. The Qt offscreen software renderer used Fusion. Kirigami reports a missing style-specific platform plugin for Fusion. The window and controls rendered, and the tests check for QML diagnostics.

`make check` passed 28 Python tests, the Go userspace peer test and desktop entry validation. The separate Go fixture is invoked by Python with a private test configuration. It is skipped in a standalone Go run. The test target removes the test-only peer executable on exit.

| Evidence level | Path and result | Limit |
|---|---|---|
| Actual UI | QQmlApplicationEngine created a QQuickWindow. Mouse clicks opened the demo, selected rows, changed views, filtered the list, created and reopened a vault, added a Markdown profile, reviewed an action and locked. Session state ignored a late worker result. | Offscreen platform, not the user’s compositor or keyboard layout. |
| Actual files and crypto | Vault round-trip, concurrent lock, 0600 permissions, nonce variability, wrong password and tamper rejection. Markdown fence handling and text extraction from a locally generated PDF. | No independent cryptographic audit, no OCR or complex PDF visual rendering. |
| Actual network and crypto | Two userspace WireGuard peers exchanged TCP data over local UDP. The Python transport passed its socket descriptor to the real helper, verified an ephemeral certificate and read HTTPS through the second peer under the private socket filter. Off-prefix addresses, direct TCP attempts and a killed tunnel failed closed. | No offsite NAT, tunnel DNS, MTU discovery, Wi-Fi roaming or real VPN gateway tested. |
| Actual SSH protocol | Paramiko client and server negotiated SSH with generated keys on a local socket pair. The mock agent supplied the key and the fixture returned command output. | No production host keys, SSH agent daemon, SFTP server or interactive terminal used. |
| Actual repository and script | Temporary Git history, local status, branch and staged diff. Command builder checked reviewed SHA and stale index refusal. The terminal-side runner executed a harmless script, then rejected changed content. | No remote push, signing prompt, real runbook or VM shutdown. |
| HTTPS fixtures | Loopback TLS server exercised certificate trust, hostname mismatch, client certificate loading, no redirects, exact health paths, a Nextcloud response, Argo via Kubernetes and VE task requests. Denial and stale-object tests stopped writes. | Protocol fixtures are deliberately small. They do not model an entire control plane, RBAC system, hypervisor or server version. |
| Provider fixtures | Projection of all registered read templates and Kubernetes groups. Tests exercised direct Argo API, Flux, restart exclusions, pagination, a monitoring alert, NetworkManager command arguments, schema rejection and a custom extension. | No claim that every service version or authentication mode was tested. First-page APIs and status conventions can differ. |
| Packaging | Source and binary RPM creation from vendored source with no download during the Go build, dependency list, desktop entry and digest inspection. | Build dependencies were supplied separately on the runner. No Fedora DNF transaction, COPR publication, package signing or clean Plasma VM was performed. |

## Reproduce

See [README](../README.md) for the install and build commands. Run `make check` in a clean source tree. No Kubernetes context, SSH identity, browser session, user token or homelab connection is needed. The test suite creates local temporary keys and a test repository. Run it in an isolated development account for reproducible results.

## First-use checks on a real installation

1. Open `lab-console --demo`. Verify navigation, keyboard focus, readable icons and scaling. Leave it before entering credentials.
2. Save a manual and a read-only service. Lock and reopen. Confirm no request appears until you choose a connection or refresh.
3. Start with one scoped API account. Compare the selected namespace, guest list or application revision with the service’s own UI. A denied collection must be visible as failed.
4. For a dedicated peer test, first use one non-sensitive internal HTTPS endpoint. Confirm the peer handshake on your gateway and that the workstation’s ordinary route table stays unchanged. Stop the remote test peer and verify failure without direct fallback.
5. Exercise a write only in a disposable environment. Review the target, operation and permissions. Observe completion in the upstream service. For scripts, start with the actual script’s harmless check option.

No production system was contacted and no live agent, script, VPN, SSH credential or cluster was reconfigured during these tests.
