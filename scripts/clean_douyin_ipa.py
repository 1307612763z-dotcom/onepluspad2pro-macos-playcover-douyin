#!/usr/bin/env python3
"""
Create a copy of the modified Douyin IPA with DouyinHelper.dylib removed.

This is optional: the other workflow is to import the original IPA and then
run fix_douyin_after_import.sh. Cleaning the IPA before import avoids the
initial crash and avoids needing to re-sign the installed app afterwards.

The main Aweme executable does not link DouyinHelper directly; LoadControl
scans Frameworks and loads it. Removing the dylib from the IPA therefore
prevents it from being loaded. PlayCover re-signs the app on import.

This script only operates on a file you already have. Do not redistribute
the modified IPA.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path


TARGET_SUFFIX = "/DouyinHelper.dylib"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Remove DouyinHelper.dylib from a copy of the Douyin IPA."
    )
    parser.add_argument("input_ipa", type=Path)
    parser.add_argument("output_ipa", type=Path)
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite output_ipa if it already exists",
    )
    args = parser.parse_args()

    src: Path = args.input_ipa
    dst: Path = args.output_ipa
    if not src.is_file():
        raise SystemExit(f"Input IPA not found: {src}")
    if dst.exists() and not args.force:
        raise SystemExit(f"Output already exists: {dst} (use --force to overwrite)")
    if src.resolve() == dst.resolve():
        raise SystemExit("Input and output must be different files.")

    removed = []
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            if info.filename.endswith(TARGET_SUFFIX):
                removed.append(info.filename)
                print(f"skip: {info.filename}")
                continue
            with zin.open(info, "r") as in_file, zout.open(info, "w") as out_file:
                shutil.copyfileobj(in_file, out_file, length=1024 * 1024)

    if not removed:
        print("DouyinHelper.dylib was not present; output is a copy of the input.")
    print(f"Wrote: {dst}")
    print(f"Removed entries: {len(removed)}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, zipfile.BadZipFile) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
