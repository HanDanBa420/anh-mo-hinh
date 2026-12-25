import subprocess, re, os, imageio_ffmpeg
from PIL import Image, ImageDraw
ff = imageio_ffmpeg.get_ffmpeg_exe()
v = r"G:\anh mo hinh\mau video\1 edit mo hinh\SnapTik.Net_7655347721603255566.mp4"
info = subprocess.run([ff, "-hide_banner", "-i", v], capture_output=True, text=True, errors="ignore").stderr
print("\n".join(l.strip() for l in info.splitlines() if "Duration" in l or "Stream" in l))
r = subprocess.run([ff, "-hide_banner", "-i", v, "-vf", "select='gt(scene,0.25)',showinfo", "-an", "-f", "null", "-"],
                   capture_output=True, text=True, errors="ignore").stderr
cuts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r)]
print("diem cat (scene>0.25):", [round(c, 2) for c in cuts])
# khung hinh moi 0.5s
od = r"G:\anh mo hinh\_work\mau_7655"; os.makedirs(od, exist_ok=True)
subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", v, "-vf", "fps=2,scale=180:-1", os.path.join(od, "f%03d.jpg")], check=True)
fs = sorted(os.listdir(od)); cols = 11
tw, th = Image.open(os.path.join(od, fs[0])).size
sh = Image.new("RGB", (cols * (tw + 4), ((len(fs) + cols - 1) // cols) * (th + 18)), (20, 20, 20)); d = ImageDraw.Draw(sh)
for i, f in enumerate(fs):
    x, y = (i % cols) * (tw + 4), (i // cols) * (th + 18)
    sh.paste(Image.open(os.path.join(od, f)), (x, y + 16)); d.text((x + 3, y + 2), f"{i*0.5:.1f}s", fill=(255, 230, 0))
sh.save(r"G:\anh mo hinh\_work\mau_7655_sheet.jpg", quality=88)
# am thanh: do lon theo thoi gian (tim nhip)
r = subprocess.run([ff, "-hide_banner", "-i", v, "-af", "astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level", "-vn", "-f", "null", "-"],
                   capture_output=True, text=True, errors="ignore").stderr
