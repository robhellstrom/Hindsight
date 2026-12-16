# Hindsight

**Turn portrait phone video into landscape 16:9 using real footage, not blur or AI fill.**

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-support%20Hindsight-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/robhellstrom)

When a vertical video is shown on a wide screen you usually get black bars or a stretched blur. Hindsight fills the sides with scenery the camera *actually saw* at other moments in the same clip. Phones sway, pan and travel, so most clips have captured far more than any single frame shows.

The live picture stays untouched in the centre. The rebuilt sidebars are softly blurred and dimmed so viewers can tell they are reconstructed. Nothing is invented: anything the camera never saw falls back to a conventional blur.

## Examples

Each animation shows the usual black-bar version on top and the Hindsight result below, playing in sync. They are **GIF previews** with reduced size, colour and frame rate so they load quickly. Follow the links under each one for the full-quality videos.

### Following a surfer

The camera pans and zooms in to follow a young surfer along a wave. Almost everything in shot is moving water, so Hindsight switches to its sea mode: it tracks the camera's pan, tilt and zoom from the horizon and headlands, and fills the sidebars with whole snapshots of the sea from other moments, scaled to the current zoom. About 66% of the sidebar area comes from real footage.

![Before and after: surfing clip, black bars vs Hindsight](examples/surf-before-after.gif)

*GIF preview.* Full quality: [original clip](examples/surf-original.mov) · [Hindsight output, untouched](examples/surf-after.mp4)

### Handheld in the city

A portrait clip panning across Sydney buildings. About 71% of the sidebar area comes from real footage of the street, captured as the phone moved.

![Before and after: Sydney city clip, black bars vs Hindsight](examples/city-before-after.gif)

*GIF preview.* Full quality: [original iPhone clip](examples/city-original.mov) · [Hindsight output, untouched](examples/city-after.mp4)

*Watch for the bird that flies across at the end and leaves the live picture on the left. It doesn't reappear in the left sidebar, because the camera never saw it there. Hindsight only shows what the camera has already captured; it never predicts or invents.*

### Filmed from a train

A portrait clip shot through a train window. Hindsight spots that the camera is travelling and switches mode: the sidebars show scenery the train passed a moment earlier or was about to pass, with the near track moving faster than the distant trees.

![Before and after: train-window clip, black bars vs Hindsight](examples/train-before-after.gif)

*GIF preview.* Full quality: [original iPhone clip](examples/train-original.mov) · [Hindsight output, untouched](examples/train-after.mp4)

### Replacing existing side bars

Portrait video often arrives already turned into landscape, with black bars or a stretched, blurred copy of itself down each side. Phones, editing apps and TV news do this all the time. Give Hindsight that landscape file as it is: it finds the real portrait picture inside, crops it out, and replaces the bars with real scenery. Here the city clip was given typical blurred side bars first.

![Before and after: blurred side bars replaced by Hindsight](examples/bars-before-after.gif)

*GIF preview.* Full quality: [input with blurred bars](examples/bars-blurred-input.mp4) · [Hindsight output, untouched](examples/bars-blurred-after.mp4)

The originals are the clips exactly as filmed (location data removed). The iPhone files are HEVC with HDR, so download them to play, as some browsers won't play them inline. The "untouched" outputs are Hindsight's results with no further editing. Try it yourself: `python3 scripts/widen.py examples/city-original.mov out.mp4`

## Seen on TV: everyone films in portrait

A current TV ad for Meta's smart glasses ("Keep your eye on the ball") shows a whole tennis crowd filming in portrait, then a few seconds of portrait footage of the match, shown as recorded with Meta glasses. Here is that clip as broadcast (top) and after Hindsight (bottom), with the stands and court filled in from the rest of the camera's sweep.

![Portrait tennis clip from a Meta glasses ad, before and after Hindsight](examples/tennis-meta-glasses-before-after.gif)

*GIF preview of a 1.5-second excerpt, played forward and back.* The original was recorded with Meta glasses, according to the ad. Video recorded on Meta glasses is portrait as well, and Hindsight turns it into 16:9 landscape the same way as phone video: run it through `widen.py`, or attach it in Claude and ask to widen it.

*The excerpt is © Meta and is shown here only to demonstrate and comment on portrait footage. Hindsight is not affiliated with or endorsed by Meta. If you are the rights holder and would like it removed, please open an issue.*

## What it can do

**Handles three kinds of shot, detected automatically:**

