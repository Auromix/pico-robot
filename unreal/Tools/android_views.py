"""Build an isolated, single-view ARM64 Vulkan development app for an Android emulator.

The output is a mobile shader and content check. It cannot measure headset
performance or exercise the compositor, permissions or hand tracking.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "org.auromix.picorobot.preview"
TEMPLATE = "org.auromix.picorobot.unreal"
ENGINE = {
    "vr.MobileMultiView": ("True", "False"),
    "vr.InstancedStereo": ("True", "False"),
    "r.Mobile.UseHWsRGBEncoding": ("True", "False"),
    "r.Mobile.AntiAliasing": ("3", "0"),
    "r.MSAACount": ("4", "1"),
    "r.AntiAliasingMethod": ("3", "0"),
    "bPackageForOpenXRImmersive": ("True", "False"),
    "PackageName": (TEMPLATE, PACKAGE),
    "ApplicationDisplayName": ("PICO Robot", "PICO Robot QA"),
}


def override(path, entries):
    lines = path.read_text().splitlines()
    for key, (old, new) in entries.items():
        expected = f"{key}={old}"
        if lines.count(expected) != 1:
            raise ValueError("Changed project setting: " + key)
        lines[lines.index(expected)] = f"{key}={new}"
    if path.name == "DefaultEngine.ini":
        # Leave CPU cores for the emulator and other desktop apps.
        i = lines.index("[SystemSettings]")
        lines[i:i] = [
            "[DevOptions.Shaders]",
            "NumUnusedShaderCompilingThreads=8",
            "NumUnusedShaderCompilingThreadsDuringGame=8",
        ]
    path.write_text("\n".join(lines) + "\n")


def prepare(work):
    work = work.resolve()
    marker = work / ".pico-robot-mobile-qa"
    work.mkdir(parents=True, exist_ok=True)
    if work == ROOT or (any(work.iterdir()) and not marker.is_file()):
        raise ValueError("Use an empty folder dedicated to the QA build")
    marker.touch()
    project = work / "unreal"
    if project.is_symlink() or (work / "build").is_symlink():
        raise ValueError("Separate the QA project from your development checkout")
    project.mkdir(exist_ok=True)
    (work / "build").mkdir(exist_ok=True)
    for name in ("assets", "core", "host", "scenes", "tools", "build/physics"):
        target, source = work / name, ROOT / name
        if not target.is_symlink():
            target.symlink_to(source, target_is_directory=True)
        if target.resolve(strict=True) != source.resolve():
            raise ValueError("Mismatched QA checkout: " + name)
    for name in ("LICENSE", "NOTICE.md", "unreal/PicoRobot.uproject", "unreal/BINARY-LICENSE.md"):
        shutil.copy2(ROOT / name, work / name)
    for name in ("Source", "Tools", "Config"):
        folder = project / name
        if folder.is_symlink():
            raise ValueError("Expected isolated QA source files")
        shutil.copytree(
            ROOT / "unreal" / name,
            folder,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    override(project / "Config/DefaultEngine.ini", ENGINE)
    override(project / "Config/DefaultGame.ini", {"bStartInVR": ("True", "False")})


def build(work):
    prepare(work)
    env = dict(os.environ, PICO_CONFIG="Development")
    for task in ("editor", "assets", "android"):
        subprocess.run(["unreal/Tools/build.sh", task], cwd=work, env=env, check=True)


def inspect(work, serial, frames):
    from PIL import Image, ImageStat

    if not re.fullmatch(r"emulator-\d+", serial):
        raise ValueError("Specify the temporary ARM64 Android emulator serial")

    def adb(*args, check=True, timeout=45):
        p = subprocess.run(
            ["adb", "-s", serial, *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if check and p.returncode:
            raise RuntimeError(p.stdout + p.stderr)
        return p.stdout.strip()

    if (
        adb("shell", "getprop", "ro.kernel.qemu") != "1"
        or adb("shell", "getprop", "ro.product.cpu.abi") != "arm64-v8a"
    ):
        raise ValueError("This preview requires an ARM64 Android emulator")
    source = (ROOT / "unreal/Source/PicoRobot/RobotPawn.cpp").read_text()
    requested = re.findall(
        r'\{TEXT\("(\w+)"\),', source.split("constexpr FViewpoint Review[] = {")[1].split("};")[0]
    )
    if not requested or any(name not in requested for name in frames):
        raise ValueError("Unknown inspection camera")
    apk = work / "dist/unreal/Android_ASTC/PicoRobot-arm64.apk"
    manifest = subprocess.check_output(["aapt", "dump", "badging", apk], text=True)
    if f"package: name='{PACKAGE}'" not in manifest or "application-debuggable" not in manifest:
        raise ValueError("Expected the separate development package")
    print(adb("install", "-r", "--no-incremental", str(apk), timeout=360))
    directory = f"/sdcard/Android/data/{PACKAGE}/files/UnrealGame/PicoRobot/PicoRobot/Saved"
    # Move old test frames aside. No access to the headset package or user layouts.
    stamp = str(time.time_ns())
    previous = directory + "/Screenshots/Android"
    adb("shell", f"if [ -d {previous} ]; then mv {previous} {previous}-{stamp}; fi")
    opts = (
        "-log -NoHMD -AllowCPUDevices -DeviceProfile=Android_Emulator -PicoViews -NoSound -NoVSync"
    )
    if frames:
        opts += " -PicoFrames=" + "+".join(frames)
    print(
        adb(
            "shell",
            "am",
            "start",
            "-S",
            "-n",
            PACKAGE + "/com.epicgames.unreal.GameActivity",
            "--es",
            "cmdline",
            f"'{opts}'",
        )
    )
    limit = time.monotonic() + 360
    selected = frames or requested
    while time.monotonic() < limit:
        names = adb("shell", "ls", previous, check=False).splitlines()
        if all(f"pico-{name}.png" in names for name in selected) and not adb(
            "shell", "pidof", PACKAGE, check=False
        ):
            break
        time.sleep(2)
    else:
        raise TimeoutError("Missing screenshots or unfinished Android player. Check logcat.")
    output = work / "dist" / ("frames-" + stamp)
    adb("pull", previous, str(output), timeout=180)
    adb("pull", directory + "/Logs/PicoRobot.log", str(output / "PicoRobot.log"))
    log = (output / "PicoRobot.log").read_text()
    if (
        "VulkanRHI will be used!" not in log
        or "PicoRobot scene " not in log
        or "Fatal error" in log
    ):
        raise ValueError("Missing Vulkan or scene startup evidence")
    for name in selected:
        path = output / f"pico-{name}.png"
        with Image.open(path) as image:
            image.load()
            contrast = ImageStat.Stat(image.convert("L")).stddev[0]
            if min(image.size) < 320 or contrast < 5:
                raise ValueError("Flat or undersized mobile output: " + name)
            print(name, image.size, round(contrast, 1), flush=True)
    print("MOBILE_VIEWS", len(selected), output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / "build/mobile-qa")
    parser.add_argument("--serial", help="Explicit emulator serial. Omit for build only.")
    parser.add_argument("--frames", nargs="+", default=[])
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args()
    if args.skip_build and not args.serial:
        parser.error("--skip-build requires --serial")
    if not args.skip_build:
        build(args.work.resolve())
    if args.serial:
        inspect(args.work.resolve(), args.serial, args.frames)
