"""Tests for the TEMP / TMP directory health check."""

from __future__ import annotations

from collections import namedtuple
from pathlib import Path

from win_dev_doctor.checks import temp_dir
from win_dev_doctor.models import Status

_Usage = namedtuple("_Usage", ["total", "used", "free"])


def test_healthy_temp_and_tmp(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setenv("TMP", str(tmp_path))
    monkeypatch.setattr(
        temp_dir.shutil,
        "disk_usage",
        lambda _p: _Usage(total=100 * 1024**3, used=50 * 1024**3, free=50 * 1024**3),
    )

    result = temp_dir.TempDirCheck().run()

    assert result.status is Status.OK
    assert "writable" in result.summary
    assert len(result.details) == 2


def test_unset_or_missing_temp_warns(monkeypatch, tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist"
    monkeypatch.delenv("TEMP", raising=False)
    monkeypatch.setenv("TMP", str(missing))

    result = temp_dir.TempDirCheck().run()

    assert result.status is Status.WARN
    assert any("TEMP is unset" in line for line in result.details)
    assert any("TMP points to missing directory" in line for line in result.details)
    assert result.fix_hint


def test_unwritable_temp_warns(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setenv("TMP", str(tmp_path))
    monkeypatch.setattr(temp_dir, "_probe_writable", lambda _p: "Permission denied")
    monkeypatch.setattr(
        temp_dir.shutil,
        "disk_usage",
        lambda _p: _Usage(total=100 * 1024**3, used=50 * 1024**3, free=50 * 1024**3),
    )

    result = temp_dir.TempDirCheck().run()

    assert result.status is Status.WARN
    assert any("not writable" in line for line in result.details)


def test_low_free_space_warns(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("TEMP", str(tmp_path))
    monkeypatch.setenv("TMP", str(tmp_path))
    monkeypatch.setattr(
        temp_dir.shutil,
        "disk_usage",
        lambda _p: _Usage(total=100 * 1024**3, used=99 * 1024**3, free=512 * 1024**2),
    )

    result = temp_dir.TempDirCheck().run()

    assert result.status is Status.WARN
    assert any("low free space" in line for line in result.details)


def test_temp_dir_check_is_discovered() -> None:
    from win_dev_doctor.registry import discover_checks

    checks = {check.id: check for check in discover_checks()}
    assert "temp-dir" in checks
