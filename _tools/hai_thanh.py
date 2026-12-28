# -*- coding: utf-8 -*-
"""HAI THANH tren duoi (tu kieu lyric 04 'dai'): lop phu va chuyen canh, doi mau, chen chu duoc.
  HaiThanh(W, H, mau="#000000", tren="", duoi="")
    .ve(khung, k, mat_y)      k = 0 (mo het) .. 1 (khep con khe giua); hinh truot dan cho mat nam giua khe
    .lop_phu(khung, t, dai, mat_y)      truot vao - giu - truot ra trong `dai` giay
    .chuyen(A, B, p, mat_a, mat_b, truot)   khep - doi anh trong khe - mo ra (p 0..1)
    .troi_chu = -1..1: chu tren / duoi troi nguoc chieu nhau (dat truoc moi khung)
Demo: hai_thanh.py demo|chuyen|troi|zoom|zoom_chu|zoom_goc <ra.mp4> <anh1>[@cx,cy] <anh2> ..."""
import subprocess
import sys

import cv2
import numpy as np

CAO = 0.33                   # moi thanh khi khep het = 33% chieu cao khung


def em(p):
    p = min(max(p, 0.0), 1.0)
    return 1 - (1 - p) ** 4


def em2(p):
    p = min(max(p, 0.0), 1.0)
    return 8 * p ** 4 if p < 0.5 else 1 - (-2 * p + 2) ** 4 / 2


def em3(p):
    """Em dau cuoi nhung trai deu hon em2: buoc nhay lon nhat moi khung nho hon mot nua, khong bi giat."""
    p = min(max(p, 0.0), 1.0)
    return p * p * p * (p * (6 * p - 15) + 10)


