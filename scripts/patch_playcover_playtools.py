#!/usr/bin/env python3
"""
Patch PlayTools inside PlayCover 4.0.0-prerelease (build 1633).

Two fixes are applied:
  1. ue_fix_filename(): only call getlogin_r() for Unreal Engine apps.
     This avoids the getlogin_r mutex deadlock seen with Douyin.
  2. Disable the DYLD_INTERPOSE entries for open/stat/access/rename/unlink.
     Douyin's runtime fishhook can otherwise recurse into PlayTools' file
     interposers and freeze the app.

The script is intentionally version-specific: it refuses to run on an
unknown PlayCover build or unknown PlayTools binary layout.

Run it as the logged-in user, with PlayCover and Douyin quit. If
/Applications/PlayCover.app is not writable, run with sudo. The script uses
the real user's home directory for the user-level PlayTools framework and
for backups even when invoked via sudo.
"""

from __future__ import annotations

import hashlib
import os
import plistlib
import pwd
import shutil
import subprocess
import sys
import time
from pathlib import Path


EXPECTED_BUILD = "1633"
EXPECTED_PLAYTOOLS_VERSION = "1.1.7"
ORIGINAL_PLAYTOOLS_SHA256 = "87e13cc0e3e3a96e0326a23130e9fdf089285e9ed4d4f0225584823b46d24df5"

PLAYCOVER_APP = Path(os.environ.get("PLAYCOVER_APP", "/Applications/PlayCover.app"))
EMBEDDED_FRAMEWORK = PLAYCOVER_APP / "Contents/Frameworks/PlayTools.framework"
EMBEDDED_BINARY = EMBEDDED_FRAMEWORK / "Versions/A/PlayTools"


def real_home() -> Path:
    sudo_user = os.environ.get("SUDO_USER")
    if sudo_user:
        try:
            return Path(pwd.getpwnam(sudo_user).pw_dir)
        except KeyError:
            pass
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


REAL_HOME = real_home()
USER_FRAMEWORK = REAL_HOME / "Library/Frameworks/PlayTools.framework"
USER_BINARY = USER_FRAMEWORK / "Versions/A/PlayTools"
BACKUP_ROOT = Path(
    os.environ.get("BACKUP_DIR", REAL_HOME / "Documents/PlayCover-PlayTools-backup")
)

# The PlayTools binary is a universal/fat file with one arm64 slice at 0x4000.
# The addresses below are file offsets, not VM addresses.
GETLOGIN_OFFSET = 0x9484
GETLOGIN_ORIGINAL = bytes.fromhex(
    "a01200b000c01791017f80521b080794"
    "281300b008a168391f05007141010054"
)
GETLOGIN_PATCHED = bytes.fromhex(
    "281300b008a168391f050071c1010054"
    "a01200b000c01791017f805217080794"
)

