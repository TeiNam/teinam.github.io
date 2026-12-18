---
date: 2026-12-17 11:04:55 +0900
title: "Amazon ElastiCache가 Valkey 9.2 지원, 핫 키 탐지와 FT.HYBRID를 엔진 명령으로"
category: news
subcategory: new release
excerpt: "AWS가 12월 16일 Amazon ElastiCache에서 Valkey 9.2를 쓸 수 있다고 밝혔습니다. 서버가 직접 핫 키를 찾는 HOTKEYS 명령, 경로의 가장 긴 접두어를 찾는 Path Hash 자료형, 텍스트 검색과 벡터 검색 순위를 합치는 Valkey Search 1.3의 FT.HYBRID, 조건부 명령이 들어왔고 큰 정렬 집합은 B+ 트리로 바뀌어 메모리를 덜 씁니다. 바뀐 내용과 올리기 전에 확인할 것을 정리합니다."
last_modified_at: 2026-12-17 11:04:55 +0900
permalink: /news/:title/
image: /assets/img/og/elasticache-valkey-9-2.png
---

AWS가 12월 16일 데이터베이스 블로그에서 Amazon ElastiCache가 Valkey 9.2를 지원한다고 밝혔습니다.[^aws] 한마디로 **캐시 주변에 따로 만들던 로직(클라이언트 코드로 하던 접두어 매칭과 검색 결과 합치기, 키 공간 스캔으로 하던 핫 키 찾기, Lua 스크립트로 하던 조건부 갱신)을 엔진 명령으로 옮기고 정렬 집합과 검색 인덱스의 메모리를 줄인 마이너 릴리스**입니다.[^aws] 오픈 소스 Valkey 9.2는 11월 19일에 나왔고[^vk92] 검색 모듈 Valkey Search 1.3.0은 11월 18일에 정식 버전(GA)이 됐습니다.[^vs13]

> **한눈에 보기**
>
> - **어디서 쓰나**: ElastiCache의 노드 기반 클러스터에서 추가 비용 없이 쓸 수 있고, ElastiCache를 제공하는 상용 AWS 리전이 대상입니다. 지원되는 Valkey·Redis OSS 클러스터는 같은 엔드포인트를 유지한 채 제자리 업그레이드할 수 있습니다.[^aws]
> - **핫 키를 서버가 찾습니다**: 새 `HOTKEYS` 명령은 노드마다 키 접근을 샘플링해 접근이 가장 많은 키를 추정합니다. 키 공간 전체를 훑을 필요가 없고 LFU 메모리 정책도 필요 없습니다. 기본으로 꺼져 있습니다.[^aws]
> - **검색이 Valkey Search 1.3으로 올라갑니다**: 새 `FT.HYBRID` 명령은 텍스트·태그·숫자 검색과 벡터 유사도 검색을 한 인덱스에서 따로 돌려 두 순위를 하나로 합칩니다.[^aws]
> - **메모리를 덜 씁니다**: 큰 정렬 집합은 스킵 리스트 대신 B+ 트리로 저장되고 기본으로 켜져 있습니다. Valkey 프로젝트는 20바이트 멤버 500만 개 시험에서 정렬 인덱스의 멤버당 메모리 오버헤드가 36~43% 줄었다고 밝혔습니다.[^aws][^btree]
> - **호환성**: AWS는 호환성을 깨는 변경이 없는 마이너 릴리스이고 새 기능은 직접 켜서 쓴다고 밝혔습니다. 동작 변경은 노드가 maxmemory 한도에 닿았을 때 `SCRIPT LOAD`가 거부되는 것 하나라고 적었습니다.[^aws]

