"""Install, upgrade, and uninstall checksum-verified Rhythm MSI payloads under disposable identities."""

from __future__ import annotations

import argparse
from base64 import b64encode
from contextlib import closing, contextmanager
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import traceback
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import uuid
import warnings
import zlib

import winreg
with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import msilib


ROOT = Path(__file__).resolve().parents[2]
FAMILY = "{" + str(uuid.uuid5(uuid.UUID("801bf94e-e785-4aca-aaca-211cb7c1bc44"), "upgrade")).upper() + "}"
RULE_FIELDS = "UpgradeCode VersionMin VersionMax Language Attributes Remove ActionProperty"
GUI, CLI = "GaoJieZou.exe", "GaoJieZou-cli.exe"
SHELL_ROOTS = (r"Software\GaoSeries\Rhythm\WindowsInstaller", r"Software\Classes\gaojiezou",
               r"Software\Classes\AppUserModelId\GaoSeries.GaoJieZou.Rhythm")
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c020000000b4944415478da6364f80f00010501012718e3660000000049454e44ae426082")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def checksum(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def rows(database, table, fields, integers=()):
    columns = ", ".join(f"`{column}`" for column in fields.split())
    view = database.OpenView(f"SELECT {columns} FROM `{table}`")
    try:
        view.Execute(None)
        records = []
        while record := view.Fetch():
            records.append(tuple(record.GetInteger(i) if i in integers else record.GetString(i)
                                 for i in range(1, record.GetFieldCount() + 1)))
        return records
    finally:
        view.Close()


def sql(database, statement, *values):
    view = database.OpenView(statement)
    try:
        record = msilib.CreateRecord(len(values)) if values else None
        for i, value in enumerate(values, 1):
            if isinstance(value, int):
                record.SetInteger(i, value)
            elif value is not None:
                record.SetString(i, value)
        view.Execute(record)
    finally:
        view.Close()


def guid(namespace, purpose):
    return "{" + str(uuid.uuid5(namespace, purpose)).upper() + "}"


@dataclass(frozen=True)
class Isolation:
    namespace: uuid.UUID

    @property
    def family(self):
        return guid(self.namespace, "upgrade")

    @property
    def scheme(self):
        return "gaorhythm-probe-" + self.namespace.hex

    @property
    def app_id(self):
        return "GaoSeries.MsiProbe." + self.namespace.hex

    @property
    def registry(self):
        return (r"Software\GaoSeries\RhythmMsiProbe-" + self.namespace.hex,
                r"Software\Classes" + "\\" + self.scheme,
                r"Software\Classes\AppUserModelId" + "\\" + self.app_id)


def source_metadata(source, version):
    digest = checksum(source)
    sidecar = source.with_name(source.name + ".sha256").read_text(encoding="ascii").strip().split(maxsplit=1)
    require(sidecar == [digest, source.name], "Original MSI did not match its SHA-256 sidecar.")
    db = msilib.OpenDatabase(str(source), msilib.MSIDBOPEN_READONLY)
    props = dict(rows(db, "Property", "Property Value"))
    summary = db.GetSummaryInformation(0)
    template = summary.GetProperty(msilib.PID_TEMPLATE)
    require(not rows(db, "CustomAction", "Action") and not rows(db, "RemoveRegistry", "RemoveRegistry")
            and not rows(db, "ServiceInstall", "ServiceInstall") and not rows(db, "MoveFile", "FileKey"),
            "An unfamiliar installer mutation could bypass isolation.")
    require(props["ProductVersion"] == version and props["UpgradeCode"] == FAMILY
            and not props.get("ALLUSERS") and str(template).lower().replace("b'", "").startswith("x64;"),
            "Expected the requested per-user Rhythm x64 MSI.")
    components = dict(rows(db, "Component", "Component ComponentId"))
    require(set(components) == {"Gui", "Cli", "RhythmShell"}, "Unexpected installer components.")
    registry = rows(db, "Registry", "Registry Root Key Name Value Component_", (2,))
    require(len(registry) == 9 and all(root == 1 and component == "RhythmShell"
            and any(key == stem or key.startswith(stem + "\\") for stem in SHELL_ROOTS)
            for _, root, key, _, _, component in registry), "Unexpected installer registry action.")
    registry_values = {name: (key, value) for name, _, key, _, value, _ in registry}
    require(registry_values["ProtocolOpen"] == (SHELL_ROOTS[1] + r"\shell\open\command", '"[#GuiFile]" "%1"'),
            "The official URI registration did not match its documented command.")
    shortcuts = rows(db, "Shortcut", "Shortcut Directory_ Name Component_ Target Arguments Description")
    require({(name, directory, component, target, arguments) for name, directory, _, component, target, arguments, _ in shortcuts}
            == {("OpenRhythm", "RhythmMenu", "RhythmShell", "[#GuiFile]", ""),
                ("OpenWidgets", "RhythmMenu", "RhythmShell", "[#GuiFile]", "--widgets")},
            "Unexpected installed shortcuts.")
    search = rows(db, "RegLocator", "Signature_ Root Key Name Type", (2, 5))
    require(search == [("WindowsMajorVersion", 2, r"Software\Microsoft\Windows NT\CurrentVersion",
                        "CurrentMajorVersionNumber", 18)], "Unexpected installer registry search.")
    removals = rows(db, "RemoveFile", "FileKey Component_ FileName DirProperty InstallMode", (5,))
    require(removals == [("RemoveRhythmMenu", "RhythmShell", "", "RhythmMenu", 2)],
            "Unexpected installer program removal.")
    files = rows(db, "File", "File Component_ FileName FileSize Version Sequence", (4, 6))
    require({name.split("|")[-1] for _, _, name, _, _, _ in files} == {GUI, CLI}, "Unexpected MSI payload files.")
    rules = rows(db, "Upgrade", RULE_FIELDS, (5,))
    require(len(rules) == 2 and {rule[0] for rule in rules} == {FAMILY}
            and {rule[-1] for rule in rules} == {"OLDER_RHYTHM", "NEWER_RHYTHM"}, "Unexpected MSI upgrade rules.")
    return {"version": version, "sha256": digest, "product": props["ProductCode"], "components": components,
            "registry": registry, "shortcuts": shortcuts, "files": files, "rules": rules}


