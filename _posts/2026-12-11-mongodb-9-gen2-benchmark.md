---
date: 2026-12-11 12:01:00 +0900
title: "MongoDB 9.0을 Atlas Gen2에서 잰 벤치마크, 처리량 최대 3.34배는 8.0·Gen1과 견준 합산 효과"
category: news
subcategory: new release
excerpt: "MongoDB가 12월 10일 MongoDB 9.0을 Atlas Gen2 인프라에서 돌린 벤치마크를 공개했습니다. 8.0을 Gen1에서 돌린 구성과 비교해 여섯 워크로드에서 처리량이 1.93~3.34배, 가격 대비 성능이 1.69~2.94배였다고 밝혔습니다. 버전과 인프라를 함께 바꾼 비교라 두 효과가 섞여 있습니다. 시험 조건, Gen2가 무엇인지, 9.0으로 올리기 전에 확인할 것을 정리합니다."
last_modified_at: 2026-12-11 12:01:00 +0900
permalink: /news/:title/
image: /assets/img/og/mongodb-9-gen2-benchmark.png
---

MongoDB가 12월 10일 블로그에 MongoDB 9.0을 Atlas의 Gen2 인프라에서 돌린 벤치마크 결과를 올렸습니다.[^bench] 한마디로 **"MongoDB 8.0 + Gen1" 구성과 "MongoDB 9.0 + Gen2" 구성을 16 vCPU 노드에서 견준 성능 비교**입니다. MongoDB는 여섯 워크로드에서 9.0 + Gen2 쪽 처리량이 1.93~3.34배, 가격 대비 성능이 1.69~2.94배였다고 밝혔습니다.[^bench] 새 버전 출시 소식은 아닙니다. MongoDB 9.0.0은 9월 28일에 나왔고[^rn] Gen2는 7월 7일에 발표됐습니다.[^gen2blog]

> **한눈에 보기**
>
> - **무엇인가**: MongoDB 9.0 + Gen2 구성을 MongoDB 8.0 + Gen1 구성과 비교한 MongoDB의 자체 벤치마크입니다. 노드는 양쪽 모두 16 vCPU이고 메모리는 64GB나 128GB였습니다.[^bench]
> - **3.34배의 출처**: 작업 집합이 메모리에 다 들어가는 조건의 YCSB 95/5(읽기 95%) 시험 하나에서 나온 값입니다. 초당 트랜잭션이 64,320에서 214,980으로 늘었습니다.[^bench]
> - **두 효과가 섞여 있습니다**: 버전(8.0 → 9.0)과 인프라 세대(Gen1 → Gen2)를 함께 바꿨기 때문에, MongoDB는 이 결과가 둘을 합친 효과이고 어느 한쪽만 떼어 본 값이 아니라고 밝혔습니다.[^bench]
> - **Gen2는 무엇인가**: Atlas 전용 클러스터의 새 인프라 세대입니다. AWS와 Google Cloud의 M30 이상 티어에서 쓸 수 있고 Atlas Core 클러스터에서는 저장 용량과 IOPS를 따로 늘릴 수 있습니다. Azure에는 없습니다.[^atlas]
> - **보장이 아닙니다**: MongoDB는 통제된 환경의 결과이며 운영 성능은 워크로드·데이터 크기·접근 패턴·구성에 따라 다르다고 적었습니다. TPC-C에서 파생한 워크로드는 TPC-C 규격을 따르지 않고 감사를 받지 않았습니다.[^bench]

이 글은 MongoDB 블로그의 12월 10일 벤치마크 글, 7월 7일 Gen2 소개 글, 10월 5일 MongoDB 9.0 소개 글, 12월 9일 Kovai.co 고객 사례 글과 MongoDB 9.0 릴리스 노트, Atlas 문서의 클러스터·저장소·AWS·Google Cloud 페이지, MongoDB 문서의 버전 정책 페이지를 2026년 12월 11일(KST)에 확인한 내용을 기준으로 합니다. 날짜는 각 원문에 적힌 게시일입니다.

## 먼저 알아 둘 말

