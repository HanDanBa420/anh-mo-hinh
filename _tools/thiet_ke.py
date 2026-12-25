# -*- coding: utf-8 -*-
"""Luu / mo cho Ban thiet ke (thiet_ke.html + thiet_ke_ve.js + thiet_ke_mau.js + thiet_ke.js). Trinh duyet tu ve, may chu chi cat tep.
Anh xuat -> 'ket qua/thiet ke' (khong ghi de), ban sua duoc -> _work/thiet_ke/<ten>.json + .jpg xem truoc, anh keo tu ngoai vao -> _work/thiet_ke/anh."""
import base64, hashlib, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); KHO = os.path.join(ROOT, "_work", "thiet_ke"); RA = os.path.join(ROOT, "ket qua", "thiet ke")
td = lambda p: os.path.relpath(p, ROOT).replace("\\", "/")
def ten_sach(t):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f\s]+', " ", str(t or "")).strip(" ._")[:60].strip() or "Thiết kế"
def _giai(dl):
    m = re.match(r"data:image/(jpeg|png|webp);base64,(.+)$", dl or "", re.S)
    if not m: raise ValueError("Ảnh không đúng loại (cần JPG, PNG hoặc WebP)")
    return base64.b64decode(m.group(2)), {"jpeg": ".jpg", "png": ".png", "webp": ".webp"}[m.group(1)]
def _ghi(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True); t = p + ".tam"
    with open(t, "wb") as f: f.write(b)
    os.replace(t, p)
def ds():
    r = []
    for f in os.listdir(KHO) if os.path.isdir(KHO) else []:
        if f.endswith(".json"):
            p = os.path.join(KHO, f); x = p[:-5] + ".jpg"; r.append({"ten": f[:-5], "luc": os.path.getmtime(p), "xem": td(x) if os.path.isfile(x) else None})
    return sorted(r, key=lambda a: -a["luc"])
def lam(d, bo_rac):
    op, ten = d.get("op"), ten_sach(d.get("ten"))
    if op == "anh":
        b, e = _giai(d.get("du_lieu")); p = os.path.join(KHO, "anh", hashlib.md5(b).hexdigest()[:16] + e)
        if not os.path.isfile(p): _ghi(p, b)
        return {"p": td(p)}
    if op == "xuat":
        b, e = _giai(d.get("du_lieu")); p, k = os.path.join(RA, ten + e), 2
        while os.path.exists(p): p, k = os.path.join(RA, "%s_%d%s" % (ten, k, e)), k + 1
        _ghi(p, b); return {"p": td(p)}
    if op == "luu":
        _ghi(os.path.join(KHO, ten + ".json"), json.dumps(d["du_an"], ensure_ascii=False).encode("utf-8"))
        if d.get("xem"): _ghi(os.path.join(KHO, ten + ".jpg"), _giai(d["xem"])[0])
        return {"ten": ten}
    p = os.path.join(KHO, ten + ".json")
    if not os.path.isfile(p): return {"loi": "Không thấy bản này nữa"}
    if op == "mo":
        with open(p, encoding="utf-8") as f: return json.load(f)
    if op == "xoa":
        bo_rac([x for x in (p, p[:-5] + ".jpg") if os.path.isfile(x)]); return {"ok": True}
    return {"loi": "không rõ việc"}
