import numpy as np


def norm(t):
    return t / np.maximum(1e-12, np.linalg.norm(t, axis=-1, keepdims=True))


def shading(p, u, f):
    d = u[f[:, 1:]] - u[f[:, 0, None]]
    e = p[f[:, 1:]] - p[f[:, 0, None]]
    det = np.linalg.det(d)
    n = np.zeros_like(p)
    t = n.copy()
    h = np.zeros(len(n))
    N = np.cross(e[:, 0], e[:, 1])
    T = norm(e[:, 0] * d[:, 1, 1, None] - e[:, 1] * d[:, 0, 1, None]) * np.sign(
        det[:, None]
    )
    for a in f.T:
        np.add.at(n, a, N)
        np.add.at(t, a, T)
        np.add.at(h, a, np.sign(det))
    bad = np.linalg.norm(n, axis=1) < 1e-9
    n[bad] = [0, 1, 0]
    n = norm(n)
    t -= n * (t * n).sum(1)[:, None]
    bad = np.linalg.norm(t, axis=1) < 1e-7
    t[bad] = np.cross(n[bad], np.eye(3)[np.abs(n[bad]).argmin(1)])
    return n, norm(t), np.where(h > 0, 129, 127)
