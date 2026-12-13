---
date: 2026-12-11 10:00:00 +0900
title: "DuckDB는 pandas를 어디까지 대체할 수 있을까: 직접 잰 수치로 나눠 보는 역할과 함께 쓰는 법"
category: database
excerpt: "DuckDB와 pandas가 Parquet 파일을 읽고 집계하는 방식이 어떻게 다른지, 그 차이가 시간과 메모리에서 어디서 나오는지를 Mac mini M4(RAM 16GB) 한 대에서 직접 잰 수치로 나눠 봅니다. 메모리 한도를 낮췄을 때 DuckDB가 디스크로 넘겨 처리하는 모습, DuckDB로 옮기기 좋은 일과 pandas에 남겨 둘 일, 둘을 함께 쓰는 코드와 DuckDB 2.0으로 옮기기 전에 확인할 것을 공식 문서에 근거해 정리합니다."
last_modified_at: 2026-12-13
image: /assets/img/og/duckdb-vs-pandas.png
---

쇼핑몰의 이벤트 로그를 분석한다고 생각해 봅시다. 하루치 로그가 Parquet 파일로 쌓이고, 노트북에서 `pd.read_parquet()`로 파일을 읽어 이벤트 종류별 건수와 매출 합계를 냅니다. 처음에는 잘 돕니다. 몇 주가 지나 파일이 늘자 읽는 데만 한참 걸리고, 노트북 메모리가 모자라 커널이 죽습니다. 이때 “DuckDB로 바꾸면 훨씬 빠르고 메모리도 덜 쓴다”는 말을 듣습니다. 그렇다면 pandas 코드를 전부 SQL로 옮겨야 할까요?

두 도구는 같은 자리를 놓고 경쟁하는 것처럼 보이지만 하는 일이 조금 다릅니다. 이 글에서 **pandas**는 표 형태의 데이터를 파이썬 프로세스의 메모리에 올려 놓고 다루는 라이브러리를 가리킵니다. **DuckDB**는 파이썬 프로세스 안에서 함께 도는(in-process) 분석용 SQL 데이터베이스입니다.[^duckdb200] pandas는 데이터를 먼저 메모리에 올린 뒤 그 위에서 계산하고, DuckDB는 SQL 질의를 받아 파일에서 필요한 부분만 읽어 결과를 만듭니다. 그래서 “어느 쪽이 빠른가”보다 “어떤 일을 어느 쪽에 맡길까”를 묻는 편이 실제 선택에 가깝습니다.

**이 글에서 알 수 있는 것**

- pandas와 DuckDB가 Parquet 파일을 읽고 집계하는 방식의 차이
- 같은 집계에서 시간과 메모리 차이가 어디서 나오는지(읽는 열, 필터, 집계 엔진, 스레드)
- pandas도 `columns=`와 `filters=`로 읽는 양을 줄일 수 있다는 점과 그 효과
- 메모리 한도를 낮췄을 때 DuckDB가 디스크로 넘겨(spill) 처리하는 모습과 그 한계
- DuckDB로 옮기기 좋은 일, pandas에 남겨 둘 일, 둘을 함께 쓰는 코드
- DuckDB 2.0과 pandas 3으로 옮기기 전에 확인할 것

이 글의 문서 조사와 측정 기준일은 2026년 12월 11일입니다. 버전은 이날 PyPI의 최신 안정판인 DuckDB 2.0.1, pandas 3.1.2, pyarrow 26.0.1입니다.[^pypi] 측정은 Mac mini M4(RAM 16GB) 한 대에서 합성 데이터로 했으므로, 수치는 이 조건에서 나온 값으로만 읽어야 합니다. Polars나 Spark 같은 다른 도구는 다루지 않습니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

| 용어 | 쉬운 설명 |
| --- | --- |
| DataFrame | 행과 열로 된 표를 파이썬에서 다루는 객체입니다. pandas의 기본 자료구조입니다. |
| 인메모리(in-memory) | 데이터를 디스크가 아니라 메모리(RAM)에 올려 놓고 처리한다는 뜻입니다. pandas는 인메모리 분석용 자료구조를 제공합니다.[^pd-scale] |
| in-process 데이터베이스 | 따로 서버를 띄우지 않고 애플리케이션 프로세스 안에서 라이브러리처럼 도는 데이터베이스입니다. DuckDB가 처음부터 이 방식이었습니다.[^duckdb200] |
| 컬럼형 저장 | 데이터를 행 단위가 아니라 열 단위로 모아 저장하는 방식입니다. 필요한 열만 골라 읽기 좋습니다. |
| Parquet | 압축된 컬럼형 파일 형식입니다.[^parquet] 열마다 최솟값·최댓값 같은 기본 통계를 함께 담을 수 있습니다.[^perf-import] |
| 행 그룹(row group) | Parquet 파일 안에서 행을 일정 개수씩 묶은 덩어리입니다. 통계도 행 그룹마다 따로 기록됩니다.[^parquet-tips] |
| projection pushdown | 질의에 필요한 열만 파일에서 읽는 최적화입니다. 열을 고르는 일(projection)을 파일 읽기 단계로 내려보낸다는 뜻입니다.[^parquet] |
| filter pushdown | `WHERE` 조건을 파일 읽기 단계로 내려보내, 조건에 맞을 수 없는 부분은 아예 읽지 않는 최적화입니다. DuckDB 문서에서는 predicate pushdown이라는 말도 씁니다.[^parquet][^parquet-tips] |
| zonemap | 데이터 덩어리마다 열의 최솟값과 최댓값을 적어 둔 정보로, min-max 인덱스라고도 합니다. 조건에 맞는 값이 없는 덩어리를 건너뛰는 데 씁니다.[^indexes][^parquet] |
| 스레드(thread) | 한 프로세스 안에서 동시에 일하는 실행 단위입니다. 스레드가 여럿이면 CPU 코어 여러 개를 함께 쓸 수 있습니다. |
| spill | 메모리 한도에 닿았을 때 중간 결과 일부를 디스크의 임시 파일로 넘겨 계속 처리하는 것입니다.[^perf-howto] |
| replacement scan | DuckDB SQL에 적은 테이블 이름이 데이터베이스에 없을 때, 같은 이름의 파이썬 변수(DataFrame 등)를 읽는 함수로 바꿔 끼우는 기능입니다.[^py-pandas] |
| Apache Arrow | 컬럼형 데이터를 메모리에 올려 두는 표준 형식입니다. pyarrow는 그 파이썬 라이브러리입니다. |
| RSS(Resident Set Size) | 프로세스가 실제로 차지한 물리 메모리 크기입니다. 이 글의 “최대 RSS”는 실행 중 가장 컸던 값입니다. |

## 2. pandas와 DuckDB는 데이터를 어떻게 다르게 다룰까요

### 작은 예로 보는 차이

열이 6개인 이벤트 로그 파일이 있다고 가정해 봅시다. 열은 시각(`ts`), 사용자 번호(`user_id`), 이벤트 종류(`event`), 국가(`country`), 금액(`amount`), 수량(`qty`)입니다. 이벤트 종류별로 건수, 금액 합계, 평균 수량을 내려면 `event`, `amount`, `qty` 세 열만 있으면 됩니다. 나머지 세 열은 결과에 쓰이지 않습니다.

pandas로 흔히 쓰는 코드는 이렇게 생겼습니다.

```python
df = pd.read_parquet("events.parquet")          # 6개 열을 모두 읽는다
out = df.groupby("event").agg(
    rows=("amount", "size"), total=("amount", "sum"), avg_qty=("qty", "mean"))
```

첫 줄에서 6개 열이 모두 메모리에 올라옵니다. `read_parquet()`는 인자를 주지 않으면 모든 열을 읽기 때문입니다. `columns=`로 열 이름을 주면 그 열만 읽습니다.[^pd-read-parquet] 어느 경우든 읽은 데이터는 DataFrame으로 메모리에 있고, `groupby()`는 그 메모리 위에서 계산합니다.

DuckDB에서는 같은 계산을 SQL 한 문장으로 적습니다.

```sql
SELECT event, count(*) AS rows, sum(amount) AS total, avg(qty) AS avg_qty
FROM read_parquet('events.parquet')
GROUP BY event;
```

DuckDB는 따로 지시하지 않아도 이 질의에 필요한 열만 자동으로 파일에서 읽습니다.[^parquet] 파이썬으로 돌아오는 것은 집계 결과 10행입니다. 3절의 측정에서 이 질의를 돌린 프로세스의 최대 RSS는 라이브러리를 불러온 몫보다 44MB 늘어나는 데 그쳤습니다.

{% include diagram.html src="duckdb-vs-pandas-paths.svg" caption="pandas는 고른 열(기본은 전부)을 DataFrame에 올려 집계하고, DuckDB는 필요한 열만 읽는다" %}

