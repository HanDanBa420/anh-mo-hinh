"""Dung video kieu "cat theo nhip" tu anh (phong cach mau SnapTik 7655347721603255566):
- 9:16 full khung (crop, khong nen mo), cat thang (hard cut), moi canh ~0.6s (~100 BPM)
- Mo dau: 2 canh dai hon, chu tieu de lon + phu de nho o giua
- Giua video co 1 canh giu lau (~1.8s) de "tho", sau do vong 2 voi khung cat khac
- Ket: canh rong giu lau + toi dan
Ke hoach (anh + diem nhin) doc tu file JSON, xem _work/plan_rx78.json."""
import os, sys, json, subprocess, tempfile, shutil
from PIL import Image, ImageDraw, ImageFont, ImageOps
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1080, 1920, 30
FONT = r"C:\Windows\Fonts\impact.ttf"


def crop_916(im, cx, cy, zoom):
    """Cat khung 9:16 quanh diem (cx, cy) (ti le 0..1), zoom 1 = rong nhat co the."""
    iw, ih = im.size
    ch = min(ih, iw * 16 / 9) / zoom
    cw = ch * 9 / 16
    x0 = min(max(cx * iw - cw / 2, 0), iw - cw)
    y0 = min(max(cy * ih - ch / 2, 0), ih - ch)
    return im.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.LANCZOS)


def title(frame, big, small):
    d = ImageDraw.Draw(frame)
    size = 400
    while size > 60 and d.textlength(big, font=ImageFont.truetype(FONT, size)) > W * 0.9:
        size -= 10                                     # chu lon gan full be ngang nhu mau
    f1 = ImageFont.truetype(FONT, size)
    f2 = ImageFont.truetype(FONT, 44)
    small = " ".join(small)  # gian chu kieu "T A C T I C A L"
    bw = d.textlength(big, font=f1)
    sw = d.textlength(small, font=f2)
    y = int(H * 0.52)
    d.text(((W - bw) / 2 + 6, y + 6), big, font=f1, fill=(0, 0, 0))     # bong nhe
    d.text(((W - bw) / 2, y), big, font=f1, fill=(255, 255, 255))
    d.text(((W - sw) / 2, y + int(size * 1.08)), small, font=f2, fill=(240, 240, 240))
    return frame


def main(plan_path):
    plan = json.load(open(plan_path, encoding="utf-8"))
    src, beat = plan["thu_muc"], plan.get("nhip", 0.6)
    pics = plan["anh"]  # [{file, cx, cy}] cx,cy = diem dau/mat mo hinh
    images = {p["file"]: ImageOps.exif_transpose(Image.open(os.path.join(src, p["file"]))).convert("RGB") for p in pics}

    shots = []  # (anh, cx, cy, zoom, giay, tieu_de?)
    a, b = pics[0], pics[1 % len(pics)]
    shots.append((a, 0.5, 0.5, 1.0, beat * 1.5, True))
    shots.append((b, 0.5, 0.5, 1.0, beat * 1.5, True))
    # vong 1: rong -> can mat, xen ke
    for p in pics[2:] + pics[:2]:
        shots.append((p, p["cx"], 0.5, 1.0, beat, False))
        shots.append((p, p["cx"], p["cy"], 2.0, beat, False))
    hold = pics[len(pics) // 2]
    shots.append((hold, hold["cx"], hold["cy"], 1.3, beat * 3, False))
    # vong 2: khung trung binh, thu tu dao
    for p in reversed(pics):
        shots.append((p, p["cx"], (p["cy"] + 0.5) / 2, 1.45, beat, False))
    last = pics[0]
    shots.append((last, last["cx"], 0.5, 1.0, beat * 2.5, False))

    tmp = tempfile.mkdtemp()
    lines = []
    for i, (p, cx, cy, z, dur, has_title) in enumerate(shots):
        fr = crop_916(images[p["file"]], cx, cy, z)
        if has_title:
            fr = title(fr, plan["tieu_de"], plan["phu_de"])
        fp = os.path.join(tmp, f"s{i:03d}.png")
        fr.save(fp)
        lines += [f"file '{fp}'", f"duration {dur:.3f}"]
    lines.append(f"file '{fp}'")  # concat can lap lai file cuoi
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w", encoding="utf-8").write("\n".join(lines).replace("\\", "/"))
    total = sum(s[4] for s in shots)
    out = plan["ra"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    vf = f"fps={FPS},fade=t=in:st=0:d=0.3,fade=t=out:st={total - 1.0:.3f}:d=1.0,scale=out_range=tv,format=yuv420p"
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-vf", vf, "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                    "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp)
    print(f"Xong: {out}  {len(shots)} canh, {total:.1f}s")
    # moc thoi gian tung canh (de khop nhac sau nay)
    t = 0
    for s in shots:
        t += s[4]
    return out


if __name__ == "__main__":
    main(sys.argv[1])
