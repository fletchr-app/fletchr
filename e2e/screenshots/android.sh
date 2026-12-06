#!/usr/bin/env bash
# Store screenshots on a running Android emulator (Google APIs image, so adb root works), English and German.
# Called by .github/workflows/store-screenshots.yml; locally the same with an emulator and the APK installed.
#
# Environment: DEMO_EMAIL, DEMO_PASSWORD, OUT (folder for the PNGs). Maestro on the PATH.
# Maestro's own output records the typed text, the password included: it goes to a temporary folder that is deleted.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
app_id=${APP_ID:-de.fletchr.app.dev}
raw=$(mktemp -d)
trap 'rm -rf "$raw" "$HOME/.maestro/tests"' EXIT

adb root >/dev/null
adb wait-for-device

booted() { [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; }

for pair in en:en-US:English de:de-DE:Deutsch; do
  IFS=: read -r lang locale language <<<"$pair"
  # The device language decides the date formats; the app's own setting (in the flow) the texts.
  # 2:1 (Play wants the longer side at most twice the shorter) and dark, set before the restart so the status bar is laid out for it.
  adb shell wm size 1080x2160
  adb shell cmd uimode night yes
  adb shell "setprop persist.sys.locale $locale; stop; sleep 2; start"
  sleep 10
  for _ in $(seq 1 60); do booted && break; sleep 3; done
  booted || { echo "::error::the emulator did not come back after the language change"; exit 1; }
  sleep 10

  # A clean status bar.
  adb shell settings put global sysui_demo_allowed 1
  demo() { adb shell am broadcast -a com.android.systemui.demo -e command "$@" >/dev/null; }
  demo enter
  demo clock -e hhmm 0941
  demo battery -e level 100 -e plugged false
  demo network -e wifi show -e level 4 -e fully true
  demo network -e mobile hide
  demo notifications -e visible false

  maestro test "$here/store.yaml" --test-output-dir "$raw/$lang" \
    -e APP_ID="$app_id" -e EMAIL="$DEMO_EMAIL" -e PASSWORD="$DEMO_PASSWORD" -e LANGUAGE="$language" -e SHOTS_LANG="$lang"

  mkdir -p "$OUT/$lang"
  find "$raw/$lang" -path '*/takeScreenshot/*.png' -exec cp {} "$OUT/$lang/" \;
  demo exit
done

ls -R "$OUT"
