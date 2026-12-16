"""
travel.py - Hindsight mode for a TRAVELLING camera (filmed from a train, car, boat...).

The rotation/panorama model in widen.py assumes the phone stays in one place and turns.
From a moving vehicle the camera itself travels: near things (ballast, kerb) stream past
much faster than far things (trees, hills) - parallax - and no single panorama exists.

Here instead:
  1. Measure the direction of travel across the frame (it is often tilted a few degrees
     because the phone is rolled) and the scenery speed for every row along that
     direction (near rows move faster than far rows). Small vertical shake is tracked too.
  2. Each sidebar pixel is taken from the nearest moment in the clip when that piece of
     scenery was inside the frame: scenery ahead of the frame comes from later frames,
     scenery already passed comes from earlier frames.
  3. Areas never seen (one side at the very start or end of the clip) fall back to the
     usual dark blur.

detect(path) decides whether a clip is a travelling shot; render(...) does the widening.
"""
import cv2, numpy as np, subprocess
from scipy.ndimage import median_filter

MW, MH = 270, 480          # measurement size for portrait 9:16 frames (scaled to aspect)


def _read_small(path, width=MW, step=1, limit=None):
    cap = cv2.VideoCapture(path); out = []; i = 0
    while True:
        ok, f = cap.read()
        if not ok or (limit and len(out) >= limit): break
        if i % step == 0:
            h = int(round(f.shape[0] * width / f.shape[1])) // 2 * 2
            out.append(cv2.cvtColor(cv2.resize(f, (width, h), interpolation=cv2.INTER_AREA),
                                    cv2.COLOR_BGR2GRAY).astype(np.float32))
        i += 1
    cap.release()
    return out


def _band_flow(frames, bands=24, min_resp=0.15):
    h, w = frames[0].shape; bh = h // bands
    win = cv2.createHanningWindow((w, bh), cv2.CV_32F)
    dx = np.full((len(frames) - 1, bands), np.nan); dy = np.full_like(dx, np.nan)
    for t in range(len(frames) - 1):
        for b in range(bands):
            (x, y), r = cv2.phaseCorrelate(frames[t][b * bh:(b + 1) * bh], frames[t + 1][b * bh:(b + 1) * bh], win)
            if r > min_resp: dx[t, b], dy[t, b] = x, y
    return dx, dy


