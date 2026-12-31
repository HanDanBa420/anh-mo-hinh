# -*- coding: utf-8 -*-
"""can(f): cat anh 9:16 quanh mo hinh (dung mat na chung)"""
import numpy as np, video_nho as VN
from mat_na_chu import chung
def can(f):
    im = VN.doc(f); m = np.asarray(chung(f)) > 128; c = np.where(m.sum(0) > m.shape[0] * .03)[0]; r = np.where(m.any(1))[0]; return VN.cat_doc(im, (c[0] + c[-1]) / 2 / m.shape[1], (r[0] + r[-1]) / 2 / m.shape[0])
