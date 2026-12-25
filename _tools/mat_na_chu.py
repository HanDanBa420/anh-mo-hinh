# -*- coding: utf-8 -*-
"""Mat na mo hinh DUNG CHUNG cho moi cong cu (chen chu, poster, truyen tranh, the bai, xoa chan de, vet chuyen dong, bo cuc).
  from mat_na_chu import chung;  A = chung(duong_dan)            -> anh L (0..255) cung co anh goc (da xoay theo EXIF)
  python mat_na_chu.py <anh> <ra.png>                             -> PNG trong suot: vung mo hinh = duc
BiRefNet 1 luot, ~20 giay lan dau moi anh. Luu o _work/mat_na_chung theo NOI DUNG anh: chep anh vao album, doi ten, doi thu muc deu khong phai tach lai."""
import hashlib, os, re, sys
from PIL import Image, ImageOps
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); KHO = os.path.join(ROOT, "_work", "mat_na_chung")
_ss = None
def khoa(path):
    n = os.path.getsize(path); h = hashlib.md5(str(n).encode())
    with open(path, "rb") as f:
        h.update(f.read(1 << 18)); f.seek(max(0, n - (1 << 18))); h.update(f.read())
    return h.hexdigest()
def _cu(path):
    """bo nho kieu cu (theo ten file + ngay sua)"""
    st = os.stat(path); duoi = "_%d_%d.png" % (st.st_mtime, st.st_size)
    for d in ("mat_na_poster", "mat_na_chu"):
        d = os.path.join(ROOT, "_work", d)
        for f in os.listdir(d) if os.path.isdir(d) else []:
            if f.endswith(duoi): return os.path.join(d, f)
def tep(path, log=lambda m: print(m, flush=True)):
    """duong dan PNG mat na (RGBA, alpha = mo hinh), tach neu chua co"""
    global _ss
    os.makedirs(KHO, exist_ok=True); p = os.path.join(KHO, khoa(path) + ".png")
    if os.path.isfile(p): return p
    c = _cu(path)
    if c: import shutil; shutil.copy2(c, p); return p
    from rembg import new_session, remove
    log("Dang tach mo hinh (anh moi, khoang 20 giay)..."); im = ImageOps.exif_transpose(Image.open(path)).convert("RGB"); im.thumbnail((1800, 1800), Image.LANCZOS)
    if _ss is None: _ss = new_session("birefnet-general")
    m = remove(im, session=_ss, only_mask=True).convert("L"); o = Image.new("RGBA", m.size, (0, 0, 0, 0)); o.putalpha(m); t = p + ".%d.tam" % os.getpid(); o.save(t, "PNG"); os.replace(t, p); return p
def chung(path, size=None):
    m = Image.open(tep(path)).getchannel("A")
    if size is None:
        with Image.open(path) as im: size = ImageOps.exif_transpose(im).size
    return m if m.size == tuple(size) else m.resize(size, Image.LANCZOS)
if __name__ == "__main__":
    import shutil; shutil.copyfile(tep(sys.argv[1]), sys.argv[2]); print("Xong:", sys.argv[2])