def clone_package(source, dest, metadata, isolated):
    shutil.copyfile(source, dest)
    db = msilib.OpenDatabase(str(dest), msilib.MSIDBOPEN_TRANSACT)
    product = guid(isolated.namespace, "product-" + metadata["version"])
    package = guid(isolated.namespace, "package-" + metadata["version"])
    activator = guid(isolated.namespace, "toast-activator")
    for key, value in {"ProductCode": product, "UpgradeCode": isolated.family,
                       "ProductName": "Rhythm isolated upgrade probe"}.items():
        sql(db, "UPDATE `Property` SET `Value`=? WHERE `Property`=?", value, key)
    for name in metadata["components"]:
        sql(db, "UPDATE `Component` SET `ComponentId`=? WHERE `Component`=?",
            guid(isolated.namespace, "component-" + name), name)
    sql(db, "UPDATE `Directory` SET `DefaultDir`=? WHERE `Directory`='INSTALLDIR'", "PROBE~1|GaoRhythmProbe-" + isolated.namespace.hex)
    sql(db, "UPDATE `Directory` SET `Directory_Parent`=?, `DefaultDir`=? WHERE `Directory`='RhythmMenu'", "INSTALLDIR", "ProbeMenu")
    for row, _root, key, _name, value, _component in metadata["registry"]:
        old, new = next((old, new) for old, new in zip(SHELL_ROOTS, isolated.registry)
                        if key == old or key.startswith(old + "\\"))
        suffix = key[len(old):]
        sql(db, "UPDATE `Registry` SET `Key`=?, `Value`=? WHERE `Registry`=?", new + suffix,
            activator if row == "ToastActivator" else value, row)
    shortcut_properties = {"RhythmAumid": isolated.app_id, "RhythmToastActivator": activator}
    for key, value in shortcut_properties.items():
        sql(db, "UPDATE `MsiShortcutProperty` SET `PropVariantValue`=? WHERE `MsiShortcutProperty`=?", value, key)
    sql(db, "DELETE FROM `Upgrade`")
    columns = ", ".join(f"`{column}`" for column in RULE_FIELDS.split())
    for rule in metadata["rules"]:
        sql(db, f"INSERT INTO `Upgrade` ({columns}) VALUES (?, ?, ?, ?, ?, ?, ?)", isolated.family,
            *(None if value == "" else value for value in rule[1:]))
    summary = db.GetSummaryInformation(1)
    summary.SetProperty(msilib.PID_REVNUMBER, package)
    summary.Persist()
    db.Commit()
    del summary, db

    db = msilib.OpenDatabase(str(dest), msilib.MSIDBOPEN_READONLY)
    props = dict(rows(db, "Property", "Property Value"))
    require(props["ProductCode"] == product and props["UpgradeCode"] == isolated.family and product != metadata["product"],
            "Private MSI product identity was not persisted.")
    require(db.GetSummaryInformation(0).GetProperty(msilib.PID_REVNUMBER) in (package, package.encode("ascii")),
            "Private PackageCode was not persisted.")
    require(dict(rows(db, "Component", "Component ComponentId"))
            == {name: guid(isolated.namespace, "component-" + name) for name in metadata["components"]},
            "Could not verify private MSI components.")
    require(set(rows(db, "Upgrade", RULE_FIELDS, (5,))) == {(isolated.family, *rule[1:]) for rule in metadata["rules"]},
            "Private MSI did not preserve the original upgrade bounds.")
    require(rows(db, "File", "File Component_ FileName FileSize Version Sequence", (4, 6)) == metadata["files"],
            "The clone changed the original MSI file rows.")
    reg = rows(db, "Registry", "Key Root", (2,))
    require(len(reg) == 9 and all(root == 1 and any(key == stem or key.startswith(stem + "\\") for stem in isolated.registry)
                                 for key, root in reg), "The clone still has a nonprivate registry action.")
    require(dict(rows(db, "MsiShortcutProperty", "MsiShortcutProperty PropVariantValue")) == shortcut_properties
            and ("RhythmMenu", "INSTALLDIR", "ProbeMenu") in rows(db, "Directory", "Directory Directory_Parent DefaultDir"),
            "The clone still has a nonprivate shortcut identity or directory.")
    return product


