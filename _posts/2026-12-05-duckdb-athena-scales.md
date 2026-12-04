---
date: 2026-12-05 02:15:00 +0900
title: "Amazon Athena에 DuckDB 엔진 프리뷰, 한 쿼리를 여러 대에 나누는 DuckDB Scales 첫 공개"
category: news
subcategory: new release
excerpt: "DuckLabs가 12월 1일 AWS re:Invent에서 Amazon Athena, powered by DuckDB 프리뷰와 DuckDB를 여러 머신으로 확장하는 분산 실행 확장 DuckDB Scales를 발표했습니다. Athena가 쿼리를 언제 여러 워커로 나누는지, 엔진 버전 3과 무엇이 다른지, 프리뷰·GA·오픈소스 일정을 정리합니다."
last_modified_at: 2026-12-05
permalink: /news/:title/
image: /assets/img/og/duckdb-athena-scales.png
---

DuckDB 개발을 이끄는 DuckLabs가[^press] 12월 1일 AWS re:Invent에서 여러 발표를 했습니다. 그중 하나는 Amazon Athena(S3의 데이터에 SQL을 돌리는 AWS의 서버리스 쿼리 서비스)에서 DuckDB를 관리형 서비스로 쓰는 Amazon Athena, powered by DuckDB이고 다른 하나는 DuckDB가 100TB를 넘는 워크로드를 여러 머신으로 나눠 처리하게 하는 확장(extension) DuckDB Scales입니다.[^duckdb-news] 두 가지 모두 프리뷰(Preview)입니다. DuckDB Scales는 Athena 안에서 먼저 제공되고 오픈소스 공개는 2027년 상반기로 예정돼 있습니다.[^duckdb-news][^ducklabs-blog]

DuckLabs는 2026년 9월부터 AWS의 자회사입니다. DuckDB는 MIT 라이선스의 독립 오픈소스 프로젝트로 남고 지식재산권은 DuckDB Foundation이 갖습니다.[^press]

이 글은 12월 1일에 올라온 DuckDB 블로그 공지, DuckLabs 블로그와 보도자료, Amazon Athena 사용 설명서의 DuckDB 문서를 2026년 12월 5일(KST)에 확인한 내용을 기준으로 합니다.

## Athena에서 DuckDB SQL을 서버리스로 돌린다

Amazon Athena, powered by DuckDB(Preview)는 Amazon S3와 AWS Glue Data Catalog(테이블 정의를 모아 두는 AWS의 메타데이터 저장소)의 데이터에 DuckDB로 SQL을 실행하는 서버리스 서비스입니다. 쿼리는 DuckDB의 SQL 방언(dialect)으로 쓰고 Athena가 Data Catalog에 자동으로 연결하므로 테이블을 다시 정의하거나 데이터를 옮기지 않고 기존 테이블을 조회할 수 있습니다.[^aws-overview] 워크그룹(workgroup, Athena에서 쿼리 설정을 묶는 단위)을 DuckDB로 바꾸거나 쿼리 하나만 엔진을 지정해 실행합니다.[^aws-what-is]

쿼리는 Athena 콘솔, AWS CLI와 SDK, SageMaker Unified Studio, Athena JDBC·ODBC·ADBC 드라이버에서 보낼 수 있습니다. 로컬 DuckDB 클라이언트에 Athena 확장을 쓰면 클라이언트에서 Athena로 쿼리를 보내고[^aws-overview] 그 결과를 로컬 데이터와 조인할 수 있습니다.[^aws-what-is] 결과는 Apache Arrow 형식으로도 받을 수 있습니다.[^aws-overview]

AWS 문서는 용도로 다음을 듭니다.[^aws-overview]

- **대화형 분석**: 엔진 버전 3처럼 S3의 데이터에 대화형으로 SQL을 돌립니다.
- **많은 쿼리를 보내는 작업과 에이전트**: AI 에이전트처럼 쿼리를 많이 보내는 워크로드에 빠르고 저렴하게 답합니다.
- **로컬에서 만들고 Athena에서 키우기**: 로컬 DuckDB 클라이언트로 쿼리를 만든 뒤 Athena 확장으로 더 큰 데이터에 돌립니다.
- **열린 형식**: Data Catalog를 거쳐 Apache Iceberg 테이블 형식 v3와 Parquet 테이블을 조회하고, 데이터는 S3에 그대로 둡니다.

