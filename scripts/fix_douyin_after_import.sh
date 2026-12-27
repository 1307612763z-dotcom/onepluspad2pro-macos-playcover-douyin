#!/bin/bash
# Remove the crashing DouyinHelper.dylib from an already imported Douyin app,
# then re-sign the app ad-hoc. Run this after importing the original IPA.
#
# Usage:
#   ./fix_douyin_after_import.sh
#
# The app must be closed. The original DouyinHelper.dylib is backed up before
# removal. Re-importing the original IPA restores it, so run this again.

set -euo pipefail

APP="${DOUYIN_APP:-$HOME/Library/Containers/io.playcover.PlayCover/Applications/com.ss.iphone.ugc.Aweme.app}"
BACKUP_ROOT="${BACKUP_DIR:-$HOME/Documents/PlayCover-Douyin-backup}"
STAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="$BACKUP_ROOT/$STAMP"

if pgrep -f '/com.ss.iphone.ugc.Aweme.app/Aweme' >/dev/null 2>&1; then
  echo "Douyin is running. Quit it first." >&2
  exit 1
fi
if pgrep -f '/Applications/PlayCover.app/Contents/MacOS/PlayCover' >/dev/null 2>&1; then
  echo "PlayCover is running. Quit it first." >&2
  exit 1
fi
if [ ! -d "$APP" ]; then
  echo "Douyin app not found: $APP" >&2
  echo "Import the IPA in PlayCover first." >&2
  exit 1
fi

BUNDLE_ID="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$APP/Info.plist" 2>/dev/null || true)"
if [ "$BUNDLE_ID" != "com.ss.iphone.ugc.Aweme" ]; then
  echo "Unexpected bundle id: $BUNDLE_ID" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"

if [ -f "$APP/Frameworks/DouyinHelper.dylib" ]; then
  echo "Backing up DouyinHelper.dylib..."
  cp -p "$APP/Frameworks/DouyinHelper.dylib" "$BACKUP_DIR/DouyinHelper.dylib"
  echo "Removing DouyinHelper.dylib..."
  rm "$APP/Frameworks/DouyinHelper.dylib"
else
  echo "DouyinHelper.dylib is already absent."
fi

# Preserve whatever PlayCover put in the app's current signature. Do not use
# the original IPA's iOS entitlements here; PlayCover's ad-hoc sandbox
# entitlements are what the working app uses.
ENTITLEMENTS="$BACKUP_DIR/Aweme.entitlements.plist"
codesign -d --entitlements :- "$APP" > "$ENTITLEMENTS" 2>/dev/null || true

echo "Re-signing Douyin app..."
if grep -q '<plist' "$ENTITLEMENTS"; then
  codesign --force --sign - --entitlements "$ENTITLEMENTS" "$APP"
else
  rm -f "$ENTITLEMENTS"
  codesign --force --sign - "$APP"
fi

echo "Verifying signature..."
codesign --verify --deep --strict --verbose=2 "$APP"

echo
echo "Done. The other injected plugins remain in place."
echo "If you import the original IPA again, run this script again."
