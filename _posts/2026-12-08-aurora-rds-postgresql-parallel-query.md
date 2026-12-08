---
date: 2026-12-08 21:10:00 +0900
title: "AWS, Aurora·RDS PostgreSQL 병렬 쿼리는 OLTP에서 끄고 분석 쿼리에만 켜라고 권고"
category: news
subcategory: practice
excerpt: "AWS Database Blog가 Aurora PostgreSQL과 RDS for PostgreSQL의 병렬 쿼리 2부작에서, 대부분의 운영 환경에서는 자동 병렬 실행을 끄고 시험을 거친 분석 쿼리에만 골라 켜라고 권했습니다. 같은 쿼리가 입력값에 따라 병렬 계획으로 바뀌는 문제, 워커가 모자랄 때 오류 없이 느려지는 문제, 끄고 켜는 방법과 병렬 실행을 찾는 모니터링을 정리합니다."
last_modified_at: 2026-12-08
permalink: /news/:title/
image: /assets/img/og/aurora-rds-postgresql-parallel-query.png
---

AWS Database Blog가 12월 8일(한국 시각) Amazon Aurora PostgreSQL과 Amazon RDS for PostgreSQL의 병렬 쿼리를 다룬 2부작을 올렸습니다.[^aws-p1][^aws-p2] 병렬 쿼리(parallel query)는 테이블 스캔, 조인, 집계 같은 계획 노드의 일을 작은 작업으로 나눠 여러 프로세스가 동시에 처리하는 PostgreSQL 기능입니다.[^aws-p1] 1부는 동작과 파라미터를 실행 계획 예제로 설명했고 2부는 운영에서 생기는 문제와 모니터링, 모범 사례를 다룹니다.[^aws-p1][^aws-p2]

AWS는 대부분의 운영 워크로드, 특히 동시 실행이 많은 OLTP 시스템에서는 자동 병렬 실행을 끄라고 권합니다. 병렬 실행은 충분히 시험하고 모니터링한 특정 분석 쿼리에만 골라 켜라고 합니다.[^aws-p2] 병렬 실행은 `max_parallel_workers_per_gather`를 0으로 두면 꺼집니다.[^pg-resource] Aurora PostgreSQL 18 이상은 이 파라미터의 기본값이 0이어서 자동 병렬 실행이 꺼진 채로 시작합니다. Aurora PostgreSQL 17 이하와 RDS for PostgreSQL은 기본값이 2여서 끄려면 직접 0으로 바꿔야 합니다.[^aws-p2][^aws-aurora-pq][^aws-rds-pq]

AWS는 사용자가 지시하지 않아도 PostgreSQL이 비용 추정으로 병렬 실행 여부를 스스로 정한다는 점을 가장 큰 문제로 꼽습니다. 같은 쿼리도 입력값이나 데이터 분포에 따라 빠른 인덱스 스캔과 병렬 순차 스캔(여러 프로세스가 테이블 전체를 나눠 읽는 방식) 사이를 경고 없이 오갈 수 있습니다. 운영 환경에서는 이것이 CPU 포화와 예측하기 어려운 쿼리 성능으로 이어질 수 있습니다.[^aws-p2] 동시 실행이 몰려 워커가 모자라면 병렬 계획이 오류 없이 계획보다 적은 워커로 돌고, 그 결과가 직렬 계획보다 느려질 수도 있습니다.[^aws-p2][^pg-how]

이 글은 AWS Database Blog의 병렬 쿼리 1·2부, PostgreSQL 18 문서(auto_explain은 17 문서도), Amazon Aurora·Amazon RDS·Amazon CloudWatch 사용 설명서, pg_hint_plan 문서를 2026년 12월 8일(KST)에 확인한 내용을 기준으로 합니다.

## 병렬 쿼리는 플래너가 비용을 따져 스스로 고른다

플래너(planner)는 쿼리의 실행 계획을 고르는 PostgreSQL 구성 요소입니다. 플래너는 병렬 실행이 가장 빠르다고 판단하면 계획에 Gather나 Gather Merge 노드(워커들이 만든 행을 모으는 노드)를 넣습니다. 병렬로 실행되는 것은 이 노드 아래 부분뿐입니다.[^pg-how]

실행이 Gather 노드에 이르면 사용자 세션을 맡은 프로세스가 플래너가 정한 수만큼 백그라운드 워커(background worker) 프로세스를 요청합니다. 이 프로세스를 리더(leader)라고 부르고 리더는 워커가 만든 행을 모두 읽습니다.[^pg-how] 기본 설정(`parallel_leader_participation = on`)에서는 리더도 Gather 아래 계획을 함께 실행합니다.[^pg-resource]

플래너는 병렬 계획의 추정 비용을 가장 좋은 직렬 계획과 비교해 더 낮을 때만 병렬 계획을 고릅니다.[^aws-p1][^aws-p2] 병렬 계획의 비용에는 다음 두 추정치가 들어갑니다.[^pg-query][^aws-p2]

- `parallel_setup_cost`(기본 1000): 워커 프로세스를 띄우는 비용
- `parallel_tuple_cost`(기본 0.1): 워커가 다른 프로세스로 행 하나를 넘기는 비용

