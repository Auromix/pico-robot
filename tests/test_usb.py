"""Companion selection, read-only checks and tunnel ownership."""

import subprocess

import pytest
from pico_robot import cli, usb
from pico_robot.server import PORT

RULE = f"tcp:{PORT}"


class Bridge:
    def __init__(self):
        self.peer = None
        self.actions = []
        self.attached = "headset"
        self.packages = ""

    def __call__(self, *args):
        if args == ("-d", "get-serialno"):
            return self.attached
        assert args[:2] == ("-s", "headset")
        args = args[2:]
        if args == ("get-state",):
            return "device"
        if args == ("reverse", "--list"):
            return "usb-8 tcp:2010 tcp:3040\n" + (f"usb-8 {RULE} {self.peer}" if self.peer else "")
        if args == ("reverse", "--no-rebind", RULE, RULE):
            assert self.peer is None
            self.peer = RULE
            self.actions.append("add")
        elif args == ("reverse", "--remove", RULE):
            assert self.peer == RULE
            self.peer = None
            self.actions.append("remove")
        elif args == ("shell", "dumpsys", "package", usb.PACKAGE):
            return self.packages
        elif args == ("shell", "am", "get-current-user"):
            return "4"
        elif args[:2] == ("shell", "getprop"):
            return {
                "ro.product.model": "Test device",
                "ro.build.version.sdk": "36",
                "ro.product.cpu.abilist": "arm64-v8a",
                "ro.kernel.qemu": "1",
            }[args[2]]
        else:
            raise AssertionError(args)
        return ""


@pytest.fixture
def bridge(monkeypatch):
    b = Bridge()
    monkeypatch.setattr(usb, "_adb", b)
    return b


def test_reverse_only_removes_owned_rule(bridge):
    dev = usb.Device()
    with pytest.raises(KeyboardInterrupt), dev.tunnel(PORT):
        assert bridge.peer == RULE
        bridge.attached = "other"
        raise KeyboardInterrupt
    assert bridge.peer is None
    assert bridge.actions == ["add", "remove"]
    bridge.actions.clear()
    bridge.peer = RULE
    with dev.tunnel(PORT):
        assert bridge.peer == RULE
    assert bridge.actions == [] and bridge.peer == RULE


def test_reverse_never_replaces_unrelated_redirect(bridge):
    dev = usb.Device("headset")
    with dev.tunnel(PORT):
        bridge.peer = "tcp:49372"
    assert bridge.peer == "tcp:49372"
    with pytest.raises(usb.DeviceError, match="already points"), dev.tunnel(PORT):
        pytest.fail("A conflicting rule cannot be replaced")
    assert bridge.actions == ["add"]


def test_doctor_reports_selected_user_only(bridge, monkeypatch, capsys):
    bridge.attached = "other"
    bridge.packages = f"""versionName=0.3.0
      requested permissions:
        {usb.HAND}
      User 0:
        {usb.HAND}: granted=true, flags=[]
      User 4:
        {usb.HAND}: granted=false, flags=[]
    """
    monkeypatch.setattr("sys.argv", ["pico-robot", "doctor", "--serial", "headset"])
    cli.main()
    output = capsys.readouterr().out
    assert usb.PACKAGE in output and "not granted" in output and "Emulator" in output
    assert "USB: no reverse" in output and bridge.actions == []
    assert usb._access(bridge.packages, "0") == "granted"
    assert "unknown" in usb._access(bridge.packages, "2")
    assert "not declared" in usb._access("another.permission", "0")
    assert usb._access(f"  {usb.HAND}: granted=true\n  User 4:", "4") == "granted"


def test_serve_serial_triggers_pinned_tunnel(bridge, monkeypatch):
    bridge.attached = "other"
    monkeypatch.setattr(
        "sys.argv", ["pico-robot", "serve", "--serial", "headset", "--warmup", "none"]
    )

    def check(self):
        assert bridge.peer == RULE

    # Isolate ADB routing from the optional Newton dependency.
    monkeypatch.setattr(cli, "BACKEND", lambda *_: pytest.fail("Unexpected warm-up"))
    monkeypatch.setattr(cli.Service, "serve", check)
    cli.main()
    assert bridge.actions == ["add", "remove"]


def test_missing_adb_and_timeout(monkeypatch):
    def fail(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(usb.DeviceError, match="platform-tools"):
        usb.Device()

    def slow(*args, **kwargs):
        raise subprocess.TimeoutExpired("adb", 12)

    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(usb.DeviceError, match="timed out"):
        usb.Device("headset")
