---
date: 2027-01-02 15:15:15 +0900
title: "AWS, Aurora PostgreSQL에서 S3의 Iceberg·Parquet을 바로 조회하는 예제 공개… 잘못된 결과 문제는 17.12·18.7에서 수정"
category: news
subcategory: new release
excerpt: "AWS가 12월 31일 Aurora PostgreSQL에서 S3의 Iceberg·Parquet 데이터를 복사하지 않고 조회하는 예제를 공개했습니다. 9월 30일 정식 출시된 기능으로, Aurora 안에 들어 있는 DuckDB가 쿼리를 실행합니다. 결제 1억 건 집계가 첫 실행에 약 20초, 이후 약 4초 걸렸다는 AWS의 테스트 결과와 함께, 12월 23일 버전에서 고친 잘못된 결과 문제와 운영 전에 확인할 제약을 정리합니다."
last_modified_at: 2027-01-02 15:15:15 +0900
permalink: /news/:title/
image: /assets/img/og/aurora-postgresql-query-iceberg-parquet.png
---

AWS가 12월 31일(미국 시간) AWS Database Blog에 Amazon Aurora PostgreSQL에서 Apache Iceberg와 Parquet 데이터를 직접 조회하는 예제를 공개했습니다.[^blog] 한마디로 **S3에 쌓아 둔 데이터를 Aurora로 복사하지 않고, 운영 중인 테이블과 SQL 한 문장으로 조인하는 기능**입니다. 쿼리는 Aurora 안에 들어 있는 분석 엔진 DuckDB가 실행합니다.[^blog] 기능 자체는 2026년 9월 30일에 정식 출시됐습니다.[^wn] AWS 글은 카드 결제 사기를 조사하는 가상의 상황을 놓고 설정부터 조인, 과거 시점 조회, AI 에이전트 연결까지 차례로 보여 줍니다.[^blog]

> **한눈에 보기**
>
> - **무엇인가**: S3, S3 Tables, AWS Glue Data Catalog에 있는 Iceberg·Parquet 데이터를 Aurora PostgreSQL의 외부 테이블로 등록해 조회합니다. 외부 테이블에서는 읽기만 할 수 있습니다.[^blog][^limits]
> - **쓸 수 있는 곳**: Aurora PostgreSQL 17.11 이상과 18.6 이상이며 Aurora Serverless도 됩니다.[^blog] 출시 공지 기준으로 모든 상용 리전과 AWS GovCloud(US) 리전에서 쓸 수 있습니다.[^wn]
> - **요금**: 기능 자체에는 추가 요금이 없습니다. 쿼리가 더 쓰는 Aurora 컴퓨팅과 S3 요청 요금은 냅니다.[^ug]
> - **AWS 테스트 결과**: 결제 1억 건을 다른 두 테이블과 조인해 집계하는 데 첫 실행은 약 20초, 캐시를 읽는 이후 실행은 약 4초 걸렸습니다.[^blog]
> - **버전 주의**: 12월 23일에 나온 17.12와 18.7에서는 이 기능의 쿼리가 틀린 결과나 불완전한 결과를 돌려줄 수 있던 문제 등을 고쳤습니다.[^relnotes]

이 글은 AWS Database Blog의 12월 31일 글, 9월 30일 What's New 공지와 AWS News Blog 글, Amazon Aurora·Amazon S3 사용자 가이드, Aurora PostgreSQL 릴리스 노트를 2027년 1월 2일(KST)에 확인한 내용을 기준으로 썼습니다.

## 먼저 알아 둘 말

