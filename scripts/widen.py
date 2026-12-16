#!/usr/bin/env python3
"""
widen.py - turn a portrait video into landscape, filling the sidebars with REAL
scenery the camera captured at other moments (video mosaicing), instead of a
stretched blur or AI-invented pixels.

Pipeline
  1. Track camera ROTATION: ORB features, matched frame-to-frame; a 3D rotation is
     fitted (RANSAC + Kabsch) assuming the phone mostly turns rather than travels.
     Focal length is auto-estimated by picking the value that best explains the matches.
  2. Build a spherical background "plate": every sampled frame is projected onto a
     sphere around the camera; a per-pixel temporal median removes moving things.
     Off-centre pixels are preferred, since the filmed subject usually sits mid-frame.
  3. Render: for each frame, every sidebar pixel is turned into a viewing ray of
     that frame's camera and looked up in the plate. Never-seen areas fall back to
     the classic stretched blur. Reconstructed areas get a blur/desaturate/dim
     'not live' look.

Landscape input: if the video is landscape, pillarbox.py checks for black or blurred
sidebars around a portrait picture; if found, the real picture is cropped out and
re-widened with this method. Genuine landscape video is left alone.

Travelling camera: clips filmed from a train, car or boat (steady one-way motion with
parallax) are detected and handed to travel.py, which shifts each row of scenery at its
own speed along the (possibly tilted) direction of travel.
Sea/lake shots (straight horizon, moving water below) go to seascape.py, which tracks pan, tilt
and zoom from the horizon only and fills the sidebars with whole, correctly scaled snapshots.
Force a model with --mode pan / travel / sea.

Usage: python3 widen.py in.mp4 out.mp4 [--height 1080] [--blur 9] [--mode auto] [--debug]
Runs on macOS, Windows and Linux (Python 3.9+, ffmpeg on PATH). iPhone/Android HDR
or rotated video is detected and converted to upright SDR automatically.
"""
import argparse, subprocess, json, sys, warnings, shutil, os, tempfile
import cv2, numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--height", type=int, default=1080, help="output height; width = 16:9")
ap.add_argument("--blur", type=float, default=9, help="blur sigma (output px) on reconstructed sidebars; 0 = sharp")
ap.add_argument("--dim", type=float, default=0.85, help="brightness of reconstructed area (1 = unchanged)")
ap.add_argument("--sat", type=float, default=0.7, help="saturation of reconstructed area (1 = unchanged)")
ap.add_argument("--focal", type=float, default=0, help="focal length in multiples of frame WIDTH (0 = auto)")
ap.add_argument("--track-width", type=int, default=360)
ap.add_argument("--plate-scale", type=float, default=0.5, help="plate resolution vs source (sidebars are blurred anyway)")
ap.add_argument("--max-plate", type=int, default=2400, help="cap on plate long side (px) to bound memory")
ap.add_argument("--plate-frames", type=int, default=90, help="max frames sampled for the median plate")
ap.add_argument("--subject-band", type=float, default=0.4,
                help="central fraction of frame width used for the plate only when nothing else saw that spot (0 = off)")
ap.add_argument("--debug", action="store_true", help="tint fallback (never-seen) areas red")
ap.add_argument("--no-detect", action="store_true", help="skip pillarbox detection for landscape input")
ap.add_argument("--mode", choices=["auto", "pan", "travel", "sea"], default="auto",
                help="pan = camera turns in place (panorama); travel = filmed from a moving vehicle; "
                     "sea = sea/lake shot tracked from the horizon (handles zoom); auto = detect")
args = ap.parse_args()
warnings.filterwarnings("ignore", "All-NaN")

# ---------- portability: ffmpeg check + automatic HDR/rotation normalisation ----------
for tool in ("ffmpeg", "ffprobe"):
    if shutil.which(tool) is None:
        sys.exit(f"'{tool}' not found. Install ffmpeg and make sure it is on your PATH:\n"
                 "  macOS:   brew install ffmpeg\n"
                 "  Windows: winget install Gyan.FFmpeg   (then open a new terminal)\n"
                 "  Linux:   sudo apt install ffmpeg   (or your distro's package manager)")
