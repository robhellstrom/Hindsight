"""
seascape.py - Hindsight mode for SEA and LAKE shots (surfing, boats, swimmers, beaches).

Almost everything in such a shot moves (waves, spray), so the usual feature tracking locks
onto the water and the panorama comes out warped. Instead:
  1. Find the horizon in every frame and track the camera (pan, tilt, ZOOM and a little
     roll) only from detail along the horizon: headlands, hills, buildings, the horizon line.
  2. Fill each sidebar with as few whole snapshots of the scene as possible, each scaled to
     the current zoom, so waves stay intact rather than being stitched column by column.
  3. Areas never seen fall back to the usual dark blur.

detect(path) decides whether a clip is a sea/lake shot; render(...) does the widening.
"""
import cv2, numpy as np, subprocess
from scipy.ndimage import median_filter

WK = 540   # working width for tracking and sidebar sampling (sidebars are blurred anyway)


def _load(path, width=WK):
    cap = cv2.VideoCapture(path); fr = []
    while True:
        ok, f = cap.read()
        if not ok: break
        if f.shape[1] > width:
            f = cv2.resize(f, (width, int(round(f.shape[0] * width / f.shape[1]))), interpolation=cv2.INTER_AREA)
        fr.append(f)
    cap.release()
    return fr


def _horizons(gray, smooth=True):
    """Horizon row per frame: strongest bright-above / dark-below step, tracked continuously."""
    H = gray[0].shape[0]; hz = []; prev = None; strength = []
    for x in gray:
        m = cv2.GaussianBlur(x, (0, 0), 3).astype(np.float32).mean(1); d = m[:-4] - m[4:]
        lo, hi = (12, int(.75 * H)) if prev is None else (max(12, prev - 25), min(int(.75 * H), prev + 25))
        j = lo + int(np.argmax(d[lo:hi])); hz.append(j + 2); strength.append(d[j]); prev = j + 2
    hz = np.array(hz, float)
    return (median_filter(hz, 9, mode="nearest") if smooth else hz), np.array(strength)


