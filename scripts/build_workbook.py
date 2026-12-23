"""results/phase1의 표로 검토용 엑셀을 만든다. 합계와 주요 지표는 수식으로 다시 계산해 Python 값과 대조한다."""
import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results/phase1"
sys.path.insert(0, str(ROOT / "src"))
from mas.strategies import NAMES  # noqa: E402

rd = lambda n, **k: pd.read_csv(RES / f"{n}.csv", encoding="utf-8-sig", **k)
S = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
CFG = json.loads((ROOT / "config/phase1.json").read_text(encoding="utf-8"))
UNI = CFG["universe"]
ORDER = ["EW", "IV", "TEW", "TIV", "STEW", "EMEW", "RMEW", "RT", "ERC", "6040", "SPY", "CASH"]
F = "Arial"
INK, GREEN, PALE, RULE = "2B302D", "3D6B53", "E9EEEA", "C9CFCA"
hair, med = Side(style="hair", color=RULE), Side(style="thin", color=INK)
PCT, PCT2, NUM2, NUM3, NUM4, USD, DATE, SCI = "0.0%", "0.00%", "0.00", "0.000", "0.0000", "#,##0;-#,##0;0", "yyyy-mm-dd", "0.0E+00"
wb = Workbook()
wb.remove(wb.active)


def sheet(name, title, note, widths=None, freeze=None):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws["A1"] = title
    ws["A1"].font = Font(name=F, size=13, bold=True, color=GREEN)
    ws["A2"] = note
    ws["A2"].font = Font(name=F, size=9, color="5C665F")
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[L(i)].width = w
    if freeze:
        ws.freeze_panes = freeze
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def cell(ws, r, c, v, fmt=None, bold=False, inp=False, link=False, fill=None, left=False, wrap=False):
    x = ws.cell(r, c)
    if isinstance(v, float) and v != v:
        v = None
    x.value = v.item() if hasattr(v, "item") else v
    isf = isinstance(v, str) and v.startswith("=")
    x.font = Font(name=F, size=9, bold=bold, color="0000FF" if inp else "008000" if link or (isf and "!" in v) else "000000")
    if fmt:
        x.number_format = fmt
    x.border = Border(bottom=hair)
    x.alignment = Alignment(horizontal="left" if left or (isinstance(v, str) and not isf) else "right", vertical="top" if wrap else "center", wrap_text=wrap, indent=1 if isinstance(v, str) and not isf and c > 1 else 0)
    if fill:
        x.fill = PatternFill("solid", fgColor=fill)
    return x


def head(ws, r, names, c0=1):
    for i, n in enumerate(names):
        x = ws.cell(r, c0 + i, n)
        x.font = Font(name=F, size=9, bold=True, color="FFFFFF")
        x.fill = PatternFill("solid", fgColor=INK)
        x.alignment = Alignment(horizontal="left" if i == 0 else "center", vertical="center", wrap_text=True)
    ws.row_dimensions[r].height = 28


def sub(ws, r, t):
    ws.cell(r, 1, t).font = Font(name=F, size=10, bold=True, color=INK)


def grid(ws, r, df, fmts, names=None, inp=True):
    """DataFrame을 r행부터 쓴다. 다음 빈 행 번호를 돌려준다."""
    head(ws, r, names or list(df.columns))
    for i, row in enumerate(df.itertuples(index=False), r + 1):
        for j, v in enumerate(row, 1):
            f = fmts[j - 1] if isinstance(fmts, list) else fmts
            num = isinstance(v, (int, float)) or hasattr(v, "item")
            cell(ws, i, j, v, f if num or f == DATE else None, inp=inp and num)
    return r + len(df) + 2


