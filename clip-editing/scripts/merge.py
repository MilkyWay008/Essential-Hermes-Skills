"""merge.py — merge multiple clips in order (concat filter, re-encode).

Usage: python merge.py <out.mp4> <clip1.mp4> <clip2.mp4> [clip3.mp4 ...]
"""
import sys

from common import FFMPEG, run


def main():
    if len(sys.argv) < 4:
        sys.exit("usage: python merge.py <out.mp4> <clip1.mp4> <clip2.mp4> [clip3.mp4 ...]")
    out = sys.argv[1]
    files = sys.argv[2:]
    n = len(files)
    cmd = [FFMPEG, "-y"]
    for f in files:
        cmd += ["-i", f]
    parts = []
    for i in range(n):
        parts.append(f"[{i}:v]setpts=PTS-STARTPTS[v{i}]")
    concat_in = "".join(f"[v{i}]" for i in range(n))
    fc = ";".join(parts) + ";" + concat_in + f"concat=n={n}:v=1:a=0[out]"
    cmd += ["-filter_complex", fc, "-map", "[out]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an", out]
    run(cmd)
    print(f"OK: {out} ({n} clips merged)")


if __name__ == "__main__":
    main()