### 필터가 붙으면 읽지 않는 부분이 더 생깁니다

이번에는 11월 24일 이후 데이터만 집계한다고 해 봅시다. 파일 안의 행이 시각 순서로 정렬돼 있고 행 그룹 10개로 나뉘어 있다고 가정해 봅시다. 10월 1일부터 11월 30일까지 61일치 데이터가 고르게 퍼져 있다면 행 그룹 하나에 약 6.1일치가 들어갑니다(61 ÷ 10 = 6.1). 11월 24일 0시는 10월 1일 0시로부터 54일 뒤입니다. 앞쪽 행 그룹 8개는 48.8일(6.1 × 8)까지의 데이터라서 최댓값이 11월 24일보다 이릅니다. 행 그룹마다 최솟값·최댓값 통계가 있으면 이 8개는 열어 보지 않고 건너뛸 수 있습니다. 9번째 행 그룹(48.8~54.9일)은 11월 24일 0시를 걸치므로 읽어서 행 단위로 거릅니다. 10번째 행 그룹(54.9~61일)은 모두 조건에 맞습니다.

DuckDB는 Parquet 파일을 읽을 때 필터를 읽기 단계로 내려보내고, 행 그룹별 최솟값·최댓값 통계로 `WHERE`에 맞지 않는 행 그룹을 건너뜁니다.[^parquet][^parquet-tips] 이 건너뛰기가 잘 되려면 파일에 통계가 있어야 하고,[^parquet] 필터에 쓰는 열로 정렬해 두면 행 그룹마다 값의 범위가 좁아져 더 많이 건너뜁니다.[^parquet-tips] pandas도 `filters=` 인자로 같은 종류의 조건을 줄 수 있습니다. 기본 엔진인 pyarrow를 쓰면 행 단위로도 거릅니다.[^pd-read-parquet] 위 산술은 설명을 위한 어림이고, 3절의 측정에서 실제로 몇 개의 행 그룹을 건너뛰었는지는 재지 않았습니다.

DuckDB가 무엇을 내려보냈는지는 `EXPLAIN`으로 확인할 수 있습니다. 3절에서 쓴 파일에 아래 질의를 실행했을 때 파일을 읽는 단계(`Read Parquet`)에 필요한 두 열과 시각 조건이 함께 적혀 나왔습니다. 아래는 상자 모양의 출력을 줄여 옮기고 행 수 추정값 줄을 뺀 것입니다.

```text
EXPLAIN SELECT event, sum(amount)
FROM read_parquet('data/events.parquet')
WHERE ts >= TIMESTAMP '2026-11-24'
GROUP BY 1;

Hash Group By      Groups: #0
                   Aggregates: sum(#1)
  Projection       Projections: event, amount
    Read Parquet   Function: READ_PARQUET
                   Projections: event, amount
                   Filters:
                   ts >= '2026-11-24 00:00:00'::TIMESTAMP
```

### 차이를 표로 정리하면

| 항목 | pandas | DuckDB |
| --- | --- | --- |
| 계산 전 데이터 위치 | 읽은 데이터 전체가 DataFrame으로 메모리에 있음[^pd-scale] | 파일에 둔 채 필요한 부분만 읽음[^parquet] |
| 읽는 범위 | 기본은 전체 열, `columns=`·`filters=`로 줄일 수 있음[^pd-read-parquet] | 질의에 필요한 열만 자동으로 읽고 필터를 읽기 단계로 내림[^parquet] |
| 동시에 쓰는 CPU 코어 | 기본 `groupby`의 스레드 수는 문서에 나와 있지 않음 | 기본 스레드 수는 CPU 코어 수[^config] |
| 메모리보다 큰 데이터 | 청크로 나눠 처리하는 방법을 권하지만 `groupby`처럼 나누기 어려운 연산도 있음[^pd-scale] | 집계·조인·정렬·윈도 연산이 디스크로 넘겨 처리함[^perf-env] |
| 쓰는 언어 | 파이썬 메서드 | SQL(파이썬에서 호출) |

pandas 문서가 병렬 처리를 언급한 곳은 3.1의 `read_csv` 병렬 읽기,[^pd-31] pyarrow 엔진의 `read_parquet` `filters`(문서는 멀티스레드의 이점이 있을 수 있다고 적었습니다),[^pd-read-parquet] Numba 엔진의 `parallel` 옵션 정도입니다.[^pd-enhancing] 기본 `groupby`가 몇 개의 스레드를 쓰는지는 pandas 문서에 나와 있지 않습니다. 이 글은 pandas의 스레드 수를 가정하지 않고, DuckDB 쪽만 스레드 수를 바꿔 가며 쟀습니다.

## 3. 직접 재 보면 차이는 어디서 날까요

### 측정 조건

측정은 Mac mini M4(CPU 10코어: 성능 코어 4개·효율 코어 6개, RAM 16GB) 한 대에서 했습니다. 패키지는 DuckDB 2.0.1, pandas 3.1.2, pyarrow 26.0.1로 고정했고 Python은 3.15입니다.

데이터는 직접 만든 합성 데이터입니다. 2절의 예와 같은 6개 열에 1,000만 행을 넣었습니다. `ts`는 2026년 10월 1일부터 11월 30일 사이의 시각을 정렬해 넣었고, `user_id`는 1부터 100만 사이의 정수, `event`와 `country`는 각각 10가지 문자열 가운데 하나입니다. pyarrow로 zstd 압축 Parquet 파일(84,050,303바이트, 약 80MiB)을 썼고 행 그룹은 10개입니다.

| 측정 항목 | 방법 |
| --- | --- |
| 질의 | `event`별 건수, `amount` 합계, `qty` 평균. 필터 질의는 같은 집계에 `ts >= 2026-11-24` 조건을 더함(약 11%의 행) |
| 반복 | 실행할 때마다 새 파이썬 프로세스를 띄워 경우마다 7번 실행하고 중앙값을 씀 |
| 캐시 | 시작 전에 파일을 한 번 읽어 운영체제의 파일 캐시를 데워 둠 |
| 시간 | 라이브러리를 불러온 뒤 작업에 걸린 시간(`time.perf_counter`) |
| 메모리 | 프로세스의 최대 RSS(`resource.getrusage`). 라이브러리를 불러온 몫이 포함됨 |

모든 경우에서 10개 이벤트 종류의 건수·합계·평균이 서로 같게 나왔습니다. 필터 질의끼리도 결과가 같았습니다. 두 라이브러리를 불러오기만 하고 빈 질의를 실행한 프로세스의 최대 RSS는 131MB였습니다. 아래 표의 메모리는 이 131MB를 포함한 값입니다.

### 결과

먼저 필터가 없는 집계입니다.

| 경우 | 하는 일 | 시간(초) | 최대 RSS(MB) |
| --- | --- | --- | --- |
| pandas, 6개 열 | `read_parquet()`로 전부 읽고 `groupby` | 0.379(그중 읽기 0.143) | 1,274 |
| pandas, 3개 열 | `read_parquet(columns=[…])`로 3개 열만 읽고 `groupby` | 0.343(그중 읽기 0.123) | 826 |
| DuckDB, 기본 10스레드 | SQL로 파일을 바로 집계하고 `.df()`로 받음 | 0.024 | 175 |
| DuckDB, 1스레드 | 위와 같고 `SET threads = 1` | 0.080 | 148 |
| DuckDB, DataFrame 위 SQL | pandas로 6개 열을 읽은 DataFrame을 SQL로 집계 | 0.030(읽기 0.147은 별도) | 1,051 |

표의 시간과 그중 읽기 시간은 각각 7번 실행의 중앙값입니다.

다음은 11월 24일 이후만 집계한 결과입니다.

| 경우 | 하는 일 | 시간(초) | 최대 RSS(MB) |
| --- | --- | --- | --- |
| pandas, 읽은 뒤 거름 | 6개 열을 다 읽고 `ts`로 거른 뒤 `groupby` | 0.225 | 1,247 |
| pandas, 읽을 때 거름 | `columns=`로 3개 열, `filters=`로 시각 조건을 주고 읽은 뒤 `groupby` | 0.072 | 266 |
| DuckDB | SQL `WHERE ts >= TIMESTAMP '2026-11-24'` | 0.018 | 151 |

pandas 기본 코드(0.379초)와 DuckDB(0.024초)만 놓고 보면 약 16배(0.379 ÷ 0.024 ≈ 15.8) 차이입니다. 이 숫자 하나만 보면 “DuckDB가 16배 빠르다”로 읽히지만, 이 차이에는 성격이 다른 원인 여러 개가 섞여 있습니다.

