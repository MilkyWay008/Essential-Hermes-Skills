"""probe.py — print duration/resolution/fps/size of a video file."""
import json
import sys

from common import FFPROBE, run


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: python probe.py <input.mp4>")
    inp = sys.argv[1]
    r = run([FFPROBE, "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", inp])
    data = json.loads(r.stdout)
    fmt = data.get("format", {})
    try:
        dur = float(fmt.get("duration", 0))
    except (TypeError, ValueError):
        dur = 0.0
    print(f"duration_s: {dur:.2f}")
    print(f"size_bytes: {fmt.get('size', '?')}")
    for s in data.get("streams", []):
        ct = s.get("codec_type")
        if ct == "video":
            print(f"video: {s.get('codec_name')} {s.get('width')}x{s.get('height')} "
                  f"fps={s.get('avg_frame_rate')} pix_fmt={s.get('pix_fmt')}")
        elif ct == "audio":
            print(f"audio: {s.get('codec_name')} {s.get('sample_rate')}Hz channels={s.get('channels')}")


if __name__ == "__main__":
    main()
