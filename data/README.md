# 자료

| 자료 | 위치 | 공개 여부 |
|---|---|---|
| FRED DTB3, TB3MS | `data/rates` | 포함. 백테스트는 이 CSV를 사용(가격 zip의 금리 내려받기는 실패). 연방준비제도 H.15, FRED에서 2026-12-24에 내려받음 |
| ETF 18종 일별 가격 | `data_private/multi_asset_raw_data.zip` | 미포함. Yahoo Finance 이용약관에 따라 재배포하지 않음 |

`python scripts/download_data.py`로 가격을 받아 위 위치에 두면 된다. 파일 형식은 종목별 CSV(Date, Open, High, Low, Close, Adj Close, Volume, Dividends, Stock Splits)이다. 이번 결과에 쓴 파일의 기간, 행 수, SHA-256은 `results/phase1/data_quality.csv`에 있다.

조정 종가는 새 배당이 생길 때마다 과거 값이 바뀌므로 나중에 받은 파일의 해시는 다를 수 있다. 수익률은 거의 같으며, 2026년 8월 자료로 계산한 Phase 0 지표와의 차이는 0.00001 미만이었다.

수집 당시 2026-12-22는 종가가 비어 있어 2026-12-21까지 사용했다.
