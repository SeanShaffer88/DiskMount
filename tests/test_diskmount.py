"""DiskMount tests: tmp store via DISKMOUNT_DIR. No OS mount tools needed."""

from __future__ import annotations

import json
import os
import stat
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from diskmount import cli

MB = 1024 * 1024


@pytest.fixture()
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "store"
    monkeypatch.setenv("DISKMOUNT_DIR", str(d))
    return d


def registry(store: Path) -> dict:
    return json.loads((store / "images.json").read_text(encoding="utf-8"))


# ---------- create: raw ----------

def test_create_raw(store: Path, capsys: pytest.CaptureFixture[str]):
    rc = cli.main(["create", "scratch", "--size", "3"])
    assert rc == 0
    image = store / "scratch.img"
    assert image.exists()
    assert image.stat().st_size == 3 * MB
    entry = registry(store)["scratch"]
    assert entry["file"] == "scratch.img"
    assert entry["size_mb"] == 3
    assert entry["format"] == "raw"
    assert entry["created"]
    out = capsys.readouterr().out
    assert "scratch" in out
    assert str(image) in out
    assert "3 MB" in out


def test_create_raw_is_zero_filled(store: Path):
    assert cli.main(["create", "zeros", "--size", "1"]) == 0
    data = (store / "zeros.img").read_bytes()
    assert data == b"\0" * MB


# ---------- create: vhd ----------

def vhd_checksum_ok(footer: bytes) -> bool:
    stored = struct.unpack(">I", footer[64:68])[0]
    zeroed = bytearray(footer)
    zeroed[64:68] = b"\0\0\0\0"
    return stored == (~sum(zeroed)) & 0xFFFFFFFF


def test_create_vhd_footer(store: Path):
    rc = cli.main(["create", "vmdisk", "--size", "2", "--format", "vhd"])
    assert rc == 0
    image = store / "vmdisk.vhd"
    assert image.exists()
    assert image.stat().st_size == 2 * MB + 512
    footer = image.read_bytes()[-512:]
    assert footer[0:8] == b"conectix"
    assert struct.unpack(">I", footer[60:64])[0] == 2  # disk type: fixed
    assert struct.unpack(">Q", footer[40:48])[0] == 2 * MB  # original size
    assert struct.unpack(">Q", footer[48:56])[0] == 2 * MB  # current size
    assert vhd_checksum_ok(footer)
    entry = registry(store)["vmdisk"]
    assert entry["file"] == "vmdisk.vhd"
    assert entry["format"] == "vhd"
    assert entry["size_mb"] == 2


# ---------- validation ----------

@pytest.mark.parametrize("bad", ["1disk", "_disk", "bad name", "bad.name", "../evil", ""])
def test_create_bad_name(store: Path, bad: str):
    assert cli.main(["create", bad, "--size", "1"]) == 1
    assert not store.exists() or list(store.iterdir()) == []


@pytest.mark.parametrize("bad_size", ["0", "-1", "1048577"])
def test_create_bad_size(store: Path, bad_size: str):
    rc = cli.main(["create", "ok", "--size", bad_size])
    assert rc == 1
    assert not (store / "ok.img").exists()


def test_create_good_names(store: Path):
    assert cli.main(["create", "a", "--size", "1"]) == 0
    assert cli.main(["create", "Disk-2_x", "--size", "1"]) == 0


def test_create_duplicate_refused(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["create", "dup", "--size", "1"]) == 0
    capsys.readouterr()
    assert cli.main(["create", "dup", "--size", "1"]) == 1
    assert "already exists" in capsys.readouterr().err
    assert (store / "dup.img").stat().st_size == MB


# ---------- list ----------

def test_list_empty(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["list"]) == 0
    assert "no images" in capsys.readouterr().out


def test_list_populated(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["create", "alpha", "--size", "5"]) == 0
    assert cli.main(["create", "beta", "--size", "2", "--format", "vhd"]) == 0
    capsys.readouterr()
    assert cli.main(["list"]) == 0
    out = capsys.readouterr().out
    assert "alpha" in out and "beta" in out
    assert "raw" in out and "vhd" in out
    assert "5 MB" in out and "2 MB" in out
    assert "alpha.img" in out and "beta.vhd" in out


# ---------- script ----------

def test_script_windows(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["create", "win", "--size", "1"]) == 0
    capsys.readouterr()
    assert cli.main(["script", "win", "--os", "windows"]) == 0
    mount = store / "win-mount.bat"
    unmount = store / "win-unmount.bat"
    assert mount.exists() and unmount.exists()
    assert 'imdisk -a -f "' in mount.read_text(encoding="utf-8")
    assert "win.img" in mount.read_text(encoding="utf-8")
    assert "-m R:" in mount.read_text(encoding="utf-8")
    assert "imdisk -d -m R:" in unmount.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert str(mount) in out and str(unmount) in out
    assert "imdisk" in out


def test_script_windows_letter(store: Path):
    assert cli.main(["create", "win", "--size", "1"]) == 0
    assert cli.main(["script", "win", "--os", "windows", "--letter", "T"]) == 0
    assert "-m T:" in (store / "win-mount.bat").read_text(encoding="utf-8")
    assert "imdisk -d -m T:" in (store / "win-unmount.bat").read_text(encoding="utf-8")


