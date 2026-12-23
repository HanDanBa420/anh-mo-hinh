"""Hoc LUT tu anh mau + khung hinh video mau da tai (mau/1 mecha - gundam, mau/2 figure - nhan vat, mau video/1 edit mo hinh).
Moi bai dang (thu muc) / moi video = 1 don vi (trung binh dac trung mau cac anh), gom nhom bang KMeans,
moi nhom -> 1 LUT .cube: duong cong sang + do dam mau + nhuom mau vung toi/giua/sang cua nhom so voi trung binh tat ca mau.
  python hoc_lut.py demo <anh..> -> video + bang so sanh danh so MAU 1..n (ket qua/preset)
  python hoc_lut.py [so_nhom]   -> preset/LUT_T01_<ten>.cube ... , _work/hoc_lut/nhom_XX.jpg (anh mau tung nhom), _work/hoc_lut/nhom.json
Khung video: _work/frames_hoc/<id>/*.jpg (trich san 8 khung/video)."""
import os, sys, json, hashlib
import numpy as np
import cv2
from PIL import Image, ImageOps
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESET = os.path.join(ROOT, "preset")
WORK = os.path.join(ROOT, "_work", "hoc_lut")
NGUON = [os.path.join(ROOT, "mau", "1 mecha - gundam"), os.path.join(ROOT, "mau", "2 figure - nhan vat")]
FRAMES = os.path.join(ROOT, "_work", "frames_hoc")
N = 33
ANH = (".jpg", ".jpeg", ".png", ".webp")


def load_rgb(p, size=320):
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    im.thumbnail((size, size))
    return np.asarray(im)


def features(rgb):
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    L = lab[:, 0] * 100 / 255
    a, b = lab[:, 1] - 128, lab[:, 2] - 128
    chroma = np.sqrt(a * a + b * b)
    pct = np.percentile(L, [5, 25, 50, 75, 95])

    def zone(mask):
        return (a[mask].mean(), b[mask].mean()) if mask.sum() >= 50 else (a.mean(), b.mean())

    sa, sb = zone(L < 35)
    ma, mb = zone((L >= 35) & (L <= 70))
    ha, hb = zone(L > 70)
    return np.array([*pct, a.mean(), b.mean(), chroma.mean(), np.percentile(chroma, 90),
                     sa, sb, ma, mb, ha, hb], dtype=np.float32)


# chi so: 0-4 phan vi L 5/25/50/75/95, 5 a, 6 b, 7 chroma, 8 chroma90, 9-10 toi a/b, 11-12 giua a/b, 13-14 sang a/b