| Camera | Typical clip | How the sidebars are filled |
|---|---|---|
| **Turning in place** | Concerts, events, street scenes, handheld sway or a pan | Frames are stitched into a spherical panorama around the camera. A per-pixel median removes people and other moving things. |
| **Travelling** | Out of a train, car or boat window | Scenery ahead of the frame comes from later moments and scenery already passed from earlier ones. Each row moves at its own speed (near track or road faster than distant trees) along the measured direction of travel, so a tilted phone is followed too. |
| **Sea or lake** | Surfing, boats, swimmers, beaches | Almost everything moves, so the camera's pan, tilt and zoom are tracked only from the horizon and headlands. Each sidebar is filled with as few whole snapshots as possible, scaled to the current zoom, so waves stay intact. |

A **travelling** shot shows steady one-way motion at a constant speed, with the nearby ground at the bottom of the frame moving clearly faster than distant scenery (parallax). A quick pan past nearby people is not mistaken for one. A **sea or lake** shot has a straight, steady horizon with much more movement below it than above. Use `--mode pan`, `--mode travel` or `--mode sea` to override the choice.

**Copes with zoom.** In sea mode, zooming in or out while filming is tracked, and snapshots from before the zoom are scaled to match.

**Replaces existing side bars.** A landscape video that is really portrait video with black or blurred side bars (also called pillarboxing) is detected automatically. The real picture is cropped out and re-widened, and the bars are replaced with real scenery. It needs both clear signs (bars with almost no detail, and a fixed, sharp edge where the picture starts) before it acts, so genuine landscape video is left alone.

**Copes with phone footage straight from the camera.** HDR (Dolby Vision / HLG), rotated and HEVC files are converted automatically. Audio is kept.

**Reports how much is real.** Each run prints the share of sidebar area filled from real footage. Areas the camera never saw fall back to a dark blur, and `--debug` tints them red.

## How to use it

There are two ways to run Hindsight:

- **On any device, with no setup, using Claude.** This works on iPhone, iPad, Android, and in a web browser. Best for short clips.
- **On your own computer.** This works on Mac, Windows and Linux. Best for longer clips, batches or full control.

### Option 1: In Claude (iPhone, iPad, Android, web, desktop)

Hindsight is packaged as a Claude Skill. Claude runs it for you in the cloud, so your phone does no processing.