### 원인 1: 읽는 열의 수

pandas에서 6개 열 대신 3개 열만 읽자 최대 RSS가 1,274MB에서 826MB로 448MB 줄었습니다. 읽기 시간은 0.143초에서 0.123초로 줄었고 전체 시간은 0.379초에서 0.343초가 됐습니다. pandas 문서도 메모리를 줄이는 첫 방법으로 필요한 열만 읽는 것을 들고, 문서의 예에서는 `columns=`를 지정하자 메모리를 약 10분의 1만 썼다고 설명합니다.[^pd-scale] 이 측정에서는 그만큼 줄지 않았습니다. 6개 열을 읽은 DataFrame에서 열별 메모리를 재 보면 `event`가 147.8MB로 가장 컸고 `country` 95.4MB, `ts`·`user_id`·`amount`가 각 76.3MB, `qty`가 38.1MB였습니다(합계 510.2MB). 남긴 `event`·`amount`·`qty`를 더하면 262.2MB로 합계의 약 51%입니다. 남긴 3개 열이 원래 데이터의 절반쯤을 차지한 것이 한 이유로 보입니다. 다만 DataFrame 크기는 248.0MB(510.2 − 262.2)만 줄었는데 최대 RSS는 448MB 줄었습니다. 최대 RSS의 차이는 열 크기만으로는 설명되지 않습니다. 열을 줄여 얻는 효과는 빼는 열이 얼마나 큰지에 달려 있습니다.

DataFrame 자체는 510.2MB인데 최대 RSS는 라이브러리 몫 131MB를 빼고도 1,143MB(1,274 − 131) 늘었습니다. 읽고 변환하는 동안과 `groupby` 중에 잠깐 쓰는 메모리가 더해진 것으로 보이지만, 단계마다 메모리를 따로 재지는 않았습니다. pandas 문서에는 일부 연산이 중간 복사본을 만든다는 설명이 있습니다.[^pd-scale]

### 원인 2: 집계를 계산하는 엔진

같은 데이터를 메모리에 올려 놓고 집계만 비교하면 읽기 차이를 뺄 수 있습니다. pandas가 6개 열 DataFrame을 `groupby`하는 데 걸린 시간은, 실행마다 전체 시간에서 읽기 시간을 뺀 값의 중앙값으로 0.227초였습니다. 같은 DataFrame을 DuckDB SQL로 집계하자 0.030초가 걸렸습니다. 약 7.4배(반올림 전 값으로 0.2268 ÷ 0.0305 ≈ 7.4) 차이입니다. 다만 이 DuckDB 실행은 기본값인 10스레드를 썼으므로, 이 7.4배에는 다음 원인인 스레드 수가 함께 들어 있습니다.

### 원인 3: 스레드 수

DuckDB의 `threads` 기본값은 CPU 코어 수이고,[^config] 이 Mac mini에서는 10이었습니다. 파일을 바로 집계하는 질의를 1스레드로 돌리자 0.080초가 걸려 10스레드(0.024초)보다 약 3.3배(0.080 ÷ 0.024 ≈ 3.3) 느렸습니다. 1스레드 DuckDB도 3개 열만 읽은 pandas(0.343초)보다 약 4.3배(0.343 ÷ 0.080 ≈ 4.3) 빨랐습니다. 질의를 처리하는 스레드를 하나로 묶어도 차이가 남습니다. 다만 `threads`는 질의를 처리하는 작업 스레드의 수이고, 2.0은 이와 따로 비동기 I/O 스레드 풀(기본 CPU 코어 수의 4배, 최대 256)을 띄웁니다.[^py-overview] 그래서 이 실행에서 파일 읽기까지 스레드 하나로 했다고 볼 수는 없습니다. DuckDB는 Parquet 파일을 행 그룹 단위로만 나눠 병렬로 처리합니다. 행 그룹이 하나뿐인 큰 파일은 스레드 하나로만 처리되고, 문서는 행 그룹당 10만~100만 행을 권합니다.[^perf-import] 이 측정의 파일은 1,000만 행을 행 그룹 10개(평균 100만 행)로 나눈 것이었습니다.

### 원인 4: 메모리에 쌓아 두는지

DuckDB로 파일을 바로 집계한 프로세스의 최대 RSS는 175MB로, 라이브러리 몫 131MB를 빼면 44MB 늘었습니다. 1스레드에서는 17MB(148 − 131) 늘었습니다. 같은 집계에서 pandas는 3개 열만 읽어도 695MB(826 − 131) 늘었습니다. 반대로 DataFrame 위에서 SQL을 돌린 경우는 1,051MB였습니다. DuckDB로 계산하더라도 데이터를 먼저 pandas로 읽어 메모리에 올렸다면 그만큼의 메모리는 이미 썼습니다. 메모리를 아끼는 쪽은 DuckDB라는 도구 자체보다 “파일을 메모리에 올리지 않고 바로 읽는” 방식입니다.

### 원인 5: 필터를 읽기 단계로 내리는지

필터 질의에서 pandas가 6개 열을 다 읽은 뒤 거르면 1,247MB를 썼습니다. `columns=`와 `filters=`를 함께 주자 266MB로 줄고 시간도 0.225초에서 0.072초로 약 3.1배(0.225 ÷ 0.072 ≈ 3.1) 줄었습니다. DuckDB는 따로 지시하지 않아도 필요한 열만 읽고 필터를 읽기 단계로 내려서 151MB, 0.018초였습니다. 읽을 때 거른 pandas와 DuckDB 사이에는 약 4배(0.072 ÷ 0.018 = 4.0) 차이가 남았습니다.

pandas 코드를 그대로 두고 인자 두 개만 더해도 메모리가 1,247MB에서 266MB로 줄었습니다. 남은 약 4배의 차이가 어느 단계에서 나오는지는 이 측정에서 나눠 재지 않았습니다. 원인 2·3에서 본 집계 엔진과 스레드 수가 후보이고, pandas 쪽 시간에는 파일을 읽어 거르고 DataFrame을 만드는 시간도 함께 들어 있습니다.

### 이 숫자를 읽을 때 주의할 점

- **Mac mini 한 대, 합성 데이터입니다.** CPU 코어 수, 디스크, 파일 크기, 열의 종류가 바뀌면 배수도 바뀝니다. 다른 환경에서는 직접 다시 재야 합니다.
- **파일 캐시를 데운 상태입니다.** 디스크나 네트워크에서 처음 읽는 경우는 재지 않았습니다. S3 같은 원격 저장소에서 읽는 경우도 이 측정에 들어 있지 않습니다.
- **파일이 메모리보다 훨씬 작습니다.** 80MiB 파일은 16GB 메모리에 넉넉히 들어갑니다. 메모리가 모자란 상황은 4절에서 DuckDB의 메모리 한도를 낮춰 따로 봅니다.
- **질의가 단순합니다.** 열 몇 개를 그룹별로 더하고 평균 내는 집계 한 가지만 쟀습니다. 조인, 정렬, 문자열 처리, 행 단위 파이썬 로직은 이 표에 없습니다.
- **시간이 모두 1초 미만입니다.** 노트북에서 한두 번 돌리는 작업이라면 0.3초와 0.02초의 차이를 체감하기 어렵습니다. 같은 작업을 자주 반복한다면 이 차이가 쌓입니다. 데이터가 커질 때 차이가 어떻게 바뀌는지는 이 측정으로 알 수 없습니다.

## 4. 메모리보다 큰 작업은 어떻게 될까요

### DuckDB의 메모리 설정 세 가지

DuckDB에서 메모리와 관련해 먼저 볼 설정은 세 가지입니다.

| 설정 | 하는 일 | 기본값 |
| --- | --- | --- |
| `memory_limit` | DuckDB가 쓸 메모리의 상한 | RAM의 80%[^config] |
| `temp_directory` | spill할 임시 파일을 둘 디렉터리 | 데이터베이스 파일 이름 뒤에 `.tmp`, 인메모리 모드에서는 `.tmp`[^config][^perf-howto] |
| `threads` | 질의에 쓰는 스레드 수 | CPU 코어 수[^config] |

이 Mac mini(RAM 16GB)에서 `memory_limit` 기본값은 `12.7 GiB`로 나왔습니다. 2.0부터는 `'60%'`처럼 비율로도 줄 수 있습니다.[^pragmas]

`memory_limit`에는 단서가 하나 있습니다. 이 한도는 DuckDB의 buffer manager(데이터 블록을 메모리에 올리고 내리는 관리자)에만 적용됩니다. 질의 결과 같은 일부 자료구조는 buffer manager 바깥에 할당되므로 실제 메모리 사용량은 이 값보다 클 수 있습니다.[^pragmas] 아래 측정에서도 한도를 200MB 이하로 둔 실행은 모두 최대 RSS가 `memory_limit`보다 컸습니다. 여기에는 파이썬과 라이브러리를 불러온 몫도 들어 있습니다.

