"""Tao LUT .cube (33^3) cho tung nhom tong tu _work/features.npz.
LUT mo ta su khac biet giua nhom va "anh trung binh" cua toan bo mau:
  - duong cong sang (L) theo phan vi 5/25/50/75/95
  - do lech mau a/b o vung toi, vung giua, vung sang (split toning)
  - ti le do dam mau (chroma)
Ket qua: preset/LUT_<nhom>_<ten>.cube"""
import os, json
import numpy as np
import cv2

ROOT = r"G:\anh mo hinh"
WORK = os.path.join(ROOT, "_work")
OUT = os.path.join(ROOT, "preset")
os.makedirs(OUT, exist_ok=True)

TEN = {
    "A": "toi_dien_anh",
    "B": "xanh_lanh_studio",
    "C": "tu_nhien_tuong_phan",
    "D": "film_am_mo_mang",
    "E": "nen_giay_am",
    "F": "trang_sang_highkey",
}
# do manh: tong sang (0..1), mau (0..1)
STRENGTH = {"A": (0.55, 0.9), "B": (0.5, 0.9), "C": (0.5, 0.8), "D": (0.5, 0.8), "E": (0.5, 0.8), "F": (0.45, 0.9)}

d = np.load(os.path.join(WORK, "features.npz"))
X, labels = d["X"], d["labels"]
letters = "ABCDEFGHIJ"
base = X.mean(0)
N = 33


def stats(v):
    return dict(pct=v[0:5], a=v[5], b=v[6], chroma=v[9], sa=v[11], sb=v[12], ha=v[13], hb=v[14])


B0 = stats(base)


def transform_lab(L, a, b, G, st_tone, st_col):
    # 1) duong cong sang
    xs = np.concatenate([[0], B0["pct"], [100]])
    ys = np.concatenate([[0], G["pct"], [100]])
    ys = np.maximum.accumulate(ys)  # dam bao don dieu
    Ln = np.interp(L, xs, ys)
    Ln = L + st_tone * (Ln - L)
    # 2) do dam mau
    ratio = np.clip(G["chroma"] / max(B0["chroma"], 1e-3), 0.6, 1.6)
    ratio = 1 + st_col * (ratio - 1)
    a2, b2 = a * ratio, b * ratio
    # 3) split toning theo vung sang
    ws = np.clip((45 - Ln) / 30, 0, 1)          # vung toi
    wh = np.clip((Ln - 55) / 30, 0, 1)          # vung sang
    wm = 1 - ws - wh
    da = ws * (G["sa"] - B0["sa"]) + wh * (G["ha"] - B0["ha"]) + wm * (G["a"] - B0["a"])
    db = ws * (G["sb"] - B0["sb"]) + wh * (G["hb"] - B0["hb"]) + wm * (G["b"] - B0["b"])
    # giam dich mau o vung gan den tuyet doi / trang tuyet doi
    fade = np.clip(Ln / 8, 0, 1) * np.clip((100 - Ln) / 4, 0, 1)
    return Ln, a2 + st_col * da * fade, b2 + st_col * db * fade


def build(letter):
    G = stats(X[labels == letters.index(letter)].mean(0))
    st_tone, st_col = STRENGTH[letter]
    r, g, b = np.meshgrid(np.linspace(0, 1, N), np.linspace(0, 1, N), np.linspace(0, 1, N), indexing="ij")
    rgb = np.stack([r, g, b], -1).reshape(-1, 1, 3).astype(np.float32)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).reshape(-1, 3)
    L, A, Bb = transform_lab(lab[:, 0], lab[:, 1], lab[:, 2], G, st_tone, st_col)
    out = cv2.cvtColor(np.stack([L, A, Bb], -1).reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_LAB2RGB)
    out = np.clip(out.reshape(N, N, N, 3), 0, 1)
    path = os.path.join(OUT, f"LUT_{letter}_{TEN[letter]}.cube")
    with open(path, "w") as f:
        f.write(f'TITLE "{letter} {TEN[letter]}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        for bi in range(N):          # .cube: R chay nhanh nhat
            for gi in range(N):
                for ri in range(N):
                    v = out[ri, gi, bi]
                    f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
    return path


if __name__ == "__main__":
    k = int(labels.max()) + 1
    for i in range(k):
        print(build(letters[i]))
