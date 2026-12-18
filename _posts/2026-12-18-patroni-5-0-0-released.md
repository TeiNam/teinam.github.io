---
date: 2026-12-18 22:11:34 +0900
title: "Patroni 5.0.0, 여러 사이트에 걸친 PostgreSQL 클러스터를 위한 사이트 인식 모드 추가하고 strict 동기 모드 바꿔"
category: news
subcategory: new release
excerpt: "PostgreSQL 고가용성 도구 Patroni가 12월 16일 메이저 버전 5.0.0을 냈습니다. 멤버마다 사이트를 정해 두면 복제본 생성·자동 페일오버·스위치오버·동기 스탠바이 선택에 사이트를 반영하는 사이트 인식 모드가 들어왔습니다. strict 동기 모드는 더 이상 '*'로 물러서지 않아 pg_receivewal --synchronous 같은 외부 수신자가 커밋을 풀어 주지 못합니다. 무엇이 새로 됐고 업그레이드 전에 무엇을 봐야 하는지 정리합니다."
last_modified_at: 2026-12-18 22:11:34 +0900
permalink: /news/:title/
image: /assets/img/og/patroni-5-0-0-released.png
---

Patroni 개발진이 12월 16일 PostgreSQL 고가용성(high availability, HA) 도구 Patroni의 메이저 버전 5.0.0을 냈습니다.[^news][^releases] 한마디로 **여러 사이트(데이터센터 같은 장소)에 걸친 클러스터에서 멤버의 사이트를 보고 페일오버·복제본 생성·동기 스탠바이 선택을 하는 사이트 인식 모드를 넣고, strict 동기 모드를 비롯한 일부 동작을 바꾼 메이저 릴리스**입니다. 동기 복제와 승격 동작 가운데 일부가 달라졌고 Patroni 개발진은 배포 전에 업그레이드 노트를 검토하라고 안내했습니다.[^news] 릴리스 노트는 호환성을 깨는 변경의 첫 항목으로 strict 동기 모드를 들었습니다. 이제 `*`로 물러서지 않으므로 `nosync` 멤버, 뒤처진 복제본, `pg_receivewal --synchronous` 같은 외부 수신자는 동기 커밋을 풀어 주지 못합니다.[^releases]

> **한눈에 보기**
>
> - **무엇이 나왔나**: Patroni 5.0.0이 12월 16일에 나왔습니다. GitHub 릴리스와 PyPI 패키지가 같은 날 올라왔습니다.[^releases][^gh][^pypi]
> - **사이트 인식 모드**: 멤버마다 `site` 값을 정하면 복제본을 만들 때 같은 사이트의 복제 원본을 먼저 고르고, 자동 페일오버 때 똑같이 최신인 후보 가운데 이전 리더의 사이트에 있는 멤버를 먼저 고릅니다. 스위치오버에서 사이트를 지정해도 배치를 보장하지는 않습니다.[^news][^releases]
> - **동기 스탠바이의 사이트**: 새 설정 `synchronous_cross_site`로 동기 스탠바이를 같은 사이트에서 고를지, 다른 사이트에서 고를지 정합니다. 기본값은 `any`입니다.[^releases][^multidc]
> - **바뀐 동작(호환성 깨짐)**: strict 동기 모드의 `*` 대체값이 없어졌습니다. PostgreSQL 17 이상에서는 업그레이드 뒤 첫 HA 주기에 스탠바이의 일부 논리 슬롯이 지워질 수 있습니다. 또 승격이 끝날 때까지 `/cluster`와 `patronictl list`가 역할을 `leader` 대신 `promoted`로 보여 줍니다.[^releases]
> - **업그레이드 순서**: `site`를 설정하거나 `citus.database`를 `citus.databases`로 바꾸려면 먼저 모든 멤버를 5.0.0으로 올려야 합니다. `site` 설정에는 Patroni 재시작이 필요합니다.[^news][^releases]

