---
date: 2026-12-05 01:00:00 +0900
title: "ClickHouse 26.11, 리눅스 바이너리 정적 링크와 비용 기반 JOIN 순서 최적화 기본 적용"
category: news
subcategory: new release
excerpt: "ClickHouse가 11월 24일 26.11을 냈습니다. 리눅스 바이너리가 공유 라이브러리 없이 도는 정적 링크로 바뀌었고, JOIN 순서를 비용으로 고르는 DPsub 알고리즘이 기본이 됐으며 INSERT ... RETURNING이 들어갔습니다. 주요 변경과 올리기 전에 확인할 하위 호환 변경을 정리합니다."
last_modified_at: 2026-12-05
permalink: /news/:title/
image: /assets/img/og/clickhouse-26-11-release.png
---

ClickHouse가 11월 24일 26.11을 냈습니다.[^changelog] 리눅스용 x86-64·ARM64 바이너리가 호스트의 공유 라이브러리 없이 도는 정적 링크로 바뀌었고 여러 테이블을 JOIN할 때 순서를 비용으로 고르는 DPsub 알고리즘이 기본값이 됐습니다. 삽입하는 데이터에 바로 SELECT를 돌려 결과를 돌려받는 `INSERT ... RETURNING`도 들어갔습니다.[^blog] 릴리스 블로그는 새 기능 95개, 성능 개선 364개, 버그 수정 932개를 꼽았고 변경 기록에는 하위 호환을 깨는 변경이 48건 있습니다.[^blog][^changelog]

26.11은 LTS(Long Term Support, 장기 지원) 릴리스가 아닙니다. 가장 최근 LTS는 8월 27일에 나온 26.8입니다.[^changelog]

이 글은 12월 4일에 올라온 26.11 릴리스 블로그와 공식 변경 기록을 2026년 12월 5일(KST)에 확인한 내용을 기준으로 합니다.

## 리눅스 바이너리가 공유 라이브러리 없이 돈다

ClickHouse는 오래전부터 실행 파일 하나로 배포됐지만 리눅스에서는 호스트에 설치된 공유 라이브러리에 의존했습니다. 26.11부터 x86-64·ARM64 리눅스 바이너리는 musl libc로 정적 링크됩니다.[^blog] 블로그가 `ldd`(실행 파일이 쓰는 공유 라이브러리를 보여 주는 명령)로 비교한 결과를 보면 26.10 Docker 이미지의 바이너리는 `libc.so.6`, `libpthread.so.0`, `libm.so.6` 등을 가리켰고 26.11 이미지에서는 `statically linked`만 나옵니다.[^blog] 변경 기록에는 musl 빌드를 packed relative relocation으로 링크해 바이너리가 34MB 줄고 콜드 스타트가 빨라졌다는 항목도 있습니다.[^changelog]

## JOIN 순서를 비용으로 고르는 DPsub가 기본

여러 테이블을 JOIN할 때 어떤 순서로 붙이느냐에 따라 처리할 행 수가 크게 달라집니다. 26.11은 동적 계획법(dynamic programming)으로 여러 JOIN 순서의 예상 비용을 비교해 가장 싼 계획을 고르는 DPsub를 기본 알고리즘으로 씁니다. 이전 기본이던 탐욕(greedy) 방식은 한 번에 하나씩 고르다 보니 전체로는 더 비싼 계획이 나올 수 있었습니다.[^blog] 설정값은 `query_plan_optimize_join_order_algorithm = 'dpsub,greedy'`이고 JOIN하는 테이블이 12개를 넘으면 탐욕 방식을 씁니다.[^changelog]

순서를 바꾸는 대상도 넓어졌습니다. 이제 LEFT·RIGHT·FULL 외부 조인과 SEMI·ANTI 조인도 재배치 후보가 되고 결과가 달라지는 재배치는 충돌 탐지기(conflict detector)가 걸러 냅니다.[^blog] DPsub는 테이블의 정렬 순서도 고려해 내부 등가 조인마다 해시 조인과 `full_sorting_merge` 중 싼 쪽을 고릅니다.[^changelog]

