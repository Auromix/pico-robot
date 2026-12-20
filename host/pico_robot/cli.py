"""Entrypoints for the optional Newton companion."""

import argparse
import logging
import subprocess

from .model import CATALOG, WORLDS
from .server import BACKEND, PORT, Service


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
    args = parser.parse_args()
    if args.action == "list":
        for name, pack in CATALOG.items():
            print("robot", name, pack["name"], pack["fingerprint"])
        for name, scene in WORLDS.items():
            print("scene", name, scene["name"], scene["fingerprint"])
        return
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
    service = Service(args.backend, args.policy)
    for name in (
        CATALOG if args.warmup == "all" else ([] if args.warmup == "none" else [args.warmup])
    ):
        logging.getLogger("pico-robot").info("Warming up %s", name)
        service.load(name)
    rule = f"tcp:{PORT}"
    installed = False
    if args.usb:
        rules = subprocess.check_output(["adb", "-d", "reverse", "--list"], text=True).splitlines()
        if not any(row.split()[-2:] == [rule, rule] for row in rules):
            subprocess.run(["adb", "-d", "reverse", "--no-rebind", rule, rule], check=True)
            installed = True
    try:
        service.serve()
    except KeyboardInterrupt:
        pass
    finally:
        if installed:
            subprocess.run(["adb", "-d", "reverse", "--remove", rule], check=False)


if __name__ == "__main__":
    main()
