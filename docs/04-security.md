# Security and networking

In 1.2.0, run `flatpak run org.labconsole.LabConsole` with the desired app argument. The tables and notes below also cover host-only features. The Flatpak omits host commands and NetworkManager integration. File access is through the document portal, and SSH agent sharing is opt-in. The usual Flatpak data directory is `~/.var/app/org.labconsole.LabConsole/data/lab-console/`. See [the release review](lab-console-1.2.0-review.md) before downgrading.

## Choose a boundary

| Mode | Endpoint access | Consequence |
|---|---|---|
| Offline demo | Synthetic records only | No login, host task, vault entry or network request. |
| Standard vault, host profile | System routing and DNS | An existing machine VPN can carry these calls. NetworkManager controls affect the whole host. |
| Standard vault, private profile | In-process API or SSH client over the private helper | An explicit route for this connection. The rest of the application still has host network privileges. A terminal cannot silently use this route. |
| Private vault, `lab-console --private` | Only network profiles with an app peer and numeric peer endpoint, plus local manual reading | A separate vault and a Linux seccomp filter deny creation of IPv4/IPv6 stream, raw and sequenced-packet sockets and async ring setup. Git, shell handoff, runbooks and host VPN control are excluded. |

**Trust the machine that is typing and decrypting.** The app-private peer avoids installing a general route for other applications. A hostile OS, root process, compromised Qt library, local debugger with sufficient rights, screen recorder or keylogger can still obtain secrets. Use a separate trusted machine when the workstation itself must be treated as malicious.

The private filter is defense in depth against accidental direct TCP. It is not a full OS sandbox. UDP must remain available for WireGuard. Unix sockets, D-Bus, the desktop session, filesystem and already inherited descriptors are separate boundaries. Imported manuals, CA files, kubeconfigs, keys and SSH agent endpoints must be trusted local inputs. An automounted or network-backed path can involve another system service. Keep imports on local storage. Do not rely on this mode to contain hostile software or prevent all possible egress. Seccomp installation or the socket self-test failing stops private startup.

## Dedicated WireGuard setup

Add a **new peer** on your own VPN server. Give it its own keypair and tunnel address. Reusing an active NetworkManager peer on two clients can move the server’s endpoint and interrupt both clients. Restrict peer reachability with firewall policy on the network side. Configure only the subnets required for management.

The following is a template with documentation addresses. All keys and addresses are placeholders.

```ini
[Interface]
PrivateKey = REPLACE_WITH_NEW_CLIENT_PRIVATE_KEY
Address = 10.77.0.9/32
DNS = 10.77.0.1
MTU = 1380

[Peer]
PublicKey = REPLACE_WITH_SERVER_PUBLIC_KEY
Endpoint = 203.0.113.12:51820
AllowedIPs = 10.77.0.1/32, 192.0.2.110/32, 192.0.2.120/32
PersistentKeepalive = 25
```

1. Save a private configuration file with mode 0600. Set the server to route the unique peer address back to that peer. The actual DNS server and every destination must be reachable inside the allowed prefixes. Include any internal ingress IPs you use.
2. Select **Dedicated in-app WireGuard peer** and choose the file. The optional preshared key is supported. Single interface and single peer only. Use literal DNS IPs, CIDR addresses and a single peer port. No hooks, host route directives or duplicate settings. MTU 1280–1500. For the standard vault only, an endpoint name may use the host resolver. A numeric IP is required in private mode.
3. Save and open a read-only HTTPS resource. A verified response from the intended host tests the entire path. Seeing the profile in the vault only confirms import. The helper is brought up on first use and repeated identical peers share the same session.
4. Applications whose service hostname requires split DNS need the tunnel resolver. No automatic fallback to a host connection occurs after a private dial fails. Lock and reopen to restart a dead helper. Allow enough time for the previous helper to exit.
5. The encrypted vault stores a copy of the peer settings. Protect the original independently. Rotation requires provisioning new keys, replacing affected profiles and retiring the old server peer. The app does not import your existing NetworkManager secrets.