- **데이터 레이크(data lake)**: S3 같은 저장소에 대량의 데이터를 파일로 쌓아 둔 곳입니다.
- **Apache Parquet**: 데이터를 행이 아니라 열 단위로 모아 저장하는 파일 형식입니다. 열이 많은 테이블에서 몇 개만 필요한 쿼리라면 그 열만 읽으면 됩니다.
- **Apache Iceberg**: 여러 데이터 파일을 테이블 하나로 관리하는 공개 형식입니다. 쓰기가 일어날 때마다 그 시점의 테이블 상태를 스냅샷(snapshot)으로 남깁니다.[^blog]
- **Amazon S3 Tables와 AWS Glue Data Catalog**: S3 Tables는 Iceberg 테이블을 저장하고 관리하는 S3 기능입니다. Glue Data Catalog는 데이터 파일이 어디에 있고 어떤 열이 있는지 기록해 두는 목록입니다.
- **외부 테이블(foreign table)**: 데이터베이스 밖의 데이터를 일반 테이블처럼 조회하게 해 주는 PostgreSQL 기능입니다. 외부 테이블에는 스키마와 위치만 저장되고 데이터는 복사되지 않습니다.[^how]
- **DuckDB**: 열 단위로 데이터를 처리하는 오픈소스 분석 엔진입니다. 이 기능에서는 PostgreSQL 서버 프로세스 안에서 돌기 때문에 따로 설치하거나 관리하지 않습니다.[^how]

## PostgreSQL이 계획을 세우고 DuckDB가 실행한다

지금까지 레이크의 데이터를 운영 데이터와 함께 쓰려면 일정 주기로 Aurora에 복사하는 ETL(추출·변환·적재) 파이프라인을 만드는 경우가 많았습니다. AWS는 이렇게 하면 데이터가 중복 저장되고, 복사 주기 사이에는 사본이 원본보다 뒤처지며, 원본 스키마가 바뀌면 파이프라인이 깨진다고 지적했습니다.[^blog]

{% include diagram.html src="aurora-iceberg-query-path.svg" caption="외부 테이블이 들어간 쿼리가 Aurora 안에서 실행되는 경로" %}

외부 테이블이 들어간 쿼리를 받으면 PostgreSQL이 평소처럼 구문을 분석하고 계획을 세운 뒤 실행을 DuckDB에 맡깁니다. DuckDB는 필요한 열만 읽고, `WHERE` 조건에 맞지 않는 데이터는 가능한 한 건너뜁니다.[^blog][^how] 이렇게 데이터를 읽는 단계로 조건을 내려보내는 것을 푸시다운(pushdown)이라고 합니다. 자주 읽는 S3 데이터는 DB 인스턴스의 로컬 스토리지에 캐시로 남겨 모든 세션이 함께 씁니다.[^how]

DuckDB가 같은 프로세스에서 돌기 때문에 레이크와 Aurora 테이블을 조인하는 쿼리도 트랜잭션 하나로 처리되고, 쿼리를 실행한 세션이 아직 커밋하지 않은 데이터까지 볼 수 있습니다.[^blog] AWS는 이 동작을 이용해 새 결제를 `INSERT`만 해 두고 레이크의 1년 치 이력과 대조한 다음 `COMMIT`할지 `ROLLBACK`할지 정하는 예를 들었습니다.[^blog]

등록은 SQL로 합니다. 아래는 AWS 예제에서 Glue Data Catalog에 등록된 Parquet 테이블을 외부 테이블로 만들고, Aurora·Iceberg·Parquet 데이터를 한 번에 조인하는 부분입니다.[^blog] 괄호를 비워 두면 열 이름과 타입을 카탈로그에서 읽어 옵니다.

```sql
CREATE FOREIGN TABLE IF NOT EXISTS aurora_analytics.card_risk_scores ()
  SERVER aurora_analytics_server
  OPTIONS (
    location 'arn:aws:glue:<region>:<account-id>:table/risk_scoring/card_risk_scores'
  );

SELECT p.payment_id, p.amount,
       m.category,                                 -- S3 Tables (Iceberg)
       s.risk_score, s.risk_band, s.model_version  -- S3 (Parquet)
FROM   risk.payments p                             -- Aurora PostgreSQL
JOIN   aurora_analytics.merchants        m ON m.merchant_id = p.merchant_id
LEFT   JOIN aurora_analytics.card_risk_scores s ON s.card_hash = p.card_hash
WHERE  p.payment_id = 900000001;
```

