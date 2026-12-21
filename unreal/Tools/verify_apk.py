"""Verify a freshly signed Android artifact against this checkout and its cooked data."""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import io
import json
import os
import re
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG = "org.auromix.picorobot.unreal"
PERMISSIONS = {
    "android.permission.INTERNET",
    "android.permission.ACCESS_NETWORK_STATE",
    "android.permission.ACCESS_WIFI_STATE",
    "android.permission.WAKE_LOCK",
    "android.permission.MODIFY_AUDIO_SETTINGS",
    "android.permission.VIBRATE",
    "com.picovr.permission.HAND_TRACKING",
    "org.khronos.openxr.permission.OPENXR_SYSTEM",
    PKG + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(*command):
    return subprocess.check_output(command, text=True, stderr=subprocess.STDOUT)


def check_manifest(apk):
    manifest = run("aapt", "dump", "badging", apk)
    require(
        f"package: name='{PKG}'" in manifest and "application-debuggable" not in manifest,
        "Unexpected application id or debuggable package",
    )
    require(
        "native-code: 'arm64-v8a'" in manifest and "sdkVersion:'32'" in manifest, "Target ABI/API"
    )
    require("launchable-activity: name='com.epicgames.unreal.GameActivity'" in manifest, "Launcher")
    data = run("aapt", "dump", "xmltree", apk, "AndroidManifest.xml")
    require(
        '="Shipping"' in data and "org.khronos.openxr.intent.category.IMMERSIVE_HMD" in data,
        "OpenXR/Shipping",
    )
    require(
        not any("debuggable" in row and "0xffffffff" in row for row in data.splitlines()),
        "A debug attribute remains in the merged manifest",
    )
    permissions = set(
        re.findall(r"uses-permission: name='([^']+)'", run("aapt", "dump", "permissions", apk))
    )
    require(
        permissions == PERMISSIONS, f"Permission changes need review: {permissions ^ PERMISSIONS}"
    )
    print(manifest.splitlines()[0], len(permissions), "permissions")


def check_hand_bridge(archive):
    # Also inspect the optimized code. A manifest permission alone cannot prompt
    # the user, and the native method lookup relies on this exact Java name.
    markers = (
        b"AndroidThunkJava_PicoHandAccess",
        b"com.picovr.permission.HAND_TRACKING",
        b"requestPermissions",
        b"onRequestPermissionsResult",
    )
    dex = [n for n in archive.namelist() if re.fullmatch(r"classes[0-9]*\.dex", n)]
    require(
        any(all(m in data for m in markers) for data in map(archive.read, dex)),
        "Hand permission bridge missing from DEX",
    )
    print("Hand permission bridge present in DEX")


def check_native(archive):
    libs = [n for n in archive.namelist() if n.endswith(".so")]
    for lib in ("libUnreal.so", "libmujoco.so", "libopenxr_loader.so"):
        require("lib/arm64-v8a/" + lib in libs, lib)
    for name in libs:
        # Release checks must also cover strings compiled into native diagnostics.
        home, project = os.fsencode(Path.home()), os.fsencode(ROOT)
        with archive.open(name) as source:
            buffer = b""
            while chunk := source.read(1048576):
                buffer += chunk
                for path in (home, project):
                    require(len(path) <= 1 or path not in buffer, f"Local build path in {name}")
                buffer = buffer[-max(len(home), len(project)) :]
        with archive.open(name) as src:
            header = src.read(64)
            require(
                header[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", header, 18)[0] == 183,
                name,
            )
            size, count = struct.unpack_from("<HH", header, 54)
            src.seek(struct.unpack_from("<Q", header, 32)[0])
            ph = src.read(size * count)
            loads = [
                struct.unpack_from("<Q", ph, i * size + 48)[0]
                for i in range(count)
                if struct.unpack_from("<I", ph, i * size)[0] == 1
            ]
            require(loads and min(loads) >= 16384, f"Check ELF alignment in {name}: {loads}")
    print(len(libs), "ARM64 libraries support 16 KiB pages")


def check_payload(archive, ue):
    staged = ROOT / "unreal/Saved/StagedBuilds/Android_ASTC"
    with tempfile.TemporaryDirectory(prefix="pico-apk-") as td:
        temp = Path(td)
        with zipfile.ZipFile(io.BytesIO(archive.read("assets/main.obb.png"))) as obb:
            require(obb.testzip() is None, "Damaged OBB")
            for f in (
                "PicoRobot-Android_ASTC.pak",
                "PicoRobot-Android_ASTC.ucas",
                "PicoRobot-Android_ASTC.utoc",
                "global.ucas",
                "global.utoc",
            ):
                key = "PicoRobot/Content/Paks/" + f
                require(obb.read(key) == (staged / key).read_bytes(), f"Stale {key}")
                if f.endswith(".pak"):
                    (temp / "app.pak").write_bytes(obb.read(key))
        extracted = temp / "input"
        run(ue / "Engine/Binaries/Mac/UnrealPak", temp / "app.pak", "-Extract", extracted)
        stage = json.loads((ROOT / "unreal/Intermediate/PicoRobotStage.json").read_text())
        payloads = [p for p in stage if p.startswith("Content/")]
        for name in payloads:
            src = ROOT / "unreal" / name
            matches = list(extracted.rglob(src.name))
            require(
                any(filecmp.cmp(src, p, shallow=False) for p in matches), f"Missing or stale {name}"
            )
        print(len(payloads), "project payloads match. IoStore and PAK match staged build.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument(
        "--engine",
        type=Path,
        default=os.getenv("UE_ROOT") or Path.home().parent / "Shared/Epic Games/UE_5.8",
    )
    args = parser.parse_args()
    apk = args.apk
    signing = run("apksigner", "verify", "--verbose", "--print-certs", apk)
    require(
        any("v3 scheme" in line and line.endswith("true") for line in signing.splitlines()),
        "APK v3 signature",
    )
    run("zipalign", "-c", "-P", "16", "4", apk)
    check_manifest(apk)
    with zipfile.ZipFile(apk) as z:
        require(z.testzip() is None, "Damaged APK")
        check_hand_bridge(z)
        check_native(z)
        check_payload(z, args.engine)
    with apk.open("rb") as f:
        print(hashlib.file_digest(f, "sha256").hexdigest(), apk.name)


if __name__ == "__main__":
    main()