해시 조인 구현도 바뀌었습니다. `hash`와 `parallel_hash`가 하나로 합쳐져 `parallel_hash`는 `hash`의 별칭이 됐습니다. 해시 테이블을 여러 스레드로 나눠 만들지는 알고리즘 이름이 아니라 `parallel_hash_join_threshold`와 오른쪽 테이블의 예상 크기로 정합니다. 병렬로 만든 조인은 행 순서가 달라지거나 `ANY`에서 다른 행을 고를 수 있어서 순서가 중요하면 `ORDER BY`를 붙여야 합니다.[^changelog]

## 넣은 데이터를 바로 집계하는 `INSERT ... RETURNING`

`INSERT ... RETURNING`은 삽입 중인 데이터에 SELECT를 돌려 그 결과를 같은 쿼리의 응답으로 돌려줍니다. `DEFAULT`나 `MATERIALIZED` 식으로 삽입 시점에 만들어지는 컬럼 값도 받을 수 있습니다.[^blog] `RETURNING` 안의 SELECT에서 대상 테이블 이름(또는 `FROM` 생략)은 이미 저장된 행 전체가 아니라 이번에 들어오는 배치를 가리킵니다.[^blog][^changelog] 블로그는 2010년 Amazon 리뷰 파일을 넣으면서 넣은 건수, 날짜 범위, 평균 별점, 긍정 리뷰 수를 한 번에 돌려받는 예제를 보여 줍니다.[^blog]

## 집계·Parquet·Iceberg 읽기가 빨라졌다

26.8에서 기본이 된 적응형 집계기(adaptive aggregator)는 서로 다른 키가 많은 `GROUP BY`를 빠르게 처리합니다. ClickHouse는 26.11의 적응형 집계기가 ClickBench 집계 쿼리 13개를 64스레드로 돌렸을 때 기하평균 1.62배, 디스크로 내리는(spill) 집계에서는 평균 5.83배 빨라졌다고 밝혔습니다.[^blog][^changelog] 블로그의 1억 행 예제에서는 적응형 집계기를 켰을 때 쿼리가 약 3.8배 빨랐고 최대 메모리는 약 9분의 1이었습니다.[^blog]

26.10에서 실험 기능으로 들어온 컬럼 캐시(columns cache, 압축을 풀고 역직렬화한 컬럼 데이터를 메모리에 두는 캐시)는 로컬 디스크와 오브젝트 스토리지의 Parquet 파일로 넓어졌습니다. S3의 Parquet 파일 두 개를 읽는 블로그 예제에서는 캐시를 끈 가장 빠른 실행이 7.3초, 캐시를 채운 뒤에는 118밀리초였습니다.[^blog]

Iceberg 테이블을 읽을 때 매니페스트와 Parquet·ORC 데이터 파일마다 보내던 HEAD 요청도 없앴습니다. 데이터 파일 크기는 Iceberg 메타데이터에 적힌 값을 씁니다. 데이터 파일 60개, 매니페스트 31개짜리 테이블로 한 로컬 시험에서 HEAD 요청은 96번에서 5번으로 줄었고 중앙값 쿼리 시간은 198밀리초에서 169밀리초가 됐습니다.[^blog]

## 그 밖의 새 기능