테이블이 많다면 `IMPORT FOREIGN SCHEMA` 한 문장으로 S3 Tables 네임스페이스나 Glue 데이터베이스의 테이블을 한꺼번에 등록할 수 있습니다.[^ft]

## 1억 건 집계는 첫 실행 약 20초, 이후 약 4초

AWS는 합성 데이터로 예제를 구성했습니다. 최근 결제 1,000만 건은 Aurora 테이블에, 그 이전 1년 치 결제 1억 건은 S3 Tables의 Iceberg 테이블에 두었습니다. 표에 나오는 차지백(chargeback)은 카드 회원의 이의 제기 등으로 이미 처리된 결제가 취소되는 것을 말합니다. 글에 실린 실행 시간은 다음과 같습니다.[^blog]

| 쿼리 | 대상 데이터 | 실행 시간 |
| --- | --- | --- |
| 가맹점 업종별 차지백 비율 집계 | 결제 1억 건, 가맹점 152,830곳, 차지백 약 235만 건 | 첫 실행 약 20초, 이후 약 4초 |
| 커밋 전 결제 한 건 점검 | Aurora에 있는 해당 카드의 최근 24시간 결제, 레이크에 있는 해당 카드의 1년 이력과 위험 기기 목록 | 약 6.0초 |
| 결제 한 건에 업종과 위험 점수 붙이기 | Aurora, Iceberg, Parquet(점수 약 200만 건 중 해당 카드가 있을 수 있는 부분만 읽음) | 약 0.49초 |
| 미리 계산해 둔 구체화 뷰에서 가맹점 한 곳 조회 | Aurora에 저장된 120행 | 약 0.4밀리초 |

AWS가 적은 시간은 예제 데이터로 잰 값이고, 글에는 어떤 인스턴스 클래스를 썼는지 나오지 않습니다. 두 번째와 세 번째 쿼리는 캐시가 찬 상태에서 잰 것인지도 적혀 있지 않습니다. 그래서 다른 환경의 성능을 이 숫자로 짐작하기는 어렵습니다.

커밋 전 점검 쿼리는 카드의 1년 치 이력을 읽기 때문에, AWS는 이 쿼리가 분석가나 에이전트의 검토용으로는 알맞지만 결제 승인 경로에는 맞지 않는다고 밝혔습니다. 대신 위험이 큰 가맹점을 레이크에서 미리 계산해 구체화 뷰(materialized view, 쿼리 결과를 저장해 두는 뷰)로 Aurora에 두고, 승인할 때는 그 뷰만 읽는 방법을 제시했습니다. 고유 인덱스를 만들어 두면 `REFRESH MATERIALIZED VIEW CONCURRENTLY`로 읽기를 막지 않고 뷰를 갱신할 수 있습니다.[^blog]

## 12월 23일 버전에서 잘못된 결과 문제를 고쳤다

이 기능은 17.11과 18.6부터 쓸 수 있지만, 분석 기능 릴리스 노트를 보면 12월 23일에 나온 17.12와 18.7에 중요한 안정성 수정 13건이 들어갔습니다. 쿼리가 틀린 결과, 불완전한 결과, 또는 바뀌기 전 데이터를 돌려줄 수 있던 문제를 고친 것입니다. 그중 일부는 다음과 같습니다.[^relnotes]

- 8자보다 긴 문자열이 있는 텍스트 열에서 `MIN`과 `MAX`가 잘린 값을 돌려줄 수 있던 문제
- 로컬 테이블을 함께 읽는 쿼리에 `ORDER BY … DESC`와 `LIMIT`를 쓰면 행이 하나도 나오지 않을 수 있던 문제
- 위치 삭제 파일과 동등 삭제 파일이 모두 있는 Iceberg 테이블에서 이미 삭제된 행이 나올 수 있던 문제
- 취소한 쿼리가 성공한 것처럼 보이면서 불완전한 결과를 돌려주거나 저장할 수 있던 문제
- S3 읽기가 시간 초과됐을 때 오류 대신 빈 값이 나올 수 있던 문제

