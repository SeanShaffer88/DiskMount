"""`remove`: the only delete in DiskMount. Needs --yes.

Deletes the image file, its registry entry, and its script files if
present. Every target must live inside the store; nothing outside the
store is ever touched.
"""

from __future__ import annotations

from diskmount.core import (
    get_entry,
    load_registry,
    save_registry,
    store_dir,
)
from diskmount.errors import DiskMountError

SCRIPT_SUFFIXES = ("-mount.bat", "-unmount.bat", "-mount.sh", "-unmount.sh", "-mount.ps1", "-unmount.ps1")


def run(args) -> str:
    store = store_dir()
    registry = load_registry(store)
    entry = get_entry(registry, args.name)
    targets = [store / str(entry["file"])]
    for suffix in SCRIPT_SUFFIXES:
        candidate = store / (args.name + suffix)
        if candidate.exists():
            targets.append(candidate)
    store_resolved = store.resolve()
    for target in targets:
        if target.resolve().parent != store_resolved:
            raise DiskMountError(
                f"refusing to touch a path outside the store: {target}"
            )
    if not args.yes:
        listing = "\n".join(f"  {t}" for t in targets)
        raise DiskMountError(
            f"remove needs --yes; nothing removed. Would remove:\n{listing}"
        )
    for target in targets:
        target.unlink(missing_ok=True)
    del registry[args.name]
    save_registry(store, registry)
    return f"removed {args.name}"
