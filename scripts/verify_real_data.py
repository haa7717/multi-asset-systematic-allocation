"""실제 시장 자료로 수행하는 검증. 가상 자료 테스트(pytest)와 별도로 기록한다."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas import data as da, metrics as me, stats as st, strategies as sg  # noqa: E402
from mas.pipeline import main  # noqa: E402

RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data_private/multi_asset_raw_data.zip"
info, R, close, opn, cash, tg, cov = main(ROOT, RAW)
cfg = json.loads((ROOT / "config/phase1.json").read_text(encoding="utf-8"))
uni, OUT, rows = cfg["universe"], ROOT / "results/phase1", []
BE, IS = pd.Timestamp(cfg["base_end"]), pd.Timestamp(cfg["is_end"])


def rec(area, item, value, tol, note=""):
    rows.append({"영역": area, "항목": item, "최대 차이": float(value), "허용치": tol, "결과": "통과" if abs(value) <= tol else "실패", "설명": note})


# 1. 원자료
prices, rates, manifest = da.load_raw(RAW)
import hashlib, zipfile  # noqa: E401,E402
z = zipfile.ZipFile(RAW)
rec("자료", "가격 파일 18개 SHA-256", sum(hashlib.sha256(z.read(k)).hexdigest() != v for k, v in manifest["sha256"].items()), 0, "내려받을 때 기록한 값과 대조한 불일치 수")
rec("자료", "분석 구간 결측 가격 수", info["missing_core"], 0, "9개 ETF, 마지막 빈 행(2026-12-22)은 제외")
e = 0
for t in uni + ["AGG"]:
    d = prices[t].dropna(subset=["Adj Close"])
    e = max(e, float(((d["Close"] + d["Dividends"]) / d["Close"].shift() - d["Adj Close"] / d["Adj Close"].shift()).abs().max()))
rec("자료", "조정 종가 수익률과 (종가+배당) 수익률", e, 1e-3, "배당락일 조정 방식 차이. 분할은 원자료 종가에 이미 반영")
q, m = rates["DTB3"].dropna(), rates["TB3MS"]
rec("현금", "DTB3 월평균과 TB3MS (%p)", (q.groupby(q.index.to_period("M")).mean() - m.set_axis(m.index.to_period("M"))).abs().max(), .0051, "TB3MS는 소수 둘째 자리 반올림")
rec("현금", "DTB3 환산 수익률과 BIL (연 %p)", (info["cash_check"]["DTB3_cagr"] - info["cash_check"]["BIL_cagr"]) * 100, .25, "BIL은 보수와 만기 차이만큼 낮음")

# 2. 독립 엔진: 주식 수와 현금 잔고로 다시 계산
for s in ("EW", "TEW", "EMEW", "RMEW", "6040", "SPY"):
    dates = close.index[close.index >= tg[s].index[0]]
    ex = {close.index[close.index.get_loc(t) + 1]: t for t in tg[s].index}
    sh, bal, nav, prev = pd.Series(0.0, close.columns), 1.0, {}, None
    for d in dates:
        if prev is not None:
            bal *= 1 + cash[d]
        px = close.loc[d]
        if d in ex:
            w, v0 = tg[s].loc[ex[d]], (sh * px).sum() + bal
            lo, hi = v0 * .99, v0
            for _ in range(60):  # 이분법으로 비용 차감 후 NAV를 찾음
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if mid + cfg["cost_rate"] * (w * mid - sh * px).abs().sum() < v0 else (lo, mid)
            new = w * mid / px
            fee = cfg["cost_rate"] * ((new - sh).abs() * px).sum()
            bal += ((sh - new) * px).sum() - fee
            sh = new
        nav[d], prev = (sh * px).sum() + bal, d
    rec("엔진", f"주식 수 기반 독립 계산과 일별 NAV: {sg.NAMES[s]}", (pd.Series(nav) / R[s].nav - 1).abs().max(), 1e-10)

# 3. 정보 시점: 의사결정일 이후 자료를 잘라도 목표비중이 같은지
dec, worst = tg["TEW"].index, 0
for t in dec[::12].append(dec[-2:-1]):
    cut = close.loc[:t + pd.offsets.MonthEnd(0) + pd.Timedelta(days=5)]
    d2 = da.month_end_dates(cut.index)
    d2 = d2[d2 >= cfg["first_decision"]]
    x, _ = sg.build_targets(cut, cfg, d2)
    for s in ("TEW", "TIV", "IV", "EMEW", "RMEW", "RT", "ERC"):
        worst = max(worst, float((x[s].loc[t] - tg[s].loc[t]).abs().max()))
rec("정보 시점", "미래 자료를 제거한 목표비중", worst, 1e-12, "12개월 간격 의사결정일 20개, 7개 전략")
rec("정보 시점", "체결일이 신호일 다음 거래일이 아닌 건수", sum(close.index.get_loc(a.execution) - close.index.get_loc(a.decision) != 1 for a in R["TEW"].schedule.itertuples()), 0)

# 4. 대사
t = info["tests_real"]
rec("대사", "보유자산 + 현금 = NAV", t["max_nav_identity_error"], 1e-12)
rec("대사", "NAV 변화 = 손익 + 이자 - 비용", t["max_flow_error"], 1e-12)
rec("대사", "기여도 합계 = 누적수익률", t["max_contribution_error"], 1e-12)
rec("대사", "목표비중 + 현금 = 100%", max((tg[s].sum(axis=1) - 1).clip(lower=0).max() for s in tg), 1e-12, "초과분 기준")
for s in ("TEW", "IV", "ERC"):
    rec("대사", f"사전 위험 기여도 합계: {sg.NAMES[s]}", max(abs(sg.risk_contribution(tg[s].loc[d, uni].values, cov[d]).sum() - 1) for d in dec), 1e-10)

# 5. 외부 라이브러리
P = pd.read_csv(OUT / "performance.csv", encoding="utf-8-sig").set_index(["period", "strategy"])
try:
    import quantstats as qs
    for s in ("TEW", "EW", "6040"):
        n, c = R[s].nav.loc[IS:BE], R["CASH"].nav.loc[IS:BE]
        mr, mc = me.month_end_nav(n).pct_change().dropna(), me.month_end_nav(c).pct_change().dropna()
        rec("QuantStats", f"월별 초과수익 Sharpe: {sg.NAMES[s]}", qs.stats.sharpe(mr - mc, rf=0, periods=12) - P.loc[("2019-2026", s), "sharpe"], 1e-10, "현금 차감 후 rf=0, periods=12")
        rec("QuantStats", f"월수익률 변동성: {sg.NAMES[s]}", qs.stats.volatility(mr, periods=12) - P.loc[("2019-2026", s), "vol_m"], 1e-10)
        rec("QuantStats", f"일별 최대낙폭: {sg.NAMES[s]}", qs.stats.max_drawdown(n.pct_change().dropna()) - P.loc[("2019-2026", s), "mdd_d"], 1e-10, "수익률 입력")
    rows[-1]["설명"] += f", quantstats {qs.__version__}"
except ImportError:
    print("quantstats 미설치, 대조 생략")
try:
    import riskfolio as rp
    w = 0
    for d in dec[::24]:
        r = close.loc[:d, uni].pct_change().tail(63)
        p = rp.Portfolio(returns=r)
        p.assets_stats(method_mu="hist", method_cov="hist")
        x = p.rp_optimization(model="Classic", rm="MV", rf=0, b=None, hist=True)
        w = max(w, float(np.abs(x["weights"].values - tg["ERC"].loc[d, uni].values).max()))
    rec("Riskfolio-Lib", "위험 균등배분 비중", w, 1e-3, f"의사결정일 10개, riskfolio-lib {rp.__version__}")
except ImportError:
    print("riskfolio 미설치, 대조 생략")

# 6. 재현성
M = pd.DataFrame({s: R[s].monthly_returns() for s in R}).loc[:BE]
B = cfg["bootstrap"]
b = pd.read_csv(OUT / "bootstrap.csv", encoding="utf-8-sig")
b = b[(b.period == "전체") & (b.a == "TEW") & (b.b == "EMEW")].set_index("metric")
x = st.paired_difference(M.TEW, M.EMEW, M.CASH, B["block_months"], B["draws"], B["seed"])
rec("통계", "부트스트랩 재실행", (x[["diff", "lo", "hi"]] - b[["diff", "lo", "hi"]]).abs().max().max(), 1e-12, "같은 난수 시드")
p0 = pd.read_csv(OUT / "phase0_reproduction.csv", encoding="utf-8-sig")
rec("Phase 0", "2019년 이후 지표 재현", p0[p0["구분"] == "차이"].iloc[:, 2:].abs().max().max(), 1e-5, "2026년 8월 자료와 12월 자료의 조정 종가 차이 포함")

v = pd.DataFrame(rows)
v.to_csv(OUT / "verification_real_data.csv", index=False, encoding="utf-8-sig")
print(v.to_string())
sys.exit(int((v["결과"] == "실패").any()))