# 1. Summary
sm = sheet("Summary", "멀티에셋 추세 전략 검증 워크북", "개인 연구용 가상 포트폴리오. 실제 운용 실적이나 투자 권유가 아님. 작성일 2026-12-24, 임민하", [30, 14, 14, 14, 14, 14, 14, 14])
# 2. Assumptions
A = sheet("Assumptions", "가정과 정의", "파란 글자는 Python 결과 또는 입력값, 검은 글자는 이 파일의 수식, 초록 글자는 다른 시트 연결", [30, 20, 82])
head(A, 4, ["항목", "값", "설명과 근거"])
asm = [("분석 시작 기준일", "2008-01-31", "첫 신호일. Phase 0와 같음. NAV 1에서 시작하고 첫 체결까지 현금 보유"), ("기본 분석 종료일", "2026-06-30", "Phase 0와 같은 종료일"), ("최신 확장 종료일", S["last_complete_month"], "마지막으로 끝난 달. 2026년 12월은 미완료로 월별 성과에서 제외"),
       ("마지막 가격일", S["last_price"], "2026-12-22 행은 수집 당시 종가가 비어 있어 제외"), ("추세 기간, 개월", CFG["trend_months"], "월말 조정 종가의 12개월 총수익률이 0보다 크면 보유"), ("변동성, 공분산 기간, 거래일", CFG["cov_days"], "표본공분산에 252를 곱해 연환산. 의사결정일까지의 자료만 사용"),
       ("목표 변동성", CFG["target_vol"], "결과를 계산하기 전에 정함. 추정값이므로 실현 변동성과 다름"), ("위험자산 비중 상한", CFG["max_exposure"], "레버리지 미사용"), ("편도 거래비용", CFG["cost_rate"], "위험자산 매수와 매도 금액에 각각 부과. 현금에는 부과하지 않음"), ("체결", "다음 거래일 종가", "월말 종가로 신호 계산. Phase 0는 같은 월말 종가 체결 가정"),
       ("연환산, 월", 12, "변동성은 월수익률 표준편차 x 12의 제곱근, CAGR은 12/개월수 제곱"), ("현금수익률", "FRED DTB3", "가격 = 1 - 할인율 x 91/360, 기간수익률 = (1/가격)^(달력일수/91) - 1. 직전 거래일까지 관측된 금리 사용. H.15는 관측 다음 영업일에 공개되므로 1, 2거래일 추가 지연을 Sensitivity에서 확인"), ("무위험수익률", "현금수익률과 같음", "Sharpe = 월 초과수익률 평균 / 표준편차 x 12의 제곱근"),
       ("최대낙폭", "일별 NAV", "최초 투자금(시작 기준일 NAV)을 고점에 포함"), ("가격", "Yahoo Finance", f"조정 종가, 수집 {S['manifest']['downloaded_at_utc']}. 원자료는 이용약관에 따라 포함하지 않음"), ("고정비중 동일가중", S["avg_exposure_TEW"], "추세 전략의 전체 표본 평균 위험자산 비중을 쓴 사후 진단. 당시에는 실행할 수 없음"),
       ("투자비중 일치 동일가중", "목표비중 기준", f"리밸런싱 시점의 위험자산 목표 합계를 추세 전략과 맞춤. 이후 가격 변동으로 생기는 일별 비중 차이는 평균 {S['matching']['mean_daily_exposure_gap_EMEW']:.2%}p, 최대 {S['matching']['max_daily_exposure_gap_EMEW']:.1%}p"), ("위험 일치 동일가중", "상한 100%", f"사전 추정 변동성을 추세 전략과 맞추되 레버리지를 쓰지 않음. {S['matching']['decisions']}개월 중 {S['matching']['RMEW_capped']}개월은 상한 때문에 사전 위험이 추세 전략보다 낮음"),
       ("역변동성과 위험 균등배분", "정의가 다름", "역변동성은 상관관계를 쓰지 않음. 위험 균등배분은 공분산으로 자산별 위험 기여도를 같게 맞춤. 자산별 평균 상관계수가 같으면 두 방식의 비중이 일치함"), ("회전율", "매수 + 매도", "체결 직전 NAV 대비 매매금액 합계의 연평균. 최초 매수 제외")]
for i, (a, b, c) in enumerate(asm, 5):
    cell(A, i, 1, a, bold=True)
    cell(A, i, 2, b, PCT2 if isinstance(b, float) and b < 1 else None, inp=not isinstance(b, str), left=True)
    cell(A, i, 3, c, wrap=True)
arow = {a: i for i, (a, _, _) in enumerate(asm, 5)}

# 3. Monthly_Returns
M = rd("monthly_returns", parse_dates=["month_end"])
mr = sheet("Monthly_Returns", "월별 수익률", "비용 차감 후 월수익률. 오른쪽 월말 NAV는 수식으로 누적. 2026-07 이후는 최신 확장 구간", [12] + [11] * 12 + [3] + [11] * 12, "B6")
head(mr, 5, ["월말"] + [NAMES[s] for s in ORDER])
head(mr, 5, [NAMES[s] + " NAV" for s in ORDER], 15)
for j in range(12):
    cell(mr, 4, 15 + j, 1.0, NUM4)
cell(mr, 4, 13, "시작 NAV", left=True)
R0 = 6
for i, row in enumerate(M.itertuples(index=False), R0):
    cell(mr, i, 1, row[0].to_pydatetime(), DATE)
    for j in range(12):
        cell(mr, i, 2 + j, float(row[1 + j]), PCT2, inp=True)
        prev = f"{L(15 + j)}{i - 1 if i > R0 else 4}"
        cell(mr, i, 15 + j, f"={prev}*(1+{L(2 + j)}{i})", NUM4)
find = lambda d: R0 + int((M.month_end <= d).sum()) - 1
rIS, rBE, rLE = find("2018-12-31"), find("2026-06-30"), find("2026-11-30")
RNG = {"전체": (R0, rBE), "2008-2018": (R0, rIS), "2019-2026": (rIS + 1, rBE), "최신 확장": (R0, rLE)}

# 4. Performance
P = rd("performance")
pf = sheet("Performance", "성과지표", "파란 글자는 Python 결과. 오른쪽 초록 글자는 Monthly_Returns에서 수식으로 다시 계산한 값이며 차이 열로 대조",
           [12, 24, 8, 10, 10, 10, 11, 11, 10, 10, 10, 10, 3, 11, 11, 11, 11, 11, 11], "C5")