DuckDB는 집계(GROUP BY), 조인(JOIN), 정렬(ORDER BY), 윈도(OVER) 연산이 메모리에 다 들어가지 않으면 중간 결과를 디스크로 넘겨 처리합니다. 데이터베이스 파일을 쓰는 모드와 인메모리 모드 모두에서 그렇습니다.[^perf-env][^perf-howto]

### 메모리 한도를 낮춰 재 보기

3절의 파일로 “사용자별 건수와 금액 합계를 구하고 합계가 큰 순서로 정렬해 Parquet 파일로 쓰는” 질의를 돌렸습니다. `user_id`가 약 100만 가지라 그룹이 약 100만 개 생깁니다. `memory_limit`과 `threads`를 바꿔 가며 한 번씩 실행했고, 실행하는 동안 임시 디렉터리의 크기를 20ms 간격으로 재서 가장 컸던 값을 적었습니다. 모든 실행에서 `SET preserve_insertion_order = false`를 켰습니다. 기본값은 `true`입니다. `false`로 두면 `ORDER BY`가 없는 결과의 행 순서를 DuckDB가 바꿀 수 있어 메모리 사용량이 줄어들 수 있습니다.[^config][^perf-howto]

| `memory_limit`·스레드 | 결과 | 시간(초) | 임시 파일 최대(MB) |
| --- | --- | --- | --- |
| 4GB·10 | 성공 | 0.13 | 0 |
| 200MB·10 | 성공 | 0.40 | 354 |
| 100MB·10 | 메모리 부족 오류 | - | 0 |
| 100MB·2 | 성공 | 0.47 | 257 |
| 100MB·1 | 성공 | 0.78 | 208 |
| 50MB·1 | 성공 | 0.93 | 336 |

4GB에서는 임시 파일을 쓰지 않고 0.13초에 끝났습니다. 200MB로 낮추자 임시 파일을 최대 354MB까지 쓰면서 0.40초에 끝났습니다. 한도보다 큰 중간 결과를 디스크로 넘겨 가며 끝까지 처리했습니다. 최대 RSS는 4GB에서 568MB, 200MB에서 322MB였습니다.

100MB에서 기본 10스레드로 돌리자 아래 오류가 나고 멈췄습니다.

```text
Out of Memory Error: failed to allocate data of size 512.0 KiB (95.0 MiB/95.3 MiB used)
```

위 블록은 오류 메시지의 첫 줄입니다. 같은 설정으로 질의를 다시 돌려 메시지 전체를 보면, 첫 줄 다음에 해결책 세 가지가 나옵니다. 스레드 수를 줄이는 것(`SET threads=X`), 입력 순서 보존을 끄는 것(`SET preserve_insertion_order=false`), 메모리 한도를 늘리는 것(`SET memory_limit='...GB'`)입니다. 다시 돌린 실행의 첫 줄은 할당 크기가 64.0 KiB로 위 블록과 달랐습니다. 입력 순서 보존은 이 측정에서 처음부터 꺼 둔 상태였습니다. 스레드를 2개로 줄이자 같은 100MB 한도에서 성공했고, 1개로 줄이자 50MB에서도 성공했습니다. 스레드를 줄일수록 시간은 늘었습니다(100MB에서 2스레드 0.47초, 1스레드 0.78초).

DuckDB 문서는 경험칙으로 스레드 하나에 최소 125MB의 메모리가 필요하다고 설명합니다. 스레드 8개를 쓰면 적어도 1GB가 필요하다는 계산이고, 메모리가 빠듯한 환경에서는 스레드 수를 줄이라고 권합니다.[^perf-env] 이 Mac mini의 기본값 10스레드라면 125MB × 10 = 1,250MB이니 100MB 한도는 이 기준에 한참 못 미칩니다. 2스레드·100MB나 1스레드·50MB 실행은 이 경험칙보다 낮은 `memory_limit`으로 끝났지만, 질의가 집계와 정렬이 하나씩인 단순한 형태였기 때문일 수 있습니다. 문서가 성능을 위해 권하는 양은 스레드당 1~4GB입니다.[^perf-env]

### pandas로 같은 일을 하면

같은 집계와 정렬을 pandas로 하면(2개 열만 읽고 `groupby` 뒤 `sort_values`) 0.43초, 최대 RSS 744MB가 나왔습니다(1회 실행). 이 크기에서는 pandas도 문제없이 끝납니다. 데이터가 메모리보다 커지면 pandas에서는 처리 방법을 사용자가 정해야 합니다. pandas 문서는 메모리보다 큰 데이터를 다룰 때 필요한 열만 읽기, 효율적인 dtype 쓰기, 청크 단위로 처리하기를 권합니다. 그러면서 `groupby`처럼 청크로 나누기 어려운 연산은 메모리보다 큰 데이터를 처리하는 알고리즘(out-of-core 알고리즘)을 구현한 다른 라이브러리로 옮기는 편이 나을 수 있다고 적습니다.[^pd-scale]

### spill에도 한계가 있습니다

DuckDB가 디스크로 넘겨 처리한다고 해서 어떤 질의든 끝까지 도는 것은 아닙니다. DuckDB 문서가 적은 한계는 다음과 같습니다.[^perf-howto]

- 한 질의에 집계·조인·정렬 같은 블로킹 연산자(입력을 끝까지 받아 쌓아 둔 뒤에야 결과를 내보내는 연산자)가 여럿 있으면 메모리 부족 오류가 날 수 있습니다.
- `string_agg()` 같은 일부 집계 함수는 디스크로 넘기지 못합니다.
- 정렬을 써야 하는 집계(입력을 다 받아야 시작하는 집계)는 큰 데이터에서 메모리 부족 오류를 낼 수 있습니다.

2.0.1에서는 큰 GROUP BY에서 `quantile_cont`나 `arg_max` 같은 집계가 메모리 부족을 일으키던 문제와, 윈도 연산자가 메모리 한도에 닿으면 멈춰 버리던 문제가 고쳐졌습니다.[^duckdb201] 2.0.0을 쓰고 있다면 2.0.1로 올리는 편이 낫습니다.

이 절의 측정에서는 80MiB 파일에 인위적으로 낮은 한도를 걸었습니다. 실제로 RAM보다 큰 데이터를 처리한 결과가 아니므로, 수백 GB를 다룰 때 시간이 얼마나 걸릴지는 이 표로 짐작할 수 없습니다.

## 5. DuckDB로 옮기면 좋은 일은 무엇일까요

### 파일을 DataFrame으로 올리기 전에 거르고 합치는 일

2절과 3절에서 본 것처럼 DuckDB는 파일에 둔 채 질의에 필요한 열만 읽고, 파일에 통계가 있으면 조건에 맞지 않는 행 그룹을 건너뜁니다. 그래서 “파일 여러 개를 읽어 일부 열만 골라 거르고 집계하는” 앞단 작업을 맡기기 좋습니다. 여러 파일을 다룰 때는 아래 세 기능을 쓸 수 있습니다.

- **글롭(glob)으로 여러 파일 읽기**: `read_parquet('logs/*.parquet')`처럼 와일드카드로 파일 여러 개를 한 테이블처럼 읽습니다. `['folder1/*.parquet', 'folder2/*.parquet']`처럼 목록으로 줄 수도 있습니다.[^parquet][^multiple-files]
- **스키마가 조금씩 다른 파일 합치기**: 기본으로는 첫 파일의 스키마를 기준으로 삼습니다. 첫 파일에 없는 열은 빠지고, 첫 파일의 열이 뒤 파일에 없으면 오류가 납니다. `union_by_name = true`를 주면 열 이름으로 맞춰 합치고 없는 값은 NULL로 채웁니다. 대신 메모리를 더 씁니다.[^combining] 문서의 CSV 예에서는 이 옵션 없이 읽자 뒤 파일에만 있던 열이 오류 없이 빠졌습니다.[^combining]
- **Hive 파티션 경로 읽기**: `dt=2026-11-01/` 같은 폴더 이름을 열로 해석하는 `hive_partitioning`은 기본으로 자동 감지됩니다.[^parquet] 파티션 키에 건 조건은 자동으로 파일 읽기 단계로 내려가 필요 없는 파일을 읽지 않습니다.[^hive] 반대로 `COPY ... (FORMAT parquet, PARTITION_BY (year, month))`로 파티션된 데이터셋을 쓸 수도 있습니다.[^hive]

### S3 같은 원격 저장소의 파일을 바로 읽는 일

