# SPDX-License-Identifier: GPL-3.0-or-later
"""Qt session controller. Worker results carry a generation, never a UI callback."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
from pathlib import Path
import socket
import ssl
import time
from PySide6.QtCore import QObject, Signal, Slot, Property, Qt, QUrl, QTimer, QEvent
from .isolation import private_profile
from .security import Problem, Vault
from .transport import Network
from . import demo, providers as pr, directory
from .model import clean, ensure, row


def message(exc):
    if isinstance(exc, Problem):
        return str(exc)
    if isinstance(exc, ssl.SSLCertVerificationError):
        return "Certificate check failed. Verify the hostname, server chain and CA."
    if isinstance(exc, ssl.SSLError):
        return "TLS failed. Check certificate and private key format."
    if isinstance(exc, socket.gaierror):
        return "Name resolution failed. Check DNS and routing."
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "Connection timed out. Check the route and service."
    if isinstance(exc, OSError):
        return "I/O failed. Check address, access permissions and connectivity."
    return (
        "Could not read this input or service response. Check format and API version."
    )


def clock():
    return datetime.now().astimezone().strftime("%H:%M:%S")


def run_read(p, view, net):
    try:
        values = pr.load(p, view, net)
        return values, ""
    except Exception as exc:
        return [], message(exc)


class Session(QObject):
    changed = Signal()
    finished = Signal(int, str, object)
    alert = Signal(str, str)
    saved = Signal()
    locked = Signal()
    viewChanged = Signal()

    def __init__(self, path=None, private=False):
        super().__init__()
        self.pool = ThreadPoolExecutor(max_workers=5, thread_name_prefix="lab")
        self.finished.connect(self.receive, Qt.ConnectionType.QueuedConnection)
        home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        self.private = private
        self.vault = Vault(
            path
            or home / "lab-console" / ("wireguard.v1" if private else "connections.v1")
        )
        self.generation = 0
        self.jobs = {}
        self.network = Network()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.idle)
        self.timer.start(15000)
        self.reset()

    def reset(self):
        self.mode = "locked"
        self.disabled = set()
        self.page = "overview"
        self.selected = "-"
        self.view = ""
        self.profiles = []
        self.cache = {}
        self.last = {}
        self.busy = set()
        self.events = []
        self.proposal = None
        self.error = ""
        self.touch = time.monotonic()

    def eventFilter(self, obj, ev):
        if ev.type() in (
            QEvent.KeyPress,
            QEvent.MouseButtonPress,
            QEvent.Wheel,
            QEvent.TouchBegin,
        ):
            self.touch = time.monotonic()
        return False

    def idle(self):
        if self.mode == "vault" and time.monotonic() - self.touch >= 900:
            self.lock()

    def invalidate(self):
        self.generation += 1
        old = self.network
        old.retire()
        for job in self.jobs.values():
            job.cancel()
        self.jobs.clear()
        self.network = Network()
        self.pool.submit(old.close)
        self.busy.clear()
        self.proposal = None

    def lock(self):
        self.invalidate()
        self.vault.close()
        self.reset()
        self.locked.emit()
        self.changed.emit()

    def shutdown(self):
        self.timer.stop()
        self.lock()
        self.pool.shutdown(wait=False)

    def profile(self, key):
        match = next((x for x in self.profiles if x["id"] == key), None)
        ensure(match, "Connection unavailable.")
        return match

    @staticmethod
    def collections(p):
        return p.get("demo") or pr.views(p)

    def log(self, subject, note, status, tone="neutral"):
        self.events.insert(
            0, row(subject, "Activity", status, note, clock() + "\n" + note, tone=tone)
        )
        self.events = self.events[:150]

    def rows(self):
        if self.page == "activity":
            return self.events
        return self.cache.get((self.selected, self.view), ([], "", ""))[0]

    @Property("QVariantList", constant=True)
    def kinds(self):
        return [
            k
            for k in pr.KINDS
            if pr.available(k) and (not self.private or k not in pr.lt.LOCAL_VIEWS or k == pr.lt.MANUAL)
        ]

    def active(self, p):
        return p["kind"] not in self.disabled and p.get("enabled", True)

    def accessible(self, key):
        p = self.profile(key)
        ensure(self.active(p), "Enable this service and its plugin first.")
        return p

    @Property("QVariantList", notify=changed)
    def plugins(self):
        return [
            dict(directory.describe(kind), enabled=kind not in self.disabled,
                 count=sum(1 for p in self.profiles if p["kind"] == kind))
            for kind in self.kinds
        ]

    def change_setting(self, cmd, d):
        ensure(not self.busy, "Wait for the current operation to finish.")
        disabled = set(self.disabled)
        profiles = list(self.profiles)
        if cmd == "plugin":
            kind = d["kind"]
            ensure(kind in self.kinds and type(d["enabled"]) is bool)
            (disabled.discard if d["enabled"] else disabled.add)(kind)
            affected = [p["id"] for p in profiles if p["kind"] == kind]
            label = kind
        else:
            p = self.profile(d["key"])
            field = "starred" if cmd == "star" else "enabled"
            ensure(type(d[field]) is bool)
            profiles[profiles.index(p)] = dict(p, **{field: d[field]})
            affected = [p["id"]]
            label = p["label"]
        if self.mode == "vault":
            self.vault.save(profiles, disabled)
        self.disabled, self.profiles = disabled, profiles
        self.proposal = None
        if cmd != "star":
            # Retire shared routes rather than keeping a hidden plugin alive.
            if affected:
                self.invalidate()
            self.cache = {k: v for k, v in self.cache.items() if k[0] not in affected}
            for key in affected:
                self.last.pop(key, None)
            self.log(label, "Plugin" if cmd == "plugin" else "Service",
                     "Enabled" if d["enabled"] else "Disabled")
            if self.selected in affected:
                self.select("overview")

    @Slot(str, result="QVariantMap")
    def schema(self, kind):
        spec = pr.form(kind)
        spec["views"] = (
            pr.views({"kind": kind}) if kind in pr.KINDS and kind != pr.PLUGIN else []
        )
        return spec

    @Slot(QUrl, result=str)
    def filename(self, url):
        return url.toLocalFile()

    @Slot(str, result="QVariantMap")
    def editData(self, key):
        if self.mode != "vault" or not key:
            return {}
        p = self.profile(key)
        address = p.get("url", "")
        if p["kind"] == pr.SSH:
            address = p["host"] + ":" + str(p["port"])
        return dict(
            label=p["label"],
            group=p.get("group", ""),
            kind=p["kind"],
            address=address,
            file=p.get("path", ""),
            args=" ".join(p.get("args", [])),
            namespace=p.get("namespace", ""),
            context=p.get("context", ""),
            user=p.get("user", ""),
            preferred=p.get("preferred", ""),
            private=bool(p.get("wg")),
        )

    @Slot(int, result=str)
    def details(self, index):
        rows = self.rows()
        return rows[index]["detail"] if 0 <= index < len(rows) else ""

    @Slot(int, result="QVariantList")
    def detailFields(self, index):
        if self.page != "resources" or not 0 <= index < len(self.rows()):
            return []
        return directory.field_list(self.profile(self.selected)["kind"], self.details(index))

    @Property("QVariantMap", notify=changed)
    def state(self):
        cards = []
        total = bad = 0
        for p in self.profiles:
            key = p["id"]
            info = directory.describe(p["kind"])
            active = self.active(p)
            last = self.last.get(key, "")
            data, err, stamp = self.cache.get((key, last), ([], "", ""))
            flags = sum(v["tone"] in ("bad", "warn") for v in data)
            total += len(data)
            bad += int(bool(err or flags))
            status = (
                "Reading…"
                if key in self.busy
                else (
                    "Read failed"
                    if err
                    else (
                        f"{flags} flagged"
                        if flags
                        else ("Read OK" if stamp else "Not read")
                    )
                )
            )
            cards.append(
                dict(
                    uid=key,
                    label=p["label"],
                    kind=p["kind"],
                    route=p.get("exampleRoute") or pr.route_label(p),
                    icon=info["icon"], tint=info["tint"], category=info["category"],
                    group=p.get("group", ""), starred=p.get("starred", False),
                    enabled=p.get("enabled", True), active=active,
                    pluginOff=p["kind"] in self.disabled,
                    last=last,
                    stamp=stamp,
                    status=status if active else ("Plugin off" if p["kind"] in self.disabled else "Off"),
                    tone=(
                        "bad"
                        if err
                        else ("warn" if flags else ("good" if stamp else "neutral"))
                    ),
                    count=len(data),
                    writes=p["writes"],
                )
            )
        current = next((c for c in cards if c["uid"] == self.selected), {})
        views = self.collections(self.profile(self.selected)) if current else []
        _, err, stamp = self.cache.get((self.selected, self.view), ([], "", ""))
        public = (
            [
                {k: v for k, v in r.items() if not k.startswith("_") and k != "detail"}
                for r in self.rows()
            ]
            if self.page != "overview"
            else []
        )
        return dict(
            privateMode=self.private,
            flatpak=pr.platforms.FLATPAK,
            mode=self.mode,
            exists=self.vault.path.exists(),
            page=self.page,
            current=current,
            busy=bool(self.busy),
            working=self.selected in self.busy,
            error=self.error,
            cards=cards,
            groups=sorted({p["group"] for p in self.profiles if p.get("group")}, key=str.casefold),
            rows=public,
            views=views,
            view=self.view,
            total=total,
            bad=bad,
            readError=err,
            stamp=stamp,
            checked=len(self.last),
        )

    @Slot(str, str, result="QVariantList")
    def search(self, term, filterMode):
        q = term.casefold().strip()

        def hit(r):
            return (filterMode != "attention" or r["tone"] in ("bad", "warn")) and (
                not q
                or any(
                    q in r[x].casefold()
                    for x in ("name", "kind", "note", "status", "detail")
                )
            )

        return [i for i, r in enumerate(self.rows()) if hit(r)]

    def select(self, key, view=""):
        self.proposal = None
        if key in ("overview", "activity", "plugins"):
            self.page = key
            self.selected = "-"
            self.view = ""
        else:
            p = self.accessible(key)
            new_view = view or self.last.get(key) or p.get("preferred") or self.collections(p)[0]
            ensure(new_view in self.collections(p))
            self.selected = key
            self.page = "resources"
            self.view = new_view
        self.viewChanged.emit()
        self.changed.emit()
        if (
            self.page == "resources"
            and (key, self.view) not in self.cache
            and key not in self.busy
        ):
            self.read(key, self.view)

    def submit(self, key, fn, *args):
        gen = self.generation
        self.busy.add(key)
        self.changed.emit()

        def task():
            try:
                reply = fn(*args), None
            except Exception as exc:
                reply = None, message(exc)
            self.finished.emit(gen, key, reply)

        self.jobs[key] = self.pool.submit(task)

    def read(self, key, title):
        p = self.accessible(key)
        if key in self.busy:
            return
        if self.mode == "demo":
            self.cache[(key, title)] = (demo.load(p, title), "", "Example")
            self.last[key] = title
            self.changed.emit()
            return
        net = self.network
        self.submit(key, lambda: (title, *run_read(p, title, net)))

    @Slot(int, str, object)
    def receive(self, gen, key, reply):
        result, err = reply
        if gen != self.generation:
            if key == "unlock" and result:
                result[0].close()
            return
        self.jobs.pop(key, None)
        self.busy.discard(key)
        if err:
            if key == "action":
                self.log("Action", err, "Check target", "bad")
                self.alert.emit("Check the target before retrying", err)
            else:
                self.error = err
        elif key == "unlock":
            self.vault, self.profiles = result
            self.disabled = set(self.vault.disabled)
            self.mode = "vault"
            self.touch = time.monotonic()
            self.log("Vault opened", "No connections read automatically.", "Unlocked")
        elif key == "action":
            is_log, subject, name, answer, key_id, title = result
            self.log(subject, name, "Read" if is_log else "Requested")
            if not is_log:
                self.cache.pop((key_id, title), None)
                self.last.pop(key_id, None)
            self.alert.emit(
                "Recent logs" if is_log else "Request sent",
                clean(answer, 145000) or "No output.",
            )
        else:
            title, items, error = result
            # One view per connection prevents stale action reuse and limits retention.
            self.cache = {k: v for k, v in self.cache.items() if k[0] != key}
            self.last[key] = title
            self.cache[(key, title)] = (items, error, clock())
            self.log(
                self.profile(key)["label"],
                clock() + "  ·  " + title + "  " + error,
                "Read failed" if error else f"{len(items)} items",
                "bad" if error else "neutral",
            )
            if self.selected == key and self.view != title:
                self.read(key, self.view)
        self.changed.emit()

    @Slot(str, "QVariantMap", result=bool)
    def command(self, cmd, d):
        self.error = ""
        self.touch = time.monotonic()
        try:
            if cmd == "lock":
                self.lock()
                return True
            if cmd in ("demo", "unlock"):
                ensure(self.mode == "locked" and not self.busy, "Vault is busy.")
                if cmd == "demo":
                    self.mode = "demo"
                    self.profiles = demo.profiles()
                    group_names = ["Production", "Production", "Development", "Production", "Development", "Development", "Reference"]
                    for i, p in enumerate(self.profiles):
                        p.update(group=group_names[i], starred=i in (0, 1, 3))
                    for p in self.profiles:
                        self.read(p["id"], p["demo"][0])
                    self.log(
                        "Demo", "Offline data only. No endpoints contacted.", "Opened"
                    )
                else:
                    vault = Vault(self.vault.path)
                    new = bool(d["newVault"])
                    ensure(
                        not new or d["password"] == d["confirm"],
                        "The passphrases do not match.",
                    )

                    def unlock():
                        try:
                            profiles = vault.open(d["password"], new)
                            for p in profiles:
                                pr.enforce_platform(p)
                                if self.private:
                                    private_profile(p)
                            return vault, profiles
                        except Exception:
                            vault.close()
                            raise

                    self.submit("unlock", unlock)
                    return True
            else:
                ensure(self.mode != "locked", "Unlock a workspace first.")
                if cmd == "select":
                    self.select(d["key"], d.get("view", ""))
                elif cmd in ("plugin", "power", "star"):
                    self.change_setting(cmd, d)
                elif cmd == "refresh":
                    ensure(not self.busy, "Wait for the current operation.")
                    self.proposal = None
                    if self.page == "overview":
                        keys = d.get("keys")
                        if "keys" in d:
                            ensure(isinstance(keys, list) and all(isinstance(k, str) for k in keys))
                            keys = set(keys)
                        for p in self.profiles:
                            if not self.active(p) or (keys is not None and p["id"] not in keys):
                                continue
                            self.read(
                                p["id"],
                                self.last.get(p["id"])
                                or p.get("preferred")
                                or self.collections(p)[0],
                            )
                    elif self.page == "resources":
                        self.read(self.selected, self.view)
                elif cmd in ("save", "remove"):
                    ensure(
                        self.mode == "vault" and not self.busy,
                        "Close the demo or wait for the current operation.",
                    )
                    key = d.get("key", "")
                    original = self.profile(key) if key else None
                    ensure(cmd == "save" or original, "Choose a service.")
                    updated = [x for x in self.profiles if x["id"] != key]
                    if cmd == "save":
                        ensure(d["kind"] in self.kinds and d["kind"] not in self.disabled,
                               "Enable this plugin before adding a service.")
                        ensure(not original or original["kind"] == d["kind"])
                        p = pr.create(d)
                        group = d.get("group", "").strip()
                        ensure(len(group) <= 40 and group.isprintable(), "Use a short printable group name.")
                        p.update(group=group)
                        if original:
                            p.update(id=key, starred=original.get("starred", False),
                                     enabled=original.get("enabled", True))
                        if self.private:
                            private_profile(p)
                        ensure(
                            not any(
                                x["label"].casefold() == p["label"].casefold()
                                for x in updated
                            ),
                            "Choose a unique connection name.",
                        )
                        for x in updated:
                            if (
                                p.get("wg")
                                and x.get("wg")
                                and p["wg"]["Private"] == x["wg"]["Private"]
                            ):
                                ensure(
                                    p["wg"] == x["wg"],
                                    "The same tunnel key cannot be used with different peer settings.",
                                )
                        updated.insert(self.profiles.index(original) if original else len(updated), p)
                    self.vault.save(updated)
                    self.invalidate()
                    self.cache = {k: v for k, v in self.cache.items() if k[0] != key}
                    self.last.pop(key, None)
                    self.profiles = updated
                    self.saved.emit()
                    self.select("overview")
                elif cmd == "plan":
                    ensure(self.mode == "vault" and not self.busy)
                    p = self.accessible(self.selected)
                    item = self.rows()[d["index"]]
                    review = pr.review(p, item, d["action"])
                    self.proposal = (p, self.view, item, d["action"])
                    self.alert.emit("Review · " + d["action"], review)
                elif cmd == "cancel":
                    self.proposal = None
                elif cmd == "apply":
                    ensure(
                        self.mode == "vault" and self.proposal and not self.busy,
                        "Action expired. Refresh first.",
                    )
                    p, title, item, action = self.proposal
                    self.proposal = None
                    ensure(p is self.accessible(self.selected) and title == self.view, "Review the action again.")
                    net = self.network
                    self.submit(
                        "action",
                        lambda: (
                            action == pr.cluster.LOG,
                            p["label"],
                            action,
                            pr.act(p, title, item, action, net),
                            p["id"],
                            title,
                        ),
                    )
                elif cmd == "dismiss":
                    pass
                else:
                    raise Problem("Unknown command.")
            self.changed.emit()
            return True
        except Exception as exc:
            self.error = message(exc)
            self.changed.emit()
            return False
