"""concat.py — lossless stream-copy concat of clips (ffmpeg concat demuxer).

Usage: python concat.py <out.mp4> <list.txt>

list.txt is ffmpeg concat demuxer format: one `file 'path'` line per clip,
optionally with `duration`/`inpoint`/`outpoint` directives.

Every clip is probed first. If all clips share the same codec, resolution,
pixel format, fps and timebase (compared against the FIRST clip), they are
joined losslessly with `-c copy` — no re-encode. If any clip is incompatible,
a warning names the offending file(s) and the script falls back to a re-encode
via an inline ffmpeg concat filter with per-input scale/pad/sar/timebase
normalization, so differing resolutions are joined correctly (a plain merge.py
style concat cannot). Clips without a video stream cannot be joined into a
video and produce a clear error instead of a 0-byte output.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

from common import FFMPEG, FFPROBE, run

FPS_TOL = 0.01        # max absolute fps difference considered compatible
TB_TOL = 1e-6         # max relative time_base difference
DUR_TOL_ABS = 0.5     # output sanity check: seconds of slack
DUR_TOL_FRAC = 0.01   # output sanity check: fraction of the summed duration

# Quoted `file '...'` / `file "..."` entry, with optional trailing comment.
_FILE_QUOTED = re.compile(r"""^file\s+('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")\s*(?:#.*)?$""")
_DIRECTIVES = {"duration", "inpoint", "outpoint"}


def _fps_of(s):
    """avg_frame_rate with r_frame_rate fallback (skips bogus '0/0')."""
    for key in ("avg_frame_rate", "r_frame_rate"):
        raw = s.get(key)
        fps = _frac(raw) if raw else 0.0
        if fps:
            return fps
    return 0.0


def _frac(s):
    """'30000/1001' -> 29.97, '1/1000' -> 0.001, floats pass through, 0.0 on garbage."""
    if s is None:
        return 0.0
    s = str(s).strip()
    if "/" in s:
        try:
            num, den = s.split("/", 1)
            return float(num) / float(den) if float(den) else 0.0
        except ValueError:
            return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def resolve_path(path, list_file):
    """Absolute paths pass through; relative paths try list-dir, then CWD."""
    if os.path.isabs(path):
        return path
    near = os.path.join(os.path.dirname(os.path.abspath(list_file)), path)
    if os.path.exists(near):
        return near
    return path


def parse_list(list_file):
    """Read a concat demuxer list; return (resolved clip paths, directives).

    Directives are (clip_index, kind, value) and bind to the file entry they
    follow (matching ffmpeg's concat demuxer). The file is read as utf-8-sig so
    a UTF-8 BOM (Windows Notepad default) is stripped, not silently absorbed
    into the first path. Every `file` line must parse to a path — an unparseable
    `file` line is a hard error, never a silent drop. Unrecognized non-file
    lines are warned about (not dropped blindly).
    """
    if not os.path.isfile(list_file):
        sys.exit(f"ERROR: list file not found or not a regular file: {list_file}")
    clips = []
    directives = []
    with open(list_file, "r", encoding="utf-8-sig", errors="replace") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()  # also strips \r, so CRLF lists work
            if not line or line.startswith("#"):
                continue
            m = _FILE_QUOTED.match(line)
            if m:
                tok = m.group(1)
                q = tok[0]
                body = tok[1:-1].replace("\\\\", "\0").replace("\\" + q, q).replace("\0", "\\\\")
                clips.append(resolve_path(body, list_file))
                continue
            if re.match(r"^file\s", line):
                # Unquoted path: everything after 'file'; a path may contain spaces.
                rest = re.sub(r"\s+#.*$", "", line[4:]).strip()
                # A quoted path whose content contains an apostrophe defeats the
                # _FILE_QUOTED regex above (it forbids inner quotes); the concat
                # demuxer still parses it by stripping the outer quotes, so do
                # the same here instead of treating the quotes as literal.
                if len(rest) >= 2 and rest[0] in "\"'" and rest[-1] == rest[0]:
                    rest = rest[1:-1].strip()
                if not rest:
                    sys.exit(f"ERROR: {list_file}:{lineno}: 'file' directive with no path")
                clips.append(resolve_path(rest, list_file))
                continue
            head = line.split(None, 1)
            if head and head[0] in _DIRECTIVES:
                try:
                    value = float(head[1])
                except (IndexError, ValueError):
                    sys.exit(f"ERROR: {list_file}:{lineno}: invalid {head[0]} value: {line!r}")
                if not clips:
                    print(f"WARNING: {list_file}:{lineno}: {head[0]} directive before any file entry",
                          file=sys.stderr)
                directives.append((len(clips) - 1, head[0], value))
                continue
            if line.lower().startswith("ffconcat version"):
                continue
            print(f"WARNING: {list_file}:{lineno}: unrecognized line skipped: {line!r}", file=sys.stderr)
    if not clips:
        sys.exit(f"ERROR: no clips found in list file: {list_file}")
    return clips, directives


def probe_video(path):
    """Return (duration_s, video_info dict) from ffprobe.

    Uses -v error (not -v quiet) so a corrupt/unreadable clip produces a clear
    error naming the file, instead of a silent non-zero exit.
    """
    cmd = [FFPROBE, "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", path]
    print("RUN: " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"ERROR: could not read clip (corrupt or unsupported): {path}\n"
                 f"  ffprobe: {(r.stderr or '').strip() or 'no detail'}")
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        sys.exit(f"ERROR: ffprobe returned unreadable output for clip: {path}")
    fmt = data.get("format") or {}
    if not fmt and not data.get("streams"):
        sys.exit(f"ERROR: ffprobe found no readable media in clip: {path}")
    try:
        dur = float(fmt.get("duration", 0))
    except (TypeError, ValueError):
        dur = 0.0
    info = None
    for s in data.get("streams", []):
        if s.get("codec_type") == "video":
            info = {
                "codec": s.get("codec_name"),
                "width": s.get("width"),
                "height": s.get("height"),
                "pix_fmt": s.get("pix_fmt"),
                "fps": _fps_of(s),
                "time_base": _frac(s.get("time_base")),
            }
            break
    return dur, info


def compat_problems(ref, info):
    """Human-readable incompatibilities of one clip vs the reference clip."""
    if info is None:
        return ["no video stream"]
    problems = []
    if info["codec"] != ref["codec"]:
        problems.append(f"codec {info['codec']} != {ref['codec']}")
    if (info["width"], info["height"]) != (ref["width"], ref["height"]):
        problems.append(f"resolution {info['width']}x{info['height']} != {ref['width']}x{ref['height']}")
    if info["pix_fmt"] != ref["pix_fmt"]:
        problems.append(f"pix_fmt {info['pix_fmt']} != {ref['pix_fmt']}")
    if ref["fps"] and abs(info["fps"] - ref["fps"]) > FPS_TOL:
        problems.append(f"fps {info['fps']:.3f} != {ref['fps']:.3f}")
    if ref["time_base"] and abs(info["time_base"] - ref["time_base"]) > TB_TOL * max(ref["time_base"], 1e-9):
        problems.append(f"time_base {info['time_base']:.6f} != {ref['time_base']:.6f}")
    return problems


def expected_duration(durations, directives):
    """Sum of clip durations, trimming outpoint-limited files.

    Returns (total, relaxed). ffmpeg 8.1.1 `outpoint` truncates the file it
    follows (verified empirically), so that file contributes min(outpoint,
    full). `duration`/`inpoint` had no observable trimming effect in testing,
    so they keep the full duration and a duration mismatch is downgraded to a
    warning (relaxed=True) because their behavior is version/content dependent.
    """
    total = sum(durations)
    relaxed = False
    for idx, kind, value in directives:
        if idx < 0 or idx >= len(durations):
            continue
        if kind == "outpoint":
            total -= durations[idx]
            total += min(value, durations[idx])
        else:  # duration / inpoint — not modeled
            relaxed = True
    return total, relaxed


def verify_output(out, expected, label, relaxed=False):
    """Post-output sanity check shared by stream-copy and re-encode paths.

    Missing or 0-byte output is a hard error on every path. A duration
    mismatch is a hard error normally; when the list carries inpoint/duration
    directives (whose trimming effect is version-dependent) it is only a
    warning, so we never false-fail on valid input.
    """
    if not os.path.exists(out) or os.path.getsize(out) == 0:
        sys.exit(f"ERROR: output missing or empty: {out}")
    odur, _ = probe_video(out)
    tol = max(DUR_TOL_ABS, DUR_TOL_FRAC * expected)
    if abs(odur - expected) > tol:
        tag = "WARNING" if relaxed else "ERROR"
        print(f"{tag}: output duration {odur:.2f}s vs expected ~{expected:.2f}s "
              f"(tol {tol:.2f}s) — concat sanity check failed")
        if not relaxed:
            sys.exit(1)
    print(f"OK: {out} ({label}, {odur:.2f}s)")


def _concat_quote(path):
    """Windows-safe quoted path for the concat demuxer (forward slashes).

    Always single-quote wrapped: the concat demuxer strips single quotes but
    never double quotes (a `file "..."` entry opens a file literally named
    `"C:/...`), and it has no escape mechanism — so a path containing a
    single quote is routed to the re-encode fallback before it ever reaches
    this function.
    """
    return "'" + path.replace("\\", "/") + "'"


def build_concat_list(clips, directives, out):
    """Write a clean concat demuxer list for ffmpeg (BOM-free, absolute paths).

    Re-emitting a normalized list (instead of passing the raw user file) means
    ffmpeg never sees the BOM, stray quoting, or comments, and unquoted paths
    with spaces are re-quoted correctly. Directives are re-emitted right after
    the file entry they bind to.
    """
    fd, tmp = tempfile.mkstemp(
        prefix=os.path.basename(out) + ".", suffix=".concat",
        dir=os.path.dirname(os.path.abspath(out)) or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            by_index = {}
            for idx, kind, value in directives:
                if idx < 0:
                    continue
                by_index.setdefault(idx, []).append((kind, value))
            for i, clip in enumerate(clips):
                fh.write("file " + _concat_quote(clip) + "\n")
                for kind, value in by_index.get(i, []):
                    fh.write(f"{kind} {value}\n")
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return tmp


def fallback_concat(out, clips, infos, ref):
    """Re-encode via a scale/pad-normalizing concat filter.

    Handles resolution/SAR/pix_fmt/timebase mismatches by scaling every input
    to the reference clip's size (letterboxed) before concatenating. A clip
    without a video stream cannot be joined into a video — hard error with an
    actionable message rather than a 0-byte output.
    """
    for clip, info in zip(clips, infos):
        if info is None:
            sys.exit(f"ERROR: cannot concat clip with no video stream: {clip}\n"
                     f"  concat/merge need a video stream in every clip. Remove "
                     f"audio-only files from the list or use video clips, then retry.")
    w, h = ref["width"], ref["height"]
    n = len(clips)
    cmd = [FFMPEG, "-y"]
    for c in clips:
        cmd += ["-i", c]
    parts = []
    for i in range(n):
        parts.append(
            f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,settb=AVTB,"
            f"format=yuv420p,setpts=PTS-STARTPTS[v{i}]")
    concat_in = "".join(f"[v{i}]" for i in range(n))
    fc = ";".join(parts) + ";" + concat_in + f"concat=n={n}:v=1:a=0[out]"
    cmd += ["-filter_complex", fc, "-map", "[out]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-an", out]
    run(cmd)


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: python concat.py <out.mp4> <list.txt>")
    out, list_file = sys.argv[1], sys.argv[2]

    # Fail fast on a typo'd/missing output directory, before any file writing:
    # on the stream-copy path build_concat_list()'s temp-file mkstemp() would
    # otherwise raise a raw FileNotFoundError traceback, and on the re-encode
    # path ffmpeg would fail with a bare error. The directory is never created
    # automatically — the user must create it or fix the typo in the output path.
    out_dir = os.path.dirname(os.path.abspath(out)) or "."
    if not os.path.isdir(out_dir):
        sys.exit(f"ERROR: output directory does not exist: {out_dir}\n"
                 f"  It is not created automatically — create it or fix the "
                 f"typo in the output path.")

    clips, directives = parse_list(list_file)

    # Resolve every clip to an absolute path so existence checks and
    # diagnostics don't depend on the process CWD, and ERROR on any entry
    # that is not on disk (never silently drop a parsed entry).
    clips = [os.path.abspath(c) for c in clips]
    for clip in clips:
        if not os.path.exists(clip):
            sys.exit(f"ERROR: clip not found: {clip} (listed in {list_file})")

    # Guard against self-overwrite: never let the output clobber an input.
    out_abs = os.path.normcase(os.path.abspath(out))
    for clip in clips:
        if os.path.normcase(clip) == out_abs:
            sys.exit(f"ERROR: output file is also an input clip — refusing to overwrite: {clip}")

    # Probe every clip.
    durations, infos = [], []
    for clip in clips:
        dur, info = probe_video(clip)
        durations.append(dur)
        infos.append(info)

    ref = infos[0]
    if ref is None:
        sys.exit(f"ERROR: first clip has no video stream: {clips[0]}")
    bad = []
    for clip, info in zip(clips[1:], infos[1:]):
        problems = compat_problems(ref, info)
        if problems:
            bad.append((clip, problems))

    # A filename containing an apostrophe cannot be expressed in the concat
    # demuxer's single-quote syntax (no escape mechanism exists, and double
    # quotes are never stripped), so it is unsafe for the stream-copy list.
    # Route the whole list through the re-encode fallback, which handles
    # such names (they are passed to ffmpeg as plain argv, not via a list).
    for clip in clips:
        if "'" in clip:
            bad.append((clip, ["filename contains an apostrophe (cannot be "
                               "quoted for stream-copy concat; re-encoding)"]))

    if bad:
        # Fallback re-encode (scale + pad normalization so mismatched sizes join).
        print(f"WARNING: {len(bad)} clip(s) not stream-copy compatible — "
              f"falling back to re-encode (scale-normalizing concat):")
        for clip, problems in bad:
            print(f"  {clip}: {', '.join(problems)}")
        if directives:
            print("WARNING: duration/inpoint/outpoint directives are ignored by the "
                  "re-encode fallback (clips are joined in full).", file=sys.stderr)
        fallback_concat(out, clips, infos, ref)
        # Re-encode plays every clip in full, so expected = plain sum.
        verify_output(out, sum(durations), f"{len(clips)} clips merged (re-encode)")
        return

    # All compatible: lossless stream-copy concat via a normalized temp list.
    tmp_list = build_concat_list(clips, directives, out)
    try:
        run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", tmp_list, "-c", "copy", out])
    finally:
        try:
            os.unlink(tmp_list)
        except OSError:
            pass

    # Sanity-check the output (respecting outpoint-directive trimming).
    expected, relaxed = expected_duration(durations, directives)
    verify_output(out, expected, f"{len(clips)} clips, stream copy", relaxed=relaxed)


if __name__ == "__main__":
    main()
