# Changelog

## [Unreleased]

## [1.1.0] - 2026-12-19

### Added
- Optional native Windows read-only VHD mount and exact-path detach scripts through --native-vhd, without ImDisk or an assigned drive letter.

### Fixed
- Validate script drive letters, file names and paths; refuse linked image files.
- Re-running a release leaves its published archive untouched.

### Verified
- Exact generated scripts mounted and detached a 64 MiB test VHD in an isolated Windows 11 VM without changing its file hash.

## [1.0.0] - 2026-12-18

### Added
- `create` command: make a disk image file in the store with `--size MB` (1 to 1048576) and register it; names are validated (letters, digits, hyphen, underscore; must start with a letter) and duplicate names are refused.
- Raw format: zero-filled image file, sparse where the OS allows.
- VHD format: fixed-size VHD with a real 512-byte footer per the spec — conectix signature, geometry, and a valid checksum.
- `list` command: one table of registered images with name, format, size, file, and created date.
- `script` command: write ready-to-run `<name>-mount` and `<name>-unmount` scripts next to the image — ImDisk `.bat` files for Windows (drive letter via `--letter`), `losetup` + `mount` shell scripts for Linux, `hdiutil` shell scripts for macOS; `--os windows|linux|macos` overrides detection, and shell scripts are made executable.
- `remove` command: delete an image file, its registry entry, and its scripts; the only delete in the tool, it requires `--yes` and only touches files inside the store.
- `info` command: store path, image count, total size, detected OS, and the mount tool its scripts would use.
- The store is one directory (`$DISKMOUNT_DIR` or `~/.diskmount`) with a JSON registry; nothing outside the store is ever touched.
- Honest scope: DiskMount never mounts anything itself and needs no kernel driver; the scripts it writes drive ImDisk, losetup, or hdiutil.
- Global `--quiet`; plain errors on stderr with non-zero exit codes.
- Python standard library only at runtime.

### Changed
-

### Deprecated
-

### Removed
-

### Fixed
-

### Security
-
