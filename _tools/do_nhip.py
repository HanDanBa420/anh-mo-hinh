"""Do do chac cua nhip tung bai trong thu muc nhac (de canh bao bai kho bat nhip).
python do_nhip.py [--lai]   -> ghi _work/nhip_nhac.json  {file: {"trung": 0..1, "bpm": .., "muc": "chac"|"vua"|"kho"|"cham"}}
trung = ti le diem luoi nhip (doan soi dong nhat ~20 giay) co tieng trong/dinh am thanh ro trong +-50 ms.
muc: kho = trung < 0.45 (cat se lech, de bi "nhay tum lum"); cham = BPM do ra < 85 (thuong la do nua nhip -> cat thua);
     vua = 0.45..0.6; chac = >= 0.6.
"""
import os, sys, json, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NHAC = os.path.join(ROOT, "nhac")
RA = os.path.join(ROOT, "_work", "nhip_nhac.json")
DUOI = (".mp3", ".m4a", ".wav", ".mp4")
sys.path.insert(0, HERE)


def do(path, dai=20.0):
    import beat as BT
    info = BT.analyze(path)
    dai = min(dai, max(6.0, info["dur"] - 1))
    st = BT.best_window(info, dai)
    g = BT.grid(info, st, dai)
    if g is None:
        return {"trung": 0.0, "bpm": round(info["bpm"], 1), "muc": "kho"}
    beats, _, T, _ = g
    env, fps = info["env"], info["fps"]
    i0, i1 = int(st * fps), min(int((st + dai) * fps), len(env) - 2)
    nguong = np.percentile(env[i0:i1], 70)
    r = int(round(0.05 * fps))
    hit = [env[max(0, int((b + st) * fps) - r): int((b + st) * fps) + r + 1].max() >= nguong for b in beats]
    trung = float(np.mean(hit)) if hit else 0.0
    bpm = 60.0 / T
    muc = "kho" if trung < 0.45 else ("cham" if bpm < 85 else ("vua" if trung < 0.6 else "chac"))
    return {"trung": round(trung, 2), "bpm": round(bpm, 1), "muc": muc}


def main(lai=False):
    try:
        kq = {} if lai else json.load(open(RA, encoding="utf-8"))
    except Exception:
        kq = {}
    fs = sorted(f for f in os.listdir(NHAC) if f.lower().endswith(DUOI))
    moi = [f for f in fs if f not in kq or kq[f].get("size") != os.path.getsize(os.path.join(NHAC, f))]
    print("Do nhip %d bai moi / %d bai" % (len(moi), len(fs)), flush=True)
    t0 = time.time()
    for i, f in enumerate(moi, 1):
        try:
            r = do(os.path.join(NHAC, f))
        except Exception as e:
            r = {"trung": 0.0, "bpm": 0, "muc": "kho", "loi": str(e)[:100]}
        r["size"] = os.path.getsize(os.path.join(NHAC, f))
        kq[f] = r
        print("  [%d/%d] %-5s %.2f %5.0f BPM  %s" % (i, len(moi), r["muc"], r["trung"], r["bpm"], f[:60]), flush=True)
        if i % 10 == 0:
            json.dump(kq, open(RA, "w", encoding="utf-8"), ensure_ascii=False)
    kq = {f: v for f, v in kq.items() if f in set(fs)}
    json.dump(kq, open(RA, "w", encoding="utf-8"), ensure_ascii=False)
    dem = {}
    for v in kq.values():
        dem[v["muc"]] = dem.get(v["muc"], 0) + 1
    print("Xong (%.0f giay): %s" % (time.time() - t0, ", ".join("%s %d" % kv for kv in sorted(dem.items()))), flush=True)
    return kq


def doc():
    try:
        return json.load(open(RA, encoding="utf-8"))
    except Exception:
        return {}


if __name__ == "__main__":
    main("--lai" in sys.argv)
