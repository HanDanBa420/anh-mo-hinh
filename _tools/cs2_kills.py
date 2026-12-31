"""Do thoi diem kill trong clip CS2 tu killfeed (goc tren phai).
- che do "vien_do" (mac dinh): chi dem kill CUA MINH (o killfeed co vien do).
- che do "tat_ca": dem moi dong killfeed (dua vao icon sung trang) - dung cho clip POV nguoi khac.
Cach dung: python cs2_kills.py <clip.mp4> [vien_do|tat_ca] ...
In ra va luu _work/cs2/kills.json
"""
import sys, json, subprocess, os
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 10
X0, X1, Y0, Y1 = 1300, 1915, 35, 330   # vung killfeed o khung 1920x1080


def frames(path):
    p = subprocess.Popen([FF, "-loglevel", "error", "-i", path, "-vf",
                          f"fps={FPS},crop={X1-X0}:{Y1-Y0}:{X0}:{Y0}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    w, h = X1 - X0, Y1 - Y0
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3).astype(np.int16)


def runs(mask_rows, lo, hi):
    cnt, run = 0, 0
    for v in list(mask_rows) + [False]:
        if v:
            run += 1
        else:
            if lo <= run <= hi:
                cnt += 1
            run = 0
    return cnt


def count_red(img):
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    red = (r > 100) & (r - g > 50) & (r - b > 45)
    # vien tren/duoi = hang co nhieu pixel do lien tuc
    rows = red.sum(1) > 180
    return runs(rows, 1, 6) // 2


def red_bottom(img):
    """y cua vien do thap nhat (dong kill moi nhat), -1 neu khong co."""
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    red = (r > 100) & (r - g > 50) & (r - b > 45)
    rows = np.nonzero(red.sum(1) > 180)[0]
    return int(rows.max()) if len(rows) else -1


def detect_red(path):
    yb = np.array([red_bottom(im) for im in frames(path)])
    k = 3
    pad = np.pad(yb, (k // 2, k // 2), mode="edge")
    sm = np.array([int(np.median(pad[i:i + k])) for i in range(len(yb))])
    kills, last = [], -100
    for i in range(1, len(sm)):
        # dong moi xuat hien ben duoi (y tang >= 15px) hoac killfeed tu trong -> co
        if (sm[i] - sm[i - 1] >= 15 and sm[i - 1] >= -1) and i - last > 3:
            j = i
            while j > 0 and yb[j - 1] >= sm[i] - 3 and i - j < 3:
                j -= 1
            kills.append(round(j / FPS, 2)); last = i
    return kills, sm.tolist()


def count_icon(img):
    mx = img.max(2); mn = img.min(2)
    white = (mn > 225) & (mx - mn < 18)
    rows = white.sum(1) > 25
    return runs(rows, 3, 30)


def detect(path, mode):
    if mode == "vien_do":
        return detect_red(path)
    f = count_red if mode == "vien_do" else count_icon
    c = np.array([f(im) for im in frames(path)])
    k = 5
    pad = np.pad(c, (k // 2, k // 2), mode="edge")
    sm = np.array([int(np.median(pad[i:i + k])) for i in range(len(c))])
    kills = []
    for i in range(1, len(sm)):
        if sm[i] > sm[i - 1]:
            # lui ve khung dau tien thuc su tang (c tho)
            j = i
            while j > 0 and c[j - 1] >= sm[i] and i - j < k:
                j -= 1
            for _ in range(sm[i] - sm[i - 1]):
                kills.append(round(j / FPS, 2))
    return kills, sm.tolist()


if __name__ == "__main__":
    a = sys.argv[1:]
    out_p = os.path.join(_GOC, "_work", "cs2", "kills.json")
    out = json.load(open(out_p)) if os.path.exists(out_p) else {}
    i = 0
    while i < len(a):
        p = a[i]; mode = "vien_do"
        if i + 1 < len(a) and a[i + 1] in ("vien_do", "tat_ca"):
            mode = a[i + 1]; i += 1
        k, sm = detect(p, mode)
        out[os.path.basename(p)] = {"che_do": mode, "kills": k}
        print(os.path.basename(p), mode, k, flush=True)
        i += 1
    json.dump(out, open(out_p, "w"), indent=1, ensure_ascii=False)