이 글은 AWS의 12월 16일 발표 글, Valkey 블로그의 9.2 릴리스 글(11월 19일)·새 명령 글(12월 2일)·B+ 트리 글(11월 16일), Valkey 문서의 핫 키 추적·`FT.HYBRID`·`PHPREFIXES` 페이지, GitHub의 Valkey Search 1.3.0 릴리스 노트, ElastiCache 문서의 엔진 버전 페이지와 Valkey 버전별 동작 차이 페이지를 2026년 12월 17일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **Valkey**: Redis OSS에서 갈라져 나온 오픈 소스 인메모리 키-값 저장소입니다. Valkey 7.2에는 Redis OSS 7.2.4까지의 변경이 모두 들어 있습니다.[^ecdiff]
- **노드 기반 클러스터**: 노드를 직접 구성하는 ElastiCache 클러스터입니다. ElastiCache에는 이와 별도로 ElastiCache Serverless라는 배포 방식이 있습니다.[^ecver]
- **핫 키(hot key)**: 다른 키보다 훨씬 많은 요청이 몰리는 키입니다. 클러스터에서 키 하나는 샤드(shard, 키 공간을 나눠 맡는 노드 묶음) 하나에 속하므로 샤드를 늘려도 그 키의 부하는 나뉘지 않습니다.[^aws]
- **LFU(least frequently used) maxmemory 정책**: 메모리가 가득 찼을 때 덜 자주 쓰인 키부터 내보내는 정책입니다.
- **정렬 집합(sorted set)**: 멤버마다 점수가 붙어 점수 순으로 정렬되는 자료형입니다. 게임 순위표, 작업 스케줄러, 요청 수 제한기(rate limiter), 시간순 피드에 흔히 씁니다.[^aws]
- **RAG(Retrieval Augmented Generation)**: 질문과 관련된 문서를 먼저 검색해 LLM(대규모 언어 모델) 입력에 붙인 뒤 답을 만들게 하는 방식입니다.
- **라운드 트립(round trip)**: 클라이언트가 요청을 보내고 응답을 받는 왕복 한 번입니다. 같은 일을 하는 데 왕복이 늘면 지연 시간이 늘어납니다.

## 핫 키를 서버가 직접 찾는다

AWS는 지금까지 핫 키를 찾으려면 `valkey-cli --hotkeys`를 돌려야 했다고 설명했습니다. 이 방법은 LFU maxmemory 정책이 필요하고 키 공간 전체를 훑습니다.[^aws]

Valkey 9.2의 `HOTKEYS` 명령은 서버 안에서 핫 키를 찾습니다. 노드마다 자기가 처리하는 키 접근을 샘플링하므로 LFU 정책에 기대지 않습니다. `HOTKEYS GET`은 접근 빈도가 가장 높다고 추정한 키를 초당 접근 수(qps) 근삿값과 함께 돌려줍니다.[^aws] Valkey 프로젝트는 고정 크기 요약 안에서 상위 K개 키를 추적하는 Space-Saving 알고리즘을 쓴다고 밝혔습니다.[^vk92]

ElastiCache에서는 다음처럼 켜고 확인합니다.[^aws]

- 기본으로 꺼져 있습니다. 사용자 지정 파라미터 그룹에서 `hotkeys-top-k`를 설정하면 켜집니다(AWS 예시는 16). 재부팅 없이 적용됩니다.
- 클러스터 전체를 보려면 노드마다 `HOTKEYS GET`을 실행합니다.

Valkey 문서는 이 기능의 한계도 적었습니다.[^hotkeys]

- **근삿값입니다**: 기본으로 키 접근의 1%(`hotkeys-sampling-percentage`)만 기록하고 최대 `hotkeys-top-k`개(0~1000) 키만 추적합니다. 상위 K개에 정확히 들어가는지, 순서가 맞는지는 보장하지 않습니다.
- **마지막으로 끝난 창을 보여 줍니다**: 집계는 `hotkeys-window-seconds`(기본 1초) 길이의 창 단위로 하고 `HOTKEYS GET`은 진행 중인 창이 아니라 직전에 끝난 창을 보고합니다.
- **노드별 상태입니다**: 각 서버는 자기가 처리한 접근만 추적하고 클러스터 전체를 합친 보기는 없습니다.

AWS 글은 ElastiCache 파라미터로 `hotkeys-top-k`만 언급했고 샘플링 비율과 창 길이를 바꿀 수 있는지는 밝히지 않았습니다.[^aws]

## FT.HYBRID는 텍스트 검색과 벡터 검색의 순위를 합친다

ElastiCache는 Valkey 8.2에서 벡터 검색을, Valkey 9.0에서 전문 검색(full-text search)·집계·하이브리드 쿼리를 들여왔습니다. Valkey 9.2부터 ElastiCache의 검색은 Valkey Search 1.3을 씁니다.[^aws]

가장 큰 추가는 `FT.HYBRID` 명령입니다. 한 인덱스에서 검색 두 개를 돌립니다. 하나는 텍스트·태그·숫자 조건 검색이고 하나는 벡터 유사도 검색입니다. 두 결과에 각각 순위를 매긴 뒤 RRF(reciprocal rank fusion), 선형 결합, 사용자 정의 함수 가운데 하나로 두 순위 목록을 한 결과로 합칩니다.[^aws]

