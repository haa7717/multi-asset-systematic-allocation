"""Phase 1 원자료 다운로드.

Colab 또는 로컬에서 실행하면 multi_asset_raw_data.zip 하나를 만든다.
  pip install -U yfinance pandas requests
  python download_data.py

가격은 조정하지 않은 OHLC, 조정 종가, 배당, 분할을 함께 받는다.
가격 원자료는 Yahoo Finance 이용약관에 따라 저장소에 올리지 않는다.
"""
import hashlib
import io
import json
import time
import zipfile
from datetime import datetime, timezone

import pandas as pd
import requests
import yfinance as yf

START = "2005-12-01"
END = "2026-12-23"  # yfinance의 end는 포함되지 않으므로 마지막 자료는 2026-12-22
CORE = ["SPY", "EFA", "EEM", "IEF", "LQD", "GLD", "VNQ", "DBC"]
BENCHMARK = ["AGG", "BIL"]  # 60/40의 채권, 현금 수익률 교차 확인
ALTERNATE = ["VTI", "VEA", "VWO", "IEI", "IGIB", "IAU", "IYR", "GSG"]  # 유니버스 교체 검증
FRED = ["DTB3", "TB3MS"]
FIELDS = ["Open", "High", "Low", "Close", "Adj Close", "Volume", "Dividends", "Stock Splits"]
OUT = "multi_asset_raw_data.zip"


def fetch_ticker(ticker, tries=4):
    for k in range(tries):
        try:
            df = yf.download(ticker, start=START, end=END, interval="1d", auto_adjust=False,
                             actions=True, progress=False, threads=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if len(df):
                df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
                df.index.name = "Date"
                for f in ("Dividends", "Stock Splits"):
                    if f not in df:
                        df[f] = 0.0
                return df[FIELDS]
        except Exception as e:
            print(ticker, "재시도", k + 1, repr(e)[:120])
        time.sleep(3 * (k + 1))
    return None


def fetch_fred(series, tries=4):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd=2005-12-01"
    for k in range(tries):
        try:
            r = requests.get(url, timeout=40, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            pd.read_csv(io.StringIO(r.text))
            return r.text
        except Exception as e:
            print(series, "재시도", k + 1, repr(e)[:120])
            time.sleep(3 * (k + 1))
    return None


def main():
    files, failed = {}, []
    for t in CORE + BENCHMARK + ALTERNATE:
        df = fetch_ticker(t)
        if df is None:
            failed.append(t)
            continue
        files[f"prices/{t}.csv"] = df.to_csv()
        print(t, df.index[0].date(), df.index[-1].date(), len(df))
    for s in FRED:
        text = fetch_fred(s)
        if text is None:
            failed.append(s)
            continue
        files[f"rates/{s}.csv"] = text
        print(s, "완료")
    manifest = {
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "start": START, "end_exclusive": END, "failed": failed,
        "versions": {"yfinance": yf.__version__, "pandas": pd.__version__},
        "sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()},
    }
    files["manifest.json"] = json.dumps(manifest, indent=2)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    print("\n저장:", OUT, "| 실패:", failed or "없음")
    try:
        from google.colab import files as colab
        colab.download(OUT)
    except ImportError:
        pass


if __name__ == "__main__":
    main()
