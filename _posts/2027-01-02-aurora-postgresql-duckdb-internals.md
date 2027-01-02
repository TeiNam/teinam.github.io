---
date: 2027-01-02 17:06:17 +0900
title: "Aurora PostgreSQL은 DuckDB를 어떻게 쓸까: 내부 동작과 느려지는 조건을 직접 재 보기"
category: postgresql
excerpt: "Aurora PostgreSQL은 DuckDB를 PostgreSQL 프로세스 안에 넣어 S3의 Iceberg·Parquet을 조회합니다. 쿼리가 통째로 넘어갈 때와 스캔만 넘어갈 때 무엇이 달라지는지, query_mem이 왜 스레드 수를 바꾸는지, REPEATABLE READ에서 레이크 테이블을 두 번 읽으면 어떻게 되는지를 Aurora PostgreSQL 17.12에서 직접 잰 수치와 공식 문서로 정리합니다."
last_modified_at: 2027-01-02 17:06:17 +0900
image: /assets/img/og/aurora-postgresql-duckdb-internals.png
---

월 마감 보고서를 만든다고 생각해 봅시다. 몇 년 치 배송 이력은 S3에 Iceberg 테이블로 쌓여 있고, Aurora PostgreSQL에서 외부 테이블로 등록해 SQL로 조회합니다. 1995년 3월 한 달의 매출을 더하는 쿼리를 `date_trunc`로 썼더니 1분이 넘게 걸립니다. 날짜를 상수로 바꿔 쓰니 답은 같은데 실행 시간은 0.5초로 줄었습니다. 이번에는 `REPEATABLE READ` 트랜잭션 안에서 합계를 구하고 이어서 상세 목록을 뽑았습니다. 그 사이 다른 프로세스가 한 건을 커밋했더니 합계는 400인데 상세를 더하면 500입니다.

두 가지 모두 이 글을 쓰면서 Aurora PostgreSQL 17.12에서 직접 확인한 결과입니다. 첫 번째는 쿼리 하나를 PostgreSQL과 DuckDB라는 두 엔진이 나눠 처리하는 데서, 두 번째는 Iceberg 테이블의 스냅샷이 PostgreSQL 트랜잭션에 묶여 있지 않은 데서 나옵니다. 이 글은 두 엔진이 어디서 만나고, 어떤 조건에서 느려지며, 그 경계에서 무엇이 어긋나는지를 다룹니다. 기능 소개와 설정 방법, 기본 예제는 [앞선 뉴스 글](/news/aurora-postgresql-query-iceberg-parquet/)에서 다뤘습니다.

**이 글에서 알 수 있는 것**

- DuckDB가 Aurora 안 어디에서 돌고, 메모리와 캐시를 누구와 나눠 쓰는지
- 쿼리가 통째로 넘어갈지 스캔만 넘어갈지를 정하는 기준
- 쿼리 전체가 DuckDB로 넘어가도 파일을 전부 읽는 경우
- `aurora_analytics.query_mem`을 올리면 빨라지는 이유와, 동시 실행에서 그 이득이 줄어드는 정도
- `REPEATABLE READ` 트랜잭션이 레이크 테이블에는 지켜 주지 않는 것
- 17.12·18.7이 고친, 결과가 틀리게 나오던 문제에는 어떤 것이 있었는지

측정과 문서 조사의 기준일은 2027년 1월 2일입니다. 측정은 서울 리전의 `db.r8gd.xlarge`(vCPU 4개, 메모리 32GB) 한 대, Aurora PostgreSQL 17.12와 `aurora_analytics` 확장 1.0.0에서 했습니다. 수치는 이 조건에서 나온 값으로만 읽어야 합니다. 자세한 측정 방법은 8절에 있습니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

| 용어 | 쉬운 설명 |
| --- | --- |
| 외부 테이블(foreign table) | 데이터베이스 밖의 데이터를 일반 테이블처럼 조회하게 해 주는 PostgreSQL 기능입니다. 스키마와 위치만 저장하고 데이터는 복사하지 않습니다.[^how] |
| 로컬 테이블 | Aurora 스토리지에 저장된 보통의 PostgreSQL 테이블입니다.[^cast] |
| 레이크(data lake) | S3 같은 저장소에 대량의 데이터를 파일로 쌓아 둔 곳입니다. |
| Parquet | 데이터를 열 단위로 모아 저장하는 파일 형식입니다. 값의 최솟값·최댓값 같은 통계를 함께 담을 수 있어, 조건에 맞지 않는 덩어리를 건너뛰는 데 씁니다. |
| Iceberg | 여러 데이터 파일을 테이블 하나로 관리하는 공개 형식입니다. 테이블이 바뀔 때마다 그 시점의 상태를 스냅샷으로 남깁니다.[^iceberg] |
| 푸시다운(pushdown) | 조건이나 계산을 데이터 읽는 쪽으로 내려보내는 최적화입니다. 여기서는 PostgreSQL이 일을 DuckDB에 넘기는 것을 뜻합니다. |
| 백엔드(backend) | 연결 하나를 맡는 PostgreSQL 서버 프로세스입니다. |
| 콜드·웜 | 콜드는 캐시를 비운 뒤 S3에서 읽는 실행이고, 웜은 같은 데이터가 이미 로컬 캐시에 있는 실행입니다. |
| 정렬 규칙(collation) | 문자열을 비교하고 정렬하는 기준입니다. `C`는 바이트 값으로 비교합니다.[^cast] |