Athena에는 이미 Trino 기반 SQL 엔진과 별도의 Apache Spark 환경이 있고 DuckDB 엔진은 그 옆에 실행 방식을 하나 더 더한 것입니다.[^press] 보도자료는 Athena, powered by DuckDB가 1GB TPC-DS 벤치마크에서 Athena 엔진 버전 3보다 2배 빠르고 쿼리당 비용이 50% 낮다고 밝혔습니다.[^press]

## DuckDB Scales는 단계를 나눠 워커에 맡긴다

DuckDB Scales는 DuckDB가 분산 실행을 하게 하는 확장입니다. 데이터는 Amazon S3 같은 오브젝트 스토리지에 DuckLake나 Iceberg 형식으로 놓이고 기본 테이블 형식은 DuckLake입니다.[^ducklabs-blog]

코디네이터(coordinator, 쿼리를 받아 작업을 나눠 주는 노드)는 최적화한 논리 계획을 여러 단계(stage)로 쪼개고 각 단계의 입력이 준비됐는지 추적합니다. 워커는 특정 입력 파일에 대한 독립된 SQL 문장 하나를 작업(task)으로 받아 로컬에서 계획을 세우고 여러 스레드를 써서 실행할 수 있습니다. 단계 사이의 결과는 워커끼리 직접 주고받지 않고 공유 오브젝트 스토리지에 파일로 써서 넘깁니다.[^ducklabs-blog]

DuckLabs 블로그는 집계 쿼리를 예로 듭니다. 각 워커가 테이블 파일 중 자기 몫을 읽으며 그룹별 부분 집계를 만들고 그룹 컬럼의 해시로 나눈 버킷(bucket)에 부분 결과를 써서 같은 그룹이 같은 버킷에 모이게 합니다. 다음 단계에서 워커가 버킷 하나씩을 맡아 최종 집계값을 만들고 코디네이터가 이를 모아 클라이언트에 돌려줍니다.[^ducklabs-blog]

{% include diagram.html src="duckdb-scales-aggregate.svg" caption="집계 쿼리는 부분 집계와 최종 집계 두 단계로 나뉘고 버킷 파일로 이어진다" %}

- **추측 실행(speculative execution)**: 쿼리 전체를 코디네이터 옆의 DuckDB 프로세스 하나에서 돌리면서 몇 초 뒤 클러스터에서 분산 계획을 시작합니다. 먼저 끝난 쪽을 쓰고 다른 쪽은 취소하므로 작은 쿼리는 분산 계획이 아예 시작되지 않는 경우가 많습니다.[^ducklabs-blog]
- **장애 허용**: 작업은 오브젝트 스토리지에서 읽어 오브젝트 스토리지에 쓰는 SQL 쿼리여서 멱등(idempotent, 여러 번 실행해도 결과가 같은)하고 최소 한 번(at least once) 전달됩니다. 실패한 작업은 다시 실행하고 먼저 커밋한 시도의 결과만 남깁니다. 데이터가 한쪽에 몰리는 쏠림(skew)도 처리한다고 밝혔습니다.[^ducklabs-blog]
- **쓰기**: 워커가 데이터 파일을 병렬로 쓰고 코디네이터가 문장마다 메타데이터를 한 번 커밋합니다.[^ducklabs-blog]
- **작은 쿼리**: 쿼리마다 수백 밀리초의 고정 비용이 있어 작은 쿼리는 일반 DuckDB가 더 빠릅니다. 이때는 추측 실행의 로컬 실행이 먼저 끝납니다.[^ducklabs-blog]

코디네이터와 워커 사이의 통신에는 Quack을 쓸 수 있지만 그것만 쓰는 것은 아닙니다. Firecracker 마이크로VM 묶음에 워커를 띄우고 별도의 작업 큐로 통신하는 배치도 가능합니다.[^ducklabs-blog]

