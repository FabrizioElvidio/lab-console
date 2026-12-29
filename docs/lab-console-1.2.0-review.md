# Lab Console 1.2.0 · Interface and architecture review

28 December 2026 · Fedora KDE target · org.labconsole.LabConsole · x86_64 stable

## Start here

Use **Explore offline demo** to try navigation without opening your vault. Select **Services**, inspect Orchard, then return to the list. Switch off Proxmox VE under **Plugins**. Atlas now appears under **Disabled**. Select Atlas, turn Proxmox VE back on and open the service to load a view. Exit the demo to discard its service settings.

For a real connection, unlock or create a vault. Choose **Add service**, search for `k3s`, select **Kubernetes / GitOps**, name the connection and use **Browse** to choose a trusted kubeconfig with static inline credentials. Choose the context and a collection the identity is allowed to list. Leave actions off. Save, then open the new service to request that view. No credentials were shipped with this build.

## Design choices

The original architecture and early implementation decisions remain in `docs/01-initial-architecture.md` and `docs/02-implementation.md`. This review records the 1.2 changes separately. The comparison used public product guidance and interface examples. The QML components and icon paths are original.

| Reference | Interaction studied | Choice in Lab Console |
|---|---|---|
| [Termix plugins](https://docs.termix.site/guide/plugins/) and [hosts](https://docs.termix.site/guide/hosts/) | Switchable features, saved hosts and organization | Keep settings when switching off an adapter. Use groups and stars for connections. A disabled entry stays findable for recovery. |
| [Headlamp plugin management](https://headlamp.dev/blog/2023/09/18/plugin-management/) | A dedicated installed-plugin list | Show an enable switch, service count and Add button together. Filter by state or category. Keep scroll position when toggling. |
| [Home Assistant integrations](https://www.home-assistant.io/common-tasks/general/integrations/) | Search for an integration, configure an instance and group it | The type picker comes first. Multiple saved services can use one plugin. The second page only requests that type's settings. |
| [KDE navigation guidance](https://develop.kde.org/hig/layout_and_nav/) | Predictable navigation and a clear relationship between lists and details | Three fixed destinations, a compact sidebar and a resource inspector. Return to the same group, search and filter. Keep form actions visible during scrolling. |

A large cluster benefits from the denser list. A small collection is easy to recognize in grid view. Both use the same filtered data. **Refresh shown** and F5 use the filtered set of active connection IDs, including matches below the fold. A request never goes to excluded services through that control. Clearing filters restores **Refresh all**. **Read OK** refers to the last view inspected. Error and warning states have text as well as color.

## Appearance

**System** is the default. The monitor icon selects it on the unlock screen or in the sidebar. **Black when dark** maps the desktop dark preference to a pure black canvas. Light, Dark and Black can also be fixed manually. At compact widths, the appearance control opens from the icon above Lock.

| Input | Resolution |
|---|---|
| Fixed mode | Wins over desktop changes and persists across launches. |
| System with a desktop preference | The [Settings portal](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Settings.html) supplies `org.freedesktop.appearance/color-scheme`. 1 selects dark, 2 selects light. Listen for changes while running. |
| No preference or portal unavailable | Use [Qt style hints](https://doc.qt.io/qt-6/qstylehints.html), then the window palette. Watch both signals because palette updates can arrive later. |
| Dark presentation | Dark uses a blue-grey canvas. Black uses `#000000` with raised dark surfaces for separation. |

The app follows the light/dark setting. Its accent and spacing are internal design choices. Window decorations and portal dialogs retain desktop styling. Only appearance and layout preferences go to `$XDG_CONFIG_HOME/lab-console/display.ini`. They are shared between workspaces within that installation.

## Plugin and service boundaries

A plugin is a bundled service adapter. A service is a configured instance. A custom service stores a validated, local JSON definition with fixed HTTPS GET paths. All such definitions share the **Custom service** plugin switch. There is no executable extension store, remote asset loading or service discovery on startup.

| Plugin in this vault | Individual service | Result |
|---|---|---|
| On | On | Available to open, refresh or review an allowed action |
| On | Off | Retained under Disabled. Re-enable from its own menu |
| Off | Either | Hidden from Add service, saved entry marked Plugin off. Enable the plugin first |

Use **Plugins** for an entire type, or **Services → … → Disable service** for one target. The **Manage plugin** shortcut filters the list to its adapter. Switching on never initiates a read. No server account or token is revoked by switching off. These controls apply inside this client. They cannot cancel a request already sent or stop an external terminal.

### Implementation decisions

- `directory.py` supplies names, categories, icons, descriptions and aliases. `providers.py` and the provider modules own field schemas, credential validation, capabilities and network operations. QML shares one catalog across the picker and plugin manager.
- `session.py` checks availability before loading, planning and applying. A settings change waits for a quiet session, saves before publishing UI state and clears stale action proposals. Affected cached results and remembered views are cleared. Retiring the shared network object also means other private services may need to reconnect on their next read.
- A per-service edit preserves its ID, ordering, star and enabled flag. Credentials are excluded from the edit data. Saving requires re-entering any secrets, custom trust and tunnel settings. Reviewed actions reset to off. Removing a connection leaves its target and original files intact.
- The service browser and inspector share the same session worker system. Background responses carry a session generation. Lock drops the active state and ignores late replies. Results and logs remain local to the unlocked session. The inspector offers structured fields for simple pairs and a plain-text alternative.
- The standard Flatpak exposes 46 choices and 123 built-in views. The host build has 47 and 124, including NetworkManager. Counts include Custom service as a choice. Its user-defined views are excluded from the totals. A listed adapter can be read-only or cover part of an API. See `docs/03-providers.md` for the operation matrix.
- The [Flatpak bundle](https://docs.flatpak.org/en/latest/single-file-bundles.html) asks for Wayland and network access. No home or host filesystem grant, host shell bridge, global bus grant or automatic SSH agent sharing is added. Use the portal for selected files. SSH inspection requires opting into an agent and supplying verified host pins. Host terminals, Git writes, system VPN changes and executing runbooks require the host build. Use a trusted repository, as local Git configuration and filters can run code.
- Private mode uses a separate vault, dedicated WireGuard peers and a seccomp rule limiting direct TCP sockets. A compromised workstation can still observe secrets. Plugin switches share a process and provide no operating system isolation between adapters.

## Vault compatibility

Close the app and back up `~/.var/app/org.labconsole.LabConsole/data/lab-console/` privately before upgrading. Keep `connections.v1` and `wireguard.v1` separate. The original source available for this build was 1.0.0. The Flatpak packaging and sandbox-specific paths were reconstructed from 1.1 release information. The original 1.1.0 bundle was unavailable for a side-by-side upgrade test.

Opening a legacy list-format vault does not rewrite it. Switch settings are stored with the encrypted profiles. If a service or plugin is disabled, an encrypted schema 2 document preserves that policy. Older list-only readers are expected to reject that format. For rollback, close the app and restore the protected pre-upgrade copy. Do not overwrite your only working vault.

## Verification record


| Check | Result and extent |
|---|---|
| Host source | 45 Python tests passed on Linux with Qt 6.8.2 and PySide6 6.8.2.1. Go tunnel tests and desktop file validation passed. |
| Packaged application | 41 of the same tests ran against the assembled Flatpak files with Qt 6.11.3 and Kirigami 6.33. All passed. Host-specific cases were excluded. Both regular and private offline startup tests passed. |
| Appearance | Injected desktop preference changes through the typed Qt slot. Checked actual window pixels, fixed mode override, the Black when dark option, layout persistence and fallback order. |
| Service forms | Loaded all types in each standard catalog at 860 × 610. Exercised field focus on incomplete forms, failed saves, add, edit, service deletion, favorite persistence, group selection, filtered refresh, lock and reopen. |
| Access controls | Exercised plugin and instance switches, blocked direct selection, blocked refresh and creation, invalidation of pending actions, preserved credentials, busy refusal, failed vault writes, demo resets and re-enabling after unlock. |
| Protocols | Local TLS, SSH host pinning, real loopback WireGuard transport, mock Kubernetes, Argo and Proxmox responses, private-mode restrictions, PDF and local Git fixtures. No production cluster credentials or writes. |
| Visual checks | Reviewed offscreen Qt renders including list and grid, type picker, connection form, plugin manager, login, resource inspector and compact layout. Fixed overlapping control and detail layouts and retested switching forms rapidly. Seven screenshots from the packaged UI are in the source docs. |

These are overlapping suites. The renderer used the software backend on a Linux build host. The build environment permits neither a live Plasma session nor a nested desktop sandbox. D-Bus disconnection during portal discovery and a missing Fusion-specific Kirigami platform plugin in host tests were visible diagnostics. The preferences and fallback paths were exercised locally. A real Plasma theme event, Wayland compositor behavior, native portal file selection, distribution font scaling and screen reader behavior still need a Fedora session.

The local release build used the repository assembler, local pinned dependencies, Flatpak finish/export and a single-file bundle. The builder manifest was parsed separately. The test process loaded KDE runtime libraries from an extracted runtime alongside host system libraries. A complete sandboxed SDK rebuild with `make flatpak` and a live upgrade on the user's machine were outside this test environment.

### Quick desktop acceptance check

1. Launch the demo. In System mode, change the desktop between light and dark. Turn on **Black when dark**, switch again and confirm that the canvas goes black. Choose fixed Light and check that a desktop change leaves the app light.
2. Disable Proxmox VE under Plugins. Verify Atlas appears under Disabled and the type disappears from Add service. Re-enable, then disable Atlas individually. Changing the plugin off and on should leave Atlas individually disabled.
3. Filter to a group and use F5. Only entries in that result set should refresh. Narrow the window and check that the group filter moves beside search. Open a resource and compare Fields with Text.
4. To check the native file chooser without contacting a server, exit the demo, unlock the vault and add a local Markdown file under Manual. Lock and reopen. Remove that connection when done. The original file stays in place.