읽을 데이터가 적으면 병렬 스캔은 고려하지 않습니다. 기준은 테이블이 `min_parallel_table_scan_size`(기본 8MB), 인덱스가 `min_parallel_index_scan_size`(기본 512kB)입니다.[^pg-query] 대표적으로 다음 경우에는 병렬 계획을 아예 만들지 않습니다.

- `max_parallel_workers_per_gather`가 0일 때[^pg-when]
- 데이터를 쓰거나 행을 잠그는 쿼리일 때. 새 테이블을 만들어 채우는 `CREATE TABLE … AS` 같은 명령의 SELECT 부분은 예외입니다.[^pg-when]
- parallel unsafe(병렬 실행에 안전하지 않음)로 분류되는 연산이 하나라도 든 쿼리일 때. 사용자 정의 함수는 따로 표시하지 않으면 parallel unsafe로 봅니다.[^pg-safety]

병렬 워커 수의 상한은 다음 세 파라미터가 정합니다. 워커는 `max_worker_processes`가 정한 프로세스 풀에서 나오고, 그중 병렬 작업에 쓸 수 있는 수는 `max_parallel_workers`가 제한합니다. `max_parallel_workers`를 `max_worker_processes`보다 크게 잡아도 효과가 없습니다.[^pg-resource]

| 파라미터 | 정하는 것 | 기본값 |
| --- | --- | --- |
| `max_worker_processes` | 클러스터가 지원하는 백그라운드 프로세스의 최대 수, 서버 시작 때만 바꿀 수 있음[^pg-resource] | 8, Aurora·RDS는 `GREATEST($DBInstanceVCPU*2, 8)`[^pg-resource][^aws-p1] |
| `max_parallel_workers` | 클러스터가 병렬 작업에 지원하는 워커의 최대 수[^pg-resource] | 8, Aurora·RDS는 `GREATEST($DBInstanceVCPU/2, 8)`[^pg-resource][^aws-aurora-pq][^aws-rds-pq] |
| `max_parallel_workers_per_gather` | Gather·Gather Merge 노드 하나가 시작할 수 있는 워커의 최대 수, 0이면 병렬 쿼리를 끔[^pg-resource] | 2, Aurora PostgreSQL 18 이상은 0[^pg-resource][^aws-aurora-pq][^aws-rds-pq] |

Aurora MySQL에도 parallel query라는 기능이 있습니다. 이 기능은 Aurora 공유 스토리지 구조를 이용해 일부 데이터 집약 쿼리를 별도 경로로 처리하는 Aurora MySQL의 최적화로, 이 글이 다루는 PostgreSQL 병렬 쿼리와는 다른 기능입니다.[^aws-amy-pq]

## 같은 쿼리도 입력값에 따라 병렬 계획으로 바뀐다

AWS가 Aurora PostgreSQL에서 보여 준 예는 날짜 조건만 다른 같은 쿼리 `SELECT COUNT(*) FROM orders WHERE order_date > …`입니다. 최근 날짜 쪽 조건은 `order_date > (CURRENT_DATE - 7)`입니다. `aurora_stat_plans()`로 계획별 통계를 보면 다음과 같습니다.[^aws-p2]

| 날짜 조건 | 쓴 실행 계획 | 평균 실행 시간 |
| --- | --- | --- |
| 최근 날짜 | Index Only Scan | 0.02ms |
| 오래된 날짜 | Gather 아래 Parallel Seq Scan(워커 2개 계획) | 598.31ms |

날짜가 오래될수록 `order_date >` 조건에 맞는 주문이 늘어납니다. 이처럼 입력값이 선택도(selectivity, 조건에 맞는 행의 비율)를 바꾸면, 인덱스를 쓰던 쿼리가 병렬 순차 스캔으로 바뀔 수 있습니다.[^aws-p2]

AWS는 인덱스를 쓰던 쿼리가 병렬 순차 스캔으로 바뀌는 계기로 다음 다섯 가지를 듭니다.[^aws-p2]

- 인덱스에 블로트(bloat, 정리되지 않은 옛 행 버전이 쌓여 물리적으로 커진 상태)가 생겨 순차 스캔이 인덱스 조회보다 싸 보일 때[^aws-troubleshoot]
- 통계가 오래돼 플래너가 행 수를 잘못 추정할 때
- 입력값이 바뀌어 선택도가 달라질 때
- 테이블이 커지거나 데이터 패턴이 바뀌어 데이터 분포가 달라질 때
- 준비된 문이 일반 계획으로 바뀔 때

준비된 문(prepared statement)은 미리 분석해 둔 SQL 문을 세션 안에서 여러 번 실행할 수 있게 하는 서버 측 객체이고, 실행할 때마다 매개변수 값을 바꿔 넣을 수 있습니다. 매개변수가 있는 준비된 문은 기본 설정(`plan_cache_mode = auto`)에서 처음 다섯 번을 입력값마다 새로 짜는 커스텀 계획(custom plan)으로 실행합니다. 그다음 입력값에 기대지 않는 일반 계획(generic plan)을 만들어, 커스텀 계획들의 평균 추정 비용과 비교합니다. 일반 계획이 크게 비싸지 않으면 이후 실행에는 일반 계획을 씁니다.[^pg-prepare] 이 일반 계획이 병렬 순차 스캔이면 조건에 맞는 행이 아주 적은 입력값으로 실행할 때도 그 계획을 씁니다.[^aws-p2]