12월 31일에는 이전 마이너 버전의 패치인 17.11.3과 18.6.3도 나왔지만, 이 두 패치의 릴리스 노트에는 위 수정이 적혀 있지 않습니다.[^apgrel]

## 과거 시점 조회와 AI 에이전트 연결도 예제에 들어 있다

Iceberg 테이블은 외부 테이블을 만들 때 `snapshot` 옵션에 스냅샷 ID를 넣어 과거 상태를 조회할 수 있습니다. AWS는 결제 이력을 1,000만 건씩 열 번에 나눠 적재한 뒤 다섯 번째 스냅샷을 지정해 처음 5,000만 건만 있던 상태를 현재와 비교했습니다. `timestamp` 옵션으로 시각을 지정할 수도 있지만 두 옵션을 함께 쓸 수는 없습니다.[^blog] 시각은 외부 테이블을 만들 때 한 번 정해지고 쿼리할 때마다 바뀌지는 않습니다.[^ft]

다만 S3 Tables는 기본 설정에서 120시간(5일)이 지난 스냅샷을 만료시키되 최소 하나는 남깁니다.[^blog][^s3t] 더 오래된 상태를 조회해야 한다면 만료되기 전에 보존 설정을 바꿔야 합니다.[^blog]

AI 에이전트 예제에서는 모델이 SQL을 직접 쓰지 않습니다. 결제 정보와 근거를 JSON으로 돌려주는 함수와 판정을 기록하는 함수를 하나씩 만들고, 에이전트용 데이터베이스 역할에는 이 두 함수의 실행 권한만 줍니다. 에이전트가 무엇을 보고 무엇을 바꿀 수 있는지를 프롬프트에 맡기지 않고 데이터베이스가 통제하는 구조입니다.[^blog]

## 분석 쿼리는 운영 쿼리와 CPU·메모리를 나눠 쓴다

별도 클러스터가 없으므로 분석 쿼리도 같은 DB 인스턴스의 자원을 씁니다. 사용자 가이드는 외부 테이블 쿼리가 그 인스턴스의 다른 트래픽과 CPU·메모리를 두고 경쟁하므로, 분석을 많이 한다면 전용 리더 인스턴스에서 돌리라고 권합니다.[^inst] 읽기 쿼리는 라이터와 읽기 복제본 어디서나 실행할 수 있습니다.[^newsblog]

- **메모리**: 쿼리 하나가 쓸 수 있는 메모리는 `aurora_analytics.query_mem`으로 정합니다. 이 한도를 넘으면 중간 결과를 로컬 스토리지에 쓰면서 느려집니다. 인스턴스 전체의 메모리가 위험할 만큼 부족해지면 실행 중인 쿼리가 취소될 수 있습니다.[^res]
- **인스턴스 클래스**: 캐시와 중간 결과가 모두 로컬 스토리지를 씁니다. 사용자 가이드는 운영 환경이라면 `db.r8gd`처럼 로컬 NVMe가 있는 클래스를 고르라고 권합니다.[^inst]
- **캐시**: DB 인스턴스가 재시작하거나 페일오버하면 캐시가 비워져 처음 몇 번은 S3에서 다시 읽습니다.[^blog]
- **긴 쿼리**: 리더에서 돌리더라도 쿼리가 도는 동안에는 라이터의 `VACUUM`이 죽은 행을 회수하지 못합니다. 그래서 사용자 가이드는 분석용 리더에 `statement_timeout`을 걸어 두라고 안내합니다.[^reader]

조인 쿼리는 전체가 DuckDB로 넘어갈 때 가장 빠릅니다. 지원하지 않는 함수나 타입, 정렬 규칙(collation)이 끼어 있으면 외부 테이블을 읽는 부분만 DuckDB가 맡고 조인과 정렬은 PostgreSQL이 처리합니다.[^plan]

