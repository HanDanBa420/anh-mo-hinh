import json, os
from PIL import Image, ImageDraw
R = r"G:\anh mo hinh"
c = json.load(open(os.path.join(R, "_work", "clusters.json"), encoding="utf-8"))
mem = [m for m in c["nhom"]["A"]["thanh_vien"] if not m.endswith(".mp4")]
_P = {f: os.path.join(d, f) for d, _, fs in os.walk(os.path.join(R, "mau")) for f in fs}  # mau da xep vao thu muc con
idx = [0,1,2,3,4,5,21,36,41,46,49,53,54]
json.dump([mem[i] for i in idx] + [mem[i] for i in (32,34,43,44)], open(os.path.join(R, "_work", "loai_tru.json"), "w"), indent=1)
crops = []
for i in idx:
    im = Image.open(_P[mem[i]]).convert("RGB")
    w, h = im.size
    top = 0.55 if i <= 5 else 0.0
    cr = im.crop((0, int(h*top), w, h)); cr.thumbnail((700, 700))
    cell = Image.new("RGB", (700, cr.height + 24), (0, 0, 0)); cell.paste(cr, (0, 24))
    ImageDraw.Draw(cell).text((6, 6), f"#{i}", fill=(255, 255, 0)); crops.append(cell)
for part, group in enumerate([crops[:6], crops[6:]]):
    cols = 3; rows = (len(group)+cols-1)//cols
    hh = max(c.height for c in group)
    sh = Image.new("RGB", (cols*704, rows*(hh+4)), (30, 30, 30))
    for j, t in enumerate(group): sh.paste(t, ((j % cols)*704, (j//cols)*(hh+4)))
    sh.save(os.path.join(R, "_work", "nhom", f"thongso_{part}.jpg"), quality=90)