## 2. DuckDB는 Aurora 안 어디에서 돌까요

DuckDB는 PostgreSQL 서버 안에 들어 있습니다.[^how] re:Invent 2026 발표(DAT450)에서는 DuckDB 엔진이 각 PostgreSQL 프로세스 안에 들어 있으며, 옆에서 따로 도는 보조 프로세스(사이드카)는 아니라고 설명했습니다.[^dat450] 연결마다 백엔드 프로세스가 하나씩 뜨므로, DuckDB도 그 쿼리를 보낸 세션의 프로세스 안에서 돕니다.

함께 알아 둘 성질이 세 가지 있습니다.

**첫째, 내 세션이 아직 커밋하지 않은 행도 조인 결과에 나옵니다.** 외부 테이블과 로컬 테이블을 조인하는 쿼리는 한 프로세스 안에서 돌면서 그 세션의 미커밋 쓰기를 봅니다.[^how] 다른 세션의 미커밋 쓰기까지 보인다는 뜻은 아닙니다.

**둘째, 세션은 하나인데 스레드는 여럿입니다.** PostgreSQL 백엔드는 실행을 DuckDB에 넘긴 뒤 결과가 나올 때까지 `Extension:AuroraAnalyticsExecute`라는 대기 이벤트로 기다립니다. 그동안 DuckDB는 여러 스레드로 일하는데, 이 스레드는 `pg_stat_activity`에 나오지 않습니다. 그래서 세션 몇 개만 붙어 있는데 CPU가 높아 보일 수 있습니다. S3에서 읽는 시간과 계산하는 시간도 같은 대기 이벤트 하나에 잡히므로, 이 이벤트만으로는 둘을 구분할 수 없습니다.[^mon]

**셋째, 캐시는 함께 쓰고 메모리 한도는 쿼리마다 따로입니다.** S3에서 읽은 데이터는 인스턴스의 로컬 스토리지에 캐시로 남아 모든 세션이 나눠 씁니다.[^how] 반면 작업 메모리 한도인 `aurora_analytics.query_mem`은 쿼리 하나에 적용됩니다.[^res] 외부 테이블의 데이터를 읽을 때는 PostgreSQL의 공유 버퍼(`shared_buffers`)를 쓰지 않습니다.[^res]

{% include diagram.html src="aurora-duckdb-process.svg" caption="DuckDB는 세션마다 백엔드 안에서 돌고 S3 캐시를 함께 쓴다" %}

## 3. 쿼리는 언제 통째로 넘어갈까요

### 넘어가는 방식은 두 가지입니다

외부 테이블을 읽는 쿼리라면 PostgreSQL은 쿼리를 분석해 실행 계획을 세운 뒤, 다음 두 가지 방식 중 하나로 DuckDB에 일을 넘깁니다.[^plan]

- **전체 쿼리 푸시다운**: 조인, 집계, 정렬까지 문장 전체를 DuckDB가 실행합니다. 가장 빠른 경로입니다.
- **테이블 스캔 푸시다운**: 외부 테이블을 읽는 부분만 DuckDB가 맡고, 조인과 집계는 PostgreSQL이 합니다.

문서가 설명하는 기준은 비용이 아니라 지원 여부입니다. 쿼리에 나온 함수, 연산자, 데이터 타입, 정렬 규칙 등을 DuckDB 쪽이 모두 지원하면 전체가 넘어가고, 하나라도 지원하지 않으면 스캔만 넘어갑니다. 로컬 테이블이 섞여 있다는 이유만으로 전체 푸시다운이 막히지는 않습니다. 전체가 넘어가면 로컬 테이블도 DuckDB가 `POSTGRES_SCAN`이라는 연산자로 직접 읽어 조인합니다.[^plan]

{% include diagram.html src="aurora-duckdb-pushdown.svg" caption="지원하지 않는 식이 하나라도 있으면 스캔만 DuckDB로 넘어간다" %}

### 작은 예: 넘겨야 하는 행의 수가 달라집니다

행이 6개이고 월이 두 가지인 표가 있다고 가정해 봅시다. 월별 건수를 센다면 결과는 2행입니다. 집계까지 DuckDB가 하면 PostgreSQL로 2행만 올라옵니다. 스캔만 DuckDB가 하면 6행을 모두 PostgreSQL로 올려서 집계합니다.

6행이면 체감할 차이가 없습니다. 이 글에서 쓴 테이블은 59,986,052행이고 월은 84가지입니다. 전체가 넘어가면 84행만 올리면 되는데, 스캔만 넘어가면 약 6천만 행을 올려야 합니다. 아래 두 문장은 같은 월별 집계를 다르게 쓴 것입니다. `ft_lineitem`은 배송 이력 역할을 하는 Iceberg 외부 테이블이고, `l_shipdate`는 배송일, `l_extendedprice`는 금액 열입니다.

```sql
-- 스캔만 넘어간다
SELECT date_trunc('month', l_shipdate) AS m, count(*), sum(l_extendedprice)
FROM ft_lineitem GROUP BY 1;

-- 전체가 넘어간다
SELECT extract(year FROM l_shipdate) AS y, extract(month FROM l_shipdate) AS m,
       count(*), sum(l_extendedprice)
FROM ft_lineitem GROUP BY 1, 2;
```

| 월별 집계 | DuckDB가 맡은 일 | 실행 시간(웜, 3회 중앙값) |
| --- | --- | --- |
| `date_trunc` | 스캔 | 35.2초 |
| `EXTRACT` | 스캔과 집계 | 2.9초 |