- **Atlas 전용(dedicated) 클러스터와 티어**: MongoDB Atlas는 MongoDB를 관리형으로 운영하는 클라우드 서비스입니다. 전용 클러스터는 M10, M30, M60처럼 티어 이름으로 크기를 고릅니다. 예를 들어 AWS의 Gen2 M60은 vCPU 16개와 RAM 64GiB입니다.[^aws]
- **클러스터 세대(Gen1·Gen2)**: 같은 티어라도 밑에 깔린 클라우드 하드웨어 세대가 다릅니다. Gen2는 더 새로운 하드웨어에서 돌고 AWS에서는 주로 M8g 인스턴스를, Google Cloud에서는 C4A 인스턴스를 씁니다.[^atlas][^aws][^gcp]
- **IOPS(Input/Output Operations per Second)**: 디스크가 1초에 처리하는 읽기·쓰기 요청 수입니다. 데이터가 메모리에 다 들어가지 않으면 디스크를 읽어야 하므로 IOPS가 성능에 영향을 줍니다.
- **in-cache와 out-of-cache**: 작업 집합(working set, 워크로드가 자주 건드리는 데이터)이 메모리에 다 들어가는 시험이 in-cache, 그보다 커서 저장 장치 입출력이 결과에 영향을 주는 시험이 out-of-cache입니다.[^bench]
- **YCSB와 TPC-C**: YCSB(Yahoo! Cloud Serving Benchmark)는 키-값 형태의 읽기·쓰기를 섞어 보내는 벤치마크이고 "95/5"는 읽기 95%·쓰기 5% 비율입니다. TPC-C는 주문 처리 같은 트랜잭션 업무를 흉내 내는 표준 벤치마크입니다.
- **가격 대비 성능(price-performance)**: 원 글의 정의는 "처리량을 노드의 시간당 가격으로 나눈 값"입니다.[^bench] 같은 돈으로 처리하는 일의 양이라고 보면 됩니다.

## 비교는 버전과 인프라를 함께 바꾼 두 구성 사이에서 했다

MongoDB가 밝힌 시험 조건은 다음과 같습니다.[^bench]

| 항목 | 비교 기준 | 비교 대상 |
| --- | --- | --- |
| MongoDB 버전 | 8.0 | 9.0 |
| 인프라 세대 | Gen1 | Gen2 |
| 저장소 IOPS 구성 | provisioned IOPS | standard provisioned IOPS(Gen2에서 쓸 수 있게 된 구성) |
| 노드 크기 | 16 vCPU, 메모리 64GB 또는 128GB | 16 vCPU, 메모리 64GB 또는 128GB |

원 글은 어느 시험에서 어느 쪽이 64GB와 128GB였는지는 밝히지 않았습니다. 부하는 CPU 사용률이 약 80% 이상이 되도록 맞췄습니다.[^bench] 원 글은 클라우드 공급자와 클러스터 티어 이름을 밝히지 않았습니다. Atlas 문서는 standard IOPS와 provisioned IOPS의 구분이 AWS에서 돌리는 클러스터에만 있다고 적습니다.[^storage]

저장소 구성도 양쪽이 다릅니다. 이 구분이 문서상 AWS에만 있으므로 AWS에서 시험했을 가능성이 높지만 원 글은 이를 밝히지 않았고 "standard provisioned IOPS"가 문서의 어느 옵션에 해당하는지도 정의하지 않았습니다. 참고로 Atlas 문서에 따르면 AWS에서 standard IOPS는 범용 SSD(General Purpose SSD) 볼륨을, provisioned IOPS는 Provisioned IOPS SSD 볼륨을 씁니다. 범용 SSD는 기준 성능을 99%의 시간 동안, Provisioned IOPS SSD는 정한 성능을 99.9%의 시간 동안 내도록 설계됐습니다.[^storage] 문서는 provisioned IOPS 쪽이 정한 IOPS를 더 꾸준히 내고 p90 지연 시간(요청의 90%가 이보다 빨리 끝나는 시간)을 낮춘다고 설명합니다.[^storage]

그래서 이 결과는 MongoDB 9.0만의 효과도, Gen2만의 효과도 아닙니다. MongoDB는 두 변경을 함께 비교했으므로 결과가 둘을 합친 효과를 보여 준다고 밝혔습니다.[^bench] out-of-cache YCSB 결과에 대해서는 인프라 세대와 저장소 구성의 변화가 합쳐진 효과라고 따로 적었습니다.[^bench]

{% include diagram.html src="mongodb-9-gen2-comparison.svg" caption="벤치마크는 세 가지를 함께 바꿨고 Kovai.co 사례는 버전만 바꿨다" %}

## 처리량은 1.93~3.34배, 가격 대비 성능은 1.69~2.94배였다

워크로드별 결과는 다음과 같습니다. 배수는 8.0 + Gen1 대비 9.0 + Gen2의 값입니다.[^bench]

