"""Demo thu vien chuyen canh: video (toc do that + cham 3 lan) va bang anh tung kieu.
Cach dung: python demo_transitions.py [anhA] [anhB]"""
import os, sys, subprocess
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg
sys.path.insert(0, os.path.dirname(__file__))
from transitions import LIB, THE_LOAI, NHOM, TEN_NHOM

ROOT = _GOC
ff = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 720, 1280, 30
FONT = r"C:\Windows\Fonts\arial.ttf"
FONTB = r"C:\Windows\Fonts\impact.ttf"


def load(path, cx=0.5):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    iw, ih = im.size
    ch = min(ih, iw * 16 / 9)
    cw = ch * 9 / 16
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = (ih - ch) / 2
    return np.asarray(im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS))


def label(frame, idx, name, desc, note):
    im = Image.fromarray(frame)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 118], fill=(0, 0, 0))
    d.text((20, 10), f"{idx:02d}. {name}", font=ImageFont.truetype(FONTB, 48), fill=(255, 220, 0))
    d.text((20, 70), desc, font=ImageFont.truetype(FONT, 28), fill=(255, 255, 255))
    d.text((W - 20 - d.textlength(note, font=ImageFont.truetype(FONT, 26)), 18), note,
           font=ImageFont.truetype(FONT, 26), fill=(160, 220, 255))
    return np.asarray(im)


def main():
    src = os.path.join(ROOT, "anh lam edit")
    files = sorted(f for f in os.listdir(src) if f.lower().endswith((".jpg", ".jpeg", ".png")))
    a_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(src, files[0])
    b_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(src, files[len(files) // 2])
    A, B = load(a_path), load(b_path)
    # tham so 3 (tuy chon): "the_loai" -> chi demo bo moi, nhom theo the loai
    only = sys.argv[3] if len(sys.argv) > 3 else None
    if only == "nhom":
        items = []
        for g, names in NHOM.items():
            for nm in names:
                if LIB[nm][2] != "an":
                    items.append((nm, (LIB[nm][0], LIB[nm][1], TEN_NHOM[g] + " - " + LIB[nm][2], LIB[nm][3])))
        out = os.path.join(ROOT, "ket qua", "video", "DEMO_chuyen_canh_theo_nhom.mp4")
    elif only == "the_loai":
        seen, items = set(), []
        for g, names in THE_LOAI.items():
            for nm in names:
                if nm not in seen and LIB[nm][2] != "an":
                    seen.add(nm)
                    items.append((nm, (LIB[nm][0], LIB[nm][1], g, LIB[nm][3])))
        out = os.path.join(ROOT, "ket qua", "video", "DEMO_chuyen_canh_the_loai.mp4")
    elif only and "," in only:
        items = [(nm, LIB[nm]) for nm in only.split(",") if nm]
        out = os.path.join(ROOT, "ket qua", "video", "DEMO_chuyen_canh_moi.mp4")
    elif only and only in THE_LOAI:
        items = [(nm, LIB[nm]) for nm in THE_LOAI[only] if LIB[nm][2] != "an"]
        out = os.path.join(ROOT, "ket qua", "video", f"DEMO_chuyen_canh_{only}.mp4")
    else:
        items = [(k, v) for k, v in LIB.items() if v[2] not in ("an", "tay")]   # bo cac kieu da tat
        items.sort(key=lambda kv: 0 if kv[1][2] == "nhe" else 1)          # nhom nhe truoc, manh sau
        out = os.path.join(ROOT, "ket qua", "video", "DEMO_thu_vien_chuyen_canh.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    proc = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *__import__("clip_fx").XUAT709, "-c:v", "libx264", "-crf", "20",
                             "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    sheet_rows = []
    for idx, (name, (fn, dur, group, desc)) in enumerate(items, 1):
        def put(img, note):
            proc.stdin.write(label(img, idx, name, desc, note).tobytes())
        for _ in range(int(0.3 * FPS)):
            put(A, f"{group} | {dur:.2f}s")
        n = max(2, int(round(dur * FPS)))
        for k in range(n):
            put(fn(A, B, (k + 0.5) / n), "toc do that")
        for _ in range(int(0.3 * FPS)):
            put(B, f"{group} | {dur:.2f}s")
        n3 = n * 3
        for k in range(n3):
            put(fn(A, B, (k + 0.5) / n3), "cham x3")
        for _ in range(int(0.25 * FPS)):
            put(B, "cham x3")
        # 4 khung cho bang anh
        sheet_rows.append((idx, name, [fn(A, B, q) for q in (0.2, 0.4, 0.6, 0.8)]))
        print(f"{idx:02d} {name}")
    proc.stdin.close()
    proc.wait()
    # bang anh: moi kieu 4 khung nho
    tw, th = 120, 213
    gw = 4 * (tw + 2) + 10
    per_row = 3
    rows = (len(sheet_rows) + per_row - 1) // per_row
    half = (rows + 1) // 2
    paths = []
    for part in range(2):
        rr = sheet_rows[part * half * per_row:(part + 1) * half * per_row]
        if not rr:
            continue
        nr = (len(rr) + per_row - 1) // per_row
        sh = Image.new("RGB", (per_row * gw, nr * (th + 26)), (20, 20, 20))
        d = ImageDraw.Draw(sh)
        for j, (idx, name, frames) in enumerate(rr):
            x0, y0 = (j % per_row) * gw, (j // per_row) * (th + 26)
            d.text((x0 + 4, y0 + 4), f"{idx:02d} {name}", fill=(255, 220, 0), font=ImageFont.truetype(FONT, 16))
            for k, f in enumerate(frames):
                sh.paste(Image.fromarray(f).resize((tw, th)), (x0 + k * (tw + 2), y0 + 24))
        p = os.path.join(ROOT, "_work", f"demo_tr_sheet_{'tl_' if only else ''}{part + 1}.jpg")
        sh.save(p, quality=88)
        paths.append(p)
    print(out)
    print("\n".join(paths))


if __name__ == "__main__":
    main()