def verify_payload(source, clone, work, helper):
    reader = runpy.run_path(str(helper))["Database"]
    packages = (source, clone)
    with TemporaryDirectory(prefix="payload-proof-", dir=work) as folder:
        scratch = Path(folder)
        stream_digests = []
        for index, package in enumerate(packages):
            cabinet = scratch / f"payload-{index}.cab"
            with reader(package) as db:
                names = {name: db.cabinet_file(name) for name in (GUI, CLI)}
                streams = {metadata[-1] for metadata in names.values()}
                require(len(streams) == 1, "Expected one embedded payload cabinet.")
                db.copy_cabinet(streams.pop(), cabinet)
            stream_digests.append(checksum(cabinet))
        require(stream_digests[0] == stream_digests[1], "The isolated MSI clone changed its embedded cabinet.")
        output = scratch / "expanded"
        output.mkdir()
        expand = Path(os.environ["SystemRoot"]) / "System32" / "expand.exe"
        subprocess.run([str(expand), "-R", str(scratch / "payload-0.cab"), "-F:*", str(output)],
                       check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
        payload = {}
        for name, (internal, size, *_) in names.items():
            published = output / internal
            require(published.stat().st_size == size, "Expanded production payload size mismatch.")
            payload[name] = checksum(published)
        return {"cabinet": stream_digests[0], "files": payload}


def product_state(product):
    return C.windll.msi.MsiQueryProductStateW(C.c_wchar_p(product))


def related_products(family):
    products = set()
    while True:
        result = C.create_unicode_buffer(39)
        status = C.windll.msi.MsiEnumRelatedProductsW(C.c_wchar_p(family), 0, len(products), result)
        if status == 259:
            return products
        require(status == 0, f"MsiEnumRelatedProductsW failed with {status}.")
        products.add(result.value)


def registered(key):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            subkeys, values, _ = winreg.QueryInfoKey(handle)
            return {winreg.EnumValue(handle, i)[0]: winreg.EnumValue(handle, i)[1] for i in range(values)}, subkeys
    except FileNotFoundError:
        return None


def erase_empty_private_keys(key):
    state = registered(key)
    if state is None:
        return
    values, subkeys = state
    require(not values, "An installed value remained in a private shell key after uninstall.")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
        children = [winreg.EnumKey(handle, i) for i in range(subkeys)]
    for child in children:
        erase_empty_private_keys(key + "\\" + child)
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)


def run_msi(work, action, target, name, install=None):
    log = work / (name + ".log")
    exe = Path(os.environ["SystemRoot"]) / "System32" / "msiexec.exe"
    command = subprocess.list2cmdline([str(exe), action, str(target), "/qn", "/norestart", "/l*v", str(log)])
    if install is not None:
        command += f' INSTALLDIR="{install}" ADDLOCAL=Application,ShellIntegration ARPSYSTEMCOMPONENT=1'
    for attempt in range(5):
        result = subprocess.run(command, creationflags=subprocess.CREATE_NO_WINDOW, timeout=115)
        if result.returncode != 1618 or attempt == 4:
            break
        sleep(2)
    if result.returncode:
        log_text = log.read_bytes() if log.exists() else b""
        encoding = "utf-16" if log_text.startswith(b"\xff\xfe") else "mbcs"
        relevant = [line for line in log_text.decode(encoding, errors="replace").splitlines()
                    if "Return value 3" in line or "Error " in line]
        raise RuntimeError(f"{name} returned Windows Installer exit {result.returncode}: {relevant[-5:]}")


def now_strings(days_ago):
    end = datetime.now().astimezone().replace(second=0, microsecond=0) - timedelta(days=days_ago)
    return {"start": (end - timedelta(hours=7)).isoformat(), "end": end.isoformat()}


def until(get, description, timeout=35):
    end = monotonic() + timeout
    error = None
    while monotonic() < end:
        try:
            if result := get():
                return result
        except (OSError, ValueError, KeyError) as failure:
            error = failure
        sleep(.15)
    raise RuntimeError(description) from error