이 때문에 장애를 조사하기가 어렵습니다. 조건에 맞는 행이 적은 입력값으로 EXPLAIN ANALYZE를 돌리면 빠른 인덱스 스캔이 나와, 병렬 실행이 없었다고 결론 내리기 쉽습니다. 하지만 장애 중에는 다른 입력값으로 돌았거나, 애플리케이션의 준비된 문이 일반 계획으로 바뀌어 병렬로 돌았을 수 있습니다.[^aws-p2]

대비책으로 AWS는 큰 데이터 변경 뒤에 `ANALYZE`를 돌리고, 부푼 인덱스는 `REINDEX CONCURRENTLY`로 다시 만들라고 권합니다. 병렬 실행을 켜기 전에는 운영과 비슷한 행 수로, 최근 날짜와 오래된 날짜 같은 양 끝 입력값을 모두 시험하라고 합니다.[^aws-p2] `REINDEX CONCURRENTLY`는 테이블의 삽입·갱신·삭제를 막는 잠금 없이 인덱스를 다시 만듭니다.[^pg-reindex]

## 워커 하나가 사용자 세션 하나만큼 자원을 쓴다

병렬 워커는 하나하나가 별개의 프로세스여서 시스템에 사용자 세션이 하나 더 붙은 것과 비슷한 영향을 줍니다. `work_mem` 같은 자원 한도도 워커마다 따로 적용됩니다. 그래서 워커 4개를 쓰는 병렬 쿼리는 워커가 없는 쿼리보다 CPU 시간, 메모리, I/O 대역폭을 최대 5배까지 쓸 수 있습니다.[^pg-resource]

`work_mem`은 정렬이나 해시 테이블 같은 연산 하나가 임시 파일에 쓰기 전에 쓸 수 있는 기본 메모리 상한이고 기본값은 4MB입니다. 해시 연산은 여기에 `hash_mem_multiplier`(PostgreSQL 15부터 기본 2.0)를 곱한 만큼까지 씁니다.[^pg-resource][^aws-p2] AWS가 든 계산은 다음과 같습니다.[^aws-p2]

- `work_mem`이 64MB이면, 워커 4개와 리더가 정렬 노드 하나에 쓰는 메모리는 64MB × 5 = 320MB입니다.
- 이런 병렬 쿼리 20개가 동시에 돌면 `work_mem`만 약 6.4GB입니다.

워커는 실행이 Gather 노드에 이를 때 그 쿼리를 위해 새로 시작되는 프로세스입니다.[^pg-how] 리더가 postmaster에 워커를 요청하면 postmaster가 fork()로 워커 프로세스를 하나씩 만듭니다. postmaster는 연결 요청이 올 때마다 새 백엔드 프로세스를 띄우는 PostgreSQL의 감독 프로세스입니다.[^aws-p2][^pg-connect] 리더와 워커는 공유 메모리의 메시지 큐로 행과 상태를 주고받습니다. Gather 노드가 필요한 행을 다 받으면 리더가 워커를 멈추고, 끝난 워커는 postmaster가 정리합니다.[^aws-p2]

워커는 쿼리 전체가 아니라 그 Gather 노드가 끝날 때 풀려납니다. 중첩 루프 안처럼 같은 Gather 노드가 다시 실행되면 그때마다 워커를 새로 띄웁니다.[^aws-p2] 워커 2개를 쓰는 병렬 계획으로 바뀐 쿼리 하나는 프로세스가 1개에서 3개(리더 1개와 워커 2개)로 늘고, 실행할 때마다 postmaster가 처리하는 fork() 2번과 프로세스 종료 2번이 더해집니다.[^aws-p2]

{% include diagram.html src="pgpq-worker-flow.svg" caption="리더가 요청하면 postmaster가 워커를 띄우고, 자리가 모자라면 오류 없이 적은 워커로 돕니다" %}

## 워커가 모자라면 오류 없이 적은 워커로 돈다

워커 풀은 병렬 쿼리 몇 개만으로 찰 수 있습니다. 예를 들어 `max_parallel_workers`가 8이면 워커를 2개씩 쓰는 병렬 쿼리 4개로 풀이 다 찹니다. 그동안 들어온 병렬 쿼리는 워커를 받지 못합니다.[^aws-p2][^pg-how]

PostgreSQL은 계획을 세울 때 계획한 수만큼 워커를 얻을 수 있다고 가정하고 실행하기 전에 다시 확인하지 않습니다. 실행할 때 빈 자리가 없으면 계획보다 적은 워커로, 또는 워커 없이 실행합니다. 이때 오류나 경고를 내지 않습니다.[^aws-p2] 워커를 하나도 얻지 못하면 리더가 Gather 노드 아래 부분을 Gather 노드가 없을 때와 거의 같은 방식으로 혼자 실행합니다.[^pg-when]

계획의 모양은 그대로입니다. 워커 4개로 계획한 Parallel Seq Scan을 프로세스 하나가 테이블 전체를 읽으며 실행할 수 있습니다. 이렇게 돌면 플래너가 버린 인덱스 스캔 같은 직렬 계획보다 느린 경우가 많습니다.[^aws-p2] 워커 수요가 가장 많고 풀이 찰 가능성도 가장 큰 때가 동시 실행 피크이므로, 병렬 쿼리는 피크 때 급격히 느려집니다.[^aws-p2]