두 문장이 낸 84개 월의 건수와 합계는 모두 같았습니다. 두 경우 모두 S3에서 새로 읽은 데이터는 없었고 캐시에서 읽은 양도 약 289MB로 거의 같았는데 실행 시간은 12배 차이가 났습니다. 늘어난 시간은 S3를 읽는 시간이 아니라, 약 6천만 행을 PostgreSQL로 올려 행마다 `date_trunc`를 계산하고 집계하는 데 든 시간으로 볼 수 있습니다. AWS의 John Adelana도 17.11에서 5,000만 행 Iceberg 테이블로 비슷한 결과를 얻었습니다. 월별 지연 시간을 집계하는 쿼리에서 `date_trunc`를 `EXTRACT`로 바꾸자, 웜 캐시에서 쿼리 실행 시간이 17.1초에서 3.8초로 줄었습니다.[^adelana]

### 무엇이 막았는지는 실행 계획 맨 아래에 나옵니다

`EXPLAIN (VERBOSE)`를 보면 어느 쪽인지 알 수 있습니다. 맨 위에 `Custom Scan` 하나만 있으면 전체가 넘어간 것입니다. `HashAggregate`나 `Hash Join` 같은 PostgreSQL 노드 아래에 `Custom Scan`이 들어 있으면 스캔만 넘어간 것이고, 이유가 맨 아래에 나옵니다.[^plan] 위의 `date_trunc` 쿼리는 이렇게 나왔습니다(일부 줄 생략).

```text
HashAggregate
  Group Key: date_trunc('month'::text, (ft_lineitem.l_shipdate)::timestamp with time zone)
  ->  Custom Scan on public.ft_lineitem
        ->  ICEBERG_SCAN
              Table: ft_lineitem
              Projections: l_extendedprice, l_shipdate
Unsupported Pushdown Expressions:
1: Function
   Description: date_trunc(text,timestamp with time zone)
```

지원 목록은 `aurora_analytics_available_features()` 함수로 조회합니다.[^func] 17.12에서 이 목록에 있는 `date_trunc`는 `interval`을 받는 것뿐이었고, `timestamp`나 `timestamptz`를 받는 것은 17.11과 마찬가지로[^adelana] 없었습니다.

전체 푸시다운을 막는 예는 다음과 같습니다.[^plan][^cast]

| 막는 것 | 예 | 고치는 방법 |
| --- | --- | --- |
| 함수 | `date_trunc(text, timestamp)`, `soundex()`, 사용자 정의 함수 | `EXTRACT`처럼 지원하는 함수로 바꿉니다. |
| 로컬 열의 타입 | `char(n)`, `varchar(n)`, `jsonb` | 쿼리에서 `col::text`, `col::json`처럼 바꿔 씁니다. |
| 정렬 규칙 | `en_US` 같은 libc 규칙(libc를 쓰는 데이터베이스 기본값 포함) | `COLLATE "C"`나 ICU 규칙을 붙입니다. `"C"`로 바꾸면 정렬 순서와 범위 비교 결과가 달라질 수 있습니다. |

libc 규칙은 운영체제의 C 라이브러리가 제공하는 정렬 규칙이고, ICU 규칙은 유니코드 처리용 라이브러리인 ICU가 제공하는 정렬 규칙입니다.

## 4. 전체가 넘어갔는데도 왜 느릴까요

전체 푸시다운이면 안심해도 될까요? 한 달 치의 건수와 금액 합계를 구하는 쿼리를 네 가지로 써 봤습니다. 네 쿼리는 `SELECT count(*), sum(l_extendedprice) FROM ft_lineitem`까지 같고 `WHERE` 절만 다르므로 그 부분만 옮깁니다. `l_shipdate`는 `DATE` 타입이고 테이블은 배송월로 파티션했습니다. 월마다 파일을 따로 나눠 저장했다는 뜻이고, 파일은 한 달에 하나씩 모두 84개입니다. 한 달만 필요하니 파일 1개만 읽으면 됩니다.

```sql
-- A. DATE 상수
WHERE l_shipdate >= DATE '1995-03-01' AND l_shipdate < DATE '1995-04-01'

-- B. TIMESTAMP 상수
WHERE l_shipdate >= TIMESTAMP '1995-03-01' AND l_shipdate < TIMESTAMP '1995-04-01'

-- C. DATE 값을 넣은 date_trunc
WHERE l_shipdate >= date_trunc('month', DATE '1995-03-15')
  AND l_shipdate <  date_trunc('month', DATE '1995-03-15') + INTERVAL '1 month'

-- D. TIMESTAMP 값을 넣은 date_trunc를 DATE로 변환
WHERE l_shipdate >= date_trunc('month', TIMESTAMP '1995-03-15')::date
  AND l_shipdate < (date_trunc('month', TIMESTAMP '1995-03-15') + INTERVAL '1 month')::date
```

| 조건 | 넘어간 범위 | 읽은 파일(S3에서 읽은 양) | 실행 시간(콜드) |
| --- | --- | --- | --- |
| A. `DATE` 상수 | 전체 | 1개(7.2MB) | 0.47초 |
| B. `TIMESTAMP` 상수 | 전체 | 84개(232MB) | 17.4~18.7초 |
| C. `DATE`를 넣은 `date_trunc` | 스캔 | 84개(560MB) | 62.1초 |
| D. `date_trunc` 결과를 `DATE`로 변환 | 스캔 | 1개(7.1MB) | 0.67~0.69초 |