## TPC-H 100TB를 256노드에서 중앙값 57.1초에 돌렸다

DuckLabs는 TPC-H 벤치마크의 스케일 팩터(scale factor) 100,000 데이터셋으로 DuckDB Scales를 측정했습니다. CSV로 100TB, 전체 약 8,660억 행입니다. 측정은 AWS Graviton4 EC2 인스턴스와 S3 Express One Zone에서 했고 코디네이터는 r8g.16xlarge(64 vCPU, 512GiB), 워커는 r8g.8xlarge(32 vCPU, 256GiB)였습니다.[^ducklabs-blog]

- **확장성**: 집계 위주인 Q1은 워커 64대에서 37.5초, 128대에서 21.1초(1.78배), 256대에서 11.1초(3.38배, 효율 84%)가 걸렸습니다. 스캔 속도는 전체로 초당 약 540억 행이었습니다.[^ducklabs-blog]
- **22개 쿼리 전체**: 256노드 클러스터에서 쿼리 런타임 중앙값이 57.1초였습니다. 1년여 전 단일 노드 DuckDB 1.4 LTS를 i8g.48xlarge(192 vCPU, 1.5TB RAM) 한 대에서 같은 데이터셋으로 돌렸을 때는 22개 쿼리를 모두 마쳤고 중앙값이 1.19시간이었습니다.[^ducklabs-blog]

## Athena가 여러 워커로 나누는 쿼리는 읽기 전용 SELECT다

Athena 문서에 따르면 DuckDB는 쿼리를 워커 하나에서 돌리거나 여러 워커에 나눠 돌리고 어느 쪽이든 결과는 같습니다. 어느 쪽을 쓸지는 문장의 종류, 쿼리가 읽는 데이터, Athena가 DPU(Athena가 쿼리에 배정하는 컴퓨팅 단위) 범위 안에서 고른 컴퓨팅에 따라 정해집니다.[^aws-exec] 보도자료는 고객이 실행 방식을 고르거나 인프라를 관리할 필요가 없다고 설명합니다.[^press]

여러 워커로 나뉠 수 있는 쿼리는 Glue Data Catalog의 Iceberg 테이블이나 Parquet로 저장된 Hive 테이블을 읽는 읽기 전용 쿼리입니다. 워커 하나는 지금 최대 4 DPU를 쓰고 워커가 하나 늘 때마다 4 DPU가 더해집니다. `max-dpu-count`가 8 DPU 이상이거나 설정되지 않았을 때만 여러 워커로 나뉩니다. Athena가 4 DPU보다 작은 워커를 고르거나 추가 워커가 제때 준비되지 않아도 워커 하나에서 돌 수 있습니다.[^aws-exec] 워커 하나에서 도는 쿼리에는 다음과 같은 것이 있습니다.[^aws-exec]

- `SELECT`가 아닌 문장: `CREATE TABLE AS SELECT`, `INSERT`, `UPDATE`, `DELETE`, `COPY ... TO`, DDL, `SHOW`, `DESCRIBE`, `EXPLAIN` 등
- `read_parquet`, `read_csv`, `iceberg_scan`, `FROM 's3://...'`처럼 S3 경로로 파일을 읽는 쿼리(테이블을 함께 읽어도 마찬가지)
- 뷰나 Avro·JSON·CSV나 그 밖의 구분자 텍스트로 저장된 Hive 테이블을 읽는 쿼리
- binary 컬럼이 있는 Parquet Hive 테이블, `filename`·`file_row_number` 컬럼이 있는 Iceberg 테이블을 읽는 쿼리
- `ASOF JOIN`, `POSITIONAL JOIN`, `UNPIVOT`, 리스트·배열의 `UNNEST`, `DISTINCT ON`, `WITH RECURSIVE`, 샘플링, 각 테이블의 컬럼끼리 비교하는 조건이 아닌 조건(예: 같음 비교 여러 개를 OR로 묶은 조건)으로 하는 조인
- Iceberg 메타데이터 함수, `iceberg_truncate`, 큰 입력에 쓴 `max(x, n)` 같은 top-N 집계나 `reservoir_quantile`

