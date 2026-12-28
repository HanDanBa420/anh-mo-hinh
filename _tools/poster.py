# -*- coding: utf-8 -*-
"""Poster tu dong tu 1 anh: python poster.py <anh> [--tieu_de RX-78] [--nhat ガンダム] [--phu "dong nho"] [--tk ten] [--mau 1,3] [--ti_le 9:16|3:4] [--mau_nhan #c8102e]
6 mau: 1 chu sau lung, 2 nen mau phang (thay nen), 3 tap chi, 4 bia hop, 5 dien anh, 6 khung tranh. Mau 1,3,4,6 giu nguyen nen anh; 5 lam mo + toi nen. Ket qua: ket qua/poster/<ten>_<so>.jpg + _tat_ca.jpg"""
import argparse, os, colorsys, unicodedata, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import title_card as TC
TOOLS = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(TOOLS); RA = os.path.join(ROOT, "ket qua", "poster")
FT = {"minh": ("yumindb.ttf", 0), "goth": ("YuGothB.ttc", 0), "imp": ("impact.ttf", 0), "bahn": ("bahnschrift.ttf", 0), "viet": ("segoeuib.ttf", 0), "han": ("msyhbd.ttc", 0), "hanm": ("simsun.ttc", 0)}
TEN = {1: "Chữ sau lưng", 2: "Nền màu", 3: "Tạp chí", 4: "Bìa hộp", 5: "Điện ảnh", 6: "Khung tranh"}
co_dau = lambda s: any(ord(c) > 126 and not ("\u2e80" <= c <= "\uffef") for c in s); la_cjk = lambda s: any("\u2e80" <= c <= "\uffef" for c in s)
def font(k, co, s=""):
    if co_dau(s): k = "viet"
    if la_cjk(s) and k in ("imp", "bahn", "viet"): k = "goth"
    if la_cjk(s):                                              # chu Han gian the khong co trong font Nhat
        try: s.encode("cp932")
        except UnicodeEncodeError: k = "hanm" if k == "minh" and os.path.exists("C:/Windows/Fonts/simsun.ttc") else "han"
    f, i = FT[k]; return ImageFont.truetype("C:/Windows/Fonts/" + f, max(6, int(co)), index=i)
def rong(s, f, g=0): return sum(f.getlength(c) for c in s) + g * max(0, len(s) - 1)
def vua(k, s, r, toi_da, g=0.0):
    """co chu lon nhat de dong s rong <= r"""
    c = toi_da; f = font(k, c, s); w = rong(s, f, g * c); return min(c, c * r / max(w, 1))
def chu(im, s, x, y, k, co, mau, g=0.0, neo="g", bong=0, xoay=0):
    """ve 1 dong; y = giua dong chu; neo g/t/p = giua/trai/phai; g = gian theo co chu"""
    f = font(k, co, s); w = rong(s, f, g * co); b = f.getbbox(s); h = b[3] - b[1]; dem = int(co * .35) + 4; L = Image.new("L", (int(w) + 2 * dem, int(h) + 2 * dem), 0); d = ImageDraw.Draw(L); X = dem - (f.getbbox(s[0])[0] if len(s) and neo == "t" else 0)
    for c in s: d.text((X, dem - b[1]), c, font=f, fill=255); X += f.getlength(c) + g * co
    if xoay: L = L.rotate(xoay, expand=True, resample=Image.BICUBIC)
    x0 = int({"g": x - L.width / 2, "t": x - dem, "p": x - L.width + dem}[neo]); y0 = int(y - L.height / 2)
    if bong:
        M = Image.new("L", im.size, 0); M.paste(L, (x0, y0)); M = M.filter(ImageFilter.GaussianBlur(co * .16)); im.paste((0, 0, 0), (0, 0), M.point(lambda v: int(v * bong)))
    im.paste(tuple(mau), (x0, y0), L); return h
def doc_chu(im, s, x, y, k, co, mau, bong=0):
    for i, c in enumerate(s):
        if c in "ー-–": chu(im, "|" if c != "ー" else "ー", x, y + i * co * 1.08, k, co, mau, bong=bong, xoay=90 if c == "ー" else 0)
        else: chu(im, c, x, y + i * co * 1.08, k, co, mau, bong=bong)