head(pf, 4, ["기간", "포트폴리오", "개월", "누적수익률", "연 수익률", "변동성", "Sharpe", "최대낙폭, 일별", "최대낙폭, 월말", "Calmar", "평균 위험자산", "연 회전율"])
head(pf, 4, ["연 수익률, 수식", "변동성, 수식", "Sharpe, 수식", "연 수익률 차이", "변동성 차이", "Sharpe 차이"], 14)
prow = {}
for i, x in enumerate(P.itertuples(index=False), 5):
    prow[(x.period, x.strategy)] = i
    b = x.strategy == "TEW"
    cell(pf, i, 1, x.period); cell(pf, i, 2, NAMES[x.strategy], bold=b)
    cash = x.strategy == "CASH"
    for j, (v, f) in enumerate([(x.months, "0"), (x.total_return, PCT), (x.cagr, PCT2), (x.vol_m, PCT2), (x.sharpe, NUM3), (None if cash else x.mdd_d, PCT2), (None if cash else x.mdd_m, PCT2), (None if cash else x.calmar, NUM2), (x.avg_exposure, PCT), (x.turnover, PCT)], 3):
        cell(pf, i, j, v, f, inp=True, bold=b)
    a, z = RNG[x.period]
    c = L(2 + ORDER.index(x.strategy)); n = L(15 + ORDER.index(x.strategy)); q = f"Monthly_Returns!{c}{a}:{c}{z}"
    base = f"Monthly_Returns!{n}{a - 1}" if a > R0 else "1"
    cell(pf, i, 14, f"=(Monthly_Returns!{n}{z}/{base})^(Assumptions!$B${arow['연환산, 월']}/C{i})-1", PCT2)
    cell(pf, i, 15, f"=STDEV({q})*SQRT(Assumptions!$B${arow['연환산, 월']})", PCT2)
    if not cash:
        k = f"Monthly_Returns!$M${a}:$M${z}"
        d = f"SUMPRODUCT({q}-{k})/C{i}"
        cell(pf, i, 16, f"={d}/SQRT(SUMPRODUCT(({q}-{k}-{d})^2)/(C{i}-1))*SQRT(Assumptions!$B${arow['연환산, 월']})", NUM3)
        cell(pf, i, 19, f"=P{i}-G{i}", SCI)
    cell(pf, i, 17, f"=N{i}-E{i}", SCI); cell(pf, i, 18, f"=O{i}-F{i}", SCI)
pend = 4 + len(P)

# 5. NAV_Daily
N = rd("daily_nav", parse_dates=["date"])
nd = sheet("NAV_Daily", "일별 NAV와 낙폭", "2008-01-31 = 1. 낙폭은 수식(고점은 시작 NAV 포함). SPY 단순 보유는 원가격과 같은 정보라 제외. 최대낙폭을 이 시트에서 직접 확인할 수 있음", [12] + [11] * 11 + [3, 3] + [11] * 8, "B7")
DO = [s for s in ORDER if s != "SPY"]
ks = ["TEW", "EMEW", "EW", "6040"]
head(nd, 6, ["날짜"] + [NAMES[s] for s in DO]); head(nd, 6, [x for s in ks for x in (NAMES[s] + " 고점", NAMES[s] + " 낙폭")], 15)
plain = Font(name=F, size=9, color="0000FF"); blk = Font(name=F, size=9)
nz = 6 + len(N)
for i, row in enumerate(N.itertuples(index=False), 7):
    x = nd.cell(i, 1, row[0].to_pydatetime()); x.number_format = DATE; x.font = blk
    for j in range(11):
        x = nd.cell(i, 2 + j, float(row[1 + j])); x.number_format = NUM4; x.font = plain
    for q, s in enumerate(ks):
        c = L(2 + DO.index(s)); p = L(15 + 2 * q)
        x = nd.cell(i, 15 + 2 * q, f"={c}{i}" if i == 7 else f"=MAX({p}{i - 1},{c}{i})"); x.number_format = NUM4; x.font = blk
        x = nd.cell(i, 16 + 2 * q, f"={c}{i}/{p}{i}-1"); x.number_format = PCT2; x.font = blk
cell(nd, 4, 15, "최대낙폭", bold=True)
for q in range(4):
    c = L(16 + 2 * q); cell(nd, 4, 16 + 2 * q, f"=MIN({c}7:{c}{nz})", PCT2, bold=True)

# 6. Weights
W, X = rd("target_weights_TEW", parse_dates=["decision"]), rd("actual_weights_TEW", parse_dates=["month_end"])
ws = sheet("Weights", "추세+동일가중의 목표비중과 모델 보유비중", "왼쪽은 월말 신호로 정한 목표비중(다음 거래일 체결), 오른쪽은 같은 월말 종가의 리밸런싱 전 모델 보유비중. 실제 투자 내역이 아님", [12] + [9] * 10 + [3] + [9] * 10, "B6")
co = UNI + ["현금"]
head(ws, 5, ["신호일"] + co + ["합계"]); head(ws, 5, ["모델 " + c for c in co] + ["합계"], 13)
for i in range(len(W)):
    r = 6 + i
    cell(ws, r, 1, W.decision[i].to_pydatetime(), DATE)
    for j, c in enumerate(co):
        cell(ws, r, 2 + j, float(W[c][i]), PCT, inp=True); cell(ws, r, 13 + j, float(X[c][i]), PCT, inp=True)
    cell(ws, r, 11, f"=SUM(B{r}:J{r})", PCT); cell(ws, r, 22, f"=SUM(M{r}:U{r})", PCT)
wz = 5 + len(W)

