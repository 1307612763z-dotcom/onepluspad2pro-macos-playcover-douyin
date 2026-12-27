#!/bin/bash
# Set Douyin's macOS Catalyst UI scale.
#
# macOS Catalyst defaults to about 0.77. Raising this value makes the
# controls inside the window larger while the window stays resizable.
#
# Usage:
#   ./set_douyin_ui_scale.sh 1.0
#
# Final tested value: 1.0 (100%). The open upstream PRs also offer 1.15,
# 1.25, 1.5, 1.75 and 2.0. 1.25 is a fractional scale and can make some
# text/layers look soft; 1.5 was considered too large in the tested setup.
# Values outside 0.5-3.0 are rejected.
#
# Douyin must be closed. The key is read at app launch.

set -euo pipefail

SCALE="${1:-1.0}"

awk -v s="$SCALE" 'BEGIN { if (s + 0 < 0.5 || s + 0 > 3.0) exit 1 }' || {
  echo "Scale must be a number between 0.5 and 3.0 (example: 1.0)." >&2
  exit 1
}

if pgrep -f '/com.ss.iphone.ugc.Aweme.app/Aweme' >/dev/null 2>&1; then
  echo "Douyin is running. Quit it first." >&2
  exit 1
fi

PREF="$HOME/Library/Containers/com.ss.iphone.ugc.Aweme/Data/Library/Preferences/com.ss.iphone.ugc.Aweme.plist"
if [ ! -f "$PREF" ]; then
  echo "Douyin preferences not found: $PREF" >&2
  echo "Launch Douyin once first." >&2
  exit 1
fi

BACKUP_DIR="${BACKUP_DIR:-$HOME/Documents/PlayCover-Douyin-backup}"
mkdir -p "$BACKUP_DIR"
cp -p "$PREF" "$BACKUP_DIR/com.ss.iphone.ugc.Aweme.plist.before-ui-scale-$(date +%Y%m%d-%H%M%S)"

defaults write "$PREF" iOSMacScaleFactor -float "$SCALE"
defaults delete "$PREF" UINSLastUsedWindowScaleFactor 2>/dev/null || true

echo "iOSMacScaleFactor = $(defaults read "$PREF" iOSMacScaleFactor)"
echo "UINSLastUsedWindowScaleFactor cleared."
echo "Relaunch Douyin from PlayCover."
