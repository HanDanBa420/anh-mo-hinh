# -*- coding: utf-8 -*-
"""Album bo suu tap (2026-12-25): moi mo hinh 1 thu muc 'bo suu tap/<ten>/' gom ban sao anh, video (lien ket cung, khong ton them cho) va _thong_tin.json.
Xoa/doi anh goc trong 'anh lam edit' khong anh huong album."""
import os, re, json, time, shutil, hashlib, threading, unicodedata
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); GOC = os.path.join(ROOT, "bo suu tap"); VIDEO = os.path.join(ROOT, "ket qua", "video"); KHOA = threading.RLock()
ANH = (".jpg", ".jpeg", ".png", ".webp"); CLIP = (".mp4", ".mov", ".webm"); O = ("ten", "nhat", "loai", "the", "ghi")
td = lambda p: os.path.relpath(p, ROOT).replace("\\", "/")
def tm(i):
    p = os.path.join(GOC, os.path.basename(str(i or ""))); 
    if not i or os.path.basename(str(i)) != str(i) or str(i).startswith(".") or not os.path.isfile(os.path.join(p, "_thong_tin.json")): raise ValueError("Không thấy trang này trong bộ sưu tập")
    return p
def doc(p): return json.load(open(os.path.join(p, "_thong_tin.json"), encoding="utf-8"))
def ghi(p, d):
    t = os.path.join(p, "_thong_tin.json.tam")
    with open(t, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(t, os.path.join(p, "_thong_tin.json"))
def ngay_chup(p):
    try:
        from PIL import Image
        e = Image.open(p).getexif(); s = e.get_ifd(0x8769).get(36867) or e.get(306); return time.mktime(time.strptime(str(s)[:19], "%Y:%m:%d %H:%M:%S"))
    except Exception: return None
def trang(p, het=True):
    d = doc(p); fs = [f for f in os.listdir(p) if f.lower().endswith(ANH + CLIP) and not f.startswith((".", "_"))]; tt = {f: i for i, f in enumerate(d.get("thu_tu", []))}; fs.sort(key=lambda f: (tt.get(f, 1e9), f))
    a = [f for f in fs if f.lower().endswith(ANH)]; v = [f for f in fs if f.lower().endswith(CLIP)]; bia = d.get("bia") if d.get("bia") in a else (a[0] if a else None); st = lambda f: os.stat(os.path.join(p, f))
    r = {k: d.get(k, "") for k in O}; r.update(id=os.path.basename(p), tao=d.get("tao", 0), so_anh=len(a), so_video=len(v), bia=td(os.path.join(p, bia)) if bia else None, bia_v="%d" % st(bia).st_size if bia else "", tu=d.get("chup_tu"), den=d.get("chup_den"))
    if het: r.update(anh=[{"f": f, "p": td(os.path.join(p, f)), "v": "%d" % st(f).st_size} for f in a], video=[{"f": f, "p": td(os.path.join(p, f))} for f in v])
    return r
def ds():
    r = []
    for f in os.listdir(GOC) if os.path.isdir(GOC) else []:
        p = os.path.join(GOC, f)
        if os.path.isfile(os.path.join(p, "_thong_tin.json")):
            try: r.append(trang(p, False))
            except Exception: pass
    return sorted(r, key=lambda x: -x["tao"])
def goi_y(ten):
    """video da dung co ten bat dau bang ten mo hinh (TACTICAL MAID -> TACTICAL_MAID_20s...)"""
    k = re.sub(r"[^A-Z0-9]+", "_", unicodedata.normalize("NFKD", ten.upper()).encode("ascii", "ignore").decode()).strip("_")
    if len(k) < 2 or not os.path.isdir(VIDEO): return []
    L = [f for f in os.listdir(VIDEO) if f.lower().endswith(".mp4") and re.match(re.escape(k) + r"(_|\.)", f, re.I) and not re.search(r"_(khong_nhac|nhe|NHAP)\.mp4$", f) and not re.match(r"(DEMO|TEST)_", f)]
    return [{"p": td(os.path.join(VIDEO, f)), "f": f, "bia": td(os.path.join(VIDEO, f[:-4] + "_bia.jpg")) if os.path.isfile(os.path.join(VIDEO, f[:-4] + "_bia.jpg")) else None} for f in sorted(L, key=lambda f: -os.path.getmtime(os.path.join(VIDEO, f)))]
def them(p, tep):
    d = doc(p); co = {(os.path.getsize(os.path.join(p, f)), f): 1 for f in os.listdir(p)}; bam = lambda x: hashlib.sha256(open(x, "rb").read()).digest(); moi = 0
    for t in tep:
        g = os.path.abspath(os.path.join(ROOT, t))
        if os.path.commonpath([g, ROOT]) != ROOT or not os.path.isfile(g) or not g.lower().endswith(ANH + CLIP): continue
        n = os.path.getsize(g); trung = [f for (s, f) in co if s == n and f.lower().endswith(ANH + CLIP)]
        if any(os.path.samefile(g, os.path.join(p, f)) or bam(g) == bam(os.path.join(p, f)) for f in trung): continue
        st, e = os.path.splitext(os.path.basename(g)); st = st.lstrip("._")[:80] or "anh"; ra = os.path.join(p, st + e); i = 2
        while os.path.exists(ra): ra = os.path.join(p, "%s_%d%s" % (st, i, e)); i += 1
        if e.lower() in CLIP:
            try: os.link(g, ra)
            except OSError: shutil.copy2(g, ra)
        else: shutil.copy2(g, ra)
        moi += 1; co[(n, os.path.basename(ra))] = 1; d.setdefault("thu_tu", []).append(os.path.basename(ra)); c = ngay_chup(ra) if e.lower() not in CLIP else None
        if c: d["chup_tu"] = min(d.get("chup_tu") or c, c); d["chup_den"] = max(d.get("chup_den") or c, c)
    ghi(p, d); return moi
def lenh(d, thung_rac):
    v = d.get("viec")
    with KHOA:
        if v == "luu":
            x = {k: unicodedata.normalize("NFC", str(d.get(k) or "")).strip()[:4000 if k in ("the", "ghi") else 80] for k in O}
            if not x["ten"]: raise ValueError("Điền tên mô hình trước đã")
            if d.get("id"): p = tm(d["id"]); y = doc(p); y.update(x)
            else:
                st = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", x["ten"]).strip(" .")[:60] or "mo hinh"; p = os.path.join(GOC, st); i = 2
                if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", st): p += "_"
                while os.path.exists(p): p = os.path.join(GOC, "%s %d" % (st, i)); i += 1
                os.makedirs(p); y = dict(x, tao=time.time(), thu_tu=[])
            ghi(p, y); return trang(p)
        if v == "them": p = tm(d.get("id")); n = them(p, d.get("tep") or []); return dict(trang(p), moi=n)
        if v == "bia": p = tm(d.get("id")); y = doc(p); y["bia"] = os.path.basename(d.get("f", "")); ghi(p, y); return trang(p)
        if v == "bo":
            p = tm(d.get("id")); f = os.path.join(p, os.path.basename(d.get("f", "")))
            if not f.lower().endswith(ANH + CLIP) or not os.path.isfile(f): raise ValueError("Không thấy tệp")
            thung_rac([f]); return trang(p)
        if v == "xoa": thung_rac([tm(d.get("id"))]); return {"ok": True}
    raise ValueError("không có việc này")
