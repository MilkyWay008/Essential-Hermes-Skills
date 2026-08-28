"""overlay_text.py — add a text overlay to a clip.

Usage: python overlay_text.py <in.mp4> <out.mp4> --text "E:\ -> F:\" [--pos bottom|top|center] [--size 48] [--start 0] [--duration 10]
"""
import os
import sys

from common import FFMPEG, parse_flags, run


def _pick_font():
    for name in ("segoeui.ttf", "arial.ttf", "consola.ttf", "cour.ttf"):
        p = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.exists(p):
            return p
    return None


def _escape_drawtext(s):
    # order matters: backslash first, then colon, %, then quote
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("%", "\\%").replace("'", "\\'")


def main():
    positional, values = parse_flags(
        sys.argv[1:],
        {"--text": True, "--pos": True, "--size": True, "--start": True, "--duration": True},
    )
    if len(positional) < 2:
        sys.exit("usage: python overlay_text.py <in.mp4> <out.mp4> --text 'TEXT' [--pos bottom|top|center] [--size 48]")
    inp, out = positional[0], positional[1]
    text = values.get("--text")
    if not text:
        sys.exit("ERROR: --text is required")
    pos = values.get("--pos", "bottom")
    if pos not in ("bottom", "top", "center"):
        sys.exit("ERROR: --pos must be bottom|top|center")
    size = values.get("--size", "48")
    font = _pick_font()
    if not font:
        sys.exit("ERROR: no suitable Windows font found")
    # use forward slashes so only the drive colon needs escaping
    # (backslashes would need double-escaping inside drawtext)
    fontfile = font.replace("\\", "/").replace(":", "\\:")

    if pos == "bottom":
        xy = "x=(w-text_w)/2:y=h-text_h-40"
    elif pos == "top":
        xy = "x=(w-text_w)/2:y=40"
    else:
        xy = "x=(w-text_w)/2:y=(h-text_h)/2"

    drawtext = (f"drawtext=fontfile='{fontfile}':text='{_escape_drawtext(text)}'"
                f":fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=12:{xy}")

    vf = drawtext
    start = values.get("--start")
    duration = values.get("--duration")
    if start or duration:
        # enable=between(t,start,end)
        t0 = float(start) if start else 0.0
        t1 = float(duration) if duration else 1e9
        vf += f":enable='between(t,{t0},{t1})'"

    cmd = [FFMPEG, "-y", "-i", inp, "-vf", vf,
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-an", out]
    run(cmd)
    print(f"OK: {out} (text at {pos})")


if __name__ == "__main__":
    main()
