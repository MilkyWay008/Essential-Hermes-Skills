"""transcribe.py — transcribe a media file with faster-whisper.

Usage:
  python transcribe.py <in.mp4|in.m4a|in.wav> [--out TXT] [--model tiny|base|small|medium] [--language en]

Writes a plain-text transcript (no timestamps) to --out (default: same dir as
the input, <input-stem>.txt). The only external dependency is faster-whisper;
if it is missing the script exits with a clean install hint. No raw tracebacks.
"""
import os
import sys

from common import parse_flags, probe


def transcribe(inp, out=None, model_name="base", language=None):
    """Transcribe inp to a plain-text file. Returns (out_path, info_dict)."""
    # --- validation ---------------------------------------------------------
    if not os.path.isfile(inp):
        sys.exit(f"ERROR: input file not found: {inp}")
    if model_name not in ("tiny", "base", "small", "medium"):
        sys.exit(
            f"ERROR: unknown --model '{model_name}'. Use tiny, base, small or medium."
        )
    if not out:
        stem = os.path.splitext(os.path.basename(inp))[0]
        out = os.path.join(os.path.dirname(inp), stem + ".txt")
    if os.path.abspath(out) == os.path.abspath(inp):
        sys.exit(
            "ERROR: --out must differ from the input file — writing the "
            "transcript here would overwrite your source media."
        )

    # --- validate output path BEFORE any model download (fail fast) ----------
    out_dir = os.path.dirname(os.path.abspath(out))
    if out_dir and not os.path.isdir(out_dir):
        sys.exit(
            f"ERROR: output directory does not exist: {os.path.dirname(out)} "
            "(create it first)"
        )
    if os.path.isdir(out):
        sys.exit(f"ERROR: --out is a directory, not a file: {out}")

    # --- input sanity -------------------------------------------------------
    meta = probe(inp)
    if not meta:
        sys.exit(f"ERROR: cannot read media info from {inp} (ffprobe failed).")
    if not meta.get("has_audio"):
        sys.exit(
            f"ERROR: {inp} has no audio stream — nothing to transcribe. "
            "Download with --format bestvideo+bestaudio (or audio) so audio is included."
        )

    # --- dependency ---------------------------------------------------------
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit(
            "ERROR: faster-whisper is not installed. Install it with: "
            "pip install faster-whisper"
        )

    # --- load model (first run downloads it to the HF cache) ----------------
    try:
        print(f"Loading faster-whisper model '{model_name}' (first run downloads it)...")
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
    except Exception as exc:  # noqa: BLE001 — any failure -> clean error
        sys.exit(f"ERROR: failed to load whisper model '{model_name}': {exc}")

    # --- transcribe ---------------------------------------------------------
    try:
        segments, info = model.transcribe(
            inp,
            language=language or None,
            vad_filter=False,
            beam_size=5,
        )
        parts = []
        segs = []
        for seg in segments:
            segs.append(seg)
            if seg.text and seg.text.strip():
                parts.append(seg.text.strip())
        text = " ".join(parts).strip()
    except Exception as exc:  # noqa: BLE001 — any failure -> clean error
        sys.exit(f"ERROR: transcription failed: {exc}")

    try:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    except OSError as exc:  # noqa: BLE001 — any write failure -> clean error
        sys.exit(f"ERROR: cannot write transcript to {out}: {exc}")

    # --- report -------------------------------------------------------------
    words = len(text.split()) if text else 0
    print(f"Transcript: {out}")
    print(f"  words: {words}")
    print(f"  detected language: {info.language} (p={info.language_probability:.2f})")
    print(f"  model: {model_name}")
    dur = info.duration or meta.get("duration")
    print(f"  duration: {dur:.1f}s" if dur else "  duration: ?")
    print("  segment timestamps (first 5, reference only):")
    for seg in segs[:5]:
        print(f"    [{seg.start:.2f} - {seg.end:.2f}] {seg.text.strip()}")
    return out, {
        "language": info.language,
        "language_probability": info.language_probability,
        "model": model_name,
        "words": words,
    }


def main():
    positional, values = parse_flags(
        sys.argv[1:],
        {"--out": True, "--model": True, "--language": True},
    )
    if not positional:
        sys.exit(
            "usage: python transcribe.py <in.mp4|in.m4a|in.wav> [--out TXT] "
            "[--model tiny|base|small|medium] [--language en]"
        )
    if len(positional) > 1:
        sys.exit(f"ERROR: unexpected argument '{positional[1]}'.")
    transcribe(
        positional[0],
        out=values.get("--out"),
        model_name=values.get("--model", "base"),
        language=values.get("--language"),
    )


if __name__ == "__main__":
    main()