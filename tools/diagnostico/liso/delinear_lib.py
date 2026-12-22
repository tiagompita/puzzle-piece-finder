import numpy as np, cv2
from src.desenho import contorno as C
def fill(poly, shape, off):
    m = np.zeros(shape, np.uint8); cv2.fillPoly(m, [np.round(np.asarray(poly, float).reshape(-1, 2) - off).astype(np.int32)], 1); return m > 0
def bdist(a, b, mm):
    """distâncias (mm) da fronteira de a à fronteira de b"""
    ea = a ^ cv2.erode(a.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    eb = b ^ cv2.erode(b.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    dt = cv2.distanceTransform((~eb).astype(np.uint8), cv2.DIST_L2, 5) * mm
    return dt[ea]
def smooth_mask(m, mm, sig=0.25):
    rgba = np.zeros(m.shape + (4,), np.uint8); rgba[..., 3] = m * 255
    o = C.smooth_alpha(rgba, mm, sig, lambda x: x.copy()); return o[..., 3] > 127
def largest(m):
    n, lb, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4)
    if n <= 1: return m
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])); r = lb == k
    # fechar buracos
    ff = r.astype(np.uint8).copy(); h, w = ff.shape; msk = np.zeros((h+2, w+2), np.uint8)
    inv = (~r).astype(np.uint8); cv2.floodFill(inv, msk, (0, 0), 0); return r | (inv > 0)