DuckLabs 블로그는 DuckDB Scales가 `INSERT`·`DELETE`·`UPDATE`도 실행할 수 있고 Athena에서는 지금 Glue Data Catalog의 Iceberg 테이블에서 지원된다고 적었습니다.[^ducklabs-blog] Athena 문서는 현재 `SELECT`가 아닌 문장을 워커 하나에서 돌리는 쿼리로 분류합니다.[^aws-exec]

## 엔진 버전 3에서 옮길 때 달라지는 점

DuckDB 엔진의 쿼리는 SQL 문장 하나여야 하고 문장이 여럿인 요청은 실패합니다. 쿼리마다 그 쿼리만 쓰는 격리된 서버리스 용량에서 돌기 때문에 앞 쿼리의 상태가 다음 쿼리로 이어지지 않고 `SET`, `USE`, `ATTACH`, `BEGIN`, `CREATE MACRO` 같은 세션 문장은 지원되지 않거나 효과가 남지 않습니다. 메모리 한도, 스레드 수, 세션 시간대(UTC 고정) 같은 설정은 바꿀 수 없습니다. 문법 오류는 제출할 때가 아니라 실행할 때 드러납니다.[^aws-sqlref] 대신 FROM을 앞에 쓰는 쿼리, `GROUP BY ALL`, `QUALIFY`, `PIVOT` 같은 오픈소스 DuckDB의 SQL 확장을 쓸 수 있습니다.[^aws-sqlref]

카탈로그를 다루는 문장도 다릅니다.[^aws-glue]

- **데이터베이스**: DuckDB에서는 데이터베이스를 스키마(schema)라고 부르므로 `CREATE DATABASE` 대신 `CREATE SCHEMA`를 씁니다. 기본 데이터베이스는 `USE`가 아니라 쿼리 실행 컨텍스트로 정합니다.
- **테이블 생성과 파티션**: `CREATE TABLE ... WITH (type = 'HIVE', format = ..., location = ...)`처럼 저장 설정을 `WITH` 절에 씁니다. `MSCK REPAIR TABLE`은 `CALL glue_repair_table(...)`로, `SHOW PARTITIONS`는 `glue_partitions(...)`로 바뀝니다.
- **결과 내보내기**: `UNLOAD` 대신 `COPY (SELECT ...) TO`를 씁니다.
- **`DROP TABLE`**: Glue Data Catalog의 Hive·Iceberg 테이블은 카탈로그 항목만 지우고 데이터 파일은 S3에 남깁니다. 엔진 버전 3은 Iceberg 테이블의 데이터와 메타데이터 파일을 지웁니다. S3 Tables의 테이블은 데이터도 지웁니다.
- **지원하지 않는 것**: DuckDB는 Delta Lake와 Hudi 테이블을 지원하지 않습니다. Iceberg의 `MERGE INTO`·`OPTIMIZE`·`VACUUM`, Iceberg 테이블 위의 뷰, 다른 계정의 카탈로그와 Lake Formation, 페더레이션 카탈로그(데이터 소스 커넥터)는 이번 프리뷰에서 쓸 수 없습니다.
- **Iceberg 형식 버전**: DuckDB는 Iceberg 형식 버전 1을 읽고, 버전 2와 3을 읽고 씁니다. 엔진 버전 3은 형식 버전 3 테이블을 읽지 못하고 테이블 버전은 내릴 수 없으므로, 엔진 버전 3도 읽는 테이블은 형식 버전 2로 둬야 합니다.

권한도 확인해야 합니다. S3 경로로 파일을 읽고 쓰는 쿼리는 Glue Data Catalog를 거치지 않아서 Glue나 Lake Formation의 테이블 권한이 적용되지 않고 쿼리를 실행하는 주체의 S3 IAM 권한만 적용됩니다. `aws:CalledVia` 조건 키로 Athena가 보낸 요청에만 S3 접근을 허용한 정책이어도 마찬가지입니다.[^aws-glue] 쿼리 결과는 기본적으로 Athena가 관리하며 24시간 뒤 자동으로 지워지고 고객이 관리하는 S3 버킷에 저장할 수도 있습니다. Arrow 형식으로 결과를 스트리밍하는 `GetQueryResultStream`은 Athena가 관리하는 결과에서만 쓸 수 있습니다.[^aws-results]

