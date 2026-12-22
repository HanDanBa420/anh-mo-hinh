# -*- coding: utf-8 -*-
"""Lyric chay theo nhac (2026-12-22).
  lyric.py nghe <nhac|video> <ra.json> [--tu s] [--dai s] [--tieng en|ja|vi] [--loi loi.txt]
      Whisper (chay tren may) ghi loi + gio tung tu; --loi = loi dung nguoi dung dan vao, chi muon gio cua Whisper.
Trong code: L = Lyric(cau, kieu, W, H, FPS);  khung = L.ve(khung_uint8, t, mat_na=None)
  cau = [{"tu": [{"chu": "...", "t0": s, "t1": s}, ...], "het": s}, ...]
Kieu: bung (chu to bung tung tu) | sau (chu nam sau mo hinh) | doc (chu doc 2 ben) | dai (dai mau tren duoi)
"""
import difflib
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MAU = os.path.join(HERE, "models", "whisper-medium")
GOI = os.path.join(HERE, "_goi_whisper")
FD = r"C:\Windows\Fonts"
KIEU = {"bung": "Chữ to bung từng từ", "sau": "Chữ nằm sau mô hình", "doc": "Chữ dọc hai bên", "dai": "Dải màu trên dưới"}


# ------------------------------------------------------------------ nghe loi
def la_cjk(c):
    return "\u3000" <= c <= "\u9fff" or "\uac00" <= c <= "\ud7af" or "\uff00" <= c <= "\uffef"


def nghe(path, tu=0.0, dai=None, tieng=None):
    """Tra ve danh sach tu [{chu, t0, t1, doan}], gio tinh tu `tu`."""
    sys.path.insert(0, GOI)
    import imageio_ffmpeg
    from faster_whisper import WhisperModel
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % tu, "-i", path]
    if dai:
        cmd += ["-t", "%.3f" % dai]
    raw = subprocess.run(cmd + ["-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], stdout=subprocess.PIPE, check=True).stdout
    au = np.frombuffer(raw, np.float32).copy()
    m = WhisperModel(MAU, device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 4))
    segs, _ = m.transcribe(au, language=tieng, multilingual=tieng is None, beam_size=5, word_timestamps=True,
                           condition_on_previous_text=False, vad_filter=False)
    out = []
    for i, s in enumerate(segs):
        if s.no_speech_prob > 0.8 and s.avg_logprob < -1.0:
            continue
        for w in s.words or []:
            chu = w.word.strip()
            if chu and out and out[-1]["doan"] == i and not w.word.startswith(" ") and not la_cjk(chu[0]) and not la_cjk(out[-1]["chu"][-1]):
                out[-1]["chu"] += chu                # Whisper tach 1 tu Latin thanh nhieu manh (manh sau khong co dau cach dau)
                out[-1]["t1"] = round(float(w.end), 3)
            elif chu:
                out.append({"chu": chu, "t0": round(float(w.start), 3), "t1": round(float(w.end), 3), "doan": i})
    return out


def _tach(text):
    """Tach loi dan vao thanh tu: chu Latin theo dau cach, chu Han/Nhat tung chu."""
    out = []
    for i, dong in enumerate(x for x in text.splitlines() if x.strip()):
        for cum in dong.split():
            for m in re.finditer(r"[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]|[^\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]+", cum):
                out.append((m.group(0), i))
    return out


def khop_loi(text, tu):
    """Gan gio Whisper cho loi dung: khop chuoi tu, tu khong khop thi noi suy giua 2 tu da khop. Moi dong dan vao = 1 cau."""
    goc = _tach(text)
    nghe_ = []
    for w in tu:                                    # tach tu CJK dai thanh tung chu de khop
        p = [x[0] for x in _tach(w["chu"])] or [w["chu"]]
        d = (w["t1"] - w["t0"]) / len(p)
        nghe_ += [{"chu": c, "t0": w["t0"] + d * k, "t1": w["t0"] + d * (k + 1)} for k, c in enumerate(p)]
    chuan = lambda s: re.sub(r"[^\w]", "", s.lower())
    a, b = [chuan(x[0]) for x in goc], [chuan(w["chu"]) for w in nghe_]
    gio = [None] * len(goc)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n):
            gio[i + k] = (nghe_[j + k]["t0"], nghe_[j + k]["t1"])
    biet = [i for i, g in enumerate(gio) if g]
    if not biet:
        raise ValueError("Lời dán vào không khớp với lời nghe được trong đoạn nhạc này.")
    xs = [gio[i][0] for i in biet]
    for i in range(len(goc)):
        if gio[i] is None and biet[0] < i < biet[-1]:
            t = float(np.interp(i, biet, xs))
            gio[i] = (t, t + 0.25)
    return [{"chu": c, "t0": g[0], "t1": g[1], "doan": d} for (c, d), g in zip(goc, gio) if g]   # loi ngoai doan nhac: bo


