# -*- coding: utf-8 -*-
"""Noi chua mau AI. Mac dinh la _tools/models va _tools/_goi_whisper.
May cai bang cai_dat.bat: da_cai.txt (o thu muc goc) ghi thu muc nguoi dung chon -> doc mau tu do."""
import os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)


def goc_tai():
    """Thu muc chua do tai ve, None neu khong cai bang cai_dat.bat."""
    try:
        d = open(os.path.join(ROOT, "da_cai.txt"), encoding="utf-8-sig").read().strip()
    except OSError:
        return None
    return os.path.normpath(os.path.join(ROOT, d)) if d else None


_G = goc_tai()
MODELS = os.path.join(_G, "models") if _G else os.path.join(HERE, "models")
GOI_WHISPER = os.path.join(_G, "goi_whisper") if _G else os.path.join(HERE, "_goi_whisper")
if _G:
    os.environ.setdefault("U2NET_HOME", os.path.join(_G, "u2net"))      # mau tach nen cua rembg