class Application:
    def __init__(self, binary, data, environment, route=None):
        self.binary = binary
        self.data = data
        self.environment = environment
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        self.http = build_opener(ProxyHandler({}))
        command = ["--port", str(port), route] if route else ["--port", str(port), "--serve", "--no-browser"]
        self.process = self.spawn(command)
        try:
            self.token = until(self.token_from_page, "The installed application did not start its local HTTP server.", 50)
        except Exception:
            self.process.terminate()
            self.process.wait(timeout=10)
            raise

    def spawn(self, command):
        return subprocess.Popen([str(self.binary), "--data-dir", str(self.data), *command], env=self.environment,
                                close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def token_from_page(self):
        require(self.process.poll() is None, "The installed app stopped before opening the UI.")
        with self.http.open(self.base + "/", timeout=2) as response:
            return re.search(rb'name="gao-token" content="([^"]+)"', response.read())[1].decode("ascii")

    def request(self, path, payload=None, expected=200, timeout=3):
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(self.base + path, data=body, headers={"X-Gao-Token": self.token, "Content-Type": "application/json"})
        try:
            response = self.http.open(request, timeout=timeout)
        except HTTPError as error:
            response = error
        with response:
            data = response.read()
            require(response.status == expected, f"{path} returned HTTP {response.status}: {data[:280]!r}")
            return json.loads(data) if response.headers.get_content_type() == "application/json" else data

    def post(self, path, payload):
        return self.request(path, payload)["result"]

    def state(self):
        return self.request("/api/state")

    def close(self):
        if self.process.poll() is None:
            try:
                require(self.request("/api/shutdown", {})["ok"], "The installed app did not acknowledge exit.")
                require(self.process.wait(timeout=20) == 0, "The installed app did not exit cleanly.")
            finally:
                if self.process.poll() is None:
                    self.process.terminate()
                    self.process.wait(timeout=10)


@contextmanager
def application(binary, data, environment, route=None):
    app = Application(binary, data, environment, route)
    try:
        yield app
    finally:
        app.close()


def seed_old(install, data, environment):
    result = subprocess.run([str(install / CLI), "--create-empty", "--data-dir", str(data)],
                            env=environment, creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=30)
    require(result.returncode == 0, "The previous installed CLI could not create a synthetic library.")
    with application(install / GUI, data, environment) as app:
        app.post("/api/settings", {"habitReminderEnabled": False, "language": "en", "appearance": "light"})
        trip = app.post("/api/footprints/trip", {"name": "Isolated old trip"})
        visit = app.post("/api/footprints/visit", {"cityID": "cn-420100", "tripID": trip["id"], "note": "Isolated Wuhan"})
        app.post("/api/footprints/visit", {"cityID": "cn-110000", "tripID": trip["id"], "note": "Isolated Beijing"})
        photo = app.post("/api/footprints/photo", {"visitID": visit["id"], "filename": "isolated.png",
                                                  "contentBase64": b64encode(PNG).decode("ascii")})
        app.post("/api/footprints/resident", {"cityID": "cn-420100"})
        app.post("/api/footprints/train/sync", {})
        require(app.post("/api/footprints/train/depart", {"destinationID": "cn-110000"})["departed"],
                "The previous installed app did not start its synthetic train journey.")
        old_train = app.state()["footprints"]["train"]
        require(old_train["journey"] and not old_train["journey"]["completed"], "No train progress was seeded.")
        habit = app.post("/api/habits/save", {"title": "Isolated previous habit", "rewardCoins": 5})
        require(app.post("/api/habits/toggle", {"id": habit["id"]})["completed"], "Old habit completion failed.")
        health = app.post("/api/health/record", {"kind": "water", "amount": 321})
        first_sleep = app.post("/api/sleep/manual", now_strings(2))
        second_sleep = app.post("/api/health/sleep/add", now_strings(4))
        snapshot = app.state()
        plot = snapshot["library"]["farmPlots"][0]["id"]
        crop = min(snapshot["catalog"]["crops"], key=lambda row: row["seed"])["id"]
        app.post("/api/farm/plant", {"plotID": plot, "cropID": crop})
        require(next(row for row in app.state()["library"]["farmPlots"] if row["id"] == plot)["cropID"] == crop,
                "The old installed app did not persist crop progress.")
    return {"habit": habit["id"], "water": health["id"], "sleep": [first_sleep["id"], second_sleep["id"]],
            "farm": {"plot": plot, "crop": crop}, "train": old_train["journey"]["id"], "visit": visit["id"],
            "photo": photo["filename"]}


def old_data_proof(data, seed):
    library = data / "Integration" / "Modules" / "Footprints"
    sqlite = library / "footprints.sqlite"
    uri = sqlite.resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        original = json.loads(db.execute("SELECT payload FROM items WHERE kind='meta' AND id='main'").fetchone()[0])
        require(original["train"]["journey"]["id"] == seed["train"], "The legacy train journey was lost.")
        require(db.execute("SELECT count(*) FROM items WHERE kind='visit' AND id=?", (seed["visit"],)).fetchone()[0] == 1,
                "The legacy visit was lost.")
    require((library / "Photos" / seed["photo"]).read_bytes() == PNG, "The old photo differs from the actual uploaded bytes.")
    stored = {path.relative_to(library).as_posix(): checksum(path)
              for path in library.rglob("*") if path.is_file()}
    authority = checksum(data / "Integration" / "authority.json")
    return {"authority": authority, "oldFootprints": stored}


def assert_retained_state(state, seed):
    require(state["status"] == "ready" and state["version"] == "4.14+8", "Installed new program did not read the old library.")
    require("footprints" not in state and "footprints" not in state["counts"], "Retired module was exposed in the new app.")
    require(any(row["id"] == seed["habit"] for row in state["library"]["habits"]), "Old check-in definition was lost.")
    require(any(seed["habit"] in key for key in state["library"]["habitCompletionKeys"]), "Old completed check-in was lost.")
    require(any(row["id"] == seed["water"] for row in state["health"]["records"]), "Old Health record was lost.")
    for identifier in seed["sleep"]:
        require(sum(row["id"] == identifier for row in state["library"]["sleepRecords"]) == 1,
                "A former shared sleep row was lost or duplicated.")
        require(sum(row["id"] == identifier for row in state["health"]["sleepRecords"]) == 1,
                "Health no longer sees that same shared sleep row.")
    require(any(row["id"] == seed["farm"]["plot"] and row.get("cropID") == seed["farm"]["crop"]
                for row in state["library"]["farmPlots"]), "Farm crop progress was lost.")


def read_shortcuts(menu):
    script = r"""
$ErrorActionPreference = 'Stop'
$env:GAO_PROBE_MENU = [Environment]::GetEnvironmentVariable('GAO_PROBE_MENU')
$shell = New-Object -ComObject WScript.Shell
$folder = (New-Object -ComObject Shell.Application).NameSpace($env:GAO_PROBE_MENU)
@(Get-ChildItem -LiteralPath $env:GAO_PROBE_MENU -Filter '*.lnk' | ForEach-Object {
  $link = $shell.CreateShortcut($_.FullName)
  $item = $folder.ParseName($_.Name)
  [pscustomobject]@{ name=$_.Name; target=$link.TargetPath; arguments=$link.Arguments; description=$link.Description;
                     appId=$item.ExtendedProperty('System.AppUserModel.ID') }
}) | ConvertTo-Json -Compress
"""
    power = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(power), "-NoProfile", "-NonInteractive", "-Command", script],
                            env={**os.environ, "GAO_PROBE_MENU": str(menu)}, capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW, timeout=15, check=True)
    return json.loads(result.stdout.decode("ascii"))


