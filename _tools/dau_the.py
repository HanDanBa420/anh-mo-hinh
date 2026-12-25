# -*- coding: utf-8 -*-
"""Lay anh cho game DAU THE BAI (dau_the.html): the cua nguoi choi = bo suu tap + anh cua ho, doi thu = kho anh mau. Chi so tinh trong trinh duyet tu chinh tam anh."""
import base64, hashlib, io, os, random
from PIL import Image, ImageOps
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); EX = (".jpg", ".jpeg", ".png", ".webp")
def _anh(d, bo=()): return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(EX) and not any(b in f for b in bo)] if os.path.isdir(d) else []
def _dep(f, doc=True):
    try:
        with Image.open(f) as i: w, h = i.size; o = i.getexif().get(274, 1)
    except Exception: return False
    if o in (5, 6, 7, 8): w, h = h, w
    return min(w, h) >= 400 and (h > w * 1.15 and h < w * 2.3 if doc else True)
KHO = os.path.join("_work", "dau_the")
def them(d):
    """anh keo tha / chon trong game -> _work/dau_the/<ma>.jpg"""
    b = base64.b64decode(d["anh"].split(",", 1)[-1]); im = ImageOps.exif_transpose(Image.open(io.BytesIO(b))).convert("RGB"); im.thumbnail((1400, 1400)); m = os.path.join(ROOT, KHO); os.makedirs(m, exist_ok=True)
    f = os.path.join(m, hashlib.md5(b).hexdigest()[:14] + ".jpg"); im.save(f, quality=92); return {"p": os.path.relpath(f, ROOT).replace("\\", "/")}
def lay(moi=False):
    R = lambda p: os.path.relpath(p, ROOT).replace("\\", "/"); toi = []
    try:
        import bst
        for t in bst.ds():
            if t.get("bia") and t.get("tinh_trang") != "muon": toi.append({"p": t["bia"], "ten": t["ten"], "sao": str(t.get("sao") or ""), "tu": "Bộ sưu tập"})
    except Exception as e: print("dau_the: khong doc duoc bo suu tap:", e)
    for d, ten, n in ((KHO, "Bạn thêm", 60), ("anh lam edit", "Ảnh làm edit", 60), ("ket qua/raw", "Ảnh RAW đã rửa", 20)):
        toi += [{"p": R(f), "ten": "", "sao": "", "tu": ten} for f in _anh(os.path.join(ROOT, d), ("so_sanh", "_thu", "khong_khu", "_net")) if _dep(f, False)][:n]
    if moi: return {"toi": toi}
    ung = []
    for d in ("1 mecha - gundam", "2 figure - nhan vat"):
        d = os.path.join(ROOT, "mau", d)
        for b in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            fs = _anh(os.path.join(d, b))
            if fs: ung.append(fs[1:] if len(fs) > 2 else fs)          # anh dau bai hay co chu to
    random.shuffle(ung); dich = []
    for fs in ung:
        f = random.choice(fs)
        if _dep(f): dich.append(R(f))
        if len(dich) >= 40: break
    return {"toi": toi, "dich": dich}
if __name__ == "__main__": r = lay(); print(len(r["toi"]), len(r["dich"]), r["toi"][:2], r["dich"][:2])