A와 C는 3회 중앙값이고, B와 D는 2회 측정의 범위입니다. 네 쿼리 모두 774,721행을 더했습니다.

글머리의 1분 넘게 걸린 쿼리가 C이고, 0.5초로 줄인 쿼리가 A입니다.

표에서 B는 문장 전체가 DuckDB로 넘어갔는데도 파일을 전부 읽었고, D는 스캔만 넘어갔는데도 파일을 하나만 읽었습니다. **넘어가는 범위와 읽는 양은 서로 다른 문제**입니다.

B의 계획을 보면 조건이 이렇게 바뀌어 있습니다.

```text
Filters: (CAST(l_shipdate AS TIMESTAMP) BETWEEN '1995-03-01 00:00:00'::TIMESTAMP AND '1995-04-01 00:00:00'::TIMESTAMP)
Total Files Read: 84
```

위 계획에서는 `DATE` 열을 `TIMESTAMP` 값과 비교하기 위해 열 쪽이 `CAST`로 변환됐습니다. 열을 이렇게 변환한 탓에 월 파티션과 통계로 파일을 건너뛰지 못한 것으로 보입니다. Adelana의 측정에서는 `TIMESTAMP` 상수로도 파일을 1개만 읽었는데,[^adelana] 그 테이블의 열은 처음부터 타임스탬프 타입이었습니다. 열 타입과 상수 타입을 맞춰야 합니다.

C가 가장 느린 이유는 B와 다릅니다. `date_trunc`에 `DATE`를 넣으면 PostgreSQL이 값을 `timestamp with time zone`으로 바꿉니다. 이 타입을 받는 `date_trunc`의 결과는 세션의 시간대 설정에 따라 달라질 수 있습니다. PostgreSQL에서 인자가 모두 상수일 때 계획 단계에서 미리 계산해 둘 수 있는 함수는 `IMMUTABLE`(언제나 같은 값을 내는 함수)입니다.[^vol] 이 `date_trunc`는 `STABLE`로 분류되어 있어[^pgproc] 여기에 해당하지 않습니다.

실행 계획에서도 C의 경계값은 상수로 계산되지 않은 채 PostgreSQL 쪽 `Filter`에 남았고, DuckDB에는 조건 없는 스캔만 넘어갔습니다(일부 생략).

```text
Aggregate
  ->  Custom Scan on public.ft_lineitem
        Filter: ((ft_lineitem.l_shipdate >= date_trunc('month'::text, ('1995-03-15'::date)::timestamp with time zone)) AND ...)
        ->  ICEBERG_SCAN
              Table: ft_lineitem
              Projections: l_extendedprice, l_shipdate
              Total Files Read: 84
```

약 6천만 행이 모두 PostgreSQL로 올라왔고, PostgreSQL이 이를 걸러 774,721행을 남겼습니다. 콜드의 62.1초에는 S3에서 560MB를 읽는 시간도 들어 있습니다. 하지만 S3를 전혀 읽지 않는 웜 캐시에서도 30.2초가 걸렸으니, 느린 이유가 S3 읽기만은 아닙니다.

반면 D처럼 `TIMESTAMP`를 넣으면 계산에 시간대가 끼어들지 않습니다. 그래서 경계값이 계획 단계에서 `1995-03-01`이라는 상수로 계산되고, `::date` 덕분에 열 타입과도 맞습니다. 그래도 전체 푸시다운은 되지 않았고, 계획에는 지원하지 않는 식으로 `date_trunc`가 적혀 있었습니다. 상수로 바뀌기 전의 쿼리를 기준으로 지원 여부를 판단하는 것으로 보입니다.

이 결과를 쿼리 작성 규칙으로 옮기면 다음과 같습니다.

- 기간 조건의 경계값은 애플리케이션에서 계산해 열과 같은 타입의 상수로 넣습니다. D의 방식은 `date_trunc`에 상수를 넣고 열이 `DATE`일 때만 확인한 결과입니다. Adelana의 측정에서는 `date_trunc('month', CURRENT_DATE - INTERVAL '1 month')`로 경계값을 만들자 파일 41개를 모두 읽었고, 상수로 바꾸자 1개만 읽었습니다.[^adelana]
- 경계값을 CTE(`WITH` 절)로 계산하지 않습니다. Adelana가 17.11에서 관찰한 바로는, 스캔만 넘어간 쿼리에서는 상수 조건만 Iceberg 스캔까지 내려갔습니다.[^adelana]
- `Custom Scan`이 맨 위에 있는지만 보지 말고 `EXPLAIN ANALYZE`의 `Total Files Read`도 봅니다.

## 5. query_mem을 올리면 왜 빨라질까요

### 이 인스턴스에서는 2GB마다 스레드가 하나씩 늘었습니다

한 달 치가 아니라 전체 기간을 집계하는 보고서라면 읽는 파일을 줄일 수 없습니다. 이때 볼 설정이 `aurora_analytics.query_mem`입니다. 이 값은 쿼리 하나가 쓸 수 있는 메모리의 상한입니다. 해시 테이블과 정렬, 집계의 중간 결과가 이 메모리에 담깁니다.[^param] 이름만 보면 메모리가 모자란 쿼리에만 효과가 있을 것 같지만 이 값은 스레드 수도 정합니다. AWS 문서는 쿼리 실행 스레드의 수를 사용자가 직접 정할 수 없고, Aurora가 메모리 한도에 맞춰 자동으로 조절한다고 설명합니다.[^res] 얼마를 주면 스레드가 늘어나는지는 문서에 나오지 않습니다.