def test_script_linux(store: Path):
    assert cli.main(["create", "lin", "--size", "1"]) == 0
    assert cli.main(["script", "lin", "--os", "linux"]) == 0
    mount = store / "lin-mount.sh"
    unmount = store / "lin-unmount.sh"
    assert mount.exists() and unmount.exists()
    mount_text = mount.read_text(encoding="utf-8")
    unmount_text = unmount.read_text(encoding="utf-8")
    assert "losetup" in mount_text and "mount" in mount_text
    assert "umount" in unmount_text and "losetup -d" in unmount_text
    for script_file in (mount, unmount):
        assert os.access(script_file, os.X_OK)
        if os.name != "nt":
            assert script_file.stat().st_mode & stat.S_IXUSR


def test_script_macos(store: Path):
    assert cli.main(["create", "mac", "--size", "1"]) == 0
    assert cli.main(["script", "mac", "--os", "macos"]) == 0
    mount = store / "mac-mount.sh"
    unmount = store / "mac-unmount.sh"
    assert "hdiutil attach" in mount.read_text(encoding="utf-8")
    assert "hdiutil detach" in unmount.read_text(encoding="utf-8")
    assert os.access(mount, os.X_OK)


def test_native_windows_vhd_is_read_only_and_named_for_the_exact_image(store: Path):
    assert cli.main(["create", "owned-vhd", "--size", "1", "--format", "vhd"]) == 0
    assert cli.main(["script", "owned-vhd", "--os", "windows", "--native-vhd"]) == 0
    mount = (store / "owned-vhd-mount.ps1").read_text(encoding="utf-8")
    dismount = (store / "owned-vhd-unmount.ps1").read_text(encoding="utf-8")
    assert "Join-Path $PSScriptRoot 'owned-vhd.vhd'" in mount and "-Access ReadOnly -NoDriveLetter" in mount
    assert "Dismount-DiskImage -ImagePath $image" in dismount
    assert "-PassThru" not in dismount
    assert cli.main(["script", "owned-vhd", "--os", "linux", "--native-vhd"]) == 1
    assert cli.main(["script", "owned-vhd", "--os", "windows", "--native-vhd", "--letter", "R"]) == 1
    assert cli.main(["remove", "owned-vhd", "--yes"]) == 0
    assert not (store / "owned-vhd-mount.ps1").exists()


def test_invalid_windows_drive_letter_does_not_write_scripts(store: Path):
    assert cli.main(["create", "win", "--size", "1"]) == 0
    assert cli.main(["script", "win", "--os", "windows", "--letter", "invalid"]) == 1
    assert not (store / "win-mount.bat").exists()


def test_script_rejects_a_registry_file_outside_the_store(store: Path):
    assert cli.main(["create", "owned", "--size", "1"]) == 0
    records = registry(store)
    records["owned"]["file"] = "../other.img"
    (store / "images.json").write_text(json.dumps(records), encoding="utf-8")
    assert cli.main(["script", "owned", "--os", "windows"]) == 1
    assert not (store / "owned-mount.bat").exists()


def test_script_unknown_image(store: Path):
    assert cli.main(["script", "ghost", "--os", "linux"]) == 1


# ---------- remove ----------

def test_remove_refused_without_yes(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["create", "keep", "--size", "1"]) == 0
    assert cli.main(["script", "keep", "--os", "linux"]) == 0
    capsys.readouterr()
    assert cli.main(["remove", "keep"]) == 1
    err = capsys.readouterr().err
    assert "--yes" in err
    assert "keep.img" in err
    assert (store / "keep.img").exists()
    assert (store / "keep-mount.sh").exists()
    assert "keep" in registry(store)


def test_remove_with_yes(store: Path):
    assert cli.main(["create", "gone", "--size", "1"]) == 0
    assert cli.main(["script", "gone", "--os", "windows"]) == 0
    assert cli.main(["script", "gone", "--os", "linux"]) == 0
    assert cli.main(["remove", "gone", "--yes"]) == 0
    assert not (store / "gone.img").exists()
    assert not (store / "gone-mount.bat").exists()
    assert not (store / "gone-unmount.bat").exists()
    assert not (store / "gone-mount.sh").exists()
    assert not (store / "gone-unmount.sh").exists()
    assert registry(store) == {}


def test_remove_unknown_image(store: Path):
    assert cli.main(["remove", "ghost", "--yes"]) == 1


# ---------- info ----------

def test_info_empty(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["info"]) == 0
    out = capsys.readouterr().out
    assert str(store) in out
    assert "images: 0" in out
    assert "total size: 0 MB" in out


def test_info_populated(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["create", "one", "--size", "4"]) == 0
    assert cli.main(["create", "two", "--size", "6", "--format", "vhd"]) == 0
    capsys.readouterr()
    assert cli.main(["info"]) == 0
    out = capsys.readouterr().out
    assert "images: 2" in out
    assert "total size: 10 MB" in out
    assert any(tool in out for tool in ("imdisk", "losetup", "hdiutil"))


# ---------- misc ----------

def test_quiet(store: Path, capsys: pytest.CaptureFixture[str]):
    assert cli.main(["create", "shh", "--size", "1", "--quiet"]) == 0
    assert capsys.readouterr().out == ""


def test_module_entry_point(store: Path):
    env = dict(os.environ)
    env["DISKMOUNT_DIR"] = str(store)
    root = Path(__file__).resolve().parent.parent
    proc = subprocess.run(
        [sys.executable, "-m", "diskmount", "info"],
        cwd=str(root), env=env, capture_output=True, text=True,
    )
    assert proc.returncode == 0
    assert "store:" in proc.stdout
