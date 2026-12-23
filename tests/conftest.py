import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(scope="session")
def cfg():
    return json.loads((ROOT / "config/phase1.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def market(cfg):
    """가상 시장. 실제 자료 없이 계산 로직만 검증한다."""
    rng = np.random.default_rng(7)
    cols = cfg["universe"] + ["AGG"]
    d = pd.bdate_range("2006-12-29", "2011-03-15")
    vol = np.array([.18, .19, .25, .07, .08, .17, .24, .2, .05]) / 252**.5
    corr = np.full((9, 9), .3) + .7 * np.eye(9)
    r = rng.multivariate_normal(np.full(9, .0002), corr * np.outer(vol, vol), len(d))
    close = pd.DataFrame(100 * np.cumprod(1 + r, axis=0), d, cols)
    opn = close.shift(1).fillna(close) * (1 + rng.normal(0, .002, close.shape))
    rate = pd.Series(4.0 + rng.normal(0, .02, len(d)).cumsum(), d)
    return close, opn, rate
