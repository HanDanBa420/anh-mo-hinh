# -*- coding: utf-8 -*-
"""Phan loai bai trong thu muc 'nhac': nhac thuong / co giong nguoi noi, kem BPM va do dai.

Ten file duoc ghi them BPM + do dai o cuoi: "tac gia - tieu de [id] (109 BPM, 35s).m4a"
(bai co giong noi: "(LOI NOI, 109 BPM, 35s)"). Nhat ky ten cu -> moi: _work/doi_ten_nhac.csv.
Ket qua: nhac/_danh_sach_nhac.csv (mo bang Excel duoc). Cot 'loai':
  nhac      = nhac binh thuong
  loi_noi   = co giong nguoi noi (thuyet minh, huong dan) -> che do "ngau_nhien" se tranh
Nguoi dung sua tay cot 'loai' neu may doan sai; lan chay sau giu nguyen dong da sua (cot 'sua_tay' = x).

Chay:  python phan_loai_nhac.py            (chi phan tich bai moi)
       python phan_loai_nhac.py lai        (phan tich lai tat ca, van giu dong sua tay)
       python phan_loai_nhac.py pho <tu> <den>   (anh pho am cac bai xep hang tu..den de soi)
"""
import csv, os, re, sys, json, datetime
import numpy as np

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NHAC = os.path.join(GOC, "nhac")
CSV = os.path.join(NHAC, "_danh_sach_nhac.csv")
CACHE = os.path.join(GOC, "_work", "nhac_dac_trung.json")
DUOI = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".mp4", ".mov", ".webm")
SR, N, HOP = 16000, 512, 160          # 10 ms/khung
COT = ["loai", "bpm", "dai_giay", "diem_loi_noi", "sua_tay", "file"]
NHAT_KY = os.path.join(GOC, "_work", "doi_ten_nhac.csv")
_NHAN = re.compile(r" \((?:LỜI NÓI, )?\d+ BPM, \d+s\)$")


def goc(f):
    """ten bai khong co duoi file va khong co nhan (BPM, do dai)"""
    return _NHAN.sub("", os.path.splitext(f)[0])


def ten_co_nhan(f, r):
    bpm, dai = float(r["bpm"] or 0), float(r["dai_giay"] or 0)
    if bpm <= 0 or dai <= 0:
        return f
    nhan = f"{'LỜI NÓI, ' if r['loai'] == 'loi_noi' else ''}{round(bpm)} BPM, {round(dai)}s"
    return f"{goc(f)} ({nhan}){os.path.splitext(f)[1]}"


