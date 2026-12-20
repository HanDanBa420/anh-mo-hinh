"""Cham diem anh de tu chon / sap xep trong phan mem.
python cham_anh.py <thu_muc> <file..>  -> in 1 dong 'KQ{json}'
Moi anh: w, h, net (do net), sang (0..1), mau [hue 0..1, bao hoa 0..1], hash (dHash 64 bit), ngay (giay), mat [cx, cy, rong] hoac null.
Chi can Pillow + numpy; do mat dung face.py (OpenCV) neu co, khong co thi bo qua.
Cache theo duong dan + gio sua + dung luong o _work/cham_anh_cache.json.
"""
import os, sys, json, time

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.dirname(HERE), "_work", "cham_anh_cache.json")


def _ngay(im, fp):
    try:
        ex = im.getexif()
        s = ex.get_ifd(0x8769).get(36867) or ex.get(306)        # DateTimeOriginal / DateTime
        if s:
            return time.mktime(time.strptime(str(s).strip()[:19], "%Y:%m:%d %H:%M:%S"))
    except Exception:
        pass
    return os.path.getmtime(fp)


def cham(fp, face=None):
    import numpy as np
    from PIL import Image, ImageOps, ImageFilter
    im0 = Image.open(fp)
    ngay = _ngay(im0, fp)
    im = ImageOps.exif_transpose(im0).convert("RGB")
    w, h = im.size
    nho = im.copy()
    nho.thumbnail((512, 512))
    g = nho.convert("L")
    a = np.asarray(g, np.float32) / 255.0
    # do net: phuong sai cua bien (Laplacian xap xi) o vung giua anh (chu the thuong o giua)
    lap = a[:-2, 1:-1] + a[2:, 1:-1] + a[1:-1, :-2] + a[1:-1, 2:] - 4 * a[1:-1, 1:-1]
    hh, ww = lap.shape
    c = np.abs(lap[hh // 6: hh * 5 // 6, ww // 6: ww * 5 // 6])
    net = float(np.percentile(c, 98) * 1000)          # vung net nhat o giua (nen mo bokeh khong keo diem xuong)
    hsv = np.asarray(nho.convert("HSV"), np.float32) / 255.0
    sat = hsv[..., 1]
    m = sat > 0.15
    if m.sum() > 50:
        ang = hsv[..., 0][m] * 2 * np.pi
        hue = float((np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) / (2 * np.pi)) % 1.0)
    else:
        hue = 0.0
    d = np.asarray(g.resize((9, 8), Image.BILINEAR), np.float32)
    bits = (d[:, 1:] > d[:, :-1]).flatten()
    hsh = "%016x" % int("".join("1" if b else "0" for b in bits), 2)
    mat, chu = None, None
    if face is not None:
        try:
            import chu_the as CT
            z = CT.diem_zoom(fp)
            if z and z[2] == "mat":
                x = face.find(fp)
                mat = [z[0], z[1], round(float(x[2]) if x and len(x) > 2 and x[2] else 0, 3)]
            else:
                chu = CT.find(fp)
                if chu and z:
                    chu = dict(chu, cx=z[0], cy=z[1])
        except Exception:
            mat, chu = None, None
    return {"w": w, "h": h, "net": round(net, 2), "chu_the": chu, "sang": round(float(a.mean()), 3),
            "mau": [round(hue, 3), round(float(sat.mean()), 3)], "hash": hsh, "ngay": ngay, "mat": mat}


def main(thu_muc, files):
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        cache = {}
    try:
        sys.path.insert(0, HERE)
        import face
    except Exception:
        face = None
    out, doi = {}, False
    for f in files:
        fp = os.path.join(thu_muc, f)
        try:
            st = os.stat(fp)
            key = "v4|%s|%d|%d|%d" % (os.path.abspath(fp), st.st_mtime, st.st_size, face is not None)
            if key not in cache:
                cache[key] = cham(fp, face)
                doi = True
            out[f] = cache[key]
        except Exception as e:
            out[f] = {"loi": str(e)}
    if doi:
        try:
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            json.dump(cache, open(CACHE, "w", encoding="utf-8"))
        except Exception:
            pass
    return out


if __name__ == "__main__":
    print("KQ" + json.dumps(main(sys.argv[1], sys.argv[2:])))
