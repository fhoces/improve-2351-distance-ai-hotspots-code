"""Median regression by linear programming, with a cluster-robust variance in the
manner of Parente and Santos Silva (2016), the method of the Stata command qreg2."""
import numpy as np
from scipy import sparse
from scipy.optimize import linprog
from scipy.stats import norm


def fit(y, X, q=0.5):
    n, k = X.shape
    scale = X.std(axis=0)
    scale[scale == 0] = 1.0
    Xs = X / scale
    # min q*1'u+ + (1-q)*1'u-  s.t. Xs b + u+ - u- = y ; b free, u >= 0
    c = np.concatenate([np.zeros(k), q * np.ones(n), (1 - q) * np.ones(n)])
    I = sparse.eye(n, format="csr")
    A = sparse.hstack([sparse.csr_matrix(Xs), I, -I], format="csr")
    bounds = [(None, None)] * k + [(0, None)] * (2 * n)
    r = linprog(c, A_eq=A, b_eq=y, bounds=bounds, method="highs")
    if r.status != 0:
        raise RuntimeError("linear program failed: " + r.message)
    return r.x[:k] / scale


def bandwidth(u, n, q, kind="hsheather", alpha=0.05):
    if kind != "hsheather":
        raise ValueError("bandwidth not implemented: " + kind)
    x0 = norm.ppf(q)
    f0 = norm.pdf(x0)
    hs = n ** (-1 / 3) * norm.ppf(1 - alpha / 2) ** (2 / 3) * ((1.5 * f0 ** 2) / (2 * x0 ** 2 + 1)) ** (1 / 3)
    iqr = np.subtract(*np.percentile(u, [75, 25]))
    kappa = min(np.std(u, ddof=1), iqr / 1.34)
    return kappa * (norm.ppf(min(q + hs, 0.999)) - norm.ppf(max(q - hs, 0.001)))


def kernel(z, kind="epa"):
    if kind == "epa":
        return np.where(np.abs(z) <= 1, 0.75 * (1 - z ** 2), 0.0)
    if kind == "uniform":
        return np.where(np.abs(z) <= 1, 0.5, 0.0)
    if kind == "gaussian":
        return norm.pdf(z)
    raise ValueError(kind)


def cluster_vcov(y, X, b, groups, q=0.5, kern="epa", bw="hsheather"):
    n = len(y)
    u = y - X @ b
    h = bandwidth(u, n, q, bw)
    w = kernel(u / h, kern) / h
    A = (X * w[:, None]).T @ X / n
    psi = q - (u < 0).astype(float)
    S = X * psi[:, None]
    _, inv = np.unique(groups, return_inverse=True)
    G = np.zeros((inv.max() + 1, X.shape[1]))
    np.add.at(G, inv, S)
    B = G.T @ G / n
    Ai = np.linalg.pinv(A)
    return Ai @ B @ Ai / n


def pseudo_r2(y, X, b, q=0.5):
    def loss(r):
        return np.sum(r * (q - (r < 0)))
    return 1 - loss(y - X @ b) / loss(y - np.quantile(y, q))
