"""`script`: write ready-to-run mount and unmount scripts for an image.

DiskMount never mounts anything itself. It writes the script; the user
runs it with the OS tool the script drives (imdisk, losetup, hdiutil).
"""

from __future__ import annotations

from pathlib import Path

from diskmount.core import (
    detect_os,
    ensure_store,
    get_entry,
    load_registry,
    store_dir,
)


def script_names(name: str, os_name: str) -> tuple[str, str]:
    ext = ".bat" if os_name == "windows" else ".sh"
    return f"{name}-mount{ext}", f"{name}-unmount{ext}"


def build_scripts(
    name: str, image_path: Path, os_name: str, letter: str
) -> tuple[str, str]:
    file = str(image_path)
    if os_name == "windows":
        drive = (letter or "R").upper().rstrip(":") or "R"
        mount = f'@echo off\nimdisk -a -f "{file}" -m {drive}:\n'
        unmount = f"@echo off\nimdisk -d -m {drive}:\n"
        return mount, unmount
    if os_name == "linux":
        mount = (
            "#!/bin/sh\n"
            "set -e\n"
            f'LOOP=$(sudo losetup --find --show "{file}")\n'
            f'sudo mkdir -p "/mnt/{name}"\n'
            f'sudo mount "$LOOP" "/mnt/{name}"\n'
            f'echo "mounted {name} at /mnt/{name} on $LOOP"\n'
        )
        unmount = (
            "#!/bin/sh\n"
            "set -e\n"
            f'sudo umount "/mnt/{name}"\n'
            f'sudo losetup -d "$(losetup -j "{file}" | cut -d: -f1)"\n'
        )
        return mount, unmount
    mount = "#!/bin/sh\nset -e\n" + f'hdiutil attach "{file}"\n'
    unmount = "#!/bin/sh\nset -e\n" + f'hdiutil detach "/Volumes/{name}"\n'
    return mount, unmount


def run(args) -> str:
    store = ensure_store(store_dir())
    registry = load_registry(store)
    entry = get_entry(registry, args.name)
    os_name = args.os or detect_os()
    image_path = store / str(entry["file"])
    mount_name, unmount_name = script_names(args.name, os_name)
    mount_text, unmount_text = build_scripts(
        args.name, image_path, os_name, args.letter
    )
    mount_path = store / mount_name
    unmount_path = store / unmount_name
    mount_path.write_text(mount_text, encoding="utf-8")
    unmount_path.write_text(unmount_text, encoding="utf-8")
    if os_name != "windows":
        mount_path.chmod(0o755)
        unmount_path.chmod(0o755)
    return "\n".join(
        [
            f"mount script: {mount_path}",
            mount_text.rstrip("\n"),
            f"unmount script: {unmount_path}",
            unmount_text.rstrip("\n"),
        ]
    )
