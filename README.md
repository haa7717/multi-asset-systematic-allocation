# 멀티에셋 추세 전략 검증

미국 상장 ETF 8종에 12개월 추세 신호를 적용한 자산배분 전략이 단순한 위험 축소를 넘는 효과를 내는지 검증한 개인 연구다. 실제 운용 실적이나 투자 권유가 아니다.

**판단: 미채택.** 리밸런싱 때마다 위험자산 목표비중을 똑같이 맞춘 동일가중과 비교하면 Sharpe 차이는 +0.05(95% 구간 -0.11 ~ +0.22)다. 낙폭 축소는 대부분 투자비중에서 나왔다.

[Research Note](reports/Multi_Asset_Research_Note.pdf) | [Factsheet](reports/Multi_Asset_Factsheet.pdf) | [Performance Workbook](reports/Multi_Asset_Performance_Workbook.xlsx) | [계산 방법](docs/METHODOLOGY.md) | [검증 기록](docs/TEST_RECORD.md) | [변경 이력](CHANGELOG.md)

## 결과

![최대낙폭 분해](reports/figures/drawdown_decomposition.png)

![누적성과와 낙폭](reports/figures/performance_and_drawdown.png)

2008.02 ~ 2026.06, 비용 차감 후. 오른쪽 세 열은 2019.01 ~ 2026.06.

| 포트폴리오 | 연 수익률 | 변동성 | Sharpe | 최대낙폭 | 위험자산 | 연 수익률 | Sharpe | 최대낙폭 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **추세+동일가중** | 4.9% | 6.8% | 0.53 | -16.9% | 67% | 7.5% | 0.70 | -16.9% |
| 투자비중 일치 동일가중 | 4.6% | 7.0% | 0.48 | -17.8% | 67% | 7.8% | 0.73 | -17.8% |
| 위험 일치 동일가중 | 3.9% | 6.9% | 0.39 | -16.3% | 68% | 7.2% | 0.64 | -16.3% |
| 고정비중 동일가중 | 4.8% | 7.8% | 0.46 | -28.2% | 67% | 7.9% | 0.69 | -15.5% |
| 동일가중 | 6.2% | 11.6% | 0.46 | -39.8% | 100% | 10.3% | 0.69 | -22.8% |
| 역변동성 | 5.2% | 8.6% | 0.47 | -26.4% | 100% | 7.3% | 0.52 | -19.7% |
| 추세+역변동성 | 4.6% | 5.5% | 0.59 | -15.1% | 71% | 6.3% | 0.62 | -15.1% |
| 목표 변동성 동일가중 | 4.2% | 7.7% | 0.39 | -22.8% | 80% | 7.5% | 0.56 | -22.8% |
| 위험 균등배분 | 4.7% | 7.4% | 0.46 | -18.9% | 100% | 5.7% | 0.38 | -18.9% |
| 60/40 | 8.3% | 10.1% | 0.71 | -33.8% | 100% | 11.3% | 0.77 | -21.5% |
| SPY 단순 보유 | 11.6% | 15.7% | 0.69 | -51.5% | 100% | 17.4% | 0.89 | -33.7% |

Sharpe는 3개월 국채를 뺀 월 초과수익률, 최대낙폭은 일별 NAV 기준이다. 고정비중 동일가중은 사후 평균 비중을 쓴 진단용이다.

| 동일가중에서 추세 전략까지 | Sharpe | 최대낙폭 | Sharpe, 2019~ | 최대낙폭, 2019~ |
|---|---:|---:|---:|---:|
| 평균 투자비중 축소 | +0.00 | +11.7%p | +0.00 | +7.3%p |
| 투자비중 시점 조절 | +0.02 | +10.3%p | +0.04 | -2.4%p |
| 추세 기반 자산 선택 | +0.05 | +0.9%p | -0.03 | +0.9%p |
| 합계 | +0.07 | +22.9%p | +0.01 | +5.9%p |