| 워크로드 | 처리량 | 가격 대비 성능 |
| --- | --- | --- |
| TPC-C 파생, in-cache | 2.03배 | 1.77배 |
| TPC-C 파생, out-of-cache | 1.93배 | 1.69배 |
| YCSB 95/5, in-cache | 3.34배 | 2.77배 |
| YCSB 95/5, out-of-cache | 2.50배 | 2.94배 |
| 혼합 워크로드, in-cache | 2.35배 | 1.94배 |
| 혼합 워크로드, out-of-cache | 2.3배 | 2.05배 |

처리량 단위는 TPC-C 파생 워크로드가 분당 트랜잭션, 나머지가 초당 트랜잭션입니다.[^bench] 원 글은 혼합 워크로드의 구성(읽기·쓰기 비율 등)을 밝히지 않았습니다.

**처리량이 가장 크게 늘어난 곳**은 in-cache YCSB 95/5, 즉 읽기 위주 시험입니다. 초당 트랜잭션이 64,320에서 214,980으로 늘어 3.34배가 됐습니다.[^bench] 제목의 "최대 3.34배"는 이 한 줄에서 나온 값입니다. 가장 작은 증가는 out-of-cache TPC-C 파생 시험의 1.93배였습니다.[^bench]

**가격 대비 성능이 가장 크게 좋아진 곳**은 out-of-cache YCSB 시험입니다. 처리량은 2.50배였고 시험한 Gen2 구성(standard provisioned IOPS)의 시간당 가격이 Gen1 구성(provisioned IOPS)보다 15% 낮아서 가격 대비 성능은 2.94배가 됐습니다.[^bench] 정의대로 계산하면 2.50 ÷ 0.85 ≈ 2.94로 맞습니다.

나머지 다섯 줄은 처리량 배수가 가격 대비 성능 배수보다 큽니다. 가격 대비 성능이 "처리량 ÷ 시간당 가격"이므로, 이 다섯 경우에는 비교한 Gen2 구성의 시간당 가격이 Gen1 구성보다 높았다는 계산이 나옵니다. 원 글은 구성별 시간당 가격을 따로 밝히지 않았습니다.

MongoDB는 시험한 구성에서 처리량이 늘면 일부 워크로드는 여유(headroom)가 커질 수 있지만 그것이 비용 변화로 이어지는지는 워크로드·성능 목표·구성에 따라 다르다고 적었습니다. 자기 워크로드를 대표하는 부하로 직접 시험해 보는 것이 영향을 이해하는 가장 좋은 방법이라고도 밝혔습니다.[^bench]

## Gen2는 저장 용량과 IOPS를 따로 늘리는 새 인프라 세대다

Gen2는 7월 7일 Atlas M30 이상 전용 클러스터용으로 발표됐고 9월 10일에 갱신된 소개 글은 AWS와 Google Cloud를 제공 범위로 적습니다.[^gen2blog] Atlas 문서가 정리한 Gen1과 Gen2의 차이는 다음과 같습니다.[^atlas]

| 항목 | Gen1 | Gen2 |
| --- | --- | --- |
| 저장 용량과 standard IOPS | 함께 늘어남 | 따로 늘림 |
| 최대 standard IOPS | AWS 16k, Google Cloud 100k | AWS 80k, Google Cloud 160k(읽기·쓰기 합산) |
| 티어 | 모든 티어 | M30 이상 |
| 클라우드 | AWS, Google Cloud, Azure | AWS, Google Cloud |
| 자동 확장(Atlas Core 클러스터) | 반응형·예측형 | 반응형만 |

Gen1에서는 standard IOPS가 저장 용량과 함께 늘어납니다.[^atlas] Gen2 소개 글은 이 때문에 쓰지 않는 저장 공간까지 사야 했던 문제를 Gen2가 없앤다고 설명합니다.[^gen2blog] Gen2 Atlas Core 클러스터에서는 기본 IOPS 위에 Extended Standard IOPS로 IOPS를 더 할당하고 IOPS와 저장 용량은 따로 요금이 매겨집니다. 디스크가 1,000GB 이하이면 기본 IOPS는 3,000입니다.[^storage]

쓰는 방법도 문서에 있습니다.[^atlas]

