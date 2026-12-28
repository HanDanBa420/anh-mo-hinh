"""Dung highlight game (CS2) 16:9 - cat theo kill, chuyen canh o moi diem cat, giu am thanh game.
Cach dung: python cs2_highlight.py <plan.json>

plan.json:
{
  "thu_muc": "G:/anh mo hinh/clip lam edit",
  "ra": "G:/anh mo hinh/ket qua/video/CS2_xxx.mp4",
  "doan": [ {"file": "a.mp4", "kills": [5.9]}, {"file": "b.mp4", "kills": [1.1, 2.4]}, ... ],  # dung theo thu tu nay
  "truoc": 1.0, "sau": 0.45,          # giay truoc kill dau / sau kill cuoi cua moi doan
  "truoc_dau": 2.0,                    # doan dau dai hon de title card hien
  "gop": 1.6,                          # 2 kill cach nhau < gop giay -> chung 1 doan
  "chuyen_canh": "manh", "seed": 1,
  "tieu_de": "RAMPAGE", "tieu_de_nhat": "猛攻", "kieu_tieu_de": "nhat_anh", "tieu_de_giay": 1.6,
  "vien": "mong",                      # chi hien cung tieu de
  "lop_phu": true, "so_lop_phu": 4, "lop_phu_giay": 1.4,
  "am_thanh_game": true,               # false = video cam
  "fade_out": 1.2
}
"""
import os, sys, json, subprocess
import numpy as np
import cv2
import imageio_ffmpeg
import transitions as TL
import title_card as TC
import clip_fx as CF

FF = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS, SR = 1920, 1080, 30, 44100
LOP_PHU_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lop_phu")
LOP_PHU = ["vet_sang_phim", "vet_sang_nhieu_mau", "vet_sang_am_1", "vet_sang_am_6"]
PAD = 0.4  # doc du ra 2 dau doan de lam chuyen canh


def log(*a):
    print(*a, flush=True)


