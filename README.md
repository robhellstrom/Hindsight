# Hindsight

**Turn portrait phone video into landscape 16:9 using real footage, not blur or AI fill.**

When a vertical video is shown on a wide screen you usually get black bars or a stretched blur. Hindsight fills the sides with scenery the camera *actually saw* at other moments in the same clip. Phones sway, pan and travel, so most clips have captured far more than any single frame shows.

The live picture stays untouched in the centre. The rebuilt sidebars are softly blurred and dimmed so viewers can tell they are reconstructed. Nothing is invented: anything the camera never saw falls back to a conventional blur.

## Example: filmed from a train

Portrait clip shot through a train window (left) and the Hindsight result (right). The sidebars are real scenery the train passed a moment earlier or was about to pass.

![Before and after: portrait train clip widened to 16:9](examples/train-compare.jpg)

![Hindsight widening a train-window clip](examples/train-after.gif)

Full clips: [before (portrait)](examples/train-before.mp4) · [after (16:9)](examples/train-after.mp4)

## What it can do

**Handles two kinds of camera movement, detected automatically:**

| Camera | Typical clip | How the sidebars are filled |
|---|---|---|
| **Turning in place** | Concerts, events, street scenes, handheld sway or a pan | Frames are stitched into a spherical panorama around the camera. A per-pixel median removes people and other moving things. |
| **Travelling** | Out of a train, car or boat window | Scenery ahead of the frame comes from later moments and scenery already passed from earlier ones. Each row moves at its own speed (near track or road faster than distant trees) along the measured direction of travel, so a tilted phone is followed too. |

To spot a travelling shot, Hindsight looks for steady one-way motion where near and far parts of the scene move at clearly different speeds (parallax). Use `--mode travel` or `--mode pan` to override it.

**Fixes letterboxed uploads.** A landscape video that is really portrait video with black or blurred side bars is detected, and the real picture is cropped out and re-widened. Genuine landscape video is left alone.

**Copes with phone footage straight from the camera.** HDR (Dolby Vision / HLG), rotated and HEVC files are converted automatically. Audio is kept.

**Reports how much is real.** Each run prints the share of sidebar area filled from real footage. Areas the camera never saw fall back to a dark blur, and `--debug` tints them red.

## Usage

```sh
pip install opencv-python-headless numpy scipy   # plus ffmpeg on your PATH
python3 scripts/widen.py input.mov "output.mp4"
```

| Want | Option |
|---|---|
| Sharper sidebars | `--blur 0` (or `--blur 4`) |
| Sidebars as bright and colourful as the centre | `--dim 1 --sat 1` |
| 4K or smaller output | `--height 2160` / `--height 720` |
| Force a camera model | `--mode travel` / `--mode pan` |
| Show never-seen areas | `--debug` |

Runs on macOS, Windows and Linux with Python 3.9+. Expect roughly 10 seconds of processing per second of 1080p video on a small machine.

## Limits

- A locked-off camera (tripod, phone on a table) sees nothing beyond its frame, so there is nothing real to fill with.
- In travel mode, one sidebar is empty at the very start of the clip and the other at the very end, because there is no earlier or later footage to draw from.
- Reflections on a window move with the camera rather than the scenery, so they smear in the sidebars.
- Nearby objects can look slightly stretched at the seams, which the blur mostly hides.

## Files

| File | Purpose |
|---|---|
| `scripts/widen.py` | Entry point. Normalises the input, picks the camera model, builds the panorama for turning shots. |
| `scripts/travel.py` | Travelling-camera model (trains, cars, boats). |
| `scripts/pillarbox.py` | Detects black or blurred side bars in landscape uploads. |
| `SKILL.md` | Lets Claude run Hindsight as a skill: upload a video and ask it to widen it. |
