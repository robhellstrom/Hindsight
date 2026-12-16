---
name: hindsight
description: Widen portrait video to 16:9 by filling the sides with real scenery from elsewhere in the clip, not blur or AI. Use when asked to widen a video, make it landscape or fill the sides.
---

# Hindsight: widen portrait video with real scenery

Hindsight turns a portrait video into landscape 16:9. The live picture stays untouched in the centre. The sidebars are rebuilt from scenery the camera saw at other moments in the clip (phones sway and pan) and are gently blurred and dimmed so viewers can tell they're reconstructed. Nothing is invented: areas the camera never saw fall back to the conventional blur.

Clips filmed from a moving train, car or boat are detected automatically and use a travelling-camera mode: scenery ahead of the frame comes from later moments, scenery already passed from earlier ones, with near rows (track, road) shifted faster than far rows (trees, hills) and the phone's tilt followed. Only one side is missing at the very start and end of the clip.

Sea and lake shots (surfing, boats, beaches), where almost everything moves, are detected too and use a sea mode that tracks pan, tilt and zoom from the horizon and fills each sidebar with whole snapshots of the sea.

Landscape videos that are really portrait video with black or blurred bars are detected automatically: the real picture is cropped out and the bars replaced. Genuine landscape video is left alone.

## Steps

1. **Find the video.** Use the file the person uploaded (.mov, .mp4, etc.). If none is attached, ask them to attach one. Phone videos straight from the camera are fine: HDR, rotated and HEVC files are converted automatically.

2. **Check dependencies.** The scripts need Python 3 with OpenCV and numpy, plus `ffmpeg` and `ffprobe`:
   ```sh
   python3 -c "import cv2, numpy, scipy" && which ffmpeg ffprobe
   ```
   If OpenCV, numpy or SciPy is missing, install it: `pip install opencv-python-headless numpy scipy` (add `--break-system-packages` if pip asks). If ffmpeg is missing, try the system package manager. If either can't be installed, explain that this environment can't run Hindsight and stop; don't fake a result.

3. **Keep clips short.** Processing takes about 10 seconds per second of 1080p video on a small machine. For clips longer than ~30 seconds, say so and offer to process the first 30 seconds:
   ```sh
   ffmpeg -y -loglevel error -i INPUT -t 30 -c copy trimmed.mov
   ```

4. **Run it.** The scripts are in this skill's `scripts/` folder; `widen.py` imports `pillarbox.py` from beside itself.
   ```sh
   python3 <skill-dir>/scripts/widen.py INPUT "<name> widened.mp4"
   ```
   Map the person's wishes to options:
   | They want | Option |
   |---|---|
   | sharper sides | `--blur 0` (or `--blur 4` for slight softening) |
   | sides as bright or colourful as the centre | `--dim 1 --sat 1` |
   | 4K / smaller output | `--height 2160` / `--height 720` |
   | to see what was never seen | `--debug` (tints fallback areas red) |
   | override the automatic choice of camera model | `--mode pan`, `--mode travel` or `--mode sea` |

5. **Read the result.** The script first prints `motion check: ...` and `horizon check: ...` lines showing whether it chose a travelling camera, a sea/lake shot or a turning camera; mention which mode was used. It then prints `sidebar coverage from real footage: mean X% min Y% max Z%`.
   - Above ~50%: good result.
   - Low (under ~25%): the camera barely moved, so there was little extra scenery to use. Most of the sidebars will be the normal blur. Say so plainly; panning or swaying gently while filming helps next time.
   - If the script says "no sidebars detected (looks like genuine landscape)", the video is already true landscape: tell the person and don't produce an output.

6. **Deliver.** Send the output video as a file. Optionally also send one still comparing before and after:
   ```sh
   ffmpeg -y -loglevel error -ss 2 -i "<name> widened.mp4" -frames:v 1 still.jpg
   ```
   In one or two sentences, give the coverage figure and anything notable (for example, nearby objects can look slightly smeared at the seams). The `*_plate.png` file written next to the output is the stitched background panorama, worth sharing if the person is curious.

## Notes

- Travelling shots (train, car, boat windows) work well when the vehicle moves steadily. Reflections on the window move with the camera, not the scenery, so they smear in the sidebars.
- Works best with handheld clips with natural sway or a pan and a mostly static background: events, concerts, travel, street scenes. A locked-off camera gives nothing extra.
- Moving things (passers-by, the subject) are removed from the sidebars automatically. Hindsight only uses what the camera already filmed, so something that leaves the frame (a bird, a car) won't continue into the sidebar.
- Audio is kept.
- Source and documentation: https://github.com/robhellstrom/hindsight
