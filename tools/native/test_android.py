"""Run the same C++ tests under Android's arm64 C library on a headset or emulator.

This harness touches a fresh temporary directory. It does not start or alter the installed app.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "build/android-qa"
BINARIES = ("test_core", "test_interaction", "test_partitions", "test_standalone", "live_client")


def build():
    ndk = os.environ.get("ANDROID_NDK_HOME") or os.environ.get("NDKROOT")
    if not ndk:
        raise SystemExit("Set ANDROID_NDK_HOME to the NDK r27c root")
    subprocess.run(
        [
            "cmake",
            "-S",
            str(ROOT),
            "-B",
            str(BUILD),
            "-G",
            "Ninja",
            "-DCMAKE_TOOLCHAIN_FILE=" + str(Path(ndk) / "build/cmake/android.toolchain.cmake"),
            "-DANDROID_ABI=arm64-v8a",
            "-DANDROID_PLATFORM=android-32",
            "-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON",
            "-DANDROID_STL=c++_static",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DPR_NATIVE=ON",
        ],
        check=True,
    )
    subprocess.run(
        ["cmake", "--build", str(BUILD), "--target", *BINARIES, "--parallel", "2"], check=True
    )


def run(target: list[str], linked: bool = False):
    def adb(*args, capture=False):
        cmd = ["adb", *target, *args]
        if capture:
            return subprocess.check_output(cmd, text=True).strip()
        subprocess.run(cmd, check=True)
        return ""

    if "arm64-v8a" not in adb("shell", "getprop ro.product.cpu.abilist", capture=True):
        raise SystemExit("Select an arm64 Android target")
    api = adb("shell", "getprop ro.build.version.sdk", capture=True)
    if int(api) < 32:
        raise SystemExit("Requires Android API 32+")
    print(
        "Android API", api, "page size", adb("shell", "getconf PAGE_SIZE", capture=True), flush=True
    )
    tmp = adb("shell", "mktemp -d /data/local/tmp/pico-robot.XXXXXXXX", capture=True)
    if not re.fullmatch(r"/data/local/tmp/pico-robot\.[A-Za-z0-9]{8}", tmp):
        raise RuntimeError("ADB returned an invalid workspace")
    try:
        for path in [
            *(BUILD / name for name in BINARIES),
            ROOT / "build/physics/Android/libmujoco.so",
            ROOT / "build/physics/models",
        ]:
            adb("push", str(path), tmp + "/")
        adb("shell", f"mkdir {tmp}/assets {tmp}/scenes")
        adb("push", str(ROOT / "assets/robots"), tmp + "/assets/")
        for directory in sorted((ROOT / "scenes").iterdir()):
            if not (directory / "scene.json").is_file():
                continue
            if not re.fullmatch("[a-z][a-z0-9_]{0,30}", directory.name):
                raise ValueError("Unexpected scene directory")
            dest = tmp + "/scenes/" + directory.name
            adb("shell", "mkdir " + dest)
            for name in ("model.prscene", "field.prlight"):
                if name == "model.prscene" or (directory / name).is_file():
                    adb("push", str(directory / name), dest + "/")
        cmds = ["test_core", "test_interaction", "test_partitions", "test_standalone models"]
        if linked:
            cmds.append("live_client --policy")
        for cmd in cmds:
            print("Running", cmd, flush=True)
            adb("shell", f"cd {tmp} && chmod 700 {cmd.split()[0]} && LD_LIBRARY_PATH={tmp} ./{cmd}")
        print("Android native tests passed", flush=True)
    finally:
        adb("shell", f"rm -r {tmp}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--serial", help="Explicit adb target, defaults to a single USB device")
    cli.add_argument("--skip-build", action="store_true")
    cli.add_argument("--build-only", action="store_true")
    cli.add_argument(
        "--linked",
        action="store_true",
        help="Also exercise a running Newton host with the sample policy and adb reverse in place",
    )
    cfg = cli.parse_args()
    if not cfg.skip_build:
        build()
    if not cfg.build_only:
        run(["-s", cfg.serial] if cfg.serial else ["-d"], cfg.linked)
