"""download.py — download a video/audio from any supported site via yt-dlp.

Usage: python download.py <url> [--out DIR] [--format best|bestvideo+bestaudio|audio]

Default format is bestvideo+bestaudio (merged HD). Prints the downloaded file
path(s), title, duration, resolution and uploader.  Clean ERROR + exit 1 on
any failure — no raw tracebacks.
"""
import os
import sys

from common import parse_flags, run, ytdlp_cmd


def download(url, out_dir=None, fmt="bestvideo+bestaudio"):
    """Download <url> into out_dir (default ./clips/<title>-<id>/).

    Returns (files, meta) where files is the list of paths that exist on disk
    and meta is a dict with keys TITLE, DURATION, RES, UPLOADER (may be empty).
    """
    # --- validation ---------------------------------------------------------
    if not url:
        sys.exit("ERROR: no URL provided.")
    if fmt not in ("best", "bestvideo+bestaudio", "audio"):
        sys.exit(f"ERROR: unknown --format '{fmt}'. Use best, bestvideo+bestaudio or audio.")

    # --- build command ------------------------------------------------------
    cmd = (
        ytdlp_cmd()
        + [
            url,
            "--no-playlist",
            "--no-warnings",
            "--no-progress",
            "--print",
            "TITLE:%(title)s",
            "--print",
            "DURATION:%(duration)s",
            "--print",
            "RES:%(width)sx%(height)s",
            "--print",
            "UPLOADER:%(uploader)s",
            "--print",
            "after_move:FILE:%(filepath)s",
        ]
    )

    if out_dir:
        cmd += [
            "-o",
            os.path.join(out_dir, "%(title).100B-%(id)s.%(ext)s"),
        ]
    else:
        cmd += [
            "-o",
            os.path.join(
                "clips",
                "%(title).100B-%(id)s",
                "%(title).100B-%(id)s.%(ext)s",
            ),
        ]

    if fmt == "best":
        cmd += ["-f", "best"]
    elif fmt == "bestvideo+bestaudio":
        cmd += ["-f", "bestvideo+bestaudio", "--merge-output-format", "mp4"]
    else:  # audio
        cmd += ["-f", "bestaudio/best"]

    # --- execute ------------------------------------------------------------
    code, out, err = run(cmd)
    if code != 0:
        tail = "\n".join(err.splitlines()[-15:])
        sys.exit(f"ERROR: download failed for {url}\n{tail}")

    # --- parse output -------------------------------------------------------
    meta = {}
    file_set = set()
    for line in out.splitlines():
        line = line.rstrip("\r")
        for key in ("TITLE", "DURATION", "RES", "UPLOADER"):
            prefix = key + ":"
            if line.startswith(prefix):
                val = line[len(prefix) :].strip()
                if val and "None" not in val:
                    meta[key] = val
        if line.startswith("FILE:"):
            fpath = line[len("FILE:"):].strip()
            if fpath:
                file_set.add(fpath)

    # keep only paths that actually exist on disk
    files = sorted(f for f in file_set if os.path.exists(f))
    if not files:
        sys.exit(f"ERROR: download finished but no output file found for {url}")

    # --- report -------------------------------------------------------------
    print(f"  Title:     {meta.get('TITLE', '?')}")
    print(f"  Duration:  {meta.get('DURATION', '?')}s")
    print(f"  Resolution: {meta.get('RES', '?')}")
    print(f"  Uploader:  {meta.get('UPLOADER', '?')}")
    p = files[0]
    size_mb = os.path.getsize(p) / (1024 * 1024)
    print(f"  File:      {p} ({size_mb:.1f} MB)")
    if len(files) > 1:
        print(f"  Additional files: {len(files) - 1}")
    return files, meta


def main():
    """CLI entry point."""
    positional, values = parse_flags(
        sys.argv[1:],
        {"--out": True, "--format": True},
    )
    if not positional:
        sys.exit(
            "usage: python download.py <url> [--out DIR] [--format best|bestvideo+bestaudio|audio]"
        )
    if len(positional) > 1:
        sys.exit(f"ERROR: unexpected argument '{positional[1]}'.")
    url = positional[0]
    download(url, out_dir=values.get("--out"), fmt=values.get("--format", "bestvideo+bestaudio"))


if __name__ == "__main__":
    main()