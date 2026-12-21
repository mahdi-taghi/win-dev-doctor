"""Check TEMP and TMP directories for existence, writability, and free space."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from win_dev_doctor.checks.caches import format_bytes
from win_dev_doctor.models import BaseCheck, CheckResult, Status

MIN_TEMP_FREE_BYTES = 2 * 1024**3
MIN_TEMP_FREE_TEXT = f"{MIN_TEMP_FREE_BYTES / 1024**3:g} GB"


def _probe_writable(directory: Path) -> str | None:
    try:
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".wdd-probe-", delete=True):
            pass
    except OSError as exc:
        return str(exc)
    return None


class TempDirCheck(BaseCheck):
    id = "temp-dir"
    name = "TEMP / TMP Directories"
    category = "disk"
    description = (
        "Verify TEMP and TMP point to existing writable directories with sufficient free space."
    )
    order = 72

    def run(self) -> CheckResult:
        issues: list[str] = []
        details: list[str] = []
        probed: dict[Path, tuple[str | None, int | None, str | None]] = {}

        for var in ("TEMP", "TMP"):
            raw = os.environ.get(var, "").strip()
            if not raw:
                issues.append(f"{var} is unset")
                continue

            path = Path(raw)
            if not path.is_dir():
                issues.append(f"{var} points to missing directory: {raw}")
                continue

            key = path.resolve()
            if key not in probed:
                write_err = _probe_writable(path)
                free_bytes: int | None = None
                usage_err: str | None = None
                try:
                    free_bytes = shutil.disk_usage(path).free
                except OSError as exc:
                    usage_err = str(exc)
                probed[key] = (write_err, free_bytes, usage_err)
            else:
                write_err, free_bytes, usage_err = probed[key]

            if write_err is not None:
                issues.append(f"{var} ({raw}) is not writable: {write_err}")
            if usage_err is not None:
                issues.append(f"{var} ({raw}) free space unreadable: {usage_err}")
            elif free_bytes is not None:
                details.append(f"{var}={raw} ({format_bytes(free_bytes)} free)")
                if free_bytes < MIN_TEMP_FREE_BYTES:
                    issues.append(
                        f"{var} ({raw}) has low free space: "
                        f"{format_bytes(free_bytes)} (< {MIN_TEMP_FREE_TEXT})"
                    )

        if issues:
            return CheckResult(
                check_id=self.id,
                name=self.name,
                category=self.category,
                status=Status.WARN,
                summary=f"{len(issues)} TEMP/TMP directory issue(s) found",
                details=issues + details,
                fix_hint=(
                    "Ensure TEMP and TMP point to existing, writable folders on a drive with "
                    f"at least {MIN_TEMP_FREE_TEXT} free (or run `wdd clean` to reclaim space)."
                ),
            )

        return CheckResult(
            check_id=self.id,
            name=self.name,
            category=self.category,
            status=Status.OK,
            summary=f"TEMP and TMP are writable with >= {MIN_TEMP_FREE_TEXT} free",
            details=details,
        )