def read_video(path, start, dur):
    p = subprocess.run([FF, "-loglevel", "error", "-ss", f"{max(0, start):.3f}", "-t", f"{dur:.3f}", "-i", path,
                        "-vf", f"fps={FPS},scale={W}:{H}:in_color_matrix=" + __import__("clip_fx").ma_tran(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True)
    a = np.frombuffer(p.stdout, np.uint8)
    n = len(a) // (W * H * 3)
    fr = list(a[:n * W * H * 3].reshape(n, H, W, 3))
    lead = int(round(max(0, -start) * FPS))          # bu khung neu start < 0
    return [fr[0]] * lead + fr if fr else fr


def read_audio(path, start, dur):
    p = subprocess.run([FF, "-loglevel", "error", "-ss", f"{max(0, start):.3f}", "-t", f"{dur:.3f}", "-i", path,
                        "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    a = np.frombuffer(p.stdout, np.float32).reshape(-1, 2)
    lead = int(round(max(0, -start) * SR))
    return np.concatenate([np.zeros((lead, 2), np.float32), a])


def duration(path):
    out = subprocess.run([FF, "-i", path], capture_output=True, text=True, errors="ignore").stderr
    for line in out.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 1e9


def build_segments(plan):
    pre, post, gap = plan.get("truoc", 1.0), plan.get("sau", 0.45), plan.get("gop", 1.6)
    segs = []
    for d in plan["doan"]:
        path = os.path.join(plan["thu_muc"], d["file"])
        L = duration(path)
        ks = sorted(d["kills"])
        groups = [[ks[0]]]
        for k in ks[1:]:
            if k - groups[-1][-1] < gap:
                groups[-1].append(k)
            else:
                groups.append([k])
        for g in groups:
            p = plan.get("truoc_dau", 2.0) if not segs else pre
            s = max(0.0, g[0] - p)
            e = min(L - 0.05, g[-1] + post)
            segs.append({"path": path, "s": s, "e": e, "kills": g})
    return segs


def load_leak(name, start, dur):
    cap = cv2.VideoCapture(os.path.join(LOP_PHU_DIR, name + ".mp4"))
    sf = cap.get(cv2.CAP_PROP_FPS) or 30
    n_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    start = min(start, max(0.0, n_src / sf - dur - 0.1))
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    out = []
    while len(out) < int(round(dur * FPS)):
        ok, fr = cap.read()
        if not ok:
            break
        fr = __import__("clip_fx").cv2_709(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))   # giu dung ve cu cua vet sang
        h, w = fr.shape[:2]
        sc = max(960 / w, 540 / h)
        fr = cv2.resize(fr, (int(w * sc + .5), int(h * sc + .5)), interpolation=cv2.INTER_AREA)
        y0, x0 = (fr.shape[0] - 540) // 2, (fr.shape[1] - 960) // 2
        out.append(fr[y0:y0 + 540, x0:x0 + 960])
    cap.release()
    return out


def screen(frame, leak, k):
    L = cv2.resize(leak, (W, H)).astype(np.float32) / 255 * k
    a = frame.astype(np.float32) / 255
    return ((1 - (1 - a) * (1 - L)) * 255).astype(np.uint8)


def main(plan_path):
    plan = json.load(open(plan_path, encoding="utf8"))
    out = plan["ra"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    segs = build_segments(plan)
    n = len(segs)
    cc = plan.get("chuyen_canh", "manh")
    if not cc or cc == "tat":                       # cat thang, khong hieu ung
        names = ["cat_thang"] * max(1, n - 1)
        trd = [0.0] * len(names)
    else:
        names = TL.sequence(cc, max(1, n - 1), plan.get("seed", 1))
        trd = [TL.LIB[x][1] for x in names]
    log(f"{n} doan:", [(os.path.basename(s['path']), round(s['s'], 2), round(s['e'], 2)) for s in segs])
    log("Chuyen canh:", names[:n - 1])

    # timeline: doan i chiem [T[i], T[i+1]); diem cat c giua doan c-1 va c
    lens = [s["e"] - s["s"] for s in segs]
    T = np.concatenate([[0], np.cumsum(lens)])
    total = float(T[-1])
    nfr = int(round(total * FPS))

    # doc khung + am thanh (kem PAD 2 dau)
    vids, auds = [], []
    for s in segs:
        st = s["s"] - PAD
        vids.append(read_video(s["path"], st, s["e"] - s["s"] + 2 * PAD))
        auds.append(read_audio(s["path"], st, s["e"] - s["s"] + 2 * PAD))
    padf = int(round(PAD * FPS))

    def seg_frame(i, t_local):  # t_local tinh tu s (co the am toi -PAD)
        fr = vids[i]
        k = int(round(t_local * FPS)) + padf
        return fr[min(max(k, 0), len(fr) - 1)]

    # tieu de
    show_title = bool(plan.get("tieu_de"))
    t_title = float(plan.get("tieu_de_giay", 1.6))
    if show_title:
        TC.W, TC.H = W, H
        t_rgb, t_a = TC.render(plan.get("kieu_tieu_de", "nhat_anh"), plan["tieu_de"], plan.get("tieu_de_nhat", ""))

    # vet sang: quet qua cac diem cat sau phan tieu de
    leaks = []
    if plan.get("lop_phu", True) and n > 1:
        dur = float(plan.get("lop_phu_giay", 1.4))
        cuts = [T[c] for c in range(1, n) if T[c] > t_title + 0.5]
        k = int(plan.get("so_lop_phu", 4))
        if cuts:
            pick = [cuts[int(round(j * (len(cuts) - 1) / max(1, k - 1)))] for j in range(min(k, len(cuts)))]
            pick = sorted(set(pick))
            for j, c in enumerate(pick):
                leaks.append((c - dur / 2, dur, load_leak(LOP_PHU[j % 4], 1.0 + j * 0.7, dur)))

    tmp_v = out[:-4] + "_tmpv.mp4"
    proc = subprocess.Popen([FF, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                             "-pix_fmt", "yuv420p", tmp_v], stdin=subprocess.PIPE)
    fo = float(plan.get("fade_out", 1.2))
    for f in range(nfr):
        t = f / FPS
        i = int(np.searchsorted(T, t, side="right") - 1)
        i = min(i, n - 1)
        frame = seg_frame(i, t - T[i])
        # chuyen canh quanh diem cat gan nhat
        for c in (i, i + 1):
            if 1 <= c < n:
                d = trd[c - 1]
                if d > 0 and abs(t - T[c]) < d / 2:
                    p = (t - (T[c] - d / 2)) / d
                    A = seg_frame(c - 1, t - T[c - 1])
                    B = seg_frame(c, t - T[c])
                    frame = TL.LIB[names[c - 1]][0](A, B, p)
                    frame = np.clip(frame, 0, 255).astype(np.uint8)
        for (l0, ld, lfr) in leaks:
            if l0 <= t < l0 + ld and lfr:
                u = (t - l0) / ld
                env = min(1.0, u / 0.25, (1 - u) / 0.3)
                frame = screen(frame, lfr[min(int((t - l0) * FPS), len(lfr) - 1)], 0.9 * env)
        if show_title and t < t_title:
            k = min(1.0, (t_title - t) / 0.15)           # hien du tu khung dau, tat nhanh o cuoi
            fr = frame.astype(np.float32)
            frame = (fr * (1 - t_a * k) + t_rgb * t_a * k).astype(np.uint8)
            if plan.get("vien"):
                bf = CF.border(frame, plan["vien"])
                frame = bf if k >= 1 else cv2.addWeighted(bf, k, frame, 1 - k, 0)
        if t > total - fo:
            frame = (frame.astype(np.float32) * max(0, (total - t) / fo)).astype(np.uint8)
        proc.stdin.write(np.ascontiguousarray(frame).tobytes())
    proc.stdin.close()
    proc.wait()

    # am thanh: noi cac doan, crossfade dung bang chuyen canh
    ns = int(round(total * SR))
    mixa = np.zeros((ns + SR, 2), np.float32)
    pads = int(round(PAD * SR))
    for i in range(n):
        a = auds[i]
        # cat thang: van tron am 2 dau 12ms de khong bi tieng "tach"
        dl = max(trd[i - 1] / 2, 0.006) if i > 0 else 0.0
        dr = max(trd[i] / 2, 0.006) if i < n - 1 else 0.0
        t0, t1 = T[i] - dl, T[i + 1] + dr
        s0 = int(round(t0 * SR)); s1 = int(round(t1 * SR))
        src0 = pads + int(round(-dl * SR))
        L = min(s1 - s0, len(a) - src0)
        if L <= 0:
            continue
        chunk = a[src0:src0 + L].copy()
        env = np.ones(L, np.float32)
        if dl > 0:
            m = min(L, int(2 * dl * SR)); env[:m] *= np.linspace(0, 1, m)
        if dr > 0:
            m = min(L, int(2 * dr * SR)); env[-m:] *= np.linspace(1, 0, m)
        mixa[max(0, s0):max(0, s0) + L] += chunk * env[:, None]
    mixa = mixa[:ns]
    fi = int(0.05 * SR); mixa[:fi] *= np.linspace(0, 1, fi)[:, None]
    fon = int(fo * SR); mixa[-fon:] *= np.linspace(1, 0, fon)[:, None]
    peak = float(np.abs(mixa).max() or 1)
    if peak > 0.98:
        mixa *= 0.98 / peak
    wav = out[:-4] + "_tmpa.f32"
    mixa.astype(np.float32).tofile(wav)

    if plan.get("am_thanh_game", True):
        subprocess.run([FF, "-loglevel", "error", "-y", "-i", tmp_v, "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", wav,
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
    else:
        os.replace(tmp_v, out)
    silent = out[:-4] + "_khong_tieng.mp4"
    subprocess.run([FF, "-loglevel", "error", "-y", "-i", tmp_v if os.path.exists(tmp_v) else out,
                    "-c:v", "copy", "-an", silent], check=True)
    for x in (tmp_v, wav):
        if os.path.exists(x):
            os.remove(x)
    kills = sum(len(s["kills"]) for s in segs)
    log(f"Xong: {out}  {n} doan, {kills} kill, {total:.1f}s")


if __name__ == "__main__":
    main(sys.argv[1])