# __DATA,__interpose entries. Each entry is:
#   [8-byte replacement pointer][8-byte original-function bind pointer]
# Copying the second pointer over the first makes the interposition a no-op.
INTERPOSE_ENTRIES = {
    0x25E588: ("open", "d44f000000001000"),
    0x25E598: ("stat", "3450000000001000"),
    0x25E5A8: ("access", "5850000000001000"),
    0x25E5B8: ("rename", "7c50000000001000"),
    0x25E5C8: ("unlink", "b050000000001000"),
}


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    result = subprocess.run(cmd, text=True, capture_output=True)
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    if result.returncode != 0:
        raise SystemExit(f"command failed ({result.returncode}): {' '.join(cmd)}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def process_running(pattern: str) -> bool:
    return subprocess.run(
        ["pgrep", "-f", pattern], text=True, capture_output=True
    ).returncode == 0


def ensure_not_running() -> None:
    if process_running(str(PLAYCOVER_APP / "Contents/MacOS/PlayCover")):
        raise SystemExit("PlayCover is running. Quit PlayCover and try again.")
    if process_running("/com.ss.iphone.ugc.Aweme.app/Aweme"):
        raise SystemExit("Douyin is running. Quit Douyin and try again.")


def check_version() -> None:
    info_path = PLAYCOVER_APP / "Contents/Info.plist"
    with info_path.open("rb") as f:
        info = plistlib.load(f)
    build = str(info.get("CFBundleVersion", ""))
    if build != EXPECTED_BUILD:
        raise SystemExit(
            f"Unsupported PlayCover build: {build!r}. "
            f"This patch is only for PlayCover 4.0.0-prerelease build {EXPECTED_BUILD}."
        )

    pt_info = EMBEDDED_FRAMEWORK / "Versions/A/Resources/Info.plist"
    with pt_info.open("rb") as f:
        pt = plistlib.load(f)
    version = str(pt.get("CFBundleShortVersionString", ""))
    if version != EXPECTED_PLAYTOOLS_VERSION:
        raise SystemExit(
            f"Unsupported PlayTools version: {version!r}. "
            f"Expected {EXPECTED_PLAYTOOLS_VERSION}."
        )

    print(f"PlayCover build: {build}")
    print(f"PlayTools version: {version}")
    print(f"PlayTools original SHA-256: {ORIGINAL_PLAYTOOLS_SHA256}")


def patch_binary(path: Path) -> bool:
    data = bytearray(path.read_bytes())
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise SystemExit(f"{path} is not the expected fat Mach-O binary")
    if len(data) <= max(
        GETLOGIN_OFFSET + 32,
        max(off + 16 for off in INTERPOSE_ENTRIES),
    ):
        raise SystemExit(f"{path} is unexpectedly short")

    changed = False

    current = bytes(data[GETLOGIN_OFFSET : GETLOGIN_OFFSET + 32])
    if current == GETLOGIN_ORIGINAL:
        data[GETLOGIN_OFFSET : GETLOGIN_OFFSET + 32] = GETLOGIN_PATCHED
        changed = True
        print("  patched ue_fix_filename (skip getlogin_r for non-UE apps)")
    elif current == GETLOGIN_PATCHED:
        print("  ue_fix_filename already patched")
    else:
        raise SystemExit(
            f"Unexpected bytes at file offset {GETLOGIN_OFFSET:#x}; "
            "this PlayTools build is not the one this script targets."
        )

    for offset, (name, expected_first_hex) in INTERPOSE_ENTRIES.items():
        first = bytes(data[offset : offset + 8])
        second = bytes(data[offset + 8 : offset + 16])
        expected_first = bytes.fromhex(expected_first_hex)
        if first == second:
            print(f"  {name}: interposition already disabled")
        elif first == expected_first:
            data[offset : offset + 8] = second
            changed = True
            print(f"  {name}: interposition disabled")
        else:
            raise SystemExit(
                f"Unexpected interpose entry for {name} at {offset:#x}; "
                "this PlayTools build is not the one this script targets."
            )

    if changed:
        path.write_bytes(data)
    return changed


def backup() -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = BACKUP_ROOT / stamp
    backup_dir.mkdir(parents=True, exist_ok=False)
    shutil.copytree(PLAYCOVER_APP, backup_dir / "PlayCover.app", symlinks=True)
    if USER_FRAMEWORK.exists():
        shutil.copytree(USER_FRAMEWORK, backup_dir / "PlayTools.framework", symlinks=True)
    (backup_dir / "sha256-before.txt").write_text(
        f"{sha256(EMBEDDED_BINARY)}  {EMBEDDED_BINARY}\n"
        + (
            f"{sha256(USER_BINARY)}  {USER_BINARY}\n"
            if USER_BINARY.exists()
            else ""
        ),
        encoding="utf-8",
    )
    return backup_dir


def main() -> None:
    ensure_not_running()
    check_version()

    if not EMBEDDED_BINARY.exists():
        raise SystemExit(f"PlayTools binary not found: {EMBEDDED_BINARY}")
    if not os.access(PLAYCOVER_APP, os.W_OK):
        raise SystemExit(
            "PlayCover.app is not writable by this user. "
            "Re-run with sudo (the script keeps backups in the real user's home)."
        )

    print("\nBacking up...")
    backup_dir = backup()
    print(f"Backup: {backup_dir}")

    print("\nPatching embedded PlayTools...")
    patch_binary(EMBEDDED_BINARY)

    if USER_BINARY.exists():
        print("\nPatching user PlayTools copy...")
        patch_binary(USER_BINARY)
    else:
        print("\nUser PlayTools copy not found; PlayCover will create it on launch.")

    print("\nRe-signing PlayTools frameworks...")
    run(["codesign", "--force", "--sign", "-", str(EMBEDDED_FRAMEWORK)])
    if USER_FRAMEWORK.exists():
        run(["codesign", "--force", "--sign", "-", str(USER_FRAMEWORK)])

    print("\nRe-signing PlayCover.app (ad-hoc, no restricted entitlements)...")
    # Do not pass the original application-identifier/team-id entitlements here:
    # on this setup an ad-hoc signature carrying them failed to launch.
    run(["codesign", "--force", "--sign", "-", str(PLAYCOVER_APP)])

    print("\nVerifying...")
    run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(PLAYCOVER_APP)])
    print("\nDone. Launch PlayCover and start Douyin.")
    print("If PlayCover updates, re-run this script against the new version only")
    print("after checking that the PlayTools offsets still match.")


if __name__ == "__main__":
    main()