이 글은 postgresql.org의 릴리스 공지와 Patroni 릴리스 노트·공식 문서를 2026년 12월 18일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **Patroni**: PostgreSQL용 오픈소스 고가용성 솔루션입니다.[^news] Python으로 만든 PostgreSQL HA 구성의 템플릿이라고 스스로를 소개합니다.[^readme]
- **DCS**: Distributed Configuration Store의 줄임말입니다. Patroni는 리더 선출에 DCS를 씁니다. 기본 동작에서는 DCS의 리더 잠금(leader lock)을 갱신할 수 있는 노드만 PostgreSQL을 primary로 돌릴 수 있습니다. DCS failsafe 모드를 켜면 DCS 장애처럼 버전·값·인덱스 불일치가 아닌 이유로 리더 잠금 갱신에 실패해도 다른 모든 멤버에 REST API로 닿는 동안에는 primary를 유지할 수 있습니다.[^failsafe] etcd, ZooKeeper, Consul 같은 DCS는 3대나 5대로 운영해야 합니다.[^readme]
- **페일오버·스위치오버**: 페일오버는 리더 대신 다른 멤버를 승격하는 것으로, 리더 장애 때 Patroni가 자동으로 하거나 `patronictl failover`로 직접 할 수 있습니다. 스위치오버는 계획해서 리더를 옮기는 것입니다.[^news][^multidc]
- **동기 모드(`synchronous_mode`)**: 켜면 Patroni는 성공 응답이 나갔을 수 있는 커밋을 모두 가졌다고 확신할 수 있는 스탠바이만 자동으로 승격합니다. 관리자는 데이터 손실을 감수하고 수동 페일오버로 다른 스탠바이를 승격할 수도 있습니다. 여기에 `synchronous_mode_strict`를 더하면 동기 스탠바이 후보가 없을 때도 동기 복제를 끄지 않고 쓰기를 막습니다(트랜잭션이 `synchronous_commit`을 직접 끈 경우는 예외입니다).[^modes]
- **사이트(`site`)**: Patroni 문서는 장애 영역(failure domain)을 사이트라고 부릅니다. 데이터센터·가용 영역·리전 같은 물리적 위치일 수도 있고 운영상 의미 있는 다른 묶음일 수도 있습니다. 멤버마다 비어 있지 않은 문자열로 정하고, 값이 같은 멤버끼리 한 사이트가 됩니다. 문서 예시는 `dc1`입니다.[^multidc]

## 사이트 인식 모드: 같은 사이트를 먼저 고른다

5.0.0의 대표 기능은 사이트 인식 클러스터 관리입니다. 각 멤버에 `site` 값(또는 `PATRONI_SITE` 환경 변수)을 주면 Patroni는 그 값을 DCS에 올려 모든 멤버가 클러스터의 배치를 알게 됩니다.[^releases][^multidc] Patroni는 이 값을 아래 결정에 씁니다.[^multidc]

- 부트스트랩이나 `patronictl reinit`로 새 복제본을 만들 때는 `clonefrom` 멤버와 리더 가운데 같은 사이트의 복제 원본을 먼저 고릅니다.[^releases]
- 자동 페일오버에서는 똑같이 최신인 후보 가운데 이전 리더의 사이트에 있는 멤버를 먼저 고릅니다. 이 비교는 `failover_priority`보다 먼저 합니다.[^releases]
- 계획된 스위치오버에서는 `patronictl switchover --site`나 REST API `POST /switchover`의 `site` 필드로 원하는 사이트를 지정할 수 있습니다. 다만 강제 배치 조건은 아닙니다. 선출 도중 지정한 사이트의 적격 후보가 사라지면 다른 사이트의 멤버를 승격할 수 있습니다.[^news][^releases] `synchronous_mode`에서는 지정한 사이트에 동기 스탠바이가 있어야 합니다.[^multidc]
- 동기 스탠바이를 고를 때는 아래 `synchronous_cross_site` 설정이 사이트를 반영합니다.[^multidc]

