"""성과 기여도와 위험 기여도."""
import numpy as np
import pandas as pd


def period_contribution(res, start, end):
    """구간 누적 기여도 = 구간 손익 / 구간 시작 NAV. 합계는 누적수익률과 정확히 같다."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    mask = (res.nav.index > s) & (res.nav.index <= e)
    base = res.nav.loc[s]
    out = (res.pnl[mask].sum() / base)
    out["현금 이자"] = res.interest[mask].sum() / base
    out["거래비용"] = -res.cost[mask].sum() / base
    return out


def monthly_contribution(res):
    """월별 기여도. 각 월의 합계는 그 달 수익률과 같지만 월별 값을 더해도 누적수익률이 되지 않는다."""
    ends = res.nav.groupby([res.nav.index.year, res.nav.index.month]).tail(1).index
    rows = {b: period_contribution(res, a, b) for a, b in zip(ends[:-1], ends[1:])}
    return pd.DataFrame(rows).T


def realized_risk_contribution(res, start, end):
    """실현 변동성 기여 비율: cov(월별 자산 기여도, 포트폴리오 수익률) / 분산."""
    m = monthly_contribution(res)
    m = m[(m.index > pd.Timestamp(start)) & (m.index <= pd.Timestamp(end))]
    p = m.sum(axis=1)
    return m.apply(lambda c: np.cov(c, p, ddof=1)[0, 1]) / p.var(ddof=1)
