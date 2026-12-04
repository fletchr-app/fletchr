#!/usr/bin/env python3
"""Checks a converted clip the way the frame player needs it (specs/plans/2026-12-04-video-ios.md).

    verify.py SOURCE OUTPUT WIDTH HEIGHT

Fails (exit 1) unless the output has: H.264 High, the size WIDTH x HEIGHT with no rotation tag, no audio, as many frames as the source,
no B-frames, a keyframe at frame 0 and at least every 10 frames, even frame spacing, no location tag, and the picture upright
(top and bottom colours equal those of the source shown the way a player shows it).
"""
import json
import subprocess
import sys

source, output, want_w, want_h = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
problems: list[str] = []


def run(*args: str) -> bytes:
    return subprocess.run(args, check=True, capture_output=True).stdout


def probe(path: str) -> dict:
    return json.loads(run("ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-show_frames", "-of", "json", path))


src, out = probe(source), probe(output)
streams = out["streams"]
video = [s for s in streams if s["codec_type"] == "video"]
if len(video) != 1:
    problems.append(f"expected one video stream, found {len(video)}")
if any(s["codec_type"] == "audio" for s in streams):
    problems.append("has an audio stream")
v = video[0]
if v["codec_name"] != "h264":
    problems.append(f"codec {v['codec_name']}, not h264")
if v.get("profile") != "High":
    problems.append(f"profile {v.get('profile')}, not High")
if (v["width"], v["height"]) != (want_w, want_h):
    problems.append(f"size {v['width']}x{v['height']}, wanted {want_w}x{want_h}")
if any("rotation" in d for d in v.get("side_data_list", [])) or v.get("tags", {}).get("rotate") not in (None, "0"):
    problems.append("has a rotation tag (the picture should be upright in the file)")

frames_in = [f for f in src["frames"] if f["media_type"] == "video"]
frames_out = [f for f in out["frames"] if f["media_type"] == "video"]
if len(frames_in) != len(frames_out):
    problems.append(f"{len(frames_out)} frames out, {len(frames_in)} in")

if any(f["pict_type"] == "B" for f in frames_out):
    problems.append("has B-frames")
keys = [i for i, f in enumerate(frames_out) if f["key_frame"] == 1]
if not keys or keys[0] != 0:
    problems.append("the first frame is not a keyframe")
gaps = [b - a for a, b in zip(keys, keys[1:] + [len(frames_out)])]
if gaps and max(gaps) > 10:
    problems.append(f"a gap of {max(gaps)} frames between keyframes (the limit is 10)")
elif gaps and min(gaps[:-1] or gaps) < 10:
    print(f"note: extra keyframes, gaps {sorted(set(gaps))} (the plan says every 10)")

times = [float(f.get("pts_time", f.get("best_effort_timestamp_time"))) for f in frames_out]
steps = [b - a for a, b in zip(times, times[1:])]
if steps and (min(steps) <= 0 or max(steps) - min(steps) > 0.002):
    problems.append(f"uneven frame spacing {min(steps) * 1000:.2f} to {max(steps) * 1000:.2f} ms")

tags = {k.lower(): v for k, v in {**out["format"].get("tags", {}), **v.get("tags", {})}.items()}
if any("location" in k or "gps" in k for k in tags):
    problems.append(f"has a location tag: {tags}")


def corner_colours(path: str) -> tuple[bytes, bytes]:
    """Top-left and bottom-right pixel of the first frame at 4x4, as a player shows it (rotation applied by ffmpeg)."""
    raw = run("ffmpeg", "-v", "error", "-i", path, "-frames:v", "1", "-vf", "scale=4:4", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    return raw[:3], raw[-3:]


a, b = corner_colours(source), corner_colours(output)
for name, x, y in (("top-left", a[0], b[0]), ("bottom-right", a[1], b[1])):
    if sum(abs(p - q) for p, q in zip(x, y)) > 150:
        problems.append(f"{name} colour differs from the source: {tuple(x)} against {tuple(y)} (picture turned or mirrored?)")

print(f"{len(frames_out)} frames, keyframes at {keys[:6]}..., size {v['width']}x{v['height']}, spacing {min(steps) * 1000:.2f} to {max(steps) * 1000:.2f} ms")
if problems:
    print("FAILED:\n  " + "\n  ".join(problems))
    sys.exit(1)
print("ok")
