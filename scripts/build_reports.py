"""results/phase1의 표만 읽어 Research Note와 Factsheet PDF를 만든다."""
import io
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES, OUT = ROOT / "results/phase1", ROOT / "reports"
OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "src"))
from mas.strategies import NAMES  # noqa: E402

INK, GREEN, SAGE, LIGHT, RULE = "#2b302d", "#3d6b53", "#8f9c92", "#dfe4e0", "#c9cfca"
plt.rcParams.update({"font.family": "Noto Sans CJK KR", "font.size": 7.6, "svg.fonttype": "none", "axes.edgecolor": SAGE,
                     "axes.linewidth": .6, "axes.spines.top": False, "axes.spines.right": False, "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "xtick.major.size": 2, "ytick.major.size": 0, "axes.unicode_minus": False})
rd = lambda n, **k: pd.read_csv(RES / f"{n}.csv", encoding="utf-8-sig", **k)
S = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
P = rd("performance").set_index(["period", "strategy"])
EF = rd("effects").set_index(["period", "effect"])
BS = rd("bootstrap").set_index(["period", "a", "b", "metric"])
ST = rd("stress", parse_dates=["recovery"]).set_index(["window", "strategy"])
CT = rd("contribution").set_index(["period", "strategy", "item"])
SE = rd("sensitivity")
SE["value"] = SE["value"].astype(str)
SE = SE.set_index(["period", "test", "value", "strategy"])
NAV = rd("daily_nav", index_col=0, parse_dates=True)
YR = rd("calendar_year", index_col=0)
BR = rd("bridge").set_index(["strategy", "step"])
CAP = rd("capture").set_index(["period", "strategy", "benchmark"])
P0 = rd("phase0_reproduction").set_index(["구분", "Unnamed: 1"])
A, B1, B2, LX = "전체", "2008-2018", "2019-2026", "최신 확장"
pc = lambda x, d=1: f"{x * 100:.{d}f}%"
pp = lambda x, d=1: "0.0%p" if abs(x) < .0005 else f"{x * 100:+.{d}f}%p"
n2 = lambda x: f"{x:.2f}"
s2 = lambda x: "0.00" if abs(x) < .005 else f"{x:+.2f}"
ci = lambda r: f"{r.lo:+.2f} ~ {r.hi:+.2f}"


def svg(fig, name=None):
    if name:  # 웹 페이지용 PNG
        (OUT / "figures").mkdir(exist_ok=True)
        fig.savefig(OUT / "figures" / f"{name}.png", dpi=220, facecolor="white")
    b = io.StringIO()
    fig.savefig(b, format="svg", transparent=True)
    plt.close(fig)
    t = b.getvalue()
    return t[t.index("<svg"):]


def table(head, rows, bold=(), cls="", widths=None):
    col = "".join(f'<col style="width:{w}%">' for w in widths) if widths else ""
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join(f'<tr class="{"b" if i in bold else ""}">' + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for i, r in enumerate(rows))
    return f'<table class="{cls}"><colgroup>{col}</colgroup><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


# 그래프
def waterfall():
    fig, ax = plt.subplots(1, 2, figsize=(7.05, 1.95), sharey=True)
    for x, p, t in zip(ax, (B1, B2), ("2008.02~2018.12", "2019.01~2026.06")):
        e = EF.loc[p]["mdd_d"]
        v = [e["동일가중"], e["평균 투자비중 축소"], e["투자비중 시점 조절"], e["추세 기반 자산 선택"], P.loc[(p, "TEW"), "mdd_d"]]
        cur = v[0]
        x.bar(0, v[0], color=INK, width=.62)
        x.text(0, v[0] - .012, pc(v[0]), ha="center", va="top", fontsize=7.6, fontweight="bold")
        for i in (1, 2, 3):
            new = cur + v[i]
            x.bar(i, v[i], bottom=cur, color=GREEN if i == 3 else SAGE, width=.62)
            x.plot([i - .69, i + .31], [cur, cur], color=SAGE, lw=.6)
            x.text(i, min(cur, new) - .012, pp(v[i]), ha="center", va="top", fontsize=7.6)
            cur = new
        x.plot([3 - .31, 4 + .31], [cur, cur], color=SAGE, lw=.6)
        x.bar(4, v[4], color=INK, width=.62)
        x.text(4, v[4] - .012, pc(v[4]), ha="center", va="top", fontsize=7.6, fontweight="bold")
        x.set_xticks(range(5), ["동일가중", "평균 비중\n축소", "비중 시점\n조절", "추세 기반\n자산 선택", "추세\n+동일가중"], fontsize=7.2)
        x.xaxis.tick_top()
        x.spines["bottom"].set_visible(False); x.spines["top"].set_visible(True); x.spines["left"].set_visible(False)
        x.tick_params(axis="x", length=0)
        x.set_yticks([]); x.set_ylim(-.46, 0)
        x.set_title(t, fontsize=7.8, loc="left", fontweight="bold", pad=5)
    fig.subplots_adjust(left=.01, right=.99, top=.72, bottom=.01, wspace=.06)
    return svg(fig, "drawdown_decomposition")


LS = {"TEW": (GREEN, 1.5, "-"), "EMEW": (SAGE, 1.3, "-"), "EW": (INK, 1.0, "-"), "6040": (INK, .9, (0, (4, 2)))}


def paths(w=7.05, h=2.85, keys=("TEW", "EMEW", "EW", "6040")):
    fig, (a, b) = plt.subplots(2, 1, figsize=(w, h), sharex=True, gridspec_kw={"height_ratios": [1.45, 1], "hspace": .16})
    N = NAV.loc[:, list(keys)]
    for s in keys:
        c, l, d = LS[s]
        a.plot(N.index, N[s], color=c, lw=l, ls=d)
        if s != "6040":
            b.plot(N.index, (N[s] / N[s].cummax() - 1) * 100, color=c, lw=l * .8, ls=d)
    ends = sorted(((N[s].iloc[-1], s) for s in keys))
    pos, last = {}, -9
    for v, s in ends:
        last = max(np.log(v), last + .27)
        pos[s] = np.exp(last)
    for v, s in ends:
        a.text(N.index[-1] + pd.Timedelta(days=60), pos[s], f"{NAMES[s]} {v:.2f}", va="center", fontsize=7.2,
               color=GREEN if s == "TEW" else INK, fontweight="bold" if s == "TEW" else "normal")
    a.set_yscale("log"); a.set_yticks([.6, 1, 2, 3, 4], ["0.6", "1", "2", "3", "4"]); a.minorticks_off(); a.set_ylim(.58, 5)
    for x in (a, b):
        x.grid(axis="y", color=LIGHT, lw=.5); x.set_axisbelow(True); x.spines["left"].set_visible(False)
        x.axvline(pd.Timestamp("2018-12-31"), color=SAGE, lw=.7, ls=":")
    a.text(pd.Timestamp("2019-02-15"), .62, "2019년 이후", fontsize=6.8, color="#5c665f")
    b.set_yticks([0, -10, -20, -30, -40]); b.set_ylim(-42, 1)
    b.xaxis.set_major_locator(matplotlib.dates.YearLocator(3)); b.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    b.set_xlim(N.index[0], N.index[-1])
    a.set_title("누적성과, 2008.01.31 = 1, 로그 눈금", loc="left", fontsize=7.6, pad=3)
    b.set_title("낙폭, 일별, %", loc="left", fontsize=7.6, pad=2)
    fig.subplots_adjust(left=.035, right=.80 if w > 5 else .74, top=.93, bottom=.1)
    return svg(fig, "performance_and_drawdown")


def years():
    d = YR.copy()
    fig, ax = plt.subplots(figsize=(7.05, 1.62))
    x = np.arange(len(d))
    t, s = (d.EMEW - d.STEW) * 100, (d.TEW - d.EMEW) * 100
    ax.bar(x - .2, t, .37, color=SAGE); ax.bar(x + .2, s, .37, color=GREEN)
    ax.axhline(0, color=INK, lw=.6)
    ax.set_xticks(x, [f"{y % 100:02d}" for y in d.index]); ax.spines["bottom"].set_visible(False); ax.spines["left"].set_visible(False)
    ax.tick_params(axis="x", length=0); ax.grid(axis="y", color=LIGHT, lw=.5); ax.set_axisbelow(True); ax.set_ylim(-10.5, 8)
    ax.set_yticks([-8, -4, 0, 4, 8]); ax.set_xlim(-.6, len(d) - .4)
    for y in (2008, 2009, 2020, 2022):
        i = list(d.index).index(y)
        ax.text(i - .2, t[y] + (.3 if t[y] > 0 else -.3), f"{t[y]:+.1f}", ha="center", va="bottom" if t[y] > 0 else "top", fontsize=7)
    h = [plt.Rectangle((0, 0), 1, 1, color=SAGE), plt.Rectangle((0, 0), 1, 1, color=GREEN)]
    ax.legend(h, ["비중 시점 조절", "추세 기반 자산 선택"], loc="lower right", frameon=False, ncol=2, fontsize=7.2, handlelength=.9, handleheight=.8)
    fig.subplots_adjust(left=.035, right=.995, top=.97, bottom=.12)
    return svg(fig)


def forest():
    rows = [("추세+동일가중 - 동일가중", "TEW", "EW"), ("추세+동일가중 - 투자비중 일치", "TEW", "EMEW"), ("추세+동일가중 - 위험 일치", "TEW", "RMEW"), ("추세+동일가중 - 60/40", "TEW", "6040")]
    fig, ax = plt.subplots(1, 2, figsize=(7.05, 1.25), sharey=True)
    for x, p, t in zip(ax, (A, B2), ("전체, 221개월", "2019.01~2026.06, 90개월")):
        for i, (_, a, b) in enumerate(rows):
            r = BS.loc[(p, a, b, "sharpe")]
            y = -i
            c = GREEN if b == "EMEW" else INK
            x.plot([r.lo, r.hi], [y, y], color=c, lw=1.6, solid_capstyle="butt"); x.plot(r["diff"], y, "o", color=c, ms=4.4)
            x.text(.98, y, f"{r['diff']:+.2f}  ({r.lo:+.2f} ~ {r.hi:+.2f})", va="center", ha="right", fontsize=7, transform=x.get_yaxis_transform())
        x.axvline(0, color=SAGE, lw=.8); x.set_xlim(-.75, 1.35); x.set_xticks([-.5, 0, .5]); x.set_ylim(-3.6, .5)
        x.spines["left"].set_visible(False); x.set_title(t, fontsize=7.6, loc="left", fontweight="bold", pad=3)
    ax[0].set_yticks([0, -1, -2, -3], [r[0] for r in rows])
    fig.subplots_adjust(left=.215, right=.995, top=.86, bottom=.15, wspace=.05)
    return svg(fig)


CSS = """
@page{size:A4;margin:0} *{box-sizing:border-box} html,body{margin:0;background:#fff}
body{font-family:'Noto Sans CJK KR';color:%(INK)s;font-size:9.5pt;line-height:1.55;word-break:keep-all;-webkit-print-color-adjust:exact}
.page{width:210mm;height:297mm;padding:13mm 15.5mm 12mm;position:relative;page-break-after:always;overflow:hidden}
.page:last-child{page-break-after:auto}
.top{display:flex;justify-content:space-between;font-size:7.6pt;color:#5c665f;border-bottom:.8pt solid %(INK)s;padding-bottom:1.6mm;margin-bottom:4mm}
.foot{position:absolute;left:15.5mm;right:15.5mm;bottom:7.5mm;display:flex;justify-content:space-between;font-size:7pt;color:#5c665f}
h1{font-size:20pt;line-height:1.25;margin:0;font-weight:700;letter-spacing:-.3pt} .sub{font-size:12pt;font-weight:700;color:%(GREEN)s;margin:1mm 0 3.2mm}
h2{font-size:12.5pt;margin:0 0 1.6mm;font-weight:700;line-height:1.35} h3{font-size:9.8pt;margin:3mm 0 .7mm;font-weight:700;line-height:1.4}
p{margin:0 0 1.7mm} .cap{font-size:8.6pt;font-weight:700;margin:3mm 0 1mm} .cap span{font-weight:400;color:#5c665f}
.src{font-size:7pt;color:#5c665f;line-height:1.45;margin:1mm 0 2.4mm}
table{border-collapse:collapse;width:100%%;font-size:8.3pt;line-height:1.35;border-top:1pt solid %(INK)s;border-bottom:1pt solid %(INK)s;font-variant-numeric:tabular-nums}
th{white-space:nowrap;font-weight:700;text-align:right;padding:.9mm 1.2mm;border-bottom:.6pt solid %(INK)s;vertical-align:bottom} td{text-align:right;padding:.72mm 1.2mm;border-bottom:.4pt solid %(RULE)s}
th:first-child,td:first-child{text-align:left;padding-left:.6mm} tr:last-child td{border-bottom:0} tr.b td{font-weight:700;background:#f1f4f2}
table.t td,table.t th{text-align:left;vertical-align:top} .kv td:first-child{color:#4a534d}
.kpi{display:flex;border-top:1.2pt solid %(GREEN)s;border-bottom:.5pt solid %(RULE)s;padding:1.8mm 0;margin-bottom:3.4mm}
.kpi div{flex:1;padding:0 2.4mm;border-left:.5pt solid %(RULE)s} .kpi div:first-child{padding-left:0;border-left:0}
.kpi small{display:block;font-size:7.4pt;color:#5c665f;line-height:1.35} .kpi b{font-size:13pt;line-height:1.35} .kpi div:first-child b{color:%(GREEN)s}
.cols{display:flex;gap:7mm} svg{display:block;width:100%%;height:auto}
""" % globals()


def page(body, n, total, left, foot):
    return f'<section class="page"><div class="top"><span>{left}</span><span>2026년 12월 24일, 임민하</span></div>{body}<div class="foot"><span>{foot}</span><span>{n} / {total}</span></div></section>'


def perf_rows(p, keys, extra=True):
    rows = []
    for s in keys:
        r = P.loc[(p, s)]
        base = [NAMES[s], pc(r.cagr), pc(r.vol_m), n2(r.sharpe) if s != "CASH" else "-", pc(r.mdd_d) if s != "CASH" else "-"]
        rows.append(base + ([pc(r.avg_exposure, 0), pc(r.turnover, 0)] if extra else []))
    return rows


def note():
    c1, c2 = S["criteria"]["1"], S["criteria"]["2"]
    t0, t1, t2 = (P.loc[(p, "TEW")] for p in (A, B1, B2))
    em, st, rm, ew = (P.loc[(B2, s)] for s in ("EMEW", "STEW", "RMEW", "EW"))
    sel = {p: EF.loc[(p, "추세 기반 자산 선택")] for p in (A, B1, B2)}
    tim = {p: EF.loc[(p, "투자비중 시점 조절")] for p in (A, B1, B2)}
    xs = S["excess_signal"]["bootstrap"][A]
    xr = S["excess_signal"]["mdd_reduction"]
    L = "퀀트 리서치, 글로벌 자산배분"
    cp = lambda s: CAP.loc[(A, s, "EW")]
    F = "멀티에셋 추세 전략 검증. 공개자료로 수행한 개인 연구용 가상 포트폴리오이며 실제 운용 실적이 아님"
    side = table(["항목", "값"], [
        ["투자 대상", "ETF 8종"], ["기간", "2008.02~2026.06"], ["리밸런싱", "월 1회"], ["체결", "익일 종가"], ["거래비용", "편도 10bp"], ["현금", "3개월 국채"],
        ["평균 위험자산", pc(t0.avg_exposure, 0)], ["연 수익률", pc(t0.cagr)], ["변동성", pc(t0.vol_m)], ["Sharpe", n2(t0.sharpe)], ["최대낙폭, 일별", pc(t0.mdd_d)], ["연 회전율", pc(t0.turnover, 0)]], cls="kv")
    p1 = f"""<h1>멀티에셋 추세 전략 검증</h1><div class="sub">낙폭 축소는 대부분 투자비중에서 나왔고, 추세의 자산 선택 효과는 확인되지 않는다</div>
    <div class="kpi"><div><small>판단</small><b>{S['criteria']['verdict']}</b></div>
    <div><small>자산 선택 효과, Sharpe</small><b>{s2(c1['diff'])}</b><small>95% 구간 {c1['lo']:+.2f} ~ {c1['hi']:+.2f}</small></div>
    <div><small>같은 효과, 2019년 이후</small><b>{s2(sel[B2].sharpe)}</b><small>95% 구간 {ci(BS.loc[(B2, 'TEW', 'EMEW', 'sharpe')])}</small></div>
    <div><small>일별 최대낙폭, 2019년 이후</small><b>{pc(t2.mdd_d)}</b><small>월말 기준 {pc(t2.mdd_m)}</small></div></div>
    <div class="cols"><div style="flex:1">
    <p>8개 자산군 ETF 가운데 12개월 수익률이 양수인 것만 보유하는 전략을, 실제로 체결할 수 있는 조건에서 다시 검증했다. 독립 전략으로 채택하지 않는다.</p>
    <h3>1. 투자비중이 같은 동일가중과 성과 차이가 뚜렷하지 않다</h3>
    <p>리밸런싱 때마다 위험자산 목표비중을 추세 전략과 똑같이 맞춘 동일가중과 비교하면 Sharpe 차이는 전체 기간 {s2(c1['diff'])}, 2019년 이후 {s2(sel[B2].sharpe)}이다. 신호를 현금 초과수익 기준으로 바꾸면 {xs['EMEW']['diff']:+.2f}로 커지지만 이때도 95% 구간은 0을 포함한다.</p>
    <h3>2. 비중 조절은 긴 하락장에서만 낙폭을 줄였다</h3>
    <p>비중을 {pc(S['avg_exposure_TEW'], 0)}로 고정한 동일가중보다 2008~2018년 최대낙폭이 {tim[B1].mdd_d * 100:.1f}%p 작았다. 코로나19 급락에서는 오히려 낙폭이 컸고, 2019년 이후 전체로는 고정비중이 {pc(st.mdd_d)}로 추세 전략 {pc(t2.mdd_d)}보다 작았다.</p>
    <h3>3. 기존 보고서의 우위는 측정 방식에 기댄 부분이 컸다</h3>
    <p>무위험수익률을 빼면 2019년 이후 Sharpe는 추세 전략 {n2(t2.sharpe)}, 동일가중 {n2(ew.sharpe)}로 거의 같아진다. 월말 값만 보던 최대낙폭 {pc(P0.loc[('재현', 'Trend + Equal Weight'), 'Maximum Drawdown'])}도 매일 측정하면 {pc(t2.mdd_d)}다.</p>
    </div><div style="width:52mm">{side}<div class="src">추세+동일가중 전략. SPY, EFA, EEM, IEF, LQD, GLD, VNQ, DBC. 자료: 자체 백테스트</div></div></div>
    <div class="cap">최대낙폭이 줄어든 원인 <span>일별 기준. 막대는 순서대로 조건을 하나씩 바꿨을 때의 변화</span></div>{waterfall()}
    <div class="src">자료: 자체 계산. 평균 비중 축소는 전체 표본의 평균 비중 {pc(S['avg_exposure_TEW'], 0)}를 쓰므로 사후 진단이며 당시 실행할 수 있던 전략이 아님. 낙폭 차이는 분해 순서에 따라 달라질 수 있음</div>
    <div class="cap">누적성과와 낙폭</div>{paths(7.05, 2.32)}
    <div class="src">자료: 자체 백테스트, 비용 차감 후. 낙폭 그래프에서 60/40은 제외</div>"""

    defs = table(["포트폴리오", "매월 정하는 비중", "비교 목적"], [
        ["동일가중", "8종에 12.5%씩", "기본 벤치마크"],
        ["추세+동일가중", "12개월 수익률이 양수인 자산만 12.5%, 나머지는 현금", "검증 대상"],
        ["고정비중 동일가중", f"위험자산 {pc(S['avg_exposure_TEW'], 0)} 고정 (사후 평균)", "평균 비중을 낮춘 효과"],
        ["투자비중 일치 동일가중", "리밸런싱 때 위험자산 목표 합계를 추세 전략과 같게 맞춤", "비중 조절과 자산 선택의 구분"],
        ["위험 일치 동일가중", "추세 전략과 사전 추정 변동성이 같도록 조정, 상한 100%", "같은 위험에서의 비교"],
        ["목표 변동성 동일가중", "추정 변동성이 8%를 넘을 때만 축소, 레버리지 없음", "공분산 기반 위험 조정"],
        ["역변동성", "63일 변동성의 역수에 비례, 상관관계 미반영", "변동성 가중 효과"],
        ["위험 균등배분", "공분산으로 8종의 위험 기여도를 같게 맞춤", "상관관계 반영 효과"],
        ["60/40, SPY", "SPY 60%와 AGG 40%, SPY 100%", "일반적인 대안"]], cls="t", widths=[23, 50, 27])
    steps = ["0. Phase 0 (월별 엔진)", "2. 일별 낙폭으로 측정", "3. 현금에 국채 수익 반영", "4. 다음 거래일 종가 체결", "5. Sharpe를 초과수익 기준으로 변경"]
    lab = ["Phase 0 그대로 재현", "일별 NAV로 낙폭 측정, 최초 투자금 포함", "현금 수익률 0%를 3개월 국채로 교체", "월말 종가 체결을 다음 거래일 종가로 변경", "Sharpe에서 무위험수익률 차감"]
    br = table(["누적 변경 사항", "추세+동일가중<br>연 수익률", "Sharpe", "최대낙폭", "동일가중<br>연 수익률", "Sharpe", "최대낙폭"],
               [[l] + [f(BR.loc[(s, x), k]) for s in ("TEW", "EW") for k, f in (("cagr", pc), ("sharpe", n2), ("mdd", pc))] for l, x in zip(lab, steps)], bold=(4,), widths=[37, 13, 9, 10.5, 12, 9, 9.5])
    ex = {v: (SE.loc[(A, "체결 시점", v, "TEW"), "sharpe"], SE.loc[(A, "체결 시점", v, "EMEW"), "sharpe"]) for v in ("0일 후 종가", "1일 후 종가", "5일 후 종가")}
    p2 = f"""<h2>전략과 운용 구조</h2>
    <p>위험을 덜 져서 생긴 효과와 추세 정보에서 생긴 효과를 나누려고, 추세 전략과 조건을 하나씩만 다르게 한 포트폴리오를 만들었다. 목표 변동성과 채택 기준은 새 결과를 계산하기 전에 정했다.</p>
    <div class="cap">비교 포트폴리오</div>{defs}
    <h3>신호, 체결, 현금</h3>
    <p>매월 마지막 거래일 종가로 신호와 위험을 계산하고 다음 거래일 종가에 거래한다. 가격 변동으로 달라진 보유비중에서 목표비중까지의 매매금액에 10bp를 부과한다. 기존 연구도 미래 수익률을 쓰지는 않았지만, 신호를 계산한 그 종가에 체결한다고 가정했다. 하루 늦추면 자산 선택 효과는 Sharpe {s2(ex['0일 후 종가'][0] - ex['0일 후 종가'][1])}에서 {s2(ex['1일 후 종가'][0] - ex['1일 후 종가'][1])}로 줄었다.</p>
    <p>현금 수익은 미국 3개월 국채 할인율(FRED DTB3)을 가격으로 바꾼 뒤 달력일수만큼 복리로 환산했다. 고시금리로 매일 재투자한다고 본 대용치이며 국채의 실제 보유수익률은 아니다. Sharpe의 무위험수익률도 같은 계열이다. 전체 기간 연 {pc(S['cash_check']['DTB3_cagr'], 2)}로, 국채 ETF인 BIL의 {pc(S['cash_check']['BIL_cagr'], 2)}보다 {(S['cash_check']['DTB3_cagr'] - S['cash_check']['BIL_cagr']) * 100:.2f}%p 높다. 금리는 관측 다음 영업일에 공개되며, 한 거래일 더 늦춰 적용해도 판단은 같았다.</p>
    <div class="cap">Phase 0와 결과가 달라진 이유 <span>2019.01~2026.06</span></div>{br}
    <div class="src">자료: 자체 백테스트. 기존 지표를 재현한 뒤 한 단계씩 변경. 1행의 낙폭은 월말 기준. 기존 보고서의 표본 외 회전율은 전체 기간 값이었으며, 2019년 이후 값은 추세+동일가중 135%, 역변동성 95%, 동일가중 29%</div>"""

    d = "2026-11-30"
    rb, ri = rd(f"rebalance_{d}", index_col=0), S[f"rebalance_{d}"]
    tr = lambda v: f"{v:+,.0f}" if abs(v) >= .5 else "0"
    rt_ = table(["", "12개월<br>수익률", "63일<br>변동성", "체결 전<br>모델 비중", "목표<br>비중", "모의 체결<br>달러", "비용<br>달러", "사전 위험<br>기여"],
                [[k] + [pc(x.trend_12m) if k != "현금" else "-", pc(x.vol_63d) if k != "현금" else "-", pc(x.weight_pre_trade), pc(x.target_weight), tr(x.trade_usd), f"{x.cost_usd:.0f}", pc(x.risk_share, 0).replace("-0%", "0%") if k != "현금" else "-"] for k, x in rb.iterrows()]
                + [["합계", "", "", "100.0%", "100.0%", "", f"{rb.cost_usd.sum():.0f}", "100%"]], bold=(9,), widths=[12, 12, 12, 13, 12, 15, 11, 13])
    p2 += f"""<div class="cap">최근 리밸런싱 <span>신호 2026.11.30, 모델상 체결 {ri['execution'].replace('-', '.')}, 운용 규모 1,000만 달러 가정</span></div>{rt_}
    <div class="src">추세+동일가중. 사전 추정 변동성 {pc(ri['ex_ante_vol'])}, 회전율 {pc(ri['turnover'])}. 체결일 종가를 반영한 모의 금액이며 실제 주문이나 거래가 아님. 현금은 거래비용을 포함한 증감</div>"""

    keys = ["TEW", "TIV", "EW", "IV", "STEW", "EMEW", "RMEW", "RT", "ERC", "6040", "SPY", "CASH"]
    rows = []
    for s in keys:
        a, b, c = (P.loc[(p, s)] for p in (A, B1, B2))
        sh = (lambda r: n2(r.sharpe)) if s != "CASH" else (lambda r: "-")
        md = (lambda r: pc(r.mdd_d)) if s != "CASH" else (lambda r: "-")
        rows.append([NAMES[s], pc(a.cagr), pc(a.vol_m), sh(a), md(a), pc(a.avg_exposure, 0), pc(a.turnover, 0), sh(b), md(b), pc(c.cagr), sh(c), md(c)])
    pt = table(["", "연 수익률", "변동성", "Sharpe", "최대낙폭", "위험자산", "회전율", "Sharpe<br>08~18", "최대낙폭<br>08~18", "연 수익률<br>19~26", "Sharpe<br>19~26", "최대낙폭<br>19~26"], rows, bold=(0,),
               widths=[19, 8, 6.6, 6.6, 7.8, 7.8, 6.6, 7, 7.8, 8, 7, 7.8])
    order = ["평균 투자비중 축소", "투자비중 시점 조절", "추세 기반 자산 선택", "합계: 추세+동일가중", "변동성 가중 (추세 없음)", "변동성 가중 (추세 위에)", "공분산 위험 일치", "현금 수익 (추세+동일가중)", "거래비용 (추세+동일가중)"]
    lab = ["평균 투자비중 축소", "투자비중 시점 조절", "추세 기반 자산 선택", "합계, 동일가중에서 추세+동일가중까지", "변동성 가중, 추세 없이", "변동성 가중, 추세 위에", "투자비중 일치에서 위험 일치로", "현금 수익, 추세+동일가중", "거래비용, 추세+동일가중"]
    et = table(["효과", "연 수익률<br>전체", "Sharpe<br>전체", "최대낙폭<br>전체", "Sharpe<br>08~18", "최대낙폭<br>08~18", "Sharpe<br>19~26", "최대낙폭<br>19~26"],
               [[l] + [pp(EF.loc[(A, o), "cagr"]), s2(EF.loc[(A, o), "sharpe"]), pp(EF.loc[(A, o), "mdd_d"])] + [f(EF.loc[(p, o), k]) for p in (B1, B2) for k, f in (("sharpe", s2), ("mdd_d", pp))] for l, o in zip(lab, order)], bold=(3,),
               widths=[32, 10, 9, 10, 9, 10.5, 9, 10.5])
    p3 = f"""<h2>성과 비교와 원인 분석</h2>
    <p>추세+동일가중의 전체 Sharpe {n2(t0.sharpe)}은 동일가중 {n2(P.loc[(A, 'EW'), 'sharpe'])}보다 높고 60/40 {n2(P.loc[(A, '6040'), 'sharpe'])}보다 낮다. 미국 주식이 유난히 강했던 기간이어서 신흥국, 리츠, 원자재까지 똑같이 나눠 담은 유니버스 자체가 불리했다. 추세+역변동성은 전체 Sharpe가 {n2(P.loc[(A, 'TIV'), 'sharpe'])}로 추세 계열에서 가장 높지만 2019년 이후에는 동일가중보다 낮다. 결과를 보고 전략을 바꾸지 않았다.</p>
    <p>현금 수익은 추세 전략의 연 수익률을 전체 기간 {EF.loc[(A, '현금 수익 (추세+동일가중)'), 'cagr'] * 100:.1f}%p, 금리가 높았던 2019년 이후 {EF.loc[(B2, '현금 수익 (추세+동일가중)'), 'cagr'] * 100:.1f}%p 높였다. 그러나 이 수익은 무위험수익률이므로 초과수익 기준에서는 우위가 되지 않는다. 기존 Sharpe 비교는 금리가 높은 시기에 현금을 많이 든 전략을 유리하게 평가했다.</p>
    <div class="cap">기간별 성과 <span>전체 2008.02~2026.06, 221개월</span></div>{pt}
    <div class="src">자료: 자체 백테스트. 비용 차감 후. 변동성과 Sharpe는 월수익률, 최대낙폭은 일별 NAV 기준. 회전율은 매수와 매도 합계의 연평균이며 최초 매수는 제외. 08~18은 2018.12까지, 19~26은 2019.01~2026.06</div>
    <div class="cap">효과별 기여 <span>비교 대상 포트폴리오와의 차이. 최대낙폭은 양수일수록 손실이 작아짐</span></div>{et}
    <div class="src">자료: 자체 계산. 위 세 행의 합이 네 번째 행. 변동성 가중 이하는 서로 다른 기준에서 잰 별도 비교이므로 더하지 않음. 역변동성은 모든 상관계수가 같거나 자산별 평균 상관계수가 같으면 위험 균등배분과 일치함. 위험 일치는 비중 상한 때문에 {S['matching']['decisions']}개월 중 {S['matching']['RMEW_capped']}개월은 사전 위험이 추세 전략보다 낮음</div>
    <p>변동성 가중은 2008~2018년 Sharpe를 {EF.loc[(B1, order[4]), 'sharpe']:.2f} 높였지만 2019년 이후에는 {abs(EF.loc[(B2, order[4]), 'sharpe']):.2f} 낮췄다. 채권 비중이 커지는 구조가 금리 하락기에는 유리했고 2022년 이후에는 불리했다. 공분산으로 위험을 맞추면 변동성이 급등한 뒤 비중을 줄이고 반등을 놓쳐, 투자비중만 맞춘 경우보다 Sharpe가 낮았다.</p>
    <p>추세 전략은 동일가중이 오른 달에 상승폭의 {pc(cp('TEW').up, 0)}를 얻고 내린 달에 하락폭의 {pc(cp('TEW').down, 0)}를 부담했다. 투자비중 일치 포트폴리오는 각각 {pc(cp('EMEW').up, 0)}, {pc(cp('EMEW').down, 0)}다. 하락 방어는 조금 나았고 상승 참여는 조금 못했다.</p>
    <p>AQR의 연구는 주가지수, 통화, 원자재, 국채 선물로 추세를 따르며 하락 추세에서는 매도로도 수익을 낸다. 2010년대의 부진은 시장 움직임의 폭이 작았던 영향이 컸다고 본다. 이 전략은 하락 추세에서 현금만 늘리므로 하락장의 손실은 줄여도 수익을 내지는 못한다.</p>"""

    items = ["SPY", "EFA", "EEM", "IEF", "LQD", "GLD", "VNQ", "DBC", "현금 이자", "거래비용"]
    nm = dict(zip(items, ["SPY 미국 주식", "EFA 선진국 주식", "EEM 신흥국 주식", "IEF 미국 국채", "LQD 회사채", "GLD 금", "VNQ 리츠", "DBC 원자재", "현금 이자", "거래비용"]))
    ra = rd("ex_ante_risk_share", index_col=0)
    g = lambda p, s, i, k="return_contribution": CT.loc[(p, s, i), k]
    rows = [[nm[i], pc(g(A, "TEW", i)), pc(g(A, "EMEW", i)), pp(g(A, "TEW", i) - g(A, "EMEW", i)), pp(g(B2, "TEW", i) - g(B2, "EMEW", i)),
             pc(g(A, "TEW", i, "risk_share"), 0).replace("-0%", "0%"), pc(ra.TEW.get(i), 0) if i in ra.index else "-", pc(ra.EW.get(i), 0) if i in ra.index else "-"] for i in items]
    tot = lambda p, s: P.loc[(p, s), "total_return"]
    rows.append(["합계 = 누적수익률", pc(tot(A, "TEW")), pc(tot(A, "EMEW")), pp(tot(A, "TEW") - tot(A, "EMEW")), pp(tot(B2, "TEW") - tot(B2, "EMEW")), "100%", "100%", "100%"])
    at_ = table(["", "추세+동일가중", "투자비중 일치", "차이, 전체", "차이, 19~26", "실현 위험<br>추세", "사전 위험<br>추세", "사전 위험<br>동일가중"], rows, bold=(10,), widths=[20, 13, 13, 12, 12, 10, 10, 10])
    wins = ["금융위기", "유럽 재정위기", "중국, 유가 충격", "2018년 4분기", "코로나19", "금리 급등", "관세 충격"]
    cfg = json.loads((ROOT / "config/phase1.json").read_text(encoding="utf-8"))["stress_windows"]
    sw = lambda w: f"{w} <span style='color:#5c665f;font-weight:400'>{cfg[w][0][2:7].replace('-', '.')}~{cfg[w][1][2:7].replace('-', '.')}</span>"
    rows = [[sw(w)] + [pc(ST.loc[(w, s), "mdd"]) for s in ("TEW", "EMEW", "RMEW", "STEW", "EW", "6040")] + [pc(ST.loc[(w, "TEW"), "avg_exposure"], 0), pc(ST.loc[(w, "TEW"), "return"]), f"{ST.loc[(w, 'TEW'), 'days_to_recover']:.0f}일"] for w in wins]
    stt = table(["구간 안 최대낙폭", "추세+<br>동일가중", "투자비중<br>일치", "위험<br>일치", "고정<br>비중", "동일<br>가중", "60/40", "추세<br>위험자산", "추세<br>수익률", "추세<br>회복"], rows, widths=[26, 8.5, 8.5, 8, 8, 8, 8, 8.5, 8, 8.5])
    p4 = f"""<h2>기여도, 위험, 시장 국면</h2>
    <p>추세 전략의 누적수익률 {pc(tot(A, 'TEW'))}는 자산별 손익, 이자, 비용의 합과 일치한다. 투자비중 일치 포트폴리오보다 SPY와 LQD에서 벌었고 EFA와 VNQ에서 잃었다. 2019년 이후에는 VNQ와 EFA의 손실이 SPY와 LQD의 이익보다 컸다.</p>
    <div class="cap">누적 성과 기여도와 위험 기여도 <span>2008.02~2026.06</span></div>{at_}
    <div class="src">자료: 자체 계산. 성과 기여도는 구간 손익을 시작 NAV로 나눈 값으로, 복리로 커진 투자금액이 반영되어 월별 기여도의 단순 합과 다름. 실현 위험은 월별 기여도와 포트폴리오 수익률의 공분산, 사전 위험은 매월 63일 공분산으로 계산한 비율의 평균</div>
    <p>동일가중의 사전 위험은 주식 3종과 리츠에 {pc(ra.EW[['SPY', 'EFA', 'EEM', 'VNQ']].sum(), 0)}가 몰려 있고, 추세 전략도 {pc(ra.TEW[['SPY', 'EFA', 'EEM', 'VNQ']].sum(), 0)}다. 자금은 8개로 나눴지만 위험은 주식 성격의 자산에 모인다. SPY와 IEF의 일별 상관계수는 2008~2018년 {rd('correlation_2008-2018', index_col=0).loc['SPY', 'IEF']:.2f}에서 이후 {rd('correlation_2019-2026', index_col=0).loc['SPY', 'IEF']:.2f}로 올라 채권의 분산 효과도 약해졌다.</p>
    <div class="cap">시장 위기 구간</div>{stt}
    <div class="src">자료: 자체 백테스트. 구간은 SPY의 고점과 저점을 보고 사후에 정했으며 투자신호에는 쓰지 않음. 회복은 저점부터 직전 고점을 되찾은 날까지의 달력일수</div>
    <div class="cap">연도별 추세 효과 <span>%p, 고정비중 동일가중에서 시작해 순서대로 더한 수익률 차이</span></div>{years()}
    <div class="src">자료: 자체 백테스트. 2008년은 2월부터, 2026년은 6월까지. 비중 시점 조절은 투자비중 일치와 고정비중의 차이, 자산 선택은 추세 전략과 투자비중 일치의 차이</div>
    <p>부진은 급락 뒤 빠르게 반등한 해에 몰렸다. 2009년과 2020년에는 저점 부근에서 비중을 줄인 채 반등을 맞아 비중 조절에서만 각각 {-(YR.EMEW - YR.STEW)[2009] * 100:.1f}%p, {-(YR.EMEW - YR.STEW)[2020] * 100:.1f}%p를 잃었다. 하락이 길었던 2008년과 2022년에는 {(YR.EMEW - YR.STEW)[2008] * 100:.1f}%p, {(YR.EMEW - YR.STEW)[2022] * 100:.1f}%p를 얻었다.</p>"""

    sv = lambda p, t, v: SE.loc[(p, t, v, "TEW"), "sharpe"] - SE.loc[(p, t, v, "EMEW"), "sharpe"]
    ttl = [("기본 설정", "추세 기간(개월)", "12"), ("추세 9개월", "추세 기간(개월)", "9"), ("추세 15개월", "추세 기간(개월)", "15"), ("현금 초과수익 기준 신호", "추세 기준", "현금 초과수익"), ("비용 25bp", "편도 비용(bp)", "25"), ("5일 뒤 종가 체결", "체결 시점", "5일 후 종가"), ("현금 수익률 0%", "현금 수익률", "0%"), ("같은 자산군의 다른 ETF 8종", "유니버스 교체(2008.08~)", "대체 8종")]
    sr = [[l] + [x for p in (A, B2) for x in (n2(SE.loc[(p, t, v, "TEW"), "sharpe"]), n2(SE.loc[(p, t, v, "EMEW"), "sharpe"]), s2(sv(p, t, v)))] for l, t, v in ttl]
    sn = table(["Sharpe", "추세+동일가중<br>전체", "투자비중 일치", "차이", "추세+동일가중<br>19~26", "투자비중 일치", "차이"], sr, bold=(0,), widths=[30, 13, 12, 9, 13, 12, 11])
    dr = [SE.loc[(A, "자산 제외", x, "TEW"), "sharpe"] - SE.loc[(A, "자산 제외", x, "EMEW"), "sharpe"] for x in items[:8]]
    vt = table(["사전에 정한 채택 기준", "결과", "충족"], [
        ["투자비중 일치 대비 Sharpe 차이의 95% 구간이 0보다 큼", f"{c1['diff']:+.2f} ({c1['lo']:+.2f} ~ {c1['hi']:+.2f})", "아니오"],
        ["세 위기 중 두 번 이상 위험 일치보다 낙폭을 30% 넘게 축소", f"금융위기 {pc(c2['금융위기'])}, 코로나19 {pc(c2['코로나19'])}, 금리 급등 {pc(c2['금리 급등'])}", "아니오"],
        ["비용 25bp와 5일 지연에서도 Sharpe 차이의 부호 유지", f"{S['criteria']['3']['비용 25bp']:+.2f}, {S['criteria']['3']['체결 5일 지연']:+.2f}", "예"]], cls="t", widths=[48, 43, 9])
    se = BS.loc[(A, "TEW", "EMEW", "sharpe"), "se"]
    yrs = 221 / 12 * ((1.96 + .84) * se / c1["diff"]) ** 2
    rt = S["partial_december"]
    ex5 = {s: (1 + P.loc[(LX, s), "total_return"]) / (1 + P.loc[(A, s), "total_return"]) - 1 for s in ("TEW", "EMEW", "EW")}
    p5 = f"""<h2>통계 검증, 한계, 운용 판단</h2>
    <div class="cap">Sharpe 차이와 95% 신뢰구간 <span>같은 달을 함께 추출한 6개월 블록 부트스트랩, 1만 회</span></div>{forest()}
    <div class="src">자료: 자체 계산. 블록을 1, 3, 12개월로 바꿔도 투자비중 일치 대비 구간은 0을 포함. 다중검정 보정은 하지 않음. 최대낙폭은 큰 하락이 몇 번뿐이어서 구간 추정에 의존하지 않음</div>
    <p>상관계수를 0.8로 가정했던 기존 검정을 실제 월수익률을 짝지은 추출로 바꿨다. 자산 선택 효과의 표준오차는 {se:.2f}이다. 관측된 크기의 차이를 80% 확률로 찾아내려면 단순 계산으로 {round(yrs, -1):.0f}년가량의 자료가 필요해, 이 표본으로는 효과가 있다고도 없다고도 단정할 수 없다. 위험 일치 대비 차이는 전체 기간에서 0을 간신히 넘지만 2019년 이후에는 0을 포함한다.</p>
    <div class="cap">가정을 바꿨을 때의 자산 선택 효과</div>{sn}
    <div class="src">자료: 자체 계산. 대체 ETF는 VTI, VEA, VWO, IEI, IGIB, IAU, IYR, GSG이며 2008.08부터. 자산을 하나씩 뺀 전체 기간 차이는 {min(dr):+.2f}~{max(dr):+.2f}</div>
    <p>AQR 연구처럼 12개월 현금 초과수익을 신호로 쓰면 2019년 이후 차이의 부호가 바뀐다. 사전 설정에 없던 확인이며, 전체 구간은 {xs['EMEW']['lo']:+.2f}~{xs['EMEW']['hi']:+.2f}, 낙폭을 30% 넘게 줄인 위기는 금융위기 한 번이어서 같은 기준으로도 채택되지 않는다.</p>
    <div class="cap">채택 판단</div>{vt}
    <div class="src">기준은 Phase 1 결과를 계산하기 전에 정함. 고정비중 동일가중은 결과를 본 뒤 원인을 나누려고 추가한 진단이며 기준에는 쓰지 않음. 금융위기가 30%를 넘었더라도 한 번뿐이어서 판단은 같음</div>
    <h3>운용에 적용한다면</h3>
    <p>핵심 전략으로는 쓰지 않는다. 손실 한도가 엄격한 자금이라면 추세 신호보다 위험자산 비중 자체를 먼저 낮추는 편이 단순하고 비용도 적다. 다만 고정비중도 금융위기에는 {pc(-ST.loc[('금융위기', 'STEW'), 'mdd'])} 하락했으므로 긴 하락장 위험은 따로 남는다. 두 신호 정의를 고정한 채 2027년 이후 자료를 모으고, 동일가중이 15% 넘게 하락한 구간에서 고정비중보다 낙폭이 작은지 확인한 뒤 투자비중 신호로 재검토한다.</p>
    <h3>한계</h3>
    <p>2019년 이후 자료는 이미 본 뒤이므로 미관측 표본이 아니다. 추가한 2026년 7~11월 수익률은 추세 {pc(ex5['TEW'])}, 투자비중 일치 {pc(ex5['EMEW'])}, 동일가중 {pc(ex5['EW'])}이나 다섯 달로는 판단할 수 없다. ETF는 현재 남아 있는 상품을 골랐고 세금, 시장충격, 환율은 반영하지 않았다. 여러 시장의 선물을 사고파는 추세추종 전반을 평가한 결과도 아니다.</p>
    <div class="src" style="margin:0">출처: Yahoo Finance(가격, 2026.12.23 수집), FRED DTB3와 TB3MS. 참고: Moskowitz, Ooi, Pedersen(2012), Hurst, Ooi, Pedersen(2017), Babu 외(2020). 코드와 결과: github.com/haa7717/multi-asset-systematic-allocation. 코드 작성과 문장 초안에 AI 도구를 사용함</div>"""
    ps = [p1, p2, p3, p4, p5]
    return "".join(page(b, i + 1, len(ps), L, F) for i, b in enumerate(ps))


def factsheet():
    d = "2026-11-30"
    r = rd(f"rebalance_{d}", index_col=0)
    i = S[f"rebalance_{d}"]
    nm = {"SPY": "SPY 미국 주식", "EFA": "EFA 선진국 주식", "EEM": "EEM 신흥국 주식", "IEF": "IEF 미국 국채", "LQD": "LQD 회사채", "GLD": "GLD 금", "VNQ": "VNQ 리츠", "DBC": "DBC 원자재", "현금": "현금, 3개월 국채"}
    w = table(["2026.11.30 기준", "12개월<br>수익률", "모델<br>비중", "목표<br>비중", "사전 위험<br>기여"], [[nm[k], pc(x.trend_12m) if k != "현금" else "-", pc(x.weight_at_decision), pc(x.target_weight), pc(x.risk_share, 0).replace("-0%", "0%") if k != "현금" else "-"] for k, x in r.iterrows()], widths=[38, 16, 15, 15, 16])
    ks = ["TEW", "EMEW", "EW", "6040"]
    pf = table(["", "연 수익률", "변동성", "Sharpe", "최대낙폭", "연 수익률<br>19~26.06", "Sharpe<br>19~26.06", "연 수익률<br>~26.11", "Sharpe<br>~26.11"],
               [[NAMES[s], pc(P.loc[(A, s), "cagr"]), pc(P.loc[(A, s), "vol_m"]), n2(P.loc[(A, s), "sharpe"]), pc(P.loc[(A, s), "mdd_d"]), pc(P.loc[(B2, s), "cagr"]), n2(P.loc[(B2, s), "sharpe"]), pc(P.loc[(LX, s), "cagr"]), n2(P.loc[(LX, s), "sharpe"])] for s in ks], bold=(0,), widths=[25, 9.5, 8.5, 8.5, 9.5, 10.5, 9, 10.5, 9])
    t = P.loc[(A, "TEW")]
    kv = table(["항목", "내용"], [["운용 목적", "분산투자 유지, 긴 하락장의 손실 축소"], ["투자 규칙", "12개월 수익률이 양수인 ETF만 12.5%씩, 나머지는 현금"], ["리밸런싱", "월말 신호, 다음 거래일 종가 체결"], ["비용, 레버리지", "편도 10bp, 레버리지 없음"], ["위험자산 비중", f"목표 {pc(r.target_weight.iloc[:-1].sum())}, 전체 기간 평균 {pc(t.avg_exposure, 0)}"],
                                   ["사전 추정 변동성", f"{pc(i['ex_ante_vol'])} (동일가중 {pc(i['ex_ante_vol_EW'])})"], ["연 회전율", pc(t.turnover, 0)], ["통화", "미국 달러, 환헤지와 원화 환산 없음"]], cls="t kv", widths=[30, 70])
    dc = S["partial_december"]
    body = f"""<h1 style="font-size:18pt">멀티에셋 추세 포트폴리오</h1><div class="sub" style="font-size:10.5pt;margin-bottom:2.4mm">개인 연구용 가상 포트폴리오. 실제 펀드나 투자상품이 아니며 운용 실적이 없음</div>
    <div class="kpi" style="margin-bottom:3mm"><div><small>연구 판단</small><b>{S['criteria']['verdict']}</b></div><div><small>연 수익률</small><b>{pc(t.cagr)}</b></div><div><small>변동성</small><b>{pc(t.vol_m)}</b></div><div><small>Sharpe</small><b>{n2(t.sharpe)}</b></div><div><small>최대낙폭, 일별</small><b>{pc(t.mdd_d)}</b></div></div>
    <div class="cols"><div style="flex:1">{kv}</div><div style="width:88mm">{w}</div></div>
    <div class="src" style="margin-top:1.4mm">모델 비중은 11월 30일 종가 기준 모의 보유비중이며 실제 투자가 아님. 사전 위험은 11월 30일까지 63거래일 공분산으로 추정. IEF, LQD, GLD는 12개월 수익률이 음수여서 보유하지 않음. 모델상 체결일은 2026.12.01</div>
    <div class="cap">성과 <span>별도 표시가 없으면 2008.02~2026.06, 비용 차감 후</span></div>{pf}
    <div class="src">변동성과 Sharpe는 월수익률, 무위험수익률은 3개월 국채. ~26.11은 2008.02~2026.11. 12월은 끝나지 않아 제외했으며 21일까지 추세 {pc(dc['TEW'])}, 동일가중 {pc(dc['EW'])}, 60/40 {pc(dc['6040'])}</div>
    <div class="cap">누적성과와 낙폭 <span>2008.01.31~2026.06.30, 일별</span></div>{paths(7.05, 2.5)}
    <div class="src">자료: 자체 백테스트. 낙폭 그래프에서 60/40은 제외. 투자비중 일치 동일가중은 리밸런싱 때 위험자산 목표비중을 추세 포트폴리오와 같게 맞춘 비교 대상</div>
    <h3 style="margin-top:2mm">연구 판단과 주요 한계</h3>
    <p style="font-size:9pt;line-height:1.5">투자비중이 같은 동일가중보다 Sharpe가 {S['criteria']['1']['diff']:+.2f} 높지만 95% 구간이 {S['criteria']['1']['lo']:+.2f}~{S['criteria']['1']['hi']:+.2f}여서 추세의 자산 선택 효과를 확인하지 못했다. 긴 하락장에서는 비중 축소가 손실을 줄였으나, 2020년처럼 급락 뒤 빠르게 반등하면 낙폭을 막지 못하고 회복도 늦다. ETF를 사후에 골랐고 세금, 시장충격, 환율은 반영하지 않았다. 과거 모의성과는 미래 수익을 보장하지 않는다.</p>
    <div class="src" style="margin:0">가격은 Yahoo Finance(2026.12.23 수집), 금리는 FRED DTB3. 성과 기준일 2026.06.30, 비중 기준일 2026.11.30. 계산 코드: github.com/haa7717/multi-asset-systematic-allocation</div>"""
    return page(body, 1, 1, "Factsheet, 멀티에셋 자산배분 연구", "투자 권유가 아닌 개인 연구 자료")


def render(html, name, title):
    from playwright.sync_api import sync_playwright
    doc = f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{title}</title><style>{CSS}</style></head><body>{html}</body></html>'
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome") if Path("/usr/bin/google-chrome").exists() else p.chromium.launch()
        g = b.new_page()
        g.set_content(doc, wait_until="load")
        for k, v in enumerate(g.evaluate("""()=>[...document.querySelectorAll('.page')].map(p=>{const f=p.querySelector('.foot').getBoundingClientRect().top;
            const m=Math.max(...[...p.children].filter(e=>!e.classList.contains('foot')).map(e=>e.getBoundingClientRect().bottom));return Math.round((f-m)/96*25.4*10)/10})""")):
            print(f"{name} {k + 1}쪽 하단 여유 {v}mm")
        g.pdf(path=str(OUT / name), prefer_css_page_size=True, print_background=True)
        b.close()


if __name__ == "__main__":
    render(note(), "Multi_Asset_Research_Note.pdf", "멀티에셋 추세 전략 검증")
    render(factsheet(), "Multi_Asset_Factsheet.pdf", "멀티에셋 추세 포트폴리오 Factsheet")
