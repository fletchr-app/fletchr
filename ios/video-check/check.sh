#!/usr/bin/env bash
# Builds the converter on a Mac, converts two generated clips (landscape, and portrait with a rotation tag) and checks the result.
# Needs ffmpeg and ffprobe. Run from the repository root: ios/video-check/check.sh
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Left half red, right half blue: shows at once if the converter turned or mirrored the picture.
ffmpeg -v error -f lavfi -i "color=red:s=960x1080:r=30[a];color=blue:s=960x1080:r=30[b];[a][b]hstack" -t 4 \
  -c:v libx264 -pix_fmt yuv420p -g 60 -bf 2 "$work/landscape.mp4"
# The same clip with a rotation tag, as a phone writes a portrait recording (copied, not re-encoded, so the tag stays).
ffmpeg -v error -display_rotation 90 -i "$work/landscape.mp4" -c copy "$work/portrait.mp4"

swiftc -O "$here/../App/App/VideoConverter.swift" "$here/main.swift" -o "$work/video-check"

# height as shown, bitrate as src/lib/video-plan.ts gives it for 720p at 30 fps
"$work/video-check" "$work/landscape.mp4" "$work/landscape-out.mp4" 720 2000000
python3 "$here/verify.py" "$work/landscape.mp4" "$work/landscape-out.mp4" 1280 720

"$work/video-check" "$work/portrait.mp4" "$work/portrait-out.mp4" 1280 2000000
python3 "$here/verify.py" "$work/portrait.mp4" "$work/portrait-out.mp4" 720 1280
