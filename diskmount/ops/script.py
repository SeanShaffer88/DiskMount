"""`script`: write ready-to-run mount and unmount scripts for an image.

DiskMount never mounts anything itself. It writes the script; the user
runs it with the OS tool the script drives (imdisk, losetup, hdiutil).
"""

from __future__ import annotations

from pathlib import Path
import re
import shlex

from diskmount.core import (
    EXTENSIONS,
    detect_os,
    ensure_store,
    get_entry,
    load_registry,
    store_dir,
    validate_name,
)

from diskmount.errors import DiskMountError


def script_names(name: str, os_name: str) -> tuple[str, str]:
    ext = ".bat" if os_name == "windows" else ".sh"
    return f"{name}-mount{ext}", f"{name}-unmount{ext}"


def build_scripts(
    name: str, image_path: Path, os_name: str, letter: str
) -> tuple[str, str]:
    path = str(image_path)
    if os_name == "windows":
        drive = (letter or "R").upper()
        if not re.fullmatch("[A-Z]:?", drive, flags=re.ASCII):
            raise DiskMountError("drive letter must be A through Z, with an optional colon")
        drive = drive.rstrip(":")
        if any(char in path for char in ('"', "\r", "\n")):
            raise DiskMountError("this image path cannot be represented in a Windows batch script")
        file = path.replace("%", "%%")
        mount = f'@echo off\nsetlocal DisableDelayedExpansion\nimdisk -a -f "{file}" -m {drive}:\n'
        unmount = f"@echo off\nimdisk -d -m {drive}:\n"
        return mount, unmount
    file = shlex.quote(path)
    if os_name == "linux":
        mount = (
            "#!/bin/sh\n"
            "set -e\n"
            f'LOOP=$(sudo losetup --find --show {file})\n'
            f'sudo mkdir -p "/mnt/{name}"\n'
            f'sudo mount "$LOOP" "/mnt/{name}"\n'
            f'echo "mounted {name} at /mnt/{name} on $LOOP"\n'
        )
        unmount = (
            "#!/bin/sh\n"
            "set -e\n"
            f'sudo umount "/mnt/{name}"\n'
            f'sudo losetup -d "$(losetup -j {file} | cut -d: -f1)"\n'
        )
        return mount, unmount
    mount = "#!/bin/sh\nset -e\n" + f'hdiutil attach {file}\n'
    unmount = "#!/bin/sh\nset -e\n" + f'hdiutil detach "/Volumes/{name}"\n'
    return mount, unmount



def native_vhd_scripts(filename: str) -> tuple[str, str]:
    common = (
        "$ErrorActionPreference = 'Stop'\n"
        f"$image = Join-Path $PSScriptRoot '{filename}'\n"
        "if (-not (Test-Path -LiteralPath $image -PathType Leaf)) { throw 'VHD file not found.' }\n"
        "$file = Get-Item -LiteralPath $image\n"
        "if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Linked VHD refused.' }\n"
    )
    mount = common + (
        "if ((Get-DiskImage -ImagePath $image).Attached) { throw 'VHD is already attached.' }\n"
        "Mount-DiskImage -ImagePath $image -Access ReadOnly -NoDriveLetter -PassThru\n"
    )
    unmount = common + (
        "if (-not (Get-DiskImage -ImagePath $image).Attached) { throw 'VHD is not attached.' }\n"
        "Dismount-DiskImage -ImagePath $image\n"
    )
    return mount, unmount

def run(args) -> str:
    name = validate_name(args.name)
    store = ensure_store(store_dir()).resolve()
    registry = load_registry(store)
    entry = get_entry(registry, name)
    os_name = args.os or detect_os()
    fmt = entry.get("format") if isinstance(entry, dict) else None
    if not isinstance(fmt, str) or fmt not in EXTENSIONS:
        raise DiskMountError("invalid image registry record")
    filename = name + EXTENSIONS[fmt]
    if entry.get("file") != filename:
        raise DiskMountError("registry image path does not match the registered name")
    image_path = store / filename
    if not image_path.is_file() or image_path.resolve() != image_path:
        raise DiskMountError("expected a regular image inside the store")
    if args.native_vhd:
        if os_name != "windows" or fmt != "vhd" or args.letter is not None:
            raise DiskMountError("--native-vhd requires a Windows VHD and no drive letter")
        mount_name, unmount_name = f"{name}-mount.ps1", f"{name}-unmount.ps1"
        mount_text, unmount_text = native_vhd_scripts(filename)
    else:
        mount_name, unmount_name = script_names(name, os_name)
        mount_text, unmount_text = build_scripts(name, image_path, os_name, args.letter or "")
    mount_path = store / mount_name
    unmount_path = store / unmount_name
    for target in (mount_path, unmount_path):
        if target.resolve() != target:
            raise DiskMountError("refusing to overwrite a linked script")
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
