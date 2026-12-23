"""Phase 0 Notebook의 월별 엔진을 같은 수식으로 옮긴 재현용 코드."""
import numpy as np
import pandas as pd


def run_phase0(close, vol_days=63, months=12, cost=0.001, end="2026-06-30", formation_start="2008-01-31"):
    p = close.loc["2007-01-01":end]
    mp = p.resample("ME").last()
    mr = mp.pct_change(fill_method=None)
    vol = (p.pct_change(fill_method=None).rolling(vol_days).std() * np.sqrt(252)).resample("ME").last()
    tr = mp.pct_change(months, fill_method=None)
    sig = (tr > 0).astype(float).where(tr.notna())
    iv = (1 / vol).div((1 / vol).sum(axis=1, min_count=p.shape[1]), axis=0)
    ew = pd.DataFrame(1 / p.shape[1], mp.index, mp.columns)
    out, turn = {}, {}
    for name, w in {"Equal Weight": ew, "Inverse Volatility": iv, "Trend + Equal Weight": sig * ew,
                    "Trend + Inverse Volatility": sig * iv}.items():
        w = w.loc[formation_start:]
        r = mr.reindex(w.index)
        gross = (w.shift(1) * r).sum(axis=1, min_count=p.shape[1])
        drift = (w.shift(1) * (1 + r)).div(1 + gross, axis=0).fillna(0.0)
        turn[name] = (w - drift).abs().sum(axis=1)
        out[name] = (gross - turn[name].shift(1) * cost).dropna()
    spy = mr.loc[out["Equal Weight"].index, "SPY"].copy()
    spy.iloc[0] -= cost
    out["SPY Buy & Hold"] = spy
    return pd.DataFrame(out), pd.DataFrame(turn)


def phase0_metrics(r):
    w = (1 + r).cumprod()  # Phase 0 정의 그대로 최초 NAV 1을 고점에 넣지 않음
    cagr = w.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std() * 12**.5
    mdd = (w / w.cummax() - 1).min()
    return pd.DataFrame({"CAGR": cagr, "Annualized Volatility": vol, "Sharpe Ratio": r.mean() / r.std() * 12**.5,
                         "Maximum Drawdown": mdd, "Calmar Ratio": cagr / mdd.abs()})
