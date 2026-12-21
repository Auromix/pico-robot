"""Select one ADB endpoint and manage the companion's reverse tunnel."""

import logging
import re
import subprocess
from contextlib import contextmanager

PACKAGE = "org.auromix.picorobot.unreal"
HAND = "com.picovr.permission.HAND_TRACKING"
LOG = logging.getLogger("pico-robot")


class DeviceError(RuntimeError):
    """A brief, actionable connection diagnostic."""


def _adb(*args):
    try:
        result = subprocess.run(
            ["adb", *args], check=False, text=True, capture_output=True, timeout=12
        )
    except FileNotFoundError as ex:
        raise DeviceError("Install Android platform-tools and add adb to PATH.") from ex
    except subprocess.TimeoutExpired as ex:
        raise DeviceError("ADB timed out. Wake the headset and check the USB cable.") from ex
    if result.returncode:
        detail = (result.stderr.strip() or result.stdout.strip() or "ADB failed").removeprefix(
            "error: "
        )
        raise DeviceError(
            f"{detail.splitlines()[0]}. Check 'adb devices -l' and USB authorization."
        )
    return result.stdout.strip()


def _access(packages, user):
    # Older builds can declare no permission, or receive an install-time grant.
    if HAND not in packages:
        return "not declared by this build"
    chunks = re.split(r"(?m)^\s*User (\d+):", packages)
    current = chunks[0]
    for i in range(1, len(chunks), 2):
        if chunks[i] == user:
            current += "\n" + chunks[i + 1]
            break
    status = re.search(r"(?m)^\s*" + re.escape(HAND) + r":\s+granted=(true|false)\b", current)
    if status is None:
        return "declared, grant unknown"
    return "granted" if status[1] == "true" else "not granted"


class Device:
    def __init__(self, serial=None):
        # Pin the selection before warm-up. Never redirect cleanup to a new USB device.
        if serial is None:
            serial = _adb("-d", "get-serialno")
        if (
            not serial
            or serial.startswith("-")
            or serial == "unknown"
            or any(c.isspace() for c in serial)
        ):
            raise DeviceError("Select one device using --serial from 'adb devices -l'.")
        self.serial = serial
        if self.run("get-state") != "device":
            raise DeviceError("Device unavailable. Authorize USB debugging on the headset.")

    def run(self, *args):
        return _adb("-s", self.serial, *args)

    def route(self, port):
        for line in self.run("reverse", "--list").splitlines():
            fields = line.split()
            if len(fields) >= 2 and fields[-2] == f"tcp:{port}":
                return fields[-1]
        return None

    @contextmanager
    def tunnel(self, port):
        rule = f"tcp:{port}"
        existing = self.route(port)
        if existing and existing != rule:
            raise DeviceError(
                f"Device {rule} already points to {existing}. Check 'adb reverse --list'."
            )
        if not existing:
            self.run("reverse", "--no-rebind", rule, rule)
        try:
            yield
        finally:
            if not existing:
                try:
                    if self.route(port) == rule:
                        self.run("reverse", "--remove", rule)
                except DeviceError:
                    LOG.warning("Device unavailable during cleanup. Check 'adb reverse --list'.")

    def describe(self, port):
        """Only inspect device characteristics, the app and the selected route."""

        def prop(key):
            return self.run("shell", "getprop", key) or "unknown"

        model = prop("ro.product.model")
        api = prop("ro.build.version.sdk")
        abi = prop("ro.product.cpu.abilist")
        emulator = prop("ro.kernel.qemu") == "1"
        yield f"Device: {model} / API {api} / {abi}"
        if emulator:
            yield "Emulator: cannot validate PICO OpenXR or device tracking."
        if "arm64-v8a" not in abi.split(",") or not api.isdigit() or int(api) < 32:
            yield "Check compatibility: this APK needs ARM64 and Android API 32 or newer."
        details = self.run("shell", "dumpsys", "package", PACKAGE)
        version = re.search(r"(?m)^\s*versionName=(\S+)", details)
        if version:
            user = self.run("shell", "am", "get-current-user")
            yield f"APK: {PACKAGE} {version[1]}"
            yield "Hand permission: " + _access(details, user)
        else:
            yield f"APK: {PACKAGE} not found"
        route = self.route(port)
        if route is None:
            yield f"USB: no reverse for tcp:{port}. Start 'pico-robot serve --usb' to link."
        elif route == f"tcp:{port}":
            yield f"USB: tcp:{port} -> {route} (route only, server not probed)"
        else:
            yield f"USB: conflict. tcp:{port} already points to {route}."
