"""일별 NAV 백테스트. 목표비중을 체결한 뒤 다음 리밸런싱까지 실제 보유금액이 변동한다."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Result:
    nav: pd.Series          # 첫 의사결정일 1.0에서 시작
    holdings: pd.DataFrame  # 장 마감 후 위험자산 평가액
    cash: pd.Series
    pnl: pd.DataFrame       # 자산별 일별 손익 (NAV 단위)
    interest: pd.Series
    cost: pd.Series
    trades: pd.DataFrame    # 체결일별 순매매금액
    pre_trade: pd.DataFrame  # 체결 직전 평가액
    pre_cash: pd.Series
    schedule: pd.DataFrame  # 의사결정일과 체결일

    @property
    def returns(self):
        return self.nav.pct_change().iloc[1:]

    @property
    def weights(self):
        return self.holdings.div(self.nav, axis=0)

    def monthly_returns(self):
        last = self.nav.groupby([self.nav.index.year, self.nav.index.month]).tail(1)
        return last.pct_change().iloc[1:]


def rebalance(h, cash, w, k):
    """비용을 뺀 NAV에서 목표비중이 정확히 맞도록 거래한다. V' = V - k * sum|w V' - h|."""
    v = h.sum() + cash
    post = v
    for _ in range(100):
        new = v - k * np.abs(w * post - h).sum()
        if abs(new - post) < 1e-15:
            break
        post = new
    trade = w * post - h
    cost = k * np.abs(trade).sum()
    return h + trade, cash - trade.sum() - cost, trade, cost


def run(targets, close, opn, cash_ret, cost_rate, lag=1, price="close", start=None, end=None):
    """targets의 index는 의사결정일. lag 거래일 뒤에 체결하며 lag=0은 같은 종가 체결이다."""
    if price not in ("open", "close") or (price == "open" and lag < 1):
        raise ValueError("시가 체결은 lag 1 이상에서만 가능")
    W = targets.values
    if not np.isfinite(W).all() or (W < -1e-12).any() or (W.sum(1) > 1 + 1e-9).any():
        raise ValueError("목표비중은 0 이상이고 합계가 1 이하여야 함")
    dates = close.index
    start = pd.Timestamp(start) if start is not None else targets.index[0]
    end = pd.Timestamp(end) if end is not None else dates[-1]
    i0 = dates.get_loc(start)
    i1 = dates.searchsorted(end, side="right") - 1
    execs, sched = {}, []
    for j, t in enumerate(targets.index):
        e = dates.get_loc(t) + lag
        if e <= i1 and e >= i0:
            execs[e] = W[j]
            sched.append((t, dates[e]))
    P, O, C = close.values, opn[close.columns].values, cash_ret.reindex(dates).values
    m, n = i1 - i0 + 1, P.shape[1]
    hold, pnl = np.zeros((m, n)), np.zeros((m, n))
    cash_a, intr, cost_a, nav = (np.zeros(m) for _ in range(4))
    trades, pre, pre_c = {}, {}, {}
    h, c = np.zeros(n), 1.0
    for a, i in enumerate(range(i0, i1 + 1)):
        ex = execs.get(i)
        if a > 0:
            intr[a] = c * C[i]
            c += intr[a]
            first = O[i] / P[i - 1] if (ex is not None and price == "open") else P[i] / P[i - 1]
            pnl[a] = h * (first - 1)
            h = h * first
        if ex is not None:
            pre[dates[i]], pre_c[dates[i]] = h.copy(), c
            h, c, tr, cost_a[a] = rebalance(h, c, ex, cost_rate)
            trades[dates[i]] = tr
            if price == "open":
                g = P[i] / O[i]
                pnl[a] += h * (g - 1)
                h = h * g
        hold[a], cash_a[a], nav[a] = h, c, h.sum() + c
    idx, cols = dates[i0:i1 + 1], close.columns
    nav_s = pd.Series(nav, idx, name="nav")
    return Result(nav_s, pd.DataFrame(hold, idx, cols), pd.Series(cash_a, idx), pd.DataFrame(pnl, idx, cols),
                  pd.Series(intr, idx), pd.Series(cost_a, idx), pd.DataFrame(trades, cols).T,
                  pd.DataFrame(pre, cols).T, pd.Series(pre_c, dtype=float),
                  pd.DataFrame(sched, columns=["decision", "execution"]))
