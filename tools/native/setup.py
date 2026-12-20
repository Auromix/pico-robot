"""Prepare the *local* physics library. Never import this in the Newton service."""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import importlib.metadata
import json
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "physics"
LOCK = json.loads(Path(__file__).with_name("mujoco.lock.json").read_text())


def run(*args):
    subprocess.run([str(x) for x in args], check=True)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def get(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".part")
    run(
        "curl",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        "-fsSL",
        "--retry",
        "4",
        "--retry-all-errors",
        "--connect-timeout",
        "25",
        "--max-time",
        "1800",
        url,
        "-o",
        temp,
    )
    temp.replace(path)


def extract(file, destination, selected=None):
    """Only regular files, no symlinks, path traversal or untrusted CMake fragments."""
    with tarfile.open(file, "r:gz") as archive:
        for member in archive:
            if not member.isfile():
                continue
            bits = Path(member.name).parts[1:]
            if not bits or ".." in bits or member.name.startswith("/"):
                raise ValueError(member.name)
            name = "/".join(bits)
            if selected is not None and name not in selected:
                continue
            dest = destination / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            with archive.extractfile(member) as f, dest.open("wb") as out:
                shutil.copyfileobj(f, out)


def checked_sources(cache):
    src = cache / ("mujoco-" + LOCK["version"])

    def missing():
        return [
            key
            for key, sha in LOCK["files"].items()
            if not (src / key).is_file() or digest(src / key) != sha
        ]

    if missing():
        archive = cache / "mujoco.tar.gz"
        if not archive.exists():
            get("https://codeload.github.com/google-deepmind/mujoco/tar.gz/" + LOCK["rev"], archive)
        extract(archive, src, LOCK["files"])
        if bad := missing():
            raise ValueError("Invalid MuJoCo source " + bad[0])

    def dependency(name):
        url, sha = LOCK["archives"][name]
        archive = cache / (name + ".tgz")
        if not archive.exists() or digest(archive) != sha:
            get(url, archive)
        if digest(archive) != sha:
            raise ValueError(name + " checksum mismatch")
        folder = cache / "deps" / name
        extract(archive, folder)
        return f"-DFETCHCONTENT_SOURCE_DIR_{name.upper()}={folder}"

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        args = list(pool.map(dependency, LOCK["archives"]))
    return src, args


def prepare_android(cache, ndk, jobs):
    ndk = Path(ndk).resolve()
    toolchain = ndk / "build/cmake/android.toolchain.cmake"
    if not toolchain.is_file():
        raise SystemExit("Set ANDROID_NDK_HOME to NDK r27c")
    source, args = checked_sources(cache)
    build = cache / "android"
    # Assertions and error messages can retain __FILE__ even in a stripped library.
    flags = " ".join(
        shlex.quote(f"-ffile-prefix-map={src}={label}")
        for src, label in ((cache, "native"), (ndk, "ndk"))
    )
    run(
        "cmake",
        "-G",
        "Ninja",
        "-S",
        source,
        "-B",
        build,
        "-DCMAKE_TOOLCHAIN_FILE=" + str(toolchain),
        "-DANDROID_ABI=arm64-v8a",
        "-DANDROID_PLATFORM=android-32",
        "-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON",
        "-DANDROID_STL=c++_static",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DCMAKE_C_FLAGS=" + flags,
        "-DCMAKE_CXX_FLAGS=" + flags,
        "-DMUJOCO_BUILD_EXAMPLES=OFF",
        "-DMUJOCO_BUILD_SIMULATE=OFF",
        "-DMUJOCO_BUILD_TESTS=OFF",
        "-DMUJOCO_TEST_PYTHON_UTIL=OFF",
        "-DMUJOCO_ENABLE_AVX=OFF",
        "-DMUJOCO_ENABLE_AVX_INTRINSICS=OFF",
        "-DMUJOCO_ENABLE_LTO=OFF",
        "-DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF",
        "-DFETCHCONTENT_FULLY_DISCONNECTED=ON",
        *args,
    )
    run("cmake", "--build", build, "--target", "mujoco", "-j", jobs)
    dest = OUT / "Android"
    dest.mkdir(exist_ok=True, parents=True)
    shutil.copytree(source / "include", dest / "include", dirs_exist_ok=True)
    dst = dest / "libmujoco.so"
    shutil.copy2(build / "lib" / dst.name, dst)
    run(next(ndk.glob("toolchains/llvm/prebuilt/*/bin/llvm-strip")), "--strip-unneeded", dst)
    if any(os.fsencode(p) in dst.read_bytes() for p in (cache, ndk)):
        raise ValueError("Local build path in native library")
    legal = OUT / "Notices"
    legal.mkdir(exist_ok=True)
    shutil.copy2(source / "LICENSE", legal / "MuJoCo.txt")
    shutil.copy2(ndk / "NOTICE", legal / "AndroidNDK.txt")
    for dep, path in {
        "lodepng": "LICENSE",
        "tinyobjloader": "LICENSE",
        "tinyxml2": "LICENSE.txt",
        "miniz": "LICENSE",
        "ccd": "BSD-LICENSE",
        "qhull": "COPYING.txt",
        "marchingcubecpp": "README.md",
    }.items():
        shutil.copy2(cache / "deps" / dep / path, legal / (dep + ".txt"))
    print("Local engine ready", dst)


def prepare_desktop():
    # Use the locked desktop wheel for local smoke tests. Never redistribute the wheel.
    dist = importlib.metadata.distribution("mujoco-core")
    if dist.version != LOCK["version"]:
        raise SystemExit("Install mujoco-core==" + LOCK["version"])
    pkg = Path(dist.locate_file("mujoco")).resolve()
    dest = OUT / ("Mac" if sys.platform == "darwin" else "Linux")
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(pkg / "include", dest / "include", dirs_exist_ok=True)
    if sys.platform == "darwin":
        dst = dest / "libmujoco.dylib"
        shutil.copy2(pkg / ("libmujoco." + dist.version + ".dylib"), dst)
        run("install_name_tool", "-id", "@rpath/libmujoco.dylib", dst)
        run("codesign", "-f", "-s", "-", dst)
    else:
        # Manylinux wheels carry a versioned SONAME.
        lib = next(pkg.glob("libmujoco.so.*"))
        dst = dest / lib.name
        shutil.copy2(lib, dst)
        public = dest / "libmujoco.so"
        public.unlink(missing_ok=True)
        public.symlink_to(lib.name)
    print("Desktop smoke library ready", dst)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("platform", choices=["desktop", "android"])
    ap.add_argument("--cache", type=Path, default=ROOT / "build/mujoco-cache")
    ap.add_argument("--jobs", type=int, default=4)
    cfg = ap.parse_args()
    if cfg.platform == "desktop":
        prepare_desktop()
    else:
        prepare_android(
            cfg.cache.resolve(),
            os.environ.get("ANDROID_NDK_HOME") or os.environ.get("NDKROOT", ""),
            cfg.jobs,
        )