줄어든 워커는 두 곳에서 보입니다.[^aws-p2]

- EXPLAIN ANALYZE: `Workers Launched`가 `Workers Planned`보다 작음
- PostgreSQL 18 통계: `parallel_workers_launched`가 `parallel_workers_to_launch`보다 작음

인스턴스를 키우면 반대 방향의 변화가 생길 수 있습니다. Aurora와 RDS의 `max_parallel_workers` 기본값은 `GREATEST($DBInstanceVCPU/2, 8)`이어서, vCPU가 16개 이하면 8이고 16개를 넘으면 vCPU 수의 절반입니다.[^aws-aurora-pq][^aws-rds-pq] vCPU 16개인 db.r6g.4xlarge에서는 8, 32개인 db.r6g.8xlarge에서는 16입니다.[^aws-specs][^aws-p2]

4xlarge에서 8xlarge로 키워도 쿼리 하나가 받을 수 있는 워커 수의 상한은 그대로입니다. `max_parallel_workers_per_gather`는 인스턴스 크기와 함께 바뀌지 않기 때문입니다. 대신 작은 인스턴스에서 워커를 덜 받거나 못 받던 쿼리가 계획한 워커를 모두 받게 됩니다. AWS는 그 결과 피크 때 병렬 워커가 쓰는 CPU와 메모리가 두 배가 될 수 있다고 설명합니다.[^aws-p2] AWS 문서도 컴퓨팅 크기를 바꾼 뒤에는 병렬 쿼리 동작을 모니터링하고, 필요하면 `max_parallel_workers_per_gather`를 조정하라고 권합니다.[^aws-aurora-pq]

## AWS는 꺼 두는 것을 기본으로 하고 분석 쿼리에만 켜라고 권한다

AWS는 이 권고를 응답 시간과 처리량의 맞교환으로 설명합니다. 병렬 쿼리는 쿼리 하나에 CPU, 메모리, I/O를 더 써서 그 쿼리를 빨리 끝냅니다. 그 쿼리의 응답 시간은 줄지만 인스턴스가 동시에 돌릴 수 있는 쿼리 수가 줄어 처리량은 떨어집니다. 큰 쿼리 몇 개를 돌리는 분석 워크로드는 보통 응답 시간을, 작은 쿼리를 많이 동시에 돌리는 OLTP 워크로드는 처리량을 중시합니다.[^aws-p2]

OLTP 쿼리는 대부분 밀리초 안에 끝나서 워커를 띄우는 비용이 실행 시간보다 큰 경우가 많습니다. 더 큰 문제는 같은 쿼리가 사용자가 넣는 값에 따라 인덱스 스캔과 병렬 순차 스캔 사이를 오갈 수 있어, 자원 사용량을 예측하기 어렵다는 점입니다.[^aws-p2] 그래서 AWS는 파라미터 그룹에서 `max_parallel_workers_per_gather = 0`을 기본으로 두라고 권합니다. 병렬 실행은 분석·배치 리포트·ETL·BI 쿼리 가운데 수백만 행을 처리하고, 비피크 시간대에 돌며, 실행 시간을 밀리초가 아니라 초 단위로 재는 쿼리에만 골라 켜라고 합니다. AWS가 제시한 기준은 다음과 같습니다.[^aws-p2]

| 워크로드 특성 | 병렬을 켤 때 | 병렬을 끌 때 |
| --- | --- | --- |
| 쿼리 동시 실행 수 | 낮음(10개 미만) | 높음(50개 초과) |
| 쿼리 실행 시간 | 5분 초과 | 5분 미만 |
| 데이터 크기 | 수백만 행 이상 | 수천 행 |
| 쿼리 입력값 | 미리 아는 값 | 사용자가 넣는 값 |
| CPU 사용률 | 낮음(50% 미만) | 높음(70% 초과) |
| 워크로드 유형 | 분석·리포팅 | OLTP·트랜잭션 |
| 실행 시간대 | 예약 작업·비피크 | 24시간 운영 |

OLTP와 분석이 섞인 워크로드에서는 병렬 실행을 전역으로 켜지 말고, 켜는 범위를 다음 방법으로 좁히라고 AWS는 권합니다.[^aws-p2]

- **역할(role)**: `ALTER ROLE reporting_user SET max_parallel_workers_per_gather = 4`로 지정하면, 그 역할이 로그인해 새 세션을 시작할 때마다 이 값이 세션 기본값이 됩니다.[^pg-alterrole]
- **세션과 트랜잭션**: `SET`으로 바꾼 값은 그 트랜잭션이 커밋되면, 다른 `SET`으로 덮어쓰지 않는 한 세션이 끝날 때까지 남습니다. `SET LOCAL`로 바꾼 값은 현재 트랜잭션이 끝날 때까지만 남습니다.[^pg-set]
- **연결 문자열**: libpq의 `options` 매개변수에 `-c max_parallel_workers_per_gather=0`을 넣으면, 연결을 시작할 때 그 세션의 값이 정해집니다.[^pg-libpq] 분석용과 OLTP용 애플리케이션이 코드를 고치지 않고 다른 값으로 접속할 수 있습니다.[^aws-p2]
- **쿼리 하나**: pg_hint_plan 확장의 `Parallel(테이블 워커수 [soft|hard])` 힌트는 지정한 테이블의 병렬 실행을 강제하거나 막고, 워커 수 0은 병렬 실행 금지입니다. 기본값 soft는 워커 수를 제안만 하고 병렬 여부는 플래너가 비용으로 정하며, hard는 비용 추정과 관계없이 병렬 실행을 강제합니다.[^hint-plan]
- **QPM(Aurora PostgreSQL의 쿼리 계획 관리)**: Parallel 힌트와 함께 써서 승인된 계획이 병렬 워커를 쓰거나 쓰지 않도록 고정할 수 있습니다.[^aws-p2]

