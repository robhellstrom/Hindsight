# Contributing to Hindsight

Thanks for your interest in Hindsight. Bug reports, sample clips, ideas and code are all welcome.

## The one rule: real footage only

Hindsight fills the sides of a video only with what the camera actually filmed at some point in the clip. Please keep it that way:

- **No invented pixels.** No AI fill, in-painting or generated scenery.
- **No predicting.** Nothing that guesses where something would have been (like extending a bird's flight path). If the camera never saw it, the sides fall back to the plain blur.
- **Reconstructed areas stay visibly reconstructed.** They are softened and dimmed so viewers can tell them apart from the live picture.

Changes that break this rule won't be merged, however good they look.

## Be respectful, and nothing unlawful

Keep it friendly and on topic. Anything inappropriate will be deleted and ignored, without discussion. That includes abuse, spam, offensive or explicit material, and clips shared without permission. Repeat offenders will be blocked.

Do not post or link to anything unlawful or harmful, including any sexual or exploitative content involving minors, violent or hateful material, or footage that breaches someone's privacy or copyright. This project does not accept, keep or redistribute such material. It will be removed as soon as it's seen, the account will be blocked, and it may be reported to GitHub and, where required, to the relevant authorities.

**Sensitive footage: use a stand-in clip.** Hindsight is meant for real-world video, including eyewitness and news footage that may show accidents, violence, injuries or other distressing events. That doesn't mean such footage should be posted here. To report a problem or show a fix, film or choose an ordinary clip with the same kind of camera movement (a similar pan, zoom, travelling shot or set of side bars) and share that instead. If you're unsure whether a clip is suitable, use a stand-in.

Anything you post in Issues or Discussions is stored by GitHub under [GitHub's terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) and [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies), and you are responsible for what you post. Only clips that the maintainer chooses to add are included in this repository.

## Ways to help

### Report a problem

Open an [issue](https://github.com/robhellstrom/Hindsight/issues) and include:

- the full output Hindsight printed (the `motion check`, `horizon check` and `sidebar coverage` lines are the most useful);
- what you expected and what you got (a still or short clip of the result helps a lot);
- your system (Mac, Windows, Linux or Claude) and Python version;
- if you can, a link to the clip, or a few seconds of it.

### Share a clip

Clips that Hindsight handles badly are the most valuable, because they show where it needs work. Good ones are also welcome as examples. Post them in [Discussions](https://github.com/robhellstrom/Hindsight/discussions) with a sentence on how they were filmed (handheld, from a car, zooming, and so on).

Before you share a clip:

- **Remove the location.** Phone videos usually record where they were filmed. This strips it, along with other identifying details, without changing the picture or sound:
  ```sh
  ffmpeg -i clip.mov -map 0:v:0 -map 0:a:0? -c copy -map_metadata -1 clip-clean.mov
  ```
- **Get permission** from anyone recognisable in it, and from a parent or guardian for anyone under 18.
- **Only share footage you have the right to share.** Don't share clips taken from TV, YouTube or social media unless you own them or have permission.
- **Don't share distressing or sensitive footage.** Share a stand-in clip with similar camera movement instead (see "Be respectful, and nothing unlawful" above).

### Suggest an idea

Open a [Discussion](https://github.com/robhellstrom/Hindsight/discussions) first for anything big, such as a new camera mode or a change to how the sides look, so we can agree the approach before you write code.

## Contributing code

### Setup

```sh
git clone https://github.com/<your-username>/Hindsight.git   # your fork
cd Hindsight
python3 -m venv .venv && source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install opencv-python-headless numpy scipy
```

You also need `ffmpeg` on your PATH (see the README for each system).

### How the code is organised

| File | What it does |
|---|---|
| `scripts/widen.py` | Entry point: normalises the input, picks the camera model, and runs the turning-camera (panorama) model itself. |
| `scripts/travel.py` | Travelling camera: trains, cars, boats. |
| `scripts/seascape.py` | Sea and lake shots: horizon tracking with pan, tilt and zoom. |
| `scripts/pillarbox.py` | Detects existing black or blurred side bars in landscape video. |
| `SKILL.md`, `skill/hindsight.skill` | The Claude Skill version. |

### Before opening a pull request

1. **Run all the examples** and check that each one still picks the right mode and that coverage hasn't dropped:
   ```sh
   python3 scripts/widen.py examples/surf-original.mov  /tmp/surf.mp4    # sea/lake shot, ~66%
   python3 scripts/widen.py examples/city-original.mov  /tmp/city.mp4    # turning camera, ~71%
   python3 scripts/widen.py examples/train-original.mov /tmp/train.mp4   # travelling camera, ~93%
   python3 scripts/widen.py examples/bars-blurred-input.mp4 /tmp/bars.mp4  # blurred side bars, ~71%
   ```
2. **Look at the results**, not just the numbers: seams should line up and nothing should be warped.
3. **Update the README** if you change behaviour or add an option. If you change anything in `scripts/` or `SKILL.md`, also rebuild `skill/hindsight.skill`: zip a folder named `hindsight` that contains `SKILL.md` and `scripts/`.

### In the pull request

- Keep it focused: one fix or feature per pull request.
- Say what changed and why, and paste the before/after coverage lines for the examples.
- If it fixes a particular kind of clip, attach a short before/after so it can be judged by eye.
- Stick to Python 3.9+, OpenCV, NumPy and SciPy unless there's a strong reason for a new dependency.

## Licence

Hindsight is under the [MIT licence](LICENSE). By contributing, you agree that your contribution is released under the same licence.