{% include diagram.html src="patroni-site-aware-failover.svg" caption="사이트 인식 모드에서 자동 페일오버 후보를 고르는 순서" %}

`patronictl list --site`로 멤버를 사이트별로 걸러 볼 수 있습니다. `patronictl failover --site`는 대화형 프롬프트의 후보를 거르는 옵션이고 `--candidate`와 함께 쓸 수 없으며, 페일오버에는 여전히 특정 멤버를 골라야 합니다.[^releases]

문서는 `site`를 모든 멤버에 설정하거나 아무에게도 설정하지 말라고 경고합니다. 일부 멤버에만 설정하면 전체 동작을 예측하기 어렵고, 리더에 사이트가 없으면 `synchronous_cross_site`가 효과가 없고 자동 페일오버도 사이트를 무시합니다.[^multidc] 사이트 간 네트워크가 안정적이고 대역폭이 충분하며 지연이 10ms보다 낮거나, 쓰기 가능한 인스턴스가 다른 사이트로 옮겨 가도 애플리케이션에 문제가 없다면 이 모드가 쓸모없을 가능성이 크다고도 적었습니다. 문서는 이때 `site` 없이 사이트에 걸쳐 둔 일반 Patroni 클러스터가 더 단순하고 견고하다고 설명합니다.[^multidc]

## 동기 스탠바이를 어느 사이트에서 고를지 정한다

새 동적 설정 `synchronous_cross_site`는 `synchronous_mode`가 켜져 있을 때(`on`이나 `quorum`)만 의미가 있습니다.[^multidc] 값은 여섯 가지입니다.[^releases][^multidc]

| 값 | 동기 스탠바이를 고르는 방식 |
| --- | --- |
| `any`(기본값) | 사이트로 거르지 않습니다. 이전 버전의 동작이고, 문서는 어느 사이트도 특별하지 않을 만큼 네트워크 구성이 고를 때만 권합니다. |
| `local_only` | primary와 같은 사이트의 복제본만 고릅니다. 커밋 확인이 리더 사이트 안에서 끝나 커밋 지연을 줄입니다. |
| `remote_only` | primary와 다른 사이트의 복제본만 고릅니다. 커밋마다 다른 장애 영역의 확인을 받는 대신 지연이 커집니다. |
| `prefer_local` | 같은 사이트를 먼저 고르고, 모자라면 다른 사이트의 복제본으로 채웁니다. |
| `prefer_remote` | 다른 사이트를 먼저 고르고, 모자라면 같은 사이트의 복제본으로 채웁니다. |
| `balanced` | 사이트를 돌아가며 고릅니다. 세 곳 이상의 사이트에 걸친 클러스터에서 동기 스탠바이를 되도록 많은 사이트에 퍼뜨리려 할 때 쓰는 모드입니다. |

`local_only`와 `remote_only`는 커밋을 확인해 줄 수 있는 스탠바이를 제한합니다. 조건에 맞는 스탠바이가 없으면 `synchronous_mode_strict`가 꺼져 있을 때는 비동기 복제로 물러서고, 켜져 있을 때는 동기 커밋이 막힙니다. strict 모드에서는 이 두 값이 조건에 맞지 않게 된 기존 `/sync` 투표자를 뺄 수 있습니다.[^releases] 쿼럼 모드에서는 `balanced`를 써도 커밋 확인이 서로 다른 사이트에서 온다고 보장하지 않습니다.[^releases][^multidc]

## strict 동기 모드가 `*`로 물러서지 않는다

릴리스 노트는 호환성을 깨는 변경(breaking changes)으로 세 가지를 들었습니다.[^releases]