def detect(path):
    """A sea/lake shot has a straight, steady horizon across the full width, with the area below
    it changing much more from frame to frame than the area above."""
    fr = _load(path, 270)[:180:2]
    if len(fr) < 15: return dict(sea=False, reason="too short")
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]; H, W = g[0].shape
    hz, st = _horizons(g, smooth=False)
    straight = []
    for x, h in zip(g, hz):
        h = int(h); pos = []
        for a in range(3):
            col = cv2.GaussianBlur(x[:, a * W // 3:(a + 1) * W // 3], (0, 0), 2).astype(np.float32).mean(1)
            lo, hi = max(h - 20, 4), min(h + 20, H - 4); d = col[lo - 2:hi - 2] - col[lo + 2:hi + 2]
            pos.append(lo + int(np.argmax(d)))
        straight.append(np.ptp(pos) <= 6)
    straight = float(np.mean(straight)); strong = float(np.median(st))
    act = []
    for a, b, h in zip(g[:-1], g[1:], hz[:-1]):
        d = cv2.absdiff(a, b).astype(np.float32); h = int(h)
        up = d[max(h - 40, 0):max(h - 4, 1)].mean() + 1; dn = d[h + 10:].mean() + 1
        act.append(dn / up)
    water = float(np.median(act))
    sea = straight >= 0.7 and strong >= 6 and water >= 1.8
    return dict(sea=sea, straight=round(straight, 2), contrast=round(strong, 1), water_motion=round(water, 1))


def _sim(s, r, tx, ty):
    c, n = s * np.cos(r), s * np.sin(r)
    return np.array([[c, -n, tx], [n, c, ty], [0, 0, 1.0]])


def track(fr, log=print, min_span=0.35, zoom=True):
    """Return G[t]: 3x3 maps frame-t pixels to reference (frame 0) pixels."""
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]; N = len(g); H, W = g[0].shape
    hz, _ = _horizons(g)
    orb = cv2.ORB_create(nfeatures=800, fastThreshold=5, edgeThreshold=8, patchSize=15)
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    def feats(i):
        m = np.zeros((H, W), np.uint8); h = int(hz[i]); m[max(h - 45, 0):h + 2] = 255
        return orb.detectAndCompute(g[i], m)
    F = [feats(i) for i in range(N)]
    def match(i, j):
        (ka, da), (kb, db) = F[i], F[j]
        if da is None or db is None or len(ka) < 10 or len(kb) < 10: return None
        m = bf.match(da, db)
        if len(m) < 10: return None
        A = np.float32([ka[x.queryIdx].pt for x in m]); B = np.float32([kb[x.trainIdx].pt for x in m])
        M, inl = cv2.estimateAffinePartial2D(A, B, method=cv2.RANSAC, ransacReprojThreshold=2.0)
        if M is None or inl.sum() < 10: return None
        inl = inl.ravel().astype(bool)
        return M, A[inl], B[inl]
    # 1) zoom and roll over K-frame gaps (bigger change than the noise), spread over the steps
    K = 5; acc = np.zeros((N - 1, 2)); cnt = np.zeros(N - 1)
    for t in range(0, N - K):
        r = match(t, t + K)
        if r is None: continue
        M, A_, _ = r; sc = np.hypot(M[0, 0], M[1, 0]); ro = np.arctan2(M[1, 0], M[0, 0])
        if abs(sc - 1) > 0.15 or abs(ro) > 0.08: continue
        # zoom is only measurable from points spread across the frame
        if len(A_) < 15 or np.ptp(A_[:, 0]) < min_span * W: continue
        acc[t:t + K, 0] += np.log(sc) / K; acc[t:t + K, 1] += ro / K; cnt[t:t + K] += 1
    if not zoom: acc[:] = 0
    ls = np.where(cnt > 0, acc[:, 0] / np.maximum(cnt, 1), 0.0); rr = np.where(cnt > 0, acc[:, 1] / np.maximum(cnt, 1), 0.0)
    # 2) pan/tilt per step, refitted with that zoom and roll fixed
    win = cv2.createHanningWindow((W, 48), cv2.CV_32F)
    steps = np.zeros((N - 1, 4)); good = np.zeros(N - 1, bool)          # log-scale, rot, tx, ty  (t -> t+1)
    for t in range(N - 1):
        sc, ro = np.exp(ls[t]), rr[t]; Rm = sc * np.array([[np.cos(ro), -np.sin(ro)], [np.sin(ro), np.cos(ro)]])
        r = match(t, t + 1)
        if r is not None:
            T = np.median(r[2] - r[1] @ Rm.T, axis=0)
            steps[t] = [ls[t], ro, T[0], T[1]]; good[t] = True; continue
        a = max(int(hz[t]) - 36, 0); b = max(int(hz[t + 1]) - 36, 0)
        (x, _), _ = cv2.phaseCorrelate(g[t][a:a + 48].astype(np.float32), g[t + 1][b:b + 48].astype(np.float32), win)
        c = np.array([W / 2, hz[t]]); T = np.array([x, hz[t + 1] - hz[t]]) + c - Rm @ c
        steps[t] = [ls[t], ro, T[0], T[1]]
    # robust smoothing of noisy steps
    for k in (2, 3):
        sm = median_filter(steps[:, k], 7, mode="nearest")
        bad = np.abs(steps[:, k] - sm) > 6; steps[bad, k] = sm[bad]
    G = [np.eye(3)]
    for t in range(N - 1):
        Wt = _sim(np.exp(steps[t, 0]), steps[t, 1], steps[t, 2], steps[t, 3])
        # Wt maps frame t -> frame t+1 about the image origin; G[t+1] = G[t] @ inv(Wt)
        G.append(G[-1] @ np.linalg.inv(Wt))
    zoom = np.exp(np.cumsum(steps[:, 0]))
    log(f"seascape tracking: {good.mean() * 100:.0f}% of steps from horizon features, "
        f"zoom range {zoom.min():.2f}x-{zoom.max():.2f}x")
    return G


def _qblur(img, s):
    if s <= 0: return img
    h, w = img.shape[:2]; q = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(q, (0, 0), max(s / 4, .5)), (w, h), interpolation=cv2.INTER_LINEAR)