# 7. Trades
T = rd("trade_ledger_TEW", parse_dates=["decision", "execution"])
tr = sheet("Trades", "추세+동일가중의 모의 체결과 비용 대사", "시작 NAV 1 기준. 비용, 체결 후 현금과 NAV를 수식으로 다시 계산해 Python NAV와 대조", [12, 12, 12, 11, 11, 11, 12, 11, 11, 12, 11, 11], "C5")
head(tr, 4, ["신호일", "체결일", "체결 전 NAV", "체결 전 현금", "매수", "매도", "비용, Python", "비용, 수식", "체결 후 현금, 수식", "체결 후 NAV, 수식", "NAV 차이", "회전율"])
for i, x in enumerate(T.itertuples(index=False), 5):
    cell(tr, i, 1, x.decision.to_pydatetime(), DATE); cell(tr, i, 2, x.execution.to_pydatetime(), DATE)
    for j, v in enumerate([x.pre_nav, x.cash_before, x.buy, x.sell], 3):
        cell(tr, i, j, float(v), "0.000000", inp=True)
    cell(tr, i, 7, float(x.cost), "0.0000000", inp=True)
    cell(tr, i, 8, f"=(E{i}+F{i})*Assumptions!$B${arow['편도 거래비용']}", "0.0000000")
    cell(tr, i, 9, f"=D{i}-E{i}+F{i}-H{i}", "0.000000"); cell(tr, i, 10, f"=C{i}-H{i}", "0.000000")
    cell(tr, i, 11, f"=J{i}-{float(x.nav_after)!r}", SCI); cell(tr, i, 12, f"=(E{i}+F{i})/C{i}", PCT)
tz = 4 + len(T)

# 8. Contribution
C = rd("contribution")
ct = sheet("Contribution", "누적 성과 기여도와 상대 기여도", "구간 손익 / 시작 NAV. 합계는 수식이며 Performance의 누적수익률과 대조. 월별 기여도의 단순 합과는 다름", [16] + [13] * 9, "B5")
items = [x for x in UNI + ["AGG", "현금 이자", "거래비용"]]
cs = ["TEW", "EMEW", "STEW", "EW", "TIV", "6040"]
r, crow = 4, {}
CI = C.set_index(["period", "strategy", "item"])
for p in ("전체", "2008-2018", "2019-2026", "최신 확장"):
    sub(ct, r, p); r += 1
    head(ct, r, ["항목"] + [NAMES[s] for s in cs] + ["추세 - 투자비중 일치", "추세 - 동일가중"]); r += 1
    a = r
    for it in items:
        cell(ct, r, 1, it)
        for j, s in enumerate(cs, 2):
            cell(ct, r, j, float(CI.loc[(p, s, it), "return_contribution"]), PCT2, inp=True)
        cell(ct, r, 8, f"=B{r}-C{r}", PCT2); cell(ct, r, 9, f"=B{r}-E{r}", PCT2); r += 1
    cell(ct, r, 1, "합계", bold=True, fill=PALE)
    for j in range(2, 10):
        cell(ct, r, j, f"=SUM({L(j)}{a}:{L(j)}{r - 1})", PCT2, bold=True, fill=PALE)
    cell(ct, r + 1, 1, "누적수익률"); cell(ct, r + 2, 1, "차이")
    for j, s in enumerate(cs, 2):
        cell(ct, r + 1, j, f"=Performance!D{prow[(p, s)]}", PCT2); cell(ct, r + 2, j, f"={L(j)}{r}-{L(j)}{r + 1}", SCI)
    crow[p] = r + 2
    r += 5

# 9. Monthly_Contribution
mc = rd("monthly_contribution_TEW", parse_dates=["month_end"])
mw = sheet("Monthly_Contribution", "추세+동일가중의 월별 기여도", "해당 월 손익 / 직전 월말 NAV. 가로 합계가 그 달의 수익률과 같음. 2026-12는 21일까지의 미완료 월이라 제외", [12] + [10] * 14, "B5")
mc = mc[mc.month_end <= S["last_complete_month"]].reset_index(drop=True)
head(mw, 4, ["월말"] + items + ["합계", "월수익률", "차이"])
for i in range(len(mc)):
    r = 5 + i
    cell(mw, r, 1, mc.month_end[i].to_pydatetime(), DATE)
    for j, it in enumerate(items, 2):
        cell(mw, r, j, float(mc[it][i]), PCT2, inp=True)
    e = 1 + len(items)
    cell(mw, r, e + 1, f"=SUM(B{r}:{L(e)}{r})", PCT2); cell(mw, r, e + 2, f"=Monthly_Returns!{L(2 + ORDER.index('TEW'))}{R0 + i}", PCT2); cell(mw, r, e + 3, f"={L(e + 1)}{r}-{L(e + 2)}{r}", SCI)
mz = 4 + len(mc)

# 10. Risk
rk = sheet("Risk", "위험 기여도, 상관관계, 변동성 추정", "사전 위험 기여도는 매월 63일 공분산으로 계산한 비율의 평균(2008-01~2026-05 신호일), 실현 위험 기여도는 월별 기여도의 공분산 비율", [26] + [12] * 9)
r = 4
sub(rk, r, "평균 사전 위험 기여도")
ea = rd("ex_ante_risk_share"); nxt = grid(rk, r + 1, ea, [None] + [PCT] * 4, ["자산"] + [NAMES[c] for c in ea.columns[1:]])
cell(rk, nxt - 1, 1, "합계", bold=True)
for j in range(2, 6):
    cell(rk, nxt - 1, j, f"=SUM({L(j)}{r + 2}:{L(j)}{nxt - 2})", PCT, bold=True)