def gan_ten(rows, cache):
    """doi ten file nhac cho co BPM + do dai o cuoi; ghi nhat ky; doi khoa cache theo ten moi"""
    moi_lan = []
    for r in rows:
        f = r["file"]
        g = ten_co_nhan(f, r)
        if g == f or os.path.exists(os.path.join(NHAC, g)):
            continue
        os.rename(os.path.join(NHAC, f), os.path.join(NHAC, g))
        for k in [k for k in cache if k.split("|")[0] == f]:
            cache[g + "|" + k.split("|", 1)[1]] = cache.pop(k)
        moi_lan.append((f, g))
        r["file"] = g
    if moi_lan:
        co = os.path.exists(NHAT_KY)
        with open(NHAT_KY, "a", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            if not co:
                w.writerow(["ngay", "ten_cu", "ten_moi"])
            d = datetime.date.today().isoformat()
            for a, b in moi_lan:
                w.writerow([d, a, b])
    return len(moi_lan)


def _decode(p, toi_da=180):
    import beat as BT
    y = BT.decode(p, SR, 1)
    dur = len(y) / SR
    if dur > toi_da:                      # bai dai: lay doan giua
        a = int((dur - toi_da) / 2 * SR)
        y = y[a:a + toi_da * SR]
    return y, dur


def _stft(y):
    win = np.hanning(N).astype(np.float32)
    fr = np.lib.stride_tricks.sliding_window_view(np.pad(y, (N // 2, N // 2)), N)[::HOP]
    return np.abs(np.fft.rfft(fr * win, axis=1)).astype(np.float32)


def dac_trung(p):
    """cac dac trung giup tach giong noi:
    ngat  : ti le khung im lang ngan (nguoi noi ngat hoi giua cau; nhac gan nhu khong co)
    mod4  : nang luong dai giong noi (300-3400 Hz) dao dong 3-7 lan/giay (nhip am tiet)
    nhip  : do ro nhip trong (nhac co nhip deu, giong noi khong)
    giong : ti le nang luong dai giong noi so voi toan bo"""
    import beat as BT
    y, dur = _decode(p)
    if len(y) < SR * 3:
        return {"dai": dur, "bpm": 0, "ngat": 0, "mod4": 0, "nhip": 0, "giong": 0}
    S = _stft(y)
    f = np.fft.rfftfreq(N, 1 / SR)
    e_all = (S ** 2).sum(1) + 1e-9
    sp = (f >= 300) & (f <= 3400)
    e_sp = (S[:, sp] ** 2).sum(1) + 1e-9
    giong = float(np.median(e_sp / e_all))
    # ngat: khung (50 ms) yeu hon 15 dB so voi muc to thuong gap, trong doan co tieng
    rms = np.sqrt(np.convolve(e_all, np.ones(5) / 5, "same"))
    ref = np.percentile(rms, 90)
    co_tieng = rms > ref * 0.003
    ngat = float(np.mean(rms[co_tieng] < ref * 0.18)) if co_tieng.any() else 0.0
    # mod4: pho dao dong cua log nang luong dai giong noi, cua so 8 s
    le = np.log(e_sp)
    fps = SR / HOP
    w = int(8 * fps)
    tile = []
    for a in range(0, len(le) - w, w // 2):
        x = le[a:a + w] - np.convolve(le[a:a + w], np.ones(int(fps)) / int(fps), "same")
        P = np.abs(np.fft.rfft(x * np.hanning(w))) ** 2
        fm = np.fft.rfftfreq(w, 1 / fps)
        tong = P[(fm >= 0.5) & (fm <= 12)].sum() + 1e-9
        tile.append(P[(fm >= 3) & (fm <= 7)].sum() / tong)
    mod4 = float(np.median(tile)) if tile else 0.0
    # nhip: tu tuong quan cua onset (flux) o do tre 60-180 BPM
    L = np.log1p(S * 10)
    flux = np.maximum(np.diff(L, axis=0, prepend=L[:1]), 0).sum(1)
    flux -= np.convolve(flux, np.ones(16) / 16, "same")
    flux = np.maximum(flux, 0)
    env = flux - flux.mean()
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lo, hi = int(60 * fps / 180), int(60 * fps / 60)
    nhip = float(ac[lo:hi].max() / (ac[0] + 1e-9))
    bpm, _ = BT.tempo(flux, fps)
    return {"dai": round(dur, 1), "bpm": round(float(bpm), 1), "ngat": round(ngat, 4), "mod4": round(mod4, 4),
            "nhip": round(nhip, 4), "giong": round(giong, 4)}


def diem(d):
    """diem loi noi 0..1 (cang cao cang giong nguoi noi).
    Do tren video huong dan co nguoi thuyet minh (闲的发慌omo, video tieng Viet): nhip trong rat yeu (<0.1)
    VA nhieu khoang ngat giua cau (>0.19) -> diem 0.58-1.0. Nhac (ke ca nhac co hat, nhac khong trong)
    luon co 1 trong 2 dieu kien khong dat -> diem <= 0.33."""
    a = min(max((0.25 - d["nhip"]) / 0.2, 0), 1)       # khong co nhip trong deu
    b = min(max((d["ngat"] - 0.05) / 0.2, 0), 1)       # hay ngat quang nhu nguoi noi
    return round(a * b, 3)


def doc_csv():
    if not os.path.exists(CSV):
        return {}
    with open(CSV, encoding="utf-8-sig", newline="") as fh:
        return {r["file"]: r for r in csv.DictReader(fh)}


def ghi_csv(rows):
    rows = sorted(rows, key=lambda r: (r["loai"] != "nhac", r["file"].lower()))
    with open(CSV, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, COT)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in COT})


def main(lai=False, nguong=0.45, in_ra=True, doi_ten=True):
    fs = sorted(f for f in os.listdir(NHAC) if f.lower().endswith(DUOI))
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    cu = {goc(f): r for f, r in doc_csv().items()}
    rows = []
    for i, f in enumerate(fs):
        p = os.path.join(NHAC, f)
        key = f"{f}|{os.path.getsize(p)}"
        if lai or key not in cache:
            try:
                cache[key] = dac_trung(p)
            except Exception as e:
                print("loi", f, e)
                continue
            if i % 20 == 0 and in_ra:
                print(f"  {i + 1}/{len(fs)}", flush=True)
                json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
        d = cache[key]
        sc = diem(d)
        r = {"loai": "loi_noi" if sc >= nguong else "nhac", "bpm": d["bpm"], "dai_giay": d["dai"],
             "diem_loi_noi": sc, "sua_tay": "", "file": f}
        c = cu.get(goc(f))
        if c and c.get("sua_tay", "").strip():                  # giu dong nguoi dung da sua
            r["loai"], r["sua_tay"] = c["loai"], c["sua_tay"]
        rows.append(r)
    n_doi = gan_ten(rows, cache) if doi_ten else 0
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    ghi_csv(rows)
    if n_doi and in_ra:
        print(f"Da ghi BPM + do dai vao ten {n_doi} file (nhat ky: {NHAT_KY})")
    n = sum(r["loai"] != "nhac" for r in rows)
    if in_ra:
        print(f"{len(rows)} bai: {len(rows) - n} nhac, {n} co loi noi -> {CSV}")
    return rows


def pho(tu, den, ra=None):
    """anh pho am (0-4 kHz, 12 s doan giua) cua cac bai xep theo diem loi noi giam dan, de soi bang mat"""
    from PIL import Image, ImageDraw, ImageFont
    rows = sorted(doc_csv().values(), key=lambda r: -float(r["diem_loi_noi"] or 0))[tu:den]
    fo = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 15)
    tiles = []
    for r in rows:
        y, _ = _decode(os.path.join(NHAC, r["file"]), 12)
        S = _stft(y)[:, :129]                                  # 0-4 kHz
        D = 20 * np.log10(S.T[::-1] + 1e-6)
        D = np.clip((D - (D.max() - 70)) / 70, 0, 1)
        im = Image.fromarray((D * 255).astype(np.uint8)).resize((600, 110))
        t = Image.new("RGB", (600, 132), "black")
        t.paste(im.convert("RGB"), (0, 22))
        ImageDraw.Draw(t).text((4, 2), f"{r['diem_loi_noi']}  {r['loai']}  {r['file'][:52]}", font=fo, fill="yellow")
        tiles.append(t)
    S = Image.new("RGB", (1204, 134 * ((len(tiles) + 1) // 2)), "white")
    for k, t in enumerate(tiles):
        S.paste(t, ((k % 2) * 604, (k // 2) * 134))
    ra = ra or os.path.join(GOC, "_work", f"pho_nhac_{tu}_{den}.jpg")
    S.save(ra, quality=85)
    return ra


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "pho":
        print(pho(int(a[1]), int(a[2])))
    else:
        main(lai=bool(a and a[0] == "lai"))
