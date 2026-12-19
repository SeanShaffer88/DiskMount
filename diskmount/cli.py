"""DiskMount command line: argparse wiring for the ops modules."""

from __future__ import annotations

import argparse
import sys

from diskmount.errors import DiskMountError
from diskmount.ops import create, info, remove, script
from diskmount.ops import list as list_op


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--quiet", action="store_true", default=argparse.SUPPRESS,
                        help="print nothing on success")

    parser = argparse.ArgumentParser(
        prog="diskmount",
        description="Small virtual-disk image manager: create images, "
                    "keep a registry, write mount scripts.",
    )
    parser.add_argument("--quiet", action="store_true", default=argparse.SUPPRESS,
                        help="print nothing on success")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("create", parents=[common], help="create a new disk image")
    p.add_argument("name", help="image name")
    p.add_argument("--size", type=int, required=True, help="size in MB")
    p.add_argument("--format", choices=["raw", "vhd"], default="raw",
                   help="image format (default: raw)")
    p.set_defaults(handler=create.run)

    p = sub.add_parser("list", parents=[common], help="list registered images")
    p.set_defaults(handler=list_op.run)

    p = sub.add_parser("script", parents=[common],
                       help="write mount/unmount scripts for an image")
    p.add_argument("name", help="image name")
    p.add_argument("--os", choices=["windows", "linux", "macos"], default=None,
                   help="target OS (default: detected)")
    p.add_argument("--letter", default=None,
                   help="ImDisk drive letter (default: R)")
    p.add_argument("--native-vhd", action="store_true",
                   help="write Windows read-only PowerShell scripts for a fixed VHD")
    p.set_defaults(handler=script.run)

    p = sub.add_parser("remove", parents=[common],
                       help="delete an image (needs --yes)")
    p.add_argument("name", help="image name")
    p.add_argument("--yes", action="store_true", help="confirm the removal")
    p.set_defaults(handler=remove.run)

    p = sub.add_parser("info", parents=[common], help="store and OS info")
    p.set_defaults(handler=info.run)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    quiet = getattr(args, "quiet", False)
    try:
        result = args.handler(args)
    except DiskMountError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if result and not quiet:
        print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