strict 동기 모드는 더 이상 `*` 대체값을 쓰지 않습니다. 동기 커밋을 풀어 줄 수 있는 것은 DCS의 `/sync` 키에 기록된 멤버이거나 그 뒤 Patroni가 고른 스탠바이뿐입니다. 그래서 `nosync` 멤버, 뒤처진 복제본, `pg_receivewal --synchronous` 같은 외부 수신자는 이제 커밋을 풀어 주지 못합니다.[^news][^releases] 스트리밍 중인 적격 스탠바이가 없으면 Patroni는 `/sync`에 마지막으로 기록된 적격 동기 스탠바이들을 쓰고, 그것도 없으면 `__patroni_strict_sync_replica_placeholder__`라는 자리표시자 값으로 동기 커밋을 막습니다. 이 예약값을 노드 이름으로 쓰면 Patroni가 시작을 거부합니다.[^releases][^modes]

PostgreSQL 17 이상에서는 업그레이드 뒤 첫 HA 주기에 스탠바이가 `failover=true`이고 `synced=false`인 비임시·비활성 논리 슬롯을 지울 수 있습니다. 이 정리는 `ignore_slots`와 일시 정지(pause) 모드를 무시합니다.[^releases]

승격이 끝날 때까지 `/cluster`와 `patronictl list`가 역할을 `leader` 대신 `promoted`로 보여 줍니다. 이 동안에는 `patronictl --role primary`와 `--role standby-leader`가 리더와 맞지 않습니다.[^releases] postgresql.org 공지는 역할 이름을 확인하는 자동화에 영향을 줄 수 있다고 적었습니다.[^news]

ZooKeeper를 쓴다면 이와 별도로 콜론이 들어간 기존 X.509 ACL 주체에 `x509:` 접두어를 명시해야 합니다. 그러지 않으면 첫 콜론 앞이 스킴으로 해석되어 ZooKeeper가 ACL을 거부하고 znode를 만들지 못할 수 있습니다.[^releases]

## 역할별 PostgreSQL 설정과 Citus 여러 데이터베이스

`postgresql` 아래의 `parameters`, `pg_hba`, `pg_ident`, `pg_hosts`에 `_primary`, `_replica`, `_standby_leader` 접미사를 붙이면 멤버의 역할마다 다른 값을 줄 수 있습니다. 역할별 `parameters`는 보호되지 않은(unprotected) 개별 설정만 덮어쓰고, `pg_hba`·`pg_ident`·`pg_hosts`(PostgreSQL 19 이상)는 목록 전체를 바꿉니다. 다른 설정에 붙인 역할 접미사는 무시됩니다.[^releases]

Citus 통합은 이제 데이터베이스 여러 개를 관리합니다. 모든 멤버를 올린 뒤 `citus.database`를 `citus.databases` 목록으로 바꾸고, 코디네이터와 모든 워커에 같은 목록을 설정합니다. 두 설정은 함께 쓸 수 없습니다. Patroni는 없는 데이터베이스를 만들고 Citus 확장이 없으면 설치하며, 코디네이터의 목록에 든 데이터베이스마다 `pg_dist_node`를 관리합니다. 목록을 바꾸면 모든 노드에서 Patroni를 재시작해야 하고, 목록에서 이름을 빼도 데이터베이스는 지워지지 않습니다.[^releases] 이전 버전 멤버는 `database`가 없는 Citus 설정을 거부하는데, 이때 그 멤버에서는 Citus가 경고 없이 꺼지고 그 멤버가 쓰는 DCS 키도 바뀝니다.[^releases]

## 불필요한 페일오버를 줄이는 설정과 운영 기능

새 동적 설정 `primary_race_backoff`(초 단위, 기본값 `0`은 꺼짐)를 켜면 리더 키가 사라졌을 때 복제본이 리더 경쟁(leader race)을 처음 `loop_wait`초 동안 건너뜁니다. 그 뒤에도 WAL이 스트리밍되며 앞으로 나가는 동안에는 최대 `primary_race_backoff`초까지 계속 건너뜁니다. primary를 깨끗하게 종료한 뒤나 후보 없이 한 스위치오버 뒤에도 적용되고, 일시 정지 상태, 스탠바이 클러스터, 후보를 지정한 경우에는 적용되지 않습니다.[^releases] postgresql.org 공지는 이 설정이 primary의 Patroni가 잠깐 응답하지 않지만 복제본은 WAL이 계속 나가는 것을 볼 때 불필요한 페일오버를 피하게 돕는다고 설명했습니다.[^news]

