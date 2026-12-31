"""Edit clip theo nhip (TikTok 9:16) - bo vien, chong rung, bam mo hinh, dong bo mau,
cat theo beat cua nhac hoac video mau, chuyen canh + hieu ung am thanh, chu dong, canh ket.
Cach dung: python clip_edit.py <plan.json>

plan.json (bat buoc: "thu_muc", "ra", va "nhac" HOAC "video_mau"). Duong dan dung dau / :
{
  "thu_muc": "G:/anh mo hinh/clip lam edit",
  "ra": "G:/anh mo hinh/ket qua/video/CLIP_edit.mp4",

  "nhac": "ten bai.mp3",   # file trong thu muc "nhac" (hoac 1 phan ten, hoac "ngau_nhien"); uu tien hon video_mau
  "nhac_tu": "tu_dong",                    # giay bat dau trong bai, "tu_dong" = doan soi dong nhat
  "nhip_canh": 0.55,                       # do dai canh mong muon (giay) - tu lam tron theo beat
  "video_mau": "G:/anh mo hinh/mau video/xxx.mp4",   # hoac cat dung nhu video mau + dung nhac cua no
  "do_dai": 15,

  "chong_rung": "vua",           # tat | nhe | vua | manh | khoa
  "khung": "tu_dong",            # tu_dong | bam (lia theo mo hinh) | cat | nen_mo
  "lut": null,                   # null (giu mau goc) | "so 8" | "MOI 3" | "MAU 6" | "H" | "T06"
  "lut_do_manh": 1.0,            # 0..1, tron LUT voi mau goc
  "dong_bo_mau": 0.7,            # 0 = tat, 1 = dong bo hoan toan
  "chuyen_canh": "manh",         # manh | nhe | tat_ca | chill | dien_anh | phonk | cong_nghe | co_dien | anime | [ten, ...]
  "ti_le_chuyen": 0.35,          # phan diem cat co hieu ung (beat manh nhat); con lai cat thang. chill mac dinh 1.0
  "so_kieu": 5,                  # so kieu chuyen canh khac nhau toi da trong 1 video
  "toc_do": "tu_dong",           # tu_dong | thuong | [ten, ...]
  "hieu_ung": ["troi_cham", "vignette", "hat_phim"],  # troi_cham = mac dinh (chi troi cham 1 chieu, khong nghieng)

  "sfx": false,                  # hieu ung am thanh: TAT theo yeu cau (true de bat lai)

  "tieu_de": "STRIKE FREEDOM", "phu_de": "MGEX 1/100",
  "the_thong_so": ["MGEX 1/100", "STRIKE FREEDOM", "GRADE MG  |  SCALE 1/100"],
  "mau_nhan": "#39d5ff",
  "chu": [ {"kieu": "go_chu", "tu": 5.0, "den": 8.0, "noi_dung": "Son tay 40 gio"},
           {"kieu": "chu_dap", "tu": 9.0, "den": 11.0, "noi_dung": "FREEDOM IS HERE"} ],
  "ket_thuc": {"kenh": "@ten_kenh", "logo": "G:/.../logo.png", "chu": "FOLLOW", "dai": 1.6},

  "ban_khong_nhac": true,        # them ban khong tieng (de gan nhac trong TikTok)
  "clip": {"ten_file.mp4": {"cx": 0.4, "bo_qua_dau": 1.0, "khung": "cat"}},
  "seed": 1
}
"""
import os, sys, json, subprocess, random
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
import clip_fx as CF
import transitions as TL
import sfx as SX
import text_fx as TX
import beat as BT
from beat_edit2 import sample_cuts

W, H, FPS = CF.W, CF.H, CF.FPS
VID_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".3gp", ".webm")
PREP_VER = "v3"


def log(*a):
    print(*a, flush=True)


def prep_all(plan, work):
    src = plan["thu_muc"]
    files = sorted(f for f in os.listdir(src) if f.lower().endswith(VID_EXT))
    if not files:
        raise SystemExit(f"Khong co clip nao trong {src}")
    opts = {k: plan[k] for k in ("chong_rung", "khung", "lut", "lut_do_manh") if k in plan}
    out = []
    for f in files:
        p = os.path.join(src, f)
        per = plan.get("clip", {}).get(f, {})
        o = dict(opts, cx=per.get("cx", 0.5), **{k: per[k] for k in ("khung", "chong_rung", "lut", "lut_do_manh") if k in per})
        key = f"{PREP_VER}|{f}|{os.path.getmtime(p)}|{json.dumps(o, sort_keys=True)}"
        dst = os.path.join(work, os.path.splitext(f)[0] + "_prep.mp4")
        tag = dst + ".key"
        if os.path.exists(dst) and os.path.exists(tag) and open(tag, encoding="utf-8").read() == key:
            log(f"  (dung lai ban so che) {f}")
        else:
            CF.prep(p, dst, log=log, **o)
            open(tag, "w", encoding="utf-8").write(key)
        t, sh, mo, sc = CF.score(dst)
        skip = per.get("bo_qua_dau", 0.25)
        sc = sc.copy(); sc[t < skip] -= 5; sc[t > t[-1] - 0.2] -= 5    # tranh dau/cuoi clip (luc bam nut)
        out.append({"file": f, "path": dst, "dur": CF.probe(dst)["dur"], "t": t, "sc": sc, "used": []})
    return out