## 프리뷰부터, GA와 오픈소스 공개는 2027년 예정

Amazon Athena, powered by DuckDB는 지금 프리뷰입니다. DuckDB 블로그는 GA(General Availability, 정식 출시)를 2027년으로 예정한다고 적었고[^duckdb-news] 보도자료는 GA 목표를 현재 2027년 상반기로 잡고 있다고 밝혔습니다.[^press] 지원 리전과 프리뷰에서 지원하는 범위는 Athena 문서의 별도 페이지에서 안내합니다.[^aws-what-is]

DuckDB Scales는 Athena에서 프리뷰로 먼저 나왔습니다. DuckLabs는 배포 환경을 하나로 두면 분산 엔진을 다듬는 데 집중할 수 있어 Athena에 먼저 내놓았다고 설명합니다. 오픈소스 공개는 2027년 상반기에 문서와 함께 할 예정이고 장기 목표는 클라우드, 온프레미스, 휴대용 기기 등 DuckDB가 도는 곳이면 어디서나 Scales가 돌게 하는 것입니다.[^ducklabs-blog] 보도자료도 2027년 상반기 공개를 밝히며 그 시점을 Athena DuckDB 엔진의 GA(현재 2027년 상반기 목표)에 맞춘다고 적었습니다.[^press]

DuckLabs는 AWS의 Athena·Redshift 팀과 DuckDB가 두 서비스에 연결하는 확장도 만들고 있고 Athena 확장과 Redshift 확장은 AWS 서비스 저장소에서 받을 수 있습니다.[^duckdb-news]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 운영 워크로드에 쓰려는 사용자 | 프리뷰 상태, GA는 2027년 예정 |
| 큰 쿼리를 분산으로 돌리려는 사용자 | Glue의 Iceberg·Parquet Hive 테이블을 읽는 `SELECT`인지, `max-dpu-count`가 8 이상이거나 미설정인지 |
| 엔진 버전 3 쿼리를 옮기는 사용자 | `UNLOAD`·`MSCK REPAIR TABLE`·`USE` 대체 문장, `DROP TABLE` 뒤 남는 S3 파일 |
| 엔진 버전 3과 테이블을 함께 쓰는 사용자 | Iceberg 형식 버전 2 유지 |
| Lake Formation으로 권한을 관리하는 사용자 | S3 경로 읽기·쓰기는 테이블 권한을 거치지 않음 |
| 직접 Scales를 띄우려는 사용자 | 오픈소스 공개는 2027년 상반기 예정 |

## 생각: 분산을 붙여도 기본은 한 대에서 돈다

여기서부터는 개인적인 생각입니다.

DB 엔지니어로서 가장 눈에 띄는 설계는 추측 실행입니다. 분산 엔진은 작은 쿼리에도 계획을 나누고 노드를 띄우는 비용을 내기 쉬운데, DuckDB Scales는 같은 쿼리를 한 프로세스에서 먼저 돌리고 몇 초 뒤에야 분산 계획을 시작합니다.[^ducklabs-blog] 대부분의 쿼리는 지금처럼 한 대에서 끝내고 꼬리에 있는 큰 쿼리만 클러스터로 넘기겠다는 뜻으로 읽힙니다. 워커끼리 직접 통신하지 않고 오브젝트 스토리지의 파일로 중간 결과를 넘기는 구조도 같은 방향입니다. 작업이 멱등이라 실패하면 다시 돌리면 되므로 장애 처리가 단순해집니다.[^ducklabs-blog]

다만 지금 Athena에서 분산되는 범위는 좁습니다. Glue 테이블을 읽는 `SELECT`만 여러 워커로 나뉘고 `read_parquet`나 `FROM 's3://...'`로 파일을 바로 읽는 쿼리, `ASOF JOIN`, 쓰기 문장은 워커 하나에서 돕니다.[^aws-exec] 로컬에서 S3 경로로 짜 둔 쿼리를 그대로 Athena에 올리면 분산되지 않을 수 있으니, 큰 쿼리는 Iceberg나 Parquet Hive 테이블로 등록해 두는 편이 맞다고 봅니다.

