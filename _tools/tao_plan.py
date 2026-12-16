"""Tao plan dung video tu ảnh trong "anh lam edit" (dung cho dung_video.bat).
Doc tuy chon tu bien moi truong: TIEU_DE, TIEU_DE_NHAT, DO_DAI, NHAC, KIEU_CHUYEN.
In ra duong dan plan.json."""
import os, sys, json, re
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get("THU_MUC") or os.path.join(ROOT, "anh lam edit")
EXT = (".jpg", ".jpeg", ".png", ".webp")

def env(k, d=""):
    v = (os.environ.get(k) or "").splitlines()
    v = v[0].strip().strip('"') if v else ""
    return v or d
en = env("TIEU_DE", "MY GUNPLA").upper()
jp = env("TIEU_DE_NHAT")
do_dai = float(env("DO_DAI", "20") or 20)
nhac = env("NHAC")
kieu = env("KIEU_CHUYEN", "1")

# chon anh doc (bo anh ngang), giu thu tu ten file (01_, 02_... dung theo so)
files = sorted(f for f in os.listdir(SRC) if f.lower().endswith(EXT))
pics = []
for f in files:
    try:
        w, h = ImageOps.exif_transpose(Image.open(os.path.join(SRC, f))).size
    except Exception:
        continue
    if h >= w:
        pics.append({"file": f})
if len(pics) < 2:
    sys.exit(f"Can it nhat 2 anh doc trong '{SRC}' (dang co {len(pics)}).")

ten = re.sub(r"[^A-Za-z0-9]+", "_", en).strip("_") or "VIDEO"
plan = {
    "thu_muc": SRC,
    "ra": os.path.join(ROOT, "ket qua", "video", f"{ten}_{int(do_dai)}s.mp4"),
    "anh": pics,
    "tieu_de": en, "phu_de": "",
    "kieu_tieu_de": "nhat_anh" if jp else "anh",
    "tieu_de_nhat": jp,
    "vien": "mong", "zoom_can": 1.7, "hieu_ung": [], "seed": 1,
    "tu_do_mat": True, "lop_phu": True, "do_dai": do_dai,
    "so_kieu": 0, "ti_le_chuyen": 1.0,
}
if kieu == "2":          # chuyen canh manh nhung cham hon, bo bot beat (khung vuong da tat 2026-12-14)
    plan.update(chuyen_canh="manh", canh_toi_thieu=1.1, toc_do_chuyen=1.6)
elif kieu == "3":        # nhe nhang (chill)
    plan.update(chuyen_canh="chill", canh_toi_thieu=0.9)
else:                    # cong thuc v7: manh, moi diem cat deu co chuyen canh
    plan.update(chuyen_canh="manh")
if do_dai <= 12:
    plan["so_lop_phu"] = 2
if nhac:
    plan["nhac"] = nhac
else:
    plan["video_mau"] = os.path.join(ROOT, "mau video", "1 edit mo hinh", "SnapTik.Net_7655347721603255566.mp4")

out = os.path.join(ROOT, "_work", "plan_tu_chay.json")
json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(pics)} anh doc, {do_dai:g} giay, chuyen canh kieu {kieu}, nhac: {nhac or 'mau 7655'}")
print(out)