def pick_window(c, need, rng):
    """Chon doan dai `need` giay co diem tot nhat, it trung doan da dung."""
    t, sc = c["t"], c["sc"]
    dur = c["dur"] - 0.05
    if need >= dur:
        return 0.0
    best, bs = 0.0, -1e9
    for s in np.arange(0, dur - need, 0.1):
        m = (t >= s) & (t <= s + need)
        if not m.any():
            continue
        v = sc[m].mean() + rng.uniform(0, 0.05)
        for (a, b) in c["used"]:
            ov = max(0, min(b, s + need) - max(a, s))
            v -= 1.5 * ov / need
        if v > bs:
            best, bs = s, v
    return float(best)


def choose_speed(L, mode, i, rng):
    if isinstance(mode, list):
        return mode[i % len(mode)]
    if mode == "thuong":
        return "thuong"
    if L >= 1.4:
        return rng.choice(["ramp", "cham", "ramp_giua", "sieu_cham"])
    if L >= 0.8:
        return rng.choice(["ramp", "thuong", "cham", "ramp_nguoc"])
    if L >= 0.45:
        return rng.choice(["thuong", "nhanh", "thuong"])
    return rng.choice(["thuong", "nhanh"])


NHAC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nhac")
MAU_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mau video")
NHAC_DUOI = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".mp4", ".mov", ".webm")


def tim_nhac(ten, seed=1, dai=None):
    """'nhac' co the la: duong dan day du, ten file (hoac mot phan ten) trong thu muc 'nhac', hoac 'ngau_nhien'.
    'ngau_nhien' tranh bai co giong nguoi noi va bai ngan hon video (xem nhac/_danh_sach_nhac.csv)."""
    if not ten or os.path.isfile(ten):
        return ten
    fs = sorted(f for f in os.listdir(NHAC_DIR) if f.lower().endswith(NHAC_DUOI)) if os.path.isdir(NHAC_DIR) else []
    if not fs:
        raise SystemExit("Thu muc 'nhac' dang trong - chep file nhac vao thu muc nhac cua du an")
    if ten in ("ngau_nhien", "random"):
        try:
            import phan_loai_nhac as PL
            ds = {r["file"]: r for r in PL.main(in_ra=False)}     # chi phan tich bai moi them
        except Exception as e:
            print("(Khong phan loai duoc nhac:", e, ")")
            ds = {}
        try:
            import do_nhip
            nhip = do_nhip.doc()
        except Exception:
            nhip = {}
        hop = [f for f in fs if ds.get(f, {}).get("loai", "nhac") == "nhac"
               and float(ds.get(f, {}).get("dai_giay") or 999) >= float(dai or 0) + 2]
        chac = [f for f in hop if (nhip.get(f) or {}).get("muc") not in ("kho", "cham")]     # tranh bai kho bat nhip
        hop = chac or hop
        fs = hop or fs
        return os.path.join(NHAC_DIR, fs[np.random.default_rng(seed).integers(len(fs))])
    k = os.path.splitext(ten)[0] if ten.lower().endswith(NHAC_DUOI) else ten     # ten cu co duoi file van tim duoc
    hit = [f for f in fs if f == ten] or [f for f in fs if k.lower() in f.lower()]
    if not hit:
        raise SystemExit("Khong thay bai '%s' trong thu muc nhac. Dang co: %s" % (ten, ", ".join(fs)))
    return os.path.join(NHAC_DIR, hit[0])


def tim_mau(ten):
    """'video_mau': duong dan day du, ten file hoac 1 phan ten; tim ca trong thu muc con cua 'mau video'
    (duong dan cu kieu 'mau video/xxx.mp4' van chay sau khi xep video vao thu muc con)."""
    if not ten or os.path.isfile(ten):
        return ten
    goc = os.path.basename(ten.replace("\\", "/"))
    fs = [os.path.join(d, f) for d, ds, ff in os.walk(MAU_DIR) for f in sorted(ff) if not ds.sort()]
    hit = [p for p in fs if os.path.basename(p) == goc] or [p for p in fs if goc in os.path.basename(p)]
    return hit[0] if hit else ten


