"""PDF, 엑셀, README의 핵심 수치가 results/phase1과 같은지 확인한다. pdftotext가 필요하다."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mas.strategies import NAMES  # noqa: E402

RES = ROOT / "results/phase1"
S = json.loads((RES / "summary.json").read_text(encoding="utf-8"))
P = pd.read_csv(RES / "performance.csv", encoding="utf-8-sig").set_index(["period", "strategy"])
text = lambda f: re.sub(r"\s+", " ", subprocess.run(["pdftotext", "-layout", str(ROOT / "reports" / f), "-"], capture_output=True, text=True, check=True).stdout)
docs = {"Research Note": text("Multi_Asset_Research_Note.pdf"), "Factsheet": text("Multi_Asset_Factsheet.pdf"), "README": re.sub(r"[|*\s]+", " ", (ROOT / "README.md").read_text(encoding="utf-8"))}
wb = load_workbook(ROOT / "reports/Multi_Asset_Performance_Workbook.xlsx", data_only=True)["Summary"]
xl = {r[0]: r[1:] for r in wb.iter_rows(min_row=10, max_row=20, values_only=True)}
bad = n = 0


def ok(where, what, cond):
    global bad, n
    n += 1
    if not cond:
        bad += 1
        print("불일치", where, what)


for s in ("TEW", "EMEW", "EW", "6040"):
    a = P.loc[("전체", s)]
    row = f"{a.cagr:.1%} {a.vol_m:.1%} {a.sharpe:.2f} {a.mdd_d:.1%}"
    for d, t in docs.items():
        ok(d, NAMES[s], f"{NAMES[s]} {row}" in t)
    for v, w in zip(xl[NAMES[s]], (a.cagr, a.vol_m, a.sharpe, a.mdd_d, a.avg_exposure, a.turnover, P.loc[("2019-2026", s), "sharpe"])):
        ok("Workbook", NAMES[s], v is not None and abs(v - w) < 1e-9)
c = S["criteria"]["1"]
for d, t in docs.items():
    ok(d, "판단", S["criteria"]["verdict"] in t)
    ok(d, "자산 선택 효과", all(f"{c[k]:+.2f}" in t for k in ("diff", "lo", "hi")))
ok("Workbook", "판단", wb["B4"].value == S["criteria"]["verdict"])
for k in ("B5", "B6"):
    q = wb[k].value.split()
    ok("Workbook", k, q[0] == q[2])
r = pd.read_csv(RES / "rebalance_2026-11-30.csv", encoding="utf-8-sig", index_col=0)
for t in r.index[:-1]:
    ok("Factsheet", t, f"{r.trend_12m[t]:.1%} {r.weight_at_decision[t]:.1%} {r.target_weight[t]:.1%}" in docs["Factsheet"])
    ok("Research Note", t, f"{t} {r.trend_12m[t]:.1%} {r.vol_63d[t]:.1%} {r.weight_pre_trade[t]:.1%} {r.target_weight[t]:.1%}" in docs["Research Note"])
print(f"수치 대조 {n}건, 불일치 {bad}건")
sys.exit(bad > 0)