옮길 때 더 조심할 부분은 권한과 삭제입니다. S3 경로 읽기·쓰기가 Lake Formation의 테이블 권한을 거치지 않고, Iceberg 테이블의 `DROP TABLE`이 엔진 버전 3과 달리 S3 파일을 남깁니다.[^aws-glue] 앞의 것은 권한 설계의 빈틈이 되고 뒤의 것은 지운 줄 알았던 데이터가 남는 문제가 됩니다. 프리뷰이고 GA도 2027년 예정이니,[^duckdb-news] 당장은 엔진 버전 3을 그대로 두고 일부 워크그룹에서 쿼리와 IAM 정책을 시험해 보는 정도가 알맞다고 생각합니다.

## 참고 자료

[^duckdb-news]: [DuckDB Scales and DuckDB in Amazon Athena — DuckDB Blog](https://duckdb.org/2026/12/01/duckdb-scales.html). 2026-12-01 게시. re:Invent 발표 요약, Athena 프리뷰와 GA 2027년 예정, DuckDB Scales 오픈소스 2027년 상반기 예정, Athena·Redshift 확장.
[^ducklabs-blog]: [DuckDB Scales: DuckDB for the Long-Tail of Workloads — DuckLabs](https://ducklabs.com/news/2026/12/01/duckdb-scales/). 2026-12-01 게시. 코디네이터·워커 구조, 추측 실행, 분산 집계, 장애 허용, TPC-H SF100,000 측정 결과, 공개 계획과 FAQ.
[^press]: [DuckLabs Introduces DuckDB Scales, Extending DuckDB Analytics Beyond a Single Machine — DuckLabs](https://ducklabs.com/press/ducklabs-introduces-duckdb-scales/). 2026-12-01 보도자료. DuckLabs의 AWS 자회사 편입, DuckDB 라이선스와 지식재산권, Athena의 기존 엔진, TPC-DS 1GB 비교, GA·오픈소스 목표 시점.
[^aws-overview]: [Use Amazon Athena, powered by DuckDB — Amazon Athena User Guide](https://docs.aws.amazon.com/athena/latest/ug/use-duckdb.html). 서비스 개요, 쿼리를 보낼 수 있는 클라이언트, 용도, Data Catalog 자동 연결, Arrow 결과.
[^aws-what-is]: [Overview — Amazon Athena, powered by DuckDB](https://docs.aws.amazon.com/athena/latest/ug/duckdb-what-is.html). 워크그룹 전환과 쿼리별 엔진 지정, Athena 확장, 리전·제약 사항 안내 페이지.
[^aws-exec]: [Query execution — Amazon Athena, powered by DuckDB](https://docs.aws.amazon.com/athena/latest/ug/duckdb-query-execution.html). 워커 하나와 여러 워커 중 실행 방식을 정하는 조건, DPU 한도, 워커 하나에서만 도는 쿼리 목록.
[^aws-glue]: [Work with the AWS Glue Data Catalog — Amazon Athena, powered by DuckDB](https://docs.aws.amazon.com/athena/latest/ug/duckdb-glue-catalog.html). 카탈로그·테이블 유형별 지원 작업, 엔진 버전 3과의 차이, Iceberg 형식 버전, S3 경로 읽기·쓰기의 권한, 프리뷰 제약.
[^aws-results]: [Work with query results — Amazon Athena, powered by DuckDB](https://docs.aws.amazon.com/athena/latest/ug/duckdb-query-results.html). 관리형 결과와 고객 버킷, 24시간 보관, `GetQueryResults`·`GetQueryResultStream`.
[^aws-sqlref]: [SQL reference — Amazon Athena, powered by DuckDB](https://docs.aws.amazon.com/athena/latest/ug/duckdb-sql-reference.html). 쿼리 실행 방식, 지원하지 않는 세션 문장, 바꿀 수 없는 설정, 오픈소스 DuckDB SQL 확장.
