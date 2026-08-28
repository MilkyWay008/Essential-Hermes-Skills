"""cut.py — remove a middle segment from a clip (single pass, re-encode).

Usage: python cut.py <in.mp4> <out.mp4> --remove 3-5
       (removes the 3.0s..5.0s segment; everything else is kept)

Multiple removals: pass --remove multiple times, e.g. --remove 3-5 --remove 8-9
"""
import sys

from common import FFMPEG, parse_flags, run


def main():
    positional, values = parse_flags(sys.argv[1:], {"--remove": True})
    if len(positional) < 2:
        sys.exit("usage: python cut.py <in.mp4> <out.mp4> --remove 3-5 [--remove 8-9 ...]")
    inp, out = positional[0], positional[1]
    removals = values.get("--remove")
    if isinstance(removals, str):
        removals = [removals]
    if not removals:
        sys.exit("ERROR: at least one --remove START-END required")
    segments = []
    for r in removals:
        try:
            a, b = r.split("-")
            segments.append((float(a), float(b)))
        except ValueError:
            sys.exit(f"ERROR: bad --remove value '{r}' (expected START-END, e.g. 3-5)")
    for a, b in segments:
        if b <= a:
            sys.exit(f"ERROR: --remove {a}-{b} has end <= start")

    # build filter_complex: keep [0, a) and [b, end) for each removal, concat
    parts = []
    concat_inputs = []
    idx = 0
    cursor = 0.0
    for a, b in segments:
        if a > cursor:
            parts.append(f"[0:v]trim=start={cursor}:end={a},setpts=PTS-STARTPTS[v{idx}]")
            concat_inputs.append(f"[v{idx}]")
            idx += 1
        cursor = b
    parts.append(f"[0:v]trim=start={cursor},setpts=PTS-STARTPTS[v{idx}]")
    concat_inputs.append(f"[v{idx}]")
    fc = ";".join(parts) + ";" + "".join(concat_inputs) + f"concat=n={len(concat_inputs)}:v=1:a=0[out]"

    cmd = [FFMPEG, "-y", "-i", inp, "-filter_complex", fc, "-map", "[out]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-an", out]
    run(cmd)
    print(f"OK: {out}")


if __name__ == "__main__":
    main()