DuckDB는 httpfs 확장으로 HTTP(S)와 S3의 파일을 읽습니다. 이 확장은 필요할 때 자동으로 불러옵니다. HTTP(S)는 읽기만 되고, S3 API를 쓰는 객체 저장소는 읽기·쓰기·글롭을 모두 지원합니다.[^httpfs] S3 인증은 시크릿(secret)으로 설정하는 방식을 권합니다.[^httpfs-s3] S3 경로의 글롭에서는 `?` 와일드카드를 쓸 수 없습니다.[^multiple-files] 2.0.1에서는 시크릿의 적용 범위(SCOPE)를 맞춰 보는 규칙이 엄격해져서, `s3://bucket-` 범위가 더는 `s3://bucket-1/`에 맞지 않습니다.[^duckdb201]

2.0은 Parquet 파일, DuckDB 데이터베이스 파일, 압축하지 않은 seekable(원하는 위치로 옮겨 가며 읽을 수 있는) UTF-8 CSV 파일을 읽을 때 비동기 I/O를 써서 원격 읽기를 더 많이 병렬로 처리합니다.[^duckdb200][^perf-howto] JSON 파일과 압축된 CSV 파일은 여전히 동기 I/O로 읽습니다.[^perf-howto] pandas에서 S3 경로를 `read_parquet()`로 읽으려면 s3fs 라이브러리가 따로 필요합니다.[^pd-read-parquet] 이 글의 측정은 로컬 파일만 썼으므로 원격 읽기의 속도 차이는 재지 않았습니다.

### 메모리에 다 들어가지 않는 집계·조인·정렬

4절에서 본 것처럼 DuckDB는 집계·조인·정렬·윈도 연산을 디스크로 넘겨 처리합니다. 메모리가 작은 컨테이너에서 도는 배치 작업처럼 메모리 한도 안에서 끝까지 돌리는 것이 중요한 작업이 있습니다. 이런 작업은 DuckDB에 맡기고 한도를 명시해 두기 좋습니다. 이때 `memory_limit`은 buffer manager에만 적용되어 프로세스 전체 메모리가 이보다 클 수 있다는 점과 4절의 한계(블로킹 연산자 여럿, 디스크로 넘기지 못하는 집계)를 함께 확인해야 합니다.

조인이 많은 작업이나 같은 데이터에 질의를 여러 번 돌리는 작업이라면 Parquet 파일을 그대로 읽기보다 DuckDB 테이블로 먼저 적재하는 편이 나을 수 있습니다. DuckDB 데이터베이스 파일에는 열마다 서로 다른 값이 대략 몇 개인지 HyperLogLog 알고리즘으로 추정해 둔 통계가 있지만, Parquet 파일에는 이 통계가 없습니다.[^hll] DuckDB는 이 값으로 조인 결과가 몇 행쯤 될지 어림해 조인 순서를 정하므로, 조인이 많은 질의일수록 이 통계가 중요합니다. 그래서 DuckDB 문서는 Parquet 파일에서 조인 순서가 좋지 않게 나오면 데이터베이스에 먼저 적재해 보라고 권합니다. 적재한 데이터베이스 파일은 원래 Parquet 파일과 비슷한 공간을 차지합니다.[^perf-import]

### 파일 쪽에서 미리 해 두면 좋은 것

DuckDB가 덜 읽으려면 파일이 그에 맞게 만들어져 있어야 합니다.

- **행 그룹 크기**: 행 그룹당 10만~100만 행을 권합니다. 행 그룹이 너무 작아도 느려서, 문서의 측정에서는 행 그룹이 2,048행이면 적정 크기보다 약 3.7배 느렸습니다.[^perf-import] DuckDB로 Parquet을 쓰면 `ROW_GROUP_SIZE` 기본값은 122,880행입니다.[^parquet-tips]
- **정렬**: 자주 거르는 열로 정렬해 두면 행 그룹마다 값의 범위가 좁아져 건너뛰는 행 그룹이 늘어납니다.[^parquet-tips] DuckDB 테이블에서도 열 안의 값이 정렬돼 있을수록 zonemap의 쓸모가 커집니다.[^perf-indexing]
- **인덱스에 기대지 않기**: DuckDB의 ART(Adaptive Radix Tree) 인덱스는 주로 기본 키 제약을 지키고 점 조회(값 하나로 행을 찾는 조회)나 아주 선택적인(조건에 맞는 행이 0.1% 미만인) 질의를 빠르게 하는 데 씁니다.[^indexes] ART 인덱스는 조인·집계·정렬 질의의 성능에는 영향을 주지 않습니다.[^perf-indexing] DuckDB 문서는 아주 선택적인 질의가 있고 메모리가 충분할 때가 아니면 인덱스를 따로 만들지 말라고 권합니다.[^perf-indexing] 집계 위주의 분석 질의라면 인덱스보다 정렬과 파티션으로 건너뛰는 범위를 늘리는 쪽을 먼저 봅니다.

## 6. pandas에 남겨 둘 일은 무엇일까요

### 행마다 파이썬 코드를 돌려야 하는 로직

사용자마다 상태를 들고 다니며 규칙을 적용하는 시뮬레이션처럼 SQL로 옮기기 어려운 로직이 있습니다. DuckDB에서도 파이썬 함수를 SQL 함수(UDF, 사용자 정의 함수)로 등록해 쓸 수 있습니다. 함수 종류는 `native`(기본)와 `arrow` 두 가지입니다. `native`는 한 번에 행 하나를 받고, `arrow`는 최대 2,048행을 묶은 pyarrow 배열을 받습니다. DuckDB 문서는 묶음으로 처리하는 `arrow` 쪽이 일반적으로 훨씬 효율적이라고 설명합니다.[^py-func]

pandas에서도 사정은 비슷합니다. pandas 문서에도 사용자 정의 파이썬 함수를 `apply`에 넘기기보다 내장 GroupBy 연산을 이어 쓰는 쪽이 효율적이라고 나와 있습니다.[^pd-groupby] 두 문서 모두 같은 일을 더 효율적으로 하는 길을 적어 둡니다. 로직 자체가 파이썬이어야 한다면 데이터를 DuckDB로 줄인 뒤 그 결과를 pandas에서 처리하는 쪽이 코드가 단순합니다.

### 시계열 리샘플링과 이동 윈도

pandas의 `resample()`은 시간 기준으로 묶은 뒤 그룹마다 집계하는 연산이고,[^pd-timeseries] `rolling()`에 `'7D'` 같은 시간 간격을 주면 datetime 인덱스를 따라 크기가 바뀌는 윈도로 계산합니다. 이때는 고정된 길이의 간격만 쓸 수 있고 `'B'`(영업일)나 `'ME'`(월말) 같은 간격은 `ValueError`를 냅니다.[^pd-rolling] DuckDB에도 SQL 윈도 함수(`OVER (PARTITION BY ... ORDER BY ...)`)가 있지만,[^perf-howto] 시각 인덱스를 두고 빈 구간을 채우거나 다시 묶는 작업은 pandas 메서드 몇 개로 짧게 적을 수 있는 경우가 많습니다.

### 다른 파이썬 라이브러리에 넘기기 직전의 가공

시각화 라이브러리나 머신러닝 라이브러리는 대개 DataFrame이나 배열을 입력으로 받습니다. 집계와 거르기는 DuckDB에서 끝내고 `.df()`로 받은 작은 결과에 열 이름을 고치거나 파생 열을 더하는 마무리는 pandas에서 하는 쪽이 자연스럽습니다.

### 처음부터 작은 데이터

3절의 측정(Mac mini 한 대, 캐시를 데운 상태)에서 1,000만 행 집계는 pandas로도 중앙값 0.379초가 걸렸습니다. 수십만 행 정도의 데이터를 노트북에서 몇 번 돌려 보는 일이라면 시간 차이를 느끼기 어렵고, 이미 있는 pandas 코드를 SQL로 다시 쓸 이유가 크지 않습니다.

### 여러 프로세스가 같은 데이터베이스 파일에 쓰는 구성

DuckDB를 파이썬 프로세스 안에서 쓰는 방식(in-process 모드)에서는 데이터베이스 파일 하나에 한 프로세스만 읽고 쓸 수 있습니다. 여러 프로세스가 동시에 열려면 모두 읽기 전용으로 열어야 합니다.[^concurrency] 동시 접근은 파일 잠금으로 막습니다.[^concurrency] 쓰는 프로세스 하나 안에서는 여러 스레드가 함께 쓸 수 있지만, 같은 행을 동시에 고치면 충돌 오류가 납니다.[^concurrency] 여러 프로세스에서 같은 데이터베이스에 써야 한다면 2.0 문서는 Quack 원격 프로토콜(클라이언트-서버 방식)이나 DuckLake를 쓰는 방법을 안내합니다.[^concurrency] Quack 프로토콜은 1.5.3에서 처음 들어왔고 2.0.0에서 다듬어졌습니다.[^duckdb200]