- Atlas UI에서 새 클러스터를 만들면 조건이 맞는 클러스터에는 Gen2가 자동으로 선택됩니다. Atlas Core 클러스터는 Gen1을 골라도 됩니다.
- Atlas Administration API와 Atlas CLI에서는 티어 이름 뒤에 `_GEN_2`를 붙입니다. Gen1 M30은 `M30`, Gen2 M30은 `M30_GEN_2`입니다.
- 기존 클러스터는 티어를 바꾸는 것과 같은 방법으로 세대를 바꿉니다. 한 클러스터 안에서 Gen1과 Gen2 노드를 섞을 수는 없습니다.
- 모든 리전이 Gen2를 지원하지는 않습니다. 여러 리전에 걸친 클러스터는 모든 리전이 Gen2를 지원해야 합니다.

## 버전만 바꾼 고객 사례도 함께 실렸다

같은 글은 Kovai.co의 지식 베이스 서비스 Document360 사례를 함께 소개했습니다. 앞의 벤치마크와 달리 같은 Atlas M40 3노드 복제본 세트(replica set)에서 MongoDB 8.0과 9.0만 바꿔 비교해 인프라가 아니라 데이터베이스 버전의 영향만 떼어 봤습니다.[^bench]

Kovai.co가 12월 9일에 쓴 글에 따르면 시험 조건과 결과는 다음과 같습니다.[^kovai]

- 운영 코드에서 그대로 가져온 쿼리 패턴 30개(읽기 22개, 쓰기 7개, 다중 문서 트랜잭션 1개)를 MongoDB 8.0.37과 9.0.7에 같은 입력으로 다시 보냈습니다. 두 버전 모두 FCV(feature compatibility version, 기능 호환 버전) 8.0으로 돌렸습니다.
- 데이터는 15개 워크스페이스에서 뽑은 실제 애플리케이션 데이터로, 아티클(지식 베이스 글) 약 69만 5,000개(6.8GB), 카테고리 16만 2,000개, 카테고리 트리 항목 82만 5,000개입니다.
- 비교 가능한 44개 시험 구간 가운데 26개에서 9.0의 중앙값 지연 시간이 세 번의 8.0 실행 모두보다 5% 넘게 낮았고, 17개는 5% 안쪽 차이, 1개는 더 느렸습니다. 쓰기 지연 시간의 중앙값 변화는 20% 감소였습니다.
- 문서 200개를 한 번에 지우는 작업은 중앙값 지연 시간이 17.83ms에서 8.29ms로 54% 줄었고 처리량은 초당 28건에서 56건으로 늘었습니다.
- 실제 비율로 섞은 혼합 부하에서는 동시 클라이언트 32개일 때 초당 544건에서 605건으로 11% 늘었습니다.

Kovai.co는 이 결과가 9.0을 한 번 깨끗하게 돌린 결과라서 참고용(indicative)으로 본다고 적었습니다.[^kovai]

## MongoDB 9.0은 9월 28일에 나온 메이저 버전이다

MongoDB 9.0.0은 9월 28일에 나왔고 12월 8일에 나온 9.0.9가 이 글을 쓰는 시점의 최신 패치입니다. 9.0.9 릴리스 노트는 이 패치에 중요한 보안·안정성 개선이 들어 있고 CVE 여러 건을 고쳤다고 적었습니다.[^rn] MongoDB는 메이저 버전을 5년 동안 지원합니다.[^versions]

10월 5일 9.0 소개 글에서 MongoDB는 8.0과 비교해 트랜잭션 워크로드 처리량이 최대 20% 높고, find-one 쿼리는 최대 35%, update-one 쿼리는 최대 30% 빠르다고 밝혔습니다. 이 수치는 공개 벤치마크 방법론으로 9.0과 8.0을 비교한 MongoDB 내부 시험 결과이며, 워크로드·배포·하드웨어·구성에 따라 다를 수 있다고 덧붙였습니다.[^intro]

릴리스 노트에 적힌 9.0의 변경 가운데 올리기 전에 알아 둘 것을 몇 가지 골랐습니다.[^rn]

