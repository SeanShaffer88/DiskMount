"""`create`: make a new image file and register it."""

from __future__ import annotations

from datetime import datetime, timezone

from diskmount.core import (
    EXTENSIONS,
    ensure_store,
    load_registry,
    save_registry,
    store_dir,
    validate_name,
    validate_size,
    write_image_file,
)
from diskmount.errors import DiskMountError


def run(args) -> str:
    name = validate_name(args.name)
    size_mb = validate_size(args.size)
    store = ensure_store(store_dir())
    registry = load_registry(store)
    if name in registry:
        raise DiskMountError(f"image already exists: {name}")
    filename = name + EXTENSIONS[args.format]
    path = store / filename
    if path.exists():
        raise DiskMountError(f"file already exists: {path}")
    write_image_file(path, size_mb, args.format)
    registry[name] = {
        "file": filename,
        "size_mb": size_mb,
        "format": args.format,
        "created": datetime.now(timezone.utc).date().isoformat(),
    }
    save_registry(store, registry)
    return "\n".join(
        [
            f"name: {name}",
            f"file: {path}",
            f"size: {size_mb} MB",
            f"format: {args.format}",
        ]
    )