risk_sum = nxt - 1
r = nxt + 1; sub(rk, r, "실현 위험 기여도, 2008-02~2026-06")
rr = C[(C.period == "전체") & C.strategy.isin(cs)].pivot_table(index="item", columns="strategy", values="risk_share", sort=False)[cs].reset_index()
r = grid(rk, r + 1, rr, [None] + [PCT] * 6, ["자산"] + [NAMES[s] for s in cs])
for p in ("2008-2018", "2019-2026"):
    sub(rk, r, f"일별 수익률 상관계수, {p}"); r = grid(rk, r + 1, rd(f"correlation_{p}"), [None] + [NUM2] * 8, ["자산"] + UNI)
sub(rk, r, "사전 추정 변동성과 다음 보유기간의 실현 변동성"); v = rd("vol_forecast"); v["strategy"] = v.strategy.map(NAMES)
r = grid(rk, r + 1, v, [None, PCT, PCT, PCT, NUM2], ["포트폴리오", "추정 평균", "실현 평균", "RMSE", "상관계수"])
sub(rk, r, "월별 사전 추정 변동성과 평균 상관계수")
ev = rd("ex_ante_vol", parse_dates=["decision"]).merge(rd("average_correlation", parse_dates=["decision"]), on="decision")
head(rk, r + 1, ["신호일"] + [NAMES.get(c, "평균 상관계수") for c in ev.columns[1:]])
for i, row in enumerate(ev.itertuples(index=False), r + 2):
    cell(rk, i, 1, row[0].to_pydatetime(), DATE)
    for j, x in enumerate(row[1:], 2):
        cell(rk, i, j, float(x), PCT if j < len(row) else NUM2, inp=True)

# 11. Exposure
ex = sheet("Exposure", "월별 목표 위험자산 비중", "신호일 기준. 추세 신호 이력은 오른쪽 12개월 수익률", [12] + [12] * 4 + [3] + [10] * 8, "B5")
E_, Tm = rd("target_exposure", parse_dates=["decision"]), rd("trend_12m", parse_dates=["decision"])
head(ex, 4, ["신호일"] + [NAMES[s] for s in E_.columns[1:]]); head(ex, 4, [f"{u} 12개월" for u in UNI], 7)
for i in range(len(E_)):
    cell(ex, 5 + i, 1, E_.decision[i].to_pydatetime(), DATE)
    for j, c in enumerate(E_.columns[1:], 2):
        cell(ex, 5 + i, j, float(E_[c][i]), PCT, inp=True)
    for j, u in enumerate(UNI, 7):
        cell(ex, 5 + i, j, float(Tm[u][i]), PCT, inp=True)

# 12. Stress_Regime
sr = sheet("Stress_Regime", "위기 구간, 시장 국면, 연도별 성과", "구간과 국면은 사후 설명용 분류이며 투자신호에 쓰지 않음", [24, 14, 14, 24] + [12] * 9)
st = rd("stress"); st["strategy"] = st.strategy.map(NAMES)
r = 4; sub(sr, r, "주요 위기 구간")
r = grid(sr, r + 1, st[["window", "start", "end", "strategy", "return", "mdd", "avg_exposure", "peak", "trough", "recovery", "days_to_recover"]], [None] * 4 + [PCT, PCT, PCT, None, None, None, "0"], ["구간", "시작", "종료", "포트폴리오", "수익률", "최대낙폭", "평균 위험자산", "고점", "저점", "회복일", "회복 일수"])
sub(sr, r, "주식과 채권의 월 방향별 평균 월수익률 (SPY, IEF)"); g = rd("regime")
r = grid(sr, r + 1, g, [None] + [PCT2] * 7 + ["0", PCT], ["국면"] + [NAMES[c] for c in g.columns[1:8]] + ["개월", "추세 월초 위험자산"])
sub(sr, r, "상승월 참여율과 하락월 부담률"); g = rd("capture"); g["strategy"] = g.strategy.map(NAMES); g["benchmark"] = g.benchmark.map(NAMES)
r = grid(sr, r + 1, g, [None, None, None, PCT, PCT], ["기간", "포트폴리오", "기준", "상승월", "하락월"])
sub(sr, r, "연도별 수익률 (2008년은 2월부터, 2026년은 6월까지)"); g = rd("calendar_year"); g["year"] = g.year.astype(str)
yr0 = r + 2
r = grid(sr, r + 1, g, [None] + [PCT] * 13, ["연도"] + [NAMES[c] for c in ORDER] + ["추세 평균 위험자산"])

# 13. Effects
ef = sheet("Effects", "효과 분해와 Phase 0 연결", "각 행은 두 포트폴리오의 지표 차이. 처음 세 효과의 합이 합계와 같음", [14, 34] + [13] * 4)
r = 4; sub(ef, r, "효과별 차이"); e0 = r + 2; g = rd("effects")
r = grid(ef, r + 1, g, [None, None, PCT2, PCT2, NUM3, PCT2], ["기간", "효과", "연 수익률", "변동성", "Sharpe", "최대낙폭"])
sub(ef, r, "Phase 0에서 Phase 1까지, 2019-01~2026-06"); g = rd("bridge"); g["strategy"] = g.strategy.map(NAMES)
r = grid(ef, r + 1, g, [None, None, PCT2, PCT2, NUM3, PCT2], ["포트폴리오", "누적 변경", "연 수익률", "변동성", "Sharpe", "최대낙폭"])
sub(ef, r, "기존 결과의 회전율 기간 확인"); g = rd("phase0_turnover_check")
r = grid(ef, r + 1, g, [None, PCT, PCT], ["전략", "전체 기간 (기존 표기값)", "2019년 이후"])