직접 잰 쿼리는 TPC-H 1번 쿼리를 줄인 것으로, 약 6천만 행을 읽어 4개 그룹으로 집계합니다. TPC-H는 분석 데이터베이스를 비교할 때 흔히 쓰는 공개 벤치마크입니다. 병렬도는 실행 계획의 `Effective Parallelism` 값으로, 실행하는 동안 일한 스레드 수의 평균입니다.[^plan]

| `query_mem` | 병렬도 | 실행 시간(웜, 3회 중앙값) |
| --- | --- | --- |
| 기본값(약 3.83GB) | 1.0 | 3.77초 |
| 2GB | 1.0 | 3.73초 |
| 4GB | 2.0 | 1.95초 |
| 6GB | 3.0 | 1.41초 |
| 8GB | 3.9~4.0 | 1.36초 |
| 10GB | 4.0 | 1.34초 |
| 12GB | 4.0 | 1.38초 |

6GB를 넘기면 병렬도가 올라도 시간이 거의 줄지 않았습니다. 병렬도가 바뀌는 경계는 2GB의 배수였습니다. 1MB 차이로 한 번씩 확인해 보면 4095MB에서는 병렬도가 1.0, 4096MB에서는 2.0이었습니다. 6143MB와 6144MB는 2.0과 3.0으로, 8191MB와 8192MB는 3.0과 4.0으로 갈렸습니다. 병렬도를 스레드 수로 보면 측정값에 맞는 식은 다음과 같습니다.

```text
스레드 수 = query_mem ÷ 2GB (소수점 아래 버림, 최소 1, 이 인스턴스에서는 최대 4)
예) 5GB ÷ 2GB = 2.5 → 2개
```

이 식은 `db.r8gd.xlarge` 한 대에서 얻은 것이며 문서에 나온 규칙은 아닙니다. 더 큰 인스턴스에서도 같은지는 재지 않았습니다. DuckDB 문서는 스레드마다 메모리를 1~4GB씩 잡으라고 권하는데,[^duckenv] 여기서 나온 2GB도 그 범위 안입니다.

이 식에 기본값을 넣으면 스레드는 하나뿐입니다. 기본값은 다음 세 값 중 가장 작은 값입니다.[^param]

- 인스턴스 메모리의 12.5%
- 인스턴스 메모리의 3.125%에 8GiB를 더한 값
- 48GiB

32GB 인스턴스라면 첫 번째 값이 4GB(32 × 0.125), 두 번째 값이 9GB(32 × 0.03125 + 8)이므로 4GB가 기본값이 될 것 같습니다. 하지만 계산에 쓰는 메모리가 인스턴스 사양보다 조금 작아서 실제 값은 4,013,808kB, 약 3.83GB였습니다. 4GB에서 약 176MB가 모자라 병렬도가 1에 머문 셈입니다. 이 쿼리는 세션에서 한 줄을 바꾸는 것만으로 거의 두 배 빨라졌습니다.

```sql
SET aurora_analytics.query_mem = '4GB';
```

그룹이 1,500만 개인 집계(`GROUP BY l_orderkey`)에서도 값을 올리자 빨라졌습니다. 기본값에서 6.6초, 8GB에서 1.9초였습니다.

### 여럿이 함께 쓰면 이득이 줄어듭니다

그렇다면 모든 세션에 넉넉히 주면 될까요? 같은 쿼리를 세션 1개, 2개, 4개에서 동시에 돌렸습니다. 3회 측정하면서 회차마다 세션별 실행 시간의 평균을 냈고, 표의 시간은 그 세 값의 중앙값입니다.

| 동시 세션 | 기본값(약 3.83GB) | 12GB | 빨라진 정도 |
| --- | --- | --- | --- |
| 1개 | 3.76초 | 1.33초 | 2.8배 |
| 2개 | 3.85초 | 2.28초 | 1.7배 |
| 4개 | 5.20초 | 4.29초 | 1.2배 |

vCPU는 4개뿐입니다. 12GB 설정에서는 혼자 돌 때 쿼리 하나가 네 개를 모두 쓰지만, 네 세션이 동시에 돌면 스레드 16개가 vCPU 4개를 나눠 씁니다. 기본값에서는 세션마다 스레드가 하나라 네 세션이면 이미 스레드 4개가 돕니다. 12GB로 올려도 vCPU는 그대로 4개이므로 이득이 1.2배에 그친 것으로 보입니다. 같은 인스턴스에서 운영 쿼리도 돌고 있다면 그 쿼리도 CPU를 두고 경쟁합니다.

메모리도 따져야 합니다. AWS는 동시에 도는 쿼리의 `query_mem` 합계를 인스턴스 메모리의 약 30% 안으로 유지하라고 권합니다.[^conc] 32GB의 30%인 9.6GB 안에서 동시에 돌릴 수 있는 쿼리는 기본값이면 2개(9.6 ÷ 3.83 ≈ 2.5), 8GB면 1개이고, 12GB는 하나만으로도 넘습니다.

