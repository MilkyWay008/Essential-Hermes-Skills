"""trim.py — cut junk off the start/end of a clip.

Accurate (re-encode) by default. Use --fast for a quick keyframe-snapped
stream-copy draft.

Usage: python trim.py <in.mp4> <out.mp4> [--start 3] [--duration 10] [--end 12] [--fast]
"""
import sys

from common import FFMPEG, parse_flags, run


def main():
    positional, values = parse_flags(
        sys.argv[1:],
        {"--start": True, "--duration": True, "--end": True, "--fast": False},
    )
    if len(positional) < 2:
        sys.exit("usage: python trim.py <in.mp4> <out.mp4> [--start 3] [--duration 10] [--end 12] [--fast]")
    inp, out = positional[0], positional[1]
    start = float(values.get("--start", "0"))
    duration = values.get("--duration")
    end = values.get("--end")
    if duration:
        duration = float(duration)
    elif end:
        duration = float(end) - start

    if values.get("--fast"):
        # stream copy — snaps to keyframes (fine for drafts)
        cmd = [FFMPEG, "-y"]
        if start > 0:
            cmd += ["-ss", str(start)]
        cmd += ["-i", inp]
        if duration:
            cmd += ["-t", str(duration)]
        cmd += ["-c", "copy", out]
        run(cmd)
        print(f"OK (fast): {out}")
        return

    # accurate re-encode: decode from start, cut precisely
    cmd = [FFMPEG, "-y", "-i", inp]
    if start > 0:
        cmd += ["-ss", str(start)]
    if duration:
        cmd += ["-t", str(duration)]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an", out]
    run(cmd)
    print(f"OK: {out}")


if __name__ == "__main__":
    main()