이 제약은 pandas를 대신하는 분석 용도에서는 대개 문제가 되지 않습니다. 하지만 웹 서버의 여러 워커가 같은 DuckDB 파일에 기록하는 식으로 쓰려 한다면 미리 구성을 정해야 합니다.

## 7. 둘을 같이 쓰려면 어떻게 하면 될까요

### 기본 구성: 앞단은 DuckDB, 마무리는 pandas

5절과 6절을 합치면 역할이 나뉩니다. 파일을 읽어 거르고 합치고 집계하는 앞단은 DuckDB가 맡고, 줄어든 결과를 받아 파이썬 로직이나 시각화 직전 가공을 하는 마무리는 pandas가 맡습니다. 아래 코드는 3절의 파일로 DuckDB 2.0.1, pandas 3.1.2, pyarrow 26.0.1에서 실행해 확인했습니다.

```python
import duckdb
import pandas as pd

con = duckdb.connect()
con.sql("SET memory_limit = '3GB'; SET temp_directory = '/tmp/duck_spill';")

# 1) 파일을 DataFrame으로 올리지 않고 SQL로 바로 집계한다
agg = con.sql("""
    SELECT event, count(*) AS rows, sum(amount) AS total
    FROM read_parquet('data/events.parquet')
    WHERE ts >= TIMESTAMP '2026-11-24'
    GROUP BY event
    ORDER BY total DESC
""").df()

# 2) 이미 메모리에 있는 DataFrame을 변수 이름으로 조인한다
users = pd.DataFrame({"user_id": range(1, 1_000_001),
                      "tier": ["free", "pro"] * 500_000})
by_tier = con.sql("""
    SELECT u.tier, e.event, count(*) AS c
    FROM read_parquet('data/events.parquet') AS e
    JOIN users AS u USING (user_id)
    GROUP BY u.tier, e.event
""").df()

# 3) pandas에서 마무리한 결과를 다시 Parquet으로 쓴다
by_tier["share"] = by_tier["c"] / by_tier.groupby("tier")["c"].transform("sum")
con.sql("COPY (SELECT * FROM by_tier) TO 'by_tier.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
```

코드에서 볼 점은 세 가지입니다.

- **설정 두 줄을 한 번에 넘겼습니다.** `sql()`에 문장 여러 개가 든 SQL을 넘기면 마지막 문장 앞의 문장들은 호출하는 즉시 실행됩니다.[^py-relational] `memory_limit`에 `'3GB'`를 주면 `current_setting('memory_limit')`는 `2.7 GiB`로 보여 줍니다. 3GB를 3 × 10⁹바이트로 받아 GiB(2³⁰바이트) 단위로 표시하기 때문입니다. 3 × 10⁹ ÷ 2³⁰ ≈ 2.79인데, 이 Mac mini에서는 소수 첫째 자리 아래를 버린 값이 표시됐습니다.
- **2)의 `users`는 DuckDB 테이블이 아닙니다.** SQL에 적은 `users`라는 이름이 데이터베이스에 없으니, DuckDB가 같은 이름의 파이썬 변수를 찾아 읽습니다(replacement scan).[^py-pandas] 3)의 `COPY` 문에 적은 `by_tier`도 같은 방식으로 pandas DataFrame을 읽습니다.
- **결과는 작게 만들어서 받습니다.** 1)은 10행, 2)는 20행만 DataFrame으로 돌아옵니다. 질의 결과는 buffer manager 바깥에 할당되므로 `memory_limit`의 통제를 받지 않습니다.[^pragmas] 큰 결과를 `.df()`로 받으면 `memory_limit`과 상관없이 그만큼 메모리를 씁니다.

### replacement scan을 쓸 때 알아 둘 것

- **읽기 전용입니다.** 이렇게 조회한 DataFrame, Polars, Arrow 객체는 `INSERT`나 `UPDATE`로 고칠 수 없습니다.[^py-overview]
- **보이는 변수만 찾습니다.** `sql()`이나 `execute()`를 호출한 자리에서 파이썬 코드가 볼 수 있는 변수만 이름으로 조회됩니다. 그 함수를 부른 바깥 함수의 변수까지 찾게 하려면 `python_scan_all_frames`를 켜고, 이 기능 자체를 끄려면 `SET python_enable_replacements = false`를 씁니다.[^py-ingest]
- **이름이 겹치면 우선순위가 있습니다.** `register()`로 명시적으로 등록한 객체가 먼저이고, 그다음이 DuckDB의 테이블과 뷰, 마지막이 replacement scan입니다.[^py-ingest] 같은 이름의 테이블이 있으면 DataFrame이 아니라 테이블을 읽습니다.
- **복사 여부를 가정하지 않습니다.** DuckDB 2.0 문서는 pandas DataFrame을 읽을 때 데이터를 복사하는지 밝히지 않습니다. 메모리를 계획할 때는 추가 메모리를 0으로 잡지 않는 편이 안전합니다. pandas의 object dtype 열은 변환하기 전에 열의 행 가운데 표본(기본 1,000행)을 분석해 타입을 정합니다. 표본으로 정한 타입이 틀리면 변환 오류가 나며, 표본 크기는 `pandas_analyze_sample`로 바꿀 수 있습니다.[^py-ingest]

### 결과를 받는 방법

relation(`con.sql()`이 돌려주는 객체)에서 결과를 받는 메서드는 다음과 같습니다.[^py-overview][^py-conversion]

| 메서드 | 돌려주는 것 | 참고 |
| --- | --- | --- |
| `.df()` | pandas DataFrame | `fetchdf()`, `fetch_df()`는 옛 이름[^py-conversion] |
| `.pl()` | Polars DataFrame | |
| `.to_arrow_table()` | Arrow Table | |
| `.to_arrow_reader()` | Arrow RecordBatchReader | relation의 `.arrow()`는 이 메서드의 옛 이름[^py-conversion] |
| `.fetchall()` | 파이썬 튜플의 리스트 | 한 행만 필요하면 `.limit(1).fetchall()` |

2.0에서 relation에는 `fetchone()`이 없습니다. relation은 결과를 들고 있지 않고 결과를 읽을 때마다 질의를 다시 실행하기 때문입니다.[^py-conversion][^py-overview] 실제로 2.0.1에서 relation에 `fetchone()`을 부르면 `AttributeError`가 나고, 메시지가 `rel.limit(1).fetchall()`을 쓰라고 안내합니다. 결과를 한 번만 계산해 두고 여러 번 읽으려면 `materialize()`를 씁니다.[^py-relational] 행을 하나씩 읽는 작업에는 `con.execute()`(DB-API 방식)를 쓰고 `fetchone()`이나 `fetchmany()`로 읽습니다.[^py-dbapi]

Arrow로 받을 때는 경로를 골라야 합니다. `con.execute()` 뒤에 `to_arrow_table()`이나 `to_arrow_reader()`를 부르면 행을 먼저 가져온 뒤 변환하므로 결과를 한 번 더 복사합니다. DuckDB 문서는 Arrow 출력이 필요하면 `con.sql(query)`로 질의하라고 권합니다.[^py-conversion]

### 스레드에서 쓸 때

연결 하나는 한 번에 호출 하나만 처리합니다. 다른 스레드가 쓰고 있는 연결을 부르면 기다리지 않고 `ResourceInUseException`이 납니다. 스레드마다 `con.cursor()`로 연결을 따로 만들어 씁니다.[^py-overview] `threads`나 `memory_limit` 같은 전역 설정은 커서에서 바꿔도 데이터베이스 전체에 적용됩니다.[^py-overview] `duckdb.sql()`처럼 모듈에 붙은 함수는 공유 기본 연결 하나를 씁니다. 패키지처럼 다른 코드와 함께 쓰일 코드라면 DuckDB 문서는 모듈 함수 대신 연결 객체를 만들어 쓰라고 권합니다.[^py-overview]

## 8. 옮기기 전에 확인할 것은 무엇일까요

### 버전과 지원 기간

| 버전 | 날짜 | 내용 |
| --- | --- | --- |
| DuckDB 2.0.0 LTS | 2026-10-21 | 적어도 2027년 10월까지 지원. 릴리스 캘린더의 지원 종료일은 2027-10-22[^duckdb200][^releases] |
| DuckDB 2.0.1 | 2026-11-20 | 2.0 LTS의 첫 패치 릴리스[^duckdb201] |
| DuckDB 2.0.2 | 2027-01-13 예정 | 다음 패치 릴리스[^releases] |
| DuckDB 1.4 LTS·1.5 | - | 1.4 LTS 커뮤니티 지원은 2026-11-17에 끝났고 1.5 지원은 2027년 3월까지 연장[^duckdb200][^duckdb201] |

