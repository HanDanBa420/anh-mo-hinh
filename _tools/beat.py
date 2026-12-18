"""Do beat tu bat ky file nhac nao (mp3, m4a, wav, hoac am thanh cua video).
    load(path)                       -> (mono 22050Hz, stereo 44100Hz)
    analyze(path)                    -> dict: bpm, beats (giay), onset, strength cua tung beat
    best_window(info, dai)           -> giay bat dau doan soi dong nhat (dip nhac / drop)
    make_cuts(info, start, dai, ...) -> danh sach diem cat (giay, tinh tu start) theo nhip
Thuat toan: spectral flux -> tempo bang tu tuong quan -> do beat bang quy hoach dong (Ellis 2007).
"""
import subprocess
import numpy as np
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
SR = 22050
HOP = 512


def decode(path, sr, ch):
    raw = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-i", path, "-vn", "-f", "f32le",
                          "-ac", str(ch), "-ar", str(sr), "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    return a.reshape(-1, ch) if ch > 1 else a


def onset_envelope(y):
    n = 2048
    win = np.hanning(n).astype(np.float32)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, (n // 2, n // 2)), n)[::HOP]
    S = np.abs(np.fft.rfft(frames * win, axis=1))
    # gom thanh ~40 dai tan dang log de giong cam nhan tai nguoi
    freqs = np.fft.rfftfreq(n, 1 / SR)
    edges = np.geomspace(40, 11000, 41)
    bands = np.stack([S[:, (freqs >= a) & (freqs < b)].sum(1) for a, b in zip(edges[:-1], edges[1:])], 1)
    L = np.log1p(bands * 10)
    flux = np.maximum(np.diff(L, axis=0, prepend=L[:1]), 0).sum(1)
    flux -= np.convolve(flux, np.ones(16) / 16, "same")      # bo nen cham
    flux = np.maximum(flux, 0)
    flux /= flux.std() + 1e-9
    low = np.maximum(np.diff(L[:, :8], axis=0, prepend=L[:1, :8]), 0).sum(1)   # kick / bass
    low /= low.std() + 1e-9
    rms = np.sqrt((frames ** 2).mean(1))
    return flux, low, rms


def tempo(env, fps, lo=70, hi=180):
    env = env - env.mean()
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lags = np.arange(len(ac))
    bpm = 60 * fps / np.maximum(lags, 1)
    w = np.exp(-0.5 * (np.log2(bpm / 120) / 0.9) ** 2)      # uu tien quanh 120 BPM
    ok = (bpm >= lo) & (bpm <= hi)
    score = np.where(ok, ac * w, -np.inf)
    lag = int(np.argmax(score))
    # tinh chinh bang noi suy parabol
    if 1 <= lag < len(ac) - 1:
        a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]
        lag = lag + 0.5 * (a - c) / (a - 2 * b + c + 1e-9)
    return 60 * fps / lag, lag


def track(env, period, tight=100):
    n = len(env)
    score = env.astype(np.float64).copy()
    back = -np.ones(n, int)
    p = period
    for t in range(n):
        lo, hi = int(t - 2 * p), int(t - p / 2)
        if hi <= 0:
            continue
        lo = max(lo, 0)
        prev = np.arange(lo, hi)
        pen = -tight * np.log((t - prev) / p) ** 2
        cand = score[prev] + pen
        j = int(np.argmax(cand))
        if cand[j] > 0:
            score[t] += cand[j]
            back[t] = prev[j]
    # diem ket: beat manh nhat trong chu ky cuoi
    t = int(np.argmax(score[-int(2 * p):])) + n - int(2 * p)
    beats = []
    while t >= 0:
        beats.append(t)
        t = back[t]
    return np.array(beats[::-1])


def analyze(path):
    y = decode(path, SR, 1)
    flux, low, rms = onset_envelope(y)
    fps = SR / HOP
    env = flux + 0.6 * low
    bpm, lag = tempo(env, fps)
    bt = track(env, lag)
    # chinh tung beat ve dinh onset gan nhat (+-70ms) de khong bi troi nhip
    r = int(round(0.07 * fps))
    bt = np.array([max(range(max(b - r, 0), min(b + r + 1, len(env))), key=lambda k: env[k]) for b in bt])
    times = bt / fps
    strength = env[bt]
    # phach manh (dau o nhip 4): chon pha co tong do manh lon nhat
    ph = int(np.argmax([strength[k::4].sum() for k in range(4)]))
    down = np.zeros(len(bt), bool)
    down[ph::4] = True
    return {"path": path, "bpm": float(bpm), "beats": times, "strength": strength, "downbeat": down,
            "env": env, "rms": rms, "fps": fps, "dur": len(y) / SR}


