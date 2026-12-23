import numpy as np
import pandas as pd
import pytest

from mas import attribution as at
from mas import data as da
from mas import engine as en
from mas import metrics as me
from mas import stats as st
from mas import strategies as sg


@pytest.fixture(scope="module")
def setup(cfg, market):
    close, opn, rate = market
    cash = da.bill_returns(rate, close.index)
    dec = da.month_end_dates(close.index)
    dec = dec[dec >= "2008-01-31"]
    tg, cov = sg.build_targets(close, cfg, dec)
    return close, opn, cash, dec, tg, cov


# 정보 시점
def test_future_prices_do_not_change_past_targets(cfg, setup):
    close, _, _, dec, tg, _ = setup
    t = dec[15]
    bumped = close.copy()
    bumped.loc[bumped.index > t] *= np.linspace(.5, 2, (bumped.index > t).sum())[:, None]
    tg2, _ = sg.build_targets(bumped, cfg, dec)
    for k in ("TEW", "TIV", "IV", "EMEW", "RMEW", "RT", "ERC"):
        pd.testing.assert_frame_equal(tg[k].loc[:t], tg2[k].loc[:t])
        if k != "EMEW" and k != "TEW":
            assert not np.allclose(tg[k].loc[dec[16]:], tg2[k].loc[dec[16]:])


def test_covariance_uses_only_window_ending_on_decision(cfg, setup):
    close, _, _, dec, _, cov = setup
    u = cfg["universe"]
    r = close[u].pct_change()
    i = close.index.get_loc(dec[5])
    exp = np.cov(r.values[i - 62:i + 1].T, ddof=1) * 252
    np.testing.assert_allclose(cov[dec[5]], exp)


def test_month_end_is_actual_last_trading_day_and_incomplete_month_excluded(setup):
    close, _, _, dec, _, _ = setup
    for t in dec:
        nxt = close.index[close.index.get_loc(t) + 1]
        assert nxt.month != t.month
    assert dec[-1] < pd.Timestamp("2011-03-01")


@pytest.mark.parametrize("lag,price", [(0, "close"), (1, "open"), (1, "close"), (5, "close")])
def test_execution_dates_and_ledger(setup, lag, price):
    close, opn, cash, dec, tg, _ = setup
    r = en.run(tg["TEW"], close, opn, cash, .001, lag, price)
    for _, s in r.schedule.iterrows():
        assert close.index.get_loc(s.execution) - close.index.get_loc(s.decision) == lag
    # 보유자산 + 현금 = NAV, NAV 변화 = 손익 + 이자 - 비용
    np.testing.assert_allclose(r.holdings.sum(axis=1) + r.cash, r.nav, atol=1e-13)
    flow = r.pnl.sum(axis=1) + r.interest - r.cost
    np.testing.assert_allclose(r.nav.diff().iloc[1:], flow.iloc[1:], atol=1e-13)
    np.testing.assert_allclose(r.cost.loc[r.trades.index], .001 * r.trades.abs().sum(axis=1), atol=1e-15)
    assert r.cash.min() > -1e-12


def test_post_trade_weights_equal_targets(setup):
    close, opn, cash, _, tg, _ = setup
    for k, w in tg.items():
        r = en.run(w, close, opn, cash, .001)
        got = r.weights.loc[r.schedule.execution].values
        np.testing.assert_allclose(got, w.values[: len(got)], atol=1e-12)
        assert (w.sum(axis=1) <= 1 + 1e-12).all()


def test_first_day_cost_and_nav_start(setup):
    close, opn, cash, _, tg, _ = setup
    r = en.run(tg["EW"], close, opn, cash * 0, .001)
    assert r.nav.iloc[0] == 1.0
    assert r.nav.iloc[1] == pytest.approx(1 / 1.001, abs=1e-12)  # 비용 차감 후 100% 투자


def test_same_close_monthly_matches_hand_calculation(setup):
    close, opn, cash, dec, tg, _ = setup
    r = en.run(tg["EW"], close, opn, cash * 0, 0.0, lag=0)
    exp = close.loc[dec[1], tg["EW"].columns[:8]] / close.loc[dec[0], tg["EW"].columns[:8]]
    assert r.nav.loc[dec[1]] == pytest.approx(exp.mean(), rel=1e-12)