{% include diagram.html src="valkey-ft-hybrid-flow.svg" caption="FT.HYBRID는 두 검색을 따로 돌린 뒤 순위를 합친다" %}

기존의 필터를 건 벡터 쿼리와는 다릅니다. AWS와 릴리스 노트는 필터 쿼리에서 텍스트·태그 조건이 어떤 벡터 결과가 들어가는지를 좁히기만 한다고 설명합니다.[^aws][^vs13] `FT.HYBRID`에서는 두 검색이 모두 최종 순위에 반영됩니다.[^aws] AWS는 제품명, 오류 코드, 고객 ID처럼 정확히 일치하는 것이 의미 유사도만큼 중요한 RAG와 에이전트 메모리에서 이 차이가 중요하다고 설명했습니다.[^aws]

RRF는 점수 대신 순위만 씁니다. Valkey 문서에 따르면 한 검색에서 r번째(1부터 셈)인 문서는 1 / (c + r)을 받고 두 검색의 값을 더합니다. c의 기본값은 60이고 `COMBINE` 절을 쓰지 않으면 이 기본값의 RRF로 합칩니다.[^hybrid] 설명을 위해 문서 두 개를 가정해 봅시다.

- 문서 A가 텍스트 검색 1위, 벡터 검색 3위라면 1/61 + 1/63 ≈ 0.0164 + 0.0159 = 0.0323입니다.
- 문서 B가 벡터 검색 1위이고 텍스트 검색 결과에는 없다면 1/61 ≈ 0.0164입니다.

두 검색에 모두 걸린 A가 B보다 위에 옵니다. 두 검색의 점수 척도가 달라도 순위만 쓰므로 영향을 받지 않습니다.[^hybrid] RRF와 LINEAR에서 각 검색이 융합에 넘기는 상위 결과는 기본 20개(`WINDOW`)입니다. 다만 벡터 검색이 넘기는 문서는 `K`(기본 10)개를 넘지 않습니다. `LIMIT`을 쓰지 않으면 `FT.HYBRID`는 최대 10개를 돌려줍니다.[^hybrid]

Valkey Search 1.3에는 이 밖에 다음이 들어왔습니다.[^aws][^vs13]

- BM25 관련도 점수(릴리스 노트 이름은 BM25STD)
- 12개 언어 전문 검색(영어와 다른 11개 언어)
- 큰 결과 집합을 나눠 읽는 커서
- 정한 거리 안의 벡터를 찾는 벡터 범위 쿼리
- FLOAT16·BFLOAT16 벡터 타입

AWS는 Valkey 9.2의 검색을 노드 기반 클러스터에서 추가 비용 없이 쓸 수 있다고 밝혔습니다.[^aws]

## 큰 정렬 집합은 B+ 트리로 바뀌어 메모리를 덜 쓴다

Valkey 9.2는 큰 정렬 집합을 스킵 리스트(skiplist) 대신 B+ 트리로 저장해 멤버당 메모리를 줄였습니다. 멤버를 지우면 B+ 트리가 듬성듬성해진 잎 노드를 합치므로, 크기가 줄거나 점수가 자주 바뀌는 정렬 집합은 메모리를 돌려줍니다. 기본으로 켜져 있고 애플리케이션을 바꿀 필요가 없습니다.[^aws]

AWS 글은 B+ 트리 전환의 메모리 절감 수치를 따로 밝히지 않았습니다.[^aws] Valkey 프로젝트가 밝힌 수치는 다음 조건에서 나왔습니다.[^btree]

- 20바이트 멤버 500만 개를 넣은 시험이고 정렬 인덱스(스킵 리스트 대 B+ 트리)만 비교했습니다. 해시 테이블과 멤버 저장 방식은 그대로입니다.
- 멤버 데이터를 뺀 멤버당 오버헤드가 순서대로 넣으면 50.3바이트에서 28.5바이트로(43% 감소), 무작위 순서로 넣으면 32.0바이트로(36% 감소) 줄었습니다. 이 시험에서 약 109MB와 92MB를 아낀 셈입니다.
- 절감은 멤버 수에 비례하므로 작은 멤버가 많은 집합일수록 전체 메모리 대비 감소율이 크고 멤버가 클수록 줄어듭니다.

B+ 트리 전환으로 정렬 집합 명령의 동작이 바뀌지는 않습니다. 겉으로 보이는 차이는 큰 정렬 집합에서 `OBJECT ENCODING`이 `skiplist` 대신 `btree`를 돌려준다는 것 하나입니다. listpack 한도보다 작은 정렬 집합은 원래 스킵 리스트를 쓰지 않았으므로 영향이 없습니다.[^btree]