표의 LTS는 Long-Term Support의 약자로, 장기 지원 버전을 뜻합니다.

2.0.1에는 2.0.0에서 옮겨 온 사용자에게 영향이 큰 수정이 들어 있습니다. 2.0.0이 여러 행이 일치할 때의 `MERGE`와 `UPDATE ... FROM` 의미를 바꿨습니다. 이 변경에 성능이 떨어지는 문제가 있어 2.0.1에서 1.x 동작으로 되돌렸습니다.[^duckdb201] 2.0.0에는 1.x가 쓴 데이터베이스 파일을 거를 때 NULL 값이 든 행을 놓치는 버그도 있었는데 2.0.1에서 고쳐졌습니다.[^duckdb201] 파이썬 클라이언트에서는 종료할 때 멈추거나 비정상 종료하던 문제가 여럿 고쳐졌고 `TIMESTAMPTZ` 값을 가져올 때 pytz 패키지가 더는 필요 없습니다.[^duckdb201]

### 데이터베이스 파일 호환

DuckDB 데이터베이스 파일(`.duckdb`)을 쓴다면 저장 형식을 확인해야 합니다. 2.0부터 새로 만드는 파일은 저장 형식 버전 69를 쓰고, 이 파일은 2.0 이전 버전이 열지 못합니다. 1.0~1.5는 버전 64로 파일을 만들었습니다.[^storage] 2.0으로 기존 파일을 열어 읽고 써도 그 파일은 구버전에서 계속 읽힙니다.[^duckdb200] 1.5에서도 읽을 파일을 2.0에서 새로 만들려면 저장 형식 버전을 지정합니다.[^py-overview]

```python
con = duckdb.connect("compatible.db", config={"storage_compatibility_version": "v1.5.0"})
```

DuckDB는 새 버전이 옛 파일을 읽는 하위 호환은 목표로 지키고, 옛 버전이 새 파일을 읽는 상위 호환은 가능한 범위에서만 제공합니다.[^storage] Parquet 파일만 주고받는다면 이 문제는 없습니다.

### 파이썬 API

- **Python 3.11 이상**이 필요하고, free-threaded CPython 빌드는 지원하지 않습니다.[^py-overview]
- relation의 `execute()`는 2.0에서 없어졌고 그 자리를 `materialize()`가 맡습니다.[^py-relational]
- relation에는 `fetchone()`이 없고, `.arrow()`는 Arrow Table이 아니라 RecordBatchReader를 돌려줍니다(7절).[^py-conversion]
- `con.execute()` 뒤에는 `arrow()`와 `pl()`을 더는 쓸 수 없습니다.[^py-conversion]

1.x 시절의 예제 코드를 그대로 가져오면, 2.0에 없는 relation의 `fetchone()`·`execute()`와 `con.execute()` 뒤의 `arrow()`·`pl()`은 호출하는 곳에서 오류가 납니다. relation의 `.arrow()`는 오류 없이 RecordBatchReader를 돌려주므로, Arrow Table을 기대한 뒤쪽 코드에서 문제가 드러날 수 있습니다.

### pandas 3

pandas 3.0(2026-01-21)과 3.1(2026-10-22)에도 동작이 바뀐 곳이 있습니다.[^pd-30][^pd-31]

- 문자열 열의 기본 dtype이 전용 문자열 dtype(`str`)이 됐습니다. PyArrow가 설치돼 있으면 PyArrow 기반으로 동작합니다.[^pd-30] 3절 측정에서도 `event`와 `country` 열이 이 dtype으로 읽혔습니다.
- Copy-on-Write가 기본 동작이 됐습니다. 인덱싱 결과와 새 객체를 돌려주는 메서드의 결과는 항상 복사본처럼 동작하므로, 인덱싱을 여러 번 거쳐 값을 고치는 연쇄 할당(chained assignment)은 더는 동작하지 않습니다. 값을 고치려면 `loc`을 씁니다.[^pd-migration] 내부에서는 가능한 한 뷰를 쓰고 필요할 때만 복사합니다.[^pd-30]
- 3.1부터 `read_csv`는 5MB 이상의 로컬 비압축 파일을 기본으로 병렬로 읽습니다. 스레드 수는 `mode.max_threads`로 정하고 기본값은 쓸 수 있는 CPU 수(최대 6)입니다.[^pd-31] `usecols`, `chunksize`, `parse_dates` 같은 옵션을 주면 병렬로 읽지 않습니다.[^pd-io]
- 3.1에서 `read_parquet`의 `engine="fastparquet"`와 `engine="auto"`가 deprecated됐습니다. pyarrow 엔진을 쓰거나 `engine`을 주지 않습니다.[^pd-31]

### 처음에 정해 둘 설정

DuckDB를 서비스나 배치 작업에 넣는다면 다음 설정은 기본값에 맡기지 말고 명시해 두는 편이 좋습니다.

- `memory_limit`: 기본값은 RAM의 80%입니다.[^config] 컨테이너처럼 다른 프로세스와 메모리를 나눠 쓰는 환경에서는 그 몫에 맞게 줄입니다.
- `threads`: 기본값은 CPU 코어 수입니다.[^config] 스레드당 최소 125MB라는 경험칙에 맞춰 `memory_limit`과 함께 정합니다.[^perf-env]
- `temp_directory`: spill한 임시 파일이 쌓일 위치입니다. 기본 위치가 쓰기 어려운 곳이거나 디스크가 작다면 바꿉니다. 임시 파일이 쓸 수 있는 최대 크기(`max_temp_directory_size`)의 기본값은 사용 가능한 디스크 공간의 90%입니다.[^config]
- `preserve_insertion_order`: `ORDER BY` 없는 결과의 행 순서가 중요하지 않다면 `false`로 두어 메모리를 아낄 수 있습니다.[^perf-howto]

## 정리

DuckDB가 pandas를 대신할 수 있는 범위는 “파일에서 데이터를 읽어 거르고, 합치고, 집계하고, 정렬하는” 일입니다. 이 앞단에서 DuckDB는 질의에 필요한 열만 읽고, 파일에 통계가 있으면 맞지 않는 행 그룹을 건너뜁니다. 같은 앞단에서 DuckDB는 여러 코어를 쓰고, 메모리 한도에 닿으면 4절의 한계 안에서 디스크로 넘겨 처리합니다. Mac mini M4(RAM 16GB) 한 대에서 1,000만 행 합성 데이터로 잰 집계에서 pandas 기본 코드와 DuckDB의 시간 차이는 약 16배였지만, 그 안에는 읽는 열의 수, 집계 엔진, 스레드 수라는 서로 다른 원인이 섞여 있었습니다. 필터가 붙은 질의에서는 필터를 읽기 단계로 내렸는지도 차이를 낳았습니다. pandas도 `columns=`와 `filters=`를 주면 필터 질의의 최대 RSS가 1,247MB에서 266MB로 줄었습니다.

행마다 파이썬 로직을 돌리는 일, 시계열을 다시 묶고 이동 윈도로 계산하는 일, 다른 파이썬 라이브러리에 넘기기 직전의 가공은 pandas에 남겨 두는 편이 코드가 단순합니다. 둘은 replacement scan과 `.df()`로 서로 데이터를 주고받을 수 있습니다. 그래서 전체를 다시 쓰지 않고 읽기·조인·집계 구간만 DuckDB로 옮긴 뒤 결과를 작게 만들어 pandas로 받는 구성이 출발점으로 무난합니다.

옮기기 전에 다음을 확인해 보면 됩니다.

- 지금 pandas 코드에서 `read_parquet()`에 `columns=`와 `filters=`를 줄 수 있는 곳이 있는가
- 느린 구간이 파일 읽기인지, `groupby`·조인 같은 계산인지, 행마다 도는 파이썬 로직인지 나눠 재 보았는가
- Parquet 파일의 행 그룹 크기가 10만~100만 행 범위이고, 자주 거르는 열로 정렬돼 있는가
- DuckDB의 `memory_limit`, `threads`, `temp_directory`를 실행 환경에 맞게 정했는가
- 질의 결과를 `.df()`로 받기 전에 필요한 크기로 줄였는가
- 같은 이름의 테이블과 DataFrame이 겹쳐 replacement scan이 다른 것을 읽을 여지는 없는가
- 여러 프로세스가 같은 DuckDB 파일에 써야 하는 구성인가
- DuckDB 2.0.1 이상, Python 3.11 이상인가. `.duckdb` 파일을 1.x와 함께 써야 한다면 `storage_compatibility_version`을 정했는가
- 1.x 시절 코드에서 relation의 `fetchone()`, `execute()`, `.arrow()`를 쓰는 곳이 있는가