정렬 규칙은 인덱스 사용에도 영향을 줍니다. Iceberg 문자열은 C 정렬 규칙의 `text`로 들어옵니다. AWS는 Aurora의 텍스트 열도 `COLLATE "C"`로 선언하면 Aurora와 레이크의 결제를 합친 뷰 등을 조회하는 쿼리가 Aurora 테이블의 인덱스를 쓸 수 있다고 설명했습니다. 예제 데이터로 이 뷰에서 카드 하나를 찾는 데 `COLLATE "C"`를 쓰면 11밀리초, 기본 정렬 규칙을 쓰면 680밀리초가 걸렸습니다.[^blog] 다만 `COLLATE "C"`는 문자열을 바이트 값으로 비교하므로 `ORDER BY`나 범위 비교의 결과가 기존 정렬 규칙과 다를 수 있습니다.[^cast]

## 도입 전에 확인할 것

| 확인할 곳 | 확인할 것 |
| --- | --- |
| 엔진 버전 | 기능은 17.11·18.6부터 쓸 수 있지만, 잘못된 결과 문제를 고친 17.12·18.7 이상인지 봅니다.[^relnotes] |
| 기능 켜기 | `aurora_analytics.enabled`는 기본값이 `false`입니다. 바꾸면 재부팅 없이 적용되지만, 기본 파라미터 그룹을 쓰고 있었다면 사용자 지정 그룹으로 바꾸고 재부팅해야 합니다.[^prereq] 켠 뒤에는 데이터베이스에서 `CREATE EXTENSION aurora_analytics`를 실행합니다.[^blog] |
| IAM 역할과 네트워크 | 클러스터에 `AuroraAnalytics` 기능 이름으로 역할을 연결합니다. 프라이빗 서브넷이라면 S3로 가는 경로가 필요하고, Glue Data Catalog를 쓴다면 Glue로 가는 경로도 필요합니다.[^prereq] S3 Tables에서 `IMPORT FOREIGN SCHEMA`를 쓰려면 S3 Tables용 인터페이스 VPC 엔드포인트도 있어야 합니다.[^blog] |
| 데이터 위치 | 쿼리 하나는 한 리전의 S3 데이터만 읽을 수 있습니다.[^limits] |
| 데이터 타입 | `JSONB`, 배열, 범위, 네트워크, 기하, XML 타입 등은 외부 테이블에서 지원하지 않습니다.[^limits] |
| Lake Formation 권한 | Glue ARN으로 등록한 테이블을 Lake Formation이 관리한다면 클러스터의 역할에 테이블 전체의 `SELECT`와 데이터 위치의 `s3:GetObject` 권한이 있어야 합니다. 열·행·셀 단위 세부 권한은 지원하지 않습니다.[^limits] |
| 실행 계획 | `EXPLAIN VERBOSE`에서 맨 위에 `Custom Scan` 하나만 있으면 쿼리 전체가 DuckDB에서 실행됩니다.[^blog][^plan] |

## 생각: 복사를 없애는 기능이지 분석 시스템을 대신하는 기능은 아니다

저는 이 기능이 운영 데이터 한두 건을 레이크의 긴 이력과 대조하는 작업에 가장 잘 맞는다고 생각합니다. 이 대조를 위해 이력 전체를 Aurora로 복사하는 파이프라인을 유지하고 있었다면 없앨 수 있는지 검토해 볼 만합니다. 이력을 복사해 두지 않고도 아직 커밋하지 않은 행과 한 트랜잭션에서 대조할 수 있다는 점은[^blog] 분석 시스템을 따로 두는 구성에서는 얻기 어려운 장점이라고 봅니다.

