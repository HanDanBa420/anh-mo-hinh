"""Lam net / phong to anh bang AI (Real-ESRGAN, chay tren card do hoa qua Vulkan).

    python lam_net.py <anh hoac thu muc> [--mau that|anime|tron] [--x 2] [--ra <thu muc>]
      mau: that  = realesrgan-x4plus (mac dinh, giu van vai/son/kim loai)
           anime = realesrgan-x4plus-anime (rat sach, kieu tranh ve)
           tron  = tron 50/50 hai mau
      x:   do phong cuoi cung (AI luon chay x4 roi thu nho ve x de net va min nhat)

Trong code: ensure(path, mau="that", x=2) -> duong dan anh da lam net (co luu cache trong _work/net)
"""
import os, sys, argparse, subprocess, hashlib
_GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # thu muc du an
from PIL import Image, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(HERE, "realesrgan", "realesrgan-ncnn-vulkan.exe")
CACHE = os.path.join(_GOC, r"_work\net")
MODELS = {"that": "realesrgan-x4plus", "anime": "realesrgan-x4plus-anime"}
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


def _run_model(src_png, dst_png, model):
    r = subprocess.run([EXE, "-i", src_png, "-o", dst_png, "-n", model, "-s", "4"],
                       capture_output=True, text=True, errors="ignore", cwd=os.path.dirname(EXE))
    if r.returncode != 0 or not os.path.exists(dst_png):
        raise RuntimeError("Real-ESRGAN loi: " + r.stderr[-500:])


def upscale(path, dst, mau="that", x=2, max_side=4096):
    os.makedirs(CACHE, exist_ok=True)
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    key = hashlib.md5(path.encode("utf-8")).hexdigest()[:10]
    src_png = os.path.join(CACHE, f"_in_{key}.png")
    im.save(src_png)
    outs = []
    for m in (["that", "anime"] if mau == "tron" else [mau]):
        o = os.path.join(CACHE, f"_out_{key}_{m}.png")
        _run_model(src_png, o, MODELS[m])
        outs.append(Image.open(o).convert("RGB"))
    big = outs[0] if len(outs) == 1 else Image.blend(outs[0], outs[1], 0.5)
    w, h = im.width * x, im.height * x
    s = min(1.0, max_side / max(w, h))
    big = big.resize((int(w * s), int(h * s)), Image.LANCZOS)
    big.save(dst, quality=95)
    for f in [src_png] + [os.path.join(CACHE, f"_out_{key}_{m}.png") for m in ("that", "anime")]:
        if os.path.exists(f):
            os.remove(f)
    return dst


def ensure(path, mau="that", x=2):
    """Tra ve ban da lam net (tao neu chua co hoac anh goc da thay doi)."""
    st = os.stat(path)
    key = hashlib.md5(f"{path}|{st.st_mtime}|{mau}|{x}".encode("utf-8")).hexdigest()[:12]
    dst = os.path.join(CACHE, os.path.splitext(os.path.basename(path))[0][:40] + f"_{mau}{x}_{key}.jpg")
    if not os.path.exists(dst):
        upscale(path, dst, mau, x)
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vao")
    ap.add_argument("--mau", default="that", choices=["that", "anime", "tron"])
    ap.add_argument("--x", type=int, default=2)
    ap.add_argument("--ra", default=None)
    a = ap.parse_args()
    files = [a.vao] if os.path.isfile(a.vao) else [os.path.join(a.vao, f) for f in sorted(os.listdir(a.vao))
                                                     if f.lower().endswith(IMG_EXT)]
    out_dir = a.ra or os.path.join(os.path.join(_GOC, r"ket qua"), "lam net")
    os.makedirs(out_dir, exist_ok=True)
    for i, f in enumerate(files, 1):
        dst = os.path.join(out_dir, os.path.splitext(os.path.basename(f))[0][:40] + f"_NET_{a.mau}.jpg")
        upscale(f, dst, a.mau, a.x)
        print(f"[{i}/{len(files)}] {os.path.basename(dst)}", flush=True)
    print("Xong:", out_dir)


if __name__ == "__main__":
    main()
