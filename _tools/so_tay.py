# -*- coding: utf-8 -*-
"""So tay (2026-12-26): nhat ky rap son + mua hang, chi tieu. Luu o 'so tay/so_tay.json', anh o 'so tay/anh'. Dung chung cho phan mem (tab Rap son & Mua hang) va app dien thoai (dong bo qua Wi-Fi, wifi_dt.py).
Moi ban ghi {id, k, sua (ms), ...}; hai ben sua cung 1 ban ghi thi lay ban sua sau. Xoa = ban ghi co 'xoa' de may kia cung xoa. Ke mo hinh lay tu bst.py; dien thoai them / sua duoc, khong xoa duoc."""
import os, re, io, json, time, base64, shutil, threading
import bst
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); GOC = os.environ.get("SO_TAY") or os.path.join(ROOT, "so tay"); TEP = os.path.join(GOC, "so_tay.json"); ANH = os.path.join(GOC, "anh"); KHOA = threading.RLock()
_c = lambda n: (lambda v: str(v or "").replace("\0", "").strip()[:n])
_ng = lambda v: str(v) if re.fullmatch(r"\d{4}-\d\d-\d\d", str(v or "")) else ""
def _t(v):
    try: return max(0, min(int(float(v or 0)), 10 ** 11))
    except (ValueError, TypeError, OverflowError): return 0
def _ms(v):                                                       # gio sua (ms), khong qua 1 phut so voi may tinh: dong ho may kia chay nhanh thi khong khoa ban ghi mai
    try: return max(0, min(int(float(v or 0)), int(time.time() * 1000) + 60000))
    except (ValueError, TypeError, OverflowError): return 0
_anh = lambda v: [x for x in (v if isinstance(v, list) else [])[:40] if re.fullmatch(r"a[a-z0-9]{6,30}\.jpg", str(x))]
_mau = lambda v: [{"cho": _c(80)(x.get("cho")), "ten": _c(80)(x.get("ten")), "ma": _c(60)(x.get("ma")), "pha": _c(120)(x.get("pha")), "hex": x.get("hex") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(x.get("hex"))) else ""} for x in (v if isinstance(v, list) else [])[:80] if isinstance(x, dict)]
LOAI = {
    "mua": {"ten": _c(160), "ngay": _ng, "noi": _c(20), "shop": _c(80), "loai": _c(20), "gia": _t, "sl": lambda v: max(1, min(_t(v), 999)), "ship": _t, "giam": _t, "coc": _t, "ngay_tra": _ng, "ngay_ve": _ng, "hen": _ng, "tt": lambda v: v if v in ("dat", "ve", "huy") else "ve", "ghi": _c(2000), "bst": _c(90)},
    "rap": {"ten": _c(100), "bst": _c(90), "tt": lambda v: v if v in ("dang", "xong", "nghi") else "dang", "ngay": _ng, "ghi": _c(2000), "mau": _mau},
    "buoi": {"rap": _c(40), "ngay": _ng, "phut": lambda v: min(_t(v), 1440), "viec": lambda v: [_c(12)(x) for x in (v if isinstance(v, list) else [])[:12]], "ghi": _c(3000), "anh": _anh},
    "kho": {"ten": _c(160), "ma": _c(60), "loai": lambda v: v if v in ("son", "dungcu") else "son", "con": lambda v: v if v in ("nhieu", "sap", "het") else "nhieu", "sl": lambda v: max(0, min(_t(v), 999)), "hex": lambda v: v if re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)) else "", "ghi": _c(500)},
    "cd": {"ngan_sach": _t}}
KE = ("ten", "nhat", "loai", "hang", "tinh_trang", "gia", "ngay_mua", "phu_kien", "ghi")

def doc():
    if not os.path.isfile(TEP): return {}
    return json.load(open(TEP, encoding="utf-8"))["ghi"]           # hong thi bao loi, khong am tham ghi de so trong
def ghi(d):
    os.makedirs(GOC, exist_ok=True)
    if os.path.isfile(TEP):                                       # moi ngay giu 1 ban truoc khi sua, 30 ban gan nhat
        c = os.path.join(GOC, "_ban cu"); os.makedirs(c, exist_ok=True); b = os.path.join(c, time.strftime("so_tay_%Y-%m-%d.json"))
        if not os.path.exists(b):
            shutil.copy2(TEP, b)
            for f in sorted(f for f in os.listdir(c) if re.fullmatch(r"so_tay_\d{4}-\d\d-\d\d\.json", f))[:-30]: os.remove(os.path.join(c, f))
    with open(TEP + ".tam", "w", encoding="utf-8") as f: json.dump({"ghi": d}, f, ensure_ascii=False, indent=0)
    os.replace(TEP + ".tam", TEP)