class HaiThanh:
    def __init__(self, W, H, mau="#000000", tren="", duoi="", mau_chu=None, co=1.0, xuoc=True):
        rgb = lambda s: np.array([int(s.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
        self.W, self.H, self.mau = W, H, rgb(mau)
        self.mau_chu = rgb(mau_chu) if mau_chu else np.array((24, 22, 22) if self.mau.mean() > 140 else (246, 238, 224), np.float32)
        self.b = int(round(H * CAO))
        self.muc = 1.7                           # muc zoom cua kieu 03 (1.22 -> 1.34 -> 1.7, nguoi dung doi zoom them)
        self.buoc = 0.0                          # p tang moi khung (bo dung dat) -> nhoe chuyen dong khi truot
        self.troi_chu, self.co_chu = 0.0, [bool((x or "").strip()) for x in (tren, duoi)]
        if W < 1080:                             # kho nho (ban nhap): ve chu o 1080 roi thu lai, vet xuoc khong bi to
            big = HaiThanh(1080, int(round(H * 1080 / W)), mau, tren, duoi, mau_chu, co, xuoc)
            self.thanh = [cv2.resize(x, (W, self.b), interpolation=cv2.INTER_AREA) for x in big.thanh]
        else:
            self.thanh = [self._thanh(tren, co, xuoc, 0), self._thanh(duoi, co, xuoc, 1)]

    def _thanh(self, chu, co, xuoc, i):
        """1 thanh da co chu (b x W x 3)."""
        o = np.empty((self.b, self.W, 3), np.float32)
        o[:] = self.mau
        if not (chu or "").strip():
            return o.astype(np.uint8)
        import lyric
        L = lyric.Lyric([], "dai", self.W, self.H, xuoc=xuoc, co=co)
        tu = lyric.mo([{"chu": chu, "t0": 0, "het": 9}])[0]["tu"]
        W, H, cao = self.W, self.H, self.H * 0.165 * min(co, 1.3)
        hang, s = L._hang(tu, W * min(0.96, 0.88 * co), cao, 330 * L.k * co)
        ds, ty = [], (H * 0.225 if i == 0 else H * 0.775)        # tam chu: lech ve phia khe hinh, tranh nut TikTok
        L._dat_hang(hang, s, W * 0.05, ty - len(hang) * s * 1.12 / 2, W * 0.90, 0.5, i, ds)
        al = np.zeros((H, W), np.float32)
        for q in ds:
            h, w = q["sp"].shape
            x, y = int(round(q["x"] - w / 2)), int(round(q["y"] - h / 2))
            a0, b0, a1, b1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
            al[b0:b1, a0:a1] = np.maximum(al[b0:b1, a0:a1], q["sp"][b0 - y:b1 - y, a0 - x:a1 - x] / 255.0)
        if L.xuoc is not None:
            al *= L.xuoc
        m = (al[:self.b] if i == 0 else al[H - self.b:])[..., None]
        return (o * (1 - m) + self.mau_chu * m).astype(np.uint8)

    def _chu_troi(self, i):
        if not self.troi_chu or not self.co_chu[i]:
            return self.thanh[i]
        dx = self.troi_chu * self.W * 0.045 * (1 if i == 0 else -1)
        return cv2.warpAffine(self.thanh[i], np.float32([[1, 0, dx], [0, 1, 0]]), (self.W, self.b), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    def ve(self, fr, k, mat_y=0.4):
        h = int(round(self.b * k))
        if h <= 0:
            return fr
        d = int(round(min(max(self.H / 2 - mat_y * self.H, -self.b), self.b) * k))      # hinh truot theo thanh, mep ho luon nam duoi thanh
        o = np.empty_like(fr)
        nguon = np.clip(np.arange(self.H) - d, 0, self.H - 1)
        o[h:self.H - h] = fr[nguon[h:self.H - h]]
        o[:h] = self._chu_troi(0)[self.b - h:]
        o[self.H - h:] = self._chu_troi(1)[:h]
        return o

    @staticmethod
    def do_kep(t, dai, vao=0.3):
        """Do khep 0..1 cua lop phu o giay t (tinh tu luc bat dau), dai = tong thoi gian."""
        vao = min(vao, dai / 3)
        return em(t / vao) * (1 - em2((t - dai + vao) / vao))

    def lop_phu(self, fr, t, dai, mat_y=0.4, vao=0.3):
        return self.ve(fr, self.do_kep(t, dai, vao), mat_y)

    # ten trong transitions.LIB -> (zoom trong luc chuyen, cach doi anh, phan thoi gian thanh khep het)
    KIEU = {"hai_thanh_vao": ("vao", True, 0.64), "hai_thanh_ra": ("ra", True, 0.64), "hai_thanh_zoom": ("theo", True, 0.64), "hai_thanh_truot": ("", True, 0.5),
            "hai_thanh_doc": ("", "doc", 0.52), "hai_thanh": ("", False, 0.45)}

    def chuyen_canh(self, ten, A, B, p, diem_a=(0.5, 0.4), diem_b=(0.5, 0.4)):
        """Cho bo dung, theo DEMO_hai_thanh_zoom_chu.mp4. A, B la khung DANG CHAY (hieu ung trong canh cua nguoi dung giu nguyen).
        06 truot: khep - anh moi truot ngang trong khe - mo. 01 vao / 02 ra / 03 theo thanh: khep giu lau, hinh trong khe zoom, anh cung doi bang cu truot cua 06.
        Zoom chi nam trong luc chuyen: dau va cuoi luon = 1 nen khong giat khi noi vao canh."""
        A, B = np.ascontiguousarray(A), np.ascontiguousarray(B)
        zoom, truot, giu = self.KIEU[ten]
        self.troi_chu = p * 2 - 1
        v = (1 - giu) / 2
        kep = em3(p / v) * (1 - em3((p - 1 + v) / v))
        za = zb = 1.0
        if zoom == "vao":                        # anh cu zoom vao deu; anh moi noi vao hieu ung cua canh no
            za = 1 + 0.36 * min(p, 0.62)
        elif zoom == "ra":                       # khep thi bat gan lai, roi zoom ra deu; anh moi zoom ra ve dung khung
            za = 1 + (0.24 - 0.16 * max(p - v, 0)) * em3(p / v)
            zb = 1 + 0.5 * (1 - p)
        elif zoom == "theo":
            # zoom cham hon thanh (0.75 giay so voi 0.4): thanh khep roi hinh van con tien vao, thanh chua mo hinh da lui ra - nhu file goc
            za = zb = 1 + (self.muc - 1) * em3(p / 0.34) * (1 - em3((p - 0.66) / 0.34))

        def phong(fr, z, d):
            if z <= 1.001:
                return fr
            x, y = d[0] * self.W, d[1] * self.H
            return cv2.warpAffine(fr, np.float32([[z, 0, x * (1 - z)], [0, z, y * (1 - z)]]), (self.W, self.H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if p < 1 - v:
            A = phong(A, za, diem_a)
        if p > v:
            B = phong(B, zb, diem_b)
        return self.chuyen(A, B, p, diem_a[1], diem_b[1], truot=truot, giu=giu, em=em3, gon={"theo": 0.42, "": 1.0}.get(zoom, 0.68))

    def chuyen(self, A, B, p, mat_a=0.4, mat_b=0.4, truot=False, giu=0.3, em=em2, gon=1.0):
        """giu = phan thoi gian thanh khep het (giua chuyen canh); gon = cu truot chi chiem phan nay o giua luc giu."""
        a = (1 - giu) / 2
        if p <= a:
            return self.ve(A, em(p / a), mat_a)
        if p >= 1 - a:
            return self.ve(B, 1 - em((p - 1 + a) / a), mat_b)
        q = (p - a) / giu
        if not truot:
            return self.ve(A if q < 0.5 else B, 1.0, mat_a if q < 0.5 else mat_b)
        L_ = self.H - 2 * self.b if truot == "doc" else self.W
        vt = lambda q: L_ * em((q - 0.5) / gon + 0.5)
        x = int(round(vt(q)))
        nhoe = int(abs(vt(q + self.buoc / giu / 2) - vt(q - self.buoc / giu / 2)) * 0.5) if self.buoc else 0      # man trap mo nua khung
        fa, fb = self.ve(A, 1.0, mat_a), self.ve(B, 1.0, mat_b)
        o = fa.copy()
        y0, y1 = self.b, self.H - self.b
        if truot == "doc":                       # anh moi day tu duoi len trong khe (kieu 07 nguoi dung chot)
            if x:
                o[y0:y1 - x], o[y1 - x:y1] = fa[y0 + x:y1], fb[y0:y0 + x]
        elif x:
            o[y0:y1, :self.W - x] = fa[y0:y1, x:]
            o[y0:y1, self.W - x:] = fb[y0:y1, :x]
        if nhoe > 1:
            o[y0:y1] = cv2.blur(o[y0:y1].copy(), (1, nhoe) if truot == "doc" else (nhoe, 1), borderType=cv2.BORDER_REPLICATE)
        return o

_san = {}


def chuyen_den(ten):
    """Ham f(A, B, p) cho thu vien chuyen canh: thanh den, khong chu (demo / plan khong ghi mau chu)."""
    def f(A, B, p):
        k = A.shape[:2]
        if k not in _san:
            _san[k] = HaiThanh(k[1], k[0])
        return _san[k].chuyen_canh(ten, A, B, p)
    return f


def _demo(ra, anh):
    import imageio_ffmpeg
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    import chu_the
    W, H, F = 720, 1280, 30
    ds = []
    for f in anh:                        # <anh> hoac <anh>@cx,cy (cham tay diem mat)
        f, _, tay = f.partition("@")
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        z = tuple(float(v) for v in tay.split(",")) if tay else chu_the.diem_zoom(f) or (0.5, 0.33)
        s = max(W / im.width, H / im.height) * 1.06
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        x = int(min(max(z[0] * im.width - W / 2, 0), im.width - W))
        y = int(min(max(z[1] * im.height - H * 0.36, 0), im.height - H))
        ds.append((np.asarray(im)[y:y + H, x:x + W].copy(), (z[1] * im.height - y) / H))
    n = len(ds)
    # (nhan, loai, HaiThanh, tham so)
    T = [("01 Lớp phủ - đen, không chữ", "phu", HaiThanh(W, H), {}),
         ("02 Lớp phủ - có màu + chữ", "phu", HaiThanh(W, H, "#8a1418", "CLEAN UP", "TIME"), {}),
         ("03 Chuyển cảnh - đen, khép rồi mở", "ch", HaiThanh(W, H), {"d": 0.7}),
         ("04 Chuyển cảnh - ảnh trượt trong khe", "ch", HaiThanh(W, H), {"d": 0.9, "truot": True, "giu": 0.4}),
         ("05 Chuyển cảnh - có màu + chữ, giữ lâu", "ch", HaiThanh(W, H, "#8a1418", "MISSION", "START"), {"d": 1.5, "giu": 0.6})]
    fnt = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                          "-r", str(F), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ra], stdin=subprocess.PIPE)
    i = 0
    for nhan, loai, h, o in T:
        for lan in range(1 if loai == "phu" else 2):        # chuyen canh: chay 2 lan cho de nhin
            (A, ya), (B, yb) = ds[i % n], ds[(i + 1) % n]
            dai = 3.0 if loai == "phu" else 2.0
            for j in range(int(dai * F)):
                t = j / F
                if loai == "phu":
                    fr = h.lop_phu(A, t - 0.6, 1.8, ya) if 0.6 <= t < 2.4 else A
                else:
                    d = o["d"]
                    q = (t - (dai - d) / 2) / d
                    fr = A if q <= 0 else B if q >= 1 else h.chuyen(A, B, q, ya, yb, o.get("truot", False), o.get("giu", 0.3))
                im = Image.fromarray(fr)
                g = ImageDraw.Draw(im)
                g.rounded_rectangle((14, H - 58, 34 + g.textlength(nhan, font=fnt), H - 16), 8, fill=(0, 0, 0), outline=(90, 90, 90))
                g.text((24, H - 54), nhan, font=fnt, fill=(255, 220, 0))
                p.stdin.write(np.asarray(im).tobytes())
            i += 1
    p.stdin.close()
    p.wait()
    print("Xong:", ra)


def _demo_troi(ra, anh, zoom=False):
    """Hai thanh + hinh troi cham 1 chieu (troi tiep deu khi thanh mo, khong khung, khong dao chieu)."""
    import imageio_ffmpeg
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    import chu_the
    W, H, F = 720, 1280, 30
    ds = []
    for f in anh:
        f, _, tay = f.partition("@")
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        z = tuple(float(v) for v in tay.split(",")) if tay else chu_the.diem_zoom(f) or (0.5, 0.33)
        s = max(W / im.width, H / im.height) * 1.2
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        ds.append((np.asarray(im), z[0] * im.width, z[1] * im.height))

    def khung(i, u, huong, kep=0.0):
        """u = -0.5..0.5 vi tri trong canh; tra ve (khung, mat_y)."""
        a, cx, cy = ds[i % len(ds)]
        h, w = a.shape[:2]
        ho_x, ho_y = 0.13 * W, 0.11 * H
        x = min(max(cx - W / 2, ho_x / 2), w - W - ho_x / 2)
        y = min(max(cy - H * 0.36, ho_y / 2), h - H - ho_y / 2)
        x += huong[0] * u * ho_x
        yv = y + huong[1] * u * ho_y
        z = 1.0
        if len(huong) > 2:                       # zoom quanh mat: huong[2] = 1 vao, -1 ra, 0 = theo thanh (kep 0..1)
            z = 1.0 + (0.22 * kep if huong[2] == 0 else 0.16 * (0.5 + huong[2] * u))
        fx, fy = cx - x, cy - yv                 # mat dung yen tai cho trong khung, moi thu quanh no to / nho dan
        fr = cv2.warpAffine(a, np.float32([[z, 0, fx - cx * z], [0, z, fy - cy * z]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return fr, (cy - y) / H                  # mat_y khong theo do troi, de troi doc van thay trong khe

    den, do_ = (lambda: HaiThanh(W, H)), (lambda a, b: HaiThanh(W, H, "#8a1418", a, b))
    N, D = (1, 0), (0, 1)
    T = [("01 Lớp phủ - hình trôi ngang", "phu", den(), {"huong": N}),
         ("02 Lớp phủ - hình trôi dọc", "phu", den(), {"huong": D}),
         ("03 Lớp phủ màu - hình trôi, chữ trôi ngược", "phu", do_("CLEAN UP", "TIME"), {"huong": N, "chu": 1}),
         ("05 Chuyển cảnh - trượt trong khe + trôi", "ch", den(), {"d": 1.0, "huong": N, "truot": True, "giu": 0.4}),
         ("06 Chuyển cảnh màu + chữ, hình và chữ trôi", "ch", do_("MISSION", "START"), {"d": 1.7, "huong": N, "giu": 0.62, "chu": 1})]
    if zoom:
        V, R, K = (0, 0, 1), (0, 0, -1), (0, 0, 0)
        T = [("01 Lớp phủ - zoom vào", "phu", den(), {"huong": V}),
             ("02 Lớp phủ - zoom ra", "phu", den(), {"huong": R}),
             ("03 Lớp phủ - khép thì zoom vào, mở thì zoom ra", "phu", den(), {"huong": K}),
             ("04 Lớp phủ màu - zoom vào, chữ trôi", "phu", do_("CLEAN UP", "TIME"), {"huong": V, "chu": 1}),
             ("06 Chuyển cảnh - trượt trong khe + zoom vào", "ch", den(), {"d": 1.0, "huong": V, "truot": True, "giu": 0.4})]
        if zoom == "goc":                        # chi 4 kieu goc: den, khong chu
            T = [x for x in T if x[0][:2] in ("01", "02", "03", "06")]
        if zoom == "chu":                        # 01, 02, 03, 06 goc (den, khong chu); a = den + chu troi nguoc chieu; b = nhu a, nen do
            chu = {"01": ("CLEAN UP", "TIME"), "02": ("NO WAY", "BACK"), "03": ("TARGET", "LOCKED"), "06": ("MISSION", "START")}
            goc, T = T, []
            for ten, l, h, o in goc:
                if ten[:2] in chu:
                    c = chu[ten[:2]]
                    T += [(ten + " (gốc)", l, h, o),
                          (ten[:2] + "a" + ten[2:] + " + chữ", l, HaiThanh(W, H, "#000000", *c), dict(o, chu=1)),
                          (ten[:2] + "b" + ten[2:] + " + chữ, đỏ", l, HaiThanh(W, H, "#8a1418", *c), dict(o, chu=1))]
    fnt = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                          "-r", str(F), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ra], stdin=subprocess.PIPE)
    i = 0
    for nhan, loai, h, o in T:
        hg = lambda m: o.get("xen", o["huong"]) if m % 2 else o["huong"]
        # chuyen canh: 3 anh lien nhau (2 lan chuyen), moi anh troi deu tu luc vao den luc ra
        canh = 3.4 if loai == "phu" else 2.2
        so = 1 if loai == "phu" else 3
        n = int(canh * F)
        for j in range(n * so):
            t = j / F
            c = min(int(t / canh), so - 1)
            d = o.get("d", 0.0)
            u = lambda q: (t - q * canh + d / 2) / (canh + d) - 0.5
            if loai == "phu":
                a = 0.6
                kep = em2((t - a) / 0.6) * (1 - em2((t - a - 1.6) / 0.6)) if a <= t < a + 2.2 else 0.0
                fr, y = khung(i, u(0), o["huong"], kep)
                h.troi_chu = o.get("chu", 0) * ((t - a) / 2.2 * 2 - 1)
                if a <= t < a + 2.2:
                    fr = h.lop_phu(fr, t - a, 2.2, y)
            else:
                fr, y = khung(i + c, u(c), hg(c))
                for m in range(1, so):               # moc cat m*canh
                    q = (t - m * canh) / d + 0.5
                    if 0 < q < 1:
                        v = (1 - o.get("giu", 0.3)) / 2
                        kep = em2(q / v) * (1 - em2((q - 1 + v) / v))
                        (A, ya), (B, yb) = khung(i + m - 1, u(m - 1), hg(m - 1), kep), khung(i + m, u(m), hg(m), kep)
                        h.troi_chu = o.get("chu", 0) * (q * 2 - 1)
                        fr = h.chuyen(A, B, q, ya, yb, o.get("truot", False), o.get("giu", 0.3))
            im = Image.fromarray(fr)
            g = ImageDraw.Draw(im)
            while g.textlength(nhan, font=fnt) > W - 50:
                fnt = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", fnt.size - 1)
            g.rounded_rectangle((14, H - 58, 34 + g.textlength(nhan, font=fnt), H - 16), 8, fill=(0, 0, 0), outline=(90, 90, 90))
            g.text((24, H - 54), nhan, font=fnt, fill=(255, 220, 0))
            p.stdin.write(np.asarray(im).tobytes())
        if zoom != "chu" or nhan[2] == "b":      # goc / a / b dung cung anh cho de so
            i += so
    p.stdin.close()
    p.wait()
    print("Xong:", ra)


def _demo_chuyen(ra, anh):
    """Demo 12 chuyen canh (dung chinh ham chuyen_canh cua bo dung): 01 02 03 06, moi kieu goc / a den + chu / b do + chu.
    Canh zoom cham vao / ra xen ke nhu mac dinh cua bo dung."""
    import transitions
    import imageio_ffmpeg
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    import chu_the
    W, H, F, CANH = 720, 1280, 60, 2.5
    ds = []
    for f in anh:
        f, _, tay = f.partition("@")
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        z = tuple(float(v) for v in tay.split(",")) if tay else chu_the.diem_zoom(f) or (0.5, 0.33)
        s = max(W / im.width, H / im.height) * 1.02
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        cx, cy = z[0] * im.width, z[1] * im.height
        x, y = min(max(cx - W / 2, 0), im.width - W), min(max(cy - H * 0.36, 0), im.height - H)
        ds.append((np.asarray(im), x, y, (cx - x) / W, (cy - y) / H))

    def canh(j, t):
        a, x, y, u, v = ds[j % len(ds)]
        q = min(max((t - (j - 0.5) * CANH) / CANH, 0), 1)
        z = 1 + 0.07 * (q if j % 2 == 0 else 1 - q)
        return cv2.warpAffine(a, np.float32([[z, 0, u * W - (x + u * W) * z], [0, z, v * H - (y + v * H) * z]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

    T = []
    for so, ten, mo, c in (("01", "hai_thanh_vao", "zoom vào", ("CLEAN UP", "TIME")), ("02", "hai_thanh_ra", "zoom ra", ("NO WAY", "BACK")),
                           ("03", "hai_thanh_zoom", "khép zoom vào, mở zoom ra", ("TARGET", "LOCKED")),
                           ("06", "hai_thanh_truot", "trượt trong khe", ("MISSION", "START"))):
        for duoi, mau, c_, g in (("", "#000000", ("", ""), "gốc"), ("a", "#000000", c, "đen + chữ"), ("b", "#8a1418", c, "đỏ + chữ")):
            T.append((so + duoi + " " + mo + " – " + g, ten, HaiThanh(W, H, mau, *c_)))
    fnt = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                          "-r", str(F), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ra], stdin=subprocess.PIPE)
    for f in range(int(CANH * (len(T) + 1) * F)):
        t = f / F
        i = min(int(t / CANH), len(T))
        c = min(max(int(round(t / CANH)), 1), len(T))       # diem cat gan nhat
        nhan, ten, h = T[c - 1]
        q = (t - c * CANH) / transitions.LIB[ten][1] + 0.5
        h.buoc = 1 / (transitions.LIB[ten][1] * F)
        if 0 < q < 1:
            fr = h.chuyen_canh(ten, canh(c - 1, min(t, c * CANH)), canh(c, max(t, c * CANH)), q, ds[(c - 1) % len(ds)][3:], ds[c % len(ds)][3:])
        else:
            fr = canh(i, t)
        im = Image.fromarray(fr)
        g = ImageDraw.Draw(im)
        g.rounded_rectangle((14, H - 58, 34 + g.textlength(nhan, font=fnt), H - 16), 8, fill=(0, 0, 0), outline=(90, 90, 90))
        g.text((24, H - 54), nhan, font=fnt, fill=(255, 220, 0))
        p.stdin.write(np.asarray(im).tobytes())
    p.stdin.close()
    p.wait()
    print("Xong:", ra)


def _demo_tong(ra, anh):
    """8 kieu co chuyen dong that. 1-5: anh moi vao ngay tren beat (ca khung), thanh khep tren CHINH anh do, hinh trong khe zoom / troi, roi mo.
    6-8: anh moi truot / zoom vao khe (khong doi cup)."""
    import imageio_ffmpeg
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    import chu_the
    W, H, F, CANH, GIU, D = 720, 1280, 30, 3.1, 2.2, 1.1
    ds = []
    for f in anh:
        f, _, tay = f.partition("@")
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        z = tuple(float(v) for v in tay.split(",")) if tay else chu_the.diem_zoom(f) or (0.5, 0.33)
        s = max(W / im.width, H / im.height) * 1.18
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        ds.append((np.asarray(im), z[0] * im.width, z[1] * im.height))

    def khung(j, u, kieu, k=0.0, them=1.0):
        """u = 0..1 trong canh, k = do khep thanh; tra ve (khung, mat_y)."""
        a, cx, cy = ds[j % len(ds)]
        h, w = a.shape[:2]
        hx, hy = 0.14 * W, 0.12 * H
        x, y = min(max(cx - W / 2, hx / 2), w - W - hx / 2), min(max(cy - H * 0.36, hy / 2), h - H - hy / 2)
        z, dx, dy = 1.0, 0.0, 0.0
        if kieu == "vao":
            z = 1 + 0.2 * u
        elif kieu == "ra":
            z = 1.2 - 0.2 * u
        elif kieu == "theo":
            z = 1 + 0.28 * k
        elif kieu == "ngang":
            dx = (u - 0.5) * hx
        elif kieu == "doc":
            dy = (u - 0.5) * hy
        z *= them
        fx, fy = cx - x, cy - y
        M = np.float32([[z, 0, fx - cx * z - dx], [0, z, fy - cy * z - dy]])
        return cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), fy / H

    den, do_ = (lambda a="", b="": HaiThanh(W, H, "#000000", a, b)), (lambda a, b: HaiThanh(W, H, "#8a1418", a, b))
    T = [("1 Zoom vào", "vao", do_("CLEAN UP", "TIME")), ("2 Zoom ra", "ra", den()), ("3 Khép zoom vào, mở zoom ra", "theo", den("TARGET", "LOCKED")),
         ("4 Trôi ngang", "ngang", den()), ("5 Trôi dọc", "doc", do_("NO WAY", "BACK")),
         ("6 Trượt ngang vào khe", "truot", do_("MISSION", "START")), ("7 Trượt dọc vào khe", "truot_doc", den()), ("8 Zoom xuyên trong khe", "xuyen", den("READY", "GO"))]
    fnt = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
    p = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
                          "-r", str(F), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", ra], stdin=subprocess.PIPE)
    for i, (nhan, kieu, h) in enumerate(T):
        vao_canh = kieu in ("vao", "ra", "theo", "ngang", "doc")
        for f in range(int(CANH * F)):
            t = f / F
            if vao_canh:                             # thanh khep nhanh ngay khi anh moi vao
                k = h.do_kep(t, GIU, 0.32) if t < GIU else 0.0
                h.troi_chu = min(t / GIU, 1) * 2 - 1
                fr, y = khung(i, t / CANH, kieu, k)
                fr = h.ve(fr, k, y)
            else:                                    # 6-8: chuyen tu anh nay sang anh sau
                q = min(max((t - (CANH - 1.5) / 2) / 1.5, 0), 1)
                h.troi_chu = q * 2 - 1
                a_ = 0.24
                k = em2(q / a_) if q < a_ else 1 - em2((q - 1 + a_) / a_) if q > 1 - a_ else 1.0
                v = em2((q - a_) / (1 - 2 * a_))
                A, ya = khung(i, t / CANH, "vao")
                B, yb = khung(i + 1, t / CANH, "vao")
                if k < 1 or v in (0.0, 1.0):
                    fr = h.ve(A if q < 0.5 else B, k, ya if q < 0.5 else yb)
                elif kieu == "xuyen":                # anh cu phong to nhoe dan, anh moi zoom tu to ve vua
                    A, ya = khung(i, t / CANH, "vao", them=1 + 0.9 * v)
                    B, yb = khung(i + 1, t / CANH, "vao", them=1 + 0.5 * (1 - v))
                    m = min(max((v - 0.25) / 0.5, 0), 1)
                    A, B = h.ve(A, 1.0, ya), h.ve(B, 1.0, yb)
                    fr = cv2.addWeighted(B, m, A, 1 - m, 0)
                else:
                    A, B = h.ve(A, 1.0, ya), h.ve(B, 1.0, yb)
                    fr, y0, y1 = A.copy(), h.b, H - h.b
                    if kieu == "truot":
                        x = int(round(W * v))
                        if x:
                            fr[y0:y1, :W - x] = A[y0:y1, x:]
                            fr[y0:y1, W - x:] = B[y0:y1, :x]
                    else:
                        d = y1 - y0
                        x = int(round(d * v))
                        if x:
                            fr[y0:y1 - x] = A[y0 + x:y1]
                            fr[y1 - x:y1] = B[y0:y0 + x]
            im = Image.fromarray(fr)
            g = ImageDraw.Draw(im)
            g.rounded_rectangle((14, H - 58, 34 + g.textlength(nhan, font=fnt), H - 16), 8, fill=(0, 0, 0), outline=(90, 90, 90))
            g.text((24, H - 54), nhan, font=fnt, fill=(255, 220, 0))
            p.stdin.write(np.asarray(im).tobytes())
    p.stdin.close()
    p.wait()
    print("Xong:", ra)


if __name__ == "__main__":
    if len(sys.argv) > 4 and sys.argv[1] == "demo":
        _demo(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) > 4 and sys.argv[1] == "troi":
        _demo_troi(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) > 4 and sys.argv[1] == "tong":
        _demo_tong(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) > 4 and sys.argv[1] == "chuyen":
        _demo_chuyen(sys.argv[2], sys.argv[3:])
    elif len(sys.argv) > 4 and sys.argv[1] == "zoom":
        _demo_troi(sys.argv[2], sys.argv[3:], zoom=True)
    elif len(sys.argv) > 4 and sys.argv[1] in ("zoom_chu", "zoom_goc"):
        _demo_troi(sys.argv[2], sys.argv[3:], zoom=sys.argv[1][5:])
    else:
        print(__doc__)