게다가 큰 값을 줘도 그대로 쓰이지 않을 수 있습니다. 실제 한도는 인스턴스 메모리에서 `shared_buffers`를 뺀 값을 넘지 못하고, `SHOW`는 실제 한도가 아니라 요청한 값을 보여 줍니다.[^res][^param] 이 인스턴스의 `shared_buffers`는 약 20.5GB였습니다. 사양의 32GB에서 빼면 약 11.5GB가 남습니다. 기본값 약 3.83GB가 메모리의 12.5%이므로 계산에 쓰인 메모리는 약 30.6GB(3.83 ÷ 0.125)이고, 여기서 빼면 약 10.2GB가 남습니다(반올림하기 전 값으로 계산). 어느 쪽이든 12GB보다 작으므로, 위 두 표의 12GB는 요청한 값이고 실제 한도는 그보다 작았을 것입니다.

인스턴스 메모리가 위험할 만큼 부족해지면 Aurora가 실행 중인 쿼리를 취소할 수도 있습니다. `rds_superuser` 역할의 쿼리는 이 취소에서 제외됩니다.[^res] 위의 동시 실행은 그 역할이 있는 마스터 계정으로 쟀으므로, 일반 계정에서도 취소 없이 끝난다는 뜻은 아닙니다.

동시 실행 때의 CPU·메모리 부담을 생각하면, 클러스터 전체 값을 올리기보다 무거운 쿼리를 돌리는 세션이나 역할에만 높은 값을 주는 편이 안전합니다. AWS도 문제를 해결할 수 있는 가장 좁은 범위에 설정하라고 권합니다.[^tune]

## 6. 한 트랜잭션에서 두 번 읽으면 같은 숫자가 나올까요

PostgreSQL의 `REPEATABLE READ`는 트랜잭션 안의 SELECT가 모두 같은 데이터를 보게 해 주는 격리 수준입니다. 내 트랜잭션이 시작된 뒤 다른 트랜잭션이 커밋한 변경은 보이지 않습니다.[^iso] 보고서처럼 여러 쿼리의 숫자가 서로 맞아야 할 때 씁니다.

Iceberg 외부 테이블에서도 그럴까요? AWS 문서에 따르면 외부 테이블을 로컬 테이블과 조인하는 쿼리는 다른 PostgreSQL 쿼리처럼 트랜잭션에 참여합니다.[^how] 스냅샷을 지정하지 않으면 최신 스냅샷을 읽는다고도 설명합니다.[^ft] 한 트랜잭션 안에서 Iceberg 스냅샷이 고정되는지는 밝히지 않습니다. 그래서 트랜잭션이 열려 있는 동안 다른 프로세스가 로컬 테이블과 Iceberg 테이블에 한 행씩 커밋하게 하고, 전후의 행 수를 비교했습니다.

| `REPEATABLE READ` 트랜잭션 안 | 외부 커밋 전 | 외부 커밋 후 |
| --- | --- | --- |
| 로컬 테이블 | 5행 | 5행 |
| Iceberg 외부 테이블 | 5행 | **6행** |

로컬 테이블은 약속대로 고정됐지만 Iceberg 외부 테이블에는 새 행이 보였습니다. `READ COMMITTED`에서는 둘 다 새 행이 보였는데, 이 격리 수준은 문장마다 새로 커밋된 데이터를 보므로 정상입니다.[^iso] Glue Data Catalog에 등록한 테이블로 확인한 결과이며, `SERIALIZABLE`은 시험하지 않았습니다.

보고서에서는 이 차이가 합계와 상세의 불일치로 드러납니다. `REPEATABLE READ` 트랜잭션에서 100원짜리 판매가 4건 있는 Iceberg 테이블의 합계를 구하고, 상세를 읽기 전에 외부에서 한 건이 커밋되는 상황입니다.

```text
합계 쿼리            → 400
(외부에서 1건 커밋)
상세 쿼리            → 100, 100, 100, 100, 100   (더하면 500)
```

해결책은 읽을 스냅샷을 직접 고정하는 것입니다. 외부 테이블을 만들 때 `snapshot` 옵션에 스냅샷 ID를 넣으면 됩니다.[^ft] ID는 `aurora_analytics_iceberg_snapshots()` 함수로 조회합니다. 이 함수는 외부 테이블의 소유자나 `rds_superuser`만 부를 수 있습니다.[^func] 이미 만든 외부 테이블이라면 `ALTER FOREIGN TABLE`로 바꿀 수 있습니다.[^ft]

```sql
CREATE FOREIGN TABLE ft_sales_closing ()
  SERVER aurora_analytics_server
  OPTIONS (
    location 'arn:aws:glue:<region>:<account-id>:table/<database>/sales',
    snapshot '<snapshot-id>'
  );
```

같은 시험에서 판매가 3건이던 더 이전 스냅샷을 고정한 외부 테이블도 읽어 봤습니다. 외부 커밋 전에 구한 합계는 300이었고, 커밋 뒤에 읽은 상세도 3건(더하면 300)이라 서로 맞았습니다. 위 보고서라면 합계를 구하기 전의 최신 스냅샷(판매 4건)을 고정하면 됩니다. Iceberg 스냅샷은 보존 설정에 따라 지워질 수 있으니, 고정한 스냅샷이 얼마나 오래 보존되는지도 확인해야 합니다.

Iceberg 테이블은 Aurora의 트랜잭션과 별개로 자기 스냅샷으로 버전을 관리합니다. 로컬 테이블과 레이크를 함께 읽어 숫자를 맞춰야 하는 작업이라면 격리 수준만 믿지 말고 스냅샷도 함께 고정해야 합니다.