# 전략 정의
def test_matched_exposure_and_matched_risk(setup):
    _, _, _, dec, tg, cov = setup
    np.testing.assert_allclose(tg["EMEW"].sum(axis=1), tg["TEW"].sum(axis=1))
    for t in dec:
        a, b = (sg.ex_ante_vol(tg[k].loc[t].values[:8], cov[t]) for k in ("RMEW", "TEW"))
        assert a == pytest.approx(b) or tg["RMEW"].loc[t].sum() == pytest.approx(1)
        assert sg.ex_ante_vol(tg["RT"].loc[t].values[:8], cov[t]) <= .08 + 1e-12


def test_erc_equalizes_risk_but_inverse_vol_does_not():
    s = np.array([.05, .15, .2])
    c = np.array([[1, -.3, .1], [-.3, 1, .7], [.1, .7, 1]]) * np.outer(s, s)
    np.testing.assert_allclose(sg.risk_contribution(sg.equal_risk_contribution(c), c), 1 / 3, atol=1e-8)
    iv = 1 / s / (1 / s).sum()
    assert np.ptp(sg.risk_contribution(iv, c)) > .05
    eq = np.where(np.eye(3) == 1, 1, .4) * np.outer(s, s)
    np.testing.assert_allclose(sg.equal_risk_contribution(eq), iv, atol=1e-8)
    # 상관계수가 모두 같지 않아도 자산별 평균 상관계수가 같으면 일치한다
    v = np.array([.05, .15, .2, .1])
    r = np.array([[1, .6, .1, .2], [.6, 1, .2, .1], [.1, .2, 1, .6], [.2, .1, .6, 1]])
    np.testing.assert_allclose(sg.equal_risk_contribution(r * np.outer(v, v)), 1 / v / (1 / v).sum(), atol=1e-8)


def test_excess_return_signal_uses_cash_over_same_window(cfg, setup):
    close, _, cash, dec, tg, _ = setup
    x, _ = sg.build_targets(close, cfg, dec, cash=cash)
    t = dec[10]
    s = close.index[(close.index.year == t.year - 1) & (close.index.month == t.month)][-1]
    held = close.loc[t] / close.loc[s] - 1 > (1 + cash[(cash.index > s) & (cash.index <= t)]).prod() - 1
    assert ((x["TEW"].loc[t] > 0)[cfg["universe"]] == held[cfg["universe"]]).all()
    assert x["TEW"].sum().sum() <= tg["TEW"].sum().sum()


# 현금
def test_bill_return_units_and_calendar_days():
    d = pd.DatetimeIndex(["2024-01-04", "2024-01-05", "2024-01-08"])
    r = da.bill_returns(pd.Series([5.0, 5.0, 9.0], d), d)
    g = 1 / (1 - .05 * 91 / 360)
    assert r.iloc[1] == pytest.approx(g ** (1 / 91) - 1)
    assert r.iloc[2] == pytest.approx(g ** (3 / 91) - 1)  # 주말 3일, 당일 금리 9%는 미사용
    assert (1 + r.iloc[1]) ** 365 - 1 == pytest.approx(.0523, abs=2e-4)


def test_extra_lag_uses_earlier_quote():
    d = pd.bdate_range("2024-01-02", periods=6)
    q = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0], d)
    base, lag = da.bill_returns(q, d), da.bill_returns(q, d, extra_lag=1)
    f = lambda x, n: (1 / (1 - x / 100 * 91 / 360)) ** (n / 91) - 1
    n = (d[4] - d[3]).days
    assert base.iloc[4] == pytest.approx(f(4.0, n)) and lag.iloc[4] == pytest.approx(f(3.0, n))


