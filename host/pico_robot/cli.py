"""Host utilities. No credentials or API keys needed for local simulation."""

import argparse
import logging
import subprocess

from .model import CATALOG
from .server import PORT, Service


def main():
    parser = argparse.ArgumentParser(prog="pico-robot")
    action = parser.add_subparsers(dest="action", required=True)
    serve = action.add_parser("serve", help="Run the loopback physics service")
    serve.add_argument("--usb", action="store_true", help="Create adb reverse on one USB headset")
    serve.add_argument("--record", metavar="DIRECTORY")
    serve.add_argument("--policy", metavar="MODULE:FACTORY")
    serve.add_argument("--backend", default="pico_robot.newton_backend:NewtonBench")
    serve.add_argument("--warmup", choices=["all", "none", *CATALOG], default="arc")
    action.add_parser("list", help="List installed robot packs")
    args = parser.parse_args()
    if args.action == "list":
        for key, pack in CATALOG.items():
            print(key, pack["name"], pack["architecture"], pack["fingerprint"])
        return
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
    service = Service(args.backend, args.policy, args.record)
    for key in (
        CATALOG if args.warmup == "all" else ([] if args.warmup == "none" else [args.warmup])
    ):
        logging.info("Warming up %s", key)
        service.load(key)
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