def mat_na(path, im):
    """mat na mo hinh, dung chung bo nho voi moi cong cu"""
    import mat_na_chu; return mat_na_chu.chung(path, im.size)
def mau_nhan(a, m):
    """mau ruc noi bat nhat tren mo hinh"""
    k = 200 / max(a.shape[:2]); x = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); w = cv2.resize(m, (x.shape[1], x.shape[0])) > 160; h = cv2.cvtColor(x, cv2.COLOR_RGB2HSV)[w].astype(np.float32); h = h[(h[:, 1] > 90) & (h[:, 2] > 70)]
    if len(h) < 60: return (178, 34, 40)
    t = np.bincount((h[:, 0] / 7.5).astype(int) % 24, weights=(h[:, 1] / 255) ** 1.5 * h[:, 2] / 255, minlength=24); t = t + .6 * (np.roll(t, 1) + np.roll(t, -1)); H = int(np.argmax(t)); r = colorsys.hsv_to_rgb(((H + .5) * 7.5 / 180) % 1, .82, .72); return tuple(int(v * 255) for v in r)
def lam(a, nap=None):
    """ve tung mau, tra (so mau, anh). a: cac o tham so nhu dong lenh. nap(duong dan) -> (anh, mat na) de dung lai anh da doc"""
    N = lambda s: unicodedata.normalize("NFC", s).strip(); en = N(a.tieu_de).upper() or "GUNPLA"; jp = N(a.nhat) or TC.DICH.get(en, "") or ("模型" if en == "GUNPLA" else ""); phu = N(a.phu); tk = N(a.tk); tk = tk and "@" + tk.lstrip("@"); W, H = (1440, 2560) if a.ti_le == "9:16" else (1680, 2240)
    im, mk = (nap or doc)(a.anh); ch = chinh_cua(a.chinh, a.anh); M = np.asarray(mk); A = np.asarray(im); ys, xs = np.where(M > 128)
    if len(xs) < 500: raise SystemExit("LOI: khong tach duoc mo hinh trong anh nay")
    bx = [np.percentile(xs, .5), np.percentile(ys, .3), np.percentile(xs, 99.5), np.percentile(ys, 99.7)]; cot = M[int(bx[1]):int(bx[3])].astype(np.float32).sum(0); tx = float((cot ** 1.5 * np.arange(len(cot))).sum() / (cot ** 1.5).sum()); nh = tuple(int(a.mau_nhan[i:i + 2], 16) for i in (1, 3, 5)) if a.mau_nhan.startswith("#") and len(a.mau_nhan) == 7 else mau_nhan(A, M); print("Mau nhan: #%02x%02x%02x" % nh); toi = tuple(int(v * .22) for v in nh)
    def cat(w, h, dinh=None):
        """cat anh phu kin w x h; dinh = vi tri dinh dau mong muon (ti le cao). Tra ve anh, mat na, vi tri dau"""
        k = max(w / im.width, h / im.height) * max(ch["z"], 1); cw, c_h = w / k, h / k; x0 = min(max(tx - cw / 2, 0), im.width - cw); lo, hi = bx[0], bx[2]
        if hi - lo < cw: x0 = min(max((lo + hi) / 2 * .5 + tx * .5 - cw / 2, 0), im.width - cw)
        y0 = min(max(bx[1] - (dinh or .2) * c_h, 0), im.height - c_h); x0 = min(max(x0 - ch["dx"] * cw, 0), im.width - cw); y0 = min(max(y0 - ch["dy"] * c_h, 0), im.height - c_h); b = (max(0, x0), max(0, y0), min(im.width, x0 + cw), min(im.height, y0 + c_h)); return im.resize((w, h), Image.LANCZOS, box=b), mk.resize((w, h), Image.LANCZOS, box=b), max(0, (bx[1] - y0) / c_h)
    def doc_mo(im1, tren, duoi, mau=(0, 0, 0)):
        t = np.linspace(0, 1, im1.height)[:, None]; g = np.clip((.3 - t) / .3, 0, 1) ** 1.6 * tren + np.clip((t - .62) / .38, 0, 1) ** 1.4 * duoi; im1.paste(mau, (0, 0), Image.fromarray((np.repeat(np.clip(g, 0, 1), im1.width, 1) * 255).astype(np.uint8)))
    def sang_vung(i, y0, y1): return float(np.asarray(i.convert("L").crop((0, int(y0), i.width, int(y1)))).mean())
    vien = lambda i, m, d=34, n=3, mau=(255, 255, 255): ImageDraw.Draw(i).rectangle((d, d, i.width - d - 1, i.height - d - 1), outline=mau, width=n)
    def m1():
        i, m, dau = cat(W, H, .24); goc = i.copy(); s = jp or en; k = "minh" if jp else "imp"; co = vua(k, s, W * .92, H * .3); y = max(co * .62 + 70, min(H * .42, dau * H + co * .22)); nen = sang_vung(i, y - co / 2, y + co / 2); toi_ = nen < 160; mau = (250, 250, 250) if toi_ else (26, 26, 30); doc_mo(i, .5, .72) if toi_ else None
        chu(i, s, W / 2, y, k, co, mau, bong=.35 if toi_ else 0); c2 = i.copy(); g2 = goc; doc_mo(g2, 0, .72) if toi_ else doc_mo(g2, 0, .55, (250, 250, 252)); toi_ or doc_mo(c2, 0, .55, (250, 250, 252)); c2.paste(g2, (0, 0), m); chu(c2, en, W / 2, H - 170, "bahn", vua("bahn", en, W * .7, 70, .22), mau, .22, bong=.4 if toi_ else 0)
        if phu: chu(c2, phu, W / 2, H - 110, "viet", 32, (225, 225, 228) if toi_ else (70, 70, 76))
        vien(c2, m, mau=(255, 255, 255) if toi_ else (40, 40, 44)); return c2
    def m2():
        i = Image.new("RGB", (W, H), nh); t = np.linspace(1.12, .72, H)[:, None, None]; i = Image.fromarray(np.clip(np.asarray(i) * t, 0, 255).astype(np.uint8)); s = jp or en; n = min(len(s), 6) if jp else 0
        if jp:
            co = min(H * .74 / (n * 1.08), W * .4); y0 = H * .54 - (n - 1) * co * 1.08 / 2; sang_ = tuple(min(255, int(v * 1.0 + 38)) for v in nh); doc_chu(i, s[:6], 60 + co / 2, y0, "goth", co, sang_)
        else: chu(i, en, W / 2, H * .3, "imp", vua("imp", en, W * 1.02, H * .4), tuple(min(255, v + 38) for v in nh))
        Y2, X2 = np.where(M > 60); b = [max(0, int(np.percentile(X2, .02)) - 6), max(0, int(Y2.min()) - 6), min(im.width, int(np.percentile(X2, 99.98)) + 6), min(im.height, int(Y2.max()) + 6)]; cr = im.crop(b); cm = mk.crop(b); k = min(W * .97 / cr.width, H * .76 / cr.height) * ch["z"]; z = (int(cr.width * k), int(cr.height * k)); cr, cm = cr.resize(z, Image.LANCZOS), cm.resize(z, Image.LANCZOS); e = np.asarray(cm).astype(np.float32) / 255; e = np.clip((cv2.erode(e, np.ones((3, 3))) - .08) / .84, 0, 1); cm = Image.fromarray((e * 255).astype(np.uint8)); px, py = min(W - z[0] - 20, max((W - z[0]) // 2, int(W * .58 - z[0] / 2))), int(H * .87 - z[1]); px, py = px + int(ch["dx"] * W), py + int(ch["dy"] * H)
        bg = Image.new("L", (W, H), 0); bg.paste(cm, (px + 26, py + 30)); i.paste(toi, (0, 0), bg.filter(ImageFilter.GaussianBlur(34)).point(lambda v: int(v * .62))); i.paste(cr, (px, py), cm)
        chu(i, en, 80, 118, "bahn", vua("bahn", en, W * .62, 96, .04), (255, 255, 255), .04, "t"); 
        if phu: chu(i, phu, 80, 196, "viet", 32, (255, 255, 255), 0, "t")
        ImageDraw.Draw(i).line((80, H - 118, W - 80, H - 118), fill=(255, 255, 255), width=3); return i
    def m3():
        i, m, dau = cat(W, H, .17); goc = i.copy(); sg = sang_vung(i, 0, H * .2) > 160; sd = sang_vung(i, H * .78, H) > 165; nd, md, mp = ((250, 250, 252), (28, 28, 32), (70, 70, 76)) if sd else ((0, 0, 0), (255, 255, 255), (235, 235, 238)); doc_mo(i, 0 if sg else .55, 0); doc_mo(i, 0, .8, nd); co = vua("imp", en, W * .93, H * .2); y = 80 + co * .5; chu(i, en, W / 2, y, "imp", co, nh if sg else (255, 255, 255)); g2 = goc.copy(); doc_mo(g2, 0, .8, nd); mm = np.asarray(m).copy(); mm[: int(max(0, y - co * .5))] = 0
        i.paste(g2, (0, 0), m); X = 84
        if jp: chu(i, jp, X, H - 330, "minh", vua("minh", jp, W * .78, 170), md, 0, "t", bong=0 if sd else .45)
        ImageDraw.Draw(i).rectangle((X, H - 205, X + 130, H - 197), fill=nh); 
        if phu: chu(i, phu, X, H - 150, "viet", 40, mp, 0, "t", bong=0 if sd else .4)
        return i
    def m4():
        b = int(W * .19); i = Image.new("RGB", (W, H), (244, 243, 239)); hh = int(H * .8); q, m, _ = cat(W - b, hh, .1); i.paste(q, (b, 0)); d = ImageDraw.Draw(i); d.rectangle((0, 0, b - 1, hh), fill=nh); s = jp or en
        if jp: co = min(b * .7, hh * .8 / (len(s) * 1.08)); doc_chu(i, s, b / 2, 90 + co / 2, "goth", co, (255, 255, 255))
        else: chu(i, s, b / 2, hh / 2, "imp", vua("imp", s, hh * .85, b * .72), (255, 255, 255), xoay=90)
        d.rectangle((0, hh, W, hh + 12), fill=(24, 24, 26)); co = vua("imp", en, W * .9, (H - hh) * .44); chu(i, en, 70, hh + 60 + co * .5, "imp", co, (24, 24, 26), 0, "t"); chu(i, phu or jp or "", 72, H - 96, "goth", 40, (90, 90, 94), .08, "t") if (phu or jp) else None
        return i
    def m5():
        i, m, _ = cat(W, H, .2); x = np.asarray(i).astype(np.float32); mm = np.asarray(m).astype(np.float32) / 255; w = 1 - cv2.dilate(mm, np.ones((9, 9))); r = 22; w1 = cv2.GaussianBlur(w, (0, 0), r) + 1e-3; bg = cv2.GaussianBlur(x * w[..., None], (0, 0), r) / w1[..., None]; g = bg.mean(-1, keepdims=True); bg = (bg * .6 + g * .4) * .34; yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); vg = 1 - .45 * np.clip(((xx / W - .5) ** 2 * 2.6 + (yy / H - .45) ** 2 * 2.0) - .1, 0, 1)
        y = bg * (1 - mm[..., None]) + x * mm[..., None]; y = y * vg[..., None]; i = Image.fromarray(np.clip(y, 0, 255).astype(np.uint8)); doc_mo(i, .5, 1.0); k = int(H * .055); d = ImageDraw.Draw(i); d.rectangle((0, 0, W, k), fill=(0, 0, 0)); d.rectangle((0, H - k, W, H), fill=(0, 0, 0)); co = vua("bahn", en, W * .82, 150, .3); chu(i, en, W / 2, H - 420, "bahn", co, (240, 238, 232), .3)
        if jp: chu(i, jp, W / 2, H - 300, "minh", vua("minh", jp, W * .6, 66, .35), (205, 200, 190), .35)
        if phu: chu(i, phu, W / 2, H - 225, "viet", 30, (165, 162, 155))
        return i
    def m6():
        i = Image.new("RGB", (W, H), (242, 240, 235)); l = int(W * .075); hh = int(H * .74); q, m, _ = cat(W - 2 * l, hh, .16); i.paste(q, (l, l)); y = l + hh; r = H - y; s = jp or en; co = vua("minh", s, W * .6, r * .24, .12); chu(i, s, W / 2, y + r * .36, "minh", co, (28, 28, 30), .12)
        if jp: chu(i, en, W / 2, y + r * .59, "bahn", vua("bahn", en, W * .6, 36, .32), (90, 88, 84), .32)
        if phu: chu(i, phu, W / 2, y + r * .75, "viet", 28, (125, 122, 116))
        return i
    ds = [int(x) for x in a.mau.split(",") if x.strip() in "123456"]
    for n, j in enumerate(ds):
        i = {1: m1, 2: m2, 3: m3, 4: m4, 5: m5, 6: m6}[j]()
        if tk: xx, yy, ne = {1: (W / 2, H - 66, "g"), 2: (W - 80, H - 72, "p"), 3: (W - 84, H - 100, "p"), 4: (W - 70, H - 96, "p"), 5: (W / 2, H - 185 if not phu else H - 178, "g"), 6: (W / 2, H - 62, "g")}[j]; chu(i, tk, xx, yy, "viet", 30, {4: (90, 90, 94), 6: (125, 122, 116), 1: (235, 235, 238) if sang_vung(i, H - 90, H - 45) < 160 else (70, 70, 76)}.get(j, (235, 235, 238))) if ne == "g" else chu(i, tk, xx, yy, "viet", 30, (70, 70, 76) if j == 3 and sang_vung(i, H - 140, H - 70) > 165 else {4: (90, 90, 94)}.get(j, (235, 235, 238)), 0, ne)
        yield j, i
def doc(p):
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB"); im.thumbnail((3400, 3400), Image.LANCZOS); return im, mat_na(p, im)
def chinh_cua(c, khoa):
    """nguoi dung keo / phong to mo hinh trong khung: {khoa: {dx, dy, z}} (dx, dy theo ti le khung)"""
    if isinstance(c, str): import json; c = json.load(open(c, encoding="utf-8")) if c else {}
    q = (c or {}).get(str(khoa)) or (c or {}).get(os.path.basename(str(khoa))) or {}; return dict(dx=float(q.get("dx", 0)), dy=float(q.get("dy", 0)), z=min(max(float(q.get("z", 1)), .4), 4), a=q.get("a"))
def main():
    p = argparse.ArgumentParser(); p.add_argument("anh"); p.add_argument("--tieu_de", default=""); p.add_argument("--nhat", default=""); p.add_argument("--phu", default=""); p.add_argument("--tk", default=""); p.add_argument("--mau", default="1,2,3,4,5,6"); p.add_argument("--ti_le", default="9:16"); p.add_argument("--mau_nhan", default=""); p.add_argument("--chinh", default=""); a = p.parse_args()
    os.makedirs(RA, exist_ok=True); goc = os.path.splitext(os.path.basename(a.anh))[0][:40]; ds = [x for x in a.mau.split(",") if x.strip() in "123456"]; L = []; W, H = (1440, 2560) if a.ti_le == "9:16" else (1680, 2240)
    for n, (j, i) in enumerate(lam(a)):
        f = os.path.join(RA, "%s_poster%d.jpg" % (goc, j)); i.save(f, quality=94, subsampling=0); print("Xong: %s (%s)" % (f, TEN[j])); print("TIEN_DO %d/%d" % (n + 1, len(ds)), flush=True); L.append((j, i.resize((480, int(480 * H / W)), Image.LANCZOS)))
    if len(L) > 1:
        c = 3; hh = L[0][1].height + 50; v = Image.new("RGB", (c * 490, hh * ((len(L) + 2) // 3)), (18, 18, 20))
        for n, (j, x) in enumerate(L): X, Y = n % c * 490 + 5, n // c * hh; v.paste(x, (X, Y + 44)); chu(v, "%d  %s" % (j, TEN[j]), X + 4, Y + 23, "viet", 24, (255, 210, 80), 0, "t")
        v.save(os.path.join(RA, goc + "_tat_ca.jpg"), quality=90)
if __name__ == "__main__": main()
