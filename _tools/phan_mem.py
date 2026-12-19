"""Phan mem chay local (2026-12-20): trang web tren may de dung video, rua RAW, tach nen / xoa vat, quan ly nhac.
Chay: python _tools/phan_mem.py  (hoac nhap dup mo_phan_mem.bat) -> mo http://127.0.0.1:8765
Chi dung thu vien co san cua Python; cac viec nang goi lai cac cong cu trong _tools (beat_edit2, rua_raw, tach_nen, xoa_vat)."""
import os, sys, json, re, csv, glob, time, threading, subprocess, webbrowser, mimetypes, io, importlib.util
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
PY = sys.executable
PORT = int(os.environ.get("PORT_PHAN_MEM", 8765))
EXT_ANH = (".jpg", ".jpeg", ".png", ".webp")
DIRS = {"video": os.path.join(ROOT, "ket qua", "video"), "raw": os.path.join(ROOT, "ket qua", "raw"),
        "tach_nen": os.path.join(ROOT, "ket qua", "tach nen"), "xoa_vat": os.path.join(ROOT, "ket qua", "xoa vat"),
        "nhac": os.path.join(ROOT, "nhac"), "anh": os.path.join(ROOT, "anh lam edit")}
GOI = {"numpy": "numpy", "PIL": "pillow", "cv2": "opencv-python-headless", "rawpy": "rawpy",
       "imageio_ffmpeg": "imageio-ffmpeg", "onnxruntime": "onnxruntime"}
CAN_GOI = {"dung": ["numpy", "PIL", "cv2", "imageio_ffmpeg"], "raw": ["numpy", "PIL", "cv2", "rawpy"],
           "tach_nen": ["numpy", "PIL", "cv2", "onnxruntime"], "xoa_vat": ["numpy", "PIL", "cv2", "onnxruntime"]}

JOBS, LOCK = {}, threading.Lock()
DU_PHONG = os.path.join(TOOLS, "_du_phong")   # imageio_ffmpeg du phong (dung ffmpeg co san) khi chua cai goi


def thieu_goi():
    th = [m for m in GOI if importlib.util.find_spec(m) is None]
    if "imageio_ffmpeg" in th:
        sys.path.append(DU_PHONG)
        try:
            __import__("imageio_ffmpeg").get_ffmpeg_exe()
            th.remove("imageio_ffmpeg")
        except Exception:
            pass
    return th


def trong_root(p):
    p = os.path.abspath(p)
    return p if os.path.commonpath([p, ROOT]) == ROOT else None