def sach(r):
    i, k = str(r.get("id") or ""), r.get("k")
    if k not in LOAI or not re.fullmatch(r"[a-z0-9]{4,30}", i): return None
    o = {"id": i, "k": k, "sua": _ms(r.get("sua")) or 1}
    if r.get("xoa"): o["xoa"] = 1; return o
    o.update({f: h(r.get(f)) for f, h in LOAI[k].items()}); return o

def ds_ke():
    r = []
    for x in bst.ds():
        try: dt = bst.doc(bst.tm(x["id"])).get("dt", "")
        except Exception: dt = ""
        r.append(dict({k: x.get(k, "") for k in KE}, id=x["id"], dt=dt, tao=x.get("tao", 0), so_anh=x["so_anh"], bia=x["bia_v"] if x.get("bia") else ""))
    return r
def nhan_ke(x):
    """them / sua 1 trang bo suu tap tu so tay. dt = ma tao tren dien thoai, gui lai nhieu lan van chi 1 trang."""
    dt = str(x.get("dt") or ""); dt = dt if re.fullmatch(r"m[a-z0-9]{6,30}", dt) else ""; co = {y["id"]: y for y in ds_ke()}
    cu = co.get(str(x.get("id") or "")) or next((y for y in co.values() if dt and y["dt"] == dt), None)
    if not cu and not dt: return
    p = bst.doc(bst.tm(cu["id"])) if cu else {}
    if cu and _ms(x.get("sua")) < _ms(p.get("dt_sua")): return
    d = dict({k: p.get(k, "") for k in bst.O}, viec="luu", id=cu["id"] if cu else ""); d.update({k: x[k] for k in KE if k in x})
    if not str(d.get("ten") or "").strip(): return
    t = bst.lenh(d, None); q = bst.tm(t["id"]); y = bst.doc(q); y["dt_sua"] = _ms(x.get("sua"))
    if dt: y.setdefault("dt", dt)
    bst.ghi(q, y)
def dong_bo(d):
    with KHOA, bst.KHOA:
        for x in (d.get("ke") or [])[:300]:
            if isinstance(x, dict): nhan_ke(x)
        G = doc(); doi = False; K = ds_ke(); ma = {y["dt"]: y["id"] for y in K if y["dt"]}
        for r in (d.get("ghi") or [])[:5000]:
            o = sach(r) if isinstance(r, dict) else None
            if not o: continue
            if o.get("bst") in ma: o["bst"] = ma[o["bst"]]
            c = G.get(o["id"])
            if c and (c["sua"] > o["sua"] or c == o): continue
            G[o["id"]] = o; doi = True
        if doi: ghi(G)
        co = set(os.listdir(ANH)) if os.path.isdir(ANH) else set()
        return {"ghi": list(G.values()), "ke": K, "ban": ban(), "thieu": sorted({a for r in G.values() for a in r.get("anh", []) if a not in co})}
def ban():
    m = lambda p: os.path.getmtime(p) if os.path.exists(p) else 0
    b = [os.path.join(bst.GOC, f, "_thong_tin.json") for f in (os.listdir(bst.GOC) if os.path.isdir(bst.GOC) else [])]
    return "%.3f_%d_%.3f" % (m(TEP), len(b), max([m(x) for x in b] or [0]))
def nhan_anh(ten, du_lieu):
    if not _anh([ten]): raise ValueError("Tên ảnh không đúng")
    from PIL import Image
    b = base64.b64decode(str(du_lieu).split(",", 1)[-1])
    if len(b) > 12 << 20: raise ValueError("Ảnh quá lớn")
    Image.open(io.BytesIO(b)).verify(); os.makedirs(ANH, exist_ok=True); p = os.path.join(ANH, ten)
    if not os.path.exists(p):
        with open(p + ".tam", "wb") as f: f.write(b)
        os.replace(p + ".tam", p)
    return {"ok": True}