- 비중 조절은 2008년과 2022년처럼 긴 하락장에서 도움이 됐고 2009년과 2020년의 빠른 반등에서는 손해였다.
- 신호를 12개월 현금 초과수익으로 바꾸면 자산 선택 효과가 +0.09로 커지지만 95% 구간은 -0.09 ~ +0.28로 0을 포함한다. 사전 설정에 없던 추가 확인이다.
- 2019년 이후 결과는 Phase 0에서 이미 본 자료다. 독립된 표본 외 검증이 아니다.

## 구조

```
config/phase1.json        기간, 비용, 목표 변동성, 민감도, 위기 구간
src/mas/data.py           원자료 읽기, 결측 점검, 국채 할인율 환산
src/mas/strategies.py     신호, 공분산, 포트폴리오별 목표비중
src/mas/engine.py         체결, 비용, 일별 NAV
src/mas/metrics.py        성과지표, 낙폭, 상승과 하락 참여율
src/mas/attribution.py    성과 기여도, 위험 기여도
src/mas/stats.py          짝지은 블록 부트스트랩, HAC 표준오차
src/mas/phase0.py         Phase 0 엔진 재현
src/mas/pipeline.py       results/phase1의 모든 표 생성
scripts/                  다운로드, 백테스트, 검증, 보고서, 엑셀
tests/                    가상 자료 단위 테스트
archive/phase0/           2026년 8월 연구와 12월 20일 보고서 원본
archive/execution_timing_2026-09/  9월 실행 시점 비교 결과
```

## 실행

Python 3.13, 라이브러리 버전은 `requirements.txt`에 고정했다.

```bash
pip install -r requirements.txt
python -m pytest -q                       # 가격 자료 없이 실행 가능
python scripts/download_data.py           # multi_asset_raw_data.zip 생성
mkdir -p data_private && mv multi_asset_raw_data.zip data_private/
python scripts/run_backtest.py            # results/phase1 생성
python scripts/verify_real_data.py        # 실제 자료 검증
python scripts/build_reports.py           # PDF, Chrome과 Noto Sans CJK KR 필요
python scripts/build_workbook.py          # 엑셀. 수식 값은 엑셀에서 열면 계산됨
```

PDF와 엑셀은 `results/phase1`의 표만 읽는다. 가격 원자료 없이도 저장된 결과에서 보고서를 다시 만들 수 있다.

## 자료와 라이브러리

- 가격: Yahoo Finance, 2026-12-23 수집. 이용약관에 따라 원자료는 올리지 않고 다운로드 코드와 SHA-256을 제공한다. [자료 설명](data/README.md)
- 금리: FRED [DTB3](https://fred.stlouisfed.org/series/DTB3), [TB3MS](https://fred.stlouisfed.org/series/TB3MS)
- 엔진, 성과 분해, 부트스트랩은 직접 구현했다. [QuantStats](https://github.com/ranaroussi/quantstats)(Apache-2.0)는 성과지표, [Riskfolio-Lib](https://github.com/dcajasn/Riskfolio-Lib)(BSD-3-Clause)은 위험 균등배분 비중을 대조하는 데만 썼다.
- 코드 작성과 문장 초안에 AI 도구를 사용했다.

## 참고 연구

- Moskowitz, Ooi, Pedersen (2012), [Time Series Momentum](https://www.aqr.com/insights/research/journal-article/time-series-momentum)
- Hurst, Ooi, Pedersen (2017), [A Century of Evidence on Trend-Following Investing](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing)
- Babu 외 (2020), [You Can't Always Trend When You Want](https://www.aqr.com/Insights/Research/Journal-Article/You-Cant-Always-Trend-When-You-Want)

위 연구는 여러 시장의 선물을 매수하고 매도한다. 이 프로젝트는 ETF 매수와 현금만 쓰므로 결과를 직접 비교할 수 없다.