Aurora PostgreSQL의 쿼리 계획 관리(QPM, Query Plan Management)는 플래너가 알려진 좋은 계획 몇 개 안에서만 고르게 해 계획을 안정시키는 기능입니다.[^aws-qpm] 병렬을 쓰는 승인된 계획(approved plan)이 있으면, 세션에서 `max_parallel_workers_per_gather`를 0으로 둬도 병렬 계획이 쓰일 수 있습니다.[^aws-p2] AWS는 파라미터 그룹에서 병렬을 껐다면 같은 쿼리에 대한 QPM 승인 계획이 없는지 확인하라고 권합니다. 병렬 정책과 맞지 않는 오래된 계획은 고치거나 지우라고 합니다.[^aws-p2][^aws-aurora-pq]

## 대기 이벤트와 PostgreSQL 18 카운터로 병렬 실행을 찾는다

AWS가 모니터링에 쓰는 CloudWatch Database Insights는 미리 만든 대시보드로 Aurora PostgreSQL, RDS for PostgreSQL 같은 데이터베이스를 모니터링하고 진단하는 CloudWatch 기능입니다. AWS는 Performance Insights의 지원 종료일이 2026년 7월 31일이었다고 밝혔고 Performance Insights 사용자를 Database Insights로 옮겼습니다.[^aws-dbi]

병렬 실행은 IPC(Inter-Process Communication, 프로세스 간 통신) 범주의 대기 이벤트로 드러납니다.[^aws-ipc] AWS는 Database Insights에 이 이벤트가 보였다면 나중에 EXPLAIN ANALYZE로 재현하지 못해도 그 관찰 구간에 병렬 실행이 있었다는 뜻이라고 설명합니다. 입력값에 따라 계획이 바뀌는 문제를 진단할 때 이 점이 중요하다고 합니다.[^aws-p2]

| 대기 이벤트 | 기다리는 것 | 많을 때 의심할 것 |
| --- | --- | --- |
| `IPC:BgWorkerStartup`, `IPC:BgWorkerShutdown` | 병렬 워커 프로세스가 시작이나 종료를 마치기를 기다림[^aws-ipc] | 워커를 자주 띄우고 내리는 짧은 병렬 쿼리, 작고 병렬화할 수 있는 쿼리가 많은 OLTP에서 흔함[^aws-ipc][^aws-p2] |
| `IPC:ExecuteGather` | 리더가 워커에게서 데이터를 받기를 기다림[^aws-ipc] | 오래 도는 병렬 쿼리, 큰 결과 집합[^aws-p2][^aws-ipc] |
| `IPC:ParallelFinish` | 워커가 실행을 마치고 최종 결과를 보고하기를 기다림[^aws-ipc] | 워커마다 끝나는 시점이 달라 작업이 고르게 나뉘지 않음[^aws-p2] |
| `IPC:ParallelBitmapScan` | 병렬 비트맵 스캔이 초기화되기를 기다림[^pg-monitoring] | 병렬 비트맵 힙 스캔을 쓰는 쿼리가 많음[^aws-p2] |

지금 도는 병렬 워커는 `pg_stat_activity`에서 `backend_type`이 `parallel worker`인 행으로 셀 수 있습니다. 병렬 쿼리 워커의 `leader_pid`에는 병렬 그룹 리더의 프로세스 ID가 들어갑니다.[^pg-monitoring] AWS 문서는 서로 다른 `leader_pid`의 수로, 병렬 쿼리를 동시에 돌리는 세션 수를 세는 쿼리도 소개합니다.[^aws-ipc]

PostgreSQL 18은 `pg_stat_database`와 `pg_stat_statements`에 두 열을 더했습니다. `parallel_workers_to_launch`는 띄우려고 계획한 병렬 워커 수, `parallel_workers_launched`는 실제로 띄운 병렬 워커 수입니다.[^pg-rel18][^pg-monitoring][^pg-pgss] AWS는 두 값의 차이가 계속 나면 `max_parallel_workers`나 `max_worker_processes` 한도에 걸린다는 뜻으로 봅니다. 워커를 계획보다 적게 받은 쿼리는 다음 쿼리로 찾습니다.[^aws-p2]

```sql
SELECT
  LEFT(query, 80) AS query_preview,
  calls,
  parallel_workers_to_launch,
  parallel_workers_launched,
  parallel_workers_to_launch - parallel_workers_launched AS workers_failed
FROM pg_stat_statements
WHERE parallel_workers_to_launch > 0
  AND parallel_workers_launched < parallel_workers_to_launch
ORDER BY workers_failed DESC
LIMIT 10;
```