def chia_cau(tu, het_bai=None, max_tu=5, max_cjk=9, giu=0.7):
    """Gom tu thanh cau ngan vua man hinh; cau tat khi cau sau bat dau hoac sau `giu` giay."""
    cau, cur = [], []
    for w in tu:
        w = dict(w, chu=re.sub(r"[,.!?;:\"“”、。！？…♪]+", "", w["chu"]))
        if not w["chu"]:
            continue
        if cur:
            cjk = la_cjk(w["chu"][0])
            dai = sum(len(x["chu"]) for x in cur) >= max_cjk if cjk else len(cur) >= max_tu
            if (w["t0"] - cur[-1]["t1"] > 0.6 or w.get("doan") != cur[-1].get("doan") or dai
                    or cjk != la_cjk(cur[-1]["chu"][0])):
                cau.append(cur)
                cur = []
        cur.append(w)
    if cur:
        cau.append(cur)
    out = []
    for i, c in enumerate(cau):
        het = c[-1]["t1"] + giu
        if i + 1 < len(cau):
            het = min(het, cau[i + 1][0]["t0"])
        if het_bai:
            het = min(het, het_bai)
        out.append({"tu": c, "het": max(het, c[-1]["t0"] + 0.15)})
    return out


# ------------------------------------------------------------------ ve chu
def _font(size, cjk):
    return ImageFont.truetype(FD + (r"\YuGothB.ttc" if cjk else r"\impact.ttf"), int(size))


def _xuoc(w, h, seed=7):
    """Mat na vet xuoc 0..1 cho chu trong nhu in cu."""
    r = np.random.RandomState(seed)
    m = np.full((h, w), 255, np.uint8)
    for _ in range(int(w * h / 9000)):
        x, y = r.randint(0, w), r.randint(0, h)
        a, l = r.uniform(0, np.pi), r.randint(12, 90)
        pts = [(x, y)]
        for _k in range(3):
            a += r.uniform(-0.5, 0.5)
            pts.append((int(pts[-1][0] + np.cos(a) * l / 3), int(pts[-1][1] + np.sin(a) * l / 3)))
        cv2.polylines(m, [np.array(pts, np.int32)], False, int(r.randint(0, 110)), int(r.choice([1, 1, 2])), cv2.LINE_AA)
    for _ in range(int(w * h / 2500)):
        cv2.circle(m, (r.randint(0, w), r.randint(0, h)), int(r.choice([1, 1, 2])), int(r.randint(0, 120)), -1)
    return m.astype(np.float32) / 255


def _em(p):
    p = min(max(p, 0.0), 1.0)
    return 1 - (1 - p) ** 3