def verify_shell(install, isolated, candidate=False):
    protocol = registered(isolated.registry[1] + r"\shell\open\command")
    require(protocol and protocol[0].get("") == f'"{install / GUI}" "%1"', "Private installed protocol command is incorrect.")
    root = registered(isolated.registry[1])
    require(root and "URL Protocol" in root[0], "Private protocol was not installed.")
    toast = registered(isolated.registry[2])
    require(toast and Path(toast[0]["RhythmExecutable"]) == install / GUI
            and toast[0]["CustomActivator"] == guid(isolated.namespace, "toast-activator"),
            "The isolated app ID was not installed with its private activator.")
    links = read_shortcuts(install / "ProbeMenu")
    require({link["name"]: link["arguments"] for link in links}
            == {"GaoJieZou.lnk": "", "Rhythm Desktop Widgets.lnk": "--widgets"}, "Private shortcuts are incomplete.")
    require(all(Path(link["target"]) == install / GUI for link in links)
            and next(link for link in links if link["name"] == "GaoJieZou.lnk")["appId"] == isolated.app_id,
            "Private shortcut target or app ID differs.")
    if candidate:
        require(next(link for link in links if link["arguments"])["description"] == "Open Rhythm and Health desktop widgets",
                "The installed widget shortcut still described the retired product feature.")
    return links


