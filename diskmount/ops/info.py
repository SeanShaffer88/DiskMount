"""`info`: store path, image count, total size, OS and its mount tool."""

from __future__ import annotations

from diskmount.core import MOUNT_TOOLS, detect_os, load_registry, store_dir


def run(args) -> str:
    store = store_dir()
    registry = load_registry(store)
    total_mb = sum(int(e["size_mb"]) for e in registry.values())
    os_name = detect_os()
    return "\n".join(
        [
            f"store: {store}",
            f"images: {len(registry)}",
            f"total size: {total_mb} MB",
            f"os: {os_name}",
            f"mount tool: {MOUNT_TOOLS[os_name]}",
        ]
    )