class Lyric:
    def __init__(self, cau, kieu="bung", W=1080, H=1920, mau_dai=(138, 20, 24), xuoc=True):
        self.W, self.H, self.kieu, self.mau_dai = W, H, kieu, mau_dai
        self.k = W / 1080.0
        self.xuoc = _xuoc(W, H) if xuoc else None
        self.d = ImageDraw.Draw(Image.new("L", (1, 1)))
        self.cau = [self._xep(c, i) for i, c in enumerate(cau)]

    # moi chu cai: sprite alpha + vi tri dich (tam) + gio hien
    def _sprite(self, c, size):
        cjk = la_cjk(c)
        f = _font(size * (0.94 if cjk else 1), cjk)
        pad = int(size * 0.35)
        w, h = int(self.d.textlength(c, font=f)) + 2 * pad, int(size * 1.3) + 2 * pad
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).text((pad, pad), c, font=f, fill=255, stroke_width=int(size * 0.018) if cjk else 0)
        return np.asarray(im, np.uint8), pad, self.d.textlength(c, font=f)

    def _hang(self, tu, rong, cao, smax):
        """Chia tu thanh hang sao cho chu to nhat; tra ve (hang, co chu)."""
        cjk = la_cjk(tu[0]["chu"][0])
        tot = (None, 0)
        n = len(tu)
        for bits in range(1 << max(n - 1, 0)) if n <= 9 else [0]:
            hang, cur = [], [tu[0]]
            for i in range(1, n):
                if bits >> (i - 1) & 1:
                    hang.append(cur)
                    cur = []
                cur.append(tu[i])
            hang.append(cur)
            f = _font(100, cjk)
            dai = max(self.d.textlength(("" if cjk else " ").join(x["chu"] for x in h), font=f) for h in hang)
            s = min(smax, 100 * rong / dai, cao / len(hang) / 1.12)
            if s > tot[1] + 0.5:
                tot = (hang, s)
        return tot

    def _dat_hang(self, hang, s, x0, y0, rong, can, seed, out):
        r = np.random.RandomState(seed)
        for i, h in enumerate(hang):
            cjk = la_cjk(h[0]["chu"][0])
            f = _font(s * (0.94 if cjk else 1), cjk)
            cach = 0 if cjk else self.d.textlength(" ", font=f)
            tw = sum(self.d.textlength(w["chu"], font=f) for w in h) + cach * (len(h) - 1)
            x = x0 + (rong - tw) * can
            for w in h:
                for j, c in enumerate(w["chu"]):
                    sp, pad, cw = self._sprite(c, s)
                    out.append({"sp": sp, "x": x - pad + sp.shape[1] / 2, "y": y0 + i * s * 1.12 - pad + sp.shape[0] / 2,
                                "t": w["t0"] + 0.025 * j, "dx": r.uniform(0.3, 1.1) * s, "dy": r.uniform(-0.5, 0.5) * s,
                                "goc": r.uniform(-50, 50)})
                    x += cw
                x += cach

    def _xep(self, c, i):
        W, H, k, tu = self.W, self.H, self.k, c["tu"]
        o = {"t0": tu[0]["t0"], "het": c["het"], "chu": [], "i": i}
        if self.kieu in ("bung", "sau"):
            cao = H * 0.20
            hang, s = self._hang(tu, W * 0.86, cao, (210 if self.kieu == "bung" else 330) * k)
            th = len(hang) * s * 1.12
            y = H * 0.70 - th / 2 if self.kieu == "bung" else H * 0.155 - th / 2      # sau: ngang dinh dau; bung: duoi mat, tren vung nut TikTok
            self._dat_hang(hang, s, W * 0.07, y, W * 0.86, 0.0 if self.kieu == "bung" and i % 2 == 0 else (1.0 if self.kieu == "bung" else 0.5), i, o["chu"])
        elif self.kieu == "dai":
            n = len(tu)
            a, b = (tu[:(n + 1) // 2], tu[(n + 1) // 2:]) if n > 1 else (tu, [])
            for phan, y0 in ((a, H * 0.13), (b, H * 0.69)):
                if phan:
                    hang, s = self._hang(phan, W * 0.90, H * 0.165, 330 * k)
                    self._dat_hang(hang, s, W * 0.05, y0 + (H * 0.165 - len(hang) * s * 1.12) / 2, W * 0.90, 0.5, i, o["chu"])
        else:                                        # doc: chu Nhat xep doc; chu Latin moi tu 1 dong xoay doc
            cjk = la_cjk(tu[0]["chu"][0])
            if cjk:
                ds = [(ch, w["t0"] + (w["t1"] - w["t0"]) * j / len(w["chu"])) for w in tu for j, ch in enumerate(w["chu"])]
                cot = [ds] if len(ds) <= 6 else [ds[:(len(ds) + 1) // 2], ds[(len(ds) + 1) // 2:]]
                s = min(150 * k, H * 0.60 / max(len(x) for x in cot) / 1.08)
                for q, col in enumerate(cot):        # doc tu phai sang trai
                    cx = W * (0.87 if q == 0 else 0.13)
                    y = H * (0.16 if q == 0 else 0.22)
                    for ch, t in col:
                        sp, pad, cw = self._sprite(ch, s)
                        o["chu"].append({"sp": sp, "x": cx - pad - cw / 2 + sp.shape[1] / 2, "y": y - pad + sp.shape[0] / 2,
                                         "t": t, "dx": 0, "dy": -0.35 * s, "goc": 0})
                        y += s * 1.08
            else:
                n = len(tu)
                nua = (n + 1) // 2 if n > 2 else n
                for q, phan in enumerate((tu[:nua], tu[nua:])):
                    if not phan:
                        continue
                    txt = " ".join(w["chu"] for w in phan)
                    s = min(170 * k, 100 * H * 0.60 / self.d.textlength(txt, font=_font(100, False)))
                    f = _font(s, False)
                    y, cx = H * (0.15 if q == 0 else 0.20), W * (0.87 if q == 0 else 0.13)
                    for w in phan:
                        for j, ch in enumerate(w["chu"]):
                            sp, pad, cw = self._sprite(ch, s)
                            sp = np.ascontiguousarray(np.rot90(sp, -1))      # xoay phai 90 do, doc tu tren xuong
                            o["chu"].append({"sp": sp, "x": cx, "y": y - pad + sp.shape[0] / 2, "t": w["t0"] + 0.025 * j,
                                             "dx": 0, "dy": -0.35 * s, "goc": 0})
                            y += cw
                        y += self.d.textlength(" ", font=f)
        return o

    def lop(self, t):
        """Alpha chu 0..1 o giay t (HxW), None neu khong co chu."""
        for c in self.cau:
            if c["t0"] <= t < c["het"]:
                break
        else:
            return None
        A = np.zeros((self.H, self.W), np.uint8)
        for q in c["chu"]:
            p = (t - q["t"]) / 0.26
            if p < 0:
                continue
            e = _em(p + 0.12)
            sp, (h, w) = q["sp"], q["sp"].shape
            x, y = q["x"] + q["dx"] * (1 - e), q["y"] + q["dy"] * (1 - e)
            if e < 1:
                M = cv2.getRotationMatrix2D((w / 2, h / 2), q["goc"] * (1 - e), 1.0)
                sp = cv2.warpAffine(sp, M, (w, h), flags=cv2.INTER_LINEAR)
                sp = (sp * min(1.0, 0.35 + e)).astype(np.uint8)
            xi, yi = int(round(x - w / 2)), int(round(y - h / 2))
            a0, b0, a1, b1 = max(0, xi), max(0, yi), min(self.W, xi + w), min(self.H, yi + h)
            if a1 > a0 and b1 > b0:
                v = A[b0:b1, a0:a1]
                np.maximum(v, sp[b0 - yi:b1 - yi, a0 - xi:a1 - xi], out=v)
        al = A.astype(np.float32) / 255
        if self.xuoc is not None:
            al *= self.xuoc
        self.dang = c
        ra = min(1.0, max(0.0, (c["het"] - t) / 0.08))       # tat nhanh cuoi cau
        return al * ra

    def ve(self, fr, t, mat_na=None, mat_y=0.4):
        """Dan lyric len khung uint8 RGB. mat_na (0..1, HxW) = vung mo hinh, dung cho kieu 'sau'.
        mat_y = do cao mat trong khung (0..1): kieu 'dai' dua mat vao giua dai hinh."""
        al = self.lop(t)
        if self.kieu == "dai":
            fr = fr.copy()
            if al is None:
                return fr
            y0, y1 = int(self.H * 0.325), int(self.H * 0.665)
            o = int(min(max(mat_y * self.H - (y1 - y0) / 2, 0), self.H - (y1 - y0)))
            fr[y0:y1] = fr[o:o + y1 - y0].copy()
            nen = np.array(self.mau_dai, np.float32)
            for a, b in ((0, y0), (y1, self.H)):
                m = al[a:b][..., None]
                fr[a:b] = nen * (1 - m) + np.array((246, 238, 224), np.float32) * m
            return fr
        if al is None:
            return fr
        f = fr.astype(np.float32)
        c = self.dang
        if "toi" not in c:                         # nen sang -> chu toi mau, nen toi -> chu trang; chot 1 lan cho ca cau
            hop = [(q["x"], q["y"], q["sp"].shape) for q in c["chu"]]
            x0, x1 = max(0, int(min(x - s[1] / 2 for x, y, s in hop))), int(max(x + s[1] / 2 for x, y, s in hop))
            y0, y1 = max(0, int(min(y - s[0] / 2 for x, y, s in hop))), int(max(y + s[0] / 2 for x, y, s in hop))
            v = f[y0:y1:4, x0:x1:4].mean(2)
            if self.kieu == "sau" and mat_na is not None:
                g = v[mat_na[y0:y1:4, x0:x1:4] < 0.5]
                v = g if g.size else v
            elif self.kieu == "doc":               # 2 cot: chi do 2 mep
                v = f[y0:y1:4, np.r_[0:self.W // 5, self.W * 4 // 5:self.W]].mean(2)
            c["toi"] = float(np.median(v)) > 150
        nho = cv2.resize(al, (self.W // 8, self.H // 8), interpolation=cv2.INTER_AREA)
        bong = cv2.resize(cv2.GaussianBlur(nho, (0, 0), 2.4 * self.k + 0.1), (self.W, self.H)) * 0.42      # bong mo nhe cho de doc
        if self.kieu == "sau" and mat_na is not None:
            al, bong = al * (1 - mat_na), bong * (1 - mat_na)
        b_ = bong[..., None]
        f += ((255 if c["toi"] else 0) - f) * b_           # quang mo nguoc mau chu
        f += ((22 if c["toi"] else 250) - f) * al[..., None]
        return np.clip(f, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or a[0] != "nghe":
        sys.exit(__doc__)
    lay = lambda ten, mac=None: a[a.index(ten) + 1] if ten in a else mac
    tu = nghe(a[1], float(lay("--tu", 0)), float(lay("--dai")) if "--dai" in a else None, lay("--tieng"))
    if "--loi" in a:
        tu = khop_loi(open(lay("--loi"), encoding="utf-8-sig").read(), tu)
    json.dump({"tu": tu, "cau": chia_cau(tu)}, open(a[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Xong: %d tu, %d cau -> %s" % (len(tu), len(chia_cau(tu)), a[2]))