def timeline(plan):
    """Tra ve (diem cat, tong thoi gian, file am thanh, giay bat dau trong file am thanh)."""
    if plan.get("nhac"):
        plan["nhac"] = tim_nhac(plan["nhac"], plan.get("seed", 1), plan.get("do_dai"))
    if plan.get("video_mau"):
        plan["video_mau"] = tim_mau(plan["video_mau"])
    dai = plan.get("do_dai")
    if plan.get("nhac"):
        info = BT.analyze(plan["nhac"])
        dai = dai or min(30, info["dur"])
        st = plan.get("nhac_tu", "tu_dong")
        st = BT.best_window(info, dai) if st == "tu_dong" else float(st)
        cuts = BT.make_cuts(info, st, dai, plan.get("nhip_canh", 0.55), plan.get("seed", 1), plan.get("mat_do", "vua"))
        log(f"   nhac {os.path.basename(plan['nhac'])}: {info['bpm']:.0f} BPM, lay tu {st:.1f}s, {len(cuts) + 1} canh")
        timeline.beats = [b - st for b in info["beats"]]
        timeline.bpm = float(info["bpm"])
        timeline.strength = TL.beat_strength(info, st)
        try:                                   # luoi nhip deu ma make_cuts that su cat theo (cho dong thoi gian phan mem)
            g = BT.grid(info, st, dai)
            timeline.luoi = (list(map(float, g[0])), list(map(bool, g[1])), list(map(float, g[3]))) if g else None
        except Exception:
            timeline.luoi = None
        return cuts, float(dai), plan["nhac"], st
    cuts, total = sample_cuts(plan["video_mau"])
    _bi = BT.analyze(plan["video_mau"])
    timeline.luoi = None
    timeline.beats = list(_bi["beats"])
    timeline.bpm = float(_bi["bpm"])
    timeline.strength = TL.beat_strength(_bi)
    if dai:
        cand = [c for c in cuts if c <= dai + 0.6]
        end = min(cand + [total], key=lambda c: abs(c - dai)) if cand else total
        cuts = [c for c in cuts if c < end - 0.3]
        total = min(end, total)
    return cuts, total, plan["video_mau"], 0.0


def text_specs(plan, bounds, total):
    specs = []
    acc = plan.get("mau_nhan", "#39d5ff")
    if plan.get("tieu_de"):
        e = bounds[2] if len(bounds) > 3 else min(2.0, total)
        specs.append({"kieu": "tieu_de", "tu": 0.0, "den": e, "noi_dung": plan["tieu_de"], "phu": plan.get("phu_de", ""),
                      "ngay": True})
    if plan.get("the_thong_so"):
        b0 = next((b for b in bounds if b >= 2.2), 2.2)
        specs.append({"kieu": "the_thong_so", "tu": b0, "den": min(b0 + 3.5, total - 2), "dong": plan["the_thong_so"],
                      "mau": acc})
    for sp in plan.get("chu", []):
        specs.append(dict(sp, mau=sp.get("mau", acc if sp["kieu"] == "the_thong_so" else "#ffffff")))
    kt = plan.get("ket_thuc")
    if kt:
        d = kt.get("dai", 1.6)
        specs.append(dict(kt, kieu="ket_thuc", tu=total - d, den=total + 1))
    return specs


def build_audio(plan, music, m_start, total, events, out_wav, with_music=True):
    sr = SX.SR
    n = int(total * sr)
    tr = np.zeros((n, 2), np.float32)
    if with_music:
        a = BT.decode(music, sr, 2)
        seg = a[int(m_start * sr): int(m_start * sr) + n]
        lag = int(plan.get("lech_nhac", 0.03) * sr)          # tre nhac nhe: cu cat roi dung/nhinh truoc beat
        seg = seg[:n - lag]
        tr[lag:lag + len(seg)] += seg * plan.get("am_luong_nhac", 1.0)
        fi, fo = plan.get("fade_nhac", [0.6, 1.0])
        a, b = int(fi * sr), int(fo * sr)
        if a:
            tr[:a] *= np.linspace(0, 1, a)[:, None]
        if b:
            tr[-b:] *= np.linspace(1, 0, b)[:, None]
    if plan.get("sfx", False):
        g = plan.get("am_luong_sfx", 0.5)
        cache = {}
        for i, (t, name) in enumerate(events):
            key = (name, i % 4)
            if key not in cache:
                cache[key] = SX.SFX[name][0](i % 4)
            gain = g * (0.45 if name in ("go_phim", "click") else 1.0)
            SX.place(tr, cache[key], t, gain)
    subprocess.run([CF.ff, "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-", out_wav],
                   input=SX.soft_limit(tr).tobytes())


