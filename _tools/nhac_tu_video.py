# -*- coding: utf-8 -*-
"""Tach nhac cua moi video trong 'mau video' (ca thu muc con) thanh mp3 trong 'nhac' de dung clip.

- Bo qua video da tach roi (trung so id / ten) va video co nhac TRUNG voi bai da co trong 'nhac'
  (so van tay nhip: cung bai, lech doan van nhan ra).
- Neu bai trung chinh la ban video .mp4 de san trong 'nhac' (vd SnapTik 7424/7655) thi thay bang mp3,
  ban .mp4 chuyen sang 'file trung' (ghi vao file trung/danh sach.txt).
- Xong thi goi phan_loai_nhac: do BPM, do dai, loc giong noi, ghi (BPM, do dai) vao ten.
Nhat ky: _work/nhac_tu_video.csv (video -> mp3 / trung voi bai nao).

Chay:  python nhac_tu_video.py          (chi tach video moi)
       python nhac_tu_video.py thu      (chi in ra se lam gi, khong ghi file)
"""
import csv, os, re, shutil, subprocess, sys, datetime
import numpy as np

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAU = os.path.join(GOC, "mau video")
NHAC = os.path.join(GOC, "nhac")
TRUNG = os.path.join(GOC, "file trung")
NHAT_KY = os.path.join(GOC, "_work", "nhac_tu_video.csv")
VID = (".mp4", ".mov", ".webm", ".mkv")
AUD = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg") + VID
SR, FPS = 11025, 20
NGUONG = 0.7             # tuong quan nhip >= nguong VA pho giong >= NGUONG_PHO -> cung 1 bai
NGUONG_PHO = 0.8         # (do tren mau: ban trung that 0.99-1.0; nhac khac nhip giong nhau chi 0.05-0.57)


def so_id(ten):
    m = re.findall(r"\d{17,20}", ten)
    return m[-1] if m else None


