"""Hieu ung am thanh tu tong hop (khong can tai file): whoosh, hit, kim loai, glitch, riser, click.
Moi ham tra ve mang float32 (n, 2) o 44100 Hz va vi tri "dinh" (giay) - dinh dat dung diem cat.

    SFX[ten] = (ham(seed) -> (audio, dinh), mo ta)
    for_transition(ten_chuyen_canh) -> ten sfx phu hop
    mix(track, sfx_list, sr)        -> tron vao nhac
"""
import os
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np

SR = 44100


def _t(d):
    return np.arange(int(d * SR)) / SR


def _onepole_lp(x, cut):
    """Loc thong thap 1 cuc voi tan so cat thay doi theo thoi gian (mang)."""
    a = np.exp(-2 * np.pi * np.asarray(cut) / SR)
    y = np.empty_like(x)
    s = 0.0
    if np.ndim(a) == 0:
        a = np.full(len(x), float(a))
    for i in range(len(x)):  # du ngan (< 1s) nen vong lap van nhanh
        s = (1 - a[i]) * x[i] + a[i] * s
        y[i] = s
    return y


def _stereo(m, pan=None):
    if pan is None:
        return np.stack([m, m], 1).astype(np.float32)
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    return np.stack([m * l * 1.41, m * r * 1.41], 1).astype(np.float32)


def _norm(x, peak=0.9):
    return x * (peak / (np.abs(x).max() + 1e-9))


def whoosh(seed=0, d=0.42, peak_at=0.62, bright=1.0):
    rng = np.random.default_rng(seed)
    t = _t(d)
    q = t / d
    env = np.where(q < peak_at, (q / peak_at) ** 2.2, np.exp(-(q - peak_at) * 9))
    cut = 300 + 5200 * bright * env
    n = rng.normal(0, 1, len(t))
    hp = n - _onepole_lp(n, 120)
    m = _onepole_lp(_onepole_lp(hp, cut), cut) * env
    pan = np.clip((q - peak_at) * 3 * rng.choice([-1, 1]), -0.8, 0.8)
    return _stereo(_norm(m, 0.8), pan), peak_at * d


def whoosh_nhe(seed=0):
    a, p = whoosh(seed, d=0.5, peak_at=0.6, bright=0.45)
    return a * 0.5, p


def hit(seed=0, d=0.7):
    """Tieng 'bum' tram + tieng click dau - hop zoom dap, chop."""
    rng = np.random.default_rng(seed)
    t = _t(d)
    f = 45 + 110 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 6.5)
    click = rng.normal(0, 1, len(t)) * np.exp(-t * 180) * 0.6
    click = _onepole_lp(click, 3500)
    m = np.tanh((body + click) * 1.8)
    return _stereo(_norm(m, 0.95)), 0.0


def kim_loai(seed=0, d=0.9):
    """Tieng kim loai 'keng' - hop Gundam, xoay, dap nay."""
    rng = np.random.default_rng(seed)
    t = _t(d)
    base = rng.uniform(380, 520)
    parts = [(1.0, 1.0, 5), (2.76, 0.6, 7), (5.4, 0.4, 10), (8.93, 0.25, 14), (13.3, 0.15, 18)]
    m = sum(a * np.sin(2 * np.pi * base * k * t + rng.uniform(0, 6)) * np.exp(-t * dc) for k, a, dc in parts)
    m += rng.normal(0, 1, len(t)) * np.exp(-t * 90) * 0.5
    sub = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 12) * 0.6
    return _stereo(_norm(m * 0.7 + sub, 0.75)), 0.0


def glitch(seed=0, d=0.32):
    rng = np.random.default_rng(seed)
    t = _t(d)
    m = np.zeros(len(t))
    i = 0
    while i < len(t):
        L = int(rng.uniform(0.012, 0.045) * SR)
        kind = rng.integers(0, 3)
        seg = t[:min(L, len(t) - i)]
        if kind == 0:
            m[i:i + len(seg)] = np.sign(np.sin(2 * np.pi * rng.uniform(200, 1800) * seg))
        elif kind == 1:
            m[i:i + len(seg)] = np.round(rng.normal(0, 1, len(seg)) * 2) / 2
        i += L
    m = m * np.exp(-t * 4) * 0.5
    return _stereo(_norm(m, 0.6), rng.uniform(-0.4, 0.4)), 0.02