- **쿼리 하나의 메모리 한도**: 쿼리 작업 하나가 쓸 수 있는 메모리 총량에 한도가 생겼습니다. 기본값은 1GB와 서버 프로세스가 쓸 수 있는 메모리의 20% 가운데 큰 값이고 넘으면 `ExceededMemoryLimit` 등의 오류로 실패합니다. 이전 버전에서는 작업 전체가 쓰는 메모리 총량에 한도가 없었습니다. 단계별 100MB 한도는 그대로입니다.
- **동시 다중 문서 트랜잭션 수 제한**: 외부 클라이언트가 동시에 열 수 있는 다중 문서 트랜잭션 수가 `maxConcurrentMultiDocumentTransactions`(기본값 10,000)로 제한됩니다. 한도에 닿으면 새 트랜잭션은 `TooManyOpenTransactions` 오류를 받습니다.
- **서버 쪽 JavaScript 복귀**: 8.0에서 지원 중단(deprecated)으로 표시됐던 `$accumulator`, `$function`, `$where`가 WebAssembly 기반 JavaScript 엔진으로 다시 지원됩니다.
- **Queryable Encryption 부분 일치 검색 GA**: 암호화한 문자열 필드에서 접두어·접미어·부분 문자열 검색이 정식 기능이 됐습니다.
- **알려진 문제**: FCV 9.0에서 `listIndexes`가 simple collation 인덱스에 `collation: { locale: "simple" }`를 보고합니다. 이 때문에 Mongoose의 `syncIndexes()`는 실행할 때마다 바뀌지 않은 인덱스를 지우고 다시 만듭니다. 시작 시 이를 호출하는 앱은 인덱스가 잠시 사라지거나 성능이 떨어지거나 서비스를 쓸 수 없게 될 수 있고, 인덱스 재구축이 느리면 재시작 루프에 빠질 수도 있습니다. Doctrine ODM과 Beanie(`allow_index_dropping`이 `true`일 때)도 영향을 받을 수 있습니다. 9.0.9 기준으로 아직 고쳐지지 않았습니다. 릴리스 노트는 시작 시 `syncIndexes()` 호출을 멈추고, Mongoose를 쓰면 9.10.4나 8.24.5로 올리라고 안내합니다.
- **샤드 클러스터의 config 서버 연결**: 9.0.0 이후 샤드 클러스터의 노드는 config 서버마다 최소 `ShardingTaskExecutorPoolMinSize`개의 연결을 엽니다. 이 때문에 config 서버의 연결이 바닥나 config 서버를 쓸 수 없게 될 수 있습니다. 전용 config 서버를 둔 클러스터에서 `ShardingTaskExecutorPoolMinSize`를 1보다 크게 설정했다면, 영향을 받는 9.0 릴리스로 올리기 전에 `ShardingTaskExecutorPoolMinSizeForConfigServers`를 1로 설정하라고 릴리스 노트는 안내합니다. 내장(embedded) config 서버를 쓰는 클러스터는 올리기 전에 MongoDB 지원팀에 문의하라고 합니다. 이 문제는 아직 열려 있습니다.

## 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 벤치마크 수치로 비용 절감을 계산하려는 팀 | 결과는 8.0 + Gen1과 9.0 + Gen2를 함께 바꾼 합산 효과이고, 저장소 IOPS 구성도 달랐음. 자기 워크로드로 직접 시험해야 함[^bench] |
| AWS에서 provisioned IOPS를 쓰는 Gen1 클러스터 | standard IOPS로 바꾸면 성능 일관성 설계 목표가 99.9%에서 99%로 바뀜[^storage] |
| Gen2로 옮기려는 팀 | M30 이상, AWS·Google Cloud만, 리전 지원 여부, Atlas Core는 예측형 자동 확장 없음[^atlas] |
| Atlas Administration API로 클러스터를 갱신하는 팀 | Gen2 클러스터를 Update One Cluster 엔드포인트로 갱신할 때 `instanceSize`에 `_GEN_2` 값을 써야 함. Gen1 값을 쓰면 세대가 Gen1으로 바뀔 수 있음[^atlas] |
| 9.0으로 올리려는 팀 | 쿼리당 메모리 한도, 동시 트랜잭션 수 제한, Mongoose `syncIndexes()` 문제(9.0.9에서도 미해결), 샤드 클러스터의 config 서버 연결 수 설정, 최신 패치(9.0.9)[^rn] |

## 생각: 숫자보다 비교 설계를 먼저 읽어야 한다

여기서부터는 개인적인 생각입니다.

제목의 3.34배는 읽기 95% 시험, 그것도 작업 집합이 메모리에 다 들어가는 조건에서 나온 값입니다.[^bench] 나머지 다섯 시험(TPC-C 파생 두 개, out-of-cache YCSB, 혼합 워크로드 두 개)의 처리량 배수는 1.93~2.50배였습니다.[^bench] 자기 서비스가 어느 줄에 가까운지는 워크로드 성격(읽기 위주인지, 트랜잭션 위주인지)과 작업 집합 크기를 보고 골라야 하고 3.34배를 기대치로 잡을 일은 아니라고 봅니다.

