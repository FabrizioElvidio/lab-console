# Lab Console 1.2.0

A native KDE workspace for clusters, servers, GitOps and self-hosted services. Browse saved connections, inspect resources and review actions from a single Kirigami window. No web view, analytics, online account or remote plugin installation.

[Release review and tests](docs/lab-console-1.2.0-review.md) · [First connection](#first-connection) · [Research](docs/00-research.md) · [Initial design](docs/01-initial-architecture.md) · [Implementation decisions](docs/02-implementation.md) · [Provider catalog](docs/03-providers.md) · [Security](docs/04-security.md) · [Extensions](docs/05-extensions.md)

![Services in Black with sample data](docs/fleet.png)

## Install or update on Fedora KDE

The local x86_64 Flatpak uses Wayland and KDE Platform 6.11. The bundle is unsigned. Compare the digest with the release checksum before installing. The runtime can be installed from Flathub. Use the same installation scope as your existing copy to avoid duplicate menu entries. Close Lab Console first and back up the encrypted directory `~/.var/app/org.labconsole.LabConsole/data/lab-console/` if it exists. Keep its permissions private. See the [vault migration note](docs/lab-console-1.2.0-review.md#vault-compatibility) before changing plugin settings.

```bash
cd ~/Downloads
sha256sum lab-console-1.2.0-x86_64.flatpak
flatpak install --user --or-update ./lab-console-1.2.0-x86_64.flatpak
flatpak run --user org.labconsole.LabConsole
```

For an existing system install, replace both occurrences of `--user` with `--system`. You can check the installation with `flatpak info org.labconsole.LabConsole`. The stable app ID is unchanged. This is a local bundle with manual updates. To remove a per-user copy, run `flatpak uninstall --user org.labconsole.LabConsole`. Keep data unless you intend to delete the vaults.

```bash
flatpak run --user org.labconsole.LabConsole --demo
flatpak run --user org.labconsole.LabConsole --self-test
flatpak run --user org.labconsole.LabConsole --private
```

The commands above are independent. The demo uses local fixtures and the self-test exits after checking sample views. Private mode opens a separate vault for WireGuard-only network connections and local manuals. Read the [security boundary](docs/04-security.md) before importing keys.

## Appearance

Choose **System** (monitor), **Light**, **Dark** or **Black** at the bottom of the navigation bar or on the unlock screen. In compact mode click the appearance icon above Lock. System follows the desktop light/dark preference. Enable **Black when dark** to make its dark background pure black. A fixed mode stays in effect across launches until you choose System again. Window decorations and file dialogs belong to the desktop.

## First connection

1. Try **Explore offline demo**. Select **Orchard** and change the collection, or open **Needs review** and inspect **Signals**. Sample data is fictional. Changes to demo services and plugins reset on exit.
2. Exit the demo and unlock or create a vault with a unique passphrase of at least 12 characters. Back up the locked files. There is no recovery account.
3. Choose **Add service**. Search by service type or alias, such as `k3s`, or select a category. Choose the plugin, enter a service name and optionally group it. The form only shows settings relevant to that type. Use **Advanced settings** for trust, WireGuard and reviewed actions where supported.
4. Save the service. Opening it makes the first request. Select a collection, search by name or details, then select an item to inspect it. Use **Refresh** to read current data. A green indicator only covers the last collection read.
5. On **Services**, switch between list and grid, star frequent connections, filter by group or see **Needs review** and **Disabled**. **Refresh all** reads a view per enabled service. With a search, group or filter applied, **Refresh shown** and F5 only read matching enabled connections. Activity and resource results last only for the unlocked session.
6. **… → Edit service** replaces the connection on a successful save. Re-enter secrets and reselect any trusted CA, client certificate and WireGuard file. Actions default to off each time. **Remove service** removes the saved entry from the vault. The target stays running.
7. Use **Ctrl+N** to add, **Ctrl+K** to search, **F5** to refresh, **Esc** to go back and **Ctrl+L** to lock. The vault locks after about 15 minutes without keyboard, button, touch or wheel input in the main window.

![Find the type of service](docs/Lab-Console-Catalog.png)

![Kubernetes setup and optional advanced settings](docs/Lab-Console-Add.png)

## Enable or disable a plugin

Open **Plugins**, search by name, or filter by category and state. Use the switch on the right. **Add** opens the form for an enabled type. Turning off a plugin affects every service of that type in the current vault. Saved settings stay encrypted. Use **Services → … → Disable service** for just one connection. Under **Disabled**, a service with its plugin off takes you back to the plugin switch. Enabling a plugin does not override an individual service's off switch. Open or refresh to reconnect.

The application ships with its adapters. **Custom service** accepts a local JSON definition for a limited read-only HTTPS view. Review [the manifest format](docs/05-extensions.md). Untrusted executable plugins cannot be installed from the catalog.

![Plugin manager with Proxmox switched off](docs/Lab-Console-Plugins.png)

## Flatpak and host capabilities

The Flatpak exposes 46 service types in a standard vault. The NetworkManager provider, Git writes, Konsole and running host scripts require the host build. The Flatpak can inspect a trusted repository, read a manual, inspect pinned scripts and use supported network actions such as Argo API sync after review. Use **Browse** for file access. SSH inspection requires a selected verified `known_hosts` file and an agent. If you trust the app and its inputs with your agent, start that session with `flatpak run --user --socket=ssh-auth org.labconsole.LabConsole`. This grants access to the agent for the duration of that launch.


## Connect an existing K3s and Proxmox homelab

The examples below use placeholder hosts. No endpoint, credential, cluster name or script is preloaded into the application.

| Connection | Settings | Check first |
|---|---|---|
| K3s | Kubernetes / GitOps, trusted `~/.kube/config`, context `example`, leave namespace blank for all permitted namespaces | A scoped kubeconfig is preferable to the admin file. Confirm the trusted API is `https://192.0.2.120:6443`. Check Nodes, Pods and Volume claims. |
| Argo through Kubernetes | A second connection for the same context, namespace `argocd`, first view **Argo CD · Applications** | Inspect application health and revision, **Projects** for project restrictions and **ApplicationSets** for controller ownership. An ApplicationSet and an Application have different resource types. |
| Argo through the server | Argo CD API, verified private ingress base URL, narrow bearer token | Prefer this path for sync actions where Argo RBAC or sync windows govern deployments. Check the target Git SHA. |
| Proxmox | Proxmox VE, `https://<certificate-name>:8006`, trusted cluster CA and `user@realm!tokenid=secret` | Verify the name resolves to the intended host at `192.0.2.110`. Use an IP URL only when the certificate covers that IP. Inspect Guests and Hosts first. |
| Radxa or VM | SSH server, hostname or IPv4 address with optional port, username, SSH agent, known host pin | Check System and Filesystems. The app has no implicit ProxyJump. Use a routable address or app peer. |
| GitOps repository | Git repository, `~/homelab-k3s` | Inspect the working tree and history. Use your existing signing configuration. Review `origin` before any network operation. |
| Operator manual | Manual, your latest English Markdown or PDF | Search section text. PDF mode extracts text by page. Markdown code blocks and links are inert. |
| Local startup (host build) | Bash runbook, verified startup script from your current manual, e.g. `start-homelab.sh` **if that is the version on disk** | Register only switches supported by your copy, for example `--check --verify --start`. Each becomes a separate menu item. |
| Local shutdown (host build) | Bash runbook, your reviewed shutdown script | Copy the actual supported switches from the script. Keep cluster shutdown, host reboot and host poweroff separate. The application does not guess or combine flags. |

Use the host build and **standard** workspace for local scripts, Git, SSH terminals and NetworkManager. With the workstation’s own VPN, those processes use the workstation route. A private peer in this app does not give a Konsole process, Git remote or runbook that route.

For a cold start, let the existing script unlock encrypted storage and start the storage guest before the K3s guests. Its terminal handles the passphrase. Check fresh leases and the API with the script’s verification mode, then inspect actual application pods, claims, GitOps status and HTTPS. A page returning 200 does not prove login or file I/O. Use the existing ordered shutdown runbook for cluster maintenance. The per-guest Proxmox actions have no knowledge of storage dependencies, quorum or encryption.

![Inspecting a sample node](docs/cluster.png)

### AI infrastructure

Use a namespace-scoped view for `ai-model` deployments and quotas, a second for `ai-control`, and a third for `ai-gateway`. Inspect the `pc-wake-guard` application, project and admission policy/binding in their respective views. A sleeping runtime with zero desired replicas is expected. Lab Console does not override scaling policy, issue model calls, retry paid tasks, discard a workspace or change a paused agent. It has no Paperclip-specific administration adapter. A Bifrost connection lists visible model metadata only. Avoid adding production inference keys to a general-purpose dashboard.

### Action review

Writes default off. On write-enabled profiles choose a row, read the operation summary and proceed deliberately. Kubernetes patches use resource identity, a resource version and an API dry run. The dedicated Argo API path rechecks state and submits to the Argo server. SSH commands for listing services and reading host state execute immediately when the corresponding view is requested. Pod logs have a separate review step even in read-only mode. In the host build, shell, Git and runbook handoffs use Konsole so you can inspect prompts and exit status. Check the receiving service before retrying after timeouts.

## Build and test from source

The source archive includes Go modules under `tunnel/vendor`, version locks, notices and test fixtures. It does not contain a prebuilt executable. Use Fedora 44 or another distribution with Go 1.26+, Python 3.11+, PySide6 6.8+, Kirigami 6 and the listed distro packages. Building the helper needs no network. Tests use loopback sockets.

```bash
sudo dnf install golang make rpm-build desktop-file-utils openssl \
  python3-pyside6 python3-paramiko python3-pyyaml python3-cryptography \
  kf6-kirigami kf6-qqc2-desktop-style qt6-qtdeclarative qt6-qtsvg \
  breeze-icon-theme libseccomp git-core openssh-clients konsole
tar xf lab-console-1.2.0.tar.gz
cd lab-console-1.2.0
GOTOOLCHAIN=local GOPROXY=off make check
make demo
```

To build a Flatpak, install Flatpak and flatpak-builder, configure Flathub and install the matching runtime and SDK. The first build downloads the pinned build inputs.

```bash
flatpak install --user flathub org.kde.Platform//6.11 org.kde.Sdk//6.11
make flatpak
```

The x86_64 bundle appears in `dist/`. The builder manifest pins the Go toolchain, Git and Python packages. Qt comes from the KDE runtime. For a host RPM with distribution PySide6, run `make source`, put the resulting tarball into `~/rpmbuild/SOURCES/`, then run `rpmbuild -ba packaging/lab-console.spec`. The two editions have separate application storage by default.

## License

New application code is GPL-3.0-or-later. See [LICENSE](LICENSE). Vendored dependencies retain their respective licenses. See [licenses](licenses) and the original source headers. The separate upstream archive contains the Git, PySide/Shiboken and Paramiko sources for the Flatpak. Other wheel sources and versions are identified in the manifest and package metadata. This is an independent application with no affiliation to the projects it connects to.