def van_tay(p):
    """(nhip, pho): nhip = muc tang nang luong 20 khung/giay; pho = nang luong 24 dai tan (log)"""
    import beat as BT
    y = BT.decode(p, SR, 1)
    hop = SR // FPS
    n = len(y) // hop
    if n < FPS * 3:
        return None
    fr = y[:n * hop].reshape(n, hop) * np.hanning(hop)
    S = np.abs(np.fft.rfft(fr, axis=1))
    L = np.log1p(np.stack([S[:, a:b].sum(1) for a, b in ((1, 8), (8, 30), (30, 120), (120, hop // 2))], 1) * 10)
    on = np.maximum(np.diff(L, axis=0, prepend=L[:1]), 0).sum(1)
    ed = np.unique(np.geomspace(1, hop // 2, 25).astype(int))
    B = np.log1p(np.stack([S[:, a:b].sum(1) for a, b in zip(ed[:-1], ed[1:])], 1) * 10)
    return on - np.convolve(on, np.ones(10) / 10, "same"), B


def _lech(a, b):
    """truot doan giua (toi da 10 s) cua a doc theo b -> (tuong quan lon nhat, do lech khung)"""
    m = min(len(a), 10 * FPS)
    s0 = (len(a) - m) // 2
    t = a[s0:s0 + m]
    if len(b) < m:
        return 0.0, 0
    t = (t - t.mean()) / (t.std() + 1e-9)
    c = np.correlate(b, t, "valid")
    cs, cs2 = np.cumsum(np.r_[0, b]), np.cumsum(np.r_[0, b ** 2])
    mu = (cs[m:] - cs[:-m]) / m
    sd = np.sqrt(np.maximum((cs2[m:] - cs2[:-m]) / m - mu ** 2, 1e-12))
    r = c / (m * sd)
    k = int(np.argmax(r))
    return float(r[k]), k - s0


def giong_nhau(va, vb):
    """(do khop nhip, do giong pho tai cho khop) giua 2 van tay; thu ca 2 chieu"""
    if va is None or vb is None:
        return 0.0, 0.0
    (oa, A), (ob, B) = va, vb
    r1, r2 = _lech(oa, ob), _lech(ob, oa)
    if r2[0] > r1[0]:
        (A, B), (sc, lag) = (B, A), r2
    else:
        sc, lag = r1
    i0, i1 = max(0, -lag), min(len(A), len(B) - lag)
    if i1 - i0 < FPS * 3:
        return sc, 0.0
    X, Y = A[i0:i1] - A[i0:i1].mean(0), B[i0 + lag:i1 + lag] - B[i0 + lag:i1 + lag].mean(0)
    return sc, float((X * Y).sum() / np.sqrt((X * X).sum() * (Y * Y).sum() + 1e-9))


def main(thu=False):
    vids = [os.path.join(d, f) for d, ds, fs in os.walk(MAU) for f in sorted(fs) if f.lower().endswith(VID)
            if not ds.sort()]
    nhac = sorted(f for f in os.listdir(NHAC) if f.lower().endswith(AUD))
    da_co_id = {so_id(f): f for f in nhac if so_id(f)}
    da_co_ten = {re.sub(r" \(.*BPM.*\)$", "", os.path.splitext(f)[0]): f for f in nhac}
    print(f"{len(vids)} video mau, {len(nhac)} bai trong nhac. Dang lay van tay...", flush=True)
    kho = {f: van_tay(os.path.join(NHAC, f)) for f in nhac}
    ghi = []
    for v in vids:
        stem = os.path.splitext(os.path.basename(v))[0]
        i = so_id(stem)
        cu = da_co_id.get(i) if i else da_co_ten.get(stem)
        if cu and not cu.lower().endswith(VID):
            print(f"  da co      {stem[:60]}  ({cu[:40]})")
            continue
        vt = van_tay(v)
        best, ten_best = 0.0, None
        for f, b in kho.items():
            sc, ph = giong_nhau(vt, b)
            if sc >= NGUONG and ph > best:
                best, ten_best = ph, f
        thay_mp4 = ten_best is not None and best >= NGUONG_PHO and ten_best.lower().endswith(VID) and \
            (so_id(ten_best) == i or ten_best == cu)
        if best >= NGUONG_PHO and not thay_mp4:
            print(f"  TRUNG {best:.2f} {stem[:50]}  ~  {ten_best[:50]}")
            ghi.append((v, "", f"trung voi {ten_best} ({best:.2f})"))
            continue
        ra = os.path.join(NHAC, stem + ".mp3")
        print(f"  tach mp3   {stem[:60]}" + (f"  (thay ban mp4 {ten_best[:30]})" if thay_mp4 else ""))
        if thu:
            continue
        import beat as BT
        r = subprocess.run([BT.ff, "-hide_banner", "-loglevel", "error", "-y", "-i", v, "-vn", "-c:a", "libmp3lame",
                            "-q:a", "2", ra], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0 or not os.path.exists(ra):
            print("    loi:", r.stderr[-200:])
            continue
        kho[os.path.basename(ra)] = vt
        ghi.append((v, ra, "tach mp3"))
        if thay_mp4:
            os.makedirs(TRUNG, exist_ok=True)
            shutil.move(os.path.join(NHAC, ten_best), os.path.join(TRUNG, ten_best))
            kho.pop(ten_best, None)
            with open(os.path.join(TRUNG, "danh sach.txt"), "a", encoding="utf-8") as fh:
                fh.write(f"file trung\\{ten_best}  ->  nhac\\{os.path.basename(ra)} (da doi sang mp3 {datetime.date.today()})\n")
            ghi.append((os.path.join(NHAC, ten_best), os.path.join(TRUNG, ten_best), "ban mp4 thay bang mp3"))
    if thu:
        return
    if ghi:
        co = os.path.exists(NHAT_KY)
        with open(NHAT_KY, "a", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            if not co:
                w.writerow(["ngay", "video", "mp3", "ghi_chu"])
            for a, b, c in ghi:
                w.writerow([datetime.date.today().isoformat(), os.path.relpath(a, GOC), os.path.relpath(b, GOC) if b else "", c])
    import phan_loai_nhac as PL
    PL.main()


if __name__ == "__main__":
    main(thu=bool(sys.argv[1:] and sys.argv[1] == "thu"))