def main(plan_path):
    plan = json.load(open(plan_path, encoding="utf-8-sig"))
    rng = random.Random(plan.get("seed", 1))
    work = os.path.join(os.path.join(_GOC, r"_work"), "prep")
    log("1) So che clip (bo vien den, chong rung, bam mo hinh, 9:16)...")
    clips = prep_all(plan, work)
    sync = plan.get("dong_bo_mau", 0.7)
    if sync and len(clips) > 1:
        stats = [CF.color_stats(c["path"]) for c in clips]
        ref = CF.color_ref(stats)
        for c, s in zip(clips, stats):
            c["color"] = s
        log(f"   dong bo mau {len(clips)} clip (muc {sync})")

    log("2) Dung nhip...")
    cuts, total, music, m_start = timeline(plan)
    _mn = float(plan.get("canh_toi_thieu", 0) or 0)   # bo bot beat: moi canh dai it nhat _mn giay
    if _mn > 0 and cuts:
        _k, _last = [], 0.0
        for _c in cuts:
            if _c - _last >= _mn:
                _k.append(_c); _last = _c
        cuts = _k
    bounds = [0.0] + list(cuts) + [total]
    n = len(bounds) - 1
    lens = [bounds[i + 1] - bounds[i] for i in range(n)]

    shots = []
    order = list(range(len(clips)))
    for i in range(n):
        if i % len(order) == 0:
            rng.shuffle(order)
        ci = order[i % len(order)]
        c = clips[ci]
        sp = choose_speed(lens[i], plan.get("toc_do", "tu_dong"), i, rng)
        span, lo = CF.speed_span(sp, lens[i])
        span = min(span, c["dur"] - 0.1)
        s0 = pick_window(c, span + 0.05, rng)
        c["used"].append((s0, s0 + span))
        shots.append({"clip": ci, "start": s0, "span": span, "speed": sp})
    log(f"   {n} canh, {total:.1f}s")
    for i, s in enumerate(shots):
        log(f"   canh {i + 1:2d} {lens[i]:.2f}s  {clips[s['clip']]['file'][:28]:28s} tu {s['start']:.1f}s  {s['speed']}")

    picked = TL.chon_theo_plan(plan, bounds[1:-1], timeline.strength, getattr(timeline, "bpm", 120))
    if picked is None:
        picked = TL.plan_cuts(bounds[1:-1], timeline.strength, plan.get("chuyen_canh", "manh"),
                              plan.get("ti_le_chuyen"), plan.get("so_kieu", 5), plan.get("seed", 1))
    cut_name, cut_half = {}, {}
    for c in range(1, n):
        nm = picked.get(c, "cat_thang")
        d = 0.0 if nm == "cat_thang" else TL.LIB[nm][1] * plan.get("toc_do_chuyen", 1.0)
        d = min(d, 0.8 * min(lens[c - 1], lens[c]))
        cut_name[c], cut_half[c] = nm, d / 2

    fx = plan.get("hieu_ung", ["troi_cham", "vignette", "hat_phim"])
    tr_windows = [(bounds[c] - cut_half[c], bounds[c] + cut_half[c]) for c in range(1, n) if cut_half[c] > 0]
    specs = text_specs(plan, bounds, total)

    out = plan["ra"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    vtmp = os.path.join(work, "_video_tam.mp4")
    cmd = [CF.ff, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", "22M", "-bufsize", "44M",
           "-pix_fmt", "yuv420p", *CF.XUAT709, "-movflags", "+faststart", vtmp]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    cache = {}

    def frames_of(j):
        if j not in cache:
            for k in [k for k in cache if k < j - 1]:
                del cache[k]
            s = shots[j]
            c = clips[s["clip"]]
            fr = CF.read_frames(c["path"], s["start"], s["span"] + 2 / FPS + 0.05)
            if sync and c.get("color") is not None:
                fr = [CF.color_match(f, c["color"], ref, sync) for f in fr]
            cache[j] = fr
        return cache[j]

    def shot_frame(j, tt):
        s = shots[j]
        q = float(np.clip((tt - bounds[j]) / lens[j], 0, 1))
        f = CF.SPEEDS[s["speed"]][0]
        _, lo = CF.speed_span(s["speed"], lens[j])
        pos = f(q) * lens[j] - lo
        pos = min(max(pos, 0), s["span"])
        return CF.frame_at(frames_of(j), pos)

    log("3) Dung video...")
    nframes = int(round(total * FPS))
    import bia_caption as BC
    t_bia = BC.thoi_diem(plan, bounds, cut_half, 0.9)
    f_bia = int(round(t_bia * FPS)) if plan.get("anh_bia", True) else -1
    bia_base = None
    for fi in range(nframes):
        t = fi / FPS
        i = min(max(j for j in range(n) if bounds[j] <= t + 1e-9), n - 1)
        if i > 0 and t - bounds[i] < cut_half[i]:
            ci = i
        elif i < n - 1 and bounds[i + 1] - t < cut_half[i + 1]:
            ci = i + 1
        else:
            ci = None
        if ci is not None:
            c, hh = bounds[ci], cut_half[ci]
            p = (t - (c - hh)) / (2 * hh)
            frame = TL.LIB[cut_name[ci]][0](shot_frame(ci - 1, min(t, c - 1e-3)), shot_frame(ci, max(t, c)), p)   # khung dang chay, khong dong bang
        else:
            frame = shot_frame(i, t)
        since = t - bounds[i]
        muc = CF.sway_level(t, tr_windows, 0.5 if shots[i]["speed"] in ("cham", "sieu_cham") else 1.0)
        frame = CF.apply_fx(frame, fx, {"t": t, "since_cut": since if i > 0 else 9, "shot": i,
                                        "seed": plan.get("seed", 1), "beats": timeline.beats, "muc": muc,
                                        "len": lens[i]})
        if fi == f_bia:
            bia_base = np.array(frame, dtype=np.uint8, copy=True)
        frame = TX.render(frame, specs, t, bounds[1:-1])
        if plan.get("vien"):
            t_end = next((sp["den"] for sp in specs if sp["kieu"] == "tieu_de"), None)
            if plan.get("vien_ca_clip"):
                frame = CF.border(frame, plan["vien"])
            elif t_end is not None and t < t_end:      # vien chi di cung title card o dau
                k = min(1.0, (t_end - t) / 0.15)
                bf = CF.border(frame, plan["vien"])
                frame = bf if k >= 1 else (bf.astype(np.float32) * k + frame.astype(np.float32) * (1 - k)).astype(np.uint8)
        if not plan.get("tieu_de") and t < 0.25:
            frame = (frame.astype(np.float32) * (t / 0.25)).astype(np.uint8)
        if not plan.get("ket_thuc") and t > total - 0.6:
            frame = (frame.astype(np.float32) * max(0, (total - t) / 0.6)).astype(np.uint8)
        proc.stdin.write(np.ascontiguousarray(frame).tobytes())
        if fi % 90 == 0:
            log(f"   {t:5.1f}/{total:.1f}s")
    proc.stdin.close(); proc.wait()

    log("4) Am thanh: nhac + hieu ung am thanh...")
    events = []
    if plan.get("sfx", False):
        for c in range(1, n):
            if cut_name[c] != "cat_thang":
                events.append((bounds[c], SX.for_transition(cut_name[c], c)))
        for t, nm in TX.sfx_events(specs, bounds[1:-1]):
            events.append((t, "riser" if nm == "riser_end" else nm))
    wav = os.path.join(work, "_am_thanh.wav")

    def mux(dst, with_music):
        build_audio(plan, music, m_start, total, events, wav, with_music)
        r = subprocess.run([CF.ff, "-hide_banner", "-loglevel", "error", "-y", "-i", vtmp, "-i", wav,
                            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                            "-t", f"{total:.3f}", "-movflags", "+faststart", dst], capture_output=True, text=True)
        if r.returncode != 0:
            log(r.stderr[-800:])

    mux(out, True)
    if plan.get("ban_khong_nhac", True):
        mux(os.path.splitext(out)[0] + "_khong_nhac.mp4", False)
    os.remove(vtmp)
    log(f"Xong: {out}")
    log("Chuyen canh:", ", ".join(cut_name[c] for c in range(1, n)))
    # buoc cuoi: kiem tra chuan TikTok + chuan hoa do to (-14 LUFS) + ban khong nhac/ban nhe (ffmpeg-skill)
    if plan.get("kiem_tra", True):
        import kiem_tra
        kiem_tra.main(out)
    # anh bia (kieu 2) + caption/hashtag
    sp_td = [sp for sp in specs if sp["kieu"] == "tieu_de"]
    ve_chu = (lambda im: TX.render(im, sp_td, t_bia, bounds[1:-1])) if sp_td else None
    BC.sau_dung(plan, out, bia_base, ve_chu, t_bia, music)


if __name__ == "__main__":
    main(sys.argv[1])
