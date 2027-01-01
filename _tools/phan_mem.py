"""Phan mem chay local (2026-12-20): trang web tren may de dung video, rua RAW, tach nen / xoa vat, cong cu anh, nhac.
Chay: python _tools/phan_mem.py  (hoac nhap dup mo_phan_mem.bat) -> mo http://127.0.0.1:8765
May chu chi dung thu vien co san cua Python; viec nang goi lai cac cong cu trong _tools (beat_edit2, rua_raw, tach_nen, ...).
Chi doc/ghi trong thu muc du an."""
import os, sys, json, re, csv, glob, time, threading, subprocess, webbrowser, mimetypes, io, importlib.util
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
PY = sys.executable
PORT = int(os.environ.get("PORT_PHAN_MEM", 8765))
EXT_ANH = (".jpg", ".jpeg", ".png", ".webp")
KQ = os.path.join(ROOT, "ket qua")
DIRS = {"video": os.path.join(KQ, "video"), "raw": os.path.join(KQ, "raw"), "tach_nen": os.path.join(KQ, "tach nen"),
        "xoa_vat": os.path.join(KQ, "xoa vat"), "nhac": os.path.join(ROOT, "nhac"), "anh": os.path.join(ROOT, "anh lam edit")}
# goi Python cac cong cu can (ten import -> ten pip)
GOI = {"numpy": "numpy", "PIL": "pillow", "cv2": "opencv-python-headless", "rawpy": "rawpy",
       "imageio_ffmpeg": "imageio-ffmpeg", "onnxruntime": "onnxruntime", "rembg": "rembg", "scipy": "scipy",
       "sklearn": "scikit-learn"}
CAN_GOI = {"Dựng video": ["numpy", "PIL", "cv2", "imageio_ffmpeg", "rembg"], "Rửa RAW": ["numpy", "PIL", "rawpy"],
           "Tách nền / Xóa vật": ["numpy", "PIL", "cv2", "onnxruntime", "rembg", "scipy"],
           "Học LUT từ mẫu": ["sklearn"]}
JOBS, LOCK = {}, threading.Lock()
KHOA_QT = threading.Lock()
def mau_an_toan(Q):                                     # anh mau phai nam trong du an
    m = Q.get("mau") or {}
    if m.get("p"):
        fp = trong_root(os.path.join(ROOT, str(m["p"])))
        m["p"] = fp if fp and os.path.isfile(fp) else ""


NHO_MP, KHOA_MP = {}, threading.Lock()          # xem truoc mau phim
DU_PHONG = os.path.join(TOOLS, "_du_phong")   # imageio_ffmpeg du phong (dung ffmpeg co san) khi chua cai goi
MAT_TAY = os.path.join(ROOT, "_work", "mat_tay.json")   # vi tri mat cham tay, luu lai cho lan sau
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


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


def tuong_doi(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def env_con(them=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **(them or {}))
    env["PYTHONPATH"] = os.pathsep.join(x for x in (env.get("PYTHONPATH"), DU_PHONG) if x)
    return env


# ---------------------------------------------------------------- viec chay nen
def chay(loai, cmds, env_them=None, ra_dir=None, ra_file=None, ten=""):
    """cmds: 1 lenh hoac danh sach lenh chay lan luot. Ket qua = file moi trong ra_dir (1 hoac nhieu thu muc)."""
    if cmds and isinstance(cmds[0], str):
        cmds = [cmds]
    jid = "%s_%d" % (loai, int(time.time() * 1000))
    job = {"id": jid, "loai": loai, "ten": ten, "trang_thai": "dang_chay", "log": "", "ket_qua": [], "bat_dau": time.time()}
    with LOCK:
        JOBS[jid] = job
    dirs = [ra_dir] if isinstance(ra_dir, str) else list(ra_dir or [])

    def chup():                       # anh chup thu muc ket qua: chi tinh file moi / vua doi, khong lan ket qua cua viec chay ngay truoc
        return {os.path.join(d, f): os.path.getmtime(os.path.join(d, f)) for d in dirs if os.path.isdir(d) for f in os.listdir(d)}
    truoc = chup()

    def run():
        rc = 0
        try:
            for cmd in cmds:
                if job["trang_thai"] != "dang_chay":
                    break
                p = subprocess.Popen(cmd, cwd=TOOLS, env=env_con(env_them), stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, creationflags=NO_WIN)
                job["pid"] = p.pid
                for line in io.TextIOWrapper(p.stdout, encoding="utf-8", errors="replace"):
                    job["log"] = (job["log"] + line)[-20000:]
                rc = p.wait()
                if rc:
                    break
            kq = [ra_file] if ra_file and os.path.isfile(ra_file) else []
            sau = chup()
            kq += sorted((f for f, t in sau.items() if truoc.get(f) != t and f.lower().endswith((".jpg", ".png", ".mp4", ".mp3", ".csv"))),
                         key=sau.get)
            job["ket_qua"] = [tuong_doi(k) for k in kq]
            if job["trang_thai"] == "dang_chay":
                job["trang_thai"] = "xong" if rc == 0 else "loi"
        except Exception as e:
            job["log"] += "\nLOI: %s" % e
            job["trang_thai"] = "loi"
    threading.Thread(target=run, daemon=True).start()
    return jid


# ---------------------------------------------------------------- du lieu
EXT_CLIP = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".3gp", ".webm")
_CLIP_TT = {}


def ff_exe():
    try:
        return __import__("imageio_ffmpeg").get_ffmpeg_exe()
    except Exception:
        if DU_PHONG not in sys.path:
            sys.path.append(DU_PHONG)
        return __import__("imageio_ffmpeg").get_ffmpeg_exe()


def thong_tin_clip(fp):
    """(rong, cao, giay) cua clip - doc tu 'ffmpeg -i' (tinh ca xoay doc cua dien thoai). Cache theo gio sua + dung luong."""
    st = os.stat(fp)
    k = (fp, int(st.st_mtime), st.st_size)
    if k not in _CLIP_TT:
        r = subprocess.run([ff_exe(), "-hide_banner", "-i", fp], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", creationflags=NO_WIN, stdin=subprocess.DEVNULL)
        e = r.stderr
        m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", e)
        w, h = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        rot = re.search(r"rotat\w*\s*(?:of|:)?\s*(-?\d+(?:\.\d+)?)", e)
        if rot and abs(abs(float(rot.group(1))) - 90) < 1:
            w, h = h, w
        d = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", e)
        dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0.0
        _CLIP_TT[k] = (w, h, round(dur, 1))
    return _CLIP_TT[k]


# ---- don bo nho tam (2026-12-21): chi nhung thu tao lai duoc, dua vao Thung rac (khoi phuc duoc)
NHOM_DON = [
    ("anh_nho", "Ảnh nhỏ xem trước", "Tự tạo lại khi mở thư mục.", ["_work/anh_nho"], None, True),
    ("clip_prep", "Clip đã sơ chế (chống rung, cắt dọc)", "Lần dựng sau sơ chế lại, mỗi clip mất thêm vài giây.", ["_work/clip_prep", "_work/prep"], None, True),
    ("nen_cache", "Ảnh đã đổi nền", "Chỉ cần khi dựng có đổi nền; tạo lại khi cần.", ["_work/nen_cache"], None, True),
    ("mat_na_chu", "Mặt nạ mô hình (dùng chung)", "Poster, truyện tranh, thẻ bài, chèn chữ… lần sau phải tách lại, khoảng 20 giây mỗi ảnh. Rất nhẹ, nên giữ.", ["_work/mat_na_chung", "_work/mat_na_chu", "_work/mat_na_poster"], None, False),
    ("thu_cu", "Đồ thử nghiệm cũ", "Ảnh, video, dữ liệu Claude tạo ra lúc thử công cụ, giờ không công cụ nào dùng nữa.",
     ["_work/" + x for x in ("sr_test", "prep_test", "raw_test", "test_clips", "text_test", "hoc_hau_ky", "o_maid", "rx_out", "tach_nen_khong_khe", "tach_nen_truoc",
                             "anh_dong_professional", "anh_dong_toc_bay_chop_mat", "anh_dong_toc_cam_chop_mat")], ("_work", r".*\.(npy|jpg|png|mp4|wav)$"), True),
    ("anh_3d", "Nền đã vẽ bù của Ảnh 3D", "Dựng lại cùng ảnh sẽ chậm thêm khoảng 10 giây.", ["_work/anh_3d"], None, True),
    ("net", "Ảnh đã làm nét AI", "Chỉ cần khi dựng có làm nét AI; tạo lại khi cần (khá lâu).", ["_work/net"], None, True),
    ("tach_nen", "Ô tách nền tạm", "Tách lại cùng ảnh sẽ chậm hơn. Ảnh đã tách trong 'ket qua/tach nen' KHÔNG bị xóa.", ["_work/tach_nen", "_work/tach_tay"], None, False),
    ("sao_luu", "Bản sao lưu công cụ cũ", "Bản chép tay trước mỗi lần sửa; lịch sử vẫn còn đủ trong git.", [],
     ("_work", r".*(backup|_truoc_|phan_mem_html_ban_).*\.(py|html)$"), True),
    ("nhap", "Video nháp (_NHAP)", "Bản dựng nháp 540x960.", [], ("ket qua/video", r".*_NHAP.*"), False),
    ("video_thu", "Video demo / thử (DEMO_, TEST_, _thu)", "Các video demo đánh số để chọn kiểu – xóa thì mất để xem lại.", [],
     ("ket qua/video", r"^(DEMO_|TEST_).*|.*_thu[_.].*"), False),
]


def _tep_nhom(n):
    out = []
    for d in n[3]:
        fp = os.path.join(ROOT, d)
        if os.path.isdir(fp):
            out += [os.path.join(fp, x) for x in os.listdir(fp)]
    if n[4]:
        fp = os.path.join(ROOT, n[4][0])
        if os.path.isdir(fp):
            for g in [fp] + ([os.path.join(fp, x) for x in ("demo", "nhap")] if n[4][0] == "ket qua/video" else []):
                out += [os.path.join(g, x) for x in (os.listdir(g) if os.path.isdir(g) else []) if re.match(n[4][1], x, re.I) and os.path.isfile(os.path.join(g, x))]
    return [x for x in out if trong_root(x)]


def _dung_luong(p):
    if os.path.isfile(p):
        return os.path.getsize(p)
    t = 0
    for a, _b, fs in os.walk(p):
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(a, f))
            except OSError:
                pass
    return t


def bo_nho():
    r = []
    for n in NHOM_DON:
        fs = _tep_nhom(n)
        r.append({"key": n[0], "ten": n[1], "mo_ta": n[2], "so": len(fs), "byte": sum(_dung_luong(x) for x in fs), "mac_dinh": n[5],
                  "vi_du": [os.path.basename(x) for x in fs[:6]]})
    return r


SAN_PHAM = {"poster": ["poster", "thiet ke"], "truyen": ["truyen tranh"], "the": ["sang tao"], "anh": ["chinh anh", "xoa vat", "tach nen", "hau ky", "bo cuc", "ghep net", "nhat ky rap", "lam net", "spotlight", "doi nen", "chen chu"], "raw": ["raw"]}


def san_pham(loai, toi_da=300):
    """anh / PDF da lam trong 'ket qua', moi nhat truoc (video co danh sach rieng)"""
    r = []
    for l in ([loai] if loai in SAN_PHAM else SAN_PHAM):
        for tm in SAN_PHAM[l]:
            goc = os.path.join(KQ, tm)
            for d, con, fs in os.walk(goc):
                if d.count(os.sep) - goc.count(os.sep) >= 1:
                    con[:] = []
                for f in fs:
                    if f.lower().endswith((".jpg", ".jpeg", ".png", ".pdf")) and not re.search(r"_(mat_na|xem|phan_tich|tat_ca|so_sanh)\w*\.(jpg|png)$", f, re.I):
                        p = os.path.join(d, f)
                        r.append({"p": tuong_doi(p), "f": f, "loai": l, "luc": os.path.getmtime(p), "v": "%d" % os.path.getmtime(p)})
                        if f.lower().endswith(".pdf"):
                            x = p[:-4] + "_xem.jpg"
                            r[-1]["xem"] = tuong_doi(x) if os.path.isfile(x) else None
    return sorted(r, key=lambda x: -x["luc"])[:toi_da]


def tep_video():
    """[(thu muc, ten)] video da dung: ngay trong 'ket qua/video' va cac ngan con (demo, nhap, highlight game)"""
    g = DIRS["video"]
    if not os.path.isdir(g):
        return []
    ds = [g] + [os.path.join(g, x) for x in sorted(os.listdir(g)) if os.path.isdir(os.path.join(g, x))]
    return [(d, f) for d in ds for f in os.listdir(d) if f.lower().endswith(".mp4") and not re.search("_khong_nhac|_khong_tieng|_nhe", f)]


