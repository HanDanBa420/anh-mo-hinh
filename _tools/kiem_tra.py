# -*- coding: utf-8 -*-
"""Buoc cuoi sau khi dung video (dung ffmpeg-skill):
  1. Kiem tra chuan TikTok (do phan giai, codec, fps, do to, dinh am).
  2. Neu do to lech -14 LUFS qua 1 LU hoac dinh am > -1 dBTP -> chuan hoa lai (giu nguyen hinh).
  3. Xuat ban _khong_nhac va ban _nhe (<= ~15 MB de gui).
Chay:  python kiem_tra.py <video.mp4> [--khong_nhe]
Co the goi tu Python 3.9: script tu goi skill bang `py -3.14`.
"""
import json, os, shutil, subprocess, sys

SKILL = os.path.join(os.path.expanduser("~"), ".claude", "skills", "ffmpeg-skill", "scripts")
FF_DIR = os.path.join(os.path.expanduser("~"), "tools", "ffmpeg", "bin")
FF = os.path.join(FF_DIR, "ffmpeg.exe")
if not os.path.exists(FF):                    # may khac: dung ffmpeg cua goi imageio-ffmpeg
    FF = __import__("imageio_ffmpeg").get_ffmpeg_exe()


def _env():
    e = dict(os.environ)
    e["PATH"] = FF_DIR + os.pathsep + e.get("PATH", "")
    e["PYTHONIOENCODING"] = "utf-8"
    return e


def _skill(tool, *args):
    cmd = ["py", "-3.14", os.path.join(SKILL, tool + ".py"), *args]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env())
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"status": "failed", "raw": (r.stdout + r.stderr)[-800:]}


def check(video):
    d = _skill("check", video, "--platform", "tiktok", "--json")
    rows = {c["check"]: c for c in d.get("checks", [])}
    return d, rows


def _num(s):
    try:
        return float(str(s).split()[0].replace("LUFS", "").replace("dBTP", ""))
    except Exception:
        return None


def main(video, nhe=True):
    if not os.path.exists(video):
        print("Kiem tra: khong thay video")
        return 0
    if not os.path.exists(SKILL):              # may khac khong co skill: bo buoc cham, van xuat ban khong nhac
        subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-an", "-c:v", "copy",
                        video[:-4] + "_khong_nhac.mp4"], check=False)
        return 0
    d, rows = check(video)
    if not rows:
        print("Kiem tra: loi chay ffmpeg-skill:", d.get("raw", d)[:300] if isinstance(d, dict) else d)
        return 1
    lufs = _num(rows.get("loudness", {}).get("value"))
    tp = _num(rows.get("true peak", {}).get("value"))
    sua = False
    if lufs is not None and (abs(lufs + 14) > 1.0 or (tp is not None and tp > -1.0)):
        tmp = video[:-4] + "_loudnorm.mp4"
        r = _skill("loudness", video, "-I", "-14", "--tp", "-1", "-o", tmp, "--overwrite", "--json-brief")
        if r.get("status") == "completed" and os.path.exists(tmp):
            os.replace(tmp, video)
            sua = True
            d, rows = check(video)
    # bao cao
    bad = [k for k, c in rows.items() if c["status"] == "FAIL"]
    warn = [k for k, c in rows.items() if c["status"] == "WARN" and k != "subtitles"]
    ok = sum(1 for c in rows.values() if c["status"] == "PASS")
    print("Kiem tra TikTok: %d/%d dat%s%s%s" % (
        ok, len(rows),
        ("; LOI: " + ", ".join(bad)) if bad else "",
        ("; canh bao: " + ", ".join(warn)) if warn else "",
        ("; da chuan hoa do to %.1f -> %s" % (lufs, rows.get("loudness", {}).get("value"))) if sua else
        ("; do to %s, dinh %s" % (rows.get("loudness", {}).get("value"), rows.get("true peak", {}).get("value")))))
    # ban khong nhac + ban nhe
    base = video[:-4]
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-an", "-c:v", "copy",
                    base + "_khong_nhac.mp4"], check=False)
    if os.path.exists(base + "_nhe.mp4"):
        os.remove(base + "_nhe.mp4")          # khong de lai ban nhe cu cua lan dung truoc
    if nhe and os.path.getsize(video) > 20 * 1024 * 1024:
        subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", video, "-c:v", "libx264",
                        "-crf", "26", "-preset", "medium", "-maxrate", "7M", "-bufsize", "14M", "-c:a", "copy",
                        "-movflags", "+faststart", base + "_nhe.mp4"], check=False)
        print("Ban nhe:", base + "_nhe.mp4")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1], "--khong_nhe" not in sys.argv))