AWS가 보여 준 결과에서는 한 쿼리가 20번 실행되며 워커를 40개 계획했지만 실제로 뜬 워커는 7개였습니다. 33개가 모자랐던 셈입니다.[^aws-p2]

Aurora PostgreSQL에서는 `aurora_compute_plan_id`를 켜면 쿼리 실행마다 쓴 실행 계획의 식별자가 붙습니다.[^aws-planid] `aurora_stat_plans()`는 추적한 계획마다 한 행씩 `planid`, `explain_plan`과 실행 통계를 돌려줍니다.[^aws-stat-plans] 앞 절의 0.02ms와 598.31ms 비교가 이 함수로 본 결과입니다.[^aws-p2] `aurora_compute_plan_id`는 Aurora PostgreSQL 14.10, 15.5 이상에서 DB 파라미터 그룹 기본값이 OFF입니다. 계획을 추적하려면 `pg_stat_statements`가 `shared_preload_libraries`에 있어야 합니다.[^aws-planid]

auto_explain 모듈은 `auto_explain.log_min_duration`(기본 -1, 기록 안 함) 이상 걸린 문장의 실행 계획을 자동으로 로그에 남깁니다. `auto_explain.log_analyze`를 켜면 EXPLAIN ANALYZE 형식으로 남깁니다. 다만 이 옵션을 켜면 기록될 만큼 오래 걸리지 않은 문장까지 모든 문장에서 노드별 시간을 재므로, 성능이 크게 나빠질 수 있습니다.[^pg-autoexplain]

## 연결 churn과 워커 churn이 postmaster 하나를 두고 겹친다

연결 churn은 클라이언트 애플리케이션이 연결을 너무 자주 열고 닫아 응답 시간이 느려지는 현상입니다. 새 연결마다 자원을 쓰므로 실제 작업에 쓸 자원이 줄어듭니다.[^aws-churn]

PostgreSQL에서는 연결 수락, 백엔드 프로세스 fork, 백그라운드 워커 관리를 모두 postmaster가 단일 스레드 루프에서 차례로 처리합니다.[^aws-p2] 병렬 쿼리는 이 루프에 워커를 띄우고 거두는 일, 곧 워커 churn을 더합니다. 동시 실행이 많으면 연결 churn과 워커 churn이 같은 루프를 두고 경쟁합니다.[^aws-p2] 그러면 쿼리 부하가 크지 않은데도 새 연결이 지연되거나 시간 초과가 날 수 있습니다. AWS는 이때 DBLoad 지표는 정상인데 OS CPU가 높고 연결 지연이 튄다고 설명합니다.[^aws-p2]

연결 churn은 `total_auth_attempts`(분당 인증 연결 시도 수), `numbackends`(현재 연결된 백엔드 수), `xact_commit`(커밋된 트랜잭션 수)로 확인합니다.[^aws-p2][^aws-churn] `log_connections`와 `log_disconnections`를 켜면 연결과 연결 해제를 로그로 남길 수 있고, Aurora PostgreSQL 문서에 따르면 두 파라미터는 기본으로 꺼져 있습니다. 이 문서는 연결 풀러로 RDS Proxy를 권하며 RDS Proxy를 지원하지 않는 버전에서는 PgBouncer 같은 PostgreSQL 호환 풀러를 쓸 수 있다고 안내합니다.[^aws-churn]

AWS는 연결 풀을 쓸 때 `total_auth_attempts`를 가능한 한 0에 가깝게 유지하는 것이 좋다고 적었습니다. `total_auth_attempts`가 튀면서 `IPC:BgWorkerShutdown`이 함께 보이면 두 churn이 동시에 일어나는 신호라고 설명합니다. 연결 풀을 쓰면서 자동 병렬 실행도 끄면 postmaster를 압박하는 두 원인이 모두 사라진다고 봅니다.[^aws-p2]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| Aurora PostgreSQL 17 이하나 RDS for PostgreSQL에서 OLTP를 돌리는 사용자 | `max_parallel_workers_per_gather` 기본값 2, 파라미터 그룹에서 0으로 둘지 |
| Aurora PostgreSQL 18 이상으로 올리거나 옮기는 사용자 | 기본값 0, 병렬 실행이 필요한 분석 쿼리는 역할·세션·연결 문자열·힌트로 켜기 |
| 병렬 실행을 켜려는 사용자 | 운영과 비슷한 행 수, 최근 날짜와 오래된 날짜 같은 양 끝 입력값으로 시험 |
| vCPU 16개를 넘는 인스턴스로 스케일업한 사용자 | `GREATEST($DBInstanceVCPU/2, 8)`로 커진 `max_parallel_workers`, 병렬 워커 사용량 |
| Aurora QPM을 쓰는 사용자 | 병렬을 쓰는 승인된 계획, 병렬 정책과 맞지 않는 계획 정리 |
| PostgreSQL 18을 쓰는 사용자 | `parallel_workers_to_launch`와 `parallel_workers_launched`의 차이 |
| Database Insights로 대기 이벤트를 보는 사용자 | IPC 대기 이벤트, `total_auth_attempts`와 `IPC:BgWorkerShutdown`이 함께 튀는지 |
| 연결을 자주 여닫는 애플리케이션 | RDS Proxy나 PgBouncer 같은 연결 풀러 |
| 데이터가 크게 바뀌는 테이블을 관리하는 사용자 | 변경 뒤 `ANALYZE`, 부푼 인덱스의 `REINDEX CONCURRENTLY` |