검색 인덱스도 메모리를 덜 씁니다. 해시 문서 안의 벡터를 키 공간과 인덱스에 따로 두지 않고 한 번만 저장해 함께 쓰고 태그 인덱스와 숫자 인덱스를 다시 설계했습니다.[^aws] Valkey Search 1.3.0 릴리스 노트는 태그 인덱스가 벤치마크에서 1.2보다 81~89% 적은 메모리를 쓰고, 숫자 인덱스는 값 종류가 많은 필드에서 메모리를 최대 2.4배 적게 쓴다고 적었습니다. FLOAT16·BFLOAT16 벡터는 벡터당 메모리를 대략 절반으로 줄입니다.[^vs13]

## Path Hash는 경로의 가장 긴 접두어를 한 번에 찾는다

Path Hash는 기수 트리(radix tree)로 만든 새 자료형입니다. 정확한 경로 조회, 가장 긴 접두어 매칭, 접두어 아래 경로 순회를 위해 설계됐습니다.[^aws] Valkey 프로젝트는 계층 라우팅과 자동 완성 인덱스를 쓰임새로 들었습니다.[^vk92]

AWS는 요청 경로에 맞는 가장 구체적인 라우트를 찾으려면 지금까지 라우트마다 키를 따로 두고 클라이언트가 점점 긴 접두어를 시도해야 했다고 설명했습니다. Path Hash에서는 라우트를 키 하나에 두고 명령 하나로 가장 구체적인 일치를 받습니다.[^aws] 각 경로에는 필드-값 쌍을 붙여 둘 수 있습니다.[^phprefixes]

```text
> PHSET routes /api/v2 FIELDS 1 backend api-v2
OK
> PHSET routes /api/v2/billing FIELDS 1 backend billing
OK
> PHPREFIXES routes /api/v2/billing/invoices/123 COUNT 1 WITHVALUES
1) 1) "/api/v2/billing"
   2) 1) "backend"
      2) "billing"
```

`PHPREFIXES`는 저장된 경로 가운데 질의 문자열의 바이트 접두어인 것을 긴 것부터 돌려주고 `COUNT 1`은 가장 긴 것 하나만 받게 합니다.[^phprefixes] 위 예에서는 `/api/v2`와 `/api/v2/billing`이 모두 접두어이지만 더 긴 `/api/v2/billing`이 나옵니다.

마지막 경로를 지우면 Path Hash 키도 자동으로 지워집니다. 사용량과 지연 시간은 새 CloudWatch 지표 `PathHashBasedCmds`와 `PathHashBasedCmdsLatency`로 볼 수 있습니다.[^aws]

## 조건을 확인하고 쓰는 일을 명령 하나로 한다

Valkey 9.2는 Lua 스크립트 없이 조건 확인과 쓰기를 한 단계에서 하는 조건부 명령을 늘렸습니다.[^aws]

- **`DELEX`**: 문자열 키의 값이 주어진 값과 같을 때(`IFEQ`) 또는 다를 때(`IFNE`)만 키를 지웁니다.[^aws][^vk92]
- **`SET ... IFNE`**: 현재 값이 주어진 값과 다를 때만 씁니다.[^vkcmd] Valkey 프로젝트는 값이 같아 쓰기를 건너뛰면 복제, AOF 쓰기, 다른 클라이언트의 `WATCH` 무효화도 일어나지 않는다고 설명했습니다.[^vkcmd]
- **`EXEC` 조건**: `EXEC`에 `IFEQ`·`IFNE`·`NX`·`XX` 조건을 붙여 `WATCH` 없이 낙관적 잠금(optimistic locking, 읽은 뒤 값이 바뀌지 않았을 때만 쓰는 방식)을 합니다.[^aws] 예를 들어 `EXEC IFEQ ver{foo} 1`은 `ver{foo}` 값이 아직 1일 때만 트랜잭션을 실행하고, 다른 클라이언트가 그 사이에 값을 바꿨으면 트랜잭션 전체를 버립니다.[^vkcmd]

Valkey 9.2 릴리스 글은 이 밖에 키 값을 늘리면서 만료 시간을 한 번에 정하는 `INCREX`, 스트림 메시지를 확인 처리와 동시에 지우는 `XACKDEL`, 스트림 항목을 지우는 `XDELEX`도 소개했습니다. 두 스트림 명령은 ACKED 모드에서 어떤 소비자 그룹도 더 필요로 하지 않을 때만 메시지를 지웁니다.[^vk92] AWS 글은 이 세 명령을 따로 다루지 않았습니다.[^aws]

