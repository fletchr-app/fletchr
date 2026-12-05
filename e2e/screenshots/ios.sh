#!/usr/bin/env bash
# Store screenshots on an iOS simulator (the largest Pro Max the runner has, for Apple's 6.9 inch set), English and German.
# Called by .github/workflows/store-screenshots.yml.
#
# Environment: APP (path to the simulator build App.app), DEMO_EMAIL, DEMO_PASSWORD, OUT (folder for the PNGs), optional DEBUG_OUT (the screen of a failed run). Maestro on the PATH.
# Maestro's own output records the typed text, the password included: it goes to a temporary folder that is deleted.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
raw=$(mktemp -d)
trap 'rm -rf "$raw" "$HOME/.maestro/tests"' EXIT

runtime=$(xcrun simctl list runtimes -j | python3 -c "import json,sys; r=[x for x in json.load(sys.stdin)['runtimes'] if x['platform']=='iOS' and x['isAvailable']]; print(r[-1]['identifier'])")
type=$(xcrun simctl list devicetypes -j | python3 -c "
import json, re, sys
names = [(d['name'], d['identifier']) for d in json.load(sys.stdin)['devicetypes'] if re.fullmatch(r'iPhone \d+ Pro Max', d['name'])]
print(sorted(names, key=lambda n: int(n[0].split()[1]))[-1][1])")
echo "runtime $runtime, device type $type"
udid=$(xcrun simctl create store "$type" "$runtime")

for pair in en:en_US:English de:de_DE:Deutsch; do
  IFS=: read -r lang locale language <<<"$pair"
  # The device language decides the date formats; the app's own setting (in the flow) the texts. It applies from the next boot.
  xcrun simctl boot "$udid"
  xcrun simctl bootstatus "$udid" -b
  xcrun simctl spawn "$udid" defaults write -g AppleLanguages -array "$lang"
  xcrun simctl spawn "$udid" defaults write -g AppleLocale -string "$locale"
  xcrun simctl shutdown "$udid"
  xcrun simctl boot "$udid"
  xcrun simctl bootstatus "$udid" -b

  xcrun simctl ui "$udid" appearance dark
  xcrun simctl status_bar "$udid" override --time 9:41 --dataNetwork wifi --wifiMode active --wifiBars 3 \
    --cellularMode active --cellularBars 4 --batteryState charged --batteryLevel 100
  xcrun simctl install "$udid" "$APP"

  if ! maestro --device "$udid" test "$here/store.yaml" --test-output-dir "$raw/$lang" \
    -e APP_ID=de.fletchr.app -e EMAIL="$DEMO_EMAIL" -e PASSWORD="$DEMO_PASSWORD" -e LANGUAGE="$language" -e SHOTS_LANG="$lang"; then
    # The screen as it was when the flow failed (the UI tree only, not Maestro's command log), for the next fix.
    if [ -n "${DEBUG_OUT:-}" ]; then
      mkdir -p "$DEBUG_OUT"
      maestro --device "$udid" hierarchy > "$DEBUG_OUT/hierarchy-$lang.json" || true
      xcrun simctl io "$udid" screenshot "$DEBUG_OUT/failed-$lang.png" || true
    fi
    exit 1
  fi

  mkdir -p "$OUT/$lang"
  find "$raw/$lang" -path '*/takeScreenshot/*.png' -exec cp {} "$OUT/$lang/" \;
  xcrun simctl uninstall "$udid" de.fletchr.app
  xcrun simctl shutdown "$udid"
done

# Apple's 6.9 inch set is 1320 x 2868 (or 1290 x 2796); anything else is refused in App Store Connect.
for f in "$OUT"/*/*.png; do
  size=$(sips -g pixelWidth -g pixelHeight "$f" | awk '/pixel/ {print $2}' | paste -sd x -)
  echo "$f $size"
  case "$size" in 1320x2868 | 1290x2796) ;; *) echo "::error::$f is $size, not a 6.9 inch size"; exit 1 ;; esac
done
