"""Do do rung (dich chuyen giat giua cac khung) va kiem tra vien den: truoc vs sau so che."""
import sys, os, numpy as np, cv2
import clip_fx as CF

def jitter(path):
    info = CF.probe(path)
    w, h = (270, 480) if info["h"] > info["w"] else (480, 270)
    fr = CF.read_frames(path, 0, 1e5, w, h)
    d = []
    for a, b in zip(fr, fr[1:]):
        ga = np.float32(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)); gb = np.float32(cv2.cvtColor(b, cv2.COLOR_RGB2GRAY))
        (dx, dy), _ = cv2.phaseCorrelate(ga, gb)
        d.append((dx, dy))
    d = np.array(d) * (1080 / min(w, h))
    pos = np.cumsum(d, 0)
    k = np.ones(15) / 15
    sm = np.stack([np.convolve(pos[:, i], k, "same") for i in range(2)], 1)
    hf = (pos - sm)[8:-8]
    edge = 0
    for f in fr:
        edge += min(f[:4].mean(), f[-4:].mean(), f[:, :4].mean(), f[:, -4:].mean()) < 14
    return float(np.sqrt((hf ** 2).sum(1)).mean()), edge, len(fr)

for a, b in zip(sys.argv[1::2], sys.argv[2::2]):
    j0, e0, n = jitter(a); j1, e1, _ = jitter(b)
    print(f"{os.path.basename(a):34s} rung {j0:5.1f}px -> {j1:4.1f}px   khung vien den {e0}/{n} -> {e1}/{n}")
