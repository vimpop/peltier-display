#!/usr/bin/env python3
"""Convert any video into video_frames.h for the peltier_video sketch.

    python3 make_frames.py video.mp4 --preview preview.png

The included header is Bad Apple!!, made with: --mode bw --crop squash --end 217.2
Needs ffmpeg, numpy and Pillow (Pillow only for --preview).
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

import numpy as np

GRID = 8
MAX_SIDE = 480                  # larger videos are scaled down first, for speed
FLASH_BUDGET = 30720 - 5400     # Nano flash minus the sketch code
AUTO_FPS = (20, 15, 12, 10, 8, 6, 5, 4, 3, 2, 1)
DEFAULT_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video_frames.h")


def probe(video):
    """Displayed width, height and frame rate."""
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-of", "json", video],
        capture_output=True, text=True)
    streams = json.loads(out.stdout or "{}").get("streams")
    if not streams:
        sys.exit(f"no video found in {video}")
    s = streams[0]
    w, h = s["width"], s["height"]
    if any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in s.get("side_data_list", [])):
        w, h = h, w             # ffmpeg rotates phone videos upright
    for key in ("avg_frame_rate", "r_frame_rate"):
        num, den = map(int, s[key].split("/"))
        if num and den:
            return w, h, num / den
    sys.exit(f"unknown frame rate in {video}")


def area_weights(src):
    """GRID x src matrix that averages src pixels into GRID cells."""
    edges = np.linspace(0, src, GRID + 1)
    i = np.arange(src)
    m = np.minimum(i + 1, edges[1:, None]) - np.maximum(i, edges[:-1, None])
    return np.clip(m, 0, None) * GRID / src


def decode(video, args):
    """Brightness 0..1 of every cell in every source frame, and the frame rate."""
    w, h, rate = probe(video)
    rate = max(rate, args.fps or AUTO_FPS[0])
    filters = [f"fps={rate}"]
    if args.crop == "center":
        w = h = min(w, h)
        filters.append(f"crop={w}:{h}")
    scale = min(1, MAX_SIDE / max(w, h))
    w, h = max(GRID, round(w * scale)), max(GRID, round(h * scale))
    filters.append(f"scale={w}:{h}:flags=area")

    cmd = ["ffmpeg", "-v", "error", "-ss", str(args.start), "-i", video]
    if args.end is not None:
        cmd += ["-t", str(args.end - args.start)]
    cmd += ["-map", "0:v:0", "-vf", ",".join(filters), "-f", "rawvideo", "-pix_fmt", "gray", "-"]

    rows, cols = area_weights(h), area_weights(w).T
    cells = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        while len(buf := p.stdout.read(w * h)) == w * h:
            img = np.frombuffer(buf, np.uint8).reshape(h, w)
            img = (img >= 128).astype(float) if args.mode == "bw" else img / 255
            cells.append(rows @ img @ cols)
    if p.returncode or not cells:
        sys.exit("could not read any frames: check the video, --start and --end")
    return np.array(cells), rate


def adjust(cells, args):
    """Stretch the contrast (grey mode), invert and apply gamma."""
    if args.mode == "grey":
        lo, hi = np.percentile(cells, (2, 98))
        cells = (cells - lo) / max(hi - lo, 1e-6)
    if args.hot == "black":
        cells = 1 - cells
    return np.clip(cells, 0, 1)


def resample(cells, rate, fps):
    """Average the source frames that fall into each output frame."""
    count = max(1, math.floor(len(cells) * fps / rate + 1e-9))
    edges = [min(round(k * rate / fps), len(cells)) for k in range(count + 1)]
    return np.array([cells[a:max(b, a + 1)].mean(axis=0) for a, b in zip(edges, edges[1:])])


def quantize(cells, args):
    """Brightness to grey levels. A cell only changes level when it is clearly past the
    rounding point (--band) and has kept its level for --min-hold frames."""
    x = np.clip(cells, 0, 1) ** args.gamma * (args.levels - 1)
    out = np.rint(x).astype(int)
    held = np.ones((GRID, GRID), int)
    for f in range(1, len(x)):
        prev = out[f - 1]
        move = (np.abs(x[f] - prev) > 0.5 + args.band) & (held >= args.min_hold)
        out[f] = np.where(move, out[f], prev)
        held = np.where(out[f] == prev, held + 1, 1)
    return out


def encode(levels):
    """Delta stream (format: see write_header) and the offset where each frame starts."""
    out, starts = [], []
    prev = np.zeros(GRID * GRID, int)
    run = None                  # index of the current "no change" byte
    for cur in levels.reshape(len(levels), -1):
        changed = np.flatnonzero(cur != prev)
        if len(changed):
            starts.append(len(out))
            out += [len(changed), *(int(c) << 2 | int(cur[c]) for c in changed)]
            run = None
        elif run is not None and out[run] < 0xFF:
            starts.append(len(out))
            out[run] += 1
        else:
            starts.append(len(out))
            run = len(out)
            out.append(0x81)
        prev = cur
    return out, starts


def write_header(path, stream, starts, fps, args):
    per_line = max(1, round(fps))
    lines = []
    for f in range(0, len(starts), per_line):
        end = starts[f + per_line] if f + per_line < len(starts) else len(stream)
        if starts[f] < end:
            data = ",".join(f"0x{b:02X}" for b in stream[starts[f]:end])
            lines.append(f"  {data},  // frame {f} t={args.start + f / fps:.0f}s")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"""\
