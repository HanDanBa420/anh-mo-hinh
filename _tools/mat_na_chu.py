# -*- coding: utf-8 -*-
"""Mat na mo hinh cho cong cu "Chen chu" (chu nam sau mo hinh): mat_na_chu.py <anh> <ra.png>
BiRefNet (giu duoc sung, phu kien; ~10-20 giay lan dau), xuat PNG trong suot: vung mo hinh = duc."""
import sys

from PIL import Image, ImageOps


def main(vao, ra):
    from rembg import new_session, remove
    im = ImageOps.exif_transpose(Image.open(vao)).convert("RGB")
    im.thumbnail((1800, 1800), Image.LANCZOS)
    m = remove(im, session=new_session("birefnet-general"), only_mask=True).convert("L")
    o = Image.new("RGBA", m.size, (0, 0, 0, 0))
    o.putalpha(m)
    o.save(ra)
    print("Xong:", ra)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