def render(src, out, fps, height=1080, blur=9, dim=0.85, sat=0.7, debug=False, log=print):
    fr = _load(src); N = len(fr); H, W = fr[0].shape[:2]
    G = track(fr, log); Ginv = [np.linalg.inv(x) for x in G]
    stack = np.stack(fr)
    CH = H; CW = int(round(CH * 16 / 9)) // 2 * 2; ox = (CW - W) // 2
    cols = np.r_[np.arange(-ox, 0), np.arange(W, W + (CW - W - ox))].astype(np.float64); NC = len(cols)
    ys = np.arange(H, dtype=np.float64)
    OH = height; OW = int(round(OH * 16 / 9)) // 2 * 2
    cap = cv2.VideoCapture(src); FW, FH = int(cap.get(3)), int(cap.get(4))
    fw = int(round(FW * OH / FH)) // 2 * 2; oxo = (OW - fw) // 2
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{OW}x{OH}", "-r", f"{fps}", "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a?",
                           "-c:a", "copy", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-shortest", out], stdin=subprocess.PIPE)
    m = 4; stats = []; feather = max(3, OH // 45)
    top = np.stack([cols, np.full(NC, H * 0.15), np.ones(NC)]); bot = np.stack([cols, np.full(NC, H * 0.85), np.ones(NC)])
    S = np.arange(N)
    for t in range(N):
        ok_, f = cap.read()
        if not ok_: break
        # where each sidebar column (its middle 70%) lands in every frame s
        P = np.stack([Ginv[s] @ G[t] for s in range(N)])               # (N,3,3) frame t -> frame s
        pt, pb = P @ top, P @ bot                                       # (N,3,NC)
        inside = ((pt[:, 0] >= m) & (pt[:, 0] <= W - 1 - m) & (pb[:, 0] >= m) & (pb[:, 0] <= W - 1 - m) &
                  (pt[:, 1] >= 0) & (pb[:, 1] <= H - 1))
        loose = (pt[:, 0] + pb[:, 0]) / 2; loose = (loose >= m) & (loose <= W - 1 - m)
        s_col = np.full(NC, -1)
        for order in (np.arange(ox - 1, -1, -1), np.arange(ox, NC)):   # outward from the live frame
            cur = -1
            for c in order:
                if cur >= 0 and inside[cur, c]: s_col[c] = cur; continue
                cand = np.flatnonzero(inside[:, c])
                if len(cand) == 0: cand = np.flatnonzero(loose[:, c])
                if len(cand) == 0: cur = -1; continue
                cur = cand[np.argmin(np.abs(cand - t))]; s_col[c] = cur
        okc = s_col >= 0; sc = np.maximum(s_col, 0)
        A = P[sc]                                                       # (NC,3,3)
        X = A[:, 0, 0][None] * cols[None] + A[:, 0, 1][None] * ys[:, None] + A[:, 0, 2][None]
        Y = A[:, 1, 0][None] * cols[None] + A[:, 1, 1][None] * ys[:, None] + A[:, 1, 2][None]
        okp = okc[None] & (X >= 0) & (X <= W - 1) & (Y >= 0) & (Y <= H - 1)
        samp = stack[sc[None].repeat(H, 0), np.clip(np.round(Y), 0, H - 1).astype(int), np.clip(np.round(X), 0, W - 1).astype(int)]
        side = np.zeros((H, CW, 3), np.uint8); cov = np.zeros((H, CW), np.uint8)
        side[:, :ox] = samp[:, :ox]; side[:, ox + W:] = samp[:, ox:]
        cov[:, :ox] = okp[:, :ox] * 255; cov[:, ox + W:] = okp[:, ox:] * 255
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
        canvas[:, oxo:oxo + fw] = cv2.resize(f, (fw, OH), interpolation=cv2.INTER_AREA if FH > OH else cv2.INTER_LANCZOS4)
        stats.append(okp.mean())
        ff.stdin.write(canvas.tobytes())
    ff.stdin.close(); ff.wait()
    return np.array(stats)