## 7. 두 엔진의 경계에서 무엇이 어긋났을까요

같은 SQL이라도 두 엔진이 세부까지 똑같이 해석해야 답이 같습니다. 2026년 12월 23일에 나온 17.12와 18.7에는 이 기능의 중요한 안정성 수정 13건이 들어갔습니다.[^relnotes] 어디를 조심해야 하는지 알 수 있게, 수정 내용을 보고 아래 표에 성격별로 묶었습니다. 릴리스 노트에는 없는 분류입니다.

| 어긋난 곳 | 고친 문제의 예 |
| --- | --- |
| 값과 식의 해석 | `bpchar`(`char(n)`) 비교, `numeric`과 `real`을 섞은 `IN` 목록, 8자를 넘는 문자열의 `MIN`·`MAX`, 창 함수(window function)의 범위 |
| 로컬 테이블을 함께 읽을 때 | `IS NULL`과 다른 비교를 합친 필터, 비교 안에 `NOT`이 든 필터, `ORDER BY … DESC`와 `LIMIT` |
| 쿼리의 수명 주기 | 취소한 쿼리가 성공한 것처럼 불완전한 결과를 돌려줌, 준비된 문장(prepared statement)이 데이터 변경을 반영하지 않음 |
| 파일과 S3 읽기 | 두 종류의 삭제 파일이 섞인 Iceberg 테이블에서 지운 행이 나옴, S3 읽기 시간 초과가 오류 대신 빈 값이 됨 |

삭제 파일은 지운 행을 따로 적어 두는 Iceberg 파일입니다.

13건 가운데 3건은 로컬 테이블을 함께 읽는 쿼리에서 생기는 문제로 적혀 있습니다.[^relnotes] 로컬 데이터와 레이크를 한 문장으로 조인하는 것이 이 기능의 장점인데, 그 지점에 문제가 있었습니다. 17.11이나 18.6을 쓰고 있다면 성능을 조정하기 전에 버전부터 올리는 것이 좋습니다.

### pg_duckdb와는 무엇이 다를까요

PostgreSQL 안에 DuckDB를 넣는 오픈소스 확장으로 pg_duckdb가 있습니다. Franck Pachot은 같은 Parquet 파일에 같은 쿼리를 돌려 두 확장의 실행 계획을 비교했습니다. 연산자 이름은 물론 정수를 압축할 때 기준으로 삼는 값(1920)까지 같았습니다.[^pachot] 이 결과는 Aurora가 실제로 DuckDB의 실행 엔진을 쓴다는 점을 보여 줍니다. 다만 AWS가 pg_duckdb의 코드를 바탕으로 이 기능을 만들었는지는 공개 자료만으로 확인하기 어렵습니다.

하지만 사용자에게 열어 둔 기능의 범위는 다릅니다. Pachot의 비교에 따르면 pg_duckdb는 DuckDB SQL을 직접 부를 수 있고, 로컬 테이블만 읽는 쿼리도 DuckDB로 돌릴 수 있으며, 레이크에 파일을 쓸 수도 있습니다. Aurora의 이 기능으로는 외부 테이블을 거쳐 읽는 것만 할 수 있습니다.[^pachot] 로컬 테이블만 읽는 분석 쿼리는 이 기능의 대상이 아닙니다.

## 8. 어떻게 쟀을까요

- **환경**: 서울 리전, Aurora PostgreSQL 17.12, `aurora_analytics` 1.0.0, `db.r8gd.xlarge` 라이터 한 대(Aurora Standard 스토리지), `query_mem`과 `shared_buffers`는 따로 적은 경우를 빼면 기본값
- **데이터**: DuckDB의 TPC-H 생성기로 만든 SF10(데이터 크기 배율 10) `lineitem`에서 8개 열만 골라, 배송월로 파티션한 Iceberg 테이블 하나. 59,986,052행, 파일 84개, 약 660MB. Glue Data Catalog에 등록했습니다.
- **시간**: `EXPLAIN ANALYZE`의 `Execution Time`. 계획을 세우는 시간과 네트워크로 결과를 받는 시간은 들어가지 않습니다. 4절의 콜드 측정에서 계획 시간은 0.34~0.44초였습니다.
- **콜드**: 실행 직전에 `aurora_analytics_clear_cache()`로 캐시를 비웠습니다.
- **반복**: 시간 측정은 본문에 따로 적지 않았으면 3회입니다. 1MB 경계 확인과 6절의 격리 수준 시험은 조건마다 한 번 했습니다. `query_mem` 값을 비교한 측정은 순서의 영향을 줄이려고 회차마다 순서를 뒤집었고, 동시 실행 측정은 순서를 바꾸지 않았습니다.

이 수치는 공식 TPC-H 점수가 아니며, 열 수와 파일 배치가 다르면 시간도 달라집니다. 큰 로컬 테이블을 `POSTGRES_SCAN`으로 읽을 때의 성능과 Aurora Serverless v2에서의 동작은 재지 않았습니다.

AWS가 공개한 벤치마크를 읽을 때도 조건을 봐야 합니다. DAT450 발표에서는 TPC-H SF1000을 16xlarge 크기의 R8gd 인스턴스에서 한 세션으로 돌렸을 때 일반 PostgreSQL 테이블로 39시간, Iceberg로 20분이 걸렸다고 밝혔습니다. 발표자는 PostgreSQL이 이런 작업을 잘하도록 설계되지 않아 공정한 비교가 아니라고 덧붙였습니다.[^dat450]