def best_window(info, dai):
    """Doan dai `dai` giay co nang luong + mat do beat cao nhat (thuong la diep khuc / drop)."""
    fps = info["fps"]
    rms = info["rms"]
    n = int(dai * fps)
    if len(rms) <= n:
        return 0.0
    loud = np.convolve(rms, np.ones(n), "valid") / n
    punch = np.convolve(info["env"], np.ones(n), "valid") / n
    sc = loud / (loud.max() + 1e-9) + 0.5 * punch / (punch.max() + 1e-9)
    s = int(np.argmax(sc)) / fps
    # bat dau dung 1 phach manh, lui lai 1 o nhip de vao truoc drop
    b, d = info["beats"], info["downbeat"]
    db = b[d]
    if len(db):
        s = float(db[np.argmin(np.abs(db - s))])
    return max(0.0, min(s, info["dur"] - dai))


def _tinh_chinh(env, fps, T, a0, t_lo, t_hi, vong=3):
    """Luoi do o buoc tho chi khop trong sai so +-2 khung (~46 ms) -> bai dai co the troi dan 50 ms.
    Tinh chinh: moi diem luoi lay dinh onset manh nhat trong +-22% chu ky, hoi quy tuyen tinh co trong so
    (thoi diem = a0 + T*k) de co chu ky + pha chinh xac. Bai nao khong du dinh ro thi giu nguyen."""
    i0, i1 = int(t_lo * fps), min(int(t_hi * fps), len(env) - 2)
    w = env[i0:i1]
    if len(w) < 10:
        return T, a0
    nguong = np.percentile(w, 75)
    pk = np.array([i for i in range(max(i0, 1), i1) if env[i] >= env[i - 1] and env[i] > env[i + 1] and env[i] > nguong])
    if len(pk) < 8:
        return T, a0
    tp = pk / fps
    for _ in range(vong):
        ks = np.arange(int(np.ceil((t_lo - a0) / T)), int((t_hi - a0) / T) + 1)
        K, X, W = [], [], []
        for k in ks:
            g = a0 + T * k
            m = np.abs(tp - g) <= 0.22 * T
            if m.any():
                j = np.where(m)[0][np.argmax(env[pk[m]])]
                K.append(k); X.append(tp[j]); W.append(env[pk[j]])
        if len(K) < 8:
            break
        K, X, W = np.array(K, float), np.array(X), np.array(W)
        A = np.stack([np.ones_like(K), K], 1) * np.sqrt(W)[:, None]
        (a_new, T_new), *_ = np.linalg.lstsq(A, X * np.sqrt(W), rcond=None)
        if not (0.97 * T < T_new < 1.03 * T):
            break
        a0, T = float(a_new), float(T_new)
    return T, a0


def grid(info, start, dai):
    """Luoi nhip deu (nhac TikTok gan nhu khong doi tempo): khop thang cac beat do duoc,
    bo beat lech > 60ms, tra ve (thoi diem beat tinh tu start, co phach manh, chu ky)."""
    # tim chu ky T va pha a0 lam luoi beat khop onset nhieu nhat (quet tinh quanh tempo do duoc)
    env, fps = info["env"], info["fps"]
    b = info["beats"]
    sel = b[(b > start - 3) & (b < start + dai + 3)]
    if len(sel) < 8:
        return None
    T0 = float(np.median(np.diff(sel)))
    e = np.maximum.reduce([np.roll(env, k) for k in (-2, -1, 0, 1, 2)])     # noi rong dinh +-2 khung
    t_lo, t_hi = max(start - 1, 0), min(start + dai + 1, len(env) / fps - 0.1)
    best = (-1, T0, 0.0)
    for T in np.concatenate([np.linspace(T0 * 0.94, T0 * 1.06, 241), np.linspace(T0 * 1.94, T0 * 2.06, 0)]):
        for a in np.arange(0, T, 0.004):
            ts = np.arange(t_lo + a, t_hi, T)
            sc = e[(ts * fps).astype(int)].mean()
            if sc > best[0]:
                best = (sc, T, t_lo + a)
    _, T, a0 = best
    T, a0 = _tinh_chinh(env, fps, T, a0, t_lo, t_hi)
    n0 = int(np.ceil((start - a0) / T))
    g = a0 + T * np.arange(n0, n0 + int(dai / T) + 2)
    g = g[(g > start + 0.05) & (g < start + dai - 0.25)] - start
    # phach manh: pha (mod 4) co tong do manh lon nhat (do manh lay quanh +-40ms)
    r = int(0.04 * fps)
    st = np.array([env[max(0, int((x + start) * fps) - r):int((x + start) * fps) + r + 1].max() for x in g])
    ph = int(np.argmax([st[k::4].sum() for k in range(4)]))
    down = np.zeros(len(g), bool)
    down[ph::4] = True
    return g, down, T, st


# mau cat trong 1 o nhip (4 phach): vi tri phach co diem cat
_MAU = {"4": [0, 1, 2, 3], "3": [0, 2, 3], "2": [0, 2], "1": [0], "T": [0, 2, 3]}   # T = tho: giu nua o (~2 phach) roi cat nhanh lai
# nguong do to (so voi o nhip to nhat): >= hi -> cat moi phach; < lo -> nhac lang xuong, giu canh ca o ("tho")
_MAT_DO = {"day": (0.60, 0.35), "vua": (0.72, 0.50), "thua": (0.85, 0.62)}