The helper uses standard WireGuard Go and gVisor’s userspace networking. The server sees a normal VPN peer. There is no system TUN interface, local HTTP or SOCKS proxy or exposed IPC listener. The helper receives secrets through an inherited Unix socket. It does listen on an ephemeral UDP socket, as required for WireGuard. Private API and SSH target names are handed to the tunnel network stack. The current transport exposes TCP streams to the client, not a general application UDP service.

## Vault and files

- The standard file is `$XDG_DATA_HOME/lab-console/connections.v1` and the private file is `$XDG_DATA_HOME/lab-console/wireguard.v1`. The usual base directory is `~/.local/share`. An adjacent advisory lock prevents two normal instances writing the same file.
- The vault uses scrypt with a random 16-byte salt, N=131072, r=8 and p=1. AES-256-GCM protects the serialized profiles. Saves use a random 12-byte nonce, authenticated format header, private temporary file, fsync and atomic replacement. The app disables ordinary core dumps at launch. There is no escrow, recovery phrase, rollback counter or password reset.
- The vault protects stored profiles. It does not encrypt source files, command output, the Git checkout, terminal scrollback, SSH agent state or original scripts. UI data, keys and file contents can be in process memory, swap or clipboard. Python cannot guarantee immediate zeroization. Locking drops the active model and disconnects private sessions. It cannot revoke already submitted requests or external terminals.
- Back up the locked files to protected storage. Restore only a known-good copy while the app is closed. Verify the old credentials are still valid. Never post vault contents, keys or tracebacks containing request bodies in support tickets.

## Authority by provider

- **Kubernetes.** Use narrowly scoped read credentials with `list` on the required collections. `get` on an object and its `pods/log` subresource is necessary for pod log inspection. Mutations need appropriate `get` and `patch` rights. Static inline credentials only. The client rejects executable login helpers, impersonation, insecure TLS, referenced key files and configured HTTP proxies. No Secret collection. A broad K3s admin credential remains broad even if the UI is read-only.
- **Argo CD.** Prefer API-scoped tokens when Argo must enforce roles or windows. Kubernetes permission to patch an Application can be very powerful and is independent of Argo API policy. Both sync paths omit prune and force flags and pin a single Git commit. Hooks, resource replacements and settings already present in Git can still have destructive effects. The `homelab-security` exclusion is a local safeguard, never a substitute for RBAC or admission controls.
- **Proxmox.** Use a dedicated API token limited to inventory and explicitly selected guests. Review effective token and user permissions. Guest controls only start, request a graceful shutdown or reboot. No raw stop or hypervisor power button. A task identifier means the server accepted a job.
- **SSH.** Verify a server’s fingerprint independently before adding it to OpenSSH known hosts. This app refuses unknown keys. Its embedded client requires an SSH agent and fixed inspection commands. Do not grant extra group privileges for Docker just to populate one view. Agent forwarding is disabled in the optional separate OpenSSH terminal.
- **TLS.** HTTP services require HTTPS with server certificate validation and TLS 1.2 or newer. A custom CA replaces the default trust roots for that connection. A client certificate option imports a chain and unencrypted PEM key file into the vault. Protect that original key. Redirects and host HTTP proxy environment settings are not followed. Paths, labels and configured endpoints must contain no secrets.
- **Actions.** Runbooks, repositories and host commands are trusted code. They run under your account and may ask for credentials. External commands can use their own configuration, proxies, logging, editor, Git hooks and network routes. Hash approval covers only the top-level runbook. It runs from the script’s directory via an anonymous sealed file descriptor. Scripts depending on a particular `$0` or `BASH_SOURCE` path require review.
- **Display.** There is no usage reporting or background analytics. Providers can return sensitive names, logs, commit content, errors or metadata. Treat screenshots and screen sharing as sensitive. The client does not guarantee redaction of arbitrary service responses.

## Failure behavior

Do not repeatedly press a write action after an ambiguous error. Inspect controller history, task logs or the actual target first. Kubernetes dry-run denial stops the real patch. Proxmox and Argo REST revalidation narrows but cannot eliminate concurrent change races. A profile flagged “Read failed” has no fresh state to act on. A profile marked “Read OK” can still have problems outside the selected collection.
