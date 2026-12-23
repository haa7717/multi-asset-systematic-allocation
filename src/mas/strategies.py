"""월말 의사결정일까지의 가격만으로 목표비중을 만든다."""
import numpy as np
import pandas as pd

ANN = 252


def trend_signal(month_close, months, hurdle=None):
    """과거 총수익률이 0(또는 같은 기간 현금수익률 hurdle)보다 크면 1."""
    r = month_close / month_close.shift(months) - 1.0
    if hurdle is not None:
        r = r.sub(hurdle.reindex(r.index), axis=0)
    return (r > 0).astype(float).where(r.notna())


def covariances(close, decisions, days):
    """의사결정일별 연환산 표본공분산. 해당일까지의 일별 수익률 days개만 쓴다."""
    r = close.pct_change(fill_method=None)
    out = {}
    for t in decisions:
        w = r.loc[:t].tail(days)
        if len(w) < days or w.isna().any().any():
            raise ValueError(f"{t.date()} 공분산 추정에 필요한 자료 부족")
        out[t] = w.cov().values * ANN
    return out


def ex_ante_vol(w, cov):
    return float(np.sqrt(max(w @ cov @ w, 0.0)))


def risk_contribution(w, cov):
    """변동성에 대한 비율 기여도. 합계는 1."""
    v = w @ cov @ w
    return w * (cov @ w) / v if v > 0 else np.zeros_like(w)


def equal_risk_contribution(cov, tol=1e-12, max_iter=5000):
    """공분산을 쓰는 위험 균등배분. 자산마다 다른 자산과의 평균 상관계수가 같으면 역변동성과 일치한다."""
    n = len(cov)
    x = 1.0 / np.sqrt(np.diag(cov))
    for _ in range(max_iter):
        old = x.copy()
        for i in range(n):
            b = cov[i] @ x - cov[i, i] * x[i]
            x[i] = (-b + np.sqrt(b * b + 4 * cov[i, i] / n)) / (2 * cov[i, i])
        if np.abs(x / old - 1).max() < tol:
            break
    return x / x.sum()


NAMES = {
    "EW": "동일가중", "IV": "역변동성", "TEW": "추세+동일가중", "TIV": "추세+역변동성",
    "STEW": "고정비중 동일가중", "EMEW": "투자비중 일치 동일가중", "RMEW": "위험 일치 동일가중", "RT": "목표 변동성 동일가중",
    "ERC": "위험 균등배분", "6040": "60/40", "SPY": "SPY 단순 보유", "CASH": "현금(3개월 국채)",
}


def build_targets(close, cfg, decisions, trend_months=None, cov_days=None, target_vol=None, cash=None):
    """전략별 목표비중 dict. 열은 위험자산이며 나머지는 현금이다.

    cash(일별 현금수익률)를 주면 추세 기준을 0% 대신 같은 기간 현금수익률로 바꾼다.
    """
    uni = cfg["universe"]
    n = len(uni)
    trend_months = trend_months or cfg["trend_months"]
    cov_days = cov_days or cfg["cov_days"]
    target_vol = target_vol or cfg["target_vol"]
    cap = cfg["max_exposure"]
    me = close.loc[close.groupby([close.index.year, close.index.month]).tail(1).index, uni]
    hurdle = None
    if cash is not None:
        cn = (1 + cash).cumprod().reindex(me.index)
        hurdle = cn / cn.shift(trend_months) - 1.0
    sig = trend_signal(me, trend_months, hurdle).reindex(decisions)
    if sig.isna().any().any():
        raise ValueError("추세 신호에 필요한 과거 자료 부족")
    cov_vol = covariances(close[uni], decisions, cfg["vol_days"])
    cov = cov_vol if cov_days == cfg["vol_days"] else covariances(close[uni], decisions, cov_days)
    rows = {k: [] for k in ["EW", "IV", "TEW", "TIV", "EMEW", "RMEW", "RT", "ERC"]}
    ew = np.full(n, 1.0 / n)
    for t in decisions:
        s = sig.loc[t].values
        iv = 1.0 / np.sqrt(np.diag(cov_vol[t]))
        iv /= iv.sum()
        tew = ew * s
        vol_ew = ex_ante_vol(ew, cov[t])
        rows["EW"].append(ew)
        rows["IV"].append(iv)
        rows["TEW"].append(tew)
        rows["TIV"].append(iv * s)
        rows["EMEW"].append(ew * tew.sum())
        rows["RMEW"].append(ew * min(cap, ex_ante_vol(tew, cov[t]) / vol_ew))
        rows["RT"].append(ew * min(cap, target_vol / vol_ew))
        rows["ERC"].append(equal_risk_contribution(cov[t]))
    out = {k: pd.DataFrame(v, index=decisions, columns=uni).reindex(columns=close.columns, fill_value=0.0)
           for k, v in rows.items()}
    zero = pd.DataFrame(0.0, index=decisions, columns=close.columns)
    out["6040"] = zero.assign(**cfg["sixty_forty"])
    out["SPY"] = zero.assign(SPY=1.0).iloc[:1]
    out["CASH"] = zero.iloc[:1]
    return out, cov
