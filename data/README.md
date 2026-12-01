# 자료 출처와 공개 입력

허가·제조 분석은 2026년 11월 6일에 수집한 식품의약품안전처의 완제의약품 허가정보와 묶음의약품정보를 사용했다. 품목기준코드로 두 자료를 대조하고 허가상태, 수출 표기, 경구 고형제 규격, 등록 제조소 관측 여부를 검사했다. 원 CSV별 열과 변환 규칙은 [허가자료 처리 코드](../code/sources.py)에서 볼 수 있다. [의약품 제품 허가정보](https://www.data.go.kr/data/15095677/openapi.do) · [묶음의약품정보서비스](https://www.data.go.kr/data/15063908/openapi.do)

공급 보고 이력 분석은 의약품안전나라 공급중단·부족 보고 884건을 대상으로 한 연구 제공 연결 집계표와 보건복지부의 2026년 11월 1일 시행 「약제 급여 목록 및 급여 상한금액표」를 사용했다. 부족 예상일 분석에는 별도로 수집한 식품의약품안전처 공급부족 보고 775건을 사용했다. [의약품공급부족 정보](https://www.data.go.kr/data/15056886/openapi.do)

| 공개 입력 | 행의 의미와 사용 방법 |
| --- | --- |
| `source/registry_links.csv.gz` | 한 행은 정상·국내용 허가 품목 한 개다. 총 31,205행이다. 품목, 업체, 성분군, 경구 고형제 규격군, 제조소를 일관된 기호로 치환했다. 빈 제조소 값은 제조소 미관측이며, 복수 제조소는 ` \| `로 구분한다. 같은 원래 값은 같은 기호를 쓰므로 제조소 공유와 제거 결과를 다시 계산할 수 있다. |
| `source/selection_counts.json` | 완제의약품 42,711개에서 시작한 선정 단계별 건수 및 제외 사유다. |
| `source/manifest.json` | 원 수집본 4종과 분석용 열 추출본의 행 수·SHA-256이다. 원자료 보유자가 동일 수집본을 확인할 때 사용한다. |
| `reports/figure3_counts.csv` | 보고 연결·미연결 두 집단의 전체 군, 복수업체군, 공유 관측군, 제조소 기재 품목 수와 품목 수다. |
| `reports/group_counts.csv.gz` | 기본 분석 및 부분일치 제외 분석의 품목군별 집계다. `n`은 품목 수, `h`는 업체 수, `obs`와 `obs_h`는 제조소를 확인한 품목·업체 수다. `max_full`은 제조소 한 곳 제거 시 모든 연결을 잃는 최대 품목 수다. |
| `reports/window_counts.csv`, `factory_profiles.csv` | 분석 조건별 보고 구간과 단일 제조소 묶음의 크기·특성이다. `holder_spread`는 (업체 수 − 1)/(품목 수 − 1), `ingredient_repeat`는 성분이 같은 품목쌍의 비율이다. |
| `reports/window_profiles.csv.gz` | 한 행은 한 구간의 집계다. `iteration=0`은 관측일, 1~100은 같은 연도·분기 및 정보 확인 조건에서 날짜를 섞은 각 시행이다. 이 파일에는 거리·유사도·p값이 없으며 공개 코드가 이 값을 계산한다. |
| `reports/calendar_counts.json` | 날짜 조건별 포함·제외 건수와 고유 품목 수다. |
| `reports/month_counts.csv` | 달력월 및 월초 시작 30일에 대해 중복 품목을 정리한 보고·품목·제조소 수와 같은 제조소 품목쌍 수다. |

## 원자료를 보유한 경우

허가 목록, 성분, 묶음의약품, 허가 상세 CSV를 보유하면 저장소 루트에서 `python code/sources.py --project-from 원본CSV폴더`를 실행해 품목표를 만들 수 있다. `code/sources.py`의 `SOURCE_COLUMNS`에 원본 파일명과 필요한 열이 있다. 이후 `python code/structure.py`가 이 품목표를 사용한다.

연구 제공 원본의 개별 연결 검토까지 보유한 경우에는 `data/reports/`에 `공급보고_연결집계.xlsx`, `급여목록_20261101.xlsx`, `shortage_reports.csv`를 두고 `python code/reports.py`를 실행한다. 이 명령은 보고 연결군을 만들고, 품목별 최초 부족 예상일을 선정하고, 날짜를 새로 섞는다. `python code/supplementary_windows.py`는 개별 보고에서 월별 보충 실험을 실행한다. 이 경로의 결과는 로컬에 보관한다. 일반 공개 재현은 저장소 루트에서 `python run_all.py`로 실행한다.