def bind(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = result, args
    return fn


def checked(result):
    if not result:
        raise C.WinError(C.get_last_error())
    return result


class Startup(C.Structure):
    _fields_ = [("size", W.DWORD), ("reserved", W.LPWSTR), ("desktop", W.LPWSTR), ("title", W.LPWSTR),
                *((name, W.DWORD) for name in ("x", "y", "w", "h", "columns", "rows", "fill", "flags")),
                ("show", W.WORD), ("reserved_size", W.WORD), ("reserved_bytes", C.c_void_p),
                ("stdin", W.HANDLE), ("stdout", W.HANDLE), ("stderr", W.HANDLE)]


class Process(C.Structure):
    _fields_ = [("process", W.HANDLE), ("thread", W.HANDLE), ("pid", W.DWORD), ("tid", W.DWORD)]


def private_desktop(work):
    user, kernel = (C.WinDLL(name, use_last_error=True) for name in ("user32", "kernel32"))
    make = bind(user, "CreateDesktopW", W.HANDLE, W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p)
    close_desktop = bind(user, "CloseDesktop", W.BOOL, W.HANDLE)
    create_process = bind(kernel, "CreateProcessW", W.BOOL, W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p, W.BOOL,
                          W.DWORD, C.c_void_p, W.LPCWSTR, C.POINTER(Startup), C.POINTER(Process))
    close = bind(kernel, "CloseHandle", W.BOOL, W.HANDLE)
    wait = bind(kernel, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
    resume = bind(kernel, "ResumeThread", W.DWORD, W.HANDLE)
    make_job = bind(kernel, "CreateJobObjectW", W.HANDLE, C.c_void_p, W.LPCWSTR)
    assign_job = bind(kernel, "AssignProcessToJobObject", W.BOOL, W.HANDLE, W.HANDLE)
    stop_job = bind(kernel, "TerminateJobObject", W.BOOL, W.HANDLE, W.UINT)
    stop_one = bind(kernel, "TerminateProcess", W.BOOL, W.HANDLE, W.UINT)
    name = "RhythmUpgrade-" + uuid.uuid4().hex
    desk = checked(make(name, None, None, 0, 0x01FF, None))
    job = None
    child = Process()
    try:
        job = checked(make_job(None, None))
        command = C.create_unicode_buffer(subprocess.list2cmdline([
            sys.executable, "-B", str(Path(__file__).resolve()), "--worker", str(work), name,
        ]))
        startup = Startup(size=C.sizeof(Startup), desktop=name)
        checked(create_process(None, command, None, None, False, 0x08000004, None, None,
                               C.byref(startup), C.byref(child)))
        checked(assign_job(job, child.process))
        if resume(child.thread) == 0xFFFFFFFF:
            raise C.WinError(C.get_last_error())
        require(wait(child.process, 110_000) == 0, "The private application worker did not finish within 110 seconds.")
        result = json.loads((work / "desktop-result.json").read_text(encoding="utf-8"))
        require("error" not in result, result.get("error"))
        return result
    finally:
        if job:
            stop_job(job, 1)
            close(job)
        if child.process:
            stop_one(child.process, 1)
            close(child.process)
            close(child.thread)
        close_desktop(desk)


def verify_non_input(name):
    user, kernel = (C.WinDLL(dll, use_last_error=True) for dll in ("user32", "kernel32"))
    current = bind(kernel, "GetCurrentThreadId", W.DWORD)
    thread_desktop = bind(user, "GetThreadDesktop", W.HANDLE, W.DWORD)
    input_desktop = bind(user, "OpenInputDesktop", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
    close = bind(user, "CloseDesktop", W.BOOL, W.HANDLE)
    info = bind(user, "GetUserObjectInformationW", W.BOOL, W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p)

    def desktop_name(desktop):
        value = C.create_unicode_buffer(256)
        checked(info(desktop, 2, value, C.sizeof(value), None))
        return value.value

    active = checked(input_desktop(0, False, 1))
    try:
        require(desktop_name(thread_desktop(current())) == name != desktop_name(active),
                "The GUI worker is not on the private non-input desktop.")
    finally:
        close(active)


def visible_windows():
    user = C.WinDLL("user32", use_last_error=True)
    callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    enumerate_windows = bind(user, "EnumWindows", W.BOOL, callback, W.LPARAM)
    visible = bind(user, "IsWindowVisible", W.BOOL, W.HWND)
    title = bind(user, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
    classname = bind(user, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
    windows = []

    @callback
    def visit(window, _):
        if visible(window):
            name, item_class = C.create_unicode_buffer(256), C.create_unicode_buffer(256)
            title(window, name, len(name))
            classname(window, item_class, len(item_class))
            windows.append((window, name.value, item_class.value))
        return True

    checked(enumerate_windows(visit, 0))
    return windows


def window_command(window):
    class UnicodeString(C.Structure):
        _fields_ = [("length", W.WORD), ("capacity", W.WORD), ("value", C.c_void_p)]

    user, kernel, nt = (C.WinDLL(name, use_last_error=True) for name in ("user32", "kernel32", "ntdll"))
    pid = W.DWORD()
    checked(bind(user, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))(window, C.byref(pid)))
    process = checked(bind(kernel, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)(0x1000, False, pid.value))
    close = bind(kernel, "CloseHandle", W.BOOL, W.HANDLE)
    try:
        query = bind(nt, "NtQueryInformationProcess", C.c_long, W.HANDLE, W.DWORD, C.c_void_p, W.DWORD, C.POINTER(W.DWORD))
        buffer = C.create_string_buffer(131072)
        require(query(process, 60, buffer, C.sizeof(buffer), None) == 0, "Could not read the owned Edge process command line.")
        command = UnicodeString.from_buffer(buffer)
        return C.wstring_at(command.value, command.length // 2)
    finally:
        close(process)


def capture_window(window, output):
    user, gdi = (C.WinDLL(name, use_last_error=True) for name in ("user32", "gdi32"))
    if hasattr(user, "SetThreadDpiAwarenessContext"):
        # GetWindowRect and PrintWindow must use the same physical pixel scale.
        bind(user, "SetThreadDpiAwarenessContext", W.HANDLE, W.HANDLE)(C.c_void_p(-4))
    rect = W.RECT()
    checked(bind(user, "GetWindowRect", W.BOOL, W.HWND, C.POINTER(W.RECT))(window, C.byref(rect)))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    require(100 < width < 3000 and 100 < height < 3000, "The widget window has an invalid size.")
    create_dc = bind(gdi, "CreateCompatibleDC", W.HDC, W.HDC)
    create_bitmap = bind(gdi, "CreateDIBSection", W.HANDLE, W.HDC, C.c_void_p, W.UINT,
                         C.POINTER(C.c_void_p), W.HANDLE, W.DWORD)
    select = bind(gdi, "SelectObject", W.HANDLE, W.HDC, W.HANDLE)
    delete_dc = bind(gdi, "DeleteDC", W.BOOL, W.HDC)
    delete_bitmap = bind(gdi, "DeleteObject", W.BOOL, W.HANDLE)
    dc = checked(create_dc(None))
    screen = None
    try:
        header = C.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0))
        pointer = C.c_void_p()
        screen = checked(create_bitmap(dc, header, 0, C.byref(pointer), None, 0))
        old = checked(select(dc, screen))
        try:
            print_window = bind(user, "PrintWindow", W.BOOL, W.HWND, W.HDC, W.UINT)
            checked(print_window(window, dc, 0))
            pixels = C.string_at(pointer, width * height * 4)
        finally:
            select(dc, old)
    finally:
        if screen:
            delete_bitmap(screen)
        delete_dc(dc)
    require(len(set(pixels)) > 15, "The private widget raster was blank.")
    scanlines = bytearray()
    for row in range(height):
        bgra = pixels[row*width*4:(row+1)*width*4]
        rgb = bytearray(width * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
        scanlines.extend(b"\0" + rgb)

    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value))

    output.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


def runtime_env(work):
    paths = {"APPDATA": work / "appdata", "LOCALAPPDATA": work / "localappdata", "TEMP": work / "runtime", "TMP": work / "runtime"}
    for path in paths.values():
        path.mkdir(exist_ok=True)
    return {**os.environ, **{key: str(value) for key, value in paths.items()}, "GAOJIEZOU_DATA_DIR": str(work / "fixture")}


def candidate_desktop(work, name):
    verify_non_input(name)
    install, data = work / "installed", work / "fixture"
    seed = json.loads((work / "fixture-index.json").read_text(encoding="utf-8"))
    environment = runtime_env(work)
    with application(install / GUI, data, environment, "gaojiezou://habits") as app:
        assert_retained_state(app.state(), seed)
        edge = until(lambda: next((entry for entry in visible_windows() if entry[2].startswith("Chrome_WidgetWin")), None),
                     "The installed main entry did not open an Edge application window.")
        require("--app=" + app.base + "/?desktop=0&route=gaojiezou%3A%2F%2Fhabits" in window_command(edge[0]),
                "The cold launch used an unexpected initial protocol route.")
        require(app.spawn(["gaojiezou://habits"]).wait(timeout=25) == 0, "Retained URI did not reach the resident program.")
        update = app.request("/api/platform/window?after=0", timeout=32)
        require(update["revision"] > 0 and update["route"] == "gaojiezou://habits", "Retained URI did not navigate its window.")
        require(edge[0] in {entry[0] for entry in visible_windows()}, "Retained URI created a new window instead of reusing its own.")
        for retired in ("gaozuji://map", "gaojiezou://footprints", "gaojiezou://footprints/train"):
            require(app.spawn([retired]).wait(timeout=25) == 2, f"The installed GUI still handled retired URI {retired}.")
        require(app.spawn(["--widgets"]).wait(timeout=25) == 0, "Installed widget entry did not reach the resident program.")
        widget = until(lambda: next((entry for entry in visible_windows() if entry[1] == "Rhythm · Desktop widgets"), None),
                       "The installed --widgets entry did not open its native widget window.")
        capture_window(widget[0], work / "widgets.png")
        for route in ("/api/cities", "/api/footprints/photo", "/api/export/footprints.csv", "/api/export/footprints.json",
                      "/footprints-ui.js", "/footprints-ui.css", "/train-world.js", "/cities.json.gz", "/DatasetManifest.json", "/footprints-atlas.json",
                      "/footprints-prefectures.json"):
            app.request(route, expected=404)
        for route in ("/api/footprints/visit", "/api/footprints/photo/preview", "/api/footprints/train/depart", "/api/footprints/open-in-travel"):
            require(app.request(route, {}, expected=400)["code"] == "invalid", f"Retired operation was not rejected: {route}")
        for route in ("/app.js", "/GaoJieZou.ico", "/gao-world.js", "/art/IslandSceneArt.png"):
            require(len(app.request(route)) > 1000, f"Retained runtime asset is missing: {route}")
        for route in ("/api/export/sleep.csv", "/api/health/export.zip"):
            require(app.request(route), f"Retained data endpoint is missing: {route}")
        health = app.post("/api/health/record", {"kind": "water", "amount": 123})
        sleep_record = app.post("/api/health/sleep/add", now_strings(6))
        state = app.state()
        require(any(row["id"] == health["id"] for row in state["health"]["records"]), "Installed Health write was not readable.")
        for records in (state["library"]["sleepRecords"], state["health"]["sleepRecords"]):
            require(sum(row["id"] == sleep_record["id"] for row in records) == 1, "New shared sleep write did not deduplicate.")
    return {"desktop": "non-input", "normalMainWindow": True, "coldWindowURI": "gaojiezou://habits", "reusedWindowURI": update["route"],
            "retiredURIsRejected": True, "widgetsWindow": widget[1], "retiredHTTP": True,
            "healthAndSharedSleepWrite": True, "newSleepId": sleep_record["id"]}


def version_of(install, environment):
    run = subprocess.run([str(install / CLI), "--version"], env=environment, capture_output=True, check=True,
                         creationflags=subprocess.CREATE_NO_WINDOW, timeout=25)
    return run.stdout.decode("ascii").strip()


def verify_products(work, before, after, helper, prepare_only):
    isolated = Isolation(uuid.uuid4())
    old = source_metadata(before, "4.13.7")
    new = source_metadata(after, "4.14.8")
    require(old["product"] != new["product"], "Versions share their original ProductCode.")
    require(old["components"] == new["components"], "The release changed the production component identities.")
    old_clone, new_clone = work / "previous.msi", work / "candidate.msi"
    old_code = clone_package(before, old_clone, old, isolated)
    new_code = clone_package(after, new_clone, new, isolated)
    proofs = [verify_payload(original, clone, work, helper) for original, clone in ((before, old_clone), (after, new_clone))]
    require(old_code != new_code and isolated.family != FAMILY and proofs[0]["files"][GUI] != proofs[1]["files"][GUI],
            "The private pair does not have two distinct release payloads and a third family identity.")
    require(all(code not in (old["product"], new["product"]) and product_state(code) == -1 for code in (old_code, new_code))
            and not related_products(isolated.family) and all(registered(key) is None for key in isolated.registry),
            "A generated private product or shell identity is already in use.")
    report = {"hostBuild": sys.getwindowsversion().build, "productionFamily": FAMILY,
              "privateFamily": isolated.family, "privateProducts": [old_code, new_code],
              "privateComponentIds": {name: guid(isolated.namespace, "component-" + name) for name in old["components"]},
              "privateScheme": isolated.scheme, "privateAppId": isolated.app_id,
              "privateRegistryKeys": isolated.registry,
              "privateMenu": "INSTALLDIR\\ProbeMenu", "msiSha256": [old["sha256"], new["sha256"]],
              "cabinetAndPayloads": proofs, "sourceUpgradeRules": [old["rules"], new["rules"]]}
    if prepare_only:
        return {**report, "preparedOnly": True}
    print("Isolation validated; running real installation and major upgrade.", flush=True)
    install, data = work / "installed", work / "fixture"
    environment = runtime_env(work)
    try:
        print("Installing 4.13+7.", flush=True)
        run_msi(work, "/i", old_clone, "install-4.13.7", install)
        require(product_state(old_code) == 5 and product_state(new_code) == -1
                and related_products(isolated.family) == {old_code}, "The previous private product did not install.")
        require(version_of(install, environment) == "4.13+7", "Unexpected installed old CLI version.")
        require({name: checksum(install / name) for name in (GUI, CLI)} == proofs[0]["files"], "Installed old binaries differ from the published MSI.")
        verify_shell(install, isolated)
        seed = seed_old(install, data, environment)
        (work / "fixture-index.json").write_text(json.dumps(seed), encoding="utf-8")
        old_proof = old_data_proof(data, seed)

        print("Running the isolated 4.14+8 major upgrade over the previous product.", flush=True)
        run_msi(work, "/i", new_clone, "upgrade-4.14.8", install)
        require(product_state(old_code) == -1 and product_state(new_code) == 5
                and related_products(isolated.family) == {new_code}, "The major upgrade did not replace the private old product.")
        require(version_of(install, environment) == "4.14+8", "Unexpected installed new CLI version.")
        require({name: checksum(install / name) for name in (GUI, CLI)} == proofs[1]["files"], "Installed new binaries differ from the release MSI.")
        verify_shell(install, isolated, candidate=True)
        require(old_data_proof(data, seed) == old_proof, "The new MSI modified the retired source before first run.")
        print("Exercising the installed GUI, routes and widgets on a private desktop.", flush=True)
        desktop = private_desktop(work)
        require(old_data_proof(data, seed) == old_proof, "The new installed program altered old Footprints or Integration authority data.")
        store_path = data / "Integration" / "SharedSleep" / "sleep-records.sqlite"
        require(list(data.rglob(store_path.name)) == [store_path] and store_path.is_file(), "Shared sleep was duplicated or moved.")
        with closing(sqlite3.connect(store_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            ids = [item[0] for item in db.execute("SELECT id FROM sleep_records WHERE deleted=0")]
        require(sorted(ids) == sorted([*seed["sleep"], desktop["newSleepId"]]),
                "The one shared-sleep database does not contain exactly the two old and one new row.")

        run_msi(work, "/x", new_code, "uninstall-4.14.8")
        require(product_state(new_code) == -1 and not related_products(isolated.family) and not (install / GUI).exists()
                and not (install / CLI).exists() and not (install / "ProbeMenu").exists(), "Private product files remained after uninstall.")
        require(old_data_proof(data, seed) == old_proof and (data / "library.json").is_file() and store_path.is_file(),
                "Uninstall did not preserve the synthetic data.")
        report.update(majorUpgrade=True, installedVersions=["4.13+7", "4.14+8"], uninstall=True, privateDesktop=desktop,
                      sealedOldData=old_proof, previousSleepRecords=len(seed["sleep"]), finalSharedSleepRecords=len(ids), farmProgressRetained=True,
                      privateShellVerified=True, businessDataPreservedByUninstall=True)
    finally:
        for product in (new_code, old_code):
            if product_state(product) == 5:
                run_msi(work, "/x", product, "cleanup-" + product[1:9])
        for key in isolated.registry:
            erase_empty_private_keys(key)
        require(not related_products(isolated.family) and all(registered(key) is None for key in isolated.registry),
                "The private update left registered products or shell identities.")
        require([checksum(before), checksum(after)] == [old["sha256"], new["sha256"]], "A delivery MSI was modified.")
    return {**report, "cleanupVerified": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--extract-helper", type=Path, default=ROOT.parent / "windows-icon-acceptance/extract_msi.py")
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        work, name = Path(args.worker[0]), args.worker[1]
        try:
            result = candidate_desktop(work, name)
        except Exception:
            result = {"error": traceback.format_exc()}
        (work / "desktop-result.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        return
    if not args.previous or not args.candidate:
        parser.error("both checksum-backed MSI paths are required")
    helper = args.extract_helper.resolve(strict=True)
    with TemporaryDirectory(prefix="GaoRhythmMsiProbe-", ignore_cleanup_errors=True) as folder:
        work = Path(folder).resolve(strict=True)
        try:
            result = verify_products(work, args.previous.resolve(strict=True), args.candidate.resolve(strict=True), helper, args.prepare_only)
        finally:
            if args.evidence:
                directory = args.evidence.resolve()
                directory.mkdir(parents=True, exist_ok=True)
                for path in [*work.glob("*.log"), work / "widgets.png", work / "desktop-result.json"]:
                    if path.is_file():
                        shutil.copyfile(path, directory / path.name)
    if work.exists():
        result["temporaryDirectoryCleanupPending"] = str(work)
    report = json.dumps(result, indent=2, ensure_ascii=False)
    if args.evidence:
        (args.evidence / "upgrade.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