# ---------------------------------------------------------------- viec chay nen
def chay(loai, cmd, env_them=None, ra_dir=None, ra_file=None):
    jid = "%s_%d" % (loai, int(time.time() * 1000))
    job = {"id": jid, "loai": loai, "trang_thai": "dang_chay", "log": "", "ket_qua": [], "bat_dau": time.time()}
    with LOCK:
        JOBS[jid] = job
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **(env_them or {}))
    env["PYTHONPATH"] = os.pathsep.join(x for x in (env.get("PYTHONPATH"), DU_PHONG) if x)

    def run():
        try:
            p = subprocess.Popen(cmd, cwd=TOOLS, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            job["pid"] = p.pid
            for line in io.TextIOWrapper(p.stdout, encoding="utf-8", errors="replace"):
                job["log"] = (job["log"] + line)[-20000:]
            p.wait()
            kq = []
            if ra_file and os.path.isfile(ra_file):
                kq.append(ra_file)
            if ra_dir and os.path.isdir(ra_dir):
                kq += sorted((os.path.join(ra_dir, f) for f in os.listdir(ra_dir)
                              if os.path.getmtime(os.path.join(ra_dir, f)) >= job["bat_dau"] - 1
                              and f.lower().endswith((".jpg", ".png", ".mp4"))), key=os.path.getmtime)
            job["ket_qua"] = [os.path.relpath(k, ROOT) for k in kq]
            job["trang_thai"] = "xong" if p.returncode == 0 else "loi"
        except Exception as e:
            job["log"] += "\nLOI: %s" % e
            job["trang_thai"] = "loi"
    threading.Thread(target=run, daemon=True).start()
    return jid


# ---------------------------------------------------------------- du lieu
def ds_anh(thu_muc):
    from PIL import Image, ImageOps
    out = []
    for f in sorted(os.listdir(thu_muc)):
        fp = os.path.join(thu_muc, f)
        low = f.lower()
        if low.endswith(EXT_ANH):
            try:
                w, h = ImageOps.exif_transpose(Image.open(fp)).size
            except Exception:
                continue
            out.append({"file": f, "w": w, "h": h, "doc": h >= w, "p": os.path.relpath(fp, ROOT)})
        elif low.endswith(".dng"):
            out.append({"file": f, "raw": True, "p": os.path.relpath(fp, ROOT)})
    return out


def ds_nhac():
    da_dung = {}
    for f in glob.glob(os.path.join(ROOT, "_work", "plan_*.json")):
        try:
            n = json.load(open(f, encoding="utf-8")).get("nhac") or ""
        except Exception:
            continue
        for k in re.findall(r"\d{15,}", n):
            da_dung[k] = da_dung.get(k, 0) + 1
    rows, co = [], set(os.listdir(DIRS["nhac"]))
    csvp = os.path.join(DIRS["nhac"], "_danh_sach_nhac.csv")
    if os.path.isfile(csvp):
        for r in csv.DictReader(open(csvp, encoding="utf-8-sig")):
            if r.get("file") in co:
                m = re.search(r"\[(\d{15,})\]", r["file"])
                rows.append({"file": r["file"], "bpm": float(r.get("bpm") or 0), "dai": float(r.get("dai_giay") or 0),
                             "loai": r.get("loai", ""), "id": m.group(1) if m else "",
                             "da_dung": da_dung.get(m.group(1), 0) if m else 0})
    biet = {r["file"] for r in rows}
    for f in sorted(co - biet):
        if f.lower().endswith((".mp3", ".m4a", ".wav", ".mp4")):
            rows.append({"file": f, "bpm": 0, "dai": 0, "loai": "chua_do", "id": "", "da_dung": 0})
    return rows


def ds_video():
    d = DIRS["video"]
    fs = [f for f in os.listdir(d) if f.lower().endswith(".mp4") and "_khong_nhac" not in f] if os.path.isdir(d) else []
    fs.sort(key=lambda f: -os.path.getmtime(os.path.join(d, f)))
    return [{"file": f, "p": os.path.relpath(os.path.join(d, f), ROOT),
             "mb": round(os.path.getsize(os.path.join(d, f)) / 1e6, 1),
             "luc": time.strftime("%d/%m %H:%M", time.localtime(os.path.getmtime(os.path.join(d, f))))} for f in fs[:200]]


def ds_lut():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "preset", "LUT_*.cube"))):
        m = re.match(r"LUT_([A-Z]|T\d\d)_(.*)\.cube", os.path.basename(f))
        if m:
            out.append({"ma": m.group(1), "ten": m.group(2).replace("_", " ")})
    return out


