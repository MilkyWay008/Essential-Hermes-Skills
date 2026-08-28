"""speed.py — speed up (or slow down) a clip, shortening/lengthening it.

Usage: python speed.py <in.mp4> <out.mp4> --factor 1.25
       (1.25 = 25% faster and shorter; 0.8 = 20% slower and longer)
"""
import sys

from common import FFMPEG, parse_flags, run


def main():
    positional, values = parse_flags(sys.argv[1:], {"--factor": True})
    if len(positional) < 2:
        sys.exit("usage: python speed.py <in.mp4> <out.mp4> --factor 1.25")
    inp, out = positional[0], positional[1]
    factor = float(values.get("--factor", "1.0"))
    if factor <= 0:
        sys.exit("ERROR: --factor must be > 0")
    if factor == 1.0:
        sys.exit("ERROR: --factor 1.0 is a no-op (no speed change)")

    # setpts=PTS/F speeds up; audio must be re-timed too if present
    vf = f"setpts=PTS/{factor}"
    cmd = [FFMPEG, "-y", "-i", inp, "-vf", vf,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-an", out]
    run(cmd)
    print(f"OK: {out} ({factor}x speed)")


if __name__ == "__main__":
    main()
