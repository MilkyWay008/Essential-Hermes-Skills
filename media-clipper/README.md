<p align="center">✂️ <b>media-clipper</b> — Source-Agnostic Video Clipping: Any URL → HD Clip + Transcript + Hook</p>

**The source-agnostic media clipping skill for Hermes Agent: paste a video URL (YouTube, Vimeo, X, Instagram, TikTok — 1731+ sites) + start/end timestamps, and get a frame-accurate HD clip, a plain-text transcript, and agent-generated quotes/hook/caption. No site is special-cased: the same pipeline works for every link.**

![Type](https://img.shields.io/badge/Type-Skill-8A2BE2?style=for-the-badge)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-4B0082?style=for-the-badge)
![Agent](https://img.shields.io/badge/Agent-Hermes-00ADD8?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-1.0.0-2ea44f?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)

**Author:** MilkyWay008 · **Version:** 1.0.0 · **Tags:** `video`, `clip`, `download`, `yt-dlp`, `ffmpeg`, `whisper`, `faster-whisper`, `transcribe`, `YouTube`, `Vimeo`, `X`, `Twitter`, `TikTok`, `Instagram`, `caption`, `hook` · **Related skills:** [`clip-editing`](#), [`youtube-content`](#), [`youtube-search`](#)

---

## 📑 Table of Contents

- [💡 What This Skill Does](#what-this-skill-does)
- [✨ Key Features](#key-features)
- [⚙️ How It Works — The 6-Stage Pipeline](#how-it-works--the-6-stage-pipeline)
- [🚀 Quick Start / How to Trigger](#quick-start--how-to-trigger)
- [📁 Files / Structure](#files--structure)
- [⚠️ Pitfalls & Gotchas](#pitfalls--gotchas)
- [🔍 Search Keywords](#search-keywords)
- [📝 Credits & License](#credits--license)

---

## 💡 What This Skill Does

`media-clipper` turns a **video URL + timestamps** into shareable content in one flow. It is **source-agnostic**: the downloader (`yt-dlp`) supports 1731+ sites, so YouTube, Vimeo, X/Twitter, Instagram, TikTok, Twitch, Facebook and more all flow through the exact same pipeline — no site gets special-cased.

Given a URL and a start/end range, the skill:

1. **Downloads** the best-quality video+audio (merged MP4).
2. **Cuts** a frame-accurate HD clip with ffmpeg (re-encode, no keyframe snap).
3. **Transcribes** the clip with faster-whisper → clean plain-text TXT.
4. **Analyzes** the transcript via a Researcher sub-agent (best quotes, hooks, claims).
5. **Writes** an X post/caption via a Writer sub-agent.
6. **Delivers** clip + transcript + quotes + hook + caption to the user.

| Script | What it does |
|--------|--------------|
| `common.py` | Shared helpers — yt-dlp/ffmpeg/ffprobe path resolution, `run()`, `parse_flags()`, time parsing, `probe()` metadata |
| `download.py` | Download video/audio from any supported URL via bundled yt-dlp |
| `clip.py` | Frame-accurate ffmpeg cut (re-encode, original resolution); `--audio-only` drops video → `.m4a` |
| `transcribe.py` | faster-whisper transcription → plain-text transcript |
| `pipeline.py` | One-shot orchestrator: download → cut → transcribe (+ source cleanup); `--audio-only` outputs `.m4a` |

**The golden rule:** *never deliver an unverified clip.* Extract frames from the output and visually confirm the segment matches before handing anything to the user.

---

## ✨ Key Features

- **🌐 Source-agnostic** — yt-dlp handles 1731+ sites (YouTube, Vimeo, X, Instagram, TikTok, Twitch, Facebook, …). One URL, one pipeline, no special cases.
- **📦 Bundled yt-dlp** — ships `bin/yt-dlp` (Python zip-app) so there is no install step; runs under `python` on Windows.
- **🎯 Frame-accurate cuts** — `-ss` after `-i` + re-encode (`libx264 -crf 18`) means the clip starts exactly where you asked, no keyframe snapping.
- **📝 Built-in transcription** — faster-whisper (CPU int8) writes a clean, timestamp-free transcript ready for the Researcher sub-agent.
- **🔄 One-shot pipeline** — `pipeline.py` chains download → cut → transcribe and auto-removes the large source download (keeps the clip + transcript).
- **🎵 Audio-only mode** — `--audio-only` rips a full song (`.m4a`) or a time-ranged segment straight from a music video — no video stream, standalone music file.
- **🤖 Sub-agent content** — explicit `delegate_task` prompts turn the transcript into verbatim quotes, a hook, and a ready-to-post X caption.
- **🧱 Fully portable & standalone** — Python 3 stdlib (except faster-whisper in `transcribe.py`), all relative paths, works from any CWD, runs on Windows/Linux/macOS; copy the folder to any profile or machine.
- **🛡️ Clean failures** — every error is a readable `ERROR: <message>` + exit 1, never a raw Python traceback.

---

## ⚙️ How It Works — The 6-Stage Pipeline

```
1. acquire     download.py     <url>                 -> best-quality merged MP4
2. cut         clip.py         in.mp4 --start --end  -> frame-accurate HD clip
3. transcribe  transcribe.py   clip.mp4              -> plain-text transcript
4. analyze     Researcher sub-agent                  -> quotes / hooks / claims
5. write       Writer sub-agent                      -> X post / caption
6. deliver     clip + transcript + quotes + hook + caption to the user
```

Steps 1–3 are scripts; steps 4–5 are `delegate_task` sub-agents driven by the agent (full prompts live in `SKILL.md`); step 6 is the hand-off. The agent is responsible for the verification gate before delivery (see Pitfalls).

---

## 🚀 Quick Start / How to Trigger

> **TRIGGER:** The user gives a video URL (YouTube, Vimeo, X, Instagram, TikTok, …) plus start/end timestamps, or asks to clip/cut a segment from a video link. Trigger phrases: *"clip this video"*, *"cut a segment from this link"*, *"make a clip from 3:00 to 3:45"*, *"download a clip of ..."*, *"get the best quote from this video"*.

### Method 1 — One-shot pipeline (recommended)

```bash
python scripts/pipeline.py "https://www.youtube.com/watch?v=..." 16:43 17:10 --model base
```

Downloads the source, cuts the 16:43–17:10 clip, transcribes it, removes the huge source file, and prints a summary. Add `--keep` to keep the source download.

**Rip a song (or a song segment) from a music video — standalone audio:**

```bash
# Extract the full song as audio
python scripts/download.py "https://www.youtube.com/watch?v=..." --format audio

# Extract ONLY a segment (e.g. a chorus) as a standalone .m4a
python scripts/pipeline.py "https://www.youtube.com/watch?v=..." 1:30 2:15 --audio-only

# Or clip an audio file you already have
python scripts/clip.py music.mp4 chorus.m4a --start 1:30 --duration 45 --audio-only
```

`--audio-only` drops the video stream and writes AAC audio (use a `.m4a` output name). Works for any source yt-dlp supports — YouTube, Instagram, Vimeo, X, TikTok, and more.

### Method 2 — Step by step

```bash
# 1. Download (default: best merged video+audio -> ./clips/<title>-<id>/)
python scripts/download.py "https://www.youtube.com/watch?v=..." --out clips/

# 2. Cut a frame-accurate clip (re-encode)
python scripts/clip.py in.mp4 out.mp4 --start 16:43 --end 17:10
python scripts/clip.py in.mp4 out.mp4 --start 10 --duration 30   # --duration works too
python scripts/clip.py in.mp4 out.m4a --start 1:30 --duration 45 --audio-only  # audio only

# 3. Transcribe the clip (default model: base; first run downloads it)
python scripts/transcribe.py out.mp4 --model base --language en
```

Times accept `MM:SS`, `SS`, `SS.frac` and decimal seconds (`16:43`, `100.5`). For audio-only sources use `--format audio` on download.py; add `--audio-only` to clip.py/pipeline.py to output audio instead of video.

All scripts are Python 3, run from anywhere. Pass native `C:\...` paths; quote paths containing spaces.

---

## 📁 Files / Structure

| File | Purpose |
|------|---------|
| `SKILL.md` | The skill definition — full workflow, sub-agent prompts, script quick-reference, pitfalls, verification steps |
| `README.md` | This human-friendly overview of the skill (you are here) |
| `bin/yt-dlp` | Bundled yt-dlp (Python zip-app) — no install step needed |
| `scripts/common.py` | Shared helpers — yt-dlp resolution (`YTDLP_PATH` env → bundled `bin/yt-dlp` → PATH), ffmpeg/ffprobe resolution (`FFMPEG_PATH`/`FFPROBE_PATH` env → winget `%LOCALAPPDATA%` → PATH), `run()`, `parse_flags()`, time parsing, `probe()` |
| `scripts/download.py` | Download from any supported URL; prints title/duration/resolution/uploader/path |
| `scripts/clip.py` | Frame-accurate ffmpeg cut (re-encode, original resolution); `--audio-only` drops video → `.m4a` |
| `scripts/transcribe.py` | faster-whisper transcription → plain-text TXT |
| `scripts/pipeline.py` | Orchestrator: download → cut → transcribe + source cleanup + summary |

> ℹ️ Requires **Python 3** (+ `pip install faster-whisper` for transcription) and **ffmpeg/ffprobe** (any recent build) on PATH — or set `FFMPEG_PATH`/`FFPROBE_PATH`. yt-dlp is bundled. The skill is fully self-contained; copy the folder to any profile or machine as-is.

---

## ⚠️ Pitfalls & Gotchas

- **Keyframe snap on fast cuts** — `-ss` before `-i` with stream copy snaps to keyframes. `clip.py` re-encodes with `-ss` after `-i` for frame accuracy (slightly slower on long sources — the price of accuracy).
- **faster-whisper first-run model download** — the first transcription pulls the model (e.g. `base` ≈ 150 MB) into the HF cache; allow a minute. Offline machines fail with a clean ERROR.
- **yt-dlp site breakage** — extractors break when sites change; update with `python bin/yt-dlp -U` and retry.
- **Geo-blocks / private videos / 404s** — clean ERROR + exit 1, never a traceback. Report the video as unavailable; don't try to bypass restrictions.
- **Audio-only sources** — use `--format audio`; `clip.py` maps audio only when present (`-map 0:a:0?`), so video-only clips still cut fine.
- **Always verify** — extract frames from the clip and visually confirm before delivery (see Verification below).
- **Windows paths in bash** — pass native `C:\...` paths; quote paths containing spaces.

### Verification (mandatory before delivery)

1. Extract a frame from the clip (`ffmpeg -ss 0.2 -i clip.mp4 -frames:v 1 frame.png`, or the sibling `clip-editing` skill's `frames.py`) and visually confirm the content.
2. `ffprobe` the clip: duration ≈ end − start, resolution = source resolution.
3. Read the transcript: word count > 0, matches the clip's audio.

### Known limitations

| Limitation | Workaround |
|------------|-----------|
| yt-dlp extractor breakage for a specific site | `python bin/yt-dlp -U` and retry |
| First-run whisper model download is slow | Use `--model tiny` for quick checks |
| Accurate cut decodes from the start of long sources | Prefer cutting near the start, or cut in two passes |
| Transcription needs network for first model fetch | Pre-download the model, or use a local cache |
| Steps 4–5 need an agent with `delegate_task` | Run scripts 1–3 manually if no sub-agent support |

---

## 🔍 Search Keywords

`media-clipper`, `video clip`, `clip video`, `cut segment`, `download video`, `yt-dlp`, `YouTube clipper`, `Vimeo clip`, `X video`, `Twitter clip`, `Instagram clip`, `TikTok clip`, `Twitch clip`, `ffmpeg cut`, `frame accurate`, `transcribe video`, `faster-whisper`, `whisper transcript`, `best quote`, `video hook`, `X caption`, `video to text`, `clip editing`, `Hermes-OTG`, `clip-editing`, `youtube-content`, `youtube-search`

---

## 📝 Credits & License

- **Author:** MilkyWay008 · **Version:** 1.0.0
- **Tools used:** [yt-dlp](https://github.com/yt-dlp/yt-dlp) (bundled binary, 1731+ sites) · [ffmpeg](https://ffmpeg.org) / [ffprobe](https://ffmpeg.org/ffprobe.html) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · Python 3 (stdlib only for common/download/clip/pipeline)
- **Related skills:** `clip-editing` (ffmpeg clip editing + vision verification on local files) · `youtube-content` (YouTube transcripts to summaries) · `youtube-search` (find YouTube videos)

Released under the **MIT License**. This skill is provided as-is — always visually verify clipped segments before publishing.
