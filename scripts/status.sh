#!/bin/bash
# Read-only status summary for the PlayCover + Douyin setup.

set -u

PLAYCOVER_APP="${PLAYCOVER_APP:-/Applications/PlayCover.app}"
DOUYIN_APP="${DOUYIN_APP:-$HOME/Library/Containers/io.playcover.PlayCover/Applications/com.ss.iphone.ugc.Aweme.app}"
SETTINGS="$HOME/Library/Containers/io.playcover.PlayCover/App Settings/com.ss.iphone.ugc.Aweme.plist"
PREFS="$HOME/Library/Containers/com.ss.iphone.ugc.Aweme/Data/Library/Preferences/com.ss.iphone.ugc.Aweme.plist"

echo "== PlayCover =="
if [ -d "$PLAYCOVER_APP" ]; then
  echo "version: $(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$PLAYCOVER_APP/Contents/Info.plist" 2>/dev/null || echo '?')"
  echo "build:   $(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$PLAYCOVER_APP/Contents/Info.plist" 2>/dev/null || echo '?')"
  echo "signature: $(codesign -dv --verbose=2 "$PLAYCOVER_APP" 2>&1 | grep -E '^Signature=' | head -1 || true)"
  echo "PlayTools (embedded): $(shasum -a 256 "$PLAYCOVER_APP/Contents/Frameworks/PlayTools.framework/Versions/A/PlayTools" 2>/dev/null | awk '{print $1}')"
else
  echo "not installed at $PLAYCOVER_APP"
fi

echo
echo "== PlayTools (user copy) =="
USER_PT="$HOME/Library/Frameworks/PlayTools.framework/Versions/A/PlayTools"
if [ -f "$USER_PT" ]; then
  echo "$(shasum -a 256 "$USER_PT" | awk '{print $1}')  $USER_PT"
else
  echo "not present"
fi

echo
echo "== Douyin =="
if [ -d "$DOUYIN_APP" ]; then
  echo "version: $(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$DOUYIN_APP/Info.plist" 2>/dev/null || echo '?')"
  echo "build:   $(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$DOUYIN_APP/Info.plist" 2>/dev/null || echo '?')"
  if [ -f "$DOUYIN_APP/Frameworks/DouyinHelper.dylib" ]; then
    echo "DouyinHelper.dylib: PRESENT (crashing plugin still there)"
  else
    echo "DouyinHelper.dylib: absent"
  fi
  echo "other plugin files:"
  find "$DOUYIN_APP/Frameworks" -maxdepth 1 -name '*.dylib' -print 2>/dev/null | sed 's#.*/##' | sort | sed 's/^/  /'
else
  echo "not imported"
fi

echo
echo "== PlayCover per-app settings =="
if [ -f "$SETTINGS" ]; then
  for key in resolution resizableAspectRatioType customScaler windowWidth windowHeight; do
    printf '  %s = ' "$key"
    defaults read "$SETTINGS" "$key" 2>/dev/null || echo '?'
  done
else
  echo "settings plist not found"
fi

echo
echo "== Catalyst UI scale =="
if [ -f "$PREFS" ]; then
  printf '  iOSMacScaleFactor = '
  defaults read "$PREFS" iOSMacScaleFactor 2>/dev/null || echo '(unset, system default ~0.77)'
  if defaults read "$PREFS" UINSLastUsedWindowScaleFactor >/dev/null 2>&1; then
    echo "  UINSLastUsedWindowScaleFactor: present"
  else
    echo "  UINSLastUsedWindowScaleFactor: absent"
  fi
else
  echo "preferences plist not found"
fi

echo
echo "== Running processes =="
pgrep -fl '/Applications/PlayCover.app/Contents/MacOS/PlayCover' || echo "PlayCover: not running"
pgrep -fl '/com.ss.iphone.ugc.Aweme.app/Aweme' || echo "Douyin: not running"

echo
echo "== Recent Douyin crash reports =="
find "$HOME/Library/Logs/DiagnosticReports" -maxdepth 1 -name 'Aweme-*.ips' -mmin -120 -print 2>/dev/null | tail -5 || true