# 14. Sensitivity
se = sheet("Sensitivity", "민감도", "한 번에 한 가정만 변경. 결과가 가장 좋은 조합을 고르는 용도가 아님. 추세 기준의 현금 초과수익은 사전 설정에 없던 추가 확인", [24, 16, 12, 24, 12, 12, 12, 12, 12], "A5")
g = rd("sensitivity"); g["strategy"] = g.strategy.map(NAMES); g["value"] = g.value.astype(str)
grid(se, 4, g, [None] * 4 + [PCT2, PCT2, NUM3, NUM3, PCT2], ["가정", "값", "기간", "포트폴리오", "연 수익률", "변동성", "Sharpe", "Sharpe, 무위험 0%", "최대낙폭"])
se.auto_filter.ref = f"A4:I{4 + len(g)}"

# 15. Statistics
sx = sheet("Statistics", "짝지은 블록 부트스트랩", f"월수익률, {CFG['bootstrap']['block_months']}개월 순환 블록, {CFG['bootstrap']['draws']:,}회, 시드 {CFG['bootstrap']['seed']}. 백분위 신뢰구간, 다중검정 보정 없음", [12, 24, 24, 12] + [11] * 8)
g = rd("bootstrap"); g["a"], g["b"] = g.a.map(NAMES), g.b.map(NAMES)
g["metric"] = g.metric.map({"sharpe": "Sharpe", "cagr": "연 수익률", "vol": "변동성", "mdd_m": "월말 최대낙폭"})
r = grid(sx, 4, g, [None] * 4 + ["0"] + [NUM3] * 7, ["기간", "포트폴리오 A", "포트폴리오 B", "지표", "블록, 개월", "A - B", "95% 하단", "95% 상단", "표준오차", "p값", "양수 비율", "HAC 표준오차"])
sub(sx, r, "블록 길이별 Sharpe 차이, 전체 기간"); g = rd("bootstrap_block"); g["a"], g["b"] = g.a.map(NAMES), g.b.map(NAMES)
r = grid(sx, r + 1, g, ["0", None, None] + [NUM3] * 6, ["블록, 개월", "포트폴리오 A", "포트폴리오 B", "A - B", "95% 하단", "95% 상단", "표준오차", "p값", "양수 비율"])
sub(sx, r, "추가 확인: 12개월 현금 초과수익 신호의 Sharpe 차이")
g = pd.DataFrame([{"period": p, "b": NAMES[b], **v} for p, d in S["excess_signal"]["bootstrap"].items() for b, v in d.items()])
r = grid(sx, r + 1, g, [None, None] + [NUM3] * 4, ["기간", "비교 대상", "차이", "95% 하단", "95% 상단", "p값"])
sub(sx, r, "추가 확인: 금리를 더 늦춰 적용할 때 투자비중 일치 대비 Sharpe 차이")
g = pd.DataFrame([{"q": f"{q}거래일 추가 지연", "p": p, **v} for q, d in S["rate_lag"].items() for p, v in d["bootstrap"].items()])
r = grid(sx, r + 1, g, [None, None] + [NUM4] * 3, ["금리 적용", "기간", "차이", "95% 하단", "95% 상단"])

