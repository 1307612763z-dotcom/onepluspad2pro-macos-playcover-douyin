#!/usr/bin/env python3
"""
Set the PlayCover per-app settings that make Douyin fill a resizable window.

Final values used in the tested setup:
  resolution = 6                     (Resizable; shown as
                                       settings.picker.adaptiveRes.6 in the
                                       current Chinese localization)
  resizableAspectRatioType = 0       (Free)
  resizableAspectRatioWidth/Height = 0
  customScaler = 2.0                 (render sharpness, NOT UI size)
  windowWidth = 1920, windowHeight = 1080

PlayCover must be closed, otherwise its in-memory settings can overwrite the
file when it next saves. Douyin must also be closed.
"""

from __future__ import annotations

import os
import plistlib
import pwd
import shutil
import subprocess
import time
from pathlib import Path


def real_home() -> Path:
    sudo_user = os.environ.get("SUDO_USER")
    if sudo_user:
        try:
            return Path(pwd.getpwnam(sudo_user).pw_dir)
        except KeyError:
            pass
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


REAL_HOME = real_home()
SETTINGS = (
    REAL_HOME
    / "Library/Containers/io.playcover.PlayCover/App Settings/com.ss.iphone.ugc.Aweme.plist"
)
BACKUP_ROOT = REAL_HOME / "Documents/PlayCover-Douyin-backup"

UPDATES = {
    "resolution": 6,
    "resizableAspectRatioType": 0,
    "resizableAspectRatioWidth": 0,
    "resizableAspectRatioHeight": 0,
    "customScaler": 2.0,
    "windowWidth": 1920,
    "windowHeight": 1080,
}


def process_running(pattern: str) -> bool:
    return subprocess.run(
        ["pgrep", "-f", pattern], text=True, capture_output=True
    ).returncode == 0


def main() -> None:
    if process_running("/Applications/PlayCover.app/Contents/MacOS/PlayCover"):
        raise SystemExit("PlayCover is running. Quit it first.")
    if process_running("/com.ss.iphone.ugc.Aweme.app/Aweme"):
        raise SystemExit("Douyin is running. Quit it first.")
    if not SETTINGS.exists():
        raise SystemExit(
            f"PlayCover settings not found: {SETTINGS}\n"
            "Launch PlayCover once after importing Douyin, then retry."
        )

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = BACKUP_ROOT / stamp
    backup_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SETTINGS, backup_dir / SETTINGS.name)

    with SETTINGS.open("rb") as f:
        data = plistlib.load(f)
    data.update(UPDATES)
    with SETTINGS.open("wb") as f:
        plistlib.dump(data, f, fmt=plistlib.FMT_BINARY)

    print(f"Updated: {SETTINGS}")
    print(f"Backup:  {backup_dir / SETTINGS.name}")
    for key, value in UPDATES.items():
        print(f"  {key} = {value}")
    print("\nLaunch PlayCover and Douyin. The window should now be resizable")
    print("and the content should fill the window.")


if __name__ == "__main__":
    main()