def make_cuts(info, start, dai, shot=0.55, seed=1, mat_do="vua"):
    """Diem cat theo LUOI NHIP DEU, do day theo do to tung o nhip (4 phach):
    nhac to -> cat moi phach (don dap), vua -> 2 lan/o, nhac lang xuong -> giu ca o cho hinh 'tho'.
    Khong de 2 o 'tho' lien nhau; 4 o don dap lien tiep thi o sau thua lai 1 chut."""
    gr = grid(info, start, dai)
    if gr is None:
        return make_cuts_cu(info, start, dai, shot, seed)
    g, down, T, st = gr
    rms, fps = info["rms"], info["fps"]
    pos = list(np.where(down)[0])
    if not pos or pos[0] > 0:
        pos = [pos[0] - 4 if pos else 0] + pos
    bars = [p for p in range(pos[0], len(g), 4)]
    def loud(i0):
        t0 = g[max(i0, 0)] + start
        seg = rms[int(t0 * fps):int((t0 + 4 * T) * fps)]
        return float(seg.mean()) if len(seg) else 0.0
    # C) phach nao trong o nhip thuong co tieng trong/snare -> uu tien dat diem cat o do
    ph = np.array([np.mean(st[pos[0] + k::4]) if len(st[pos[0] + k::4]) else 0 for k in range(4)])
    phu = sorted((1, 2, 3), key=lambda k: -ph[k] * (1.15 if k == 2 else 1.0))
    mau = {"4": [0, 1, 2, 3], "3": sorted([0] + phu[:2]), "2": [0, phu[0]], "1": [0], "T": [0, 2, 3]}
    nen = float(np.median(st)) if len(st) else 0.0
    L = np.array([loud(p) for p in bars])
    L = L / (L.max() + 1e-9)
    hi, lo = _MAT_DO.get(mat_do, _MAT_DO["vua"])
    cuts, prev, run = [], "", 0
    for j, p in enumerate(bars):
        m = "4" if L[j] >= hi else ("T" if L[j] < lo else "2")
        if m == "T" and prev == "T":
            m = "2"                                    # khong tho 2 o lien
        run = run + 1 if m == "4" else 0
        if run > 3:
            m, run = "3", 0                            # don dap qua lau -> thua 1 chut
        prev = m
        for o in mau[m]:
            i = p + o
            if 0 <= i < len(g) and not (o and st[i] < 0.3 * nen):    # B) phach trong (khong co tieng) -> khong cat
                cuts.append(float(g[i]))
    return sorted(set(round(c, 3) for c in cuts if c > 0.2))


def make_cuts_cu(info, start, dai, shot=0.55, seed=1):
    """Diem cat (giay tinh tu start). Moi canh ~`shot` giay (lam tron theo so beat),
    beat manh -> doi khi giu lau (2x), doan cuc soi dong -> doi khi cat nua beat."""
    rng = np.random.default_rng(seed)
    period = 60 / info["bpm"]
    step = max(1, int(round(shot / period)))
    b = info["beats"]
    s_all = info["strength"]
    sel = (b > start + 0.05) & (b < start + dai - 0.25)
    bt, st, dn = b[sel] - start, s_all[sel], info["downbeat"][sel]
    if len(bt) == 0:
        return []
    hi_thr = np.percentile(st, 85)
    cuts, i, k = [], 0, 0
    while i < len(bt):
        cuts.append(float(bt[i]))
        k += 1
        if k % 9 == 0 and dn[i]:
            i += step * 2                       # canh giu lau tren phach manh
        elif st[i] >= hi_thr and step >= 2 and rng.random() < 0.5 and i + 1 < len(bt):
            cuts.append(float((bt[i] + bt[i + 1]) / 2))   # cat doi nhanh
            i += step
        else:
            i += step
    return sorted(set(round(c, 3) for c in cuts))


if __name__ == "__main__":
    import sys
    info = analyze(sys.argv[1])
    print(f"BPM {info['bpm']:.1f}, {len(info['beats'])} beat, dai {info['dur']:.1f}s")
    print("beat dau:", np.round(info["beats"][:16], 2))
    s = best_window(info, 15)
    print("doan 15s soi dong nhat bat dau:", round(s, 2))
    print("diem cat:", make_cuts(info, s, 15))


def make_cuts_cau(info, start, dai, muc=2.4):
    """Cat THUA theo cau nhac cho phong cach chill (2026-12-18): chi cat o dau o nhip (phach 1),
    moi canh ~ 'muc' giay (gop nhieu o nhip neu nhac nhanh) -> hinh troi theo nhac, khong giat theo tung beat."""
    gr = grid(info, start, dai)
    if gr is None:
        return make_cuts_cu(info, start, dai, muc, 1)
    g, down, T, st = gr
    pos = list(np.where(down)[0])
    p0 = pos[0] % 2 if pos else 0                           # bat dau tu phach 1 hoac 3 (nua o nhip)
    k = max(2, 2 * int(round(muc / (2 * T))))               # buoc chan: nua o / ca o / 2 o ...
    return [float(g[i]) for i in range(p0, len(g), k) if g[i] > 0.2]