def detect(path):
    """Return dict(travel=bool, ...). A travelling shot has scenery sliding steadily one way,
    with the near ground (bottom of frame) moving clearly faster than the distant scenery
    (top of frame). A turning camera (a pan) has neither: speed rises and falls as the head
    or phone turns, and near and far move together."""
    fr = _read_small(path, step=1, limit=150)
    if len(fr) < 20: return dict(travel=False, reason="too short")
    dx, _ = _band_flow(fr)
    med_t = np.nanmedian(dx, 1)                               # per-frame overall motion
    sign = np.sign(np.nanmedian(med_t))
    consistent = float(np.nanmean(np.sign(med_t) == sign))
    speed = float(np.nanmedian(np.abs(med_t)))                # px/frame at 270 px width
    sp = np.abs(med_t); steadiness = float(np.nanstd(sp) / max(np.nanmean(sp), 1e-6))   # 0 = constant speed
    bm = np.abs(np.nanmedian(dx, 0)); B = len(bm)
    near_far = float(np.nanmedian(bm[2 * B // 3:]) / max(np.nanmedian(bm[:B // 3]), 0.05))
    bmv = bm[~np.isnan(bm)]
    parallax = float(np.percentile(bmv, 85) / max(np.percentile(bmv, 15), 0.3)) if len(bmv) > 4 else 1.0
    travel = (consistent >= 0.85 and speed >= 1.5 and parallax >= 1.6
              and near_far >= 1.6 and steadiness <= 0.6)
    return dict(travel=travel, consistent=round(consistent, 2), speed=round(speed, 1),
                parallax=round(parallax, 1), near_far=round(near_far, 1), speed_var=round(steadiness, 2),
                direction="left-to-right" if sign > 0 else "right-to-left")


def _qblur(img, s):
    if s <= 0: return img
    h, w = img.shape[:2]; q = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(q, (0, 0), max(s / 4, .5)), (w, h), interpolation=cv2.INTER_LINEAR)


def render(src, out, fps, height=1080, blur=9, dim=0.85, sat=0.7, debug=False, log=print):
    OH = height; OW = int(round(OH * 16 / 9)) // 2 * 2
    cap = cv2.VideoCapture(src); FW, FH = int(cap.get(3)), int(cap.get(4))
    fw = int(round(FW * OH / FH)) // 2 * 2; ox = (OW - fw) // 2
    H2, W2, ox2 = OH // 2, fw // 2, ox // 2                  # sidebars are built at half size
    fr = []
    while True:
        ok, f = cap.read()
        if not ok: break
        fr.append(cv2.resize(f, (W2, H2), interpolation=cv2.INTER_AREA))
    cap.release(); N = len(fr)
    # work so that scenery always moves left-to-right; mirror back at the end
    g0 = [cv2.cvtColor(cv2.resize(f, (MW, int(MW * H2 / W2) // 2 * 2)), cv2.COLOR_BGR2GRAY).astype(np.float32) for f in fr]
    dx0, dy0 = _band_flow(g0)
    flip = np.nanmedian(dx0) < 0
    if flip:
        fr = [cv2.flip(f, 1) for f in fr]; dx0 = -dx0
    fr = np.stack(fr)
    # tilt of the travel direction: per frame dy = a*dx + c across bands
    A = []
    for t in range(len(dx0)):
        ok = ~np.isnan(dx0[t]) & ~np.isnan(dy0[t]) & (dx0[t] > 1)
        if ok.sum() > 4: A.append(np.polyfit(dx0[t][ok], dy0[t][ok], 1)[0])
    th = float(np.arctan(np.median(A))) if A else 0.0
    log(f"travelling shot: scenery moves {'right-to-left' if flip else 'left-to-right'}, "
        f"tilted {np.degrees(th):.1f}°")
    cs, sn = np.cos(th), np.sin(th)
    cx, cy = (W2 - 1) / 2, (H2 - 1) / 2
    Minv = np.float32([[cs, -sn, cx - cs * cx + sn * cy], [sn, cs, cy - sn * cx - cs * cy]])
    # per-row speed along the travel direction, measured in de-tilted frames
    B = 27; bh = H2 // B; MWc = W2 - 40
    win = cv2.createHanningWindow((MWc, bh), cv2.CV_32F)
    g = [cv2.cvtColor(cv2.warpAffine(f, Minv, (W2, H2), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR),
                      cv2.COLOR_BGR2GRAY).astype(np.float32)[:, 20:20 + MWc] for f in fr]
    dx = np.full((N - 1, B), np.nan); dyv = np.zeros(N - 1)
    for t in range(N - 1):
        dys = []
        for b in range(B):
            (x, y), r = cv2.phaseCorrelate(g[t][b * bh:(b + 1) * bh], g[t + 1][b * bh:(b + 1) * bh], win)
            if r > 0.15 and x > 0.3: dx[t, b] = x
            if r > 0.3: dys.append(y)
        dyv[t] = np.median(dys) if dys else 0
    del g
    dxs = np.empty_like(dx)
    for t in range(N - 1):
        row = dx[t]; ok = ~np.isnan(row)
        row = np.interp(np.arange(B), np.flatnonzero(ok), row[ok]) if ok.any() else np.full(B, 0.3)
        dxs[t] = median_filter(row, 3, mode="nearest")
    dxs = np.clip(median_filter(dxs, (7, 1), mode="nearest"), 0.3, None)
    dyv = median_filter(dyv, 5, mode="nearest")
    # geometry of the sidebar pixels in de-tilted coords (u along travel, w across)
    xs_all = np.r_[np.arange(-ox2, 0), np.arange(W2, W2 + ox2)].astype(np.float64)
    P_x, P_y = np.meshgrid(xs_all, np.arange(H2, dtype=np.float64))
    U = cs * (P_x - cx) + sn * (P_y - cy) + cx; Wr = -sn * (P_x - cx) + cs * (P_y - cy) + cy
    w0 = int(np.floor(Wr.min())) - 2; w1 = int(np.ceil(Wr.max())) + 2; NR = w1 - w0
    rows = np.arange(w0, w1); centres = (np.arange(B) + 0.5) * bh
    v = np.array([np.interp(rows, centres, dxs[t]) for t in range(N - 1)])
    C = np.vstack([np.zeros((1, NR)), np.cumsum(v, 0)])      # cumulative scenery shift per row
    Y = np.r_[0, np.cumsum(dyv)]
    uu = np.arange(-W2 - 50, 2 * W2 + 50, 0.5)
    umin = np.full(NR, np.nan); umax = np.full(NR, np.nan)
    for i, w in enumerate(rows):                              # frame extent along each tilted row
        px = cs * (uu - cx) - sn * (w - cy) + cx; py = sn * (uu - cx) + cs * (w - cy) + cy
        ok = (px >= 0) & (px <= W2 - 1) & (py >= 0) & (py <= H2 - 1)
        if ok.any(): umin[i], umax[i] = uu[ok].min(), uu[ok].max()
    BIG = C.max() + 1e5
    Cf = (C + np.arange(NR)[None] * BIG).T.ravel()
    ri = np.clip(np.round(Wr).astype(int) - w0, 0, NR - 1)
    left = P_x < 0; m = 6
    lo = umin[ri] + m; hi = umax[ri] - m; valid_row = ~np.isnan(lo)

    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{OW}x{OH}", "-r", f"{fps}", "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?",
                           "-c:a", "copy", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-shortest", out], stdin=subprocess.PIPE)
    cap = cv2.VideoCapture(src); stats = []
    feather = max(3, OH // 45)
    for t in range(N):
        ok_, f = cap.read()
        if not ok_: break
        Ct = C[t, ri]
        tgt = np.where(left, Ct + np.nan_to_num(lo) - U, Ct + np.nan_to_num(hi) - U)
        key = (tgt + ri * BIG).ravel()
        s = np.where(left.ravel(), np.searchsorted(Cf, key, "left"),
                     np.searchsorted(Cf, key, "right") - 1).reshape(U.shape) - ri * N
        okm = valid_row & (s >= 0) & (s < N)
        s = np.clip(s, 0, N - 1)
        us = U + C[s, ri] - Ct; ws = Wr + Y[s] - Y[t]
        px = cs * (us - cx) - sn * (ws - cy) + cx; py = sn * (us - cx) + cs * (ws - cy) + cy
        okm &= (py >= 0) & (py <= H2 - 1) & (px >= 0) & (px <= W2 - 1)
        samp = fr[s, np.clip(np.round(py).astype(int), 0, H2 - 1), np.clip(np.round(px).astype(int), 0, W2 - 1)]
        side = np.zeros((H2, 2 * ox2 + W2, 3), np.uint8); cov = np.zeros((H2, 2 * ox2 + W2), np.uint8)
        side[:, :ox2] = samp[:, :ox2]; side[:, ox2 + W2:] = samp[:, ox2:]
        cov[:, :ox2] = okm[:, :ox2] * 255; cov[:, ox2 + W2:] = okm[:, ox2:] * 255
        if flip: side = cv2.flip(side, 1); cov = cv2.flip(cov, 1)
        side = cv2.resize(side, (OW, OH), interpolation=cv2.INTER_LINEAR)
        cov = cv2.GaussianBlur(cv2.resize(cov, (OW, OH), interpolation=cv2.INTER_NEAREST), (0, 0), feather)
        hsv = cv2.cvtColor(side, cv2.COLOR_BGR2HSV)
        hsv[..., 1] = cv2.convertScaleAbs(hsv[..., 1], alpha=sat); hsv[..., 2] = cv2.convertScaleAbs(hsv[..., 2], alpha=dim)
        side = _qblur(cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR), blur)
        fb = cv2.resize(f, (OW, int(OW * FH / FW)), interpolation=cv2.INTER_AREA); y0 = (fb.shape[0] - OH) // 2
        fb = cv2.convertScaleAbs(_qblur(fb[y0:y0 + OH], OH / 12), alpha=0.6)
        if debug: fb[..., 2] = cv2.add(fb[..., 2], 90)
        a = cv2.merge([cov] * 3)
        canvas = cv2.add(cv2.multiply(side, a, scale=1 / 255), cv2.multiply(fb, cv2.bitwise_not(a), scale=1 / 255))
        canvas[:, ox:ox + fw] = cv2.resize(f, (fw, OH), interpolation=cv2.INTER_AREA)
        stats.append(okm.mean())
        ff.stdin.write(canvas.tobytes())
    ff.stdin.close(); ff.wait()
    return np.array(stats)
