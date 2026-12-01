# 국내 완제의약품의 허가업체 다양성과 제조소 공유 구조

공급중단·부족 보고 연결군 비교 · ICT플랫폼학회 2026 동계학술대회

덕성여자대학교 윤효은(제1저자·발표자), 박희주, 문지훈(교신저자)

같은 성분의 약을 여러 업체가 허가받아도 제조소를 공유할 수 있다. 어떤 품목이 같은 제조소에 의존하는지 알아보기 위해 식품의약품안전처 허가자료와 등록 제조소 자료를 품목별로 연결했다. 제조소를 하나씩 또는 여러 곳 제외했을 때 남는 연결을 세고, 공급중단·부족 보고 이력이 있는 품목군과 없는 품목군을 비교했다. 이 결과를 논문과 학회 발표에 담았다. [논문](paper/논문.md) · [발표자료 PDF](visualization/학회_발표자료.pdf)

## 분석 코드와 논문 그림

| 논문 | 분석 내용과 결과 | 사용한 코드 | 표·그림 |
| --- | --- | --- | --- |
| 2.1 | 허가업체가 5곳 이상인 성분군 443개 중 76개에서 등록 제조소가 한 곳이었다. 경구 고형제 285개 규격군의 제조소 집중도(HHI) 중앙값은 0.7025였다. | [품목 선정](code/sources.py) · [집중도 계산](code/structure.py) | [표 1 · 선정 과정](results/structure/table1_selection.csv) · [그림 1 · 업체 수와 제조소 수](visualization/figures/fig01.png) |
| 2.2 | 등록 품목이 많은 제조소 13곳을 제외하자 2,145품목 중 808개가 모든 등록 연결을 잃었다. 13곳을 무작위로 제외한 1,000회 평균은 216.7개였다. | [제조소 제거 실험](code/structure.py) | [그림 2 · 제거 후 연결 상실](visualization/figures/fig02.png) |
| 2.3–2.4 | 단일 허가업체군 비율은 보고 연결군 75.7%, 미연결군 57.0%였다. 투여경로·제조소 기재율·업체 수 구간을 맞췄을 때 평균 최대 상실률 차이는 통계적으로 유의하지 않았다(p=0.234). | [공개 집계 분석](code/public_reports.py) · [층화 비교와 검정](code/reports.py) | [그림 3 · 보고 이력별 비교](visualization/figures/fig03.png) · [표 2 · 평균 최대 상실률](results/reports/table2.csv) |
| 2.5 | 부족 예상일이 가까운 품목 묶음과 한 제조소에 등록된 품목 묶음의 업체·성분 구성을 비교했다. 구성 유사도는 실제 날짜에서 0.8018, 날짜 재배치 100회 평균은 0.7680이었다. | [구간 구성과 유사도 계산](code/report_calendar.py) · [공개 집계 실행](code/public_reports.py) | [그림 4 · 업체 다양성과 동일 성분 비율](visualization/figures/fig04.png) |

등록 연결 상실은 모의실험에서 해당 품목에 등록된 제조소가 하나도 남지 않았다는 뜻이다. 보고 이력에 따른 제조소 의존성을 해석할 때는 허가업체 수와 제조소 정보의 기재 수준을 함께 고려해야 한다.

## 실행 방법

Python 3.12에서 저장소를 내려받고, `run_all.py`가 있는 폴더에서 실행한다.

```sh
python -m pip install -r requirements.txt
python run_all.py
```

단계별로 보려면 같은 환경에서 `python -m pip install ipykernel`을 실행하고 VS Code나 Jupyter에서 [연구 재현 노트북](code/연구_재현.ipynb)을 열어 위에서부터 실행한다. 전체 실행과 노트북 모두 기존 분석 함수로 표와 그림을 다시 만든다.

- [data/](data/README.md) — 사용한 데이터와 출처. 공개 실행은 품목–제조소 연결표와 보고 집계표에서 시작한다. 개별 보고의 연결 판정과 부족 예상일 재배치부터 다시 수행하려면 원자료가 필요하다.
- [code/](code/) — 전처리·분석·그림 생성 코드와 노트북. 논문에서 축약한 [보고일 기준 40개월 보충 실험](code/supplementary_windows.py)도 포함한다.
- [visualization/](visualization/) — [논문·발표 그래프 10개](visualization/figures/)와 [학회 발표자료 PDF](visualization/학회_발표자료.pdf).
- [results/](results/) — 계산한 표, 반복 실험 결과, [논문 수치와 그림 규격 검증표](results/verification.csv).
