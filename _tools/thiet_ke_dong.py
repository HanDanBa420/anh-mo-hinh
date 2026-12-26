# -*- coding: utf-8 -*-
"""THIET KE DONG: ban thiet ke -> clip ngan theo nhip nhac. Trinh duyet (thiet_ke_dong.js) tu ve tung khung nen xem truoc = clip xuat ra;
may chu chi do nhip, gom khung JPEG vao _work/thiet_ke/dong_<ma>.mjpeg roi ghep nhac.
  python thiet_ke_dong.py nhip <bai|ngau_nhien> <dai> [tu]      python thiet_ke_dong.py ghep <viec.json>"""
import glob, json, os, re, subprocess, sys, time
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); TAM = os.path.join(ROOT, "_work", "thiet_ke")


# ---- phan chay trong may chu (chi thu vien co san) ----
def _tam(ma):
    if not re.match(r"^\d{6,20}$", str(ma)): raise ValueError("mã không đúng")
    return os.path.join(TAM, "dong_%s.mjpeg" % ma)
def _goi(PY, env, *a):
    r = subprocess.run([PY, os.path.abspath(__file__)] + list(a), cwd=TOOLS, env=env, capture_output=True, timeout=900, creationflags=0x08000000)
    t = r.stdout.decode("utf-8", "replace"); m = re.search(r"^KQ(.*)$", t, re.M)
    if not m: raise RuntimeError((t + r.stderr.decode("utf-8", "replace"))[-900:])
    return json.loads(m.group(1))
def lam(d, PY, env):
    op = d.get("op")
    if op == "nhip":
        x = ["nhip", str(d.get("nhac") or "ngau_nhien"), str(float(d.get("dai") or 10))] + ([str(float(d["tu"]))] if d.get("tu") is not None else [])
        try: return _goi(PY, env, *x)
        except Exception as e: print("Thiet ke dong, do nhip loi, thu lai:", str(e)[-600:], flush=True); time.sleep(.5); return _goi(PY, env, *x)
    if op == "bat_dau":
        os.makedirs(TAM, exist_ok=True)
        for f in glob.glob(os.path.join(TAM, "dong_*")):
            if time.time() - os.path.getmtime(f) > 1800: os.remove(f)
        ma = str(int(time.time() * 1000)); open(_tam(ma), "wb").close(); return {"ma": ma}
    if op == "huy":
        if os.path.isfile(_tam(d.get("ma"))): os.remove(_tam(d.get("ma")))
        return {"ok": True}
    if op == "xong":
        v = _tam(d.get("ma"))[:-6] + ".json"
        with open(v, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        try: return _goi(PY, env, "ghep", v)
        finally:
            for p in (v, _tam(d["ma"])):
                if os.path.isfile(p): os.remove(p)
    return {"loi": "không rõ việc"}
def khung(ma, b):
    p = _tam(ma)
    if not os.path.isfile(p): return {"loi": "việc này đã dừng"}
    with open(p, "ab") as f: f.write(b)
    return {"ok": True}


# ---- phan chay rieng ----
def nhip(bai, dai, tu=None):
    import numpy as np, beat as B, clip_edit as CE
    m = CE.tim_nhac(bai, int(time.time() * 10) % 99991, dai); i = B.analyze(m); dai = min(dai, i["dur"] - .3)
    if tu is None: st = B.best_window(i, dai); st = float(st[0] if isinstance(st, (tuple, list)) else st)
    else: st = tu
    st = max(0.0, min(st, i["dur"] - dai - .1)); g = B.grid(i, st, dai)
    if g is None: b, dn, T = np.arange(0, dai, .5), np.arange(int(dai / .5) + 1) % 4 == 0, .5
    else: b, dn, T = np.asarray(g[0], float), np.asarray(g[1], bool), float(g[2])
    k = [j for j in range(len(b)) if 0 <= b[j] < dai]
    return {"nhac": os.path.basename(m), "tu": round(st, 3), "dai": round(dai, 2), "beat": [round(float(b[j]), 3) for j in k], "manh": [bool(dn[j]) if j < len(dn) else False for j in k], "T": round(T, 4)}
def ghep(v):
    import clip_edit as CE, clip_fx as CF, kiem_tra as KT, bia_caption as BC, video_nho as VN, unicodedata
    d = json.load(open(v, encoding="utf-8")); en = unicodedata.normalize("NFC", d.get("ten") or "").strip() or "THIET KE"; os.makedirs(VN.RA, exist_ok=True)
    kd = "".join(c for c in unicodedata.normalize("NFD", en.replace("Đ", "D").replace("đ", "d")) if not unicodedata.combining(c))
    goc = (re.sub(r"[^A-Za-z0-9]+", "_", kd).strip("_")[:50] or "THIET_KE") + "_dong"; ra = os.path.join(VN.RA, goc + ".mp4"); n = 2
    while os.path.exists(ra): ra = os.path.join(VN.RA, "%s_%d.mp4" % (goc, n)); n += 1
    wav = ra[:-4] + "_tam.wav"; dai = float(d["dai"]); m = CE.tim_nhac(d["nhac"]); CE.build_audio({"fade_nhac": [.3, 1.0]}, m, float(d["tu"]), dai, [], wav)
    r = subprocess.run([CF.ff, "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(int(d.get("fps") or 30)), "-i", _tam(d["ma"]), "-i", wav, "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p",
                        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", ra], capture_output=True)
    os.remove(wav)
    if r.returncode or not os.path.isfile(ra): raise SystemExit("LOI ffmpeg " + r.stderr.decode("utf-8", "replace")[-500:])
    KT.main(ra); kn = ra[:-4] + "_khong_nhac.mp4"
    if not os.path.isfile(kn): subprocess.run([CF.ff, "-y", "-loglevel", "error", "-i", ra, "-an", "-c:v", "copy", kn])      # buoc kiem tra truc trac thi van co ban khong nhac
    if d.get("bia"):
        import base64; open(ra[:-4] + "_bia.jpg", "wb").write(base64.b64decode(d["bia"].split(",", 1)[1]))
    BC.sau_dung({"tieu_de": en, "tieu_de_nhat": d.get("nhat") or "", "anh_bia": False}, ra, nhac_src=m)
    return {"p": os.path.relpath(ra, ROOT).replace("\\", "/")}
if __name__ == "__main__":
    a = sys.argv[1:]; k = nhip(a[1], float(a[2]), float(a[3]) if len(a) > 3 else None) if a[0] == "nhip" else ghep(a[1]); print("KQ" + json.dumps(k, ensure_ascii=False), flush=True)
