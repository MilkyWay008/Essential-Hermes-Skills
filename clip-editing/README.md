<p align="center">🎬 <b>clip-editing</b> — Trim, Cut, Merge & Annotate Screen-Capture Clips with ffmpeg</p>

**The ffmpeg-based video editing skill for Hermes Agent: probe → review frames → trim/cut/merge/concat/overlay/speed — with built-in vision verification before you ever deliver a clip. Every short screen-capture demo, marketing clip, or recording gets edited cleanly and checked visually, no matter how many takes or how much junk is at the start.**

![Type](https://img.shields.io/badge/Type-Skill-8A2BE2?style=for-the-badge)
![Platform](https://img.shields.io/badge/Platform-Windows-4B0082?style=for-the-badge)
![Agent](https://img.shields.io/badge/Agent-Hermes-00ADD8?style=for-the-badge)
![Version](https://img.shields.io/badge/Version-1.0.0-2ea44f?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)

**Author:** MilkyWay008 · **Version:** 1.0.0 · **Tags:** `video`, `clip`, `ffmpeg`, `ffprobe`, `edit`, `trim`, `cut`, `merge`, `concat`, `overlay`, `speed` · **Related skills:** [`manim-video`](#), [`hyperframes`](#), [`open-source-project-launch`](#)

---

## 📑 Table of Contents

- [💡 What This Skill Does](#what-this-skill-does)
- [✨ Key Features](#key-features)
- [⚙️ How It Works — The Edit Pipeline](#how-it-works--the-edit-pipeline)
- [🚀 Quick Start / How to Trigger](#quick-start--how-to-trigger)
- [📁 Files / Structure](#files--structure)
- [⚠️ Pitfalls & Gotchas](#pitfalls--gotchas)
- [🔍 Search Keywords](#search-keywords)
- [📝 Credits & License](#credits--license)

---

## 💡 What This Skill Does

`clip-editing` is the **screen-capture clip editing** skill for Hermes Agent. Whenever the user records short clips (screen demos, marketing footage, walkthroughs) and wants them cleaned up, this skill edits the footage directly with ffmpeg — and, crucially, **visually verifies the result before delivery** by extracting frames for the agent to review.

It covers the full edit workflow on existing MP4 clips:

| Script | What it does |
|--------|--------------|
| `probe.py` | Read duration / resolution / fps / size before editing |
| `frames.py` | Extract frames so the agent can SEE the clip (via vision) |
| `trim.py` | Remove junk from start/end (fumbling, stray windows, dead air) |
| `cut.py` | Remove a middle segment |
| `merge.py` | Merge multiple clips in order (re-encode) |
| `concat.py` | Lossless stream-copy concat via list file (fast join of same-codec clips; auto-falls back to re-encode) |
| `overlay_text.py` | Add a text overlay (bottom/top/center) |
| `speed.py` | Speed a clip up or down |

**The golden rule:** *never deliver an unverified clip.* After any edit, extract frames from the output and visually confirm — clean start frame, correct content, no fumbling visible.

---

## ✨ Key Features

- **🎯 Probe-first workflow** — `probe.py` gives duration/fps so you know exactly how much junk to trim and where to cut, before touching the footage.
- **👁️ Vision-verified editing** — `frames.py` extracts frames at 1-2fps so the agent can SEE the clip and pick precise trim/cut points; the same verification is the final gate before delivery.
- **✂️ Full edit toolkit** — trim (start/end junk), cut (middle segment), merge (re-encode), concat (lossless stream copy), text overlay, speed up/down.
- **⚡ Lossless fast path** — `concat.py` joins same-codec clips with `-c copy` (stream copy, near-instant, zero quality loss) — ideal for marketing clips shot with identical settings.
- **🛡️ Safe fallback** — `concat.py` auto-probes every input for codec/resolution/pix_fmt/fps/timebase compatibility and falls back to a scale-normalizing re-encode on mismatch — never a silent 0-byte file.
- **🔤 Correct drawtext escaping** — handles Windows font paths, colons, percent signs and quotes in text overlays (verified pixel-identical to a reference render).
- **🧱 Fully portable & standalone** — no hardcoded paths, all relative-path friendly; works from any CWD; copy the folder to any profile or machine (Python + ffmpeg only).
- **✅ Hardened with real-world quirks** — handles UTF-8 BOM lists, CRLF line endings, paths with spaces and apostrophes, `outpoint` directives, and typo'd output directories.

---

## ⚙️ How It Works — The Edit Pipeline

**HARD RULE — Always verify before delivering:**

```
Step 1: PROBE    probe.py — duration/fps/size, know the footage
Step 2: FRAMES   frames.py — extract frames, agent reviews via vision
Step 3: EDIT     trim / cut / merge / concat / overlay / speed
Step 4: VERIFY   frames.py on the output — clean start, correct content
Step 5: REPORT   state before/after duration and what changed
```

### concat vs merge (the golden rule)

| Situation | Tool |
|-----------|------|
| Joining same-codec clips (multiple takes, identical settings) | **`concat.py`** — lossless stream copy, near-instant |
| Clips differ in codec/resolution/pix_fmt/fps/timebase | `concat.py` auto-falls back to re-encode |
| Arbitrary mismatched clips, simple video-only join | `merge.py` — re-encode concat filter |
| Filenames contain apostrophes | Both route to the re-encode path automatically |

---

## 🚀 Quick Start / How to Trigger

> **TRIGGER:** User records screen-capture clips (MP4) and wants them trimmed, cut, merged, or annotated, or asks to review/verify a video clip. Trigger phrases: *"trim the clip"*, *"cut out the middle"*, *"merge the takes"*, *"add text to the clip"*, *"check the clip"*, *"edit the clip"*.

### Method 1 — Probe first

```bash
python scripts/probe.py in.mp4
```

Gives duration / resolution / fps / size so you know how much junk to trim and the exact timestamps to cut.

### Method 2 — Review frames (the agent sees the clip)

```bash
python scripts/frames.py in.mp4 outdir --fps 1
```

Extracts frames at 1-2fps so the agent can review the clip via vision and pick precise trim/cut points.

### Method 3 — Edit

```bash
# Trim junk from start/end (accurate re-encode by default, --fast = stream copy)
python scripts/trim.py in.mp4 out.mp4 --start 3 --duration 10

# Cut a middle segment
python scripts/cut.py in.mp4 out.mp4 --remove 3-5

# Merge multiple clips in order
python scripts/merge.py out.mp4 a.mp4 b.mp4

# Lossless concat via list file (file 'clip1.mp4' per line)
python scripts/concat.py out.mp4 list.txt

# Add a text overlay
python scripts/overlay_text.py in.mp4 out.mp4 --text "E:\ -> F:\" --pos bottom

# Speed up/down
python scripts/speed.py in.mp4 out.mp4 --factor 1.25
```

### Method 4 — Verify the OUTPUT (mandatory)

```bash
python scripts/frames.py out.mp4 review_dir --fps 1
```

Extract frames from the edited clip and visually confirm: clean start frame, correct content, no fumbling visible. **Never deliver an unverified clip.**

All scripts are Python 3 (stdlib only — subprocess + json), run from anywhere. Pass native `C:\...` paths; quote paths containing spaces.

---

## 📁 Files / Structure

| File | Purpose |
|------|---------|
| `SKILL.md` | The skill definition — full workflow, script quick-reference, pitfalls, verification steps |
| `README.md` | This human-friendly overview of the skill (you are here) |
| `scripts/common.py` | Shared helpers — ffmpeg/ffprobe path resolution (`FFMPEG_PATH`/`FFPROBE_PATH` env → winget `%LOCALAPPDATA%` → PATH), `run()` command helper, `parse_flags()` |
| `scripts/probe.py` | Read duration / resolution / fps / size |
| `scripts/frames.py` | Extract frames for agent vision review |
| `scripts/trim.py` | Remove junk from start/end |
| `scripts/cut.py` | Remove a middle segment |
| `scripts/merge.py` | Merge multiple clips (re-encode) |
| `scripts/concat.py` | Lossless stream-copy concat + auto-fallback to re-encode |
| `scripts/overlay_text.py` | Add text overlay (bottom/top/center) |
| `scripts/speed.py` | Speed up/down |

> ℹ️ Requires only **Python 3** and **ffmpeg/ffprobe** (any recent build) on PATH — or set `FFMPEG_PATH`/`FFPROBE_PATH` env vars. No other dependencies. The skill is fully self-contained in the folder above; copy it to any profile or machine as-is.

---

## ⚠️ Pitfalls & Gotchas

- **`-c copy` trims snap to keyframes** — screen captures have sparse keyframes, so stream-copy trims can be off by seconds. `trim.py` re-encodes by default for accuracy; `--fast` is only for quick drafts.
- **drawtext escaping** — fontfile colons must be escaped (`C\:/Windows/Fonts/segoeui.ttf`), and the path must use **forward slashes** (backslashes get mangled). Text colons/percent/backslashes must be escaped in order: backslash → colon → percent → quote. `overlay_text.py` handles all of this internally.
- **Fonts on Server 2025** — arial.ttf may not exist; `overlay_text.py` falls back to segoeui.ttf (always present on Windows).
- **Merge needs matching codecs** — clips from the same recorder are fine. `merge.py` re-encodes via the concat filter so minor mismatches still work.
- **Apostrophes in filenames** — cannot be quoted for the stream-copy concat list; both `concat.py` and `merge.py` route them to the re-encode path automatically.
- **Typo'd output directories** — `concat.py` fails with a clean `ERROR:` message (exit 1), never a raw Python traceback.
- **Windows paths in bash** — pass native `C:\...` paths; Python handles them. Quote paths containing spaces.
- **Always verify** with `frames.py` after editing — the agent's vision check is the final gate.

### Known limitations

| Limitation | Workaround |
|------------|-----------|
| `-c copy` trims snap to keyframes | Use `trim.py --fast` only for drafts; re-encode for accuracy |
| `merge.py` can't join differing resolutions | Use `concat.py` (scale-normalizing re-encode fallback) |
| Audio-only / no-video clips can't be joined | `concat.py` errors with a clear actionable message |
| No audio editing (voiceovers, background music) | Use `manim-video`'s audio muxing or a dedicated audio skill |

---

## 🔍 Search Keywords

`clip-editing`, `clip editing`, `video editing`, `ffmpeg`, `ffprobe`, `screen capture`, `screen recording`, `demo clip`, `marketing clip`, `trim video`, `cut video`, `merge clips`, `concat clips`, `stream copy`, `lossless concat`, `text overlay`, `drawtext`, `speed up video`, `speed down video`, `extract frames`, `vision review`, `verify clip`, `MP4`, `gdigrab`, `Hermes-OTG`, `open-source-project-launch`, `manim-video`, `hyperframes`

---

## 📝 Credits & License

- **Author:** MilkyWay008 · **Version:** 1.0.0
- **Tools used:** [ffmpeg](https://ffmpeg.org) / [ffprobe](https://ffmpeg.org/ffprobe.html) (any recent build; tested on 8.1.1 winget full build), Python 3 (stdlib only)
- **Related skills:** `manim-video` (generative math/explainer videos; its ffmpeg stitching is automated by `concat.py`) · `hyperframes` (HTML-composition video rendering + QA) · `open-source-project-launch` (uses `clip-editing`'s `overlay_text.py` for demo-clip text overlays)

Released under the **MIT License**. This skill is provided as-is — always visually verify edited clips before publishing.

---

<p align="center">🎬 <b>Probe first, review frames, edit clean, verify before you ship — every clip, every time.</b></p>
