"""원자료 읽기, 품질 점검, 현금 수익률 환산."""
import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd


def read_fred(path_or_buffer, name):
    s = pd.read_csv(path_or_buffer, na_values=".")
    return pd.Series(s.iloc[:, 1].astype(float).values, index=pd.to_datetime(s.iloc[:, 0]), name=name)


def load_raw(path, rate_dir=None):
    """download_data.py가 만든 zip을 읽는다. 반환: (종목별 OHLC dict, 금리 dict, manifest).

    실제로 읽은 금리의 출처와 SHA-256을 manifest["rate_used"]에 남긴다.
    zip 안에 금리가 없으면 rate_dir(기본값: 저장소의 data/rates)의 FRED CSV를 읽는다.
    """
    prices, rates, manifest, used = {}, {}, {}, {}
    with zipfile.ZipFile(Path(path)) as z:
        for n in z.namelist():
            text = z.read(n).decode()
            if n.startswith("prices/"):
                prices[Path(n).stem] = pd.read_csv(io.StringIO(text), index_col=0, parse_dates=True)
            elif n.startswith("rates/"):
                rates[Path(n).stem] = read_fred(io.StringIO(text), Path(n).stem)
                used[Path(n).stem] = {"source": f"zip:{n}", "sha256": hashlib.sha256(text.encode()).hexdigest()}
            elif n == "manifest.json":
                manifest = json.loads(text)
    for k in ("DTB3", "TB3MS"):
        f = Path(rate_dir or Path(__file__).resolve().parents[2] / "data/rates") / f"{k}.csv"
        if k not in rates and f.exists():
            raw = f.read_bytes()
            rates[k] = read_fred(io.BytesIO(raw), k)
            used[k] = {"source": f"csv:data/rates/{k}.csv", "sha256": hashlib.sha256(raw).hexdigest()}
    manifest["rate_used"] = used
    return prices, rates, manifest


def build_panel(prices, tickers, max_gap=2):
    """조정 종가와 조정 시가 패널. 짧은 결측은 직전 가격으로 평가하고 목록을 남긴다.

    보간하지 않으므로 미래 가격을 쓰지 않는다. max_gap을 넘는 결측은 오류로 처리한다.
    """
    close = pd.DataFrame({t: prices[t]["Adj Close"] for t in tickers}).sort_index()
    factor = pd.DataFrame({t: prices[t]["Adj Close"] / prices[t]["Close"] for t in tickers}).sort_index()
    opn = pd.DataFrame({t: prices[t]["Open"] for t in tickers}).sort_index() * factor
    if close.index.has_duplicates:
        raise ValueError("중복된 날짜가 있음")
    close = close.loc[close.dropna(how="any").index[0]:]
    close = close.loc[:close.dropna(how="all").index[-1]]  # 모든 종목이 빈 마지막 행은 제외
    opn = opn.loc[close.index]
    if (close <= 0).any().any():
        raise ValueError("0 이하의 가격이 있음")
    missing = [(t, d) for t in tickers for d in close.index[close[t].isna()]]
    filled = close.ffill(limit=max_gap)
    if filled.isna().any().any():
        raise ValueError(f"{max_gap}일을 넘는 가격 결측이 있음")
    opn = opn.where(opn > 0).where(close.notna())
    opn = opn.fillna(filled.shift(1)).fillna(filled)
    return filled, opn, pd.DataFrame(missing, columns=["ticker", "date"])


def bill_returns(discount_pct, dates, bill_days=91, max_stale_days=7, extra_lag=0):
    """3개월 국채 할인율(연 %, 360일)을 거래일별 보유수익률로 환산한다.

    날짜 d의 수익률은 직전 거래일까지 관측된 금리와 두 거래일 사이의 달력일수로 계산한다.
    H.15는 관측일 다음 영업일 16:15(미국 동부)에 게시되므로 관측일과 공개일이 다르다.
    extra_lag는 금리를 그만큼 더 이전 거래일의 관측값으로 바꾸는 보수적 가정이다.
    """
    q = discount_pct.dropna().sort_index()
    out = np.zeros(len(dates))
    pos = q.index.searchsorted(dates, side="right") - 1
    for i in range(1, len(dates)):
        j = max(i - 1 - extra_lag, 0)
        k = pos[j]
        if k < 0 or (dates[j] - q.index[k]).days > max_stale_days:
            raise ValueError(f"{dates[j].date()} 기준 사용할 수 있는 금리가 없음")
        price = 1.0 - q.iloc[k] / 100.0 * bill_days / 360.0
        out[i] = (1.0 / price) ** ((dates[i] - dates[i - 1]).days / bill_days) - 1.0
    return pd.Series(out, index=dates, name="cash")


def month_end_dates(dates):
    """완료된 달의 실제 마지막 거래일. 마지막 달은 다음 달 자료가 있어야 완료로 본다."""
    d = pd.Series(dates, index=dates)
    last = d.groupby([dates.year, dates.month]).last()
    return pd.DatetimeIndex(last.values[:-1])
