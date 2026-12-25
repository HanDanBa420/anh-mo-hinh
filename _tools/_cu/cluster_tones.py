"""Do dac trung mau cua anh mau + khung hinh video mau, gom nhom tong mau bang KMeans.
Ket qua: _work/features.npz, _work/clusters.json, _work/nhom/nhom_<k>.jpg (bang anh tung nhom)."""
import os, json, hashlib, sys
import numpy as np
import cv2
from PIL import Image
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

ROOT = r"G:\anh mo hinh"
IMG_DIR = os.path.join(ROOT, "mau")
FRAME_DIR = os.path.join(ROOT, "_work", "frames")
WORK = os.path.join(ROOT, "_work")
K_FORCE = int(sys.argv[1]) if len(sys.argv) > 1 else None


def load_rgb(p, size=320):
    im = Image.open(p).convert("RGB")
    im.thumbnail((size, size))
    return np.asarray(im)


def features(rgb):
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    L = lab[:, 0] * 100 / 255
    a = lab[:, 1] - 128
    b = lab[:, 2] - 128
    chroma = np.sqrt(a * a + b * b)
    pct = np.percentile(L, [5, 25, 50, 75, 95])

    def zone(mask):
        if mask.sum() < 50:
            return a.mean(), b.mean()
        return a[mask].mean(), b[mask].mean()

    sa, sb = zone(L < 35)
    ha, hb = zone(L > 70)
    return np.array([*pct, a.mean(), b.mean(), a.std(), b.std(), chroma.mean(),
                     np.percentile(chroma, 90), sa, sb, ha, hb], dtype=np.float32)


NAMES = ["L5", "L25", "L50", "L75", "L95", "a", "b", "a_std", "b_std", "chroma", "chroma90",
         "shadow_a", "shadow_b", "hi_a", "hi_b"]

# ---- gom don vi: moi anh la 1 don vi, moi video la 1 don vi (trung binh cac khung)
units = []  # (ten, loai, [duong dan anh], vector)
seen = set()
_ex = os.path.join(WORK, "loai_tru.json")
EXCLUDE = set(json.load(open(_ex))) if os.path.exists(_ex) else set()  # anh chup man hinh app, khong phai anh
for f, p in sorted((f_, os.path.join(d_, f_)) for d_, _, fs_ in os.walk(IMG_DIR) for f_ in fs_
                   if f_.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))):
    if f in EXCLUDE:
        continue
    h = hashlib.md5(open(p, "rb").read()).hexdigest()
    if h in seen:
        continue
    seen.add(h)
    units.append((f, "anh", [p], features(load_rgb(p))))
for v in sorted(os.listdir(FRAME_DIR)):
    fr = [os.path.join(FRAME_DIR, v, x) for x in sorted(os.listdir(os.path.join(FRAME_DIR, v)))]
    feats = np.array([features(load_rgb(p)) for p in fr])
    units.append((v + ".mp4", "video", fr, feats.mean(0)))

X = np.array([u[3] for u in units])
Xs = StandardScaler().fit_transform(X)

scores = {}
for k in range(3, 10):
    lab = KMeans(k, n_init=20, random_state=0).fit_predict(Xs)
    scores[k] = silhouette_score(Xs, lab)
    print(f"k={k}: silhouette={scores[k]:.3f}")
k = K_FORCE or max(scores, key=scores.get)
km = KMeans(k, n_init=50, random_state=0).fit(Xs)
labels = km.labels_

# sap xep nhom theo do sang trung vi
order = np.argsort([X[labels == i, 2].mean() for i in range(k)])
remap = {old: new for new, old in enumerate(order)}
labels = np.array([remap[l] for l in labels])
letters = "ABCDEFGHIJ"

os.makedirs(os.path.join(WORK, "nhom"), exist_ok=True)
result = {}
for c in range(k):
    idx = np.where(labels == c)[0]
    m = X[idx].mean(0)
    result[letters[c]] = {
        "so_luong": int(len(idx)),
        "so_video": int(sum(units[i][1] == "video" for i in idx)),
        "trung_binh": {n: round(float(v), 1) for n, v in zip(NAMES, m)},
        "thanh_vien": [units[i][0] for i in idx],
    }
    # bang anh: anh gan tam nhom nhat truoc
    d = np.linalg.norm(Xs[idx] - Xs[idx].mean(0), axis=1)
    thumbs = []
    for i in idx[np.argsort(d)][:40]:
        p = units[i][2][len(units[i][2]) // 2]
        im = Image.open(p).convert("RGB")
        im.thumbnail((220, 220))
        cell = Image.new("RGB", (220, 220), (128, 128, 128) if units[i][1] == "anh" else (200, 30, 30))
        cell.paste(im, ((220 - im.width) // 2, (220 - im.height) // 2))
        thumbs.append(cell)
    cols = 8
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 224, rows * 224), (20, 20, 20))
    for j, t in enumerate(thumbs):
        sheet.paste(t, ((j % cols) * 224 + 2, (j // cols) * 224 + 2))
    sheet.save(os.path.join(WORK, "nhom", f"nhom_{letters[c]}.jpg"), quality=85)
    mm = result[letters[c]]["trung_binh"]
    print(f"Nhom {letters[c]}: {len(idx)} mau ({result[letters[c]]['so_video']} video) | "
          f"L50={mm['L50']} L5={mm['L5']} L95={mm['L95']} a={mm['a']} b={mm['b']} chroma={mm['chroma']} "
          f"toi(a,b)=({mm['shadow_a']},{mm['shadow_b']}) sang(a,b)=({mm['hi_a']},{mm['hi_b']})")

np.savez(os.path.join(WORK, "features.npz"), X=X, labels=labels,
         names=np.array([u[0] for u in units]))
json.dump({"k": k, "silhouette": {kk: float(v) for kk, v in scores.items()}, "nhom": result}, open(os.path.join(WORK, "clusters.json"), "w",
          encoding="utf-8"), ensure_ascii=False, indent=1)
