# -*- coding: utf-8 -*-
"""Thanh "Chinh them" dung chung cho Doi nen, Spotlight, Vet chuyen dong: nen (mo, toi / sang, am / lanh) va ca anh (sang, tuong phan, dam, am).
Xem truoc (xem_cc.py) va luc Chay (doi_nen.py, spotlight.py, hau_ky.py) cung goi cac ham nay nen ra y nhau."""
import json, re
import numpy as np, cv2
THANH = {"nen_mo": 0, "nen_toi": -1, "nen_am": -1, "sang": -1, "tp": -1, "dam": -1, "am": -1, "bong": 0, "den": 0, "khop": 0, "nz": 0, "nx": -1, "ny": -1, "lat": 0}      # ten: muc thap nhat

def sach(c):
    """chi giu so hop le; nhan dict hoac chuoi json"""
    try: c = json.loads(c) if isinstance(c, str) and c else c
    except ValueError: c = None
    ra = {}
    for k, v in (c if isinstance(c, dict) else {}).items():
        if k == "mau" and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)): ra[k] = str(v)
        if k not in THANH: continue
        try: v = float(v)
        except (TypeError, ValueError): continue
        if v == v: ra[k] = min(max(v, THANH[k]), 2. if k == "den" else 1.)
    return ra

def nen(B, c):
    """B: rieng lop nen, 0..255"""
    mo, toi, am = (c.get(k, 0) for k in ("nen_mo", "nen_toi", "nen_am"))
    if mo > 0: B = cv2.GaussianBlur(np.asarray(B, np.float32), (0, 0), max(max(B.shape[:2]) * .03 * mo, .5))
    if toi > 0: B = B * (1 - .88 * toi)
    if toi < 0: B = 255 * (np.clip(B, 0, 255) / 255) ** (1 / (1 - 1.5 * toi))
    return np.clip(B * np.float32([1 + .2 * am, 1 + .02 * am, 1 - .24 * am]), 0, 255) if am else B

def tren_anh(I, A, c):
    """nen nam san trong anh (0..1): chi doi toi / sang, am / lanh, mo hinh giu nguyen"""
    if not (c.get("nen_toi") or c.get("nen_am")): return I
    a = cv2.GaussianBlur(np.asarray(A, np.float32), (0, 0), max(max(A.shape) / 2400, .6))[..., None]; return I * a + nen(I * 255, {**c, "nen_mo": 0}) / 255 * (1 - a)

def ca_anh(I, c):
    """I 0..255, cung cong thuc voi buoc Anh sang cua Chinh theo quy trinh"""
    a = {k: c[k] for k in ("sang", "tp", "dam", "am") if c.get(k)}
    if not a: return I
    import quy_trinh as QT; return QT.anh_sang(np.clip(np.asarray(I, np.float32) + .5, 0, 255).astype(np.uint8), a)
