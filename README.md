# DiskMount

A small, fast, CLI-first virtual-disk image manager. It is a purpose-built slice of ImDisk: create disk image files, keep them in one registry, and write ready-to-run mount scripts for your OS.

DiskMount is honest about the split: it manages image **files** and a small registry, and it writes mount **scripts**. It never mounts anything itself, and its core work needs no kernel driver.

## Install

```sh
pip install .
```

Python 3.10 or newer. That is the only requirement.

## The store

Everything lives in one store directory:

- `$DISKMOUNT_DIR` when set, else `~/.diskmount`.

The store holds the image files and one registry file, `images.json`, which maps each image name to its file, size, format, and creation date. DiskMount never touches any path outside the store.

## Commands

### create — a new image file

```sh
diskmount create scratch --size 512
diskmount create vm-disk --size 4096 --format vhd
```

Names use letters, digits, hyphen, and underscore, and start with a letter. Size is 1 to 1048576 MB. An existing name is refused.

- `raw` (default): a zero-filled image file, sparse where the OS allows. Extension `.img`.
- `vhd`: a fixed-size VHD — the data area plus a real 512-byte VHD footer (conectix signature, geometry, and checksum per the spec). Extension `.vhd`.

### list — every registered image

```sh
diskmount list
```

One table: name, format, size, file, created date.

### script — ready-to-run mount scripts

```sh
diskmount script scratch
diskmount script scratch --os windows --letter R
diskmount script scratch --os linux
diskmount script scratch --os macos
diskmount script vm-disk --os windows --native-vhd
```

Use --native-vhd on Windows 11 with a fixed VHD to generate PowerShell
scripts instead of using ImDisk. The mount is read-only and assigns no
drive letter. The scripts act on the named VHD next to them and may need
administrator privileges. Generating scripts does not mount anything.

Writes two files next to the image, `<name>-mount` and `<name>-unmount`, for the detected OS (or the `--os` you pass), and prints their paths and contents:

- Windows: `.bat` files driving ImDisk — `imdisk -a -f "<file>" -m R:` to mount (drive letter from `--letter`, default `R`), `imdisk -d -m R:` to unmount.
- Linux: `.sh` files (made executable) using `losetup` + `mount`, and `umount` + `losetup -d`.
- macOS: `.sh` files (made executable) using `hdiutil attach` / `hdiutil detach`.

You run the script yourself, with the OS tool installed and whatever rights that tool needs.

### remove — delete an image

```sh
diskmount remove scratch          # prints what would be removed, refuses
diskmount remove scratch --yes    # deletes
```

Deletes the image file, its registry entry, and its script files when present. This is the only delete in the tool, and it only touches files inside the store.

### info — store and OS

```sh
diskmount info
```

Store path, image count, total size, the detected OS, and the mount tool its scripts would use (`imdisk` / `losetup` / `hdiutil`).

## Scope — what DiskMount does not do

- It does not mount or unmount anything. It writes scripts; the scripts do the mounting.
- Mounting needs the real tool: ImDisk on Windows, or root tools (`losetup`, `mount`) on Linux, or `hdiutil` on macOS.
- No formatting, no partitioning, no filesystem work inside images.
- No dynamic or differencing VHDs. Fixed VHD only.

## Safety rules

- Nothing outside the store is ever created, changed, or deleted.
- `remove` is the only delete, it needs `--yes`, and it only removes the image, its registry entry, and its own scripts.
- Plain errors on stderr with non-zero exit codes. No tracebacks for expected errors.
- Global `--quiet` for scriptable runs.

## License

MIT, copyright Sean Shaffer.