# 16. Rebalance
rb = sheet("Rebalance_Report", "리밸런싱 보고서, 추세+동일가중", "체결일 종가를 반영한 모의 체결금액이며 실제 주문이나 거래가 아님. 운용 규모(노란 칸)를 바꾸면 금액과 비용이 다시 계산됨", [22] + [14] * 10)
cell(rb, 3, 1, "가정 운용 규모, 달러", bold=True); cell(rb, 3, 2, 10_000_000, USD, inp=True, fill="FFFF00")
r, reb = 5, {}
for d in ("2026-11-30", "2026-06-30"):
    q, inf = rd(f"rebalance_{d}"), S[f"rebalance_{d}"]
    sub(rb, r, f"신호일 {d}, 모델상 체결일 {inf['execution']}"); r += 1
    head(rb, r, ["자산", "12개월 수익률", "63일 변동성", "신호일 모델 보유비중", "체결 전 모델 보유비중", "목표비중", "비중 차이", "모의 체결금액, 달러", "거래비용, 달러", "사전 위험 기여", "Python 금액 차이"]); r += 1
    a = r; post = f"$B$3*(1-{inf['turnover']!r}*Assumptions!$B${arow['편도 거래비용']})"
    for x in q.itertuples(index=False):
        c_ = x.asset == "현금"
        cell(rb, r, 1, x.asset)
        for j, (v, f) in enumerate([(None if c_ else x.trend_12m, PCT), (None if c_ else x.vol_63d, PCT), (x.weight_at_decision, PCT2), (x.weight_pre_trade, PCT2), (x.target_weight, PCT2)], 2):
            cell(rb, r, j, v, f, inp=True)
        cell(rb, r, 7, f"=F{r}-E{r}", PCT2)
        cell(rb, r, 8, f"=-SUM(H{a}:H{r - 1})-SUM(I{a}:I{r - 1})" if c_ else f"=F{r}*{post}-E{r}*$B$3", USD)
        cell(rb, r, 9, 0 if c_ else f"=ABS(H{r})*Assumptions!$B${arow['편도 거래비용']}", "#,##0.0")
        cell(rb, r, 10, x.risk_share, PCT, inp=True)
        cell(rb, r, 11, f"=H{r}/$B$3-{x.trade_usd / inf['aum_usd']!r}", SCI)
        r += 1
    cell(rb, r, 1, "합계", bold=True, fill=PALE)
    for j, f in ((4, PCT2), (5, PCT2), (6, PCT2), (7, PCT2), (8, USD), (9, "#,##0.0"), (10, PCT)):
        cell(rb, r, j, f"=SUM({L(j)}{a}:{L(j)}{r - 1})", f, bold=True, fill=PALE)
    reb[d] = (a, r); r += 1
    cell(rb, r, 1, "사전 추정 변동성"); cell(rb, r, 2, inf["ex_ante_vol"], PCT2, inp=True); cell(rb, r, 3, "동일가중"); cell(rb, r, 4, inf["ex_ante_vol_EW"], PCT2, inp=True)
    cell(rb, r, 5, "평균 상관계수"); cell(rb, r, 6, inf["avg_corr"], NUM2, inp=True); cell(rb, r, 7, "회전율"); cell(rb, r, 8, f"=(SUMPRODUCT(ABS(H{a}:H{r - 3})))/$B$3", PCT2)
    r += 3

# 17. Data
dt = sheet("Data_Quality", "자료 출처와 품질", "가격 원자료는 재배포하지 않으며 SHA-256으로 같은 파일인지 확인할 수 있음. 결측 1건은 모두 2026-12-22 행", [12, 12, 12, 10, 10, 10, 10, 10, 14, 70])
r = grid(dt, 4, rd("data_quality"), [None, None, None, "0", "0", "0", "0", "0", PCT, None], ["종목", "시작", "마지막", "행", "유효 가격", "결측", "분할", "배당", "일간 최대 변동", "SHA-256"])
for a, b in [("DTB3", S["rate_used"]["DTB3"]["sha256"]), ("TB3MS", S["rate_used"]["TB3MS"]["sha256"]), ("가격 zip", S["raw_zip_sha256"])]:
    cell(dt, r, 1, a); cell(dt, r, 2, "FRED, 별도 CSV(가격 zip에는 금리 없음)" if a != "가격 zip" else "Yahoo Finance"); cell(dt, r, 10, b); r += 1
r += 1; sub(dt, r, "현금수익률 교차 확인, 2008-01-31~2026-06-30"); cc = S["cash_check"]
grid(dt, r + 1, pd.DataFrame([["DTB3 환산", cc["DTB3_total"], cc["DTB3_cagr"]], ["BIL 조정가격", cc["BIL_total"], cc["BIL_cagr"]]]), [None, PCT2, PCT2], ["자료", "누적", "연"])

# 18. Checks
ck = sheet("Checks", "검증", "위 표는 이 파일의 수식 대조, 아래 표는 실제 시장 자료로 실행한 Python 검증. 가상 자료 단위 테스트는 저장소의 pytest로 별도 수행", [50, 16, 14, 10, 60])
head(ck, 4, ["엑셀 수식 대조", "최대 차이", "허용치", "결과", "설명"])
absmax = lambda q: f"=MAX(MAX({q}),-MIN({q}))"
chk = [("연 수익률: 월수익률 수식과 Python", absmax(f"Performance!Q5:Q{pend}"), 1e-9, "48개 조합"), ("변동성: 월수익률 수식과 Python", absmax(f"Performance!R5:R{pend}"), 1e-9, ""), ("Sharpe: 초과수익 수식과 Python", absmax(f"Performance!S5:S{pend}"), 1e-9, "현금 제외"),
       *[(f"일별 최대낙폭: {NAMES[s]}", f"=NAV_Daily!{L(16 + 2 * q)}4-Performance!H{prow[('전체', s)]}", 1e-9, "NAV_Daily 수식") for q, s in enumerate(ks)],
       ("목표비중 합계 100%", f"=MAX(MAX(Weights!K6:K{wz})-1,1-MIN(Weights!K6:K{wz}))", 1e-9, ""), ("모델 보유비중 합계 100%", f"=MAX(MAX(Weights!V6:V{wz})-1,1-MIN(Weights!V6:V{wz}))", 1e-9, ""),
       ("거래비용 = 매매금액 x 10bp", f"=SUMPRODUCT(ABS(Trades!G5:G{tz}-Trades!H5:H{tz}))", 1e-9, "차이의 합계"), ("체결 후 NAV", absmax(f"Trades!K5:K{tz}"), 1e-9, ""),
       *[(f"성과 기여도 합계 = 누적수익률, {p}", absmax(f"Contribution!B{crow[p]}:G{crow[p]}"), 1e-9, "") for p in crow], ("월별 기여도 합계 = 월수익률", absmax(f"Monthly_Contribution!O5:O{mz}"), 1e-9, ""),
       ("사전 위험 기여도 합계 100%", f"=MAX(MAX(Risk!B{risk_sum}:E{risk_sum})-1,1-MIN(Risk!B{risk_sum}:E{risk_sum}))", 1e-9, ""),
       *[(f"리밸런싱 모의 체결금액, {d}", absmax(f"Rebalance_Report!K{a}:K{z - 1}"), 1e-9, "운용 규모 대비") for d, (a, z) in reb.items()]]
