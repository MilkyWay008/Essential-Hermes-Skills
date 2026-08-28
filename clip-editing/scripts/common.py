"""Shared helpers for clip-editing scripts. Resolves ffmpeg/ffprobe paths."""
import os
import shutil
import subprocess
import sys


def _find_binary(name: str) -> str:
    env = os.environ.get("FFMPEG_PATH" if name == "ffmpeg" else "FFPROBE_PATH")
    if env and os.path.exists(env):
        return env
    localappdata = os.environ.get("LOCALAPPDATA", os.path.join(os.path.expanduser("~"), "AppData", "Local"))
    known_dir = os.path.join(
        localappdata,
        "Microsoft", "WinGet", "Packages",
        "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe",
        "ffmpeg-8.1.1-full_build", "bin",
    )
    candidate = os.path.join(known_dir, name + ".exe")
    if os.path.exists(candidate):
        return candidate
    found = shutil.which(name)
    if found:
        return found
    sys.exit(f"ERROR: {name} not found. Set FFMPEG_PATH/FFPROBE_PATH env var.")


FFMPEG = _find_binary("ffmpeg")
FFPROBE = _find_binary("ffprobe")


def run(cmd, **kw):
    """Run a command, print it, and exit non-zero with stderr tail on failure."""
    print("RUN: " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        sys.exit(r.returncode)
    return r


def parse_flags(args, flag_spec):
    """Minimal flag parser. flag_spec: dict flag -> bool (takes value?). Returns (positional, values)."""
    positional = []
    values = {}
    i = 0
    while i < len(args):
        a = args[i]
        if a in flag_spec:
            if flag_spec[a]:
                values[a] = args[i + 1]
                i += 2
            else:
                values[a] = True
                i += 1
        else:
            positional.append(a)
            i += 1
    return positional, values