비교 설계도 눈에 띕니다. 버전, 인프라 세대, 저장소 IOPS 구성이 한꺼번에 바뀌었고 가장 좋은 가격 대비 성능(2.94배)은 시간당 15% 싼 구성(Gen2 + standard provisioned IOPS)으로 바꾼 효과가 들어간 값입니다.[^bench] 이 배수를 9.0 업그레이드의 효과로 읽으면 안 됩니다. 버전만의 효과는 같은 글에 실린 Kovai.co 사례처럼 같은 클러스터에서 버전만 바꿔 잰 결과가 더 가깝고 그 사례의 혼합 부하 처리량 증가는 11%였습니다.[^kovai] 다만 이 사례는 M40 클러스터(노드당 4 vCPU)에서 두 버전 모두 FCV 8.0으로, 9.0을 한 번만 돌려 잰 결과이고 워크로드도 다르므로 벤치마크 배수와 바로 견줄 수는 없습니다.[^kovai]

그래도 Gen2에서 IOPS를 저장 용량과 따로 살 수 있게 된 것은 실제로 쓸모 있는 변화로 보입니다.[^atlas] 저도 옮긴다면 버전 업그레이드와 세대 전환을 한 번에 하지 않고 나눠서, 각 단계의 효과를 따로 재 보겠습니다.

## 참고 자료

[^bench]: [MongoDB 9.0 on Gen2: Better Price-Performance and Up to 3.34x More Throughput — MongoDB Blog](https://www.mongodb.com/company/blog/product-release-announcements/9-0-on-gen2-better-price-performance-up-to-3-point-34x-more-throughput). 2026-12-10 게시. 시험 조건, 워크로드별 처리량·가격 대비 성능 배수, 가격 대비 성능의 정의, Kovai.co Document360 요약.
[^gen2blog]: [Introducing Atlas Gen2 on AWS and GCP for M30+ Dedicated Clusters — MongoDB Blog](https://www.mongodb.com/company/blog/product-release-announcements/introducing-atlas-gen2-on-aws-m30-dedicated-clusters). 2026-07-07 게시(2026-09-10 갱신). Gen2 발표, 저장 용량과 IOPS의 분리, 제공 범위.
[^intro]: [MongoDB 9.0: This Is What a Database Should Be — MongoDB Blog](https://www.mongodb.com/company/blog/product-release-announcements/mongodb-9-0-this-is-what-a-database-should-be). 2026-10-05 게시. MongoDB 9.0 소개, 8.0 대비 성능 수치와 시험 조건 주석.
[^kovai]: [Kovai.co’s Document360 Cuts Database Write Latency by 54% with MongoDB 9.0 — MongoDB Blog](https://www.mongodb.com/company/blog/innovation/kovai-cos-document360-cuts-database-write-latency-by-54-percent-with-9-0). 2026-12-09 게시. 시험 방법, 8.0.37 대 9.0.7 결과.
[^rn]: [Release Notes for MongoDB 9.0 — MongoDB Docs](https://www.mongodb.com/docs/manual/release-notes/9.0/). 2026-12-11 조회. 패치 릴리스 날짜(9.0.0~9.0.9), 일반 변경, 보안 변경, 알려진 문제.
[^versions]: [MongoDB Versions and Upgrade Paths — MongoDB Docs](https://www.mongodb.com/docs/mongodb-versions/). 2026-12-11 조회. 버전 번호 체계, 릴리스 유형, 지원 기간.
[^atlas]: [Manage Clusters — MongoDB Atlas Docs](https://www.mongodb.com/docs/atlas/manage-clusters/). 2026-12-11 조회. Gen2 전용 클러스터, 고려 사항, Gen1·Gen2 비교 표.
[^storage]: [Customize Storage on an Atlas Core Cluster — MongoDB Atlas Docs](https://www.mongodb.com/docs/atlas/customize-storage/). 2026-12-11 조회. standard IOPS와 provisioned·High Performance IOPS, Extended Standard IOPS.
[^aws]: [Amazon Web Services (AWS) — MongoDB Atlas Docs](https://www.mongodb.com/docs/atlas/reference/amazon-aws/). 2026-12-11 조회. AWS Gen2 티어별 인스턴스·vCPU·RAM.
[^gcp]: [Google Cloud — MongoDB Atlas Docs](https://www.mongodb.com/docs/atlas/reference/google-gcp/). 2026-12-11 조회. Google Cloud Gen2 티어별 인스턴스·vCPU·RAM.