- **Vortex 형식**: 빠른 스캔과 임의 접근, 압축을 목표로 한 오픈소스 컬럼 파일 형식 Vortex를 읽고 쓸 수 있습니다.[^blog]
- **프로파일 이벤트 쿼터**: `system.events`의 아무 카운터로나 쿼터를 걸 수 있습니다. 예를 들어 `S3GetObject`로 사용자별 하루 S3 GET 요청 수를 제한합니다. 쿼터는 쿼리를 시작하기 전에 확인하므로 이미 돌고 있는 쿼리는 한도를 넘어도 끝까지 실행됩니다.[^blog]
- **`SHUFFLE` 절(실험)**: `ORDER BY rand()` 대신 쓰는 절로 행을 균등한 무작위 순서로 돌려주고 `LIMIT`과 함께 쓰면 무작위 표본을 뽑습니다. `allow_experimental_shuffle_query`로 켭니다. 변경 기록은 `ORDER BY rand()`도 같은 방식으로 실행돼 최대 10배 빨라진다고 적었습니다.[^changelog] 블로그는 쿼리가 메모리에 들어갈 때 `query_plan_use_shuffle_for_order_by_rand = 1`을 켜고 `max_bytes_before_external_sort`와 `max_bytes_ratio_before_external_sort`를 모두 `0`으로 둬 외부 정렬을 꺼서 `ORDER BY rand()`가 이 구현을 쓰게 하는 방법을 보여 줍니다.[^blog]
- **함수**: JSON 문자열에서 필드를 지우는 `JSONRemove` 등 JSON 함수, 배열 순열·조합을 만드는 함수 3개, 거리와 도형을 다루는 지오 함수 7개가 추가됐습니다.[^blog]

## 올리기 전에 확인할 하위 호환 변경

변경 기록의 하위 호환 변경 48건 가운데 운영 중인 서버에 바로 영향을 줄 만한 항목은 다음과 같습니다.[^changelog]

- **TLS 호스트 이름 검증**: 밖으로 나가는 TLS 연결이 서버 인증서에 접속한 호스트 이름이 있는지 확인합니다. `clickhouse-client --secure`, `remoteSecure`, 보안 연결의 `Distributed`, 보안 Keeper 연결, `s3`·`url` 같은 HTTPS 클라이언트가 해당되고 맞지 않으면 `Unacceptable certificate`로 실패합니다. 맞는 인증서를 쓰거나 `--tls-sni-override`로 인증서가 발급된 호스트 이름을 지정해야 하고 이전 동작으로 되돌리려면 `openSSL.client.extendedVerification`을 `false`로 둡니다. 루프백 주소는 `verificationMode`가 `strict`가 아니면 검증에서 빠집니다.
- **권한 그룹 분리**: HTTP 핸들러를 다루는 문장은 새 `HANDLER ADMIN` 그룹으로, `CREATE WORKLOAD`·`CREATE RESOURCE`·`DROP WORKLOAD`·`DROP RESOURCE`는 `CREATE`·`DROP` 그룹 밖으로 빠졌습니다. AI 함수를 부르려면 기존의 `NAMED COLLECTION` 접근에 더해 새 `AI FUNCTIONS` 그룹 또는 함수별 권한이 필요하고, 기존 사용자가 계속 쓰려면 `GRANT AI FUNCTIONS ON *.* TO <user_or_role>`을 실행해야 합니다. 핸들러·워크로드·리소스 권한의 분리는 업그레이드 전에 `CREATE`·`ALTER`·`DROP` 같은 옛 그룹 이름으로 저장된 권한에도 적용되므로, 이를 관리하는 사용자에게 새 권한을 따로 부여해야 합니다(`GRANT ALL`은 워크로드·리소스 권한을 계속 포함합니다).[^changelog]
- **`KILL QUERY`·`KILL MUTATION`**: 조건에 맞는 대상이 없으면 이제 예외를 던집니다. `kill_throw_if_noop`을 `false`로 두거나 `compatibility`를 26.11 미만으로 두면 이전 동작입니다.
- **시작이 막히거나 데이터를 다시 써야 하는 변경**: `vector_similarity` 인덱스의 `hnsw_max_connections_per_layer`가 512, `hnsw_candidate_list_size_for_construction`이 3200을 넘으면 테이블이 로드되지 않습니다. ZXC 코덱의 형식 v8 데이터는 업그레이드 전에 다른 코덱으로 다시 쓰거나 이전 버전으로 내보내야 합니다. users 설정 파일의 프로필에 `max_distributed_connections = 0`이 있으면 서버가 시작하지 않습니다. 이 값으로 큐에 쌓인 `Distributed` 백그라운드 삽입은 업그레이드 뒤 전송되지 않고 그 뒤에 쌓인 파일까지 막으므로 올리기 전에 `SYSTEM FLUSH DISTRIBUTED`를 실행해야 합니다. 같은 디렉터리를 쓰는 디스크 두 개가 들어간 스토리지 정책이 있어도 서버가 시작하지 않습니다.
- **`icebergTruncate` 반환 타입**: `UInt64` 인자에 `Int64` 대신 `UInt64`를 돌려줍니다. `UInt64` 컬럼에 이 함수를 적용해 파티션 키·정렬 키·스킵 인덱스로 쓴 기존 `MergeTree` 테이블은 시작할 때 파트가 손상으로 분리되거나 결과가 틀릴 수 있어 키 타입을 고쳐 테이블을 다시 만들고 데이터를 다시 넣어야 합니다.

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| LTS만 쓰는 운영 환경 | 26.11은 LTS가 아님, 최신 LTS는 26.8 |
| TLS로 외부·클러스터에 붙는 서버 | 인증서의 호스트 이름 |
| 권한을 그룹으로 준 사용자 | `HANDLER ADMIN`, 워크로드·리소스 권한, `AI FUNCTIONS` |
| 벡터 인덱스·ZXC 코덱·Distributed 사용자 | HNSW 한도, ZXC v8 데이터, `max_distributed_connections = 0` |
| JOIN이 많은 쿼리 | 업그레이드 전후 실행 계획과 결과 순서 |