## 생각: Aurora PostgreSQL 18에서는 꺼 두는 쪽이 기본값이 됐다

여기서부터는 개인적인 생각입니다.

가장 눈여겨볼 변화로는 Aurora PostgreSQL 18이 `max_parallel_workers_per_gather` 기본값을 0으로 둔 점을 꼽습니다.[^aws-aurora-pq] PostgreSQL 자체와 RDS for PostgreSQL, Aurora PostgreSQL 17 이하는 기본값이 2입니다.[^pg-resource][^aws-rds-pq][^aws-aurora-pq] 기본 파라미터를 쓰면 같은 쿼리라도 서비스와 메이저 버전에 따라 병렬 실행 여부가 달라질 수 있습니다. OLTP에는 반가운 기본값이지만 Aurora PostgreSQL 17에서 18로 올리거나 RDS에서 Aurora PostgreSQL 18로 옮기는 팀은 병렬 실행 덕을 보던 리포트·배치 쿼리가 있는지 먼저 찾아 두는 편이 좋다고 봅니다. 그런 쿼리는 옮긴 뒤 역할이나 세션 단위로 다시 켜면 됩니다.

운영에서는 워커가 모자랄 때가 더 까다롭습니다. 병렬 계획은 워커를 얻지 못해도 오류 없이 리더 혼자 돌고[^pg-when][^aws-p2], 그 결과가 플래너가 버린 직렬 계획보다 느릴 수 있습니다.[^aws-p2] 주로 피크 때 생기고 나중에 EXPLAIN ANALYZE로는 재현되지 않으니 원인을 짚기 어렵습니다. PostgreSQL 18의 `parallel_workers_to_launch`와 `parallel_workers_launched`는 이 차이를 누적값으로 남깁니다.[^pg-monitoring][^pg-pgss] 병렬 실행을 켜 둔 인스턴스라면 두 값의 차이를 대시보드에 올려 두는 것만으로도 진단이 한결 쉬워진다고 생각합니다. 이 열은 PostgreSQL 18에서 추가됐으므로[^pg-rel18], 17 이하에서는 auto_explain으로 느린 문장의 계획을 EXPLAIN ANALYZE 형식으로 남기는 방법을 생각해 볼 수 있습니다. 이때도 `auto_explain.log_min_duration`을 정해야 기록이 남고, `auto_explain.log_analyze`를 켜면 모든 문장에서 노드별 시간을 재 성능이 크게 나빠질 수 있다는 점도 따져야 합니다.[^pg17-autoexplain]

AWS 기준표의 동시 실행 50개, CPU 70% 같은 숫자는 분명해서 쓰기 좋지만 출발점으로 읽는 편이 맞다고 봅니다. AWS 문서가 권하는 절차처럼 세션에서 `max_parallel_workers_per_gather`를 0으로 바꾼 EXPLAIN ANALYZE와 되돌린 EXPLAIN ANALYZE를 비교해 보고, 끈 쪽이 낫거나 더 일정하면 파라미터 그룹에서 끄는 순서가 안전합니다.[^aws-ipc]

## 참고 자료

