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
import unicodedata

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MAU = os.path.join(__import__("noi_luu").MODELS, "whisper-medium")
GOI = __import__("noi_luu").GOI_WHISPER
FD = r"C:\Windows\Fonts"
KIEU = {"bung": "Chữ to bung từng từ", "sau": "Chữ nằm sau mô hình", "doc": "Chữ dọc hai bên", "xep": "Chữ đứng xếp từ trên xuống", "dai": "Dải màu trên dưới"}
TAT = ["sau", "dai"]  # nguoi dung tat 02 (2026-12-22: dau mo hinh che mat chu) va 04 (2026-12-25: dai mau tren duoi); ham van giu, plan cu ghi 2 kieu nay thi ve bang chu bung


# ------------------------------------------------------------------ nghe loi
def la_cjk(c):
    return "\u3000" <= c <= "\u9fff" or "\uac00" <= c <= "\ud7af" or "\uff00" <= c <= "\uffef"


def nghe(path, tu=0.0, dai=None, tieng=None):
    """Tra ve danh sach tu [{chu, t0, t1, doan}], gio tinh tu `tu`."""
    sys.path.insert(0, GOI)
    import imageio_ffmpeg
    from faster_whisper import WhisperModel
    dau = float(int(max(0.0, tu - 5)))   # nghe rong them 5 giay 2 dau: bat dau giua cau hat thi Whisper hay doan sai
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", path]      # giai ma ca bai roi moi cat (tua -ss vao mp3 lam Whisper nghe hong)
    raw = subprocess.run(cmd + ["-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], stdout=subprocess.PIPE, check=True).stdout
    au = np.frombuffer(raw, np.float32)
    au = au[int(dau * 16000):int((tu + dai + 5) * 16000) if dai else None].copy()
    m = WhisperModel(MAU, device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 4))
    ca_bai = (dai or len(au) / 16000) > 45
    kw = dict(temperature=0.0, max_new_tokens=200) if ca_bai else dict(temperature=[0.0, 0.4])      # doan khong loi hay bi lap vong rat lau -> chan do dai
    tot, diem = [], -1.0
    for tg in [tieng] if tieng else [None, "en", "ja"] if (dai or len(au) / 16000) <= 45 else [None]:      # bai dai: nghe 1 luot thoi
        segs, _ = m.transcribe(au, language=tg, multilingual=tg is None, beam_size=5, word_timestamps=True,
                               condition_on_previous_text=False, vad_filter=False, **kw)
        out, d = [], 0.0
        for i, s in enumerate(segs):
            if dai is None or dai > 45:                       # nghe ca bai: bao tien do
                print("TIEN_DO %d/%d" % (min(s.end, len(au) / 16000), len(au) / 16000), flush=True)
            if (s.no_speech_prob > 0.8 and s.avg_logprob < -1.0) or s.compression_ratio > 5 or (s.compression_ratio > 2.4 and s.no_speech_prob > 0.6):      # chu lap vong = may bia o doan khong hat
                continue
            for w in s.words or []:
                chu, t0, t1 = w.word.strip(), float(w.start) + dau - tu, float(w.end) + dau - tu
                if not chu or t1 <= 0.1 or (dai and t0 >= dai):      # ngoai doan nhac
                    continue
                d += w.probability
                if out and out[-1]["doan"] == i and not w.word.startswith(" ") and not la_cjk(chu[0]) and not la_cjk(out[-1]["chu"][-1]):
                    out[-1]["chu"] += chu                # Whisper tach 1 tu Latin thanh nhieu manh (manh sau khong co dau cach dau)
                    out[-1]["t1"] = round(t1, 3)
                else:
                    out.append({"chu": chu, "t0": round(max(0.0, t0), 3), "t1": round(t1, 3), "doan": i})
        if d > diem:
            tot, diem = out, d
        s_ = dai or len(au) / 16000
        if len(tot) >= (0.6 if s_ <= 45 else 0.25) * s_:       # du chu roi, khoi nghe lai
            break
    return tot


# ------------------------------------------------------------------ khop loi dan vao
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
    dong = {}
    for i, (c, d) in enumerate(goc):
        dong.setdefault(d, []).append(i)
    for ds in dong.values():                         # dong chi khop le te (vd chu "the") = dong nay khong nam trong doan nhac
        if sum(gio[i] is not None for i in ds) < max(1, 0.34 * len(ds)):
            for i in ds:
                gio[i] = None
    biet = [i for i, g in enumerate(gio) if g]
    if not biet:
        raise ValueError("Lời dán vào không khớp với lời nghe được trong đoạn nhạc này.")
    xs = [gio[i][0] for i in biet]
    for i in range(len(goc)):
        if gio[i] is None and biet[0] < i < biet[-1]:
            k = next(j for j, x in enumerate(biet) if x > i)
            if (xs[k] - xs[k - 1]) / (biet[k] - biet[k - 1]) < 0.08:      # khong du cho cho cac tu thieu -> khong hat o day
                continue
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
    i = 1
    while i < len(cau):                              # manh qua ngan (chop 1 cai la mat) -> gop vao cau truoc neu cung he chu va lien nhau
        c, t = cau[i], cau[i - 1]
        sau = cau[i + 1][0]["t0"] if i + 1 < len(cau) else c[-1]["t1"] + giu
        if (sau - c[0]["t0"] < 0.6 and c[0]["t0"] - t[-1]["t1"] < 0.5 and la_cjk(c[0]["chu"][0]) == la_cjk(t[-1]["chu"][0])
                and len(t) + len(c) <= (12 if len(c) == 1 else 9)):      # 1 chu le (duoi cau) luon ve cau truoc
            cau[i - 1] = t + c
            del cau[i]
        else:
            i += 1
    for c in cau:                                    # Whisper hay keo tu dau cau som ra khoang lang truoc do -> doi sat luc hat
        if c[0]["t1"] - c[0]["t0"] > 0.6:
            c[0]["t0"] = round(c[0]["t1"] - 0.4, 3)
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
VIET = re.compile("[\u0102\u0103\u0110\u0111\u0128\u0129\u0168\u0169\u01a0\u01a1\u01af\u01b0\u1ea0-\u1ef9]")
_LATIN = [r"\impact.ttf"]
_CJK = [r"\YuGothB.ttc"]


def _chon_cjk(text):
    """Font dau tien co du chu: Nhat (Yu Gothic) -> Trung gian the (YaHei) -> Han (Malgun)."""
    cs = {c for c in text if la_cjk(c)}
    tot = (-1, _CJK[0])
    for ten in (r"\YuGothB.ttc", r"\msyhbd.ttc", r"\malgunbd.ttf"):
        if os.path.isfile(FD + ten):
            f = ImageFont.truetype(FD + ten, 40)
            thieu = bytes(f.getmask("\uffff"))
            tot = max(tot, (sum(bytes(f.getmask(c)) != thieu for c in cs), ten), key=lambda x: x[0])
    return tot[1]


def _font(size, cjk):
    return ImageFont.truetype(FD + (_CJK[0] if cjk else _LATIN[0]), int(size))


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
    def __init__(self, cau, kieu="bung", W=1080, H=1920, mau_dai=(138, 20, 24), xuoc=True, co=1.0, canh=""):
        self.canh = canh                                    # cot chu doc: '' = tren | giua | cheo (trai goc duoi, phai goc tren)
        self.co = min(max(float(co or 1), 0.4), 1.6)       # co chu chung (1 = mac dinh)
        self.W, self.H, self.kieu, self.mau_dai = W, H, kieu, mau_dai
        self.k = W / 1080.0
        self.xuoc = _xuoc(W, H) if xuoc else None
        self.d = ImageDraw.Draw(Image.new("L", (1, 1)))
        _LATIN[0] = r"\seguibl.ttf" if any(VIET.search(w["chu"]) for c in cau for w in c["tu"]) else r"\impact.ttf"   # Impact thieu dau tieng Viet
        _CJK[0] = _chon_cjk("".join(w["chu"] for c in cau for w in c["tu"]))
        self.dang, self.cau = None, []
        for i, c in enumerate(cau):
            self.kieu = c.get("kieu") if c.get("kieu") in KIEU else kieu        # moi cau co the co kieu rieng
            self.canh = c.get("canh", canh)
            self.kieu = "bung" if self.kieu in TAT else self.kieu
            self.cau.append(dict(self._xep(c, i), kieu=self.kieu))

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
        tot, tot_lech = (None, 0), 0
        n = len(tu)
        # <= 9 tu: thu moi cach ngat; nhieu hon: chia deu 1-4 hang
        cach_ngat = range(1 << max(n - 1, 0)) if n <= 9 else [sum(1 << (n * j // h - 1) for j in range(1, h)) for h in (1, 2, 3, 4)]
        for bits in cach_ngat:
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
            lech = dai                                # co chu bang nhau thi chon cach ngat can hon (hang dai nhat ngan nhat)
            if s > tot[1] + 0.5 or (abs(s - tot[1]) <= 0.5 and lech < tot_lech - 1):
                tot, tot_lech = (hang, s), lech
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
        W, H, k, tu, m = self.W, self.H, self.k, c["tu"], self.co
        o = {"t0": tu[0]["t0"], "het": c["het"], "chu": [], "i": i}
        if self.kieu in ("bung", "sau"):
            cao = H * 0.20
            rg = W * max(0.86, min(0.94, 0.86 * m))       # khung chu; chu to hon khung thi tu xuong hang
            hang, s = self._hang(tu, min(rg, W * 0.86 * m), cao * m, (210 if self.kieu == "bung" else 330) * k * m)
            th = len(hang) * s * 1.12
            y = H * 0.70 - th / 2 if self.kieu == "bung" else H * 0.155 - th / 2      # sau: ngang dinh dau; bung: duoi mat, tren vung nut TikTok
            self._dat_hang(hang, s, (W - rg) / 2, y, rg, 0.0 if self.kieu == "bung" and i % 2 == 0 else (1.0 if self.kieu == "bung" else 0.5), i, o["chu"])
        elif self.kieu == "dai":
            n = len(tu)
            a, b = (tu[:(n + 1) // 2], tu[(n + 1) // 2:]) if n > 1 else (tu, [])
            for phan, y0 in ((a, H * 0.13), (b, H * 0.69)):
                if phan:
                    hang, s = self._hang(phan, W * min(0.96, 0.90 * m), H * 0.165 * min(m, 1.3), 330 * k * m)
                    self._dat_hang(hang, s, W * 0.05, y0 + (H * 0.165 - len(hang) * s * 1.12) / 2, W * 0.90, 0.5, i, o["chu"])
        else:                                        # doc: chu Nhat xep doc; chu Latin moi tu 1 dong xoay doc
            cjk = la_cjk(tu[0]["chu"][0])
            if cjk:
                ds = [(ch, w["t0"] + (w["t1"] - w["t0"]) * j / len(w["chu"])) for w in tu for j, ch in enumerate(w["chu"])]
                cot = [ds] if len(ds) <= 6 else [ds[:(len(ds) + 1) // 2], ds[(len(ds) + 1) // 2:]]
                s = min(150 * k * m, H * 0.60 * min(m, 1.15) / max(len(x) for x in cot) / 1.08)
                for q, col in enumerate(cot):        # doc tu phai sang trai
                    cx = W * (0.87 if q == 0 else 0.13)
                    y = H * (0.16 if q == 0 else 0.22)
                    for ch, t in col:
                        sp, pad, cw = self._sprite(ch, s)
                        o["chu"].append({"sp": sp, "x": cx - pad - cw / 2 + sp.shape[1] / 2, "y": y - pad + sp.shape[0] / 2,
                                         "t": t, "dx": 0, "dy": -0.35 * s, "goc": 0})
                        y += s * 1.08
            elif self.kieu == "xep":                 # chu Latin dung thang, moi chu cai 1 hang, cot trai truoc roi cot phai
                hoa = [dict(w, chu=w["chu"].upper()) for w in tu]
                f0 = _font(100, False)
                def do(ch): b = f0.getbbox(ch); return b[1], b[3] - b[1]
                def dai(ws): return sum(max(do(ch)[1], 22) + 13 for w in ws for ch in w["chu"]) + 42 * (len(ws) - 1)
                def chia(q):                         # chia tu thanh q cot lien tiep, cot dai nhat ngan nhat
                    if q == 1 or len(hoa) == 1: return [hoa]
                    import itertools
                    return min(([hoa[a:b] for a, b in zip((0,) + c_, c_ + (len(hoa),))] for c_ in itertools.combinations(range(1, len(hoa)), min(q, len(hoa)) - 1)), key=lambda x: max(map(dai, x)))
                cao = H * 0.64 * min(m, 1.1)
                cot = chia(2)
                s = min(150 * k * m, 100 * cao / max(map(dai, cot)))
                if s < 92 * k * m and len(hoa) > 2:                       # cau dai: 2 cot sat nhau moi ben de chu khong be qua
                    c4 = chia(4)
                    s4 = min(104 * k * m, 100 * cao / max(map(dai, c4)))
                    if s4 > s * 1.12: cot, s = c4, s4
                X = {1: (0.13,), 2: (0.13, 0.87), 3: (0.10, 0.23, 0.88), 4: (0.10, 0.225, 0.775, 0.90)}[len(cot)]
                if self.canh == "cheo" and len(cot) in (2, 4): X = X[len(cot) // 2:] + X[:len(cot) // 2]      # cheo goc: doc goc tren phai truoc, roi goc duoi trai
                for q, ws in enumerate(cot):
                    y = H * (0.13 + 0.035 * (q % 2))
                    for w in ws:
                        for j, ch in enumerate(w["chu"]):
                            sp, pad, cw = self._sprite(ch, s)
                            tr, ca = (v * s / 100 for v in do(ch))
                            o["chu"].append({"sp": sp, "x": W * X[q] - pad - cw / 2 + sp.shape[1] / 2, "y": y - tr - pad + sp.shape[0] / 2,
                                             "t": w["t0"] + 0.035 * j, "dx": 0, "dy": -0.35 * s, "goc": 0})
                            y += max(ca, 0.22 * s) + 0.13 * s
                        y += 0.42 * s
            else:
                n = len(tu)
                nua = (n + 1) // 2 if n > 2 else n
                for q, phan in enumerate((tu[:nua], tu[nua:])):
                    if not phan:
                        continue
                    txt = " ".join(w["chu"] for w in phan)
                    s = min(170 * k * m, 100 * H * 0.60 * min(m, 1.15) / self.d.textlength(txt, font=_font(100, False)))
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
            if self.canh in ("giua", "cheo"):
                for ben in (0, 1):                   # doi ca nhom cot moi ben theo mep muc that
                    q = [x for x in o["chu"] if (x["x"] > W / 2) == bool(ben)]
                    if not q:
                        continue
                    mep = []
                    for x in q:
                        h = np.flatnonzero(x["sp"].max(1) > 60)
                        if h.size:
                            y0 = x["y"] - x["sp"].shape[0] / 2
                            mep += [y0 + h[0], y0 + h[-1]]
                    if not mep:
                        continue
                    a, b = min(mep), max(mep)
                    d = H * 0.48 - (a + b) / 2 if self.canh == "giua" else H * 0.07 - a if ben else H * 0.86 - b
                    for x in q:
                        x["y"] += d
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
        if al is None:
            return fr
        kieu = self.dang["kieu"]
        if kieu == "dai":
            fr = np.array(fr, dtype=np.uint8, copy=True)
            y0, y1 = int(self.H * 0.325), int(self.H * 0.665)
            o = int(min(max(mat_y * self.H - (y1 - y0) / 2, 0), self.H - (y1 - y0)))
            fr[y0:y1] = fr[o:o + y1 - y0].copy()
            nen = np.array(self.mau_dai, np.float32)
            for a, b in ((0, y0), (y1, self.H)):
                m = al[a:b][..., None]
                fr[a:b] = nen * (1 - m) + np.array((246, 238, 224), np.float32) * m
            return fr
        f = fr.astype(np.float32)
        c = self.dang
        if "toi" not in c:                         # nen sang -> chu toi mau, nen toi -> chu trang
            hop = [(q["x"], q["y"], q["sp"].shape) for q in c["chu"]]
            x0, x1 = max(0, int(min(x - s[1] / 2 for x, y, s in hop))), int(max(x + s[1] / 2 for x, y, s in hop))
            y0, y1 = max(0, int(min(y - s[0] / 2 for x, y, s in hop))), int(max(y + s[0] / 2 for x, y, s in hop))
            v = f[y0:y1:4, x0:x1:4].mean(2)
            if kieu == "sau" and mat_na is not None:
                g = v[mat_na[y0:y1:4, x0:x1:4] < 0.5]
                v = g if g.size else v
            elif kieu in ("doc", "xep"):               # 2 cot: chi do 2 mep
                v = f[y0:y1:4, np.r_[0:self.W // 5, self.W * 4 // 5:self.W]].mean(2)
            c["toi"] = float(np.median(v)) > 150
            c["m"], c["tm"], c["o"] = float(c["toi"]), t, (x0, x1, y0, y1)
        else:                                      # sang anh khac ma nen duoi chu doi han thi chu doi mau theo (co do tre de khong nhap nhay), chuyen mem 0.2 giay
            a0, a1, b0, b1 = c["o"]
            v = f[::4, np.r_[0:self.W // 5, self.W * 4 // 5:self.W]][b0 // 4:b1 // 4].mean(2) if kieu in ("doc", "xep") else f[b0:b1:4, a0:a1:4].mean(2)
            x = float(np.median(v))
            can = x > 150 if (x < 100 or x > 185) else c["toi"]
            c["cho"] = c.get("cho", 0.0) + abs(t - c["tm"]) if can != c["toi"] else 0.0
            if c["cho"] > 0.22:                    # nen moi phai giu yen 0.22 giay (luc chuyen canh hay thoang toi / thoang sang) moi doi mau
                c["toi"], c["cho"] = can, 0.0
            c["m"] += float(np.clip(float(c["toi"]) - c["m"], -abs(t - c["tm"]) / 0.2, abs(t - c["tm"]) / 0.2))
            c["tm"] = t
        m_ = c["m"]
        nho = cv2.resize(al, (self.W // 8, self.H // 8), interpolation=cv2.INTER_AREA)
        nho = cv2.GaussianBlur(nho, (0, 0), 2.4 * self.k + 0.1)
        # quang mo nhe nguoc mau chu; cho nen gan trung mau chu (chu den de len ao den) thi quang dam hon de van doc duoc
        lum = cv2.GaussianBlur(cv2.resize(f.mean(2), (nho.shape[1], nho.shape[0]), interpolation=cv2.INTER_AREA), (0, 0), 3 * self.k + 0.1)
        thieu = np.clip(1.3 - np.abs(lum - (250 - 228 * m_)) / 110, 0, 1)
        bong = cv2.resize(np.clip(nho * (0.42 + 1.0 * thieu), 0, 0.88), (self.W, self.H))
        if kieu == "sau" and mat_na is not None:
            al, bong = al * (1 - mat_na), bong * (1 - mat_na)
        b_ = bong[..., None]
        f += (255 * m_ - f) * b_           # quang mo nguoc mau chu
        f += ((250 - 228 * m_) - f) * al[..., None]
        return np.clip(f, 0, 255).astype(np.uint8)


def doc_gio(text):
    """Loi co san gio (.lrc: [mm:ss.xx] / .srt) -> [{chu, t0, het}], gio tinh tu dau bai; None neu la loi thuong."""
    text = text.replace("\r", "")
    srt = re.findall(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)[^\n]*\n(.*?)(?=\n\s*\n|\Z)", text, re.S)
    g = lambda h, m, s, k: int(h) * 3600 + int(m) * 60 + int(s) + float("0." + k)
    if srt:
        return [{"chu": " ".join(re.sub(r"<[^>]+>", "", x[8]).split()), "t0": g(*x[:4]), "het": g(*x[4:8])} for x in srt if x[8].strip()]
    out = []
    for d in text.split("\n"):
        moc = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", d)
        chu = re.sub(r"\[[^\]]*\]|<\d+:[\d.:]+>", "", d).strip()
        out += [{"chu": chu, "t0": int(m) * 60 + float(s.replace(":", "."))} for m, s in moc]
    if not out:
        return None
    out.sort(key=lambda x: x["t0"])
    for i, x in enumerate(out):
        x["het"] = out[i + 1]["t0"] if i + 1 < len(out) else x["t0"] + 4
    return [x for x in out if x["chu"]]


def gon(cau, tu=0.0):
    """Cau (co gio tung tu) -> dang gon cho phan mem: {chu, t0, het, gio:[...]}, gio cong them `tu` (gio trong bai)."""
    out = []
    for c in cau:
        tu_ = []                                     # tu CJK nhieu chu -> tung chu, de mo() tach lai ra dung so tu
        for w in c["tu"]:
            p = [x[0] for x in _tach(w["chu"])]
            tu_ += [{"chu": x, "t0": w["t0"] + (w["t1"] - w["t0"]) * k / len(p)} for k, x in enumerate(p)]
        if not tu_:
            continue
        c = dict(c, tu=tu_)
        cs = [w["chu"] for w in tu_]
        chu = "".join(x if i == 0 or (la_cjk(x[0]) and la_cjk(cs[i - 1][-1])) else " " + x for i, x in enumerate(cs))
        out.append({"chu": chu, "t0": round(c["tu"][0]["t0"] + tu, 2), "het": round(c["het"] + tu, 2),
                    "gio": [round(w["t0"] + tu, 2) for w in c["tu"]]})
    return out


def mo(cau, lech=0.0):
    """Nguoc voi gon(): dang trong plan -> dang de ve. Thieu / lech so tu (nguoi dung sua chu) thi chia deu gio trong cau."""
    out = []
    for c in cau:
        cs = [x[0] for x in _tach(unicodedata.normalize("NFC", re.sub(r"\s+", " ", c.get("chu", ""))))]
        t0, het = float(c["t0"]) - lech, float(c["het"]) - lech
        if not cs or het <= t0:
            continue
        g = [float(x) - lech for x in c.get("gio") or []]
        if len(g) != len(cs) or abs(g[0] - t0) > 0.02 or g[-1] >= het:
            b = min(0.4, 0.65 * (het - t0) / len(cs))
            g = [t0 + b * i for i in range(len(cs))]
        out.append({"tu": [{"chu": x, "t0": a, "t1": a + 0.2} for x, a in zip(cs, g)], "het": het, "kieu": c.get("kieu"), **({"canh": c["canh"]} if "canh" in c else {})})
    return sorted(out, key=lambda c: c["tu"][0]["t0"])


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or a[0] != "nghe":
        sys.exit(__doc__)
    lay = lambda ten, mac=None: a[a.index(ten) + 1] if ten in a else mac
    t_dau, dai = float(lay("--tu", 0)), float(lay("--dai")) if "--dai" in a else None
    loi = open(lay("--loi"), encoding="utf-8-sig").read() if "--loi" in a else ""
    co_gio = doc_gio(loi) if loi.strip() else None
    if co_gio is not None:
        ra = [c for c in co_gio if c["het"] > t_dau and (dai is None or c["t0"] < t_dau + dai)]
        print("Loi co san gio (LRC/SRT): %d cau trong doan nhac" % len(ra))
    else:
        if not os.path.isdir(GOI) or not os.path.isfile(os.path.join(MAU, "model.bin")):
            sys.exit("LOI_LYRIC Máy này chưa có Whisper (_tools/_goi_whisper + _tools/models/whisper-medium). Dán lời dạng .lrc/.srt có sẵn giờ thì vẫn dùng được.")
        print("Dang nghe nhac...", flush=True)
        tu = nghe(a[1], t_dau, dai, lay("--tieng"))
        if not tu:
            sys.exit("LOI_LYRIC Không nghe thấy lời hát trong đoạn nhạc này.")
        if loi.strip():
            try:
                tu = khop_loi(unicodedata.normalize("NFC", loi), tu)
            except ValueError as e:
                sys.exit("LOI_LYRIC " + str(e))
        ra = gon(chia_cau(tu, dai), t_dau)
    json.dump({"cau": ra}, open(a[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Xong: %d cau -> %s" % (len(ra), a[2]))