def trang_nha():
    """thu vua lam gan day + anh moi trong thu muc lam viec"""
    v = tep_video()
    gan = [{"p": tuong_doi(os.path.join(d, f)), "f": f, "loai": "video", "luc": os.path.getmtime(os.path.join(d, f)), "xem": tuong_doi(os.path.join(d, f[:-4] + "_bia.jpg")) if os.path.isfile(os.path.join(d, f[:-4] + "_bia.jpg")) else None} for d, f in v] + san_pham("")
    a = []
    for g, con, fs in os.walk(DIRS["anh"]):
        a += [{"p": tuong_doi(os.path.join(g, f)), "f": f, "tm": tuong_doi(g), "luc": os.path.getmtime(os.path.join(g, f))} for f in fs if f.lower().endswith(EXT_ANH)]
    a.sort(key=lambda x: -x["luc"])
    return {"gan": sorted(gan, key=lambda x: -x["luc"])[:12], "anh": a[:10], "so_anh": len(a)}


def ban_may():
    """file ma may chu dang giu trong bo nho; doi thi phai mo lai phan mem (cac cong cu khac chay rieng, khong can)"""
    return [int(os.path.getmtime(os.path.join(TOOLS, f))) for f in ("phan_mem.py", "wifi_dt.py", "bst.py", "loi_bai.py", "thiet_ke.py", "thiet_ke_dong.py", "so_tay.py", "mau_video.py") if os.path.isfile(os.path.join(TOOLS, f))]


BAN_CHAY = ban_may()


def vao_thung_rac(paths):
    """Dua file/thu muc vao Thung rac cua Windows (khoi phuc duoc), khong xoa han."""
    import ctypes
    from ctypes import wintypes

    class SH(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                    ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL), ("hNameMappings", ctypes.c_void_p),
                    ("lpszProgressTitle", wintypes.LPCWSTR)]
    loi = 0
    for i in range(0, len(paths), 200):
        buf = ctypes.create_unicode_buffer("\0".join(os.path.abspath(x) for x in paths[i:i + 200]) + "\0\0")
        op = SH(None, 3, ctypes.cast(buf, ctypes.c_void_p), None, 0x40 | 0x10 | 0x04 | 0x400, False, None, None)
        loi += ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) != 0
    return loi


TU_MAY = os.path.join(ROOT, "anh lam edit", "lay tu may")
def nhan_tu_may(ten, dong, n):
    """anh / clip nguoi dung chon hoac keo tha tu cho khac trong may: chep vao 'anh lam edit/lay tu may' (khong ghi de, trung noi dung thi dung ban cu)"""
    import hashlib
    ten = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", ten or "").strip(" .")[-120:]
    goc, duoi = os.path.splitext(ten)
    if duoi.lower() not in EXT_ANH + EXT_CLIP + (".dng",):
        dong.read(min(n, 1 << 20))
        raise ValueError("Không dùng được loại tệp này (%s). Cần JPG, PNG, WebP, DNG hoặc video." % (duoi or ten))
    os.makedirs(TU_MAY, exist_ok=True)
    tam, h, con = os.path.join(TU_MAY, "_dang_chep_%s.tam" % os.urandom(4).hex()), hashlib.md5(), n
    try:
        with open(tam, "wb") as f:
            while con > 0:
                b = dong.read(min(con, 1 << 20))
                if not b:
                    raise ValueError("Tệp gửi chưa đủ, thử lại.")
                f.write(b); h.update(b); con -= len(b)
        p, k = os.path.join(TU_MAY, (goc or "anh") + duoi), 2
        while os.path.exists(p):
            if os.path.getsize(p) == n:
                with open(p, "rb") as f:
                    if hashlib.md5(f.read()).digest() == h.digest():
                        return p
            p, k = os.path.join(TU_MAY, "%s_%d%s" % (goc or "anh", k, duoi)), k + 1
        os.replace(tam, p)
        return p
    finally:
        if os.path.exists(tam):
            os.remove(tam)


def ds_anh(thu_muc):
    from PIL import Image, ImageOps
    out = []
    for f in sorted(os.listdir(thu_muc)):
        fp = os.path.join(thu_muc, f)
        low = f.lower()
        if low.endswith(EXT_ANH) and not low.endswith(("_mat_na.png",)):
            try:
                w, h = ImageOps.exif_transpose(Image.open(fp)).size
            except Exception:
                continue
            st = os.stat(fp)
            out.append({"file": f, "w": w, "h": h, "doc": h >= w, "p": tuong_doi(fp),
                        "v": "%d_%d" % (st.st_mtime, st.st_size)})
        elif low.endswith(".dng"):
            out.append({"file": f, "raw": True, "p": tuong_doi(fp)})
        elif low.endswith(EXT_CLIP):          # tron clip voi anh: clip = 1 canh (bo dung tu chong rung, cat doc)
            try:
                w, h, dur = thong_tin_clip(fp)
            except Exception:
                continue
            if dur < 0.5:
                continue
            st = os.stat(fp)
            out.append({"file": f, "w": w, "h": h, "doc": True, "ngang": w > h, "clip": True, "dai": dur, "p": tuong_doi(fp),
                        "v": "%d_%d" % (st.st_mtime, st.st_size)})
    return out


def ten_dep(f):
    """'tac gia - tieu de [id] (112 BPM, 34s).mp3' -> (tac gia, tieu de)."""
    b = re.sub(r"\.(mp3|m4a|wav|mp4)$", "", f, flags=re.I)
    b = re.sub(r"\s*\((\d+ BPM|LỜI NÓI)[^)]*\)\s*$", "", b)
    b = re.sub(r"\s*\[\d{10,}\]\s*", " ", b).strip()
    tg, _, td = b.partition(" - ")
    return (tg.strip(), td.strip()) if td else ("", tg.strip())


def ds_nhac():
    da_dung = {}
    for f in glob.glob(os.path.join(ROOT, "_work", "plan_*.json")):
        try:
            n = json.load(open(f, encoding="utf-8")).get("nhac") or ""
        except Exception:
            continue
        for k in re.findall(r"\d{15,}", n):
            da_dung[k] = da_dung.get(k, 0) + 1
    co = set(os.listdir(DIRS["nhac"]))
    info = {}
    csvp = os.path.join(DIRS["nhac"], "_danh_sach_nhac.csv")
    if os.path.isfile(csvp):
        for r in csv.DictReader(open(csvp, encoding="utf-8-sig")):
            info[r.get("file")] = r
    try:
        nhip = json.load(open(os.path.join(ROOT, "_work", "nhip_nhac.json"), encoding="utf-8"))
    except Exception:
        nhip = {}
    rows = []
    try:
        import loi_bai
        co_loi = {k: len(v.get("cau") or []) for k, v in loi_bai.doc().items()}
    except Exception:
        co_loi = {}
    for f in sorted(co):
        if not f.lower().endswith((".mp3", ".m4a", ".wav", ".mp4")):
            continue
        r = info.get(f, {})
        m = re.search(r"\[(\d{15,})\]", f)
        bpm = float(r.get("bpm") or 0)
        if not bpm:
            mb = re.search(r"\((\d+) BPM", f)
            bpm = float(mb.group(1)) if mb else 0
        dai = float(r.get("dai_giay") or 0)
        if not dai:
            md = re.search(r", (\d+)s\)", f)
            dai = float(md.group(1)) if md else 0
        tg, td = ten_dep(f)
        rows.append({"file": f, "tac_gia": tg, "ten": td, "bpm": bpm, "dai": dai,
                     "loai": r.get("loai", "") or ("loi_noi" if "LỜI NÓI" in f else ""), "id": m.group(1) if m else "",
                     "da_dung": da_dung.get(m.group(1), 0) if m else 0,
                     "moi": os.path.getmtime(os.path.join(DIRS["nhac"], f)),
                     "nhip": (nhip.get(f) or {}).get("muc", ""), "trung": (nhip.get(f) or {}).get("trung"), "ly": co_loi.get(loi_bai.khoa(f), 0) if co_loi else 0})
    return rows


def ds_video():
    fs = sorted(tep_video(), key=lambda x: -os.path.getmtime(os.path.join(*x)))
    return [{"file": f, "p": tuong_doi(os.path.join(d, f)),
             "mb": round(os.path.getsize(os.path.join(d, f)) / 1e6, 1),
             **thong_tin_video(f),
             "bia": os.path.isfile(os.path.join(d, f[:-4] + "_bia.jpg")),
             "caption": os.path.isfile(os.path.join(d, f[:-4] + "_caption.txt")),
             "du_an": os.path.isfile(os.path.join(DU_AN_VIDEO, f[:-4] + ".json")),
             "loai": "nhap" if "_NHAP" in f else ("demo" if os.path.basename(d) == "demo" or re.search(r"^(DEMO|TEST|MAU)_|_thu(_|\.|$)|_thu_", f) else "that"),
             "khong_nhac": os.path.isfile(os.path.join(d, f[:-4] + "_khong_nhac.mp4")),
             "luc": time.strftime("%d/%m %H:%M", time.localtime(os.path.getmtime(os.path.join(d, f))))} for d, f in fs[:300]]


NHAT_KY = os.path.join(ROOT, "_work", "nhat_ky_dang.json")      # {ten video: {ngay, kenh, xem, thich, giu, phong_cach, bpm, dai}}


def doc_nhat_ky():
    if not os.path.isfile(NHAT_KY):
        return {}
    return json.load(open(NHAT_KY, encoding="utf-8"))            # hong thi bao loi, khong ghi de mat so lieu


def thong_tin_video(f):
    """phong cach / BPM / do dai cua video, lay tu du an kem theo hoac ten file"""
    o = {}
    fp = os.path.join(DU_AN_VIDEO, f[:-4] + ".json")
    if os.path.isfile(fp):
        try:
            j = json.load(open(fp, encoding="utf-8")); tl = j.get("tl") or {}
            o = {"phong_cach": tl.get("phong_cach") or (j.get("form") or {}).get("d_pc") or "", "bpm": round(tl.get("bpm") or 0), "dai": round(tl.get("tong") or 0)}
        except Exception:
            pass
    if o.get("phong_cach") == "tu_dong":
        o["phong_cach"] = ""
    if not o.get("phong_cach"):
        m = re.search(r"(phonk|hanh_dong|cong_nghe|dien_anh|chill)", f)
        o["phong_cach"] = m.group(1) if m else ""
    if not o.get("dai"):
        m = re.search(r"_(\d+)s(_|\.)", f)
        o["dai"] = int(m.group(1)) if m else 0
    return o


def ghi_nhat_ky(d):
    f = os.path.basename(d.get("file") or "")
    if not f.lower().endswith(".mp4"):
        return {"loi": "Thiếu tên video."}
    with LOCK:
        nk = doc_nhat_ky()
        if d.get("xoa"):
            nk.pop(f, None)
        else:
            so = lambda k: max(0, float(str(d.get(k) or 0).replace(",", ".")))
            nk[f] = {**{k: v for k, v in thong_tin_video(f).items()}, "ngay": str(d.get("ngay") or "")[:10], "kenh": str(d.get("kenh") or "TikTok")[:20],
                     "xem": int(so("xem")), "thich": int(so("thich")), "giu": min(so("giu"), 600)}
            if d.get("phong_cach"):
                nk[f]["phong_cach"] = str(d["phong_cach"])[:20]
        json.dump(nk, open(NHAT_KY + ".tam", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(NHAT_KY + ".tam", NHAT_KY)
    return {"ok": True}


def ds_o_dia():
    """o dia co the sao luu (khac o chua du an), kem dung luong trong"""
    import shutil, ctypes
    ra = []
    for c in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        o = c + ":\\"
        if c == ROOT[0].upper() or ctypes.windll.kernel32.GetDriveTypeW(o) not in (2, 3) or not os.path.isdir(o):
            continue
        try:
            u = shutil.disk_usage(o)
        except OSError:
            continue
        dich = o + "Sao luu anh mo hinh"
        lc = os.path.join(dich, "_sao luu lan cuoi.txt")
        ra.append({"o": c, "trong": u.free, "dich": dich, "lan_cuoi": open(lc, encoding="utf-8").read().strip() if os.path.isfile(lc) else ""})
    return sorted(ra, key=lambda x: (not x["lan_cuoi"], x["o"] == "C", -x["trong"]))


def ds_lut():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "preset", "LUT_*.cube"))):
        m = re.match(r"LUT_([A-Z]|T\d\d)_(.*)\.cube", os.path.basename(f))
        if m:
            out.append({"ma": m.group(1), "ten": m.group(2).replace("_", " "), "file": os.path.basename(f)})
    return out