반대로 많은 사람이 동시에 무거운 집계를 돌리는 용도로는 권하기가 조심스럽습니다. 같은 인스턴스에서 돌리면 분석 쿼리가 운영 쿼리와 CPU·메모리를 나눠 쓰기 때문입니다.[^inst] 저라면 전용 리더를 하나 두고 `statement_timeout`부터 건 다음 시작하겠습니다.

버전도 꼭 확인했으면 합니다. 느린 쿼리는 눈에 띄지만 틀린 결과는 오류 없이 지나갈 수 있습니다. 새로 시작한다면 17.12나 18.7 이상으로 올리고, 이미 17.11이나 18.6에서 쓰고 있다면 중요한 집계 몇 개를 다른 엔진의 결과와 비교해 보는 것이 좋겠습니다.

## 참고 자료

[^blog]: [Query Apache Iceberg and Parquet data from Amazon Aurora PostgreSQL — AWS Database Blog](https://aws.amazon.com/blogs/database/query-apache-iceberg-and-parquet-data-from-amazon-aurora-postgresql/). Ranjan Burman, Chandra Pathivada, Praneeth Kavuri, 2026-12-31 게시, 2027-01-02 조회.
[^wn]: [Aurora PostgreSQL now supports querying of Apache Iceberg and Parquet data — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/09/aurora-postgresql-query-apache-iceberg-and-parquet/). 2026-09-30 게시, 2027-01-02 조회. 정식 출시, 지원 버전과 리전.
[^newsblog]: [Amazon Aurora PostgreSQL now supports direct querying of Apache Iceberg and Parquet data in your data lake — AWS News Blog](https://aws.amazon.com/blogs/aws/amazon-aurora-postgresql-now-supports-direct-querying-of-apache-iceberg-and-parquet-data-in-your-data-lake/). Esra Kayabali, 2026-09-30 게시, 2027-01-02 조회.
[^ug]: [Querying Apache Iceberg and Parquet data directly in Aurora PostgreSQL — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/query-iceberg-and-parquet-data.html). 2027-01-02 조회. 기능 개요와 요금.
[^how]: [How it works — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-how-it-works.html). 2027-01-02 조회. 실행 구조, 푸시다운, 읽기 캐시.
[^relnotes]: [Aurora PostgreSQL analytics updates — Release Notes for Aurora PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraPostgreSQLReleaseNotes/auroraanalytics.updates.html). 2027-01-02 조회. 2026-12-23 출시된 17.12·18.7의 분석 기능 변경 사항.
[^apgrel]: [Amazon Aurora PostgreSQL updates — Release Notes for Aurora PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraPostgreSQLReleaseNotes/AuroraPostgreSQL.Updates.html). 2027-01-02 조회. 17.11.3, 18.6.3의 변경 사항.
[^ft]: [Working with foreign tables — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-foreign-tables.html). 2027-01-02 조회. `snapshot`·`timestamp` 옵션, `IMPORT FOREIGN SCHEMA`.
[^s3t]: [Maintenance for tables — Amazon S3 User Guide](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-tables-maintenance.html). 2027-01-02 조회. 스냅샷 보존 기본값.
[^inst]: [Choosing the right DB instance class — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-instance-class.html). 2027-01-02 조회.
[^res]: [Resource management — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-resource-management.html). 2027-01-02 조회. 쿼리 메모리, 디스크 스필, 메모리 부족 시 쿼리 취소.
[^reader]: [Using a dedicated reader instance for analytics — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-dedicated-reader.html). 2027-01-02 조회.
[^plan]: [Execution plan — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-execution-plan.html). 2027-01-02 조회. 전체 쿼리 푸시다운과 테이블 스캔 푸시다운.
[^cast]: [Joining foreign tables with local tables — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-local-table-casts.html). 2027-01-02 조회. 타입 변환과 정렬 규칙.
[^limits]: [Limitations — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-limitations.html). 2027-01-02 조회.
[^prereq]: [Prerequisites — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-analytics-prerequisites.html). 2027-01-02 조회. IAM 역할, VPC 엔드포인트, 파라미터 설정.