## 생각: 업그레이드는 성능보다 변경 기록이 먼저다

여기서부터는 개인적인 생각입니다.

DB 엔지니어 입장에서 가장 반가운 변화는 정적 바이너리입니다. 바이너리가 호스트의 `libc`를 찾지 않으니 배포판이나 컨테이너 베이스 이미지가 달라도 같은 실행 파일이 같은 방식으로 뜹니다. 서버를 여러 환경에 깔아야 하는 쪽에서는 라이브러리 버전 문제로 시간을 쓸 일이 줄어듭니다.

JOIN 순서 최적화가 기본이 된 것은 조심해서 볼 부분입니다. 결과는 같아도 실행 계획이 달라지므로, 지금까지 잘 돌던 쿼리가 빨라질 수도 있고 느려질 수도 있습니다. 해시 조인이 병렬로 만들어지면서 `ORDER BY` 없는 결과의 행 순서가 바뀔 수 있다는 점도 변경 기록에 명시돼 있습니다.[^changelog] 대시보드나 배치가 우연히 맞던 순서에 기대고 있었다면 이번에 드러납니다.

하위 호환 변경이 48건이라는 점도 큽니다.[^changelog] TLS 검증이나 권한 그룹 분리처럼 보안을 바로잡는 변경이 많아 방향은 맞습니다. 다만 그대로 올리면 연결이 끊기거나 권한이 사라지는 경우가 생깁니다. 26.11은 LTS도 아니라서 운영 환경이라면 26.8 LTS에 머물면서 이번 변경 기록의 Backward Incompatible Change 절을 먼저 읽고 스테이징에서 실행 계획을 비교해 보는 편이 안전하다고 생각합니다.

## 참고 자료

[^blog]: [ClickHouse release 26.11 — ClickHouse Blog](https://clickhouse.com/blog/clickhouse-release-26-11). 2026-12-04 게시. 새 기능·성능 개선·버그 수정 수, 정적 바이너리, 적응형 집계기, JOIN 옵티마이저, Parquet 컬럼 캐시, Vortex, INSERT ... RETURNING, 쿼터, Iceberg 요청 감소와 측정 결과.
[^changelog]: [ClickHouse — CHANGELOG.md, release 26.11](https://github.com/ClickHouse/ClickHouse/blob/master/CHANGELOG.md#2611). 26.11 릴리스 날짜(2026-11-24), 하위 호환 변경 48건, DPsub 기본 설정, 해시 조인 통합, `SHUFFLE`, 최근 LTS 릴리스(26.8, 2026-08-27).