def dem_anh(paths):
    """(so anh/raw, so video, toi da 4 anh mau) trong danh sach duong dan."""
    n = v = 0
    mau = []
    for fp in paths:
        low = fp.lower()
        if low.endswith(EXT_ANH + (".dng",)) and not low.endswith("_mat_na.png"):
            n += 1
            if len(mau) < 4 and not low.endswith(".dng"):
                mau.append(tuong_doi(fp))
        elif low.endswith((".mp4", ".mov")):
            v += 1
    return n, v, mau


def thu_muc_con(tm):
    out = []
    for f in sorted(os.listdir(tm), key=lambda x: x.lower()):
        fp = os.path.join(tm, f)
        if not os.path.isdir(fp) or f.startswith((".", "_")) or f in ("__pycache__",):
            continue
        try:
            ds = [os.path.join(fp, x) for x in sorted(os.listdir(fp))]
        except OSError:
            continue
        n, v, mau = dem_anh(ds)
        out.append({"ten": f, "p": tuong_doi(fp), "so_anh": n, "so_video": v, "mau": mau,
                    "so_con": sum(1 for x in ds if os.path.isdir(x)),
                    "moi": os.path.getmtime(fp)})
    return out


DU_AN = os.path.join(ROOT, "_work", "du_an")
DU_AN_VIDEO = os.path.join(ROOT, "_work", "du_an_video")      # du an da dung ra tung video (nut "Sua tiep" o the Ket qua)


def luu_du_an(ten, du_lieu):
    os.makedirs(DU_AN, exist_ok=True)
    tu = ten.startswith("(tự lưu)")
    slug = "_tu_luu" if tu else (re.sub(r"[^\w\- ]+", "", ten, flags=re.U).strip().replace(" ", "_")[:60] or "du_an")
    fp = os.path.join(DU_AN, slug + ".json")
    json.dump({"ten": ten, "luc": time.strftime("%Y-%m-%d %H:%M"), "du_lieu": du_lieu},
              open(fp, "w", encoding="utf-8"), ensure_ascii=False)
    return {"ok": True, "file": os.path.basename(fp)}


def ds_du_an():
    out = []
    if not os.path.isdir(DU_AN):
        return out
    for f in os.listdir(DU_AN):
        if not f.endswith(".json"):
            continue
        try:
            j = json.load(open(os.path.join(DU_AN, f), encoding="utf-8"))
            d = j["du_lieu"]
            chon = [x for x in d.get("thu_tu", []) if x in set(d.get("chon", []))]
            out.append({"file": f, "ten": j["ten"], "luc": j["luc"], "thu_muc": d.get("thu_muc", ""), "so_anh": len(chon),
                        "co_tl": bool(d.get("tl")), "tu_luu": f == "_tu_luu.json",
                        "anh_dau": (d.get("thu_muc", "") + "/" + chon[0]) if chon else ""})
        except Exception:
            continue
    return sorted(out, key=lambda x: x["luc"], reverse=True)


def doc_mat_tay():
    try:
        return json.load(open(MAT_TAY, encoding="utf-8"))
    except Exception:
        return {}