## 참고 자료

[^duckdb200]: [Announcing DuckDB 2.0.0 LTS “Cinnamon Teal” — DuckDB Blog](https://duckdb.org/2026/10/21/announcing-duckdb-200). 2026-10-21 게시. in-process 데이터베이스와 Quack 프로토콜(1.5.3 도입, 2.0.0에서 개선), 비동기 I/O, VARIANT 완전 통합(1.5 도입)과 트리거 등 2.0의 변경, LTS 지원 기간, 데이터베이스 파일 호환.
[^duckdb201]: [Announcing DuckDB 2.0.1 LTS — DuckDB Blog](https://duckdb.org/2026/11/20/announcing-duckdb-201). 2026-11-20 게시. MERGE·UPDATE FROM 동작 복원, NULL 행 누락 버그 수정, 메모리 관련 수정, 시크릿 범위 매칭, Python 클라이언트 수정, 1.4 LTS 지원 종료.
[^releases]: [Release Calendar — DuckDB](https://duckdb.org/release_calendar). 2.0.0의 지원 종료일과 2.0.2·2.1.0 예정일, LTS 지원 정책.
[^storage]: [Storage Versions and Format — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/internals/storage.html). 저장 형식 버전 64·69와 하위·상위 호환 정책.
[^py-overview]: [Python API — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/clients/python/overview.html). Python 버전 요구 사항, 결과 변환 메서드, 직접 조회한 객체의 읽기 전용, 연결과 커서, `storage_compatibility_version`.
[^py-ingest]: [Data Ingestion — DuckDB 2.0 Python Documentation](https://duckdb.org/docs/2.0/clients/python/data_ingestion.html). DataFrame을 변수 이름으로 조회하는 범위, 이름 우선순위, object dtype 추론 샘플.
[^py-pandas]: [SQL on Pandas — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/guides/python/sql_on_pandas.html). replacement scan의 동작.
[^py-conversion]: [Conversion between DuckDB and Python — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/clients/python/conversion.html). relation과 DB-API의 결과 변환 메서드, `fetchone()`이 없는 이유, `.arrow()`의 의미, Arrow 변환의 추가 복사.
[^py-relational]: [Relational API — DuckDB 2.0 Python Documentation](https://duckdb.org/docs/2.0/clients/python/relational_api.html). `sql()`의 실행 시점, 여러 문장 처리, `materialize()`.
[^py-dbapi]: [Python DB API — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/clients/python/dbapi.html). `execute()`와 `fetchone`·`fetchmany`·`fetchall`.
[^py-func]: [Python Function API — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/clients/python/function.html). `native`와 `arrow` UDF의 입력 단위와 효율.
[^parquet]: [Reading and Writing Parquet Files — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/data/parquet/overview.html). projection·filter pushdown, zonemap, 글롭, `hive_partitioning` 기본값.
[^parquet-tips]: [Parquet Tips — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/data/parquet/tips.html). 행 그룹별 최솟값·최댓값 통계로 행 그룹 건너뛰기, 정렬, `ROW_GROUP_SIZE` 기본값.
[^perf-import]: [File Formats — DuckDB 2.0 Performance Guide](https://duckdb.org/docs/2.0/guides/performance/file_formats.html). Parquet을 바로 질의할 때와 적재할 때의 장단점, 행 그룹 단위 병렬화와 권장 크기.
[^hll]: [HyperLogLog: the analysis of a near-optimal cardinality estimation algorithm — Flajolet 외, AofA 2007](https://dmtcs.episciences.org/3545). HyperLogLog는 오타가 아니라 LogLog 알고리즘(Durand·Flajolet)을 개선한 알고리즘의 이름입니다. 해시값에서 처음 1이 나오는 비트 위치의 최댓값만 기억하므로, N개까지 세는 데 칸(레지스터) 하나에 log₂log₂N 비트 남짓이면 됩니다. LogLog가 기하평균을 쓰던 자리에 조화평균을 써서 같은 정확도를 메모리 64%로 냅니다.
[^multiple-files]: [Reading Multiple Files — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/data/multiple_files/overview.html). 여러 파일 읽기와 S3 글롭의 제약.
[^combining]: [Combining Schemas — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/data/multiple_files/combining_schemas.html). 첫 파일 스키마 기준 읽기와 `union_by_name`.
[^hive]: [Hive Partitioning — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/data/partitioning/hive_partitioning.html). 파티션 키 필터 pushdown과 `PARTITION_BY` 쓰기.
[^httpfs]: [httpfs Extension for HTTP and S3 Support — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/core_extensions/httpfs/overview.html). 자동 로드, HTTP(S)와 S3 API의 지원 범위.
[^httpfs-s3]: [S3 API Support — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/core_extensions/httpfs/s3api.html). S3 인증을 시크릿으로 설정하는 방법.
[^config]: [Configuration — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/configuration/overview.html). `memory_limit`·`threads`·`temp_directory`·`max_temp_directory_size`·`preserve_insertion_order`의 기본값.
[^pragmas]: [Pragmas — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/configuration/pragmas.html). `memory_limit`의 적용 범위와 비율 값.
[^perf-env]: [Environment — DuckDB 2.0 Performance Guide](https://duckdb.org/docs/2.0/guides/performance/environment.html). 스레드당 메모리 경험칙, 디스크로 넘겨 처리하는 연산자.
[^perf-howto]: [Tuning Workloads — DuckDB 2.0 Performance Guide](https://duckdb.org/docs/2.0/guides/performance/how_to_tune_workloads.html). `preserve_insertion_order`, 블로킹 연산자와 spill의 한계, `temp_directory` 기본 위치, 비동기 I/O 적용 범위.
[^perf-indexing]: [Indexing — DuckDB 2.0 Performance Guide](https://duckdb.org/docs/2.0/guides/performance/indexing.html). zonemap과 정렬, ART 인덱스가 영향을 주지 않는 질의, 인덱스 권장 사항.
[^indexes]: [Indexes — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/sql/indexes.html). min-max(zonemap)와 ART 인덱스의 용도.
[^concurrency]: [Concurrency — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/connect/concurrency.html). in-process 모드의 읽기·쓰기 규칙, 파일 잠금, 여러 프로세스에서 쓰는 방법.
[^pd-30]: [What's new in 3.0.0 — pandas documentation](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html). 2026-01-21 릴리스. 기본 문자열 dtype, Copy-on-Write.
[^pd-migration]: [Migration Guides — pandas documentation](https://pandas.pydata.org/docs/user_guide/migration.html). Copy-on-Write로 바뀐 동작, 연쇄 할당 대신 `loc` 사용.
[^pd-31]: [What's new in 3.1.0 — pandas documentation](https://pandas.pydata.org/docs/whatsnew/v3.1.0.html). 2026-10-22 릴리스. `read_csv` 병렬 읽기, `fastparquet` 엔진 deprecated.
[^pd-io]: [IO tools (text, CSV, HDF5, …) — pandas documentation](https://pandas.pydata.org/docs/user_guide/io.html). `read_csv` 병렬 읽기를 하지 않는 옵션.
[^pd-read-parquet]: [pandas.read_parquet — pandas documentation](https://pandas.pydata.org/docs/reference/api/pandas.read_parquet.html). `columns`·`filters` 인자, pyarrow 엔진, S3 경로의 s3fs 요구.
[^pd-scale]: [Scaling to large datasets — pandas documentation](https://pandas.pydata.org/docs/user_guide/scale.html). 인메모리 자료구조의 한계, 필요한 열만 읽기, dtype, 청크 처리, 다른 라이브러리.
[^pd-groupby]: [Group by: split-apply-combine — pandas documentation](https://pandas.pydata.org/docs/user_guide/groupby.html). 내장 GroupBy 연산과 `apply`의 효율 비교.
[^pd-enhancing]: [Enhancing performance — pandas documentation](https://pandas.pydata.org/docs/user_guide/enhancingperf.html). Numba 엔진의 `parallel` 옵션이 열 단위로 병렬화한다는 설명.
[^pd-timeseries]: [Time series / date functionality — pandas documentation](https://pandas.pydata.org/docs/user_guide/timeseries.html). `resample()`의 정의.
[^pd-rolling]: [pandas.DataFrame.rolling — pandas documentation](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.rolling.html). 시간 간격 윈도의 조건.
[^pypi]: PyPI의 [duckdb](https://pypi.org/project/duckdb/)·[pandas](https://pypi.org/project/pandas/)·[pyarrow](https://pypi.org/project/pyarrow/). 2026-12-11 조회. 최신 안정판 2.0.1(2026-11-20)·3.1.2(2026-11-30)·26.0.1(2026-11-03).