def test_rate_source_and_hash_are_recorded(tmp_path):
    import hashlib
    import zipfile
    z = tmp_path / "raw.zip"
    csv = "observation_date,DTB3\n2024-01-02,5.0\n"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("manifest.json", "{}")
    (tmp_path / "DTB3.csv").write_text(csv)
    used = da.load_raw(z, tmp_path)[2]["rate_used"]["DTB3"]
    assert used["source"].startswith("csv:") and used["sha256"] == hashlib.sha256(csv.encode()).hexdigest()
    with zipfile.ZipFile(z, "a") as f:
        f.writestr("rates/DTB3.csv", csv.replace("5.0", "4.0"))
    used = da.load_raw(z, tmp_path)[2]["rate_used"]["DTB3"]
    assert used["source"].startswith("zip:") and used["sha256"] == hashlib.sha256(csv.replace("5.0", "4.0").encode()).hexdigest()


def test_cash_portfolio_earns_bill_and_has_zero_excess(setup):
    close, opn, cash, _, tg, _ = setup
    r = en.run(tg["CASH"], close, opn, cash, .001)
    np.testing.assert_allclose(r.returns, cash.loc[r.returns.index], atol=1e-14)
    assert r.cost.sum() == 0


def test_stale_rate_raises():
    d = pd.bdate_range("2024-01-01", periods=20)
    with pytest.raises(ValueError):
        da.bill_returns(pd.Series([5.0], d[:1]), d)


# 성과지표와 기여도
def test_drawdown_includes_initial_nav():
    i = pd.to_datetime(["2020-01-31", "2020-02-28", "2020-03-31"])
    assert me.max_drawdown(pd.Series([1, .9, .95], i)) == pytest.approx(-.1)


def test_daily_drawdown_not_smaller_than_monthly(setup):
    close, opn, cash, _, tg, _ = setup
    r = en.run(tg["EW"], close, opn, cash, .001)
    assert me.max_drawdown(r.nav) <= me.max_drawdown(me.month_end_nav(r.nav)) + 1e-15


def test_contributions_reconcile(setup):
    close, opn, cash, _, tg, _ = setup
    r = en.run(tg["TEW"], close, opn, cash, .001)
    a, b = r.nav.index[0], r.nav.index[-1]
    assert at.period_contribution(r, a, b).sum() == pytest.approx(r.nav.iloc[-1] / r.nav.iloc[0] - 1, abs=1e-12)
    m = at.monthly_contribution(r)
    np.testing.assert_allclose(m.sum(axis=1), r.monthly_returns(), atol=1e-12)
    assert at.realized_risk_contribution(r, a, b).sum() == pytest.approx(1)


# 비정상 입력
def _raw(close):
    return {t: pd.DataFrame({"Open": close[t], "Close": close[t], "Adj Close": close[t]}) for t in close}


def test_missing_prices_are_logged_and_long_gap_raises(market):
    close = market[0].copy()
    close.iloc[100, 2] = np.nan
    f, o, miss = da.build_panel(_raw(close), list(close))
    assert len(miss) == 1 and f.iloc[100, 2] == f.iloc[99, 2]
    close.iloc[200:204, 1] = np.nan
    with pytest.raises(ValueError):
        da.build_panel(_raw(close), list(close))
    bad = market[0].copy()
    bad.iloc[50, 0] = -1
    with pytest.raises(ValueError):
        da.build_panel(_raw(bad), list(bad))


def test_invalid_weights_raise(setup):
    close, opn, cash, _, tg, _ = setup
    for f in (1.2, -1.0, np.nan):
        with pytest.raises(ValueError):
            en.run(tg["EW"] * f, close, opn, cash, .001)


# 통계
def test_bootstrap_reproducible_and_paired(setup):
    close, opn, cash, _, tg, _ = setup
    a, b, f = (en.run(tg[k], close, opn, cash, .001).monthly_returns() for k in ("TEW", "EW", "CASH"))
    x = st.paired_difference(a, b, f, draws=500, seed=1)
    pd.testing.assert_frame_equal(x, st.paired_difference(a, b, f, draws=500, seed=1))
    same = st.paired_difference(a, a, f, draws=200, seed=1)
    assert (same[["diff", "lo", "hi"]].abs() < 1e-15).all().all()
    ix = st.block_indices(37, 6, 50, 0)
    assert ix.shape == (50, 37) and ((np.diff(ix[:, :6]) % 37) == 1).all()
    assert x.loc["sharpe", "diff"] == pytest.approx(st.sharpe_diff_hac(a, b, f)[0], rel=.05)