# ---------------------------------------------------------------- tao plan dung video
def tao_plan(d):
    thu_muc = trong_root(os.path.join(ROOT, d.get("thu_muc") or "anh lam edit")) or DIRS["anh"]
    chon = d.get("anh") or [a["file"] for a in ds_anh(thu_muc) if a.get("doc")]
    if len(chon) < 2:
        raise ValueError("Can it nhat 2 anh")
    en = (d.get("tieu_de") or "MY GUNPLA").strip().upper()
    jp = (d.get("tieu_de_nhat") or "").strip()
    do_dai = float(d.get("do_dai") or 20)
    ten = re.sub(r"[^A-Za-z0-9]+", "_", en).strip("_") or "VIDEO"
    pc = d.get("phong_cach") or "tu_dong"
    ra = os.path.join(DIRS["video"], "%s_%ds_%s.mp4" % (ten, int(do_dai), time.strftime("%m%d_%H%M")))
    plan = {"thu_muc": thu_muc, "ra": ra, "anh": [{"file": f} for f in chon],
            "tieu_de": en, "phu_de": "", "kieu_tieu_de": "nhat_anh" if jp else "anh", "tieu_de_nhat": jp,
            "vien": "mong", "zoom_can": 1.7, "hieu_ung": [], "seed": int(time.time()) % 1000,
            "tu_do_mat": True, "lop_phu": True, "do_dai": do_dai, "so_kieu": 0, "ti_le_chuyen": 1.0,
            "chuyen_canh": "manh", "phong_cach": False if pc == "cu" else pc}
    if d.get("nhac"):
        plan["nhac"] = d["nhac"]
    else:
        plan["video_mau"] = os.path.join(ROOT, "mau video", "1 edit mo hinh", "SnapTik.Net_7655347721603255566.mp4")
    if d.get("lut"):
        plan["lut"] = d["lut"]
        plan["lut_do_manh"] = float(d.get("lut_do_manh") or 1)
    if do_dai <= 12:
        plan["so_lop_phu"] = 2
    if d.get("caption_tiktok"):
        plan["caption"] = {"tiktok": [x for x in d["caption_tiktok"].splitlines() if x.strip()], "douyin": []}
    p = os.path.join(ROOT, "_work", "plan_phan_mem_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    json.dump(plan, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p, ra


# ---------------------------------------------------------------- may chu
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _tep(self, fp):
        size = os.path.getsize(fp)
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        rg = self.headers.get("Range")
        a, b = 0, size - 1
        if rg and rg.startswith("bytes="):
            s, _, e = rg[6:].partition("-")
            a = int(s) if s else max(0, size - int(e))
            b = int(e) if (e and s) else size - 1
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (a, b, size))
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        with open(fp, "rb") as f:
            f.seek(a)
            left = b - a + 1
            try:
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                b = open(os.path.join(TOOLS, "phan_mem.html"), "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif u.path == "/api/trang_thai":
                th = thieu_goi()
                self._json({"python": PY, "root": ROOT, "thieu": th,
                            "lenh_cai": ('"%s" -m pip install --user ' % PY + " ".join(GOI[m] for m in th)) if th else "",
                            "can": CAN_GOI})
            elif u.path == "/api/anh":
                tm = trong_root(os.path.join(ROOT, q.get("thu_muc") or "anh lam edit"))
                if not tm or not os.path.isdir(tm):
                    return self._json({"loi": "Khong thay thu muc"}, 404)
                self._json({"thu_muc": os.path.relpath(tm, ROOT), "anh": ds_anh(tm)})
            elif u.path == "/api/thu_muc_con":
                tm = trong_root(os.path.join(ROOT, q.get("p") or ""))
                subs = sorted(f for f in os.listdir(tm) if os.path.isdir(os.path.join(tm, f)) and not f.startswith((".", "_")))
                self._json({"p": os.path.relpath(tm, ROOT), "con": subs})
            elif u.path == "/api/nhac":
                self._json(ds_nhac())
            elif u.path == "/api/video":
                self._json(ds_video())
            elif u.path == "/api/lut":
                self._json(ds_lut())
            elif u.path == "/api/viec":
                j = JOBS.get(q.get("id", ""))
                self._json(j or {"loi": "khong co"}, 200 if j else 404)
            elif u.path == "/api/viec_ds":
                self._json(sorted(({k: v for k, v in j.items() if k != "log"} for j in JOBS.values()),
                                  key=lambda j: -j["bat_dau"]))
            elif u.path == "/tep":
                fp = trong_root(os.path.join(ROOT, unquote(q.get("p", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "khong co tep"}, 404)
                self._tep(fp)
            elif u.path == "/anh_nho":
                fp = trong_root(os.path.join(ROOT, unquote(q.get("p", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "khong co tep"}, 404)
                from PIL import Image, ImageOps
                w = int(q.get("w", 320))
                cache = os.path.join(ROOT, "_work", "anh_nho")
                os.makedirs(cache, exist_ok=True)
                key = re.sub(r"[^A-Za-z0-9]+", "_", os.path.relpath(fp, ROOT))[-120:] + "_%d_%d.jpg" % (w, int(os.path.getmtime(fp)))
                cp = os.path.join(cache, key)
                if not os.path.isfile(cp):
                    im = ImageOps.exif_transpose(Image.open(fp)).convert("RGB")
                    im.thumbnail((w, w * 2))
                    im.save(cp, quality=85)
                self._tep(cp)
            else:
                self._json({"loi": "khong co"}, 404)
        except Exception as e:
            self._json({"loi": str(e)}, 500)

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        d = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
        try:
            if u.path == "/api/dung":
                plan, ra = tao_plan(d)
                jid = chay("dung", [PY, os.path.join(TOOLS, "beat_edit2.py"), plan], ra_file=ra)
                self._json({"id": jid, "plan": os.path.relpath(plan, ROOT)})
            elif u.path == "/api/raw":
                fs = [trong_root(os.path.join(ROOT, f)) for f in d.get("anh", [])]
                fs = [f for f in fs if f and f.lower().endswith(".dng")]
                if not fs:
                    return self._json({"loi": "Chon it nhat 1 file .dng"}, 400)
                keo = {"0": 0, "1": 0.15, "2": 0.25, "3": 0.40}[str(d.get("keo", 2))]
                net = {"0": 0, "1": 0.5, "2": 0.9, "3": 1.4}[str(d.get("net", 0))]
                nh = {"0": 0, "1": -1, "2": 1.2}[str(d.get("nhieu", 1))]
                su = {"0": 0, "1": 0.3, "2": 0.6, "3": 0.9}[str(d.get("suong", 2))]
                duoi = "_v2_keo%s_net%s_nhieu%s_suong%s" % (d.get("keo", 2), d.get("net", 0), d.get("nhieu", 1), d.get("suong", 2))
                env = {"KEO_SANG_TOI": str(keo), "LAM_NET": str(net), "KHU_NHIEU": str(nh), "KHU_SUONG": str(su), "DUOI": duoi}
                os.makedirs(DIRS["raw"], exist_ok=True)
                jid = chay("raw", [PY, os.path.join(TOOLS, "rua_raw.py"), DIRS["raw"]] + fs, env, ra_dir=DIRS["raw"])
                self._json({"id": jid})
            elif u.path == "/api/tach_nen":
                fs = [trong_root(os.path.join(ROOT, f)) for f in d.get("anh", [])]
                fs = [f for f in fs if f]
                if not fs:
                    return self._json({"loi": "Chon it nhat 1 anh"}, 400)
                cmd = [PY, os.path.join(TOOLS, "tach_nen.py")] + fs + (["--giu_de"] if d.get("giu_de") else [])
                self._json({"id": chay("tach_nen", cmd, ra_dir=DIRS["tach_nen"])})
            elif u.path == "/api/xoa_vat":
                fp = trong_root(os.path.join(ROOT, d.get("anh", "")))
                vung = d.get("vung") or []
                if not fp or not vung:
                    return self._json({"loi": "Chon 1 anh va ve it nhat 1 vung"}, 400)
                cmd = [PY, os.path.join(TOOLS, "xoa_vat.py"), fp]
                for v in vung:
                    cmd += ["--vung", ",".join("%.4f" % min(max(float(x), 0), 1) for x in v)]
                if d.get("khong_bao_ve"):
                    cmd.append("--khong_bao_ve")
                self._json({"id": chay("xoa_vat", cmd, ra_dir=DIRS["xoa_vat"])})
            elif u.path == "/api/dung_viec":
                j = JOBS.get(d.get("id", ""))
                if j and j.get("pid") and j["trang_thai"] == "dang_chay":
                    subprocess.call(["taskkill", "/PID", str(j["pid"]), "/T", "/F"],
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    j["trang_thai"] = "da_dung"
                self._json({"ok": True})
            elif u.path == "/api/mo_thu_muc":
                fp = trong_root(os.path.join(ROOT, d.get("p", "")))
                if fp:
                    os.startfile(fp if os.path.isdir(fp) else os.path.dirname(fp))
                self._json({"ok": bool(fp)})
            else:
                self._json({"loi": "khong co"}, 404)
        except Exception as e:
            self._json({"loi": str(e)}, 500)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    url = "http://127.0.0.1:%d" % PORT
    print("Phan mem dang chay:", url, "(dong cua so nay de tat)")
    th = thieu_goi()
    if th:
        print("Thieu goi:", ", ".join(th), "-> cai bang:")
        print('  "%s" -m pip install --user %s' % (PY, " ".join(GOI[m] for m in th)))
    if "--khong_mo" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