if not os.path.exists(args.inp):
    sys.exit(f"input not found: {args.inp}")
WORK = tempfile.mkdtemp(prefix="hindsight_")
import atexit; atexit.register(shutil.rmtree, WORK, True)

def _probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=codec_name,color_transfer:stream_side_data=rotation", "-of", "json", path],
                       capture_output=True, text=True)
    st = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    rot = any(abs(int(float(sd.get("rotation", 0)))) % 360 for sd in st.get("side_data_list", []))
    hdr = st.get("color_transfer") in ("arib-std-b67", "smpte2084")
    return hdr, rot, st.get("codec_name")

def _has_filter(name):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return any(line.split()[1:2] == [name] for line in r.stdout.splitlines() if len(line.split()) > 1)

_hdr, _rot, _codec = _probe(args.inp)
if _hdr or _rot or _codec not in ("h264", "mpeg4", "vp8", "vp9", "mjpeg"):
    why = ", ".join(x for x, y in (("HDR", _hdr), ("rotated", _rot), (f"{_codec} codec", _codec not in ("h264", "mpeg4", "vp8", "vp9", "mjpeg"))) if y)
    print(f"normalising input ({why}) -> upright SDR H.264")
    vf = "format=yuv420p"
    if _hdr:
        if _has_filter("zscale"):
            vf = ("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
                  "zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        else:
            print("  note: this ffmpeg build lacks zscale; HDR colours may look slightly flat")
    norm = os.path.join(WORK, "normalised.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.inp, "-map", "0:v:0", "-map", "0:a:0?",
                    "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-c:a", "aac", norm], check=True)
    args.inp = norm

_c = cv2.VideoCapture(args.inp)
_w, _h = int(_c.get(cv2.CAP_PROP_FRAME_WIDTH)), int(_c.get(cv2.CAP_PROP_FRAME_HEIGHT)); _c.release()
if _w > _h and not args.no_detect:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from pillarbox import detect
    d = detect(args.inp)
    if not d["found"]:
        sys.exit(f"landscape input: {d.get('reason')} (ratio {d.get('ratio')}, seam {d.get('seam')}) - nothing to do")
    print(f"landscape input with {d['type']} sidebars; real picture at x={d['x']} w={d['w']} (aspect {d['aspect']})")
    inner = os.path.join(WORK, "inner.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", args.inp, "-map", "0:v:0", "-map", "0:a?",
                    "-vf", f"crop={d['w']}:{_h}:{d['x']}:0", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "14", "-c:a", "copy", inner], check=True)
    args.inp = inner

r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                    "-of", "json", args.inp], capture_output=True, text=True)
num, den = json.loads(r.stdout)["streams"][0]["r_frame_rate"].split("/"); fps = float(num) / float(den)

# ---------- special camera models: travelling (train, car, boat) and sea/lake shots ----------
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def _finish(cov):
    print(f"sidebar coverage from real footage: mean {cov.mean()*100:.0f}%  min {cov.min()*100:.0f}%  max {cov.max()*100:.0f}%")
    print("wrote", args.out)
    sys.exit(0)
_kw = dict(height=args.height, blur=args.blur, dim=args.dim, sat=args.sat, debug=args.debug)
if args.mode in ("auto", "travel"):
    import travel
    det = travel.detect(args.inp) if args.mode == "auto" else {"travel": True}
    if args.mode == "auto":
        print(f"motion check: steady={det.get('consistent')} speed={det.get('speed')} parallax={det.get('parallax')} "
              f"near/far={det.get('near_far')} speed variation={det.get('speed_var')}"
              f" -> {'travelling camera' if det['travel'] else 'not travelling'}")
    if det["travel"]:
        _finish(travel.render(args.inp, args.out, fps, **_kw))