// Generated by make_frames.py - do not edit, re-run the script instead.
// Source : {os.path.basename(args.video)}
// Options: mode={args.mode} hot={args.hot} crop={args.crop} gamma={args.gamma} band={args.band} min_hold={args.min_hold}
// Layout : VIDEO_DATA[] delta stream from all cells = level 0. Per frame:
//          n (1..64): n bytes follow, (cell << 2) | level, cell = 8*y + x
//          0x80 | r : r frames with no change.
//          Level 0 = warm .. VIDEO_LEVELS-1 = hot.
#pragma once
#include <avr/pgmspace.h>

#define VIDEO_FRAMES     {len(starts)}
#define VIDEO_LEVELS     {args.levels}
#define VIDEO_FPS_X100   {round(fps * 100)}   // source sampling rate x100
#define VIDEO_BYTES      {len(stream)}

const uint8_t VIDEO_DATA[VIDEO_BYTES] PROGMEM = {{
""" + "\n".join(lines) + "\n};\n")


def write_preview(path, levels, fps):
    """.gif: animation at video speed. Anything else: sheet of 24 frames."""
    from PIL import Image
    warm, hot = np.array([40, 30, 30]), np.array([255, 170, 60])
    rgb = (warm + levels[..., None] / max(1, levels.max()) * (hot - warm)).astype(np.uint8)
    size = 128
    images = [Image.fromarray(f).resize((size, size), Image.NEAREST) for f in rgb]
    if path.lower().endswith(".gif"):
        images[0].save(path, save_all=True, append_images=images[1:], duration=round(1000 / fps), loop=0)
        return
    pick = np.linspace(0, len(images) - 1, 24).astype(int)
    sheet = Image.new("RGB", (6 * (size + 6) + 6, 4 * (size + 6) + 6), (90, 90, 90))
    for k, i in enumerate(pick):
        sheet.paste(images[i], (6 + k % 6 * (size + 6), 6 + k // 6 * (size + 6)))
    sheet.save(path)


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("-o", "--out", default=DEFAULT_OUT, help="output header (default: next to this script)")
    ap.add_argument("--mode", choices=["grey", "bw"], default="grey",
                    help="grey: normal footage, contrast is stretched; bw: silhouettes (default grey)")
    ap.add_argument("--hot", choices=["white", "black"], default="white", help="which areas are hot (default white)")
    ap.add_argument("--crop", choices=["center", "squash"], default="center",
                    help="cut to a square, or squash the whole picture into one (default center)")
    ap.add_argument("--start", type=float, default=0, help="seconds (default 0)")
    ap.add_argument("--end", type=float, help="seconds (default: end of the video)")
    ap.add_argument("--fps", type=float, help="frames per second of video (default: the most that fits, up to 20)")
    ap.add_argument("--levels", type=int, choices=[2, 3, 4], default=4, help="grey levels (default 4)")
    ap.add_argument("--gamma", type=float, default=1.0, help="below 1 brightens dark areas (default 1)")
    ap.add_argument("--band", type=float, default=0.25, help="higher = less flicker, less detail (default 0.25)")
    ap.add_argument("--min-hold", type=int, default=1, help="frames a cell keeps its level (default 1)")
    ap.add_argument("--preview", metavar="FILE", help="also save a preview: .png or .gif")
    args = ap.parse_args()
    if not os.path.isfile(args.video):
        ap.error(f"file not found: {args.video}")
    if args.start < 0 or (args.end is not None and args.end <= args.start):
        ap.error("--end must be after --start, and --start can't be negative")
    if args.fps is not None and args.fps < 0.1:
        ap.error("--fps must be at least 0.1")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            ap.error(f"{tool} is not installed")
    return args


def main():
    args = parse_args()
    cells, rate = decode(args.video, args)
    cells = adjust(cells, args)

    for fps in [args.fps] if args.fps else AUTO_FPS:
        levels = quantize(resample(cells, rate, fps), args)
        stream, starts = encode(levels)
        if len(stream) <= FLASH_BUDGET and len(levels) <= 0xFFFF:
            break
    else:
        sys.exit(f"too big for a Nano: {len(stream)} of {FLASH_BUDGET} bytes at {fps:g} fps. "
                 "Use a shorter part (--start, --end), a lower --fps, fewer --levels or a higher --band.")

    write_header(args.out, stream, starts, fps, args)
    print(f"{args.out}: {len(levels)} frames at {fps:g} fps, {len(stream)} of {FLASH_BUDGET} bytes")
    if args.preview:
        write_preview(args.preview, levels, fps)
        print(f"{args.preview}: preview")


if __name__ == "__main__":
    main()