for i, (a, b, c, d) in enumerate(chk, 5):
    cell(ck, i, 1, a); cell(ck, i, 2, b, SCI); cell(ck, i, 3, c, SCI, inp=True); cell(ck, i, 4, f'=IF(ABS(B{i})<=C{i},"통과","실패")'); cell(ck, i, 5, d)
ce = 4 + len(chk)
r = ce + 3; sub(ck, r, "실제 시장 자료 검증 (scripts/verify_real_data.py)")
v = rd("verification_real_data"); v["항목"] = v["영역"] + ": " + v["항목"]; v["설명"] = v["설명"].fillna("")
grid(ck, r + 1, v[["항목", "최대 차이", "허용치", "결과", "설명"]], [None, SCI, SCI, None, None])
vz = r + 1 + len(v)
for ref in (f"D5:D{ce}", f"D{r + 2}:D{vz}"):
    ck.conditional_formatting.add(ref, CellIsRule(operator="equal", formula=['"실패"'], font=Font(color="FF0000", bold=True)))

# Summary 채우기
cr = S["criteria"]
cell(sm, 4, 1, "연구 판단", bold=True); cell(sm, 4, 2, cr["verdict"], bold=True)
cell(sm, 5, 1, "엑셀 수식 대조"); cell(sm, 5, 2, f'=COUNTIF(Checks!D5:D{ce},"통과")&" / {len(chk)} 통과"', left=True)
cell(sm, 6, 1, "실제 자료 검증"); cell(sm, 6, 2, f'=COUNTIF(Checks!D{r + 2}:D{vz},"통과")&" / {len(v)} 통과"', left=True)
sub(sm, 8, "주요 성과, 2008-02~2026-06"); head(sm, 9, ["포트폴리오", "연 수익률", "변동성", "Sharpe", "최대낙폭, 일별", "평균 위험자산", "연 회전율", "Sharpe, 2019~"])
for i, s in enumerate(ORDER[:-1], 10):
    q, q2 = prow[("전체", s)], prow[("2019-2026", s)]
    b = s == "TEW"
    cell(sm, i, 1, NAMES[s], bold=b)
    for j, (c, f) in enumerate([("E", PCT), ("F", PCT), ("G", NUM2), ("H", PCT), ("K", PCT), ("L", PCT)], 2):
        cell(sm, i, j, f"=Performance!{c}{q}", f, bold=b)
    cell(sm, i, 8, f"=Performance!G{q2}", NUM2, bold=b)
i = 23; sub(sm, i, "사전에 정한 채택 기준"); head(sm, i + 1, ["기준", "값 1", "값 2", "값 3", "충족"])
for k, (n, vals, ok, f) in enumerate([("투자비중 일치 대비 Sharpe 차이: 값, 하단, 상단", [cr["1"]["diff"], cr["1"]["lo"], cr["1"]["hi"]], cr["1"]["pass"], NUM2), ("위험 일치 대비 낙폭 축소: 금융위기, 코로나19, 금리 급등", [cr["2"][x] for x in ("금융위기", "코로나19", "금리 급등")], cr["2"]["pass"], PCT),
                                       ("Sharpe 차이 부호 유지: 25bp, 5일 지연", [cr["3"]["비용 25bp"], cr["3"]["체결 5일 지연"], None], cr["3"]["pass"], NUM2)], i + 2):
    cell(sm, k, 1, n, wrap=True); sm.row_dimensions[k].height = 26
    for j, x in enumerate(vals, 2):
        cell(sm, k, j, x, f, inp=True)
    cell(sm, k, 5, "예" if ok else "아니오").alignment = Alignment(horizontal="center", vertical="center")
i = 29; sub(sm, i, "시트 안내")
guide = [("Assumptions", "가정, 지표 정의, 출처"), ("Performance", "기간별 성과와 수식 대조"), ("Monthly_Returns, NAV_Daily", "월수익률, 일별 NAV와 낙폭"), ("Weights, Exposure, Trades", "목표비중과 모델 보유비중, 신호, 모의 체결과 비용 대사"), ("Contribution, Monthly_Contribution", "누적과 월별 성과 기여도"), ("Risk", "위험 기여도, 상관관계, 변동성 추정"), ("Stress_Regime", "위기 구간, 시장 국면, 연도별"), ("Effects", "효과 분해, Phase 0과의 차이"), ("Sensitivity, Statistics", "민감도와 부트스트랩"), ("Rebalance_Report", "최근 리밸런싱, 운용 규모 입력 가능"), ("Data_Quality, Checks", "자료 품질과 검증 결과")]
for k, (a, b) in enumerate(guide, i + 1):
    cell(sm, k, 1, a, bold=True); cell(sm, k, 2, b)
out = ROOT / "reports/Multi_Asset_Performance_Workbook.xlsx"
wb.save(out)
print(out, len(wb.sheetnames), "시트")