**One-time setup** (easiest on a computer or in a phone's web browser):

1. Download [`skill/hindsight.skill`](skill/hindsight.skill) from this repository. Tap the file, then the download button.
2. Sign in at [claude.ai](https://claude.ai). In **Settings → Capabilities**, make sure **Code execution and file creation** is on (newer layouts call it **Create and edit files**). Skills need it.
3. Go to **[Customize → Skills](https://claude.ai/customize/skills)**, upload `hindsight.skill`, and check that it's switched on.

**Every time after that:**

1. Open the Claude app on any device (or claude.ai) and start a new chat.
2. Attach a portrait video straight from your camera roll, or a landscape video that has black or blurred side bars.
3. Type **"widen this video"** (or **"replace the side bars"** for a landscape video with bars).
4. Claude sends back the 16:9 version, and tells you how much of the sidebars came from real footage.

You can also ask for changes in plain words, like *"make the sides sharper"*, *"keep the colours as bright as the middle"* or *"make it 4K"*.

Tips: clips up to about 30 seconds work best; for longer ones Claude will offer to process the first 30 seconds. Menu names in Claude can change over time; if they differ, see Anthropic's guide to [using skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude).

### Option 2: On your computer

You need **Python 3.9 or newer**, **ffmpeg**, and three Python packages. First, get the code: click the green **Code** button on this page → **Download ZIP**, then unzip it. Or, with git:

```sh
git clone https://github.com/robhellstrom/Hindsight.git
```

Then follow the steps for your system.

<details open>
<summary><b>macOS</b></summary>

1. Install [Homebrew](https://brew.sh) if you don't have it, then in **Terminal**:
   ```sh
   brew install python ffmpeg
   ```
2. Go into the Hindsight folder and set up a private Python environment, which only needs doing once:
   ```sh
   cd ~/Downloads/Hindsight-main      # or wherever you put it
   python3 -m venv .venv
   source .venv/bin/activate
   pip install opencv-python-headless numpy scipy
   ```
3. Widen a video. Tip: drag the video from Finder into the Terminal window to type its path for you.
   ```sh
   python3 scripts/widen.py ~/Movies/IMG_1234.mov "IMG_1234 widened.mp4"
   ```
   Next time, just `cd` into the folder and run `source .venv/bin/activate` before step 3.

To get a video off your iPhone, AirDrop it to your Mac or export it from Photos (**File → Export → Export Unmodified Original**).
</details>

<details>
<summary><b>Windows</b></summary>

1. Install Python from [python.org](https://www.python.org/downloads/). In the installer, tick **"Add python.exe to PATH"**.
2. Install ffmpeg. In **PowerShell**:
   ```powershell
   winget install Gyan.FFmpeg
   ```
   Then close and reopen PowerShell so it can find ffmpeg.
3. Go into the Hindsight folder and install the packages, which only needs doing once:
   ```powershell
   cd $HOME\Downloads\Hindsight-main
   py -m pip install opencv-python-headless numpy scipy
   ```
4. Widen a video:
   ```powershell
   py scripts\widen.py "C:\Users\you\Videos\IMG_1234.mov" "IMG_1234 widened.mp4"
   ```
</details>

<details>
<summary><b>Linux</b></summary>

```sh
sudo apt install python3 python3-venv ffmpeg      # Debian/Ubuntu; use your distro's package manager otherwise
cd Hindsight
python3 -m venv .venv && source .venv/bin/activate
pip install opencv-python-headless numpy scipy
python3 scripts/widen.py input.mov "output.mp4"
```
</details>

**What you'll see:** Hindsight prints which camera model it chose (turning, travelling or sea) and finishes with a line like `sidebar coverage from real footage: mean 71%`. Above about 50% is a good result. A low figure means the camera barely moved, so there was little extra scenery to use. Expect roughly 10 seconds of processing per second of 1080p video on a modest computer. The output keeps the original sound.

**Options:**

| Want | Add this |
|---|---|
| Sharper sidebars | `--blur 0` (or `--blur 4`) |
| Sidebars as bright and colourful as the centre | `--dim 1 --sat 1` |
| 4K or smaller output | `--height 2160` / `--height 720` |
| Force a camera model | `--mode pan` / `--mode travel` (train, car, boat) / `--mode sea` (surf, beach, lake) |
| Show never-seen areas (tinted red) | `--debug` |

Example: `python3 scripts/widen.py clip.mov "clip wide.mp4" --blur 4 --height 2160`

**Replacing black or blurred side bars:** there is nothing extra to do. Run the same command on the landscape file, and Hindsight reports `landscape input with blurred sidebars; real picture at x=… w=…` (or `black sidebars`) before widening. If it says `nothing to do`, it found no side bars: the video is genuine landscape. Add `--no-detect` to skip this check.

**Try it on the examples first:** `python3 scripts/widen.py examples/city-original.mov city-test.mp4`

### Troubleshooting

- **`ffmpeg not found`**: ffmpeg isn't installed or isn't on your PATH. Reinstall it as above, then open a new terminal window.
- **`No module named cv2` (or `numpy` / `scipy`)**: the packages aren't installed in the Python you're running. On Mac or Linux, run `source .venv/bin/activate` first.
- **`externally-managed-environment` error from pip**: use the `.venv` steps above, rather than installing into the system Python.
- **Sides mostly blurry**: the camera hardly moved. Hindsight can only show what the camera actually saw, so a slow pan or gentle sway while filming gives it much more to work with.
- **"nothing to do" on a landscape video**: Hindsight found no side bars, so the footage is genuine landscape and there's nothing to replace. Bars with logos, text or graphics running across the edge of the picture can stop detection.

## Limits

- A locked-off camera (tripod, phone on a table) sees nothing beyond its frame, so there is nothing real to fill with.
- In travel mode, one sidebar is empty at the very start of the clip and the other at the very end, because there is no earlier or later footage to draw from.
- Reflections on a window move with the camera rather than the scenery, so they smear in the sidebars.
- Moving things (a bird, a passing car, a wave) only appear in a sidebar if the camera filmed them there. Hindsight never predicts where they would have gone.
- Zoom is only handled in sea mode so far. In sea mode, zoom is measured from detail along the horizon, so an empty horizon (open sea, no land) gives it little to measure.
- Nearby objects can look slightly stretched at the seams, which the blur mostly hides.

## Files

| File | Purpose |
|---|---|
| `scripts/widen.py` | Entry point. Normalises the input, picks the camera model, builds the panorama for turning shots. |
| `scripts/travel.py` | Travelling-camera model (trains, cars, boats). |
| `scripts/seascape.py` | Sea and lake model: horizon tracking with pan, tilt and zoom. |
| `scripts/pillarbox.py` | Detects black or blurred side bars in landscape uploads. |
| `SKILL.md` | Instructions Claude follows when running Hindsight as a skill. |
| `skill/hindsight.skill` | The packaged Claude Skill, ready to upload (see Option 1). |
| `examples/` | The before/after videos and images shown above. |

## Support and licence

Hindsight is free and open source under the [MIT licence](LICENSE): use it, change it and build on it, including commercially, as long as you keep the copyright notice.

If it's useful to you, you can [buy me a coffee](https://buymeacoffee.com/robhellstrom). Bug reports, ideas and your own before/after clips are welcome in [Issues](https://github.com/robhellstrom/Hindsight/issues) and [Discussions](https://github.com/robhellstrom/Hindsight/discussions). See [CONTRIBUTING.md](CONTRIBUTING.md) for how to share clips safely and send changes.