[^aws-p2]: [Parallel query in Amazon Aurora PostgreSQL and Amazon RDS for PostgreSQL, Part 2: Challenges, monitoring, and best practices — AWS Database Blog](https://aws.amazon.com/blogs/database/parallel-query-in-amazon-aurora-postgresql-and-amazon-rds-for-postgresql-part-2-challenges-monitoring-and-best-practices/). 2026-12-07 게시(UTC−7, 한국 시간 12월 8일). 운영 권고와 Aurora PostgreSQL 18 기본값, 자동 계획 선택 문제와 `aurora_stat_plans()` 예, 자원 배가와 fork 비용, QPM, 스케일업, 워커 부족, 켜고 끄는 기준과 제어 방법, 대기 이벤트와 PostgreSQL 18 지표, 연결 churn, 모범 사례.
[^aws-p1]: [Understanding parallel query in Amazon Aurora PostgreSQL and Amazon RDS for PostgreSQL: Part 1 — AWS Database Blog](https://aws.amazon.com/blogs/database/understanding-parallel-query-in-amazon-aurora-postgresql-and-amazon-rds-for-postgresql-part-1/). 2026-12-07 게시(UTC−7, 한국 시간 12월 8일). 병렬 쿼리의 정의와 동작 흐름, 병렬 연산 예제, 플래너의 비용 비교.
[^aws-aurora-pq]: [Best Practices for Parallel Queries in Aurora PostgreSQL — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/PostgreSQL.ParallelQueries.html). Aurora PostgreSQL의 병렬 쿼리 파라미터 기본값, 스케일업 뒤 점검, QPM 승인 계획 검토.
[^aws-rds-pq]: [Best Practices for Parallel Queries in RDS for PostgreSQL — Amazon RDS User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.ParallelQueries.html). RDS for PostgreSQL의 `max_parallel_workers_per_gather`·`max_parallel_workers` 기본값.
[^aws-ipc]: [IPC:parallel wait events — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/apg-ipc-parallel.html). 병렬 쿼리 IPC 대기 이벤트 4종의 정의와 증가 원인, `pg_stat_activity` 점검 쿼리, 병렬을 끄고 켠 EXPLAIN ANALYZE 비교 절차.
[^aws-troubleshoot]: [Initial troubleshooting for common PostgreSQL performance issues in Aurora PostgreSQL — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/PostgreSQL.InitialTroubleshooting.html). 블로트가 생기는 과정.
[^aws-qpm]: [Overview of Aurora PostgreSQL query plan management — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.Optimize.overview.html). QPM의 목적과 계획을 안정시키는 방식.
[^aws-planid]: [Monitoring query execution plans and peak memory for Aurora PostgreSQL — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.Monitoring.Query.Plans.html). `aurora_compute_plan_id`의 동작과 기본값, `pg_stat_statements` 요건.
[^aws-stat-plans]: [aurora_stat_plans — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora_stat_plans.html). 함수가 돌려주는 행과 열.
[^aws-churn]: [Managing Aurora PostgreSQL connection churn with pooling — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraPostgreSQL.BestPractices.connection_pooling.html). 연결 churn의 정의, RDS Proxy와 PgBouncer, `log_connections`·`log_disconnections` 기본값, `total_auth_attempts`·`numbackends`·`xact_commit`.
[^aws-dbi]: [CloudWatch Database Insights — Amazon CloudWatch User Guide](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Database-Insights.html). 기능 개요와 지원 엔진, Performance Insights 지원 종료(2026-07-31)와 이전.
[^aws-specs]: [Hardware specifications for DB instance classes for Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Concepts.DBInstanceClass.Summary.html). db.r6g.4xlarge와 db.r6g.8xlarge의 vCPU 수.
[^aws-amy-pq]: [Parallel query for Amazon Aurora MySQL — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-mysql-parallel-query.html). Aurora MySQL parallel query의 정의.
[^pg-how]: [15.1. How Parallel Query Works — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/how-parallel-query-works.html). Gather·Gather Merge 노드, 워커 요청과 한도, 계획보다 적은 워커로 실행될 가능성, 리더의 역할.
[^pg-when]: [15.2. When Can Parallel Query Be Used? — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/when-can-parallel-query-be-used.html). 병렬 계획을 만들지 않는 조건, 워커를 얻지 못했을 때 리더 단독 실행.
[^pg-safety]: [15.4. Parallel Safety — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/parallel-safety.html). parallel safe·restricted·unsafe 분류와 사용자 정의 함수의 기본 표시.
[^pg-resource]: [19.4. Resource Consumption — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/runtime-config-resource.html). `work_mem`, `hash_mem_multiplier`, `max_worker_processes`, `max_parallel_workers_per_gather`, `max_parallel_workers`, `parallel_leader_participation`의 정의와 기본값, 워커별 자원 한도.
[^pg-query]: [19.7. Query Planning — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/runtime-config-query.html). `parallel_setup_cost`, `parallel_tuple_cost`, `min_parallel_table_scan_size`, `min_parallel_index_scan_size`의 정의와 기본값.
[^pg-prepare]: [PREPARE — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/sql-prepare.html). 준비된 문의 정의, 커스텀 계획과 일반 계획, 처음 다섯 번 실행 규칙, `plan_cache_mode`.
[^pg-alterrole]: [ALTER ROLE — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/sql-alterrole.html). 역할별 세션 기본값이 적용되는 시점.
[^pg-set]: [SET — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/sql-set.html). `SET`과 `SET LOCAL`의 효과 범위.
[^pg-libpq]: [32.1. Database Connection Control Functions — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/libpq-connect.html). `options` 연결 매개변수.
[^pg-monitoring]: [27.2. The Cumulative Statistics System — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/monitoring-stats.html). `pg_stat_activity`의 `backend_type`·`leader_pid`, IPC 대기 이벤트 표, `pg_stat_database`의 병렬 워커 열과 누적값.
[^pg-pgss]: [F.32. pg_stat_statements — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/pgstatstatements.html). `parallel_workers_to_launch`·`parallel_workers_launched` 열과 누적 통계.
[^pg-rel18]: [E.7. Release 18 — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/release-18.html). 2025-09-25 출시. `pg_stat_database`와 `pg_stat_statements`에 병렬 워커 열 추가.
[^pg-autoexplain]: [F.3. auto_explain — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/auto-explain.html). 모듈의 용도, `auto_explain.log_min_duration`, `auto_explain.log_analyze`.
[^pg17-autoexplain]: [F.3. auto_explain — PostgreSQL 17 Documentation](https://www.postgresql.org/docs/17/auto-explain.html). PostgreSQL 17의 `auto_explain.log_analyze`.
[^pg-connect]: [51.2. How Connections Are Established — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/connect-estab.html). 연결마다 postmaster가 백엔드 프로세스를 띄우는 구조.
[^pg-reindex]: [REINDEX — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/sql-reindex.html). `CONCURRENTLY` 옵션.
[^hint-plan]: [Hint list — pg_hint_plan](https://github.com/ossc-db/pg_hint_plan/blob/master/docs/hint_list.md). `Parallel` 힌트의 문법과 soft·hard 동작.
