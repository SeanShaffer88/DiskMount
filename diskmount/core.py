"""Shared helpers: the store, the registry, name/size rules, the VHD footer."""

from __future__ import annotations

import json
import os
import platform
import re
import struct
import uuid
from datetime import datetime, timezone
from pathlib import Path

from diskmount.errors import DiskMountError

ENV_VAR = "DISKMOUNT_DIR"
REGISTRY_NAME = "images.json"
MAX_SIZE_MB = 1048576
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
EXTENSIONS = {"raw": ".img", "vhd": ".vhd"}
MOUNT_TOOLS = {"windows": "imdisk", "linux": "losetup", "macos": "hdiutil"}


def store_dir() -> Path:
    """The store directory: $DISKMOUNT_DIR or ~/.diskmount."""
    raw = os.environ.get(ENV_VAR)
    if raw:
        return Path(raw).expanduser()
    return Path.home() / ".diskmount"


def registry_path(store: Path) -> Path:
    return store / REGISTRY_NAME


def ensure_store(store: Path) -> Path:
    store.mkdir(parents=True, exist_ok=True)
    return store


def load_registry(store: Path) -> dict:
    path = registry_path(store)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DiskMountError(f"cannot read registry {path}: {exc}") from None
    if not isinstance(data, dict):
        raise DiskMountError(f"registry {path} is not a JSON object")
    return data


def save_registry(store: Path, registry: dict) -> None:
    ensure_store(store)
    text = json.dumps(registry, indent=2, sort_keys=True) + "\n"
    registry_path(store).write_text(text, encoding="utf-8")


def validate_name(name: str) -> str:
    if not name or not NAME_RE.fullmatch(name):
        raise DiskMountError(
            "bad image name: use letters, digits, hyphen, underscore; "
            "start with a letter"
        )
    return name


def validate_size(size_mb: int) -> int:
    if not isinstance(size_mb, int) or isinstance(size_mb, bool):
        raise DiskMountError("size must be a whole number of MB")
    if size_mb < 1 or size_mb > MAX_SIZE_MB:
        raise DiskMountError(f"size must be between 1 and {MAX_SIZE_MB} MB")
    return size_mb


def get_entry(registry: dict, name: str) -> dict:
    if name not in registry:
        raise DiskMountError(f"no such image: {name}")
    return registry[name]


def detect_os() -> str:
    system = platform.system()
    if system == "Windows":
        return "windows"
    if system == "Darwin":
        return "macos"
    return "linux"


def print_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))

    def fmt(row) -> str:
        return "  ".join(
            str(c).ljust(widths[i]) for i, c in enumerate(row)
        ).rstrip()

    return "\n".join([fmt(headers)] + [fmt(r) for r in rows])


def _vhd_geometry(disk_size: int) -> tuple[int, int, int]:
    """Cylinder/head/sector geometry per the VHD spec."""
    total_sectors = disk_size // 512
    if total_sectors > 65535 * 16 * 255:
        total_sectors = 65535 * 16 * 255
    if total_sectors >= 65535 * 16 * 63:
        sectors_per_track = 255
        heads = 16
        cylinder_times_heads = total_sectors // sectors_per_track
    else:
        sectors_per_track = 17
        cylinder_times_heads = total_sectors // sectors_per_track
        heads = (cylinder_times_heads + 1023) // 1024
        if heads < 4:
            heads = 4
        if cylinder_times_heads >= heads * 1024 or heads > 16:
            sectors_per_track = 31
            heads = 16
            cylinder_times_heads = total_sectors // sectors_per_track
        if cylinder_times_heads >= heads * 1024:
            sectors_per_track = 63
            heads = 16
            cylinder_times_heads = total_sectors // sectors_per_track
    cylinders = cylinder_times_heads // heads
    return cylinders, heads, sectors_per_track


def vhd_footer(disk_size: int) -> bytes:
    """The 512-byte footer of a fixed-size VHD, per the VHD spec."""
    footer = bytearray(512)
    footer[0:8] = b"conectix"
    struct.pack_into(">I", footer, 8, 0x00000002)            # features
    struct.pack_into(">I", footer, 12, 0x00010000)           # format version
    struct.pack_into(">Q", footer, 16, 0xFFFFFFFFFFFFFFFF)   # data offset: fixed
    epoch = datetime(2000, 1, 1, tzinfo=timezone.utc)
    timestamp = int((datetime.now(timezone.utc) - epoch).total_seconds())
    struct.pack_into(">I", footer, 24, timestamp)
    footer[28:32] = b"dskm"                                  # creator application
    struct.pack_into(">I", footer, 32, 0x00010000)           # creator version
    footer[36:40] = b"Wi2k"                                  # creator host OS
    struct.pack_into(">Q", footer, 40, disk_size)            # original size
    struct.pack_into(">Q", footer, 48, disk_size)            # current size
    cylinders, heads, spt = _vhd_geometry(disk_size)
    struct.pack_into(">HBB", footer, 56, cylinders, heads, spt)
    struct.pack_into(">I", footer, 60, 2)                    # disk type: fixed
    footer[68:84] = uuid.uuid4().bytes                       # unique id
    # Byte 84 is the saved state (0); bytes 85..511 are reserved zeros.
    # The checksum is the one's complement of the sum of the whole footer
    # with the checksum field itself (bytes 64..67) set to zero.
    checksum = (~sum(footer)) & 0xFFFFFFFF
    struct.pack_into(">I", footer, 64, checksum)
    return bytes(footer)


def write_image_file(path: Path, size_mb: int, fmt: str) -> None:
    """Create the image file. Sparse where the OS allows: seek, then one byte.

    A raw image is exactly size_mb MiB. A fixed VHD is the data area plus
    its 512-byte footer appended at the end.
    """
    size = size_mb * 1024 * 1024
    with open(path, "wb") as fh:
        fh.seek(size - 1)
        fh.write(b"\0")
        if fmt == "vhd":
            fh.write(vhd_footer(size))