# ---------------------------------------------------------------- tao plan dung video
def dung_phim(d):
    """3 kieu phim (anh tinh) o o Phong cach chuyen canh: chi chay khi nguoi dung tu chon"""
    tm = trong_root(os.path.join(ROOT, d.get("thu_muc") or "anh lam edit")) or DIRS["anh"]
    fs = [os.path.join(tm, os.path.basename(f)) for f in d.get("anh") or [] if not f.lower().endswith(EXT_CLIP)]
    fs = [f for f in fs if os.path.isfile(f)]
    if len(fs) < 3:
        raise ValueError("Kiểu phim cần ít nhất 3 ảnh (không tính clip), nên từ 6 ảnh trở lên.")
    k, xem, nhap, en = d["phong_cach"][5:], bool(d.get("xem")), bool(d.get("nhap")), (d.get("tieu_de") or "MY GUNPLA").strip().upper()
    lp, tp, jx = [os.path.join(ROOT, "_work", x) for x in ("phim_ds_dung.txt", "phim_thoai_dung.txt", "xem_phim.jpg")]
    open(lp, "w", encoding="utf-8").write("\n".join(fs[:16]))
    open(tp, "w", encoding="utf-8").write(str(d.get("thoai") or "")[:1500])
    ten = "%s_phim_%s_%s" % (re.sub(r"[^A-Za-z0-9]+", "_", en).strip("_")[:30] or "VIDEO", k, time.strftime("%m%d_%H%M%S"))
    cmd = [PY, os.path.join(TOOLS, "phim_tu.py"), "@" + lp, "--kieu", k, "--thoai", tp, "--tieu_de=" + en, "--nhat=" + (d.get("tieu_de_nhat") or "").strip(), "--tk=" + (d.get("tai_khoan") or "").strip(),
           "--nhac=" + (d.get("nhac") or "ngau_nhien"), "--dai", str(min(max(float(d.get("do_dai") or 16), 8), 30)), "--ra", ten]
    if d.get("nhac") not in (None, "", "ngau_nhien") and d.get("nhac_tu") not in (None, "", "tu_dong"):
        cmd += ["--tu", str(float(d["nhac_tu"]))]
    if xem:
        if os.path.isfile(jx):
            os.remove(jx)
        return chay("phim_xem", cmd + ["--khung", jx], ra_file=jx, ten="Xem thử kiểu phim")
    ra = os.path.join(DIRS["video"], ten + ("_NHAP" if nhap else "") + ".mp4")
    if isinstance(d.get("du_an"), dict):
        os.makedirs(DU_AN_VIDEO, exist_ok=True)
        json.dump(d["du_an"], open(os.path.join(DU_AN_VIDEO, os.path.splitext(os.path.basename(ra))[0] + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    return chay("dung", cmd + (["--nhap"] if nhap else []), ra_file=ra, ten="Dựng kiểu phim: " + en)


def tao_plan(d, xem_truoc=None):
    thu_muc = trong_root(os.path.join(ROOT, d.get("thu_muc") or "anh lam edit")) or DIRS["anh"]
    chon = d.get("anh") or [a["file"] for a in ds_anh(thu_muc) if a.get("doc")]
    if len(chon) < 2:
        raise ValueError("Cần ít nhất 2 ảnh")
    en = (d.get("tieu_de") or "MY GUNPLA").strip().upper()
    jp = (d.get("tieu_de_nhat") or "").strip()
    do_dai = float(d.get("do_dai") or 20)
    ten = re.sub(r"[^A-Za-z0-9]+", "_", en).strip("_") or "VIDEO"
    pc = d.get("phong_cach") or "tu_dong"
    if pc.startswith("phim_"):        # kieu phim dung bang phim_tu.py; o day chi con dung cho o Xem thu chu
        pc = "dien_anh"
    ra = os.path.join(DIRS["video"], "%s_%ds_%s.mp4" % (ten, int(do_dai), time.strftime("%m%d_%H%M")))
    mt = doc_mat_tay()
    anh = []
    for f in chon:
        q = {"file": f}
        m = (d.get("mat") or {}).get(f) or mt.get(tuong_doi(os.path.join(thu_muc, f)))
        if m:
            q.update(cx=round(float(m["cx"]), 3), cy=round(float(m["cy"]), 3), khoa=True)
        anh.append(q)
    if d.get("nhap"):
        ra = ra[:-4] + "_NHAP.mp4"
    plan = {"thu_muc": thu_muc, "ra": ra, "anh": anh, "nhap": bool(d.get("nhap")),
            "tieu_de": en, "phu_de": "", "kieu_tieu_de": "nhat_anh" if jp else "anh", "tieu_de_nhat": jp,
            "tai_khoan": (d.get("tai_khoan") or "").strip(), "chong_rung": d.get("chong_rung") or "vua", "fps": int(d["fps"]) if str(d.get("fps")) in ("30", "60") else None,
            "vien": "mong", "zoom_can": 1.7, "hieu_ung": [], "seed": int(d.get("seed") or time.time() % 1000),
            "tu_do_mat": True, "lop_phu": bool(d.get("lop_phu", True)), "do_dai": do_dai, "so_kieu": 0, "ti_le_chuyen": 1.0,
            "chuyen_canh": "manh", "phong_cach": False if pc == "cu" else pc}
    if tuong_doi(thu_muc).startswith("_work/rap_clip/"): plan["lap_toi_da"] = 1      # clip tu hop toi ke: moi anh 1 lan, dung thu tu buoi rap
    if d.get("nhac"):
        plan["nhac"] = d["nhac"]
        if d.get("nhac_tu") not in (None, "", "tu_dong"):
            plan["nhac_tu"] = float(d["nhac_tu"])
    else:
        plan["video_mau"] = os.path.join(ROOT, "mau video", "1 edit mo hinh", "SnapTik.Net_7655347721603255566.mp4")
    if d.get("mat_do") in ("day", "vua", "thua"):
        plan["mat_do"] = d["mat_do"]
    if d.get("lut"):
        plan["lut"] = d["lut"]
        plan["lut_do_manh"] = float(d.get("lut_do_manh") or 1)
    if d.get("chuyen_dong") in ("tat", "tat_ca", "zoom"):
        plan["chuyen_dong"] = {"tat": "dung_yen", "tat_ca": "tat_ca", "zoom": ["zoom_vao", "zoom_ra"]}[d["chuyen_dong"]]
    if do_dai <= 12:
        plan["so_lop_phu"] = 2
    if d.get("co_tieu_de"):
        plan["co_tieu_de"] = float(d["co_tieu_de"])
    if (d.get("lyric") or {}).get("cau"):
        plan["lyric"] = {"kieu": d["lyric"].get("kieu") or "bung", "cau": d["lyric"]["cau"], "co": float(d["lyric"].get("co") or 1),
                         "canh": d["lyric"].get("canh") if d["lyric"].get("canh") in ("giua", "cheo") else ""}
    if d.get("caption_tiktok"):
        plan["caption"] = {"tiktok": [x for x in d["caption_tiktok"].splitlines() if x.strip()], "douyin": []}
    # dong thoi gian chinh tay
    if d.get("diem_cat"):
        plan["diem_cat"] = [float(x) for x in d["diem_cat"]]
    if d.get("canh"):
        plan["canh"] = d["canh"]
        plan["lop_phu_canh"] = True
    if xem_truoc:
        plan["xem_truoc"] = xem_truoc
        plan["kiem_tra"] = False
    if d.get("xem_khung") is not None:         # ve 1 khung de xem nhanh (khong xuat video)
        plan["xem_khung"] = {"t": float(d["xem_khung"]), "ra": os.path.join(ROOT, "_work", "xem_khung.jpg")}
        plan["ra"] = os.path.join(ROOT, "_work", "xem_khung_khong_dung.mp4")
        xem_truoc = "xem_khung"
    tag = "xem_truoc" if xem_truoc else time.strftime("%Y%m%d_%H%M%S")
    p = os.path.join(ROOT, "_work", "plan_phan_mem_%s.json" % tag)
    json.dump(plan, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p, ra


def xem_truoc(d):
    out = os.path.join(ROOT, "_work", "dong_thoi_gian_phan_mem.json")
    if os.path.exists(out):
        os.remove(out)
    plan, _ = tao_plan(d, out)
    r = subprocess.run([PY, os.path.join(TOOLS, "beat_edit2.py"), plan], cwd=TOOLS, env=env_con(),
                       capture_output=True, timeout=900, creationflags=NO_WIN)
    log = (r.stdout + r.stderr).decode("utf-8", "replace")
    if r.returncode or not os.path.isfile(out):
        raise RuntimeError(log[-3000:] or "khong ro loi")
    tl = json.load(open(out, encoding="utf-8"))
    if tl.get("nhac") and trong_root(tl["nhac"]):
        tl["nhac_p"] = tuong_doi(tl["nhac"])
    tl["log"] = log[-3000:]
    return tl


_SONG = {}


def song_nhac(f, dai):
    """Song am (300 diem), beat, phach 1 va doan soi dong nhat cua 1 bai trong 'nhac' - de chon doan nhac tren phan mem."""
    fp = trong_root(os.path.join(ROOT, "nhac", f))
    if not fp or not os.path.isfile(fp):
        raise RuntimeError("không có bài này trong thư mục nhạc")
    k = (fp, os.path.getmtime(fp), round(float(dai), 1))
    if k not in _SONG:
        code = ("import sys,json; sys.path.insert(0,%r); import numpy as np, beat as B\n"
                "i=B.analyze(sys.argv[1]); d=float(sys.argv[2]); r=np.asarray(i['rms'],float); n=300\n"
                "e=[float(r[int(a*len(r)/n):max(int(a*len(r)/n)+1,int((a+1)*len(r)/n))].max()) for a in range(n)]; m=max(e) or 1\n"
                "print('KQ'+json.dumps({'dur':float(i['dur']),'bpm':float(i['bpm']),'env':[round(x/m,3) for x in e],"
                "'beat':[round(float(x),3) for x in i['beats']],'phach1':[bool(x) for x in i['downbeat']],'tot':float(B.best_window(i,d))}))") % TOOLS
        r = subprocess.run([PY, "-c", code, fp, str(dai)], cwd=TOOLS, env=env_con(), capture_output=True, timeout=300, creationflags=NO_WIN)
        m = re.search(r"^KQ(.*)$", r.stdout.decode("utf-8", "replace"), re.M)
        if not m:
            raise RuntimeError((r.stdout + r.stderr).decode("utf-8", "replace")[-1500:])
        _SONG[k] = json.loads(m.group(1))
    return _SONG[k]


def xem_khung(d):
    out = os.path.join(ROOT, "_work", "xem_khung.jpg")
    if os.path.exists(out):
        os.remove(out)
    plan, _ = tao_plan(d)
    r = subprocess.run([PY, os.path.join(TOOLS, "beat_edit2.py"), plan], cwd=TOOLS, env=env_con(),
                       capture_output=True, timeout=900, creationflags=NO_WIN)
    log = (r.stdout + r.stderr).decode("utf-8", "replace")
    if r.returncode or not os.path.isfile(out):
        raise RuntimeError(log[-3000:] or "khong ro loi")
    return {"p": tuong_doi(out), "v": int(time.time() * 1000)}


def dau_robot(fp):
    """dau robot tim ky (bo sung, an ten, day bay nho cao): [x, y dau, x, y giua than]. Anh chua tach mat ~20 giay"""
    code = ("import sys; sys.path.insert(0,%r); import json, numpy as np, truyen_tranh as T\n"
            "d=T.anh_vao(sys.argv[1]); m=d['m'][::8, ::8]>.5; ys,xs=np.nonzero(m); h,w=m.shape\n"
            "print('KQ'+json.dumps([round(float(v),3) for v in (d['z'][0], d['z'][1], xs.mean()/w if len(xs) else .5, ys.mean()/h if len(ys) else .5)]))") % TOOLS
    r = subprocess.run([PY, "-c", code, fp], cwd=TOOLS, env=env_con(), capture_output=True, timeout=300, creationflags=NO_WIN)
    m = re.search(r"^KQ(.*)$", r.stdout.decode("utf-8", "replace"), re.M)
    return json.loads(m.group(1)) if m else None


def do_mat(thu_muc, files):
    files = [f for f in files if not f.lower().endswith(EXT_CLIP)]
    code = ("import sys,json,os; sys.path.insert(0,%r); import face; d=sys.argv[1]; r={}\n"
            "for f in sys.argv[2:]:\n"
            "    try:\n        import chu_the; x=chu_the.diem_zoom(os.path.join(d,f)); r[f]=[x[0],x[1]]+(['ct'] if x[2]=='ct' else []) if x else None\n"
            "    except Exception as e: r[f]=None\n"
            "print('KQ'+json.dumps(r))") % TOOLS
    r = subprocess.run([PY, "-c", code, thu_muc] + files, cwd=TOOLS, env=env_con(), capture_output=True,
                       timeout=600, creationflags=NO_WIN)
    txt = r.stdout.decode("utf-8", "replace")
    m = re.search(r"^KQ(.*)$", txt, re.M)
    if not m:
        raise RuntimeError((txt + r.stderr.decode("utf-8", "replace"))[-2000:])
    return json.loads(m.group(1))


# ---------------------------------------------------------------- cong cu anh / nhac / video
def vung_sang(L):
    """vung phat sang tu trang web: chi giu so hop le"""
    so = lambda x: round(min(max(float(x), 0.), 1.), 5)
    ra = []
    for v in (L or [])[:60]:
        if v.get("k") == "da":
            P = [[[so(a), so(b)] for a, b in q[:3000]] for q in (v.get("v") or [])[:14] if len(q) > 2]
            if P:
                ra.append({"k": "da", "v": P, "ca": 1})
        elif v.get("k") in ("tron", "vuong", "co") and len(v.get("a") or []) == 4:
            ra.append({"k": v["k"], "a": [so(x) for x in v["a"]], "ca": 1 if v.get("ca") else 0})
            if v["k"] == "co" and v.get("p"):          # net co that (sua phan tach mo hinh)
                ra[-1].update(p=[[so(a), so(b)] for a, b in v["p"][:3000]], w=so(v.get("w") or .01))
        elif v.get("k") == "den" and len(v.get("a") or []) == 2:       # cho spotlight roi vao
            ra.append({"k": "den", "a": [so(x) for x in v["a"]]})
    return ra


def ghi_vung(L):
    """cac cho nguoi dung bam tren anh: dai qua nen gui cho cong cu qua file"""
    vf = os.path.join(ROOT, "_work", "phat_sang_%d.json" % int(time.time() * 1000))
    for cu in os.listdir(os.path.dirname(vf)):
        if re.match(r"phat_sang_\d+\.json$", cu) and time.time() - os.path.getmtime(os.path.join(ROOT, "_work", cu)) > 86400:
            os.remove(os.path.join(ROOT, "_work", cu))
    with open(vf, "w", encoding="utf-8") as h:
        json.dump(vung_sang(L), h)
    return vf


def ghi_chinh(tc):
    """vi tri mo hinh nguoi dung da keo tren anh xem truoc (nhom Sang tao)"""
    if not tc.get("chinh"):
        return []
    import xem_cc
    vf = ghi_vung([])
    with open(vf, "w", encoding="utf-8") as h:
        json.dump(xem_cc.chinh_sach(tc["chinh"]), h)
    return ["--chinh=" + vf]


def cong_cu(d):
    ten = d.get("cong_cu")
    tc = d.get("tuy_chon") or {}
    fs = [trong_root(os.path.join(ROOT, f)) for f in d.get("anh", [])]
    fs = [f for f in fs if f and os.path.isfile(f)]
    T = lambda s: os.path.join(TOOLS, s)
    cmds, ra = [], []
    import chinh_them, tu_dong
    them = json.dumps(chinh_them.sach(tc.get("them")))      # thanh Chinh them cua Doi nen, Spotlight, Vet
    if ten in ("lut", "bo_cuc", "spotlight", "phat_sang", "keo_vet", "doi_nen", "lam_net", "lr_so_sanh", "hoc_lut_demo") and not fs:
        raise ValueError("Chọn ít nhất 1 ảnh")
    if ten == "lut":
        od = os.path.join(KQ, "chinh anh")
        os.makedirs(od, exist_ok=True)
        for f in fs:
            st = os.path.splitext(os.path.basename(f))[0]
            cmds.append([PY, T("lut.py"), "ap", tc.get("lut", "A"), f,
                         os.path.join(od, "%s_LUT_%s_%s.jpg" % (st, tc.get("lut", "A"), str(tc.get("manh", 1)).replace(".", ""))),
                         str(tc.get("manh", 1))])
        ra = [od]
    elif ten == "bo_cuc":
        for f in fs:
            c = [PY, T("bo_cuc.py"), f, "--ti_le", tc.get("ti_le", "9:16"), "--vi_tri", tc.get("vi_tri", "tu_dong")]
            if str(tc.get("xoay", "")).strip():
                c += ["--xoay", str(float(tc["xoay"]))]
            if re.fullmatch(r"\d+(,\d+)*", str(tc.get("xuat") or "")) and f == fs[0]:
                c += ["--xuat", tc["xuat"]]
            cmds.append(c)
        ra = [os.path.join(KQ, "bo cuc")]
    elif ten == "spotlight":
        od = os.path.join(KQ, "spotlight")
        os.makedirs(od, exist_ok=True)
        for f in fs:
            st = os.path.splitext(os.path.basename(f))[0]
            cmds.append([PY, T("spotlight.py"), f, "chung", os.path.join(od, st + "_spotlight.jpg"),
                         "--mo", str(tc.get("mo", 0.3)), "--toi", str(tc.get("toi", 0.42)), "--them=" + them]
                        + (["--vung_file", ghi_vung(tc["vung"])] if f == fs[0] and tc.get("vung") else []))
        ra = [od]
    elif ten in ("phat_sang", "keo_vet"):
        vf = ""
        for f in fs:
            c = [PY, T("hau_ky.py"), ten, f]
            if ten == "phat_sang":
                if not vf:                      # danh sach vung (o tron, o vuong, mang bam chon) dai: gui qua file
                    vf = ghi_vung(tc.get("vung"))
                c += ["--vung_file", vf]
                if tc.get("mau"):
                    c += ["--mau", tc["mau"]]
                c += ["--manh", str(tc.get("manh", 1.0))]
            else:
                c += ["--goc", str(tc.get("goc", 0)), "--dai", str(tc.get("dai", 0.08)), "--them=" + them]
                if f == fs[0] and tc.get("vung"):       # cho bam sua chi dung cho anh dang xem (anh so 1)
                    c += ["--vung_file", ghi_vung(tc["vung"])]
            cmds.append(c)
        ra = [os.path.join(KQ, "hau ky")]
    elif ten == "doi_nen":
        for f in fs:
            cmds.append([PY, T("doi_nen.py"), f, "--nen", tu_dong.anh_nen(tc.get("nen")) or str(tc.get("nen") or "studio"), "--them=" + them]
                        + (["--vung_file", ghi_vung(tc["vung"])] if f == fs[0] and tc.get("vung") else []))
        ra = [os.path.join(KQ, "doi nen")]
    elif ten == "poster":
        if not fs:
            raise ValueError("Chọn 1 ảnh")
        mau = ",".join(x for x in str(tc.get("mau", "")).split(",") if x in list("123456"))
        if not mau:
            raise ValueError("Tích ít nhất 1 mẫu poster")
        for f in fs[:6]:
            c = [PY, T("poster.py"), f, "--tieu_de=" + str(tc.get("tieu_de", "")), "--nhat=" + str(tc.get("nhat", "")), "--phu=" + str(tc.get("phu", "")),
                 "--tk=" + str(tc.get("tk", "")), "--mau=" + mau, "--ti_le=" + ("3:4" if tc.get("ti_le") == "3:4" else "9:16")]
            if re.fullmatch(r"#[0-9a-fA-F]{6}", str(tc.get("mau_nhan", ""))):
                c.append("--mau_nhan=" + tc["mau_nhan"])
            c += ghi_chinh(tc)
            cmds.append(c)
        ra = [os.path.join(KQ, "poster")]
    elif ten == "truyen_tranh":
        if not fs:
            raise ValueError("Chọn ít nhất 1 ảnh")
        lp = os.path.join(ROOT, "_work", "truyen_tranh_loi.txt")
        with open(lp, "w", encoding="utf-8") as h:
            h.write(str(tc.get("loi") or "")[:12000])
        tap = str(tc.get("khung")) == "tap"
        cmds = [[PY, T("truyen_tranh.py")] + fs[:24 if tap else 6] + ["--loi=" + lp, "--khung=" + str(0 if tap else int(tc.get("khung") or 0)), "--tap=" + str(min(max(int(tc.get("so_tap") or 1), 1), 99) if tap else 0), "--tk=" + str(tc.get("tk") or "")[:40], "--tieu_de=" + str(tc.get("tieu_de") or "")[:60],
                "--kieu=" + (tc.get("kieu") if tc.get("kieu") in ("den_trang", "mot_mau", "mau") else "mot_mau")] + ghi_chinh(tc)]
        ra = [os.path.join(KQ, "truyen tranh")]
        if tc.get("video") and not tap:
            c = [PY, T("truyen_dong.py")] + [x for x in cmds[0][2:] if not x.startswith(("--tap=", "--tk="))]
            c = [x.replace("--tieu_de=", "--ten_truyen=", 1) if x.startswith("--tieu_de=") else x for x in c]
            cmds.append(c + ["--tieu_de=" + (str(tc.get("vid_en") or "").strip() or "MANGA"), "--nhat=" + str(tc.get("vid_nhat") or ""), "--tk=" + str(tc.get("tk") or ""), "--nhac=" + str(tc.get("nhac") or "ngau_nhien")])
            ra.append(DIRS["video"])
    elif ten in ("the_bai", "ban_ve", "doi_dau"):
        if len(fs) < (2 if ten == "doi_dau" else 1):
            raise ValueError("Chọn 2 ảnh, mỗi ảnh 1 mô hình" if ten == "doi_dau" else "Chọn ít nhất 1 ảnh")
        o = lambda k, n=300: "--%s=%s" % (k, str(tc.get(k) or "")[:n])
        c = [PY, T("sang_tao.py"), {"the_bai": "the", "ban_ve": "ban_ve", "doi_dau": "vs"}[ten]] + fs[:2 if ten == "doi_dau" else 18] + [o("ten", 600), o("loai", 40)]
        if ten == "the_bai":
            c += (["--in_a4"] if tc.get("in_a4") else []) + (["--video", o("vid_en"), o("vid_nhat"), o("nhac"), o("tk")] if tc.get("video") else []) + ["--kieu=" + ("khung" if tc.get("kieu") == "khung" else "tran")]
            c += [o("chi_so"), o("ky_nang", 3000), "--hang=%d" % min(max(int(tc.get("hang") or 5), 1), 5)]
        if ten == "ban_ve":
            c += [o("chu_thich"), "--cao=%.1f" % min(max(float(tc.get("cao") or 18), 1), 400)]
        cmds = [c + ghi_chinh(tc)]
        ra = [os.path.join(KQ, "sang tao"), DIRS["video"]]
    elif ten in ("ghep_net", "dong_tong"):
        if len(fs) < 2:
            raise ValueError("Chọn ít nhất 2 ảnh" + (" lấy nét khác chỗ" if ten == "ghep_net" else ": ảnh số 1 là ảnh chuẩn, các ảnh sau được chỉnh theo"))
        cmds = [[PY, T(ten + ".py")] + fs + (["--manh", str(float(tc.get("manh", 0.8)))] if ten == "dong_tong" else [])]
        ra = [os.path.join(KQ, "ghep net" if ten == "ghep_net" else "chinh anh")]
    elif ten == "anh_3d":
        lp = os.path.join(ROOT, "_work", "anh_3d_ds.txt")
        with open(lp, "w", encoding="utf-8") as h:
            h.write("\n".join(fs[:12]))
        k = tc.get("kieu") if tc.get("kieu") in ("luot", "tien", "gian", "nang", "chu") else "tu_dong"
        cmds = [[PY, T("anh_3d.py"), "@" + lp, "--kieu", k, "--luc", str(min(max(float(tc.get("luc") or 1), .3), 1.6)), "--chu=" + str(tc.get("chu", ""))[:24], "--tieu_de=" + str(tc.get("tieu_de", "")), "--nhat=" + str(tc.get("nhat", "")),
                 "--tk=" + str(tc.get("tk", "")), "--nhac=" + str(tc.get("nhac") or "ngau_nhien"), "--dai", str(min(max(float(tc.get("dai") or 15), 6), 40))] + (["--nhap"] if tc.get("nhap") else [])]
        ra = [DIRS["video"]]
    elif ten == "can_mau":
        if not fs:
            raise ValueError("Chọn ít nhất 1 ảnh")
        g = [min(max(float(x), .3), 3) for x in str(tc.get("g") or "").split(",") if x.strip()]
        gg = ["--g=" + ",".join("%.4f" % x for x in g)] if tc.get("kieu") == "tay" and len(g) == 3 else []
        cmds = [[PY, T("can_mau.py"), "--m", str(min(max(float(tc.get("m", 1)), 0), 1))] + gg + fs[i:i + 20] for i in range(0, len(fs), 20)]
        ra = [os.path.join(KQ, "chinh anh")]
    elif ten == "mau_phim":
        if not fs:
            raise ValueError("Chọn ít nhất 1 ảnh")
        cmds = [[PY, T("mau_phim.py"), "--kieu", tc.get("kieu") if tc.get("kieu") in ("trailer", "am", "toi", "lo") else "trailer", "--manh", str(min(max(float(tc.get("manh") or 1), .1), 1)), "--toi", str(min(max(float(tc.get("toi", 1)), 0), 1.3))] + fs[i:i + 20] for i in range(0, len(fs), 20)]
        ra = [os.path.join(KQ, "chinh anh")]
    elif ten == "phim":
        if len(fs) < 3:
            raise ValueError("Chọn ít nhất 3 ảnh, nên từ 6 ảnh trở lên")
        lp, tp = os.path.join(ROOT, "_work", "phim_ds.txt"), os.path.join(ROOT, "_work", "phim_thoai.txt")
        with open(lp, "w", encoding="utf-8") as h:
            h.write("\n".join(fs[:16]))
        with open(tp, "w", encoding="utf-8") as h:
            h.write(str(tc.get("thoai") or "")[:1500])
        cmds = [[PY, T("phim_tu.py"), "@" + lp, "--kieu", tc.get("kieu") if tc.get("kieu") in ("trailer", "lang", "gioi_thieu") else "trailer", "--thoai", tp, "--tieu_de=" + str(tc.get("tieu_de", "")), "--nhat=" + str(tc.get("nhat", "")),
                 "--tk=" + str(tc.get("tk", "")), "--nhac=" + str(tc.get("nhac") or "ngau_nhien"), "--dai", str(min(max(float(tc.get("dai") or 14), 8), 30))] + (["--ba_d"] if tc.get("ba_d") else []) + (["--nhap"] if tc.get("nhap") else [])]
        ra = [DIRS["video"]]
    elif ten == "dung_hinh":
        if len(fs) < 6:
            raise ValueError("Cần ít nhất 6 tấm, nên từ 40 tấm trở lên")
        fs.sort(key=lambda f: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", os.path.basename(f))])
        lp = os.path.join(ROOT, "_work", "dung_hinh_ds.txt")
        with open(lp, "w", encoding="utf-8") as h:
            h.write("\n".join(fs))
        cmds = [[PY, T("dung_hinh.py"), "@" + lp, "--tieu_de=" + str(tc.get("tieu_de", "")), "--nhat=" + str(tc.get("nhat", "")), "--tk=" + str(tc.get("tk", "")), "--nhac=" + str(tc.get("nhac") or "ngau_nhien"),
                 "--dai", str(min(max(float(tc.get("dai") or 0), 0), 40)), "--toc_do", str(min(max(float(tc.get("toc_do") or 10), 4), 24)), "--kieu", tc.get("kieu") if tc.get("kieu") in ("mot_lan", "toi_lui", "lap") else "tu_dong",
                 "--doi_khung", "1" if tc.get("doi_khung", True) else "0", "--min", "1" if tc.get("min") else "0", "--on_dinh", "1" if tc.get("on_dinh", True) else "0"] + (["--nhap"] if tc.get("nhap") else [])]
        ra = [DIRS["video"]]
    elif ten in ("xoay_360", "den_nhip"):
        v = trong_root(os.path.join(ROOT, tc["video"])) if ten == "xoay_360" and tc.get("video") else None
        if v and os.path.isfile(v):
            fs = [v]
        elif ten == "xoay_360":
            fs.sort(key=lambda f: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", os.path.basename(f))])
            if len(fs) < 8:
                raise ValueError("Cần ít nhất 8 ảnh chụp đều quanh mô hình, đủ một vòng (nên 60–72), hoặc chọn 1 video bàn xoay")
        elif not 2 <= len(fs) <= 6:
            raise ValueError("Chọn 2–6 ảnh, mỗi ảnh chỉ bật 1 đèn, máy đứng yên")
        c = [PY, T(ten + ".py")] + fs + ["--tieu_de=" + str(tc.get("tieu_de", "")), "--nhat=" + str(tc.get("nhat", "")), "--tk=" + str(tc.get("tk", "")),
                                          "--nhac=" + str(tc.get("nhac") or "ngau_nhien"), "--dai", str(min(max(float(tc.get("dai", 15)), 6), 40))]
        c += (["--nhap"] if tc.get("nhap") else []) + (["--nguoc"] if tc.get("nguoc") and ten == "xoay_360" else []) + (["--chi_anh"] if tc.get("chi_anh") and ten == "den_nhip" else [])
        if ten == "den_nhip":
            c.append("--mau=" + str(tc.get("mau", "khong")))
        cmds = [c]
        ra = [DIRS["video"], os.path.join(KQ, "chinh anh")]
    elif ten == "lam_net":
        for f in fs:
            cmds.append([PY, T("lam_net.py"), f, "--mau", tc.get("mau", "that")])
        ra = [os.path.join(KQ, "lam net")]
    elif ten == "lr_so_sanh":
        cmds = [[PY, T("lr_preset.py"), "so_sanh"] + fs[:2]]
        ra = [os.path.join(KQ, "preset")]
    elif ten == "hoc_lut_demo":
        cmds = [[PY, T("hoc_lut.py"), "demo"] + fs[:3]]
        ra = [os.path.join(KQ, "preset")]
    elif ten == "kiem_tra":
        v = trong_root(os.path.join(ROOT, d.get("video", "")))
        if not v or not os.path.isfile(v):
            raise ValueError("Chọn 1 video")
        cmds = [[PY, T("kiem_tra.py"), v]]
        ra = [DIRS["video"]]
    elif ten == "do_nhip":
        cmds = [[PY, T("do_nhip.py")]]
    elif ten == "tu_kiem_tra":
        cmds = [[PY, T("tu_kiem_tra.py")]]
    elif ten == "nhac_moi":                                # nhan nhac moi = cap nhat danh sach + do nhip
        cmds = [[PY, T("phan_loai_nhac.py")], [PY, T("do_nhip.py")]]
        ra = [DIRS["nhac"]]
    elif ten == "phan_loai_nhac":
        cmds = [[PY, T("phan_loai_nhac.py")]]
        ra = [DIRS["nhac"]]
    elif ten == "nhac_tu_video":
        cmds = [[PY, T("nhac_tu_video.py")]]
        ra = [DIRS["nhac"]]
    elif ten == "demo_chuyen":
        c = [PY, T("demo_transitions.py")] + fs[:2]
        if len(fs) >= 2 and tc.get("chi"):
            c.append(tc["chi"])
        cmds = [c]
        ra = [DIRS["video"]]
    elif ten == "dung_clip":
        tm = trong_root(os.path.join(ROOT, d.get("thu_muc") or "clip lam edit"))
        en = (tc.get("tieu_de") or "CLIP").strip().upper()
        plan = {"thu_muc": tm, "ra": os.path.join(DIRS["video"], "%s_clip_%s.mp4" % (re.sub(r"[^A-Za-z0-9]+", "_", en).strip("_"),
                                                                                    time.strftime("%m%d_%H%M"))),
                "do_dai": float(tc.get("do_dai") or 15), "tieu_de": en, "chong_rung": tc.get("chong_rung", "vua"),
                "khung": "tu_dong", "chuyen_canh": "manh", "ti_le_chuyen": 1.0, "so_kieu": 0, "hieu_ung": [], "sfx": False,
                "seed": int(time.time()) % 1000}
        if tc.get("nhac"):
            plan["nhac"] = tc["nhac"]
        else:
            plan["video_mau"] = os.path.join(ROOT, "mau video", "1 edit mo hinh", "SnapTik.Net_7655347721603255566.mp4")
        if tc.get("lut"):
            plan["lut"] = tc["lut"]
        pp = os.path.join(ROOT, "_work", "plan_phan_mem_clip_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
        json.dump(plan, open(pp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        cmds = [[PY, T("clip_edit.py"), pp]]
        return chay("dung", cmds, ra_file=plan["ra"], ten="Dựng từ clip: " + en)
    elif ten == "cai_goi":
        th = thieu_goi()
        if not th:
            raise ValueError("Không thiếu gói nào")
        cmds = [[PY, "-m", "pip", "install", "--user"] + [GOI[m] for m in th]]
    else:
        raise ValueError("Không có công cụ " + str(ten))
    env = {"DUOI_RA": "_" + os.path.splitext(os.path.basename(fs[0]))[0][:40]} if ten in ("lr_so_sanh", "hoc_lut_demo") else None   # moi anh 1 bang, khong de len bang cu
    return chay(ten, cmds, env_them=env, ra_dir=ra, ten=d.get("ten_viec") or ten)


# ---------------------------------------------------------------- may chu
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _mau_phim(self, fp, q):
        import mau_phim, video_nho
        from PIL import Image
        c = min(max(int(q.get("w") or 1000), 120), 2200)
        st = os.stat(fp)
        k = (fp, st.st_mtime_ns, st.st_size, c)
        with KHOA_MP:                               # 4 o xem thu goi cung luc: chi tim mo hinh 1 lan
            if k not in NHO_MP:
                if len(NHO_MP) > 40:
                    NHO_MP.clear()
                NHO_MP[k] = video_nho.doc(fp, c)
            im, t = NHO_MP[k], mau_phim.tam(fp)
        o = mau_phim.loc(im, t, q["kieu"], min(max(float(q.get("manh") or 1), .1), 1), min(max(float(q.get("toi") or 1), 0), 1.3))
        h = io.BytesIO()
        Image.fromarray(o).save(h, "JPEG", quality=90)
        self._anh(h.getvalue())

    def _phat_sang(self, fp, d):
        """xem truoc mat / den phat sang tren anh nho"""
        import hau_ky, video_nho
        import numpy as np
        from PIL import Image
        c = min(max(int(d.get("w") or 1000), 300), 2200)
        st = os.stat(fp)
        k = (fp, st.st_mtime_ns, st.st_size, c)
        with KHOA_MP:
            if k not in NHO_MP:
                if len(NHO_MP) > 40:
                    NHO_MP.clear()
                NHO_MP[k] = video_nho.doc(fp, c)
            I = NHO_MP[k]
        with Image.open(fp) as im:
            goc = max(im.size)
        mau = d.get("mau") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(d.get("mau") or "")) else None
        o = hau_ky.phat_sang(I.astype(np.float32) / 255, vung_sang(d.get("vung")), mau, min(max(float(d.get("manh") or 1), .1), 3), tl=max(I.shape[:2]) / goc)[0]
        h = io.BytesIO()
        Image.fromarray((o * 255 + .5).astype(np.uint8)).save(h, "JPEG", quality=92)
        self._anh(h.getvalue())

    def _qt(self, Q, w):
        import quy_trinh
        from PIL import Image
        for k in ("goc", "nguon"):
            if Q.get(k) or k == "goc":
                fp = trong_root(os.path.join(ROOT, str(Q.get(k) or "")))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                Q[k] = fp
        mau_an_toan(Q)
        try:
            with KHOA_QT:
                o = quy_trinh.ve(Q, min(max(int(w or 1200), 120), 2000))
        except quy_trinh.ThieuMatNa:
            return self._json({"loi": "can_mat_na"}, 409)
        h = io.BytesIO()
        Image.fromarray(o).save(h, "JPEG", quality=91)
        self._anh(h.getvalue())

    def _anh(self, b):
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _tep(self, fp):
        size = os.path.getsize(fp)
        ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if fp.lower().endswith(".m4a"):
            ctype = "audio/mp4"
        rg = self.headers.get("Range")
        a, b = 0, size - 1
        if rg and rg.startswith("bytes="):
            s, _, e = rg[6:].partition("-")
            a = int(s) if s else max(0, size - int(e))
            b = min(int(e), size - 1) if (e and s) else size - 1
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

    def _nha(self):
        """chi nhan yeu cau tu chinh trang phan mem nay, khong nhan tu trang web la mo cung trinh duyet"""
        ok = ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)
        o = self.headers.get("Origin")
        return self.headers.get("Host") in ok and (not o or o in ["http://" + x for x in ok])

    def do_GET(self):
        if not self._nha():
            return self._json({"loi": "không được phép"}, 403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                b = open(os.path.join(TOOLS, "phan_mem.html"), "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(b)
            elif u.path == "/api/thiet_ke":
                import thiet_ke
                self._json(thiet_ke.ds())
            elif u.path == "/api/san_pham":
                self._json(san_pham(q.get("loai", "")))
            elif u.path == "/api/dau_the":
                import dau_the
                self._json(dau_the.lay("moi" in q))
            elif u.path == "/api/nha":
                self._json(trang_nha())
            elif u.path == "/api/ban":                   # trang hoi moi 15 giay: giao dien / may chu co ban moi khong
                self._json({"html": int(os.path.getmtime(os.path.join(TOOLS, "phan_mem.html"))), "cu": ban_may() != BAN_CHAY})
            elif u.path == "/api/trang_thai":
                th = thieu_goi()
                self._json({"python": PY, "root": ROOT, "thieu": th, "goi": [GOI[m] for m in th],
                            "lenh_cai": ('"%s" -m pip install --user ' % PY + " ".join(GOI[m] for m in th)) if th else "",
                            "anh_huong": [k for k, v in CAN_GOI.items() if set(v) & set(th)]})
            elif u.path == "/api/anh":
                tm = trong_root(os.path.join(ROOT, q.get("thu_muc") or "anh lam edit"))
                if not tm or not os.path.isdir(tm):
                    return self._json({"loi": "Không thấy thư mục"}, 404)
                mt = doc_mat_tay()
                anh = ds_anh(tm)
                for a in anh:
                    if a["p"] in mt:
                        a["mat"] = mt[a["p"]]
                self._json({"thu_muc": tuong_doi(tm), "anh": anh})
            elif u.path == "/api/thu_muc_con":
                tm = trong_root(os.path.join(ROOT, q.get("p") or "")) or ROOT
                self._json({"p": "" if tm == ROOT else tuong_doi(tm), "con": thu_muc_con(tm),
                            "so_anh": dem_anh(os.path.join(tm, f) for f in os.listdir(tm))[0]})
            elif u.path == "/api/nhac":
                self._json(ds_nhac())
            elif u.path == "/qt":                       # Chinh anh theo quy trinh: ve thu ca chuoi buoc (anh nho, khong luu)
                self._qt(json.loads(q.get("q") or "{}"), q.get("w"))
            elif u.path == "/api/mau_tam":              # mau theo mo hinh + mau tuong phan cua 1 anh (chuyen canh tam mau)
                fp = trong_root(os.path.join(ROOT, q.get("p") or ""))
                if not fp or not fp.lower().endswith(EXT_ANH) or not os.path.isfile(fp):
                    return self._json({"loi": "Chỉ lấy trước được màu từ ảnh."}, 400)
                r = subprocess.run([PY, os.path.join(TOOLS, "chuyen_mv.py"), "mau", fp], cwd=TOOLS, env=env_con(), capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
                m = [x.split()[1:] for x in r.stdout.splitlines() if x.startswith("MAU ")]
                self._json({"mo_hinh": m[0][0], "tuong_phan": m[0][1]} if m else {"loi": "Không lấy được màu ở ảnh này."})
            elif u.path == "/api/anh_mau":              # kho anh mau: moi bai dang 1 bia + cac anh con
                out = []
                for nhom in ("1 mecha - gundam", "2 figure - nhan vat"):
                    g = os.path.join(ROOT, "mau", nhom)
                    for t in sorted(os.listdir(g)) if os.path.isdir(g) else []:
                        tm = os.path.join(g, t)
                        L = [tuong_doi(os.path.join(tm, f)) for f in sorted(os.listdir(tm)) if f.lower().endswith(EXT_ANH)] if os.path.isdir(tm) else []
                        if L:
                            out.append({"ten": re.sub(r"\s*\[\d+\]$", "", t), "nhom": nhom[0], "anh": L})
                self._json(out)
            elif u.path == "/api/quy_trinh":
                import quy_trinh
                fp = trong_root(os.path.join(ROOT, unquote(q.get("p", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                if q.get("can"):                  # can mau: "tu" = may tu tim vung trang, "x,y" = cho nguoi dung bam
                    xy = [] if q["can"] == "tu" else [float(t) for t in q["can"].split(",")[:2]]
                    return self._json(quy_trinh.do_can(fp, *xy))
                self._json(quy_trinh.do(fp))      # khong giu KHOA_QT: anh van hien trong luc tim mo hinh
            elif u.path == "/tong_xem":                 # xem truoc chinh cung tong: truoc | sau
                import xem_cc
                a, b = (trong_root(os.path.join(ROOT, unquote(q.get(x, "")))) for x in ("chuan", "p"))
                if not (a and b and os.path.isfile(a) and os.path.isfile(b)):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                self._anh(xem_cc.dong_tong(a, b, min(max(float(q.get("manh") or .8), 0), 1)))
            elif u.path == "/mau_phim":                 # xem truoc bo loc mau phim (anh nho, khong luu)
                import mau_phim
                fp = trong_root(os.path.join(ROOT, unquote(q.get("p", ""))))
                if not fp or not os.path.isfile(fp) or q.get("kieu") not in mau_phim.TINH:
                    return self._json({"loi": "không thấy ảnh"}, 404)
                self._mau_phim(fp, q)
            elif u.path == "/api/du_an":
                self._json(ds_du_an())
            elif u.path == "/api/du_an_mo":
                fp = os.path.join(DU_AN, os.path.basename(unquote(q.get("file", ""))))
                self._json(json.load(open(fp, encoding="utf-8"))["du_lieu"])
            elif u.path == "/api/du_an_video":
                st = os.path.splitext(os.path.basename(unquote(q.get("p", ""))))[0]
                fp = os.path.join(DU_AN_VIDEO, st + ".json")
                if not os.path.isfile(fp):
                    return self._json({"loi": "Video này dựng trước khi có tính năng Sửa tiếp, nên không còn dự án đi kèm."}, 404)
                self._json(json.load(open(fp, encoding="utf-8")))
            elif u.path == "/api/wifi":
                import wifi_dt
                self._json(wifi_dt.trang_thai())
            elif u.path == "/api/bst":
                import bst
                self._json(bst.trang(bst.tm(q["id"])) if q.get("id") else bst.goi_y(q["goi_y"]) if "goi_y" in q else bst.quet() if "quet" in q else bst.ds())
            elif u.path == "/api/video":
                self._json(ds_video())
            elif u.path == "/api/nhat_ky":
                self._json({"ds": doc_nhat_ky()})
            elif u.path == "/api/sao_luu":
                import sao_luu
                self._json({"o": ds_o_dia(), "nhom": [{"ma": k, "ten": v[0], "mo_ta": v[2], "mac_dinh": v[3]} for k, v in sao_luu.NHOM.items()]})
            elif u.path == "/api/lyric_ra":
                self._json(json.load(open(os.path.join(ROOT, "_work", "lyric_ra_bai.json" if q.get("bai") else "lyric_ra.json"), encoding="utf-8")))
            elif u.path == "/api/loi_bai":
                import loi_bai
                self._json(loi_bai.lay(q.get("f", "")))
            elif u.path == "/api/song_nhac":
                self._json(song_nhac(unquote(q.get("f", "")), float(q.get("dai", 20) or 20)))
            elif u.path == "/api/bo_nho":
                self._json(bo_nho())
            elif u.path == "/api/lut":
                self._json(ds_lut())
            elif u.path == "/api/viec":
                j = JOBS.get(q.get("id", ""))
                self._json(j or {"loi": "khong co"}, 200 if j else 404)
            elif u.path == "/api/so_anh":
                import so_tay
                self._anh(so_tay.anh(q))
            elif u.path == "/tep":
                fp = trong_root(os.path.join(ROOT, unquote(q.get("p", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không có tệp"}, 404)
                self._tep(fp)
            elif u.path == "/anh_nho":
                fp = trong_root(os.path.join(ROOT, unquote(q.get("p", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không có tệp"}, 404)
                from PIL import Image, ImageOps
                w = int(q.get("w", 320))
                cache = os.path.join(ROOT, "_work", "anh_nho")
                os.makedirs(cache, exist_ok=True)
                key = re.sub(r"[^A-Za-z0-9]+", "_", tuong_doi(fp))[-120:] + "_%d_%d_%d.jpg" % (w, int(os.path.getmtime(fp)), os.path.getsize(fp))
                cp = os.path.join(cache, key)
                if not os.path.isfile(cp) and fp.lower().endswith(EXT_CLIP):   # anh nho cua clip: khung o ~1/3 clip
                    _w, _h, _d = thong_tin_clip(fp)
                    subprocess.run([ff_exe(), "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % max(0.0, _d / 3),
                                    "-i", fp, "-frames:v", "1", "-vf", "scale=%d:-2" % w, cp], creationflags=NO_WIN,
                                   stdin=subprocess.DEVNULL, timeout=60)
                    if not os.path.isfile(cp):
                        return self._json({"loi": "không đọc được clip"}, 500)
                if not os.path.isfile(cp) and fp.lower().endswith(".dng"):        # anh nho cua RAW: JPG cung ten, hoac anh nhung trong DNG
                    st = os.path.splitext(fp)[0]
                    cung = next((st + e for e in (".jpg", ".JPG", ".jpeg") if os.path.isfile(st + e)), None)
                    if cung:
                        im = ImageOps.exif_transpose(Image.open(cung)).convert("RGB")
                    else:
                        import rawpy
                        with rawpy.imread(fp) as r_:
                            try:
                                th = r_.extract_thumb()
                                im = ImageOps.exif_transpose(Image.open(io.BytesIO(th.data))).convert("RGB") if th.format == rawpy.ThumbFormat.JPEG else Image.fromarray(th.data)
                            except rawpy.LibRawError:       # DNG khong co anh nhung: rua nhanh nua co
                                im = Image.fromarray(r_.postprocess(half_size=True, use_camera_wb=True))
                    im.thumbnail((w, w * 2))
                    im.save(cp, quality=85)
                if not os.path.isfile(cp):
                    im = ImageOps.exif_transpose(Image.open(fp)).convert("RGB")
                    im.thumbnail((w, w * 2))
                    im.save(cp, quality=85)
                self._tep(cp)
            else:
                self._json({"loi": "không có"}, 404)
        except Exception as e:
            self._json({"loi": str(e)}, 500)

    def do_POST(self):
        if not self._nha():
            self.close_connection = True
            return self._json({"loi": "không được phép"}, 403)
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        if u.path == "/api/tu_may":                        # anh lay tu may tinh: noi dung tep gui thang, khong phai JSON
            if not 0 < n < 3 << 30:
                self.close_connection = True
                return self._json({"loi": "Tệp trống hoặc quá lớn."}, 400)
            try:
                return self._json({"p": tuong_doi(nhan_tu_may((parse_qs(u.query).get("ten") or [""])[0], self.rfile, n))})
            except Exception as e:
                self.close_connection = True
                return self._json({"loi": str(e)}, 400)
        if u.path == "/api/thiet_ke_dong_khung":            # Thiet ke dong: khung hinh JPEG noi duoi nhau, khong phai JSON
            import thiet_ke_dong
            b = self.rfile.read(n)
            try:
                return self._json(thiet_ke_dong.khung((parse_qs(u.query).get("ma") or [""])[0], b))
            except Exception as e:
                return self._json({"loi": str(e)}, 500)
        d = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}
        try:
            if u.path == "/api/wifi":
                import wifi_dt
                self._json(wifi_dt.lenh(d))
            elif u.path == "/api/cap_nhat":            # so voi kho GitHub, chep de ban moi roi tu mo lai
                import cap_nhat
                try:
                    if d.get("lam") != "chep":
                        return self._json(cap_nhat.kiem_tra())
                    if any(j["trang_thai"] == "dang_chay" for j in list(JOBS.values())):
                        return self._json({"loi": "Đang có việc chạy dở. Chờ xong hoặc bấm dừng rồi cập nhật nhé."})
                    r = cap_nhat.cap_nhat(d.get("sha"))
                    self._json(r)
                    if r["mo_lai"]:
                        self.wfile.flush()
                        threading.Timer(1.0, lambda: os._exit(75)).start()      # mo_phan_mem.bat thay ma 75 thi mo lai
                except ValueError as e:
                    self._json({"loi": str(e)})
            elif u.path == "/api/thiet_ke_dong":
                import thiet_ke_dong
                self._json(thiet_ke_dong.lam(d, PY, env_con()))
            elif u.path == "/api/thiet_ke":            # Ban thiet ke: luu / mo / xoa ban, xuat anh, nhan anh keo vao
                import thiet_ke
                self._json(thiet_ke.lam(d, vao_thung_rac))
            elif u.path == "/api/so_tay":             # nhat ky rap son + mua hang
                import so_tay
                self._json(so_tay.lam_may(d))
            elif u.path == "/api/dau_the":
                import dau_the
                self._json(dau_the.them(d))
            elif u.path == "/api/bst_the":
                self._json({"id": chay("bst_the", [PY, os.path.join(TOOLS, "bst_the.py")] + [str(x) for x in (d.get("id") or [])[:200]] + (["--lam_lai"] if d.get("lam_lai") else []), ten="Làm thẻ bài cho bộ sưu tập")})
            elif u.path == "/api/xoa_san_pham":
                fs = [trong_root(os.path.join(ROOT, str(x))) for x in (d.get("p") or [])[:200]]
                kq = os.path.normcase(os.path.abspath(KQ)) + os.sep
                fs = [f for f in fs if f and os.path.isfile(f) and os.path.normcase(os.path.abspath(f)).startswith(kq) and f.lower().endswith((".jpg", ".jpeg", ".png", ".pdf"))]
                if not fs:
                    return self._json({"loi": "Không thấy tệp để xóa"}, 400)
                vao_thung_rac(fs)
                self._json({"so": len(fs)})
            elif u.path == "/api/bst":
                import bst
                self._json(bst.lenh(d, vao_thung_rac))
            elif u.path == "/api/dung" and d.get("phong_cach") in ("phim_trailer", "phim_lang", "phim_gioi_thieu"):
                self._json({"id": dung_phim(d)})
            elif u.path == "/api/dung":
                plan, ra = tao_plan(d)
                if isinstance(d.get("du_an"), dict):
                    os.makedirs(DU_AN_VIDEO, exist_ok=True)
                    json.dump(d["du_an"], open(os.path.join(DU_AN_VIDEO, os.path.splitext(os.path.basename(ra))[0] + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
                jid = chay("dung", [PY, os.path.join(TOOLS, "beat_edit2.py"), plan], ra_file=ra,
                           ten="Dựng video: " + (d.get("tieu_de") or "MY GUNPLA"))
                self._json({"id": jid, "plan": tuong_doi(plan)})
            elif u.path == "/api/loi_bai":
                import loi_bai
                if not os.path.isfile(os.path.join(DIRS["nhac"], os.path.basename(d.get("f") or ""))):
                    return self._json({"loi": "Không thấy bài này trong thư mục nhạc."}, 400)
                self._json(loi_bai.luu(d["f"], d.get("cau"), d.get("loi_dan"), d.get("doan")))
            elif u.path == "/api/lyric_nghe":
                fp = os.path.join(DIRS["nhac"], os.path.basename(d.get("nhac") or ""))
                if not os.path.isfile(fp):
                    return self._json({"loi": "Chưa chọn bài nhạc."}, 400)
                w = os.path.join(ROOT, "_work")
                duoi = "_bai" if d.get("ca_bai") else ""      # ca bai (the Nhac) va 1 doan (the Dung video) ghi 2 file rieng
                f_loi, f_ra = os.path.join(w, "lyric_loi%s.txt" % duoi), os.path.join(w, "lyric_ra%s.json" % duoi)
                open(f_loi, "w", encoding="utf-8").write(d.get("loi") or "")
                cmd = [PY, os.path.join(TOOLS, "lyric.py"), "nghe", fp, f_ra, "--loi", f_loi]
                if not duoi:
                    cmd += ["--tu", "%.3f" % float(d.get("tu") or 0), "--dai", "%.3f" % float(d.get("dai") or 20)]
                if d.get("tieng") in ("en", "ja", "vi", "zh", "ko"):
                    cmd += ["--tieng", d["tieng"]]
                self._json({"id": chay("lyric", cmd, ten="Canh giờ lyric")})
            elif u.path == "/api/xem_truoc":
                self._json(xem_truoc(d))
            elif u.path == "/api/xem_khung":
                self._json(xem_khung(d))
            elif u.path == "/api/dau_robot":            # Ban thiet ke: khung anh nham dung dau robot
                fp = trong_root(os.path.join(ROOT, str(d.get("anh") or "")))
                self._json({"d": dau_robot(fp) if fp and os.path.isfile(fp) else None})
            elif u.path == "/api/do_mat":
                tm = trong_root(os.path.join(ROOT, d.get("thu_muc") or "anh lam edit"))
                self._json(do_mat(tm, list(d.get("anh") or [])))
            elif u.path == "/api/don":
                ks = set(d.get("nhom") or [])
                fs = [x for n in NHOM_DON if n[0] in ks for x in _tep_nhom(n)]
                truoc = sum(_dung_luong(x) for x in fs)
                loi = vao_thung_rac(fs) if fs else 0
                con = [x for x in fs if os.path.exists(x)]
                self._json({"so": len(fs) - len(con), "con": len(con), "byte": truoc - sum(_dung_luong(x) for x in con), "loi": "" if not loi else "Một số tệp không dọn được (đang mở?)."})
            elif u.path == "/api/cham_anh":
                tm = trong_root(os.path.join(ROOT, d.get("thu_muc") or "anh lam edit"))
                fs = [f for f in (d.get("anh") or []) if os.path.isfile(os.path.join(tm, f)) and not f.lower().endswith(EXT_CLIP)]
                r = subprocess.run([PY, os.path.join(TOOLS, "cham_anh.py"), tm] + fs, cwd=TOOLS, env=env_con(),
                                   capture_output=True, timeout=900, creationflags=NO_WIN)
                m = re.search(r"^KQ(.*)$", r.stdout.decode("utf-8", "replace"), re.M)
                if not m:
                    raise RuntimeError((r.stdout + r.stderr).decode("utf-8", "replace")[-2000:])
                self._json(json.loads(m.group(1)))
            elif u.path == "/api/du_an_luu":
                self._json(luu_du_an(d.get("ten") or "du an", d.get("du_lieu") or {}))
            elif u.path == "/api/nhat_ky":
                self._json(ghi_nhat_ky(d))
            elif u.path == "/api/sao_luu":
                import sao_luu
                o = next((x for x in ds_o_dia() if x["o"] == d.get("o")), None)
                nh = [k for k in (d.get("nhom") or []) if k in sao_luu.NHOM]
                if not o or not nh:
                    return self._json({"loi": "Chọn ổ đĩa và ít nhất 1 mục."}, 400)
                self._json({"id": chay("sao_luu", [PY, os.path.join(TOOLS, "sao_luu.py"), o["dich"], "--nhom", ",".join(nh)], ten="Sao lưu ra ổ " + o["o"])})
            elif u.path == "/api/xoa_video":
                fp = trong_root(os.path.join(ROOT, d.get("p", "")))
                if not fp or not fp.lower().endswith(".mp4") or os.path.normcase(os.path.abspath(DIRS["video"])) not in (os.path.normcase(os.path.dirname(os.path.abspath(fp))), os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(fp))))):
                    return self._json({"loi": "Chỉ xóa được video trong ket qua/video"}, 400)
                st = fp[:-4]
                ds = [x for x in (fp, st + "_khong_nhac.mp4", st + "_nhe.mp4", st + "_bia.jpg", st + "_caption.txt",
                                  os.path.join(DU_AN_VIDEO, os.path.basename(st) + ".json")) if os.path.isfile(x)]
                vao_thung_rac(ds)
                self._json({"ok": True, "so": len(ds)})
            elif u.path == "/api/du_an_xoa":
                fp = os.path.join(DU_AN, os.path.basename(d.get("file", "")))
                if os.path.isfile(fp) and fp.endswith(".json"):
                    os.remove(fp)
                self._json({"ok": True})
            elif u.path == "/api/mat_tay":
                mt = doc_mat_tay()
                tm = trong_root(os.path.join(ROOT, d.get("thu_muc") or "anh lam edit"))
                key = tuong_doi(os.path.join(tm, d["file"]))
                if d.get("xoa"):
                    mt.pop(key, None)
                else:
                    mt[key] = {"cx": round(float(d["cx"]), 3), "cy": round(float(d["cy"]), 3)}
                os.makedirs(os.path.dirname(MAT_TAY), exist_ok=True)
                json.dump(mt, open(MAT_TAY, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                self._json({"ok": True})
            elif u.path == "/api/raw":
                fs = [trong_root(os.path.join(ROOT, f)) for f in d.get("anh", [])]
                fs = [f for f in fs if f and f.lower().endswith(".dng")]
                if not fs:
                    return self._json({"loi": "Chọn ít nhất 1 file .dng"}, 400)
                keo = {"0": 0, "1": 0.15, "2": 0.25, "3": 0.40}[str(d.get("keo", 2))]
                net = {"0": 0, "1": 0.5, "2": 0.9, "3": 1.4}[str(d.get("net", 0))]
                nh = {"0": 0, "1": -1, "2": 1.2}[str(d.get("nhieu", 1))]
                su = {"0": 0, "1": 0.3, "2": 0.6, "3": 0.9}[str(d.get("suong", 2))]
                duoi = "_v2_keo%s_net%s_nhieu%s_suong%s" % (d.get("keo", 2), d.get("net", 0), d.get("nhieu", 1), d.get("suong", 2))
                env = {"KEO_SANG_TOI": str(keo), "LAM_NET": str(net), "KHU_NHIEU": str(nh), "KHU_SUONG": str(su), "DUOI": duoi}
                od = DIRS["raw"]
                if d.get("thu"):                       # thu nhanh 1 anh: ban nho (half_size), luu o _work
                    fs, od = fs[:1], os.path.join(ROOT, "_work", "raw_thu")
                    env.update({"NHO": "1", "DUOI": "_thu"})
                os.makedirs(od, exist_ok=True)
                jid = chay("raw", [PY, os.path.join(TOOLS, "rua_raw.py"), od] + fs, env, ra_dir=od,
                           ten=("Thử rửa RAW" if d.get("thu") else "Rửa RAW: %d file" % len(fs)))
                self._json({"id": jid})
            elif u.path == "/api/tach_nen":
                fs = [trong_root(os.path.join(ROOT, f)) for f in d.get("anh", [])]
                fs = [f for f in fs if f]
                if not fs:
                    return self._json({"loi": "Chọn ít nhất 1 ảnh"}, 400)
                cmd = [PY, os.path.join(TOOLS, "tach_nen.py")] + fs + (["--giu_de"] if d.get("giu_de") else [])
                self._json({"id": chay("tach_nen", cmd, ra_dir=DIRS["tach_nen"], ten="Tách nền: %d ảnh" % len(fs))})
            elif u.path == "/api/phat_sang_xem":
                fp = trong_root(os.path.join(ROOT, str(d.get("anh", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                self._phat_sang(fp, d)
            elif u.path == "/api/xem_st":              # xem truoc poster, truyen tranh, the bai, ban ve, VS
                fs = [f for f in (trong_root(os.path.join(ROOT, str(x))) for x in (d.get("anh") or [])[:24]) if f and os.path.isfile(f)]
                if len(fs) < (2 if d.get("ten") == "doi_dau" else 1) or d.get("ten") not in ("poster", "truyen_tranh", "the_bai", "ban_ve", "doi_dau"):
                    return self._json({"loi": "Chọn đủ ảnh để xem trước"}, 400)
                import xem_cc
                self._json(xem_cc.sang_tao(d["ten"], fs, d.get("tuy_chon") or {}, d.get("trang")))
            elif u.path == "/api/tu_dong":             # nut Tu dong: do anh roi tra muc nen dat
                fp = trong_root(os.path.join(ROOT, str(d.get("anh", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                import tu_dong
                try:
                    if d.get("ten") == "raw":
                        self._json(tu_dong.raw(fp))
                    else:
                        self._json(tu_dong.lam(fp, d.get("ten"), d.get("tuy_chon")))
                except ValueError as e:
                    self._json({"loi": str(e)})
            elif u.path == "/api/xem_cc":              # xem truoc ngay: spotlight, vet, doi nen, bo cuc, lam net
                fp = trong_root(os.path.join(ROOT, str(d.get("anh", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                import xem_cc
                tc = d.get("tuy_chon") or {}
                if d.get("ten") == "bo_cuc":
                    x = str(tc.get("xoay") or "").strip()
                    tl = tc.get("ti_le") if re.fullmatch(r"\d+:\d+", str(tc.get("ti_le"))) else "9:16"
                    vt = tc.get("vi_tri") if tc.get("vi_tri") in ("giua", "trai", "phai") else "tu_dong"
                    self._json(xem_cc.bo_cuc(fp, tl, vt, float(x) if x else None))
                elif d.get("ten") == "lam_net":
                    self._anh(xem_cc.lam_net(fp, float(d["x"]), float(d["y"]), tc.get("mau") if tc.get("mau") in ("that", "anime", "tron") else "that"))
                else:
                    b, dau = xem_cc.lam(fp, d.get("ten"), tc, vung_sang(d.get("vung")), min(max(int(d.get("w") or 1000), 200), 2200))
                    self._json({"anh": "data:image/jpeg;base64," + __import__("base64").b64encode(b).decode(), "dau": dau})
            elif u.path == "/api/tach_tay":             # tach nen tu chon vung: khoanh, to giu / bo
                fp = trong_root(os.path.join(ROOT, str(d.get("anh", ""))))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không thấy ảnh"}, 404)
                import tach_tay
                try:
                    self._json(tach_tay.lam(d, fp))
                except Exception as e:
                    self._json({"loi": str(e)}, 500)
            elif u.path == "/api/xoa_vat":
                fp = trong_root(os.path.join(ROOT, d.get("anh", "")))
                vung = d.get("vung") or []
                mk = d.get("mask") or ""
                if not fp or not (vung or mk.startswith("data:image/png;base64,")):
                    return self._json({"loi": "Chọn 1 ảnh và tô (hoặc vẽ khung) lên vật cần xóa"}, 400)
                cde = bool(d.get("chan_de")) and bool(mk)      # chan de, thanh do: bam vien bang SAM, giau mo hinh khi ve nen
                cmd = [PY, os.path.join(TOOLS, "chan_de.py" if cde else "xoa_vat.py"), fp]
                if mk.startswith("data:image/png;base64,"):
                    import base64
                    mp = os.path.join(ROOT, "_work", "xoa_vat_mat_na.png")
                    os.makedirs(os.path.dirname(mp), exist_ok=True)
                    with open(mp, "wb") as fo:
                        fo.write(base64.b64decode(mk.split(",", 1)[1]))
                    cmd += ["--mask", mp]
                for v in [] if cde else vung:
                    cmd += ["--vung", ",".join("%.4f" % min(max(float(x), 0), 1) for x in v)]
                if d.get("khong_bao_ve") and not cde:
                    cmd.append("--khong_bao_ve")
                self._json({"id": chay("xoa_vat", cmd, ra_dir=DIRS["xoa_vat"], ten="Xóa vật: " + os.path.basename(fp))})
            elif u.path == "/api/mau_video":            # doi mau ca video bang LUT
                import mau_video
                v = d.get("viec")
                if v == "ds":
                    ds = [{"p": tuong_doi(os.path.join(a, f)), "f": f, "nhom": "Demo, bản thử" if os.path.basename(a) == "demo" else "Video đã dựng", "luc": os.path.getmtime(os.path.join(a, f))} for a, f in tep_video() if "_NHAP" not in f]
                    for tm, ten in ((DIRS["clip"] if "clip" in DIRS else os.path.join(ROOT, "clip lam edit"), "Clip tự quay"), (DIRS["anh"], "Clip tự quay")):
                        for a, _b, fs in os.walk(tm):
                            ds += [{"p": tuong_doi(os.path.join(a, f)), "f": f, "nhom": "Lấy từ máy" if os.path.normcase(a) == os.path.normcase(TU_MAY) else ten, "luc": os.path.getmtime(os.path.join(a, f))} for f in fs if f.lower().endswith(EXT_CLIP)]
                    return self._json(sorted(ds, key=lambda x: -x["luc"]))
                if v == "lut":
                    ls = ds_lut()
                    return self._json({"ds": ls, "p": tuong_doi(mau_video.bang_lut(ls))})
                fs = [trong_root(os.path.join(ROOT, str(x))) for x in (d.get("ds") or [])[:60]]
                fs = [x for x in fs if x and os.path.isfile(x) and x.lower().endswith(EXT_CLIP)]
                if not fs:
                    return self._json({"loi": "Không thấy video"}, 400)
                if v == "mo":
                    o = mau_video.mo(fs[0])
                    o["p"] = tuong_doi(o["p"])
                    return self._json(o)
                C = mau_video.sach(d.get("C"))
                C["lut"] = next((x["ma"] for x in ds_lut() if x["ma"] == (d.get("C") or {}).get("lut")), "")
                os.makedirs(mau_video.TAM, exist_ok=True)
                vf = os.path.join(mau_video.TAM, "viec.json")
                json.dump({"ds": fs, "C": C, "kem": bool(d.get("kem"))}, open(vf, "w", encoding="utf-8"), ensure_ascii=False)
                self._json({"id": chay("mau_video", [PY, os.path.join(TOOLS, "mau_video.py"), vf], ra_dir=DIRS["video"], ten="Đổi màu %d video" % len(fs))})
            elif u.path == "/qt":                       # nhu GET, dung khi cong thuc dai (nhieu net co)
                self._qt(d.get("q") or {}, d.get("w"))
            elif u.path == "/api/quy_trinh":            # luu ban du do phan giai, 1 anh hoac ca loat cung cong thuc
                Q = d.get("Q") or {}
                ds = [trong_root(os.path.join(ROOT, str(x))) for x in ([Q.get("goc")] + list(d.get("them") or []))[:80]]
                if not ds[0] or not os.path.isfile(ds[0]):
                    return self._json({"loi": "Không thấy ảnh"}, 400)
                ds = list(dict.fromkeys(x for x in ds if x and os.path.isfile(x)))
                ng = trong_root(os.path.join(ROOT, str(Q["nguon"]))) if Q.get("nguon") else None
                Q.update(goc=ds[0], nguon=ng if ng and os.path.isfile(ng) else "")
                mau_an_toan(Q)
                vf = os.path.join(ROOT, "_work", "quy_trinh_%d.json" % int(time.time() * 1000))
                for cu in os.listdir(os.path.join(ROOT, "_work")):
                    if re.match(r"quy_trinh_\d+\.json$", cu) and time.time() - os.path.getmtime(os.path.join(ROOT, "_work", cu)) > 86400:
                        os.remove(os.path.join(ROOT, "_work", cu))
                json.dump({"Q": Q, "anh": ds, "tu_sang": bool(d.get("tu_sang"))}, open(vf, "w", encoding="utf-8"), ensure_ascii=False)
                self._json({"id": chay("quy_trinh", [PY, os.path.join(TOOLS, "quy_trinh.py"), vf], ra_dir=os.path.join(KQ, "chinh anh"), ten="Lưu ảnh đã chỉnh: %d ảnh" % len(ds))})
            elif u.path == "/api/mat_na_chu":           # mat na mo hinh cho chu nam sau (co cache)
                fp = trong_root(os.path.join(ROOT, d.get("anh", "")))
                if not fp or not os.path.isfile(fp):
                    return self._json({"loi": "không có ảnh"}, 404)
                import mat_na_chu
                mp = os.path.join(mat_na_chu.KHO, mat_na_chu.khoa(fp) + ".png")      # kho dung chung voi poster, truyen tranh, the bai...
                os.makedirs(mat_na_chu.KHO, exist_ok=True)
                if not os.path.isfile(mp):
                    r = subprocess.run([PY, os.path.join(TOOLS, "mat_na_chu.py"), fp, mp + ".ra"], cwd=TOOLS, env=env_con(),
                                       capture_output=True, timeout=600, creationflags=NO_WIN)
                    if os.path.isfile(mp + ".ra"):
                        os.remove(mp + ".ra")
                    if r.returncode or not os.path.isfile(mp):
                        return self._json({"loi": (r.stdout + r.stderr).decode("utf-8", "replace")[-2000:]}, 500)
                self._json({"p": tuong_doi(mp)})
            elif u.path == "/api/luu_anh_chu":          # anh da chen chu (trinh duyet ve o do phan giai goc) -> ket qua/chinh anh, khong ghi de
                fp = trong_root(os.path.join(ROOT, d.get("anh", "")))
                dl = d.get("du_lieu") or ""
                if not fp or not dl.startswith("data:image/jpeg;base64,"):
                    return self._json({"loi": "thiếu ảnh"}, 400)
                import base64
                od = os.path.join(KQ, "chinh anh")
                os.makedirs(od, exist_ok=True)
                st = os.path.splitext(os.path.basename(fp))[0] + "_chu"
                op, k = os.path.join(od, st + ".jpg"), 2
                while os.path.exists(op):
                    op, k = os.path.join(od, "%s_%d.jpg" % (st, k)), k + 1
                with open(op, "wb") as fo:
                    fo.write(base64.b64decode(dl.split(",", 1)[1]))
                self._json({"p": tuong_doi(op)})
            elif u.path == "/api/cong_cu":
                self._json({"id": cong_cu(d)})
            elif u.path == "/api/dung_viec":
                j = JOBS.get(d.get("id", ""))
                if j and j.get("pid") and j["trang_thai"] == "dang_chay":
                    j["trang_thai"] = "da_dung"
                    subprocess.call(["taskkill", "/PID", str(j["pid"]), "/T", "/F"], creationflags=NO_WIN)
                self._json({"ok": True})
            elif u.path == "/api/mo_thu_muc":
                fp = trong_root(os.path.join(ROOT, d.get("p", "")))
                if fp:
                    os.startfile(fp if os.path.isdir(fp) else os.path.dirname(fp))
                self._json({"ok": bool(fp)})
            else:
                self._json({"loi": "không có"}, 404)
        except Exception as e:
            self._json({"loi": str(e)}, 500)


def main():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    except OSError:
        print("Cong %d dang duoc dung (phan mem da mo o cua so khac?). Mo trinh duyet: http://127.0.0.1:%d" % (PORT, PORT))
        webbrowser.open("http://127.0.0.1:%d" % PORT)
        return
    url = "http://127.0.0.1:%d" % PORT
    print("Phan mem dang chay:", url, "(dong cua so nay de tat)")
    th = thieu_goi()
    if th:
        print("Thieu goi:", ", ".join(th), "-> bam nut 'Cai goi thieu' tren trang, hoac chay:")
        print('  "%s" -m pip install --user %s' % (PY, " ".join(GOI[m] for m in th)))
    try:
        import wifi_dt
        if wifi_dt.doc().get("tu_bat"):
            wifi_dt.bat()
    except Exception as e:
        print("Khong tu bat duoc noi dien thoai:", e)
    if "--khong_mo" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
