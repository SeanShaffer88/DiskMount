"""`list`: every registered image in one table."""

from __future__ import annotations

from diskmount.core import load_registry, print_table, store_dir


def run(args) -> str:
    store = store_dir()
    registry = load_registry(store)
    if not registry:
        return "no images in the store"
    rows = []
    for name in sorted(registry):
        entry = registry[name]
        rows.append(
            [
                name,
                str(entry["format"]),
                f'{entry["size_mb"]} MB',
                str(store / str(entry["file"])),
                str(entry["created"]),
            ]
        )
    return print_table(["NAME", "FORMAT", "SIZE", "FILE", "CREATED"], rows)