## 정리

Aurora PostgreSQL의 DuckDB는 PostgreSQL 프로세스 안에서 돌지만, 두 엔진이 하나로 합쳐진 것은 아닙니다. 쿼리가 얼마나 넘어가는지, 조건이 파일을 고르는 데까지 쓰이는지, 어느 시점의 데이터를 읽는지를 따로 확인해야 합니다.

이 기능을 쓰고 있다면 다음을 점검해 보세요.

- 엔진 버전이 17.12나 18.7 이상인가요?
- `EXPLAIN (VERBOSE)` 결과에 `Unsupported Pushdown Expressions` 없이 전체가 넘어가나요?
- `EXPLAIN ANALYZE`의 `Total Files Read`가 필요한 기간만큼인가요?
- 기간 조건의 상수가 열과 같은 타입인가요?
- 오래 걸리는 쿼리의 `EXPLAIN (ANALYZE, VERBOSE)`에서 `Effective Parallelism`이 1.0에 머문다면 그 세션의 `query_mem`을 올릴 여유가 있나요? 값이 보이지 않으면 `aurora_analytics.track_detailed_metrics`를 켭니다.[^plan]
- 동시에 도는 쿼리의 `query_mem` 합계가 인스턴스 메모리의 30% 안인가요?
- 여러 쿼리의 숫자가 맞아야 하는 보고서라면 Iceberg 스냅샷을 고정했나요?

## 참고 자료

[^how]: [How it works — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-how-it-works.html). 2027-01-02 조회. 실행 구조, 미커밋 쓰기, 캐시 공유.
[^plan]: [Execution plan — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-execution-plan.html). 2027-01-02 조회. 두 가지 푸시다운, `Unsupported Pushdown Expressions`, `Effective Parallelism`.
[^res]: [Resource management — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-resource-management.html). 2027-01-02 조회. 쿼리 메모리와 실제 한도, 실행 스레드, 메모리 부족 시 쿼리 취소.
[^param]: [Configuration parameters — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-configuration-parameters.html). 2027-01-02 조회. `query_mem` 기본값 계산식.
[^tune]: [Tuning query_mem for your workload — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-tuning-query-mem.html). 2027-01-02 조회.
[^conc]: [Concurrency sizing — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-concurrency-sizing.html). 2027-01-02 조회.
[^mon]: [Monitoring — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-monitoring.html). 2027-01-02 조회. `AuroraAnalyticsExecute` 대기 이벤트와 스레드 수.
[^func]: [SQL functions reference — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-sql-functions-reference.html). 2027-01-02 조회.
[^cast]: [Joining foreign tables with local tables — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-local-table-casts.html). 2027-01-02 조회. 타입 변환과 정렬 규칙.
[^ft]: [Working with foreign tables — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-foreign-tables.html). 2027-01-02 조회. `snapshot` 옵션.
[^relnotes]: [Aurora PostgreSQL analytics updates — Release Notes for Aurora PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraPostgreSQLReleaseNotes/auroraanalytics.updates.html). 2027-01-02 조회. 2026-12-23 출시된 17.12·18.7의 변경 사항.
[^dat450]: [AWS re:Invent 2026 DAT450 발표 영상과 자동 자막 — re:Watch(비공식 사이트)](https://myrewatch.link/talk/S5FuCYcf3XI). 2027-01-02 조회. 프로세스 구조(26:01, 34:01), TPC-H SF1000 벤치마크(41:01~43:02).
[^adelana]: [How startups can query Iceberg and Parquet in S3 directly from Amazon Aurora PostgreSQL — AWS Builder Center](https://builder.aws.com/content/3KZ6hDrgJ0RQPotGWQ4BFaYyt5Q/). John Adelana(AWS), 2026-10-11 게시, 2026-10-25 수정, 2027-01-02 조회. Aurora PostgreSQL 17.11, `db.r8gd.xlarge`, 5,000만 행 Iceberg 테이블.
[^pachot]: [Amazon Aurora's analytics is gated DuckDB: comparison with open-source pg_duckdb — DEV](https://dev.to/franckpachot/amazon-auroras-analytics-is-duckdb-a-reproducible-side-by-side-with-pgduckdb-5343). Franck Pachot, 2026-10-05 게시, 2026-10-15 수정, 2027-01-02 조회. Aurora PostgreSQL 17.11과 pg_duckdb 1.1.1.
[^duckenv]: [Environment — DuckDB Documentation](https://duckdb.org/docs/1.5/guides/performance/environment). 2027-01-02 조회. 스레드당 메모리 권장값.
[^iso]: [Transaction Isolation — PostgreSQL 17 Documentation](https://www.postgresql.org/docs/17/transaction-iso.html). 2027-01-02 조회.
[^vol]: [Function Volatility Categories — PostgreSQL 17 Documentation](https://www.postgresql.org/docs/17/xfunc-volatility.html). 2027-01-02 조회. 상수 인자를 미리 계산할 수 있는 함수의 분류.
[^pgproc]: [pg_proc.dat — PostgreSQL 17 소스 코드](https://github.com/postgres/postgres/blob/REL_17_STABLE/src/include/catalog/pg_proc.dat). 2027-01-02 조회. `date_trunc(text, timestamptz)`의 `provolatile => 's'`.
[^iceberg]: [Iceberg Table Spec](https://iceberg.apache.org/spec/). 2027-01-02 조회. 스냅샷의 정의.
