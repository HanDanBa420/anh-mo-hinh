# -*- coding: utf-8 -*-
"""Noi dien thoai voi phan mem qua Wi-Fi nha (2026-12-25). Tach rieng khoi may chu chinh: chi mo khi nguoi dung bat, cong 8767, chi nghe tren dia chi mang noi bo.
Dien thoai chi lam duoc 4 viec: dong bo so tay (so_tay.py), gui anh/clip vao 'anh lam edit' | 'clip lam edit', xem danh sach video da dung, tai video. Phai ghep bang ma 6 so (het han 10 phut, sai 6 lan thi doi ma)."""
import os, re, io, json, time, hmac, base64, hashlib, secrets, socket, shutil, threading, ipaddress, mimetypes
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); PORT = int(os.environ.get("PORT_WIFI", 8767))
LUU = os.path.join(ROOT, "_work", "wifi_may.json"); VIDEO = os.path.join(ROOT, "ket qua", "video"); KHOA = threading.RLock()
ANH = (".jpg", ".jpeg", ".png", ".webp", ".dng"); CLIP = (".mp4", ".mov", ".webm", ".mkv"); HAN = 600
TT = {"srv": None, "ip": None, "ma": None, "ma_luc": 0, "sai": 0, "khoa_toi": 0, "nhan": [], "thay": 0}
bam = lambda t: hashlib.sha256(t.encode()).hexdigest()

def doc():
    try: return json.load(open(LUU, encoding="utf-8"))
    except Exception: return {"may": [], "tu_bat": False}
def ghi(d):
    with KHOA:
        with open(LUU + ".tam", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(LUU + ".tam", LUU)

def noi_bo(ip):
    try: a = ipaddress.ip_address(ip); return a.version == 4 and any(a in ipaddress.ip_network(n) for n in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12", "127.0.0.0/8"))
    except ValueError: return False
def ds_ip():
    if os.environ.get("WIFI_THU"): return [os.environ["WIFI_THU"]]
    r = []
    try:                                                          # dia chi dang dung de ra mang (khong gui goi nao)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("192.0.2.1", 9)); r.append(s.getsockname()[0]); s.close()
    except OSError: pass
    try: r += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: pass
    r = [x for i, x in enumerate(r) if x not in r[:i] and noi_bo(x) and not x.startswith("127.")]
    return sorted(r, key=lambda x: 0 if x.startswith("192.168.") else 1)
def doi_ma():
    with KHOA: TT.update(ma="%06d" % secrets.randbelow(10 ** 6), ma_luc=time.time(), sai=0)
def qr(t):
    try:
        import cv2, numpy as np
        m = cv2.QRCodeEncoder_create().encode(t); m = cv2.copyMakeBorder(m, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=255) if m[0, 0] == 0 else m
        return "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", cv2.resize(m, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST))[1].tobytes()).decode()
    except Exception: return ""

def bat(ip=None):
    tat(); ds = ds_ip(); ip = ip if ip in ds else (ds[0] if ds else None)
    if not ip: raise ValueError("Máy tính chưa vào mạng Wi-Fi hoặc dây mạng nhà.")
    try: s = ThreadingHTTPServer((ip, PORT), H)
    except OSError: raise ValueError("Cổng %d đang bị phần mềm khác dùng." % PORT)
    s.daemon_threads = True; TT.update(srv=s, ip=ip, nhan=[], thay=0); doi_ma(); threading.Thread(target=s.serve_forever, daemon=True).start()
def tat():
    s = TT["srv"]; TT.update(srv=None, ip=None, ma=None)
    if s: s.shutdown(); s.server_close()
def trang_thai():
    d = doc(); r = {"bat": bool(TT["srv"]), "ds_ip": ds_ip(), "may": [{"id": m["h"][:12], "ten": m["ten"], "luc": m["luc"]} for m in d["may"]], "tu_bat": d.get("tu_bat", False), "nhan": TT["nhan"][-60:], "thay": TT["thay"]}
    if TT["srv"]:
        if time.time() - TT["ma_luc"] > HAN: doi_ma()
        u = "http://%s:%d" % (TT["ip"], PORT); r.update(ip=TT["ip"], dia_chi="%s:%d" % (TT["ip"], PORT), ma=TT["ma"], qr=qr(u + "/#m=" + TT["ma"]))
    return r
def lenh(d):
    v = d.get("viec")
    if v == "bat": bat(d.get("ip"))
    elif v == "tat": tat()
    elif v == "doi_ma": doi_ma()
    elif v == "tu_bat": x = doc(); x["tu_bat"] = bool(d.get("gia_tri")); ghi(x)
    elif v == "bo_may": x = doc(); x["may"] = [m for m in x["may"] if m["h"][:12] != d.get("id")]; ghi(x)
    return trang_thai()

