"""같은 달을 함께 추출하는 순환 블록 부트스트랩."""
import numpy as np
import pandas as pd


def block_indices(n, block, draws, seed):
    rng = np.random.default_rng(seed)
    k = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(draws, k))
    return ((starts[:, :, None] + np.arange(block)) % n).reshape(draws, -1)[:, :n]


def _stats(r, f):
    """r, f: (..., 월). 월수익률과 현금수익률."""
    x = r - f
    nav = np.cumprod(1 + r, axis=-1)
    peak = np.maximum(np.maximum.accumulate(nav, axis=-1), 1.0)
    return {"sharpe": x.mean(-1) / x.std(-1, ddof=1) * np.sqrt(12),
            "cagr": nav[..., -1] ** (12 / r.shape[-1]) - 1,
            "vol": r.std(-1, ddof=1) * np.sqrt(12),
            "mdd_m": (nav / peak - 1).min(-1)}


def paired_difference(a, b, rf, block=6, draws=10000, seed=0, level=0.95):
    """a - b 지표 차이의 백분위 신뢰구간과 양측 p값(재중심화)."""
    df = pd.concat([a, b, rf], axis=1).dropna()
    A, B, F = df.values.T
    ix = block_indices(len(df), block, draws, seed)
    sa, sb = _stats(A[ix], F[ix]), _stats(B[ix], F[ix])
    pa, pb = _stats(A, F), _stats(B, F)
    q = [(1 - level) / 2, (1 + level) / 2]
    out = {}
    for k in sa:
        d, p = sa[k] - sb[k], float(pa[k] - pb[k])
        lo, hi = np.quantile(d, q)
        out[k] = {"diff": p, "lo": float(lo), "hi": float(hi), "se": float(d.std(ddof=1)),
                  "p": float((np.abs(d - d.mean()) >= abs(p)).mean()), "share_pos": float((d > 0).mean())}
    return pd.DataFrame(out).T


def sharpe_diff_hac(a, b, rf, lags=6):
    """Sharpe 차이의 델타법 표준오차(Newey-West). 부트스트랩 교차 확인용."""
    df = pd.concat([a - rf, b - rf], axis=1).dropna()
    x, y = df.values.T
    m = np.array([x.mean(), y.mean(), (x**2).mean(), (y**2).mean()])
    u = np.column_stack([x, y, x**2, y**2]) - m
    n = len(u)
    S = u.T @ u / n
    for l in range(1, lags + 1):
        g = u[l:].T @ u[:-l] / n
        S += (1 - l / (lags + 1)) * (g + g.T)
    va, vb = m[2] - m[0] ** 2, m[3] - m[1] ** 2
    g = np.array([m[2] / va**1.5, -m[3] / vb**1.5, -0.5 * m[0] / va**1.5, 0.5 * m[1] / vb**1.5])
    return float((m[0] / va**.5 - m[1] / vb**.5) * 12**.5), float(np.sqrt(g @ S @ g / n) * 12**.5)
