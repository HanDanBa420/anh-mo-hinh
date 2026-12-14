"""Tao clip thu rung lac + vien den tu anh (de thu clip_fx khi chua co clip that)."""
import os, subprocess
import numpy as np, cv2
from PIL import Image, ImageOps
import imageio_ffmpeg

ff = imageio_ffmpeg.get_ffmpeg_exe()
SRC = r"G:\anh mo hinh\anh lam edit"
OUT = r"G:\anh mo hinh\_work\test_clips"
os.makedirs(OUT, exist_ok=True)
files = sorted(os.listdir(SRC))


def shake_path(n, seed, amp, rot):
    rng = np.random.default_rng(seed)
    hf = rng.normal(0, 1, (n, 3))
    k = np.ones(3) / 3
    hf = np.stack([np.convolve(hf[:, i], k, "same") for i in range(3)], 1)
    hf /= hf.std(0)
    return hf * np.array([amp, amp, rot])


def make(name, img_file, frame_wh, content_wh, secs=6, seed=1, amp=14, rot=1.2, blur_frames=()):
    fw, fh = frame_wh
    cw, ch = content_wh
    im = np.asarray(ImageOps.exif_transpose(Image.open(os.path.join(SRC, img_file))).convert("RGB"))
    # anh nguon lon hon noi dung 25% de co cho rung + lia
    s = max(cw * 1.25 / im.shape[1], ch * 1.25 / im.shape[0])
    big = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    bh, bw = big.shape[:2]
    n = secs * 30
    sh = shake_path(n, seed, amp, rot)
    cmd = [ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{fw}x{fh}", "-r", "30", "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-shortest", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac",
           os.path.join(OUT, name)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    rng = np.random.default_rng(seed + 9)
    for i in range(n):
        q = i / n
        zoom = 1.0 + 0.12 * q                                # day vao cham
        cx = bw / 2 + (q - 0.5) * bw * 0.08 + sh[i, 0]       # lia ngang + rung
        cy = bh / 2 + sh[i, 1]
        M = cv2.getRotationMatrix2D((cx, cy), sh[i, 2], zoom * cw / (bw / 1.25))
        M[0, 2] += cw / 2 - cx
        M[1, 2] += ch / 2 - cy
        c = cv2.warpAffine(big, M, (cw, ch), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if i in blur_frames:
            c = cv2.blur(c, (25, 25))
        c = np.clip(c + rng.normal(0, 4, c.shape), 0, 255).astype(np.uint8)
        fr = np.zeros((fh, fw, 3), np.uint8)
        x0, y0 = (fw - cw) // 2, (fh - ch) // 2
        fr[y0:y0 + ch, x0:x0 + cw] = c
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    print("ok", name)


make("test1_doc_rung.mp4", files[5], (1080, 1920), (1080, 1920), seed=1, blur_frames=range(60, 75))
make("test2_ngang_vien_trai_phai.mp4", files[3], (1920, 1080), (1440, 1080), seed=2, amp=12)
make("test3_doc_vien_tren_duoi.mp4", files[6], (1080, 1920), (1080, 1440), seed=3, amp=16, rot=1.6)
make("test4_doc_rung_manh.mp4", files[10], (1080, 1920), (1080, 1920), seed=4, amp=22, rot=2.0)
