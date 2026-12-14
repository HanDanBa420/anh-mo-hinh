"""Ban cuoi: tu anh goc (RAW hoac JPG) -> hoan thien nhe (giu mau may) -> LUT -> vignette nhe.
Xuat: <ten>_FINAL_<tong>.jpg (khung goc) va <ten>_FINAL_<tong>_9x16.jpg (1080x1920 de dang Douyin).
Cach dung: python final_photo.py <file trong goc> <ma tong> [<ma tong> ...]   vd: ... IMG_1.dng C B"""
import os, sys, glob, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageOps
import imageio_ffmpeg
sys.path.insert(0, os.path.dirname(__file__))
from edit_photo import develop_raw, GOC, OUT, PRESET

ff = imageio_ffmpeg.get_ffmpeg_exe()


def finish(rgb):
    """Hoan thien nhe, KHONG doi can bang trang: tang khoi, lam net, mau dam hon chut."""
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[..., 0]
    cl = cv2.createCLAHE(clipLimit=1.4, tileGridSize=(8, 8)).apply(L.astype(np.uint8)).astype(np.float32)
    L = 0.7 * L + 0.3 * cl
    blur = cv2.GaussianBlur(L, (0, 0), 1.4)
    L = L + 0.6 * (L - blur)
    lab[..., 0] = np.clip(L, 0, 255)
    lab[..., 1:] = 128 + (lab[..., 1:] - 128) * 1.06
    return cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)


def vignette(rgb, strength=0.28):
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h * 0.45) / (h / 2)) ** 2)
    m = 1 - strength * np.clip((r - 0.6) / 0.8, 0, 1) ** 1.5
    return np.clip(rgb.astype(np.float32) * m[..., None], 0, 255).astype(np.uint8)


def to_9x16(im):
    w, h = im.size
    if w / h > 9 / 16:
        nw = int(h * 9 / 16)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w * 16 / 9)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return im.resize((1080, 1920), Image.LANCZOS)


def main(fname, tones):
    path = os.path.join(GOC, fname)
    name = os.path.splitext(fname)[0]
    od = os.path.join(OUT, name)
    os.makedirs(od, exist_ok=True)
    rgb = develop_raw(path) if fname.lower().endswith(".dng") else \
        np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB"))
    tmp = os.path.join(od, "_tmp_finish.png")
    Image.fromarray(finish(rgb)).save(tmp)
    outs = []
    for t in tones:
        lut = glob.glob(os.path.join(PRESET, f"LUT_{t}_*.cube"))[0]
        tag = os.path.basename(lut)[4:-5]
        lut_png = os.path.join(od, "_tmp_lut.png")
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", tmp, "-vf",
                        f"lut3d=file={os.path.basename(lut)}:interp=tetrahedral", lut_png], cwd=PRESET, check=True)
        final = Image.fromarray(vignette(np.asarray(Image.open(lut_png).convert("RGB"))))
        p1 = os.path.join(od, f"{name}_FINAL_{tag}.jpg")
        p2 = os.path.join(od, f"{name}_FINAL_{tag}_9x16.jpg")
        final.save(p1, quality=95)
        to_9x16(final).save(p2, quality=95)
        os.remove(lut_png)
        outs.append((tag, p1, p2))
    os.remove(tmp)
    # bang so sanh: cac ban 3:4 canh nhau + cac ban 9:16
    W = 700
    cells = [Image.open(p1) for _, p1, _ in outs] + [Image.open(p2) for _, _, p2 in outs]
    for c in cells:
        c.thumbnail((W, W * 2))
    top = max(c.height for c in cells[:len(outs)])
    bot = max(c.height for c in cells[len(outs):])
    sheet = Image.new("RGB", (len(outs) * (W + 10) + len(outs) * 400, max(top, bot) + 40), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    x = 0
    for i, (tag, _, _) in enumerate(outs):
        sheet.paste(cells[i], (x, 34)); dr.text((x + 8, 10), tag + " (3:4)", fill=(255, 230, 0)); x += W + 10
    for i, (tag, _, _) in enumerate(outs):
        c = cells[len(outs) + i]; c.thumbnail((390, 2000))
        sheet.paste(c, (x, 34)); dr.text((x + 8, 10), tag + " (9:16)", fill=(255, 230, 0)); x += 400
    sp = os.path.join(od, f"{name}_SO_SANH_FINAL.jpg")
    sheet.crop((0, 0, x, sheet.height)).save(sp, quality=90)
    print(sp)
    for o in outs:
        print(o[1]); print(o[2])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
