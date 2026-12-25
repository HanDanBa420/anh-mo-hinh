# -*- coding: utf-8 -*-
"""Loi bai hat luu theo tung bai nhac (2026-12-25): _work/lyric_nhac.json, khoa = id bai Douyin/TikTok hoac ten file bo phan (BPM, do dai) nen doi ten van nhan ra.
{khoa: {"ten", "cau": [{chu, t0, het, gio?, kieu?}], "loi", "luc"}}; gio tinh theo file nhac. Khong luu git."""
import json, os, re, threading, time, unicodedata
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "_work", "lyric_nhac.json"); KHOA = threading.RLock()
def khoa(f):
    f = unicodedata.normalize("NFC", os.path.splitext(os.path.basename(f))[0]); m = re.search(r"\[(\d{15,})\]", f)
    return m.group(1) if m else re.sub(r"\s*\([^()]*\)\s*$", "", f).strip() or f
def doc():
    if not os.path.isfile(F): return {}
    with open(F, encoding="utf-8") as h: return json.load(h)
def sach(ds):
    r = []
    for c in list(ds or [])[:2000]:
        try: t, h = round(float(c["t0"]), 2), round(float(c["het"]), 2)
        except (KeyError, TypeError, ValueError): continue
        x = {"chu": str(c.get("chu") or "")[:300], "t0": max(0, t), "het": max(h, t + .1)}
        if isinstance(c.get("gio"), list): x["gio"] = [round(float(g), 2) for g in c["gio"][:200]]
        if c.get("kieu") in ("bung", "doc", "dai"): x["kieu"] = c["kieu"]
        r.append(x)
    return sorted(r, key=lambda c: c["t0"])
def lay(f):
    x = doc().get(khoa(f)) or {}; return {"cau": x.get("cau") or [], "loi": x.get("loi") or ""}
def luu(f, cau, loi=None, doan=None):
    """doan = [tu, den]: chi thay cac cau nam trong doan do (sua o buoc 2), cau ngoai doan giu nguyen."""
    with KHOA:
        d = doc(); k = khoa(f); cu = d.get(k) or {}; moi = sach(cau)
        if doan:
            a, b = float(doan[0]), float(doan[1]); trong = lambda c: c["het"] > a and c["t0"] < b; moi = sorted([c for c in cu.get("cau") or [] if not trong(c)] + [c for c in moi if trong(c)], key=lambda c: c["t0"])
        lo = cu.get("loi", "") if loi is None else str(loi)[:20000]
        if moi or lo.strip(): d[k] = {"ten": os.path.basename(f), "cau": moi, "loi": lo, "luc": time.time()}
        else: d.pop(k, None)
        with open(F + ".tam", "w", encoding="utf-8") as h: json.dump(d, h, ensure_ascii=False, indent=1)
        os.replace(F + ".tam", F); return {"cau": moi, "loi": lo}