def anh(q):
    """tra ve JPEG: f = anh trong so tay (n = canh dai toi da), b = anh bia cua trang bo suu tap"""
    from PIL import Image, ImageOps
    if q.get("b"):
        t = bst.trang(bst.tm(q["b"]), False)
        if not t["bia"]: raise ValueError("chưa có ảnh")
        p = os.path.join(ROOT, t["bia"]); n = 420
    else:
        if not _anh([q.get("f")]): raise ValueError("Tên ảnh không đúng")
        p = os.path.join(ANH, q["f"]); n = max(80, min(_t(q.get("n")) or 1600, 1600))
    im = Image.open(p); im.draft("RGB", (n, n)); im = ImageOps.exif_transpose(im).convert("RGB"); im.thumbnail((n, n)); o = io.BytesIO(); im.save(o, "JPEG", quality=84); return o.getvalue()
def _ten_tep(s): return re.sub(r'[<>:"/\\|?*\x00-\x1f.]+', " ", str(s or "")).strip()[:50] or "mo hinh"
def anh_clip(i):
    """gom anh cua 1 nhat ky rap theo ngay vao _work/rap_clip/<ma> (danh so 01_ 02_...) de the Dung video dung: anh hoan thien mo dau, roi tu buoi dau toi buoi cuoi"""
    from PIL import Image, ImageOps
    G = doc(); r = G.get(str(i)); 
    if not r or r["k"] != "rap" or r.get("xoa"): raise ValueError("Không thấy nhật ký này")
    B = sorted((b for b in G.values() if b["k"] == "buoi" and b.get("rap") == r["id"] and not b.get("xoa")), key=lambda b: (b["ngay"], b["sua"])); L = [os.path.join(ANH, a) for b in B for a in b["anh"] if os.path.isfile(os.path.join(ANH, a))]; nhat = ""
    if r.get("bst"):
        try: t = bst.trang(bst.tm(r["bst"]), False); nhat = t.get("nhat", ""); bia = os.path.join(ROOT, t["bia"]) if t["bia"] else None
        except ValueError: bia = None
        if bia: L.insert(0, bia)
        elif len(L) > 2: L.insert(0, L.pop())
    elif len(L) > 2: L.insert(0, L.pop())                         # chua co anh album: tam cuoi cung (gan xong nhat) lam mo dau va ket
    if len(L) < 3: raise ValueError("Cần ít nhất 3 tấm ảnh trong nhật ký này mới dựng được clip")
    od = os.path.join(ROOT, "_work", "rap_clip", r["id"]); os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):
        if re.fullmatch(r"\d\d_buoc\.jpg", f): os.remove(os.path.join(od, f))
    for n, p in enumerate(L[:40], 1): im = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); im.thumbnail((2400, 2400)); im.save(os.path.join(od, "%02d_buoc.jpg" % n), quality=93)
    return {"tm": os.path.relpath(od, ROOT).replace("\\", "/"), "so": min(len(L), 40), "ten": r["ten"], "nhat": nhat}
def luu_trang(ten, ds):
    od = os.path.join(ROOT, "ket qua", "nhat ky rap"); os.makedirs(od, exist_ok=True); ra = []; g = _ten_tep(ten); n = 1
    while os.path.exists(os.path.join(od, "%s%s_1.jpg" % (g, "" if n == 1 else " (%d)" % n))): n += 1
    for i, x in enumerate(ds[:40], 1):
        b = base64.b64decode(str(x).split(",", 1)[-1])
        if b[:2] != b"\xff\xd8": raise ValueError("Trang không phải ảnh JPG")
        p = os.path.join(od, "%s%s_%d.jpg" % (g, "" if n == 1 else " (%d)" % n, i)); open(p, "wb").write(b); ra.append(os.path.relpath(p, ROOT).replace("\\", "/"))
    return {"p": ra}
def lam_may(d):
    """viec chi phan mem tren may tinh duoc goi (dien thoai qua Wi-Fi chi goi duoc lam())"""
    v = d.get("op")
    if v == "anh_clip": return anh_clip(d.get("id"))
    if v == "luu_trang": return luu_trang(d.get("ten"), d.get("ds") or [])
    return lam(d)
def lam(d):
    v = d.get("op")
    if v == "dong_bo": return dong_bo(d)
    if v == "ban": return {"ban": ban()}
    if v == "anh": return nhan_anh(d.get("ten"), d.get("du_lieu"))
    raise ValueError("không có việc này")
