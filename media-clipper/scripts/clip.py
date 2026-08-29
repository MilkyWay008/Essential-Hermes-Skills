"""clip.py — frame-accurate clip of a video with ffmpeg (re-encode).

Usage:
  python clip.py <in.mp4> <out.mp4> --start MM:SS|SS[.frac] --end MM:SS|SS[.frac]
  python clip.py <in.mp4> <out.mp4> --start 16:43 --duration 30
  python clip.py <in.mp4> <out.m4a> --start 1:30 --duration 45 --audio-only

The cut is frame-accurate: `-ss` is placed AFTER `-i` so ffmpeg decodes from
the start and discards up to the seek point (no keyframe snap). Re-encode with
libx264 crf 18 keeps the original resolution. `--audio-only` drops the video
stream and writes a standalone audio file (AAC in the container your extension
requests, typically .m4a). Clean ERROR + exit 1 on any failure — no raw
tracebacks.
"""
import os
import sys

from common import FFMPEG, format_time, parse_flags, parse_time, probe, run


def cut(inp, out, start=0.0, end=None, duration=None, audio_only=False):
    """Cut inp -> out between start and (end OR duration). Returns out path.

    Validates inputs, runs the accurate re-encode cut, reports before/after
    metadata, and exits 1 on any failure.
    """
    # --- validation ---------------------------------------------------------
    if not os.path.isfile(inp):
        sys.exit(f"ERROR: input file not found: {inp}")
    if start < 0:
        sys.exit("ERROR: --start cannot be negative.")
    out_dir = os.path.dirname(os.path.abspath(out))
    if out_dir and not os.path.isdir(out_dir):
        sys.exit(
            f"ERROR: output directory does not exist: {os.path.dirname(out)} "
            "(create it first)"
        )
    if (end is None) == (duration is None):
        sys.exit("ERROR: provide exactly one of --end or --duration.")
    if end is not None:
        if end <= start:
            sys.exit("ERROR: --end must be greater than --start.")
        dur = end - start
    else:
        dur = duration
        if dur <= 0:
            sys.exit("ERROR: --duration must be greater than 0.")

    before = probe(inp)
    if before.get("duration") is not None and start >= before["duration"]:
        sys.exit(
            f"ERROR: --start {format_time(start)} is beyond the input duration "
            f"({format_time(before['duration'])})."
        )
    if (
        end is not None
        and before.get("duration") is not None
        and end > before["duration"]
    ):
        print(
            f"NOTE: --end {format_time(end)} exceeds the input duration "
            f"({format_time(before['duration'])}); the clip will end at the source end."
        )

    # --- frame-accurate cut (re-encode, -ss after -i) -----------------------
    if audio_only:
        # Drop the video stream entirely -> standalone audio file.
        cmd = [
            FFMPEG,
            "-y",
            "-i",
            inp,
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{dur:.3f}",
            "-vn",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            out,
        ]
    else:
        cmd = [
            FFMPEG,
            "-y",
            "-i",
            inp,
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{dur:.3f}",
            "-map",
            "0:v:0?",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            out,
        ]
    code, _, err = run(cmd)
    if code != 0:
        tail = "\n".join(err.splitlines()[-12:])
        sys.exit(f"ERROR: ffmpeg cut failed\n{tail}")

    # --- report -------------------------------------------------------------
    after = probe(out)
    res = (
        "audio only"
        if audio_only
        else (
            f"{after['width']}x{after['height']}"
            if after.get("width") and after.get("height")
            else "?"
        )
    )
    print(f"OK: {out}")
    print(f"  before: {format_time(before.get('duration') or 0)}  ->  after: {format_time(after.get('duration') or 0)}")
    print(f"  requested: {dur:.3f}s  (from {format_time(start)})")
    print(f"  resolution: {res}")
    return out


def main():
    positional, values = parse_flags(
        sys.argv[1:],
        {
            "--start": True,
            "--end": True,
            "--duration": True,
            "--audio-only": False,
        },
    )
    if len(positional) < 2:
        sys.exit(
            "usage: python clip.py <in.mp4> <out.mp4|out.m4a> --start MM:SS|SS[.frac] "
            "--end MM:SS|SS[.frac] [--duration MM:SS] [--audio-only]"
        )
    if len(positional) > 2:
        sys.exit(f"ERROR: unexpected argument '{positional[2]}'.")
    inp, out = positional[0], positional[1]
    start_s = values.get("--start", "0")
    start = parse_time(start_s)
    if start is None:
        sys.exit(f"ERROR: invalid --start time '{start_s}'. Use MM:SS or SS[.frac].")
    if "--end" in values:
        end = parse_time(values["--end"])
        if end is None:
            sys.exit(f"ERROR: invalid --end time '{values['--end']}'. Use MM:SS or SS[.frac].")
    else:
        end = None
    if "--duration" in values:
        duration = parse_time(values["--duration"])
        if duration is None:
            sys.exit(f"ERROR: invalid --duration time '{values['--duration']}'. Use MM:SS or SS[.frac].")
    else:
        duration = None
    audio_only = bool(values.get("--audio-only"))
    cut(inp, out, start=start, end=end, duration=duration, audio_only=audio_only)


if __name__ == "__main__":
    main()