def ds_video(n=40):
    r = []
    for f in os.listdir(VIDEO) if os.path.isdir(VIDEO) else []:
        if not f.lower().endswith(".mp4") or re.search(r"_(khong_nhac|nhe)\.mp4$", f): continue
        p = os.path.join(VIDEO, f); b = p[:-4]; r.append({"f": f, "luc": os.path.getmtime(p), "mb": round(os.path.getsize(p) / 1048576, 1), "bia": os.path.isfile(b + "_bia.jpg"), "kn": os.path.isfile(b + "_khong_nhac.mp4")})
    return sorted(r, key=lambda x: -x["luc"])[:n]

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; timeout = 60
    def log_message(self, *a): pass
    def _dau(self, ma, loai, dai, them=()):
        self.send_response(ma); self.send_header("Content-Type", loai); self.send_header("Content-Length", str(dai)); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer")
        for k, v in them: self.send_header(k, v)
        self.end_headers()
    def _json(self, o, ma=200):
        b = json.dumps(o, ensure_ascii=False).encode()
        if ma >= 400: self.close_connection = True                 # co the con phan than chua doc
        self._dau(ma, "application/json; charset=utf-8", len(b), [("Cache-Control", "no-store")] + ([("Connection", "close")] if ma >= 400 else [])); self.wfile.write(b)
    def _hop_le(self):
        return noi_bo(self.client_address[0]) and self.headers.get("Host", "") == "%s:%d" % (TT["ip"], PORT)
    def _may(self, q):
        t = self.headers.get("X-The") or q.get("t") or ""; h = bam(t) if t else ""
        return next((m for m in doc()["may"] if h and hmac.compare_digest(m["h"], h)), None)
    def _q(self):
        u = urlparse(self.path); return u.path, {k: v[0] for k, v in parse_qs(u.query).items()}
    def do_OPTIONS(self):
        self._dau(204, "text/plain", 0, [("Access-Control-Allow-Headers", "X-The, Content-Type"), ("Access-Control-Allow-Methods", "GET, POST"), ("Access-Control-Allow-Private-Network", "true"), ("Access-Control-Max-Age", "600")])
    def do_GET(self):
        p, q = self._q()
        try:
            if not self._hop_le(): return self._json({"loi": "không được phép"}, 403)
            TT["thay"] = time.time()
            if p in ("/", "/index.html"):
                b = open(os.path.join(TOOLS, "wifi_dt.html"), encoding="utf-8").read().replace("/*MA*/", open(os.path.join(TOOLS, "wifi_dt.js"), encoding="utf-8").read()).encode()
                self._dau(200, "text/html; charset=utf-8", len(b), [("Cache-Control", "no-store")]); return self.wfile.write(b)
            if p == "/favicon.ico": return self._dau(204, "image/x-icon", 0)
            m = self._may(q)
            if not m: return self._json({"loi": "chưa ghép", "ghep": 1}, 401)
            if p == "/so_anh":
                import so_tay
                b = so_tay.anh(q); self._dau(200, "image/jpeg", len(b), [("Cache-Control", "no-store")]); return self.wfile.write(b)
            if p == "/ds": return self._json({"may": socket.gethostname(), "video": ds_video()})
            if p in ("/video", "/bia"):
                f = os.path.basename(q.get("f", "")); g = os.path.join(VIDEO, f)
                if not f.lower().endswith(".mp4") or not os.path.isfile(g): return self._json({"loi": "không có video này"}, 404)
                if p == "/bia": g = g[:-4] + "_bia.jpg"
                elif q.get("kn"): g = g[:-4] + "_khong_nhac.mp4"
                elif not q.get("tai") and os.path.isfile(g[:-4] + "_nhe.mp4"): g = g[:-4] + "_nhe.mp4"
                if not os.path.isfile(g): return self._json({"loi": "không có tệp"}, 404)
                return self._tep(g, bool(q.get("tai")))
            self._json({"loi": "không có"}, 404)
        except (ConnectionError, socket.timeout): self.close_connection = True
        except Exception as e: self._json({"loi": str(e)}, 500)
    def _tep(self, g, tai):
        n = os.path.getsize(g); a, b, ma, them = 0, n - 1, 200, [("Accept-Ranges", "bytes")]; r = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range") or "")
        if r and (r[1] or r[2]):
            a = int(r[1]) if r[1] else max(0, n - int(r[2])); b = min(int(r[2]), n - 1) if r[1] and r[2] else n - 1
            if a > b: return self._dau(416, "text/plain", 0, [("Content-Range", "bytes */%d" % n)])
            ma = 206; them.append(("Content-Range", "bytes %d-%d/%d" % (a, b, n)))
        if tai: them.append(("Content-Disposition", 'attachment; filename="%s"' % re.sub(r"[^\w.-]+", "_", os.path.basename(g), flags=re.A)))
        self._dau(ma, mimetypes.guess_type(g)[0] or "application/octet-stream", b - a + 1, them)
        with open(g, "rb") as f:
            f.seek(a); con = b - a + 1
            while con > 0:
                k = f.read(min(1 << 18, con))
                if not k: break
                self.wfile.write(k); con -= len(k)
    def do_POST(self):
        p, q = self._q()
        try:
            if not self._hop_le(): return self._json({"loi": "không được phép"}, 403)
            TT["thay"] = time.time(); n = int(self.headers.get("Content-Length") or 0)
            if p == "/ghep":
                if not 0 < n < 2000: return self._json({"loi": "sai"}, 400)
                d = json.loads(self.rfile.read(n).decode())
                with KHOA:
                    if time.time() < TT["khoa_toi"]: return self._json({"loi": "Nhập sai nhiều lần. Đợi 1 phút rồi nhập mã mới trên máy tính."}, 429)
                    if time.time() - TT["ma_luc"] > HAN: doi_ma()
                    if not hmac.compare_digest(str(d.get("ma", "")).strip().encode(), (TT["ma"] or "-").encode()):
                        TT["sai"] += 1
                        if TT["sai"] >= 6: doi_ma(); TT["khoa_toi"] = time.time() + 60
                        return self._json({"loi": "Mã không đúng hoặc đã đổi. Xem lại mã trên máy tính."}, 403)
                    t = secrets.token_urlsafe(24); x = doc(); x["may"] = x["may"][-9:] + [{"h": bam(t), "ten": re.sub(r"[^\w .()-]", "", str(d.get("ten") or "Điện thoại"))[:40], "luc": time.time()}]; ghi(x); doi_ma()
                return self._json({"the": t, "may": socket.gethostname()})
            m = self._may(q)
            if not m: return self._json({"loi": "chưa ghép", "ghep": 1}, 401)
            if p == "/so":                                        # so tay (rap son, mua hang) + ke mo hinh: dong bo voi app
                if not 0 < n <= 20 << 20: return self._json({"loi": "Quá lớn"}, 413)
                import so_tay
                return self._json(so_tay.lam(json.loads(self.rfile.read(n).decode())))
            if p == "/gui": return self._gui(q, n, m)
            self._json({"loi": "không có"}, 404)
        except (ConnectionError, socket.timeout): self.close_connection = True
        except Exception as e: self._json({"loi": str(e)}, 500)
    def _gui(self, q, n, m):
        st, e = os.path.splitext(os.path.basename(q.get("ten", "").replace("\\", "/"))); e = e.lower(); st = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", st).strip(" ._")[:90] or "dien_thoai"
        if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", st, re.I): st = "_" + st
        if e in (".heic", ".heif"): return self._json({"loi": "Ảnh HEIC chưa đọc được. Vào cài đặt camera chọn lưu JPG."}, 415)
        if e not in ANH + CLIP: return self._json({"loi": "Chỉ nhận ảnh và clip"}, 415)
        if not 0 < n <= (3 << 30 if e in CLIP else 200 << 20): return self._json({"loi": "Tệp rỗng hoặc quá lớn"}, 413)
        od = os.path.join(ROOT, "clip lam edit" if e in CLIP else "anh lam edit")
        if shutil.disk_usage(ROOT).free < n + (500 << 20): return self._json({"loi": "Ổ đĩa máy tính sắp đầy"}, 507)
        if q.get("ngay"): od = os.path.join(od, "dien thoai " + datetime.now().strftime("%Y-%m-%d"))
        if q.get("bo") and e in ANH: od = os.path.join(ROOT, "anh lam edit", "stop motion " + (re.sub(r"[^\w \-]+", "_", q["bo"]).strip(" .")[:40] or "moi"))      # 1 canh stop motion = 1 thu muc
        os.makedirs(od, exist_ok=True); tam = os.path.join(od, ".gui_%s.tam" % secrets.token_hex(6)); h = hashlib.sha256(); con = n; dau = b""
        try:
            with open(tam, "wb") as f:
                while con > 0:
                    k = self.rfile.read(min(1 << 18, con))
                    if not k: raise ConnectionError("đứt giữa chừng")
                    if len(dau) < 16: dau += k[:16]
                    f.write(k); h.update(k); con -= len(k)
            dung = {".png": dau[:4] == b"\x89PNG", ".webp": dau[:4] == b"RIFF", ".dng": dau[:4] in (b"II*\0", b"MM\0*"), ".webm": dau[:4] == b"\x1aE\xdf\xa3", ".mkv": dau[:4] == b"\x1aE\xdf\xa3"}.get(e, dau[4:8] in (b"ftyp", b"moov", b"wide", b"mdat", b"free") if e in CLIP else dau[:2] == b"\xff\xd8")
            if not dung: return self._json({"loi": "Tệp không đúng loại %s" % e}, 415)
            with KHOA:
                i = 1
                while True:
                    ra = os.path.join(od, st + ("" if i == 1 else "_%d" % i) + e)
                    if not os.path.exists(ra): os.rename(tam, ra); moi = True; break
                    if os.path.getsize(ra) == n and hashlib.sha256(open(ra, "rb").read()).digest() == h.digest(): moi = False; break      # da gui roi
                    i += 1
                r = {"p": os.path.relpath(ra, ROOT).replace("\\", "/"), "luc": time.time(), "tu": m["ten"], "moi": moi}
                if moi: TT["nhan"].append(r)
            self._json(r)
        finally:
            if os.path.exists(tam): os.remove(tam)
