"""Du phong cho goi imageio-ffmpeg (thu muc _du_phong nam trong PYTHONPATH khi chay tu phan mem / dung_video.bat).
Neu goi that da cai thi dung goi that; neu chua cai thi dung ffmpeg co san (PATH hoac C:\\teo\\tools\\ffmpeg\\bin)."""
import os, sys, shutil, importlib.machinery, importlib.util

_day = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.machinery.PathFinder.find_spec(
    "imageio_ffmpeg", [p for p in sys.path if os.path.abspath(p or ".") != _day])
_that = None
if _spec is not None:
    _toi = sys.modules.get(__name__)
    try:
        _that = importlib.util.module_from_spec(_spec)
        sys.modules[__name__] = _that          # de cac import tuong doi ben trong goi that chay dung
        _spec.loader.exec_module(_that)
    except Exception:
        _that = None
        sys.modules[__name__] = _toi

__version__ = getattr(_that, "__version__", "du_phong")


def get_ffmpeg_exe():
    if _that is not None:
        try:
            return _that.get_ffmpeg_exe()
        except Exception:
            pass
    for p in (os.environ.get("IMAGEIO_FFMPEG_EXE"), shutil.which("ffmpeg"),
              r"C:\teo\tools\ffmpeg\bin\ffmpeg.exe", os.path.expanduser(r"~\tools\ffmpeg\bin\ffmpeg.exe")):
        if p and os.path.isfile(p):
            return p
    raise RuntimeError("Khong tim thay ffmpeg. Cai bang: python -m pip install --user imageio-ffmpeg")
