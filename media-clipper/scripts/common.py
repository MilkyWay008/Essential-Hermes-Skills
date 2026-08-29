"""common.py — shared helpers for media-clipper scripts.

Resolves the yt-dlp, ffmpeg and ffprobe binaries, provides a run() helper
and a minimal flag parser. Python 3 stdlib only.
"""
import json
import math
import os
import shutil
import subprocess
import sys


# --- binary resolution ------------------------------------------------------


def _winget_ffmpeg_dir(name):
    """Find ffmpeg/ffprobe under the winget Gyan FFmpeg package (Windows)."""
    localappdata = os.environ.get(
        "LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local")
    )
    packages = os.path.join(localappdata, "Microsoft", "WinGet", "Packages")
    if not os.path.isdir(packages):
        return None
    for entry in os.listdir(packages):
        if entry.startswith("Gyan.FFmpeg"):
            pkg_dir = os.path.join(packages, entry)
            if not os.path.isdir(pkg_dir):
                continue
            for sub in os.listdir(pkg_dir):
                if sub.startswith("ffmpeg-"):
                    candidate = os.path.join(packages, entry, sub, "bin", name + ".exe")
                    if os.path.exists(candidate):
                        return candidate
    return None


def _find_binary(name, env_var):
    """Resolve a binary: env var -> winget LOCALAPPDATA path -> PATH."""
    env = os.environ.get(env_var)
    if env and os.path.exists(env):
        return env
    candidate = _winget_ffmpeg_dir(name)
    if candidate:
        return candidate
    found = shutil.which(name)
    if found:
        return found
    sys.exit(f"ERROR: {name} not found. Set {env_var} or install ffmpeg on PATH.")


FFMPEG = _find_binary("ffmpeg", "FFMPEG_PATH")
FFPROBE = _find_binary("ffprobe", "FFPROBE_PATH")


def _resolve_ytdlp():
    """Resolve yt-dlp: env var -> bundled bin/yt-dlp -> PATH."""
    env = os.environ.get("YTDLP_PATH")
    if env and os.path.exists(env):
        return env
    bundled = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "yt-dlp"
    )
    if os.path.exists(bundled):
        return bundled
    found = shutil.which("yt-dlp")
    if found:
        return found
    sys.exit(
        "ERROR: yt-dlp not found. Set YTDLP_PATH or keep the bundled bin/yt-dlp "
        "next to the scripts."
    )


YTDLP = _resolve_ytdlp()


def ytdlp_cmd():
    """Return the command prefix used to invoke yt-dlp.

    The bundled yt-dlp is a Python zip-app and must run under `python` (always
    works on Windows). A native binary (e.g. from YTDLP_PATH) runs directly.
    """
    try:
        with open(YTDLP, "rb") as fh:
            head = fh.read(2)
    except OSError:
        head = b""
    if head.startswith(b"#!") or YTDLP.lower().endswith(".py"):
        return [sys.executable, YTDLP]
    return [YTDLP]


# --- helpers ----------------------------------------------------------------


def run(cmd, **kw):
    """Run a command, echo it, and return (returncode, stdout, stderr).

    Never raises and never prints raw tracebacks; callers turn non-zero
    returncodes into clean ERROR messages. Output is decoded as UTF-8.
    """
    print("RUN: " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    r = subprocess.run(cmd, capture_output=True, **kw)
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    return r.returncode, out, err


def parse_flags(args, flag_spec):
    """Minimal flag parser. flag_spec: dict flag -> bool (takes value?). Returns (positional, values).

    Never raises: a value flag at the end of argv without its value, or an
    unknown flag, exits with a clean ERROR + exit 1 (no raw tracebacks).
    """
    positional = []
    values = {}
    i = 0
    while i < len(args):
        a = args[i]
        if a in flag_spec:
            if flag_spec[a]:
                if i + 1 >= len(args):
                    sys.exit(f"ERROR: flag '{a}' requires a value (e.g. '{a} <value>').")
                values[a] = args[i + 1]
                i += 2
            else:
                values[a] = True
                i += 1
        elif a.startswith("-") and a != "-":
            sys.exit(f"ERROR: unknown flag '{a}'.")
        else:
            positional.append(a)
            i += 1
    return positional, values


def parse_time(s):
    """Parse 'MM:SS', 'H:MM:SS', 'SS', 'SS.frac' or '100.5' into float seconds.

    Returns None (never raises) for anything that is not a well-formed time;
    callers turn None into a clean 'ERROR: ...' + exit 1. Minutes/seconds in
    the colon format must be in 0-59 (a plain-seconds value like '90' or '90.5'
    is still valid). Rejects non-finite values ('inf', 'nan', '1e999'), which
    would otherwise crash downstream time math, and any value outside
    [0, 86400] seconds (a day) — a negative time is never valid.
    """
    if not isinstance(s, str):
        return None
    s = s.strip()
    if not s:
        return None
    if ":" in s:
        parts = s.split(":")
        if len(parts) == 2:
            parts = ["0"] + parts
        if len(parts) != 3:
            return None
        nums = []
        for p in parts:
            if not p.isdigit():
                return None
            nums.append(int(p))
        h, m, sec = nums
        if m >= 60 or sec >= 60:
            return None
        v = float(h * 3600 + m * 60 + sec)
    else:
        try:
            v = float(s)
        except ValueError:
            return None
    if not math.isfinite(v) or v < 0 or v > 24 * 3600:
        return None
    return v


def format_time(seconds):
    """Format float seconds as MM:SS(.mmm) for reporting."""
    seconds = float(seconds)
    if not math.isfinite(seconds):
        return "?"
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m}:{s:06.3f}"


def sanitize_filename(name):
    """Strip characters invalid in filenames on Windows."""
    out = "".join(c for c in str(name) if c not in '\\/:*?"<>|' and ord(c) >= 32)
    return out.strip().strip(".")


def probe(path):
    """Return a metadata dict for a media file via ffprobe ({} on failure)."""
    r = subprocess.run(
        [
            FFPROBE,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            path,
        ],
        capture_output=True,
    )
    if r.returncode != 0:
        return {}
    try:
        data = json.loads(r.stdout.decode("utf-8", errors="replace"))
    except ValueError:
        return {}
    info = {
        "duration": None,
        "width": None,
        "height": None,
        "has_video": False,
        "has_audio": False,
        "format": None,
    }
    fmt = data.get("format", {})
    if "duration" in fmt:
        try:
            info["duration"] = float(fmt["duration"])
        except (TypeError, ValueError):
            pass
    if "format_name" in fmt:
        info["format"] = fmt["format_name"]
    for s in data.get("streams", []):
        ctype = s.get("codec_type")
        if ctype == "video":
            info["has_video"] = True
            if s.get("width"):
                info["width"] = s["width"]
            if s.get("height"):
                info["height"] = s["height"]
        elif ctype == "audio":
            info["has_audio"] = True
    return info
