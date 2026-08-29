"""pipeline.py — one-shot media clip pipeline: download -> cut -> transcribe.

Usage:
  python pipeline.py <url> <start> <end> [--out DIR] [--model base] [--keep] [--audio-only]

Runs the three script stages in order, deletes the large source download after
clipping (unless --keep), and prints a clean summary.  `--audio-only` downloads
the best audio stream and cuts a standalone audio file (AAC, .m4a) instead of a
video clip — e.g. to rip a song/segment from a music video.  Every stage
failure is a clean ERROR + exit 1 — no raw tracebacks, no partial-file
confusion.
"""
import os
import sys

from common import format_time, parse_flags, parse_time, probe, sanitize_filename
from clip import cut
from download import download
from transcribe import transcribe

VIDEO_EXTS = (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi")
AUDIO_EXTS = (".m4a", ".mp3", ".opus", ".ogg", ".wav", ".aac")


def _pick_video(files):
    """Choose the best media file from a list of downloaded paths."""
    videos = [f for f in files if os.path.splitext(f)[1].lower() in VIDEO_EXTS]
    pool = videos or files
    if not pool:
        return None
    return max(pool, key=lambda f: os.path.getsize(f))


def main():
    positional, values = parse_flags(
        sys.argv[1:],
        {
            "--out": True,
            "--model": True,
            "--keep": False,
            "--audio-only": False,
        },
    )
    if len(positional) < 3:
        sys.exit(
            "usage: python pipeline.py <url> <start> <end> "
            "[--out DIR] [--model base] [--keep] [--audio-only]"
        )
    if len(positional) > 3:
        sys.exit(f"ERROR: unexpected argument '{positional[3]}'.")
    url, start_s, end_s = positional[0], positional[1], positional[2]
    start = parse_time(start_s)
    if start is None:
        sys.exit(f"ERROR: invalid start time '{start_s}'. Use MM:SS or SS[.frac].")
    end = parse_time(end_s)
    if end is None:
        sys.exit(f"ERROR: invalid end time '{end_s}'. Use MM:SS or SS[.frac].")
    if end <= start:
        sys.exit("ERROR: end time must be greater than start time.")
    out_dir = values.get("--out")
    model = values.get("--model", "base")
    keep = bool(values.get("--keep"))
    audio_only = bool(values.get("--audio-only"))

    # --- stage 1: download ---------------------------------------------------
    print("\n== stage 1/3: download ==")
    fmt = "audio" if audio_only else "bestvideo+bestaudio"
    files, meta = download(url, out_dir=out_dir, fmt=fmt)
    video = _pick_video(files)
    if not video:
        sys.exit("ERROR: no media file produced by download.")

    # --- stage 2: cut --------------------------------------------------------
    print("\n== stage 2/3: cut ==")
    stem = os.path.splitext(os.path.basename(video))[0]
    ext = ".m4a" if audio_only else ".mp4"
    clip_name = f"{stem}_clip_{sanitize_filename(start_s)}-{sanitize_filename(end_s)}{ext}"
    clip_out = os.path.join(os.path.dirname(os.path.abspath(video)), clip_name)
    cut(video, clip_out, start=start, end=end, audio_only=audio_only)

    # --- stage 3: transcribe -------------------------------------------------
    print("\n== stage 3/3: transcribe ==")
    txt_path, tinfo = transcribe(clip_out, model_name=model)

    # --- cleanup: remove the large source download ---------------------------
    if not keep:
        removed = 0
        for f in files:
            if os.path.abspath(f) != os.path.abspath(clip_out) and os.path.exists(f):
                os.remove(f)
                removed += 1
        if removed:
            print(f"\nCleaned up: removed {removed} source file(s); kept the clip and transcript.")

    # --- summary -------------------------------------------------------------
    cmeta = probe(clip_out)
    print("\n=== PIPELINE SUMMARY ===")
    print(f"  source URL:   {url}")
    print(f"  title:        {meta.get('TITLE', '?')}")
    print(f"  mode:         {'audio only' if audio_only else 'video clip'}")
    print(f"  clip path:    {clip_out}")
    print(f"  clip duration: {format_time(cmeta.get('duration') or 0)}")
    print(f"  transcript:   {txt_path} ({tinfo['words']} words, {tinfo['language']})")
    print(f"  model:        {model}")
    print("=== DONE ===")


if __name__ == "__main__":
    main()