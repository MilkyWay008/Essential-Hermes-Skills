"""frames.py — extract frames from a video for agent vision review.

Usage: python frames.py <input.mp4> <outdir> [--fps 1] [--max N]
"""
import os
import sys

from common import FFMPEG, parse_flags, run


def main():
    positional, values = parse_flags(sys.argv[1:], {"--fps": True, "--max": True})
    if len(positional) < 2:
        sys.exit("usage: python frames.py <input.mp4> <outdir> [--fps 1] [--max N]")
    inp, outdir = positional[0], positional[1]
    fps = values.get("--fps", "1")
    max_frames = values.get("--max")
    os.makedirs(outdir, exist_ok=True)
    # clean previous frames so stale ones don't fool the vision review
    for f in os.listdir(outdir):
        if f.startswith("frame-"):
            os.remove(os.path.join(outdir, f))
    vf = f"fps={fps}"
    if max_frames:
        vf += f",select='lt(n\\,{max_frames})'"
    pattern = os.path.join(outdir, "frame-%03d.jpg")
    run([FFMPEG, "-y", "-i", inp, "-vf", vf, "-q:v", "2", pattern])
    n = len([f for f in os.listdir(outdir) if f.startswith("frame-")])
    print(f"OK: {n} frames extracted -> {outdir}")


if __name__ == "__main__":
    main()
