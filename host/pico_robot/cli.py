"""Entrypoints for the optional Newton companion."""

import argparse
import logging
from contextlib import nullcontext
from importlib import metadata

from .model import CATALOG, WORLDS
from .server import BACKEND, PORT, Service
from .usb import Device, DeviceError


def main():
    parser = argparse.ArgumentParser(prog="pico-robot")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="Installed robot and scene packs")
    serve = commands.add_parser("serve", help="Start a loopback simulation service")
    serve.add_argument(
        "--usb", action="store_true", help="Forward a single attached PICO over adb reverse"
    )
    serve.add_argument(
        "--policy", metavar="MODULE:FACTORY", help="A trusted local algorithm factory"
    )
    serve.add_argument("--backend", default=BACKEND, metavar="MODULE:FACTORY")
    serve.add_argument("--warmup", choices=["all", "none", *CATALOG], default=next(iter(CATALOG)))
    doctor = commands.add_parser("doctor", help="Check a USB device without changing settings")
    for cmd in (doctor, serve):
        cmd.add_argument("--serial", metavar="SERIAL", help="Choose an ADB device (implies --usb)")
    args = parser.parse_args()
    if args.action == "list":
        for name, pack in CATALOG.items():
            print("robot", name, pack["name"], pack["fingerprint"])
        for name, scene in WORLDS.items():
            print("scene", name, scene["name"], scene["fingerprint"])
        return
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
    if args.action == "doctor":
        for name in ("auromix-pico-robot", "newton", "warp-lang", "mujoco-core"):
            try:
                version = metadata.version(name)
            except metadata.PackageNotFoundError:
                version = "not installed"
            print(name, version)
    try:
        if args.action == "doctor":
            for line in Device(args.serial).describe(PORT):
                print(line)
            return
        device = Device(args.serial) if args.usb or args.serial is not None else None
    except DeviceError as ex:
        parser.error(str(ex))
    service = Service(args.backend, args.policy)
    for name in (
        CATALOG if args.warmup == "all" else ([] if args.warmup == "none" else [args.warmup])
    ):
        logging.getLogger("pico-robot").info("Warming up %s", name)
        service.load(name)
    try:
        with device.tunnel(PORT) if device else nullcontext():
            service.serve()
    except DeviceError as ex:
        parser.error(str(ex))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
