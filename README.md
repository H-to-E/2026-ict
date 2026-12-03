# 국내 완제의약품의 허가업체 다양성과 제조소 공유 구조

같은 규격의 의약품을 여러 업체가 허가받아도 실제로는 같은 제조소를 쓸 수 있다. 이 연구는 허가업체 수와 등록 제조소 수를 비교하고, 제조소를 하나씩 제외했을 때 품목의 등록 연결이 얼마나 남는지 살펴봤다. 경구 고형제 2,145품목에서 등록 품목 수가 가장 많은 제조소 13곳을 제외하자 808품목이 모든 등록 연결을 잃었다. 투여경로·제조소 기재율·업체 수 구간을 맞추면 보고 연결군과 미연결군의 평균 최대 상실률 차이는 유의하지 않았다(p=0.234).

[논문](논문.md) · [발표 PDF](visualization/ppt/학회_발표자료.pdf) · [발표 PPTX](visualization/ppt/학회_발표자료.pptx) · [그래프](visualization/)

## 실행 방법

Python 3.12에서 다음 명령을 실행하면 2026년 11월 6일에 저장한 식약처 응답을 읽어 전처리부터 논문 표·그림 대조까지 실행한다. 수집본이 저장소에 포함되어 있어 인증키나 별도 ZIP이 필요 없다.

```sh
python -m pip install -r requirements.txt
python code/run_all.py
```

현재 식약처 자료를 새로 받아 같은 분석을 실행하려면 다음 명령을 사용한다. 공공데이터포털에서 활용 승인받은 **일반 인증키(Decoding)**를 허가정보, 묶음의약품, 공급부족 순서로 입력한다. 같은 키로 세 서비스를 승인받았다면 세 번 모두 같은 키를 입력한다.

```sh
python code/run_all.py --refresh
```

입력창이 없는 환경에서는 `MFDS_APPROVAL_KEY`, `MFDS_BUNDLE_KEY`, `MFDS_SHORTAGE_KEY`를 설정한다. 세 서비스에 공통으로 승인된 키는 `MFDS_SERVICE_KEY` 하나로 지정할 수 있다. 노트북에서는 첫 코드 셀의 `start("auto")`를 `start("live")`로 바꾸면 새로 조회한다. [전체실행 노트북](code/run_all.ipynb)

수집만 실행하거나 중단한 수집을 이어가려면 `python code/collect_full_batch.py`를 사용한다. 수집을 마친 뒤 `python code/run_all.py --use-collected`를 실행하면 방금 받은 자료로 분석한다. [연구 당시 수집 코드](code/collect_full_batch.py)

## 사용한 자료

- 식약처 API 3종에서 받은 자료를 품목기준코드로 연결했다. [허가정보](https://www.data.go.kr/data/15095677/openapi.do) · [묶음의약품](https://www.data.go.kr/data/15063908/openapi.do) · [공급부족](https://www.data.go.kr/data/15056886/openapi.do)
- 공급중단·부족 보고 884건을 다룬 실험에는 2026년 11월 1일 시행 약제 급여목록과 연구 당시의 보고 연결 판정·집계를 함께 사용했다. 두 엑셀은 저장소에 들어 있다. 부족 예상일 분석에는 별도로 식약처 공급부족 API에서 받은 보고를 사용했다. [급여목록과 연결 자료](data/raw/)
- 11월 6일 보관본에는 허가목록 428쪽, 주성분 1,256쪽, 묶음의약품 163쪽, 공급부족 8쪽의 응답 원문이 있다. 허가상세는 첫 페이지의 응답 원문과 42,711개 품목의 응답 레코드가 남아 있다. 당시 나눈 허가상세 ZIP 9개에서는 `NB_DOC_DATA`와 `PN_DOC_DATA` 두 열이 제외됐다. [연구 당시 보관본](data/archive_2026-11-06/)

전처리·결과표는 `data/results/`, 논문·발표 그림은 `visualization/`에 저장된다. 보관본으로 실행하면 논문 수치를 자동으로 대조한다. 새로 조회한 자료는 조회일에 따라 값이 달라질 수 있다.

## 논문과 코드

| 논문 | 표·그림과 주요 결과 | 분석 코드 | 그림 코드 |
| --- | --- | --- | --- |
| 2.1 제조소 집중도 | 표 1·그림 1. 허가업체가 5곳 이상인 443개 성분군 중 76개에서 제조소가 한 곳으로 관측됐다. 경구 고형제 규격군의 HHI 중앙값은 0.7025였다. | [집중도](code/analysis/experiment_1_site_concentration.py) | [그림 1](code/graphs/experiment_1_site_concentration.py) |
| 2.2 제조소 제거 | 그림 2. 상위 13곳을 제거하면 808품목이 모든 등록 연결을 잃었다. 무작위 제거 1,000회의 평균은 216.7품목이었다. | [제거 실험](code/analysis/experiment_2_site_removal.py) | [그림 2](code/graphs/experiment_2_site_removal.py) |
| 2.3 공급보고 연결군 구성 | 그림 3. 단일 허가업체 비율은 연결군 75.7%, 미연결군 57.0%였다. 연구 당시 엑셀에 저장한 연결 판정과 집계부터 재계산한다. | [보고군 구성](code/analysis/experiment_3_report_groups.py) | [그림 3](code/graphs/experiment_3_report_groups.py) |
| 2.4 보고 이력과 최대 상실률 | 표 2. 허가업체 수 구간을 맞춘 평균 최대 상실률은 95.5%와 88.5%였다(p=0.234). | [최대 상실률](code/analysis/experiment_4_max_loss.py) | 표로 제시 |
| 2.5 부족 예상일과 업체·성분 구성 | 그림 4는 업체 다양성과 동일 성분 비율을 보여 준다. 본문에 기재한 구성 유사도는 실제 날짜 0.8018, 날짜 재배치 100회 평균 0.7680이었다. | [당시 분석 코드](code/analysis/pattern_study/run_all.py) · [입력 연결](code/analysis/experiment_5_shortage_dates.py) | [그림 4](code/graphs/experiment_5_shortage_dates.py) |

논문 그림은 당시 `make_figures.py`를, 발표 그림은 당시 그래프 파일 두 개를 바탕으로 그린다. 현재 저장소의 결과표 열 이름, 저장 경로와 글꼴 설정을 연결했다. [논문 도판](code/graphs/make_figures.py) · [집중도·제거 발표 그림](code/graphs/draw_charts.py) · [공급보고 발표 그림](code/graphs/report_charts.py)

## 보충 실험과 초기 분석

보고일 기준 40개월을 추출해 제조소 일치율을 계산한 실험은 연구 중 수행한 보충 분석이다. 최종 논문 2.5절은 부족 예상일을 기준으로 30일씩 묶어 비교한다. [월별 보충 실험](code/analysis/supplementary_monthly_sites.py)

초기 수탁업체 탐색에는 규격 표본 노트북과 보고 연결 노트북을 사용했다. 첫 셀에 각 노트북이 읽는 원래 파일과 열을 적었다. 이 두 노트북은 논문 전체실행에 포함하지 않는다. [규격 표본](code/analysis/spec_analysis.ipynb) · [보고 연결](code/analysis/main_analysis.ipynb)