## 업그레이드는 제자리에서, 동작 변경은 하나라고 AWS는 밝혔다

AWS는 Valkey 9.2가 호환성을 깨는 변경이 없는 마이너 릴리스이고 새 기능은 직접 켜서 쓴다고 밝혔습니다. 클라이언트, 명령, 데이터, `valkey9` 파라미터 그룹은 바꾸지 않고 그대로 넘어가도록 설계됐다고 적었습니다. 같은 글에서 큰 정렬 집합의 B+ 트리 저장은 기본으로 켜져 있다고 적었습니다.[^aws] AWS가 꼽은 동작 변경은 하나로, 노드가 이미 maxmemory 한도에 닿았으면 데이터를 늘릴 수 있는 다른 명령처럼 `SCRIPT LOAD`도 거부된다는 것입니다.[^aws]

AWS는 시작 방법을 이렇게 안내했습니다.[^aws]

- 지원되는 Valkey나 Redis OSS 클러스터를 AWS Management Console, AWS CLI, ElastiCache API에서 Valkey 9.2로 제자리 업그레이드합니다. 엔드포인트는 그대로입니다.
- 먼저 시험하려면 Valkey 클러스터의 백업을 새 Valkey 9.2 클러스터로 복원해 애플리케이션을 검증합니다.
- Amazon EC2에서 직접 운영하는 Valkey나 Redis OSS는 Online Migration으로 ElastiCache에 옮길 수 있습니다.

AWS 글은 노드 기반 클러스터를 기준으로 썼고 ElastiCache Serverless에서 Valkey 9.2를 쓸 수 있는지는 밝히지 않았습니다.[^aws]

업스트림(오픈 소스 Valkey) 쪽 자료에는 경계 상황의 동작 변경이 몇 가지 더 적혀 있습니다.

- Valkey 9.2 릴리스 글은 `ZRANGEBYSCORE`·`ZCOUNT` 같은 정렬 집합 명령이 점수 범위로 `(`만 있거나 빈 문자열이면 예전처럼 0으로 보지 않고 거부한다고 적었습니다. 능동 만료(active expiration)도 변경 카운터(dirty counter)에 들어가므로 저장 지점(save point)이 더 자주 걸릴 수 있다고 했습니다. 나중에 다운그레이드할 수도 있다면 그럴 일이 없다고 확신할 때까지 새 기능을 켜지 말라고 권했습니다.[^vk92]
- Valkey Search 1.3.0 릴리스 노트는 `SORTBY` 없는 `FT.SEARCH` 결과가 이제 관련도 점수 순으로 나온다고 적었습니다. 정해진 순서가 필요하면 `SORTBY`를 붙이라고 안내합니다.[^vs13]

## 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 핫 키를 찾으려는 팀 | 사용자 지정 파라미터 그룹에서 `hotkeys-top-k`를 켜고 노드마다 `HOTKEYS GET` 실행. 결과는 샘플링한 근삿값이고 노드별임[^aws][^hotkeys] |
| `OBJECT ENCODING` 값을 검사하는 모니터링·테스트 | 큰 정렬 집합에서 `skiplist` 대신 `btree`가 나옴[^btree] |
| 메모리 절감을 기대하고 노드를 줄이려는 팀 | 36~43%는 Valkey 프로젝트의 정렬 인덱스 시험 수치[^btree]. 자기 데이터로 메모리를 직접 재 보고 판단 |
| `FT.SEARCH` 결과 순서에 기대는 애플리케이션 | Valkey Search 1.3.0 릴리스 노트 기준, `SORTBY` 없는 결과는 관련도 점수 순. 고정 순서가 필요하면 `SORTBY`[^vs13] |
| maxmemory 한도 근처에서 도는 노드 | 한도에 닿으면 `SCRIPT LOAD`가 거부됨[^aws] |
| 다운그레이드 가능성을 남겨 두려는 팀 | 새 기능은 되돌아갈 일이 없다고 확신할 때 켜기[^vk92] |
| ElastiCache Serverless 사용자 | AWS 발표는 노드 기반 클러스터 기준[^aws] |

## 생각: 가장 반가운 것은 HOTKEYS다

여기서부터는 개인적인 생각입니다.

