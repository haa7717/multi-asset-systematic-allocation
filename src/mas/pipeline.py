"""원자료에서 results/phase1의 모든 표를 만든다. 보고서와 엑셀은 이 결과만 읽는다."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import attribution as at
from . import data as da
from . import engine as en
from . import metrics as me
from . import phase0 as p0
from . import stats as st
from . import strategies as sg

ORDER = ["EW", "IV", "TEW", "TIV", "STEW", "EMEW", "RMEW", "RT", "ERC", "6040", "SPY", "CASH"]
PAIRS = [("TEW", "EW"), ("TEW", "EMEW"), ("TEW", "RMEW"), ("TEW", "STEW"), ("EMEW", "STEW"), ("RMEW", "EMEW"),
         ("IV", "EW"), ("TIV", "TEW"), ("ERC", "IV"), ("RT", "EW"), ("TEW", "6040")]
ALT = {"SPY": "VTI", "EFA": "VEA", "EEM": "VWO", "IEF": "IEI", "LQD": "IGIB", "GLD": "IAU", "VNQ": "IYR", "DBC": "GSG"}


def main(root, raw_zip):
    root = Path(root)
    out = root / "results/phase1"
    out.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((root / "config/phase1.json").read_text(encoding="utf-8"))
    uni, k = cfg["universe"], cfg["cost_rate"]
    prices, rates, manifest = da.load_raw(raw_zip)
    close, opn, miss = da.build_panel(prices, uni + ["AGG"], cfg["max_price_gap_days"])
    cash = da.bill_returns(rates["DTB3"], close.index, cfg["bill_days"])
    zero = cash * 0
    dec = da.month_end_dates(close.index)
    dec = dec[dec >= cfg["first_decision"]]
    T0, IS, BE, LE = dec[0], pd.Timestamp(cfg["is_end"]), pd.Timestamp(cfg["base_end"]), dec[-1]
    PER = {"전체": (T0, BE), "2008-2018": (T0, IS), "2019-2026": (IS, BE), "최신 확장": (T0, LE)}
    save = lambda df, name, **kw: df.to_csv(out / f"{name}.csv", encoding="utf-8-sig", **kw)
    info = {}

    # 전략 실행
    tg, cov = sg.build_targets(close, cfg, dec)
    base_dec = dec[dec < BE]
    avg_exp = float(tg["TEW"].loc[base_dec].sum(axis=1).mean())
    tg["STEW"] = tg["EW"] * avg_exp  # 표본 평균을 쓰는 사후 진단용
    R = {s: en.run(tg[s], close, opn, cash, k) for s in ORDER}
    cn = R["CASH"].nav
    M = pd.DataFrame({s: R[s].monthly_returns() for s in ORDER})
    # SPY 단순 보유의 일별 NAV는 원가격과 같은 정보이므로 공개 결과에서 뺀다
    save(pd.DataFrame({s: R[s].nav for s in ORDER if s != "SPY"}).loc[:BE], "daily_nav", index_label="date")
    save(M, "monthly_returns", index_label="month_end")
    rows = []
    for p, (a, b) in PER.items():
        for s in ORDER:
            n = R[s].nav.loc[a:b]
            w = R[s].weights.loc[a:b].sum(axis=1).iloc[1:]
            tr = R[s].trades.abs().sum(axis=1) / (R[s].pre_trade.sum(axis=1) + R[s].pre_cash)
            tr = tr[(tr.index > a) & (tr.index <= b)]
            if a == T0:
                tr = tr.iloc[1:]  # 최초 구성 제외
            m = me.summary(n, cn.loc[a:b])
            rows.append({"period": p, "strategy": s, **m, "avg_exposure": w.mean(), "min_exposure": w.min(),
                         "turnover": tr.sum() / (m["months"] / 12), "cost_total": R[s].cost[(R[s].cost.index > a) & (R[s].cost.index <= b)].sum() / n.iloc[0]})
    perf = pd.DataFrame(rows)
    save(perf, "performance", index=False)
    P = perf.set_index(["period", "strategy"])

    # Phase 0에서 Phase 1로 바뀐 이유
    net0, turn0 = p0.run_phase0(close[uni], cost=k)
    m0 = p0.phase0_metrics(net0.loc["2019":])
    old = pd.read_csv(root / "archive/phase0/results/phase0_oos_summary.csv", index_col=0)
    chk = pd.concat({"재현": m0, "기존 CSV": old[m0.columns], "차이": m0 - old[m0.columns]}, names=["구분"])
    save(chk, "phase0_reproduction")
    save(pd.DataFrame({"전체 기간(기존 표기값)": turn0.iloc[1:-1].mean() * 12,
                       "2019년 이후": turn0.loc["2018-12-31":].iloc[:-1].mean() * 12}), "phase0_turnover_check", index_label="strategy")
    rows = []
    name0 = {"EW": "Equal Weight", "TEW": "Trend + Equal Weight", "IV": "Inverse Volatility", "TIV": "Trend + Inverse Volatility"}
    for s, n0 in name0.items():
        rows.append({"strategy": s, "step": "0. Phase 0 (월별 엔진)", "cagr": m0.loc[n0, "CAGR"], "vol": m0.loc[n0, "Annualized Volatility"],
                     "sharpe": m0.loc[n0, "Sharpe Ratio"], "mdd": m0.loc[n0, "Maximum Drawdown"]})
        for step, c, lag, rf, key in [
                ("1. 일별 NAV 엔진, 월말 낙폭", zero, 0, 0, "mdd_m"), ("2. 일별 낙폭으로 측정", zero, 0, 0, "mdd_d"),
                ("3. 현금에 국채 수익 반영", cash, 0, 0, "mdd_d"), ("4. 다음 거래일 종가 체결", cash, 1, 0, "mdd_d"),
                ("5. Sharpe를 초과수익 기준으로 변경", cash, 1, 1, "mdd_d")]:
            r = en.run(tg[s], close, opn, c, k, lag)
            x = me.summary(r.nav.loc[IS:BE], cn.loc[IS:BE])
            rows.append({"strategy": s, "step": step, "cagr": x["cagr"], "vol": x["vol_m"],
                         "sharpe": x["sharpe"] if rf else x["sharpe_rf0"], "mdd": x[key]})
    save(pd.DataFrame(rows), "bridge", index=False)

    # 효과 분해
    rows = []
    nc = {s: en.run(tg[s], close, opn, cash, 0.0) for s in ORDER}
    z = {s: en.run(tg[s], close, opn, zero, k) for s in ORDER}
    for p in ("전체", "2008-2018", "2019-2026"):
        a, b = PER[p]
        q = lambda s: P.loc[(p, s)]
        steps = [("동일가중", q("EW"), None), ("평균 투자비중 축소", q("STEW"), q("EW")), ("투자비중 시점 조절", q("EMEW"), q("STEW")),
                 ("추세 기반 자산 선택", q("TEW"), q("EMEW")), ("합계: 추세+동일가중", q("TEW"), q("EW")),
                 ("변동성 가중 (추세 없음)", q("IV"), q("EW")), ("변동성 가중 (추세 위에)", q("TIV"), q("TEW")),
                 ("공분산 위험 일치", q("RMEW"), q("EMEW")), ("공분산 위험 균등", q("ERC"), q("IV"))]
        for n, x, y in steps:
            rows.append({"period": p, "effect": n, **{c: x[c] - (y[c] if y is not None else 0) for c in ["cagr", "vol_m", "sharpe", "mdd_d"]}})
        for n, alt in (("현금 수익 (추세+동일가중)", z), ("거래비용 (추세+동일가중)", nc)):
            x, y = P.loc[(p, "TEW")], me.summary(alt["TEW"].nav.loc[a:b], cn.loc[a:b])
            rows.append({"period": p, "effect": n, **{c: x[c] - y[c] for c in ["cagr", "vol_m", "sharpe", "mdd_d"]}})
    save(pd.DataFrame(rows), "effects", index=False)

    # 기여도
    rows, rec = [], []
    for p, (a, b) in PER.items():
        for s in ("EW", "STEW", "EMEW", "TEW", "TIV", "6040"):
            c = at.period_contribution(R[s], a, b)
            rr = at.realized_risk_contribution(R[s], a, b)
            for i in c.index:
                rows.append({"period": p, "strategy": s, "item": i, "return_contribution": c[i], "risk_share": rr[i]})
            tot = R[s].nav.loc[b] / R[s].nav.loc[a] - 1
            rec.append({"period": p, "strategy": s, "sum": c.sum(), "total_return": tot, "difference": c.sum() - tot, "risk_sum": rr.sum()})
    save(pd.DataFrame(rows), "contribution", index=False)
    save(pd.DataFrame(rec), "contribution_reconciliation", index=False)
    for s in ("TEW", "EW", "EMEW"):
        save(at.monthly_contribution(R[s]), f"monthly_contribution_{s}", index_label="month_end")
    yr = {}
    for y in range(2008, 2027):
        a = max(T0, pd.Timestamp(me.month_end_nav(cn).loc[:f"{y - 1}-12-31"].index[-1]) if y > 2008 else T0)
        b = min(BE, me.month_end_nav(cn).loc[f"{y}"].index[-1])
        yr[y] = {s: R[s].nav.loc[b] / R[s].nav.loc[a] - 1 for s in ORDER} | {"TEW_exposure": R["TEW"].weights.loc[a:b].sum(axis=1).iloc[1:].mean()}
    save(pd.DataFrame(yr).T, "calendar_year", index_label="year")

    # 위험
    rc = {s: pd.DataFrame({t: sg.risk_contribution(tg[s].loc[t, uni].values, cov[t]) for t in dec}, index=uni).T for s in ("EW", "TEW", "IV", "ERC")}
    ev = pd.DataFrame({s: {t: sg.ex_ante_vol(tg[s].loc[t, uni].values, cov[t]) for t in dec} for s in ORDER if s not in ("6040", "SPY", "CASH")})
    save(pd.concat({s: x.loc[base_dec].mean() for s, x in rc.items()}, axis=1), "ex_ante_risk_share", index_label="asset")
    save(rc["TEW"], "ex_ante_risk_share_TEW", index_label="decision")
    save(ev, "ex_ante_vol", index_label="decision")
    r = close[uni].pct_change()
    for p in ("2008-2018", "2019-2026"):
        a, b = PER[p]
        save(r.loc[a:b].iloc[1:].corr(), f"correlation_{p}", index_label="asset")
    off = ~np.eye(8, dtype=bool)
    save(pd.Series({t: (cov[t] / np.outer(d := np.sqrt(np.diag(cov[t])), d))[off].mean() for t in dec}, name="avg_corr").to_frame(), "average_correlation", index_label="decision")
    rv = {}
    for s in ("RT", "RMEW", "TEW", "EW"):  # 사전 추정과 다음 달 실현 변동성
        x = pd.DataFrame([(ev.loc[a, s], R[s].returns.loc[b1:b2].std() * 252**.5) for a, b1, b2 in
                          [(d, R[s].schedule.execution[i] + pd.Timedelta(days=1), R[s].schedule.execution[i + 1]) for i, d in enumerate(base_dec[:-1])]], columns=["f", "r"])
        rv[s] = {"mean_forecast": x.f.mean(), "mean_realized": x.r.mean(), "rmse": ((x.f - x.r) ** 2).mean() ** .5, "corr": x.corr().iloc[0, 1]}
    save(pd.DataFrame(rv).T, "vol_forecast", index_label="strategy")

    # 위기, 참여율, 사후 국면
    rows = [{"window": n, "start": a, "end": b, "strategy": s, **me.drawdown_episode(R[s].nav.loc[:BE], a, b),
             "avg_exposure": R[s].weights.loc[a:b].sum(axis=1).mean()} for n, (a, b) in cfg["stress_windows"].items() for s in ORDER if s != "CASH"]
    save(pd.DataFrame(rows), "stress", index=False)
    rows = []
    for p in ("전체", "2008-2018", "2019-2026"):
        m = M.loc[(M.index > PER[p][0]) & (M.index <= PER[p][1])]
        for s in ("STEW", "EMEW", "RMEW", "TEW", "TIV", "RT", "6040"):
            for bch in ("EW", "SPY"):
                rows.append({"period": p, "strategy": s, "benchmark": bch, **me.capture(m[s], m[bch])})
    save(pd.DataFrame(rows), "capture", index=False)
    mr = me.month_end_nav(close["SPY"]).pct_change().reindex(M.index), me.month_end_nav(close["IEF"]).pct_change().reindex(M.index)
    reg = np.where(mr[0] > 0, "주식 상승", "주식 하락") + pd.Series(np.where(mr[1] > 0, ", 채권 상승", ", 채권 하락"), M.index)
    g = M.loc[:BE].groupby(reg.loc[:BE])
    save(g[["EW", "STEW", "EMEW", "TEW", "TIV", "6040", "SPY"]].mean().assign(months=g.size(), TEW_exposure=R["TEW"].weights.sum(axis=1).reindex(M.index).shift(1).groupby(reg.loc[:BE]).mean()), "regime", index_label="regime")

    # 통계 검증
    B, rows = cfg["bootstrap"], []
    for p in ("전체", "2008-2018", "2019-2026"):
        m = M.loc[(M.index > PER[p][0]) & (M.index <= PER[p][1])]
        for a, b in PAIRS:
            x = st.paired_difference(m[a], m[b], m["CASH"], B["block_months"], B["draws"], B["seed"])
            h = st.sharpe_diff_hac(m[a], m[b], m["CASH"])
            for i, v in x.iterrows():
                rows.append({"period": p, "a": a, "b": b, "metric": i, "block": B["block_months"], **v, "hac_se": h[1] if i == "sharpe" else np.nan})
    save(pd.DataFrame(rows), "bootstrap", index=False)
    rows, m = [], M.loc[:BE]
    for bl in cfg["sensitivity"]["block_months"]:
        for a, b in (("TEW", "EMEW"), ("TEW", "RMEW"), ("TEW", "EW")):
            rows.append({"block": bl, "a": a, "b": b, **st.paired_difference(m[a], m[b], m["CASH"], bl, B["draws"], B["seed"]).loc["sharpe"]})
    save(pd.DataFrame(rows), "bootstrap_block", index=False)
    # 사전 설정에 없던 추가 확인: 12개월 현금 초과수익 신호
    xt = sg.build_targets(close, cfg, dec, cash=cash)[0]
    X = {s: en.run(xt[s], close, opn, cash, k) for s in ("TEW", "EMEW", "RMEW")}
    XM = pd.DataFrame({s: v.monthly_returns() for s, v in X.items()}).assign(CASH=M["CASH"])
    ex = {}
    for p in ("전체", "2008-2018", "2019-2026"):
        x = XM.loc[(XM.index > PER[p][0]) & (XM.index <= PER[p][1])]
        ex[p] = {b: st.paired_difference(x["TEW"], x[b], x["CASH"], B["block_months"], B["draws"], B["seed"]).loc["sharpe", ["diff", "lo", "hi", "p"]].to_dict() for b in ("EMEW", "RMEW")}
    dm = {w: [me.drawdown_episode(X[s].nav.loc[:BE], *cfg["stress_windows"][w])["mdd"] for s in ("TEW", "RMEW")] for w in ("금융위기", "코로나19", "금리 급등")}
    info["excess_signal"] = {"bootstrap": ex, "mdd_reduction": {w: 1 - a / b for w, (a, b) in dm.items()}, "avg_exposure": float(xt["TEW"].loc[base_dec].sum(axis=1).mean())}

    # 민감도
    rows = []

    def sens(kind, value, targets, c=cash, cost=k, lag=1, px="close", cl=close, op=opn, start=T0, names=("EW", "IV", "TEW", "TIV", "EMEW", "RMEW", "RT"), rf=None):
        nv = {s: en.run(targets[s], cl, op, c, cost, lag, px, start=start) for s in names}
        for p in ("전체", "2008-2018", "2019-2026"):
            a, b = max(PER[p][0], start), PER[p][1]
            for s, r_ in nv.items():
                x = me.summary(r_.nav.loc[a:b], (cn if rf is None else rf).loc[a:b])
                rows.append({"test": kind, "value": value, "period": p, "strategy": s, **{i: x[i] for i in ["cagr", "vol_m", "sharpe", "sharpe_rf0", "mdd_d"]}})

    S = cfg["sensitivity"]
    s9 = {q: sg.build_targets(close, cfg, dec, trend_months=q)[0] for q in S["trend_months"]}
    for q, t in s9.items():
        sens("추세 기간(개월)", q, t)
    sens("추세 기준", "현금 초과수익", sg.build_targets(close, cfg, dec, cash=cash)[0])
    for q in S["cost_rate"]:
        sens("편도 비용(bp)", round(q * 1e4), tg, cost=q)
    for q in S["target_vol"]:
        sens("목표 변동성", q, sg.build_targets(close, cfg, dec, target_vol=q)[0], names=("RT",))
    for q in S["cov_days"]:
        sens("공분산 기간(일)", q, sg.build_targets(close, cfg, dec, cov_days=q)[0], names=("TEW", "EMEW", "RMEW", "RT"))
    for lag, px in S["execution"]:
        sens("체결 시점", f"{lag}일 후 " + ("시가" if px == "open" else "종가"), tg, lag=lag, px=px)
    sens("현금 수익률", "0%", tg, c=zero)
    sens("현금 수익률", "3개월 국채", tg)
    info["rate_lag"] = {}
    for q in (1, 2):  # H.15 공개 시차를 감안해 현금 보유수익과 무위험수익률을 함께 늦춤
        cq = da.bill_returns(rates["DTB3"], close.index, cfg["bill_days"], extra_lag=q)
        lr = {s: en.run(tg[s], close, opn, cq, k) for s in ("TEW", "EMEW", "RMEW", "CASH")}
        sens("금리 적용 시점", f"{q}거래일 추가 지연", tg, c=cq, rf=lr["CASH"].nav)
        lm = pd.DataFrame({s: v.monthly_returns() for s, v in lr.items()})
        bt = {p: st.paired_difference(*(lm.loc[(lm.index > PER[p][0]) & (lm.index <= PER[p][1]), s] for s in ("TEW", "EMEW", "CASH")), B["block_months"], B["draws"], B["seed"]).loc["sharpe", ["diff", "lo", "hi"]].to_dict() for p in ("전체", "2008-2018", "2019-2026")}
        dd = {w: 1 - me.drawdown_episode(lr["TEW"].nav.loc[:BE], *cfg["stress_windows"][w])["mdd"] / me.drawdown_episode(lr["RMEW"].nav.loc[:BE], *cfg["stress_windows"][w])["mdd"] for w in ("금융위기", "코로나19", "금리 급등")}
        info["rate_lag"][str(q)] = {"bootstrap": bt, "mdd_reduction": dd, "cash_cagr": (lr["CASH"].nav.loc[BE]) ** (12 / 221) - 1,
                                    "max_abs_cagr_change": max(abs(me.summary(lr[s].nav.loc[a:b], lr["CASH"].nav.loc[a:b])["cagr"] - P.loc[(p, s), "cagr"]) for s in ("TEW", "EMEW", "RMEW") for p, (a, b) in PER.items())}
    info["matching"] = {  # 비중 일치는 리밸런싱 시점에만 성립, 위험 일치에는 100% 상한
        "max_daily_exposure_gap_EMEW": float((R["TEW"].weights.sum(axis=1) - R["EMEW"].weights.sum(axis=1)).loc[:BE].abs().max()),
        "mean_daily_exposure_gap_EMEW": float((R["TEW"].weights.sum(axis=1) - R["EMEW"].weights.sum(axis=1)).loc[:BE].abs().mean()),
        "decisions": len(base_dec),
        "RMEW_capped": int(sum(sg.ex_ante_vol(tg["TEW"].loc[t, uni].values, cov[t]) > sg.ex_ante_vol(tg["EW"].loc[t, uni].values, cov[t]) + 1e-12 for t in base_dec))}
    for x in uni:  # 자산 하나씩 제외
        sub = dict(cfg, universe=[u for u in uni if u != x])
        sens("자산 제외", x, sg.build_targets(close, sub, dec)[0], names=("TEW", "EMEW", "RMEW"))
    ac, ao, _ = da.build_panel(prices, list(ALT.values()) + ["AGG", "SPY"], cfg["max_price_gap_days"])
    ad = dec[dec >= "2008-07-31"]  # VEA 상장 2007-07-26, 12개월 신호가 처음 가능한 월말
    at_cfg = dict(cfg, universe=list(ALT.values()))
    sens("유니버스 교체(2008.08~)", "대체 8종", sg.build_targets(ac, at_cfg, ad)[0], c=da.bill_returns(rates["DTB3"], ac.index), cl=ac, op=ao, start=ad[0], names=("EW", "TEW", "EMEW", "RMEW"))
    sens("유니버스 교체(2008.08~)", "기존 8종", {s: v.loc[ad[0]:] for s, v in tg.items()}, start=ad[0], names=("EW", "TEW", "EMEW", "RMEW"))
    sen = pd.DataFrame(rows)
    save(sen, "sensitivity", index=False)

    # 표본 기간 새로 시작
    f = {s: en.run(tg[s].loc[IS:] if len(tg[s]) > 1 else tg[s].set_axis([IS]), close, opn, cash, k, start=IS) for s in ORDER}
    save(pd.DataFrame({s: {"이어 보유한 구간 CAGR": P.loc[("2019-2026", s), "cagr"], "새로 시작한 CAGR": me.summary(f[s].nav.loc[IS:BE], cn.loc[IS:BE])["cagr"]} for s in ORDER}).T, "fresh_start", index_label="strategy")

    # 채택 기준
    bs = pd.DataFrame(pd.read_csv(out / "bootstrap.csv", encoding="utf-8-sig")).set_index(["period", "a", "b", "metric"])
    c1 = bs.loc[("전체", "TEW", "EMEW", "sharpe")]
    sd = pd.read_csv(out / "stress.csv", encoding="utf-8-sig").set_index(["window", "strategy"])["mdd"]
    red = {w: 1 - sd[(w, "TEW")] / sd[(w, "RMEW")] for w in ("금융위기", "코로나19", "금리 급등")}
    ss = sen[sen.period == "전체"].set_index(["test", "value", "strategy"])["sharpe"]
    d3 = {n: float(ss[(t, v, "TEW")] - ss[(t, v, "EMEW")]) for n, t, v in (("비용 25bp", "편도 비용(bp)", 25), ("체결 5일 지연", "체결 시점", "5일 후 종가"))}
    ok = [bool(c1.lo > 0), sum(v >= .3 for v in red.values()) >= 2, all(np.sign(v) == np.sign(c1["diff"]) for v in d3.values())]
    verdict = "채택" if all(ok) else "조건부 채택" if ok[1] and ok[2] else "미채택"
    info["criteria"] = {"1": {"diff": c1["diff"], "lo": c1.lo, "hi": c1.hi, "pass": ok[0]}, "2": {**red, "pass": bool(ok[1])}, "3": {**d3, "pass": bool(ok[2])}, "verdict": verdict}

    # 리밸런싱 보고서
    aum = 10_000_000
    for d in (BE, LE):
        res = R["TEW"]
        e = res.schedule.set_index("decision").execution[d]
        pre = pd.concat([res.pre_trade.loc[e, uni], pd.Series({"현금": res.pre_cash[e]})])
        v = pre.sum()
        trd = res.trades.loc[e, uni]
        i = close.index.get_loc(d)
        me_c = me.month_end_nav(close.loc[:d, uni])
        t_w = tg["TEW"].loc[d, uni]
        rep = pd.DataFrame({
            "trend_12m": me_c.iloc[-1] / me_c.iloc[-13] - 1, "vol_63d": np.sqrt(np.diag(cov[d])),
            "weight_at_decision": res.weights.loc[d, uni], "weight_pre_trade": pre[uni] / v, "target_weight": t_w,
            "trade_usd": trd / v * aum, "cost_usd": trd.abs() / v * aum * k, "risk_share": sg.risk_contribution(t_w.values, cov[d])})
        rep.loc["현금"] = {"weight_at_decision": res.cash[d] / res.nav[d], "weight_pre_trade": pre["현금"] / v, "target_weight": 1 - t_w.sum(),
                         "trade_usd": -(trd.sum() + trd.abs().sum() * k) / v * aum, "cost_usd": 0.0, "risk_share": 0.0}
        save(rep, f"rebalance_{d.date()}", index_label="asset")
        info[f"rebalance_{d.date()}"] = {"execution": str(e.date()), "ex_ante_vol": ev.loc[d, "TEW"], "ex_ante_vol_EW": ev.loc[d, "EW"],
                                         "avg_corr": float((cov[d] / np.outer(np.sqrt(np.diag(cov[d])), np.sqrt(np.diag(cov[d]))))[off].mean()),
                                         "turnover": float(trd.abs().sum() / v), "aum_usd": aum, "last_price_used": str(close.index[i].date())}

    # 목표, 실제 비중과 신호 이력
    save(tg["TEW"][uni].assign(현금=1 - tg["TEW"].sum(axis=1)), "target_weights_TEW", index_label="decision")
    aw = R["TEW"].weights.reindex(dec)[uni]
    save(aw.assign(현금=1 - aw.sum(axis=1)), "actual_weights_TEW", index_label="month_end")
    save(tg["IV"][uni], "target_weights_IV", index_label="decision")
    save(pd.DataFrame({s: tg[s].sum(axis=1) for s in ("TEW", "TIV", "RMEW", "RT")}), "target_exposure", index_label="decision")
    tl = R["TEW"]
    led = tl.schedule.assign(pre_nav=(tl.pre_trade.sum(axis=1) + tl.pre_cash).values, buy=tl.trades.clip(lower=0).sum(axis=1).values,
                             sell=-tl.trades.clip(upper=0).sum(axis=1).values, cost=tl.cost.loc[tl.trades.index].values,
                             risky_after=tl.trades.add(tl.pre_trade).sum(axis=1).values)
    led["cash_before"] = tl.pre_cash.values
    led["cash_after"] = led.cash_before - led.buy + led.sell - led.cost
    led["nav_after"] = led.risky_after + led.cash_after
    save(led, "trade_ledger_TEW", index=False)
    mm = me.month_end_nav(close[uni])
    save((mm / mm.shift(12) - 1).reindex(dec), "trend_12m", index_label="decision")
    save(pd.DataFrame({t: np.sqrt(np.diag(cov[t])) for t in dec}, index=uni).T, "vol_63d", index_label="decision")

    # 자료 품질
    rows = []
    for t, d in prices.items():
        v = d["Adj Close"].dropna()
        rows.append({"ticker": t, "first": v.index[0].date(), "last": v.index[-1].date(), "rows": len(d), "valid": len(v), "missing": len(d) - len(v),
                     "splits": int((d["Stock Splits"] > 0).sum()), "dividends": int((d["Dividends"] > 0).sum()), "max_abs_return": v.pct_change().abs().max(),
                     "sha256": manifest["sha256"][f"prices/{t}.csv"]})
    save(pd.DataFrame(rows), "data_quality", index=False)
    bil = prices["BIL"]["Adj Close"].dropna()
    bn = lambda a, b: bil.loc[b] / bil.loc[a] - 1
    A = pd.Timestamp("2008-01-31")
    info.update({
        "avg_exposure_TEW": avg_exp, "avg_active_assets": avg_exp * 8, "min_active": int(tg["TEW"].loc[base_dec].gt(0).sum(axis=1).min()),
        "cash_check": {"DTB3_total": cn.loc[BE] / cn.loc[A] - 1, "BIL_total": bn(A, BE),
                       "DTB3_cagr": (cn.loc[BE] / cn.loc[A]) ** (12 / 221) - 1, "BIL_cagr": (1 + bn(A, BE)) ** (12 / 221) - 1},
        "missing_core": int(len(miss)), "last_price": str(close.index[-1].date()), "last_complete_month": str(LE.date()),
        "partial_december": {s: R[s].nav.iloc[-1] / R[s].nav.loc[LE] - 1 for s in ORDER},
        "tests_real": {"max_nav_identity_error": max(float((x.holdings.sum(axis=1) + x.cash - x.nav).abs().max()) for x in R.values()),
                       "max_flow_error": max(float((x.nav.diff() - x.pnl.sum(axis=1) - x.interest + x.cost).iloc[1:].abs().max()) for x in R.values()),
                       "max_contribution_error": max(abs(x["difference"]) for x in rec),
                       "min_cash": min(float(x.cash.min()) for x in R.values())},
        "manifest": {i: manifest[i] for i in ("downloaded_at_utc", "versions", "failed")},
        "rate_used": manifest["rate_used"],
        "raw_zip_sha256": hashlib.sha256(Path(raw_zip).read_bytes()).hexdigest()})
    (out / "summary.json").write_text(json.dumps(info, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    return info, R, close, opn, cash, tg, cov
