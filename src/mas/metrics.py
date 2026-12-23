"""성과지표. 정의는 docs/METHODOLOGY.md와 같다."""
import numpy as np
import pandas as pd


def drawdown(nav):
    """nav의 첫 값(최초 투자금)을 고점에 포함한다."""
    return nav / nav.cummax() - 1.0


def max_drawdown(nav):
    return float(drawdown(nav).min())


def month_end_nav(nav):
    return nav.groupby([nav.index.year, nav.index.month]).tail(1)


def sharpe(ret, rf, periods=12):
    x = (ret - rf).dropna()
    sd = x.std(ddof=1)
    return float(x.mean() / sd * np.sqrt(periods)) if sd > 1e-12 else np.nan


def summary(nav, cash_nav):
    """nav, cash_nav: 평가 시작일(직전 월말)부터 종료일까지의 일별 NAV."""
    m, c = month_end_nav(nav).pct_change().dropna(), month_end_nav(cash_nav).pct_change().dropna()
    years = len(m) / 12.0
    d = nav.pct_change().dropna()
    cagr = (nav.iloc[-1] / nav.iloc[0]) ** (1 / years) - 1
    mdd = max_drawdown(nav)
    return {
        "months": len(m), "total_return": nav.iloc[-1] / nav.iloc[0] - 1, "cagr": cagr,
        "vol_m": m.std(ddof=1) * np.sqrt(12), "vol_d": d.std(ddof=1) * np.sqrt(252),
        "sharpe": sharpe(m, c), "sharpe_rf0": sharpe(m, 0 * c),
        "mdd_d": mdd, "mdd_m": max_drawdown(month_end_nav(nav)),
        "calmar": cagr / abs(mdd) if mdd < 0 else np.nan,
        "worst_month": m.min(),
    }


def drawdown_episode(nav, start, end):
    """구간 내 낙폭과 회복. 회복일은 구간 저점 이후 직전 고점을 되찾은 첫 날(표본 전체에서 탐색)."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    w = nav.loc[s:e]
    dd = drawdown(w)
    trough = dd.idxmin()
    peak_val = w.loc[:trough].max()
    peak = w.loc[:trough].idxmax()
    after = nav.loc[trough:]
    rec = after.index[after >= peak_val]
    return {"return": w.iloc[-1] / w.iloc[0] - 1, "mdd": dd.min(), "peak": peak, "trough": trough,
            "recovery": rec[0] if len(rec) and dd.min() < 0 else pd.NaT,
            "days_to_recover": (rec[0] - trough).days if len(rec) and dd.min() < 0 else np.nan}


def capture(ret, bench):
    """벤치마크 상승월과 하락월의 기하평균 수익률 비율."""
    out = {}
    for k, mask in (("up", bench > 0), ("down", bench < 0)):
        a = (1 + ret[mask]).prod() ** (1 / mask.sum()) - 1
        b = (1 + bench[mask]).prod() ** (1 / mask.sum()) - 1
        out[k] = a / b
    return out
