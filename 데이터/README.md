# 연구 데이터

`입력/`에는 공개용 품목 연결표와 공급 보고 집계표가 있다. `결과/`에는 분석 코드가 실험별로 다시 계산한 표가 저장된다.

| 실험 | 입력 파일 | 분석 단위 |
| --- | --- | --- |
| 1–2. 제조소 집중도와 제거 | [registry_links.csv](입력/registry_links.csv), [selection_counts.json](입력/selection_counts.json) | 품목 31,205개의 업체·성분군·규격군·제조소 연결과 선정 단계별 건수. 동일한 업체나 제조소에는 같은 기호를 썼다. |
| 3. 보고군 구성 | [figure3_counts.csv](입력/figure3_counts.csv) | 연결군·미연결군의 전체 품목군, 복수업체군, 공유 관측군, 제조소 기재 품목 수 |
| 4. 최대 상실률 | [group_counts.csv](입력/group_counts.csv) | 품목군별 허가업체 수, 제조소가 관측된 품목 수, 한 제조소를 제외할 때 모든 연결을 잃는 최대 품목 수 |
| 5. 부족 예상일 | [window_counts.csv](입력/window_counts.csv), [window_profiles.csv](입력/window_profiles.csv), [factory_profiles.csv](입력/factory_profiles.csv), [calendar_counts.json](입력/calendar_counts.json) | 실제 날짜와 재배치 100회에 대한 구간별 집계, 제조소별 업체·성분 구성, 기간 선정 건수 |
| 6. 월별 제조소 일치율 | [month_counts.csv](입력/month_counts.csv) | 달력월과 월초부터 30일간의 품목·제조소·일치 품목쌍 수 |

## 출처

- 식품의약품안전처의 2026년 11월 6일 수집본을 사용해 품목기준코드로 허가·제조소 자료를 연결했다. [의약품 제품 허가정보](https://www.data.go.kr/data/15095677/openapi.do) · [묶음의약품정보서비스](https://www.data.go.kr/data/15063908/openapi.do)
- 공급 보고 연결군 분류에는 의약품안전나라 공급중단·부족 보고 884건에 대한 연구 제공 연결 집계표와 보건복지부의 2026년 11월 1일 시행 「약제 급여 목록 및 급여 상한금액표」를 사용했다.
- 부족 예상일 및 월별 보충 실험에는 별도로 수집한 공급부족 보고 775건을 사용했다. [식품의약품안전처 의약품공급부족 정보](https://www.data.go.kr/data/15056886/openapi.do)

공개 코드로 품목 연결에서 제조소 제거를 다시 실행하고, 집계표에서 보고군 비교와 날짜별 구성 유사도를 다시 계산할 수 있다. 개별 보고의 보험코드를 대조하거나 개별 품목의 날짜를 새로 섞으려면 연구 원자료가 필요하다. [원자료 전처리 코드](../코드/분석/전처리/)