def riser(seed=0, d=1.2):
    """Tieng day len truoc diem quan trong - dinh o cuoi."""
    rng = np.random.default_rng(seed)
    t = _t(d)
    q = t / d
    f = 180 * 2 ** (q * 2.5)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    n = rng.normal(0, 1, len(t))
    n = _onepole_lp(n - _onepole_lp(n, 300), 600 + 7000 * q ** 2) * 1.5
    m = (tone + n) * q ** 2.5
    return _stereo(_norm(m, 0.7)), d


def click(seed=0, d=0.06):
    t = _t(d)
    m = np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 120)
    return _stereo(_norm(m, 0.35)), 0.0


def go_phim(seed=0):
    """Tieng go phim nhe cho chu go."""
    rng = np.random.default_rng(seed)
    t = _t(0.035)
    m = _onepole_lp(rng.normal(0, 1, len(t)), 4000) * np.exp(-t * 200)
    return _stereo(_norm(m, 0.25)), 0.0


SFX = {
    "whoosh": (whoosh, "Vut gio - truot, lia, xoay"),
    "whoosh_nhe": (whoosh_nhe, "Vut gio nhe - hoa tan, lot sang"),
    "hit": (hit, "Bum tram - zoom, chop, dap"),
    "kim_loai": (kim_loai, "Keng kim loai - hop Gundam"),
    "glitch": (glitch, "Nhieu dien tu - glitch, tach mau"),
    "riser": (riser, "Day len truoc diem quan trong"),
    "click": (click, "Click nho - HUD, chu"),
    "go_phim": (go_phim, "Go phim - chu go"),
}

_MAP = [
    (("truot", "lia", "xoay", "vong_tron", "quet_cheo", "mo_cua"), "whoosh"),
    (("zoom_vao", "zoom_xoay", "chop_trang", "dap_nay", "rung"), "hit"),
    (("glitch", "tach_mau", "vo_pixel"), "glitch"),
    (("hoa_tan", "lot_sang", "chop_den", "zoom_ra", "rem_sao"), "whoosh_nhe"),
]


def for_transition(name, i=0, kim_loai_moi=5):
    """Chon sfx cho chuyen canh. Cu kim_loai_moi lan 'hit' thi thay bang tieng kim loai cho do nham."""
    for keys, s in _MAP:
        if any(name.startswith(k) for k in keys):
            if s == "hit" and kim_loai_moi and i % kim_loai_moi == 0:
                return "kim_loai"
            if s == "whoosh" and name.startswith("xoay") and i % 3 == 0:
                return "kim_loai"
            return s
    return "whoosh"


def place(track, sound, at_s, gain=1.0):
    """Dat am thanh vao track sao cho 'dinh' nam tai at_s."""
    a, pk = sound
    start = int(round((at_s - pk) * SR))
    s0 = max(0, start)
    a = a[s0 - start:]
    e = min(len(track), s0 + len(a))
    if e > s0:
        track[s0:e] += a[:e - s0] * gain


def soft_limit(x, ceil=0.97):
    return (np.tanh(x / ceil) * ceil).astype(np.float32)


if __name__ == "__main__":
    import subprocess, imageio_ffmpeg, sys
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(_GOC, r"_work\demo_sfx.wav")
    tr = np.zeros((int(SR * 1.2 * len(SFX)), 2), np.float32)
    for i, k in enumerate(SFX):
        place(tr, SFX[k][0](i), i * 1.2 + 0.6)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(SR),
                    "-ac", "2", "-i", "-", out], input=soft_limit(tr).tobytes())
    print("demo:", out, list(SFX))