그 밖에 들어온 것 가운데 몇 가지를 아래에 옮깁니다.[^releases]

- PostgreSQL 17 이상에서 `manage_synchronized_standby_slots: true`로 `synchronized_standby_slots`를 동적으로 관리합니다. 기본값은 꺼짐이고 `synchronous_mode`와 `postgresql.use_slots`가 필요하며, 켜면 사용자가 직접 설정한 `synchronized_standby_slots` 값을 덮어씁니다.
- `postgresql.rewind`로 `pg_rewind`에 명령줄 옵션을 넘길 수 있고, `postgresql.rewind`나 `postgresql.basebackup`에 `progress`를 넣으면 `pg_rewind`·`pg_basebackup` 진행 상황을 로그로 남깁니다.
- `standby_cluster.application_name`이나 `patronictl demote-cluster --application-name`으로 스탠바이 클러스터의 application name을 정해, 스탠바이 리더가 바뀌어도 업스트림 primary의 `pg_stat_replication`에 같은 이름이 남게 할 수 있습니다.
- 복제본 헬스 체크(`/replica`, `/read-only`, `/sync`, `/async`, `/quorum`)에 `replication_state` 쿼리 파라미터가 생겨 `streaming`이나 `in archive recovery`로 거를 수 있습니다.
- Prometheus 지표 `patroni_failover_priority`, `patroni_failsafe_mode_enabled`, `patroni_failsafe_member`, `patroni_restapi_certificate_expiry`가 추가됐습니다.
- Etcd3 인증 오류를 DCS 장애로 다뤄 failsafe 모드를 켜 둔 클러스터에서는 그 동작이 적용될 수 있게 했고, Raft 타임아웃과 Etcd·Etcd3의 TLS 검증을 설정할 수 있게 했습니다. ZooKeeper `set_acls`는 digest ACL을 지원합니다.

버그 수정으로 Patroni는 이제 스탠바이를 `/sync`에 확정하기 전에 동기 복제가 실제로 적용됐는지 확인합니다. `synchronous_standby_names`가 빈 값에서 비어 있지 않은 값으로 바뀔 때마다 이 확인이 reload를 요청하고 백그라운드에서 `CHECKPOINT`를 두 번 실행하므로, 늘어난 I/O 때문에 `/sync` 확정이 늦어질 수 있습니다.[^releases]

## 업그레이드 전에 확인할 것

| 확인할 곳 | 확인할 것 |
| --- | --- |
| 업그레이드 순서 | `site`는 모든 멤버를 5.0.0으로 올린 뒤에 설정하고 Patroni를 재시작합니다. Citus를 쓴다면 `citus.databases`로 바꾸는 것도 모든 멤버를 올린 뒤에 합니다.[^releases] |
| `synchronous_mode_strict` | 켜져 있다면 `nosync` 멤버나 `pg_receivewal --synchronous` 같은 외부 수신자가 커밋을 풀어 주던 구성인지 봅니다. 5.0.0에서는 이들이 커밋을 풀어 주지 못합니다.[^releases] |
| PostgreSQL 17 이상의 논리 슬롯 | 스탠바이에 `failover=true`·`synced=false`인 비임시·비활성 논리 슬롯이 있으면 업그레이드 뒤 첫 HA 주기에 지워질 수 있습니다. `ignore_slots`와 일시 정지 모드로는 막을 수 없습니다.[^releases] |
| 역할 이름을 보는 자동화 | `/cluster`, `patronictl list`, `patronictl --role primary` 결과를 쓰는 스크립트가 승격 중의 `promoted`를 처리하는지 봅니다.[^releases] |
| ZooKeeper ACL | 콜론이 들어간 X.509 ACL 주체에 `x509:` 접두어를 붙입니다.[^releases] |

