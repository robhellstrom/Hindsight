#!/usr/bin/env python3
"""
pillarbox.py - detect a portrait video sitting inside a landscape frame with
black or blurred sidebars ("pillarboxing"), and report where the real video is.

Signals, measured per column over ~24 frames sampled across the clip:
  * detail   - gradient energy; real footage is sharp, blurred/black bars are not
  * seam     - a vertical edge that stays put in every frame (the bar boundary)
  * darkness - for black bars
A symmetric (± small offset) left/right margin is searched that maximises
seam strength while keeping the outside much less detailed than the inside.

CLI: python3 pillarbox.py video.mp4   -> prints JSON {"found":..,"type":..,"x":..,"w":..}
"""
import json, sys
import cv2, numpy as np

def refine(path, xl, xr, n, frames=8, win=8):
    """Exact seam columns at full resolution: the static edge (median over frames) nearest each estimate.
    Returns (first inner column, first column after inner)."""
    cap = cv2.VideoCapture(path); diffs = []
    for t in np.linspace(0, n - 1, frames).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t)); ok, f = cap.read()
        if ok:
            g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
            diffs.append(np.abs(np.diff(g, axis=1)).mean(0))
    cap.release()
    D = np.median(diffs, 0)                                 # D[i] = edge between column i and i+1
    a = int(round(xl)); b = int(round(xr))
    il = a - win + int(np.argmax(D[a - win:a + win]))
    ir = b - win + int(np.argmax(D[b - win:b + win]))
    return il + 1, ir + 1

def detect(path, samples=24, aw=640):
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    res = {"found": False, "W": W, "H": H}
    if W <= H:
        res["reason"] = "not landscape"; return res
    s = aw / W
    energy, seams, bright = [], [], []
    for t in np.linspace(0, n - 1, min(samples, n)).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t))
        ok, f = cap.read()
        if not ok: continue
        g = cv2.cvtColor(cv2.resize(f, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        gx = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)); gy = np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
        # interior detail per column, ignoring the column's own boundary edge (use gy + 2nd-order x)
        lap = np.abs(cv2.Laplacian(g, cv2.CV_32F, ksize=3))
        energy.append((gy + lap).mean(0))
        seams.append(np.abs(np.diff(g, axis=1)).mean(0))     # |I(x+1)-I(x)| averaged down the column
        bright.append(g.mean(0))
    cap.release()
    if not energy:
        res["reason"] = "unreadable"; return res
    E = np.mean(energy, 0); B = np.mean(bright, 0)
    V = np.median(seams, 0)                                 # static edges survive the median
    w = len(E)
    Vn = V / (np.median(V) + 1e-3)
    best = None
    for m in range(int(0.05 * w), int(0.42 * w)):           # left margin
        for off in range(-int(0.02 * w), int(0.02 * w) + 1):
            L, R = m, w - m + off                            # inner = [L, R)
            if R - L < 0.15 * w or R >= w - 2 or L < 2: continue
            Ei = E[L + 3:R - 3].mean()
            Eo = np.r_[E[:L - 2], E[R + 2:]].mean()
            ratio = Eo / (Ei + 1e-3)
            seam = min(Vn[L - 2:L + 2].max(), Vn[R - 2:R + 2].max())   # both seams must exist
            score = seam * (1 - min(ratio, 1))
            if best is None or score > best[0]: best = (score, L, R, ratio, seam)
    score, L, R, ratio, seam = best
    outside_b = np.r_[B[:L - 2], B[R + 2:]]
    res.update(ratio=round(float(ratio), 3), seam=round(float(seam), 2))
    if ratio < 0.5 and seam > 2.5:
        kind = "black" if outside_b.mean() < 20 and outside_b.std() < 8 else "blurred"
        xl, xr = refine(path, L / s, R / s, n)
        inset = 2                                           # step inside soft seam
        x = xl + inset; x2 = xr - inset
        x += x % 2; wi = (x2 - x) // 2 * 2
        res.update(found=True, type=kind, x=x, w=wi, aspect=round(wi / H, 3))
    else:
        res["reason"] = "no sidebars detected (looks like genuine landscape)"
    return res

if __name__ == "__main__":
    print(json.dumps(detect(sys.argv[1]), indent=1))