if args.mode in ("auto", "sea"):
    import seascape
    det = seascape.detect(args.inp) if args.mode == "auto" else {"sea": True}
    if args.mode == "auto":
        print(f"horizon check: straight={det.get('straight')} contrast={det.get('contrast')} "
              f"water motion={det.get('water_motion')} -> {'sea/lake shot' if det['sea'] else 'turning camera'}")
    if det["sea"]:
        _finish(seascape.render(args.inp, args.out, fps, **_kw))

# ---------- pass 1: read small copies & features ----------
cap = cv2.VideoCapture(args.inp)
small, plate_src = [], []
FW = FH = None
while True:
    ok, f = cap.read()
    if not ok: break
    if FW is None:
        FH, FW = f.shape[:2]; st = args.track_width / FW; sp = args.plate_scale
    small.append(cv2.cvtColor(cv2.resize(f, None, fx=st, fy=st, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
    plate_src.append(cv2.resize(f, None, fx=sp, fy=sp, interpolation=cv2.INTER_AREA))
cap.release()
N = len(small)
if N == 0: sys.exit("no frames")
print(f"{N} frames {FW}x{FH} @ {fps:.2f}fps")

orb = cv2.ORB_create(nfeatures=1500, fastThreshold=10)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
kps = [orb.detectAndCompute(g, None) for g in small]
th, tw = small[0].shape
cx_t, cy_t = tw / 2, th / 2

matches = {}
def get_matches(a, b):
    if (a, b) in matches: return matches[(a, b)]
    (ka, da), (kb, db) = kps[a], kps[b]
    res = None
    if da is not None and db is not None and len(ka) >= 15 and len(kb) >= 15:
        m = bf.match(da, db)
        if len(m) >= 15:
            res = (np.float32([ka[x.queryIdx].pt for x in m]), np.float32([kb[x.trainIdx].pt for x in m]))
    matches[(a, b)] = res
    return res

def rays(p, f):
    d = np.c_[(p[:, 0] - cx_t) / f, (p[:, 1] - cy_t) / f, np.ones(len(p))]
    return d / np.linalg.norm(d, axis=1, keepdims=True)

def kabsch(A, B):
    """R minimising |R A - B| (rows are vectors)."""
    U, _, Vt = np.linalg.svd(A.T @ B)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    return Vt.T @ D @ U.T

rng = np.random.default_rng(0)
def fit_rotation(a, b, f, iters=150, thr_px=2.0):
    """Rotation R with ray_b ≈ R ray_a. Returns R, inlier count, median error (px)."""
    A, B = rays(a, f), rays(b, f)
    thr = thr_px / f
    best, bestn = None, -1
    for _ in range(iters):
        s = rng.choice(len(A), 3, replace=False)
        R = kabsch(A[s], B[s])
        err = np.linalg.norm(A @ R.T - B, axis=1)
        n = (err < thr).sum()
        if n > bestn: best, bestn = err < thr, n
    R = kabsch(A[best], B[best])
    err = np.linalg.norm(A @ R.T - B, axis=1)
    inl = err < thr
    return R, int(inl.sum()), float(np.median(err[inl]) * f) if inl.any() else 1e9

# focal length: choose the value whose rotation model explains wide-baseline matches best
step = max(1, N // 25)
pairs = [(i, i + step) for i in range(0, N - step, step)]
if args.focal > 0:
    f_t = args.focal * tw
else:
    best_f, best_score = None, -1
    for mult in np.arange(0.8, 2.05, 0.1):
        f = mult * tw; score = 0
        for a, b in pairs:
            m = get_matches(a, b)
            if m is None: continue
            _, n, _ = fit_rotation(m[0], m[1], f, iters=60)
            score += n
        if score > best_score: best_f, best_score = f, score
    f_t = best_f
print(f"focal ≈ {f_t / tw:.2f} × frame width")

ref = N // 2
R_to_ref = [None] * N; R_to_ref[ref] = np.eye(3)   # maps a ray in frame i to a ray in the reference frame
lost = 0
for i in range(ref + 1, N):
    m = get_matches(i, i - 1)
    R = fit_rotation(m[0], m[1], f_t)[0] if m is not None else np.eye(3)
    if m is None: lost += 1
    R_to_ref[i] = R_to_ref[i - 1] @ R
for i in range(ref - 1, -1, -1):
    m = get_matches(i, i + 1)
    R = fit_rotation(m[0], m[1], f_t)[0] if m is not None else np.eye(3)
    if m is None: lost += 1
    R_to_ref[i] = R_to_ref[i + 1] @ R
if lost: print(f"warning: tracking lost on {lost} frame pairs")

# full-res intrinsics
f_full = f_t / st
K = np.array([[f_full, 0, FW / 2], [0, f_full, FH / 2], [0, 0, 1]])
Kinv = np.linalg.inv(K)

# ---------- spherical plate ----------
def to_sph(d):
    x, y, z = d[..., 0], d[..., 1], d[..., 2]
    return np.arctan2(x, z), np.arctan2(y, np.hypot(x, z))

# angular extent covered by all frames (sample frame borders)
bx = np.r_[np.linspace(0, FW, 20), np.full(20, FW), np.linspace(FW, 0, 20), np.zeros(20)]
by = np.r_[np.zeros(20), np.linspace(0, FH, 20), np.full(20, FH), np.linspace(FH, 0, 20)]
border = np.c_[bx, by, np.ones(80)] @ Kinv.T
lon, lat = [], []
for R in R_to_ref:
    a, b = to_sph(border @ R.T); lon.append(a); lat.append(b)
lon, lat = np.concatenate(lon), np.concatenate(lat)
lon0, lon1, lat0, lat1 = lon.min(), lon.max(), lat.min(), lat.max()
ppr = min(f_full * sp, args.max_plate / max(lon1 - lon0, lat1 - lat0))   # plate px per radian
PW, PH = int(np.ceil((lon1 - lon0) * ppr)) + 1, int(np.ceil((lat1 - lat0) * ppr)) + 1
print(f"panorama spans {np.degrees(lon1 - lon0):.0f}° × {np.degrees(lat1 - lat0):.0f}°  plate {PW}x{PH}")

# plate pixel -> ray in reference frame
uu, vv = np.meshgrid(np.arange(PW, dtype=np.float32), np.arange(PH, dtype=np.float32))
L = lon0 + uu / ppr; B = lat0 + vv / ppr
plate_rays = np.stack([np.cos(B) * np.sin(L), np.sin(B), np.cos(B) * np.cos(L)], -1).astype(np.float32)
del uu, vv, L, B

idx = np.linspace(0, N - 1, min(N, args.plate_frames)).round().astype(int)
Ksp = K.copy(); Ksp[:2] *= sp
stack = np.zeros((len(idx), PH, PW, 3), np.uint8)
valid = np.zeros((len(idx), PH, PW), bool)
edge = np.zeros((len(idx), PH, PW), bool)
sh, sw = plate_src[0].shape[:2]
band = args.subject_band / 2 * sw
for k, i in enumerate(idx):
    d = plate_rays @ (Ksp @ R_to_ref[i].T).T          # ref ray -> frame i ray -> frame i pixel (homog)
    z = d[..., 2]
    with np.errstate(all="ignore"):
        mx = (d[..., 0] / z).astype(np.float32); my = (d[..., 1] / z).astype(np.float32)
    ok = (z > 0) & (mx >= 2) & (mx < sw - 2) & (my >= 2) & (my < sh - 2)
    mx[~ok] = -10; my[~ok] = -10
    stack[k] = cv2.remap(plate_src[i], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    valid[k] = ok
    edge[k] = ok & (np.abs(mx - sw / 2) > band)
del plate_src, plate_rays

def nanmed(use):
    out = np.zeros((PH, PW, 3), np.uint8)
    for r0 in range(0, PH, 48):
        s = stack[:, r0:r0 + 48].astype(np.float32)
        s[~use[:, r0:r0 + 48]] = np.nan
        out[r0:r0 + 48] = np.nan_to_num(np.nanmedian(s, axis=0)).astype(np.uint8)
    return out
count, ecount = valid.sum(0), edge.sum(0)
plate = nanmed(valid)
if args.subject_band > 0:
    pe = nanmed(edge); plate[ecount > 0] = pe[ecount > 0]
plate_mask = (count > 0).astype(np.uint8) * 255
del stack, valid, edge
cv2.imwrite(os.path.splitext(args.out)[0] + "_plate.png", plate)

# ---------- render ----------
OH = args.height; OW = int(round(OH * 16 / 9)) // 2 * 2
s_out = OH / FH; fw_out = int(round(FW * s_out)); ox = (OW - fw_out) // 2

hsv = cv2.cvtColor(plate, cv2.COLOR_BGR2HSV)
hsv[..., 1] = (hsv[..., 1] * args.sat).astype(np.uint8)
hsv[..., 2] = np.clip(hsv[..., 2] * args.dim, 0, 255).astype(np.uint8)
plate_look = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)

def qblur(img, sigma):
    if sigma <= 0: return img
    h, w = img.shape[:2]
    q = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    q = cv2.GaussianBlur(q, (0, 0), max(sigma / 4, 0.5))
    return cv2.resize(q, (w, h), interpolation=cv2.INTER_LINEAR)

# rays for every output pixel, in the current frame's camera (fixed for all frames)
ox_, oy_ = np.meshgrid((np.arange(OW, dtype=np.float32) - ox) / s_out, np.arange(OH, dtype=np.float32) / s_out)
out_rays = np.stack([(ox_ - FW / 2) / f_full, (oy_ - FH / 2) / f_full, np.ones_like(ox_)], -1).astype(np.float32)
del ox_, oy_

ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error",
                       "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}", "-r", f"{fps}", "-i", "-",
                       "-i", args.inp, "-map", "0:v", "-map", "1:a?", "-c:a", "copy",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                       "-shortest", args.out], stdin=subprocess.PIPE)
cap = cv2.VideoCapture(args.inp)
stats = []
feather = max(3, OH // 60) | 1
for i in range(N):
    ok, f = cap.read()
    if not ok: break
    live = cv2.resize(f, (fw_out, OH), interpolation=cv2.INTER_AREA)
    fb = cv2.resize(f, (OW, int(OW * FH / FW)), interpolation=cv2.INTER_AREA)
    y = (fb.shape[0] - OH) // 2
    fb = cv2.convertScaleAbs(qblur(fb[y:y + OH], OH / 12), alpha=0.6)
    if args.debug: fb[..., 2] = cv2.add(fb[..., 2], 90)
    a_, b_ = to_sph(out_rays @ R_to_ref[i].T.astype(np.float32))
    mx = ((a_ - lon0) * ppr).astype(np.float32); my = ((b_ - lat0) * ppr).astype(np.float32)
    side = cv2.remap(plate_look, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    cov = cv2.remap(plate_mask, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    side = qblur(side, args.blur)
    cov = cv2.GaussianBlur(cov, (0, 0), feather)
    a = cv2.merge([cov] * 3)
    canvas = cv2.add(cv2.multiply(side, a, scale=1 / 255), cv2.multiply(fb, cv2.bitwise_not(a), scale=1 / 255))
    canvas[:, ox:ox + fw_out] = live
    sides = np.r_[cov[:, :ox].ravel(), cov[:, ox + fw_out:].ravel()]
    stats.append(float((sides > 127).mean()))
    ff.stdin.write(canvas.tobytes())
cap.release(); ff.stdin.close(); ff.wait()
s_ = np.array(stats)
print(f"sidebar coverage from real footage: mean {s_.mean()*100:.0f}%  min {s_.min()*100:.0f}%  max {s_.max()*100:.0f}%")
print("wrote", args.out)