def gom_don_vi():
    cache = os.path.join(WORK, "dac_trung.npz")
    if os.path.exists(cache):
        d = np.load(cache, allow_pickle=True)
        return list(d["ten"]), list(d["loai"]), list(d["dai_dien"]), d["X"]
    ten, loai, dai_dien, X, seen = [], [], [], [], set()
    for goc in NGUON:
        for bai in sorted(os.listdir(goc)):
            d = os.path.join(goc, bai)
            fs = [os.path.join(dd, f) for dd, _, ff in os.walk(d) for f in sorted(ff) if f.lower().endswith(ANH)]
            fe = []
            for p in fs:
                h = hashlib.md5(open(p, "rb").read()).hexdigest()
                if h in seen:
                    continue
                seen.add(h)
                try:
                    fe.append(features(load_rgb(p)))
                except Exception:
                    pass
            if fe:
                ten.append(bai); loai.append("anh"); dai_dien.append(fs[0]); X.append(np.mean(fe, 0))
    for v in sorted(os.listdir(FRAMES)):
        fs = [os.path.join(FRAMES, v, f) for f in sorted(os.listdir(os.path.join(FRAMES, v)))]
        ten.append("video " + v); loai.append("video"); dai_dien.append(fs[len(fs) // 2])
        X.append(np.mean([features(load_rgb(p)) for p in fs], 0))
    X = np.array(X)
    np.savez(cache, ten=np.array(ten, dtype=object), loai=np.array(loai, dtype=object),
             dai_dien=np.array(dai_dien, dtype=object), X=X)
    return ten, loai, dai_dien, X


def transform_lab(L, a, b, G, B0, st_tone=0.5, st_col=0.85):
    xs = np.concatenate([[0], B0[0:5], [100]])
    ys = np.maximum.accumulate(np.concatenate([[0], G[0:5], [100]]))
    Ln = L + st_tone * (np.interp(L, xs, ys) - L)
    ratio = np.clip(G[7] / max(B0[7], 1e-3), 0.6, 1.6)
    ratio = 1 + st_col * (ratio - 1)
    a2, b2 = a * ratio, b * ratio
    ws = np.clip((45 - Ln) / 30, 0, 1)
    wh = np.clip((Ln - 55) / 30, 0, 1)
    wm = 1 - ws - wh
    da = ws * (G[9] - B0[9]) + wm * (G[11] - B0[11]) + wh * (G[13] - B0[13])
    db = ws * (G[10] - B0[10]) + wm * (G[12] - B0[12]) + wh * (G[14] - B0[14])
    fade = np.clip(Ln / 8, 0, 1) * np.clip((100 - Ln) / 4, 0, 1)
    return Ln, a2 + st_col * da * fade, b2 + st_col * db * fade


def lut_bang(G, B0):
    r, g, b = np.meshgrid(*[np.linspace(0, 1, N)] * 3, indexing="ij")
    rgb = np.stack([r, g, b], -1).reshape(-1, 1, 3).astype(np.float32)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).reshape(-1, 3)
    L, A, Bb = transform_lab(lab[:, 0], lab[:, 1], lab[:, 2], G, B0)
    out = cv2.cvtColor(np.stack([L, A, Bb], -1).reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_LAB2RGB)
    return np.clip(out.reshape(N, N, N, 3), 0, 1)


def ghi_cube(out, path, title):
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'TITLE "{title}"\nLUT_3D_SIZE {N}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n')
        for bi in range(N):
            for gi in range(N):
                for ri in range(N):
                    v = out[ri, gi, bi]
                    f.write(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")


def ten_tu_dong(G, B0):
    """dat ten khong dau theo dac diem nhom so voi trung binh"""
    w = []
    dl = G[2] - B0[2]
    w.append("toi" if dl < -6 else "sang" if dl > 6 else "vua")
    db = G[6] - B0[6]
    da = G[5] - B0[5]
    w.append("am" if db > 2 else "lanh" if db < -2 else "trung_tinh")
    if da > 1.5:
        w.append("hong")
    elif da < -1.5:
        w.append("xanh_la")
    dc = G[7] / max(B0[7], 1e-3)
    w.append("ruc" if dc > 1.2 else "nhat" if dc < 0.8 else "")
    if (G[10] - B0[10]) < -3:
        w.append("bong_xanh")
    if (G[4] - G[0]) - (B0[4] - B0[0]) > 8:
        w.append("tuong_phan")
    return "_".join(x for x in w if x)


def _de(x, y):
    la = cv2.cvtColor(x.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_RGB2LAB).reshape(-1, 3)
    lb = cv2.cvtColor(y.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_RGB2LAB).reshape(-1, 3)
    return float(np.sqrt(((la - lb) ** 2).sum(1)).mean())


def main(k):
    os.makedirs(WORK, exist_ok=True)
    for f in os.listdir(PRESET):          # xoa LUT T.. cu do chinh cong cu nay tao, de tao lai
        if f.startswith("LUT_T") and f.endswith(".cube"):
            os.remove(os.path.join(PRESET, f))
    ten, loai, dai_dien, X = gom_don_vi()
    print(len(ten), "don vi (", loai.count("video"), "video )")
    Xs = StandardScaler().fit_transform(X)
    lab = KMeans(k, n_init=50, random_state=0).fit_predict(Xs)
    order = np.argsort([X[lab == i, 2].mean() for i in range(k)])
    lab = np.array([{o: n for n, o in enumerate(order)}[l] for l in lab])
    B0 = X.mean(0)
    import lut
    cu = {f[4:].split("_")[0]: lut.load(f[4:].split("_")[0]) for f in sorted(os.listdir(PRESET))
          if f.startswith("LUT_") and f.endswith(".cube") and not f.startswith("LUT_T")}
    ident = np.stack(np.meshgrid(*[np.linspace(0, 1, N)] * 3, indexing="ij"), -1)
    ket_qua, da_lam = [], []
    for c in range(k):
        idx = np.where(lab == c)[0]
        if len(idx) < 3:
            print(f"nhom {c}: {len(idx)} don vi -> bo (qua it)")
            continue
        G = X[idx].mean(0)
        out = lut_bang(G, B0)
        de_id = _de(out, ident)
        gan = min(((_de(out, t), kk) for kk, t in cu.items()), default=(99, ""))
        gan_moi = min(((_de(out, o), kk) for kk, o in da_lam), default=(99, ""))
        if de_id < 1.5 or gan[0] < 1.5 or gan_moi[0] < 1.5:
            print(f"nhom {c}: bo (gan nhu trung: goc {de_id:.1f}, {gan[1]} {gan[0]:.1f}, {gan_moi[1]} {gan_moi[0]:.1f})")
            continue
        code = f"T{len(ket_qua) + 1:02d}"
        tn = ten_tu_dong(G, B0)
        ghi_cube(out, os.path.join(PRESET, f"LUT_{code}_{tn}.cube"), f"{code} {tn} (hoc tu {len(idx)} mau)")
        da_lam.append((code, out))
        # bang anh dai dien
        d = np.linalg.norm(Xs[idx] - Xs[idx].mean(0), axis=1)
        th = []
        for i in idx[np.argsort(d)][:12]:
            im = ImageOps.exif_transpose(Image.open(dai_dien[i])).convert("RGB")
            im.thumbnail((200, 200))
            cell = Image.new("RGB", (200, 200), (60, 60, 60) if loai[i] == "anh" else (170, 30, 30))
            cell.paste(im, ((200 - im.width) // 2, (200 - im.height) // 2))
            th.append(cell)
        S = Image.new("RGB", (6 * 204, ((len(th) + 5) // 6) * 204), (20, 20, 20))
        for j, t in enumerate(th):
            S.paste(t, ((j % 6) * 204 + 2, (j // 6) * 204 + 2))
        S.save(os.path.join(WORK, f"nhom_{code}.jpg"), quality=85)
        ket_qua.append(dict(ma=code, ten=tn, so_mau=int(len(idx)), so_video=int(sum(loai[i] == "video" for i in idx)),
                            gan_nhat=f"{gan[1]} (dE {gan[0]:.1f})", khac_goc=round(de_id, 1),
                            thanh_vien=[ten[i] for i in idx]))
        print(f"{code} {tn}: {len(idx)} mau ({ket_qua[-1]['so_video']} video) | khac goc dE {de_id:.1f} | gan nhat {gan[1]} dE {gan[0]:.1f}")
    json.dump(ket_qua, open(os.path.join(WORK, "nhom.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


TEN_HIEN = {  # ten hien thi (dat sau khi xem anh mau tung nhom)
    "T01": "Tối ấm, đỏ rực", "T02": "Tối trung tính, nhạt màu", "T03": "Tối, xám nhạt",
    "T04": "Tối lạnh, bóng xanh", "T05": "Tối, ám xanh lá", "T06": "Tím lạnh rực (neon)",
    "T07": "Trung tính, tương phản", "T08": "Sáng ấm rực", "T09": "Sáng lạnh, ánh tím",
    "T10": "Sáng trung tính", "T11": "Sáng ấm nhạt (kem)",
}
HONG = (255, 120, 190)


def demo(paths):
    """video + bang so sanh, danh so rieng MAU 1..n"""
    import lr_preset as L
    ds_n = json.load(open(os.path.join(WORK, "nhom.json"), encoding="utf-8"))
    ds = [(f"MẪU {i + 1}", d["ma"], f"{d['ma']} · {TEN_HIEN.get(d['ma'], d['ten'])}",
           f"Học từ {d['so_mau']} bài mẫu" + (f" ({d['so_video']} video)" if d["so_video"] else ""), HONG, False)
          for i, d in enumerate(ds_n)]
    L.demo_tat_ca(paths, ten="DEMO_lut_hoc_tu_mau" + os.environ.get("DUOI_RA", ""), ds=ds, mo_dau=f"{len(ds)} LUT HỌC TỪ ẢNH MẪU",
                  the={0: (f"MẪU 1 – {len(ds)}", HONG, "Học từ ảnh mẫu + video mẫu đã tải")}, ten_bang="so_sanh_lut_hoc_tu_mau" + os.environ.get("DUOI_RA", ""))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "demo":
        demo(sys.argv[2:])
    else:
        main(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