이번 변경 가운데 운영에서 가장 먼저 쓸 것은 `HOTKEYS`로 봅니다. 핫 키 하나가 노드를 괴롭힐 때 샤드를 늘려도 소용이 없다는 점은 AWS도 설명했고[^aws], 그 키를 찾는 데 LFU 정책과 전체 키 공간 스캔이 필요했던 것이 그동안의 불편이었습니다.[^aws] 다만 결과는 샘플링한 근삿값이고(Valkey 문서 기준 기본 1%) 노드별로만 나옵니다.[^hotkeys] 대시보드에 올린다면 노드를 돌며 모아 합치는 작업은 여전히 내가 해야 합니다.

메모리 수치는 조심해서 읽어야 한다고 봅니다. 36~43%는 20바이트 멤버 500만 개의 정렬 인덱스만 비교한 값이고 멤버가 클수록 전체 대비 감소율은 작아집니다.[^btree] 노드 크기를 줄일지는 업그레이드 뒤 자기 데이터로 메모리를 재 보고 정하겠습니다.

`FT.HYBRID`는 RAG용으로 Valkey를 쓰는 팀에게 반가운 기능입니다. 키워드 검색과 벡터 검색 결과를 애플리케이션에서 합치던 코드를 명령 하나로 바꿀 수 있습니다.[^aws] 그래도 Search 1.3에서 `FT.SEARCH`의 기본 정렬이 바뀐 점[^vs13]은 AWS 발표문에 없으니, 검색을 쓰는 클러스터라면 백업을 복원한 새 클러스터에서 먼저 돌려 보는 편이 안전해 보입니다.

## 참고 자료

[^aws]: [Announcing Valkey 9.2 for Amazon ElastiCache — AWS Database Blog](https://aws.amazon.com/blogs/database/announcing-valkey-9-2-for-amazon-elasticache/). 2026-12-16 게시. ElastiCache의 Valkey 9.2 지원, Path Hash·HOTKEYS·Valkey Search 1.3·조건부 명령, 정렬 집합·검색 인덱스 메모리, 호환성과 업그레이드 방법.
[^vk92]: [Valkey 9.2 offers forkless snapshots, compressed replication, ACL roles, and more — Valkey Blog](https://valkey.io/blog/valkey-9.2-release/). 2026-11-19 게시. 오픈 소스 Valkey 9.2 릴리스, 새 명령, 핫 키 탐지, 업그레이드·다운그레이드 주의 사항.
[^vkcmd]: [Valkey 9.2: Fewer Reasons to Reach for Lua — Valkey Blog](https://valkey.io/blog/valkey-9.2-new-commands/). 2026-12-02 게시. `SET IFNE`, 조건부 `EXEC` 예시.
[^btree]: [From Skiplists to B+ Trees: Making Valkey Sorted Sets More Memory Efficient — Valkey Blog](https://valkey.io/blog/from-skiplist-to-b+tree/). 2026-11-16 게시. 정렬 집합 B+ 트리(fbtree)의 구조, 메모리 시험 조건과 결과, `OBJECT ENCODING` 변화.
[^hotkeys]: [Hot key tracking — Valkey Documentation](https://valkey.io/topics/hotkeys/). 2026-12-17 조회. 샘플링·창·노드별 상태, 설정 파라미터 기본값과 범위.
[^hybrid]: [FT.HYBRID — Valkey Documentation](https://valkey.io/commands/ft.hybrid/). 2026-12-17 조회. 융합 방법, RRF 계산식과 기본값, 기본 반환 개수.
[^phprefixes]: [PHPREFIXES — Valkey Documentation](https://valkey.io/commands/phprefixes/). 2026-12-17 조회. 접두어 일치 순서, `COUNT`·`WITHVALUES` 옵션.
[^vs13]: [Valkey Search 1.3.0 release notes — GitHub](https://github.com/valkey-io/valkey-search/releases/tag/1.3.0). 2026-11-18 게시. 새 기능, 업그레이드 주의 사항, 인덱스 메모리 절감 수치.
[^ecver]: [Engine versions and upgrading in ElastiCache — Amazon ElastiCache User Guide](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/engine-versions.html). 2026-12-17 조회. 엔진 버전별 기능, ElastiCache Serverless와 노드 기반 클러스터.
[^ecdiff]: [Major version behavior and compatibility differences for Valkey — Amazon ElastiCache User Guide](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/VersionManagementConsiderations-valkey.html). 2026-12-17 조회. Valkey 7.2와 Redis OSS 7.2.4의 관계.