## 생각: 업그레이드 노트가 기능 목록보다 중요하다

여기서부터는 개인적인 생각입니다.

5.0.0에서 눈에 띄는 기능은 사이트 인식 모드지만, 운영 중인 클러스터에는 strict 동기 모드 변경이 먼저 닿는다고 봅니다. 4.x에서 strict 모드를 켜 두고 `pg_receivewal --synchronous`나 `nosync` 멤버가 커밋을 풀어 주던 구성이라면, 5.0.0에서는 그 경로가 없어집니다.[^releases] 동기 커밋을 막는 것이 strict 모드의 취지(쓰기를 최소 두 노드에 남긴다)에 맞는 동작이라 반가운 변경이지만, 업그레이드 직후 쓰기가 멈췄다는 보고로 알게 되기보다 미리 구성을 보는 편이 낫습니다.[^modes] 다만 문서는 strict 모드에서도 트랜잭션을 잃을 수 있는 경우가 있다고 함께 적어 둡니다.[^modes]

사이트 인식 모드는 모두에게 필요한 기능이 아닙니다. 문서 스스로 사이트 간 네트워크가 안정적이고 대역폭이 충분하며 지연이 10ms보다 낮으면 `site` 없는 일반 클러스터가 더 단순하고 견고하다고 적었습니다.[^multidc] 자동 사이트 간 페일오버는 필요하지만 쓰기 가능한 인스턴스는 되도록 지금 사이트에 두고 싶을 때 켜는 기능으로 보는 것이 좋겠습니다.[^multidc] 문서는 이런 경우의 예로 사이트 간 네트워크 속도나 대역폭이 고르지 않거나 사이트를 옮기면 서비스가 끊기는 환경을 듭니다.[^multidc]

## 참고 자료

[^news]: [Patroni 5.0.0 released — PostgreSQL News](https://www.postgresql.org/about/news/patroni-500-released-3494/). Patroni Contributors, 2026-12-16 게시, 2026-12-18 조회.
[^releases]: [Release notes, Version 5.0.0 — Patroni](https://github.com/patroni/patroni/blob/master/docs/releases.rst#version-500). 2026-12-16 릴리스, 2026-12-18 조회. 경고·호환성 깨짐·새 기능·개선·버그 수정.
[^gh]: [v5.0.0 — patroni/patroni GitHub Releases](https://github.com/patroni/patroni/releases/tag/v5.0.0). 2026-12-16 14:20 UTC 게시, 2026-12-18 조회.
[^pypi]: [patroni — PyPI](https://pypi.org/project/patroni/5.0.0/). 5.0.0 파일 2026-12-16 14:21 UTC 업로드, 2026-12-18 조회.
[^multidc]: [HA Across Failure Domains, Site-aware mode — Patroni Documentation](https://github.com/patroni/patroni/blob/master/docs/ha_multi_dc.rst). 2026-12-18 조회. `site` 설정, 사이트 인식 페일오버·스위치오버, `synchronous_cross_site` 모드, 이 모드가 맞지 않는 경우.
[^modes]: [Replication modes — Patroni Documentation](https://github.com/patroni/patroni/blob/master/docs/replication_modes.rst). 2026-12-18 조회. `synchronous_mode`·`synchronous_mode_strict`와 자리표시자 값.
[^failsafe]: [DCS Failsafe Mode — Patroni Documentation](https://github.com/patroni/patroni/blob/master/docs/dcs_failsafe_mode.rst). 2026-12-18 조회. DCS와 리더 잠금.
[^readme]: [Introduction — Patroni Documentation](https://github.com/patroni/patroni/blob/master/docs/README.rst). 2026-12-18 조회. Patroni 소개와 DCS 노드 수.
