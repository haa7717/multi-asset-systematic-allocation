"""Phase 0 Notebook의 함수를 그대로 실행한 값과 옮긴 코드의 값을 비교한다."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from mas.phase0 import phase0_metrics, run_phase0

NB = next(Path(__file__).resolve().parents[1].rglob("01_multi_asset_systematic_phase0.ipynb"))


def _function(name):
    for c in json.loads(NB.read_text(encoding="utf-8"))["cells"]:
        s = "".join(c["source"])
        if c["cell_type"] == "code" and f"def {name}" in s:
            ns = {"np": np, "pd": pd, "CASH_RETURN": 0.0}
            exec(s, ns)
            return ns[name]
    raise LookupError(name)


def test_port_matches_notebook(cfg, market):
    close = market[0][cfg["universe"]]
    net, turn = run_phase0(close, end="2011-03-31")
    p = close.loc["2007-01-01":]
    mp = p.resample("ME").last()
    vol = (p.pct_change().rolling(63).std() * np.sqrt(252)).resample("ME").last()
    sig = (mp.pct_change(12) > 0).astype(float)
    w = (sig * (1 / vol).div((1 / vol).sum(axis=1), axis=0)).loc["2008-01-31":]
    r = _function("run_monthly_backtest")(w, 1 - w.sum(axis=1), mp.pct_change(), .001)
    np.testing.assert_allclose(net["Trend + Inverse Volatility"], r["net_return"].dropna(), atol=1e-14)
    np.testing.assert_allclose(turn["Trend + Inverse Volatility"], r["turnover"], atol=1e-14)
    m = _function("calculate_performance_metrics")(net["Equal Weight"])
    got = phase0_metrics(net).loc["Equal Weight"]
    for k in got.index:
        assert abs(got[k] - m[k]) < 1e-12
