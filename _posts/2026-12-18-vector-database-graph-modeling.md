---
date: 2026-12-18 22:50:16 +0900
title: "Graph RAG의 지식은 어떻게 저장할까: 그래프 DB 모델링, Cypher, 온톨로지"
category: ai/ml
excerpt: "Graph RAG가 쓰는 지식 그래프를 저장하는 쪽을 정리합니다. 벡터 검색만으로 관계를 묻는 질문이 어려운 이유, 노드·관계·속성으로 이루어진 속성 그래프와 Cypher, 무엇을 노드로 둘지 정하는 모델링 절차, RDF·OWL·SHACL로 개념을 정의하는 온톨로지, Neo4j·Amazon Neptune·ArangoDB의 특징을 각 제품과 W3C의 공식 문서에 근거해 다룹니다. Cypher·RDF·AQL은 직접 실행한 작은 예제로 보여 줍니다."
last_modified_at: 2026-12-18
series: "벡터 DB"
series_index: "12 / 13"
image: /assets/img/og/vector-database-graph-modeling.png
---

**시리즈** · [1. 개념과 제품·사용 지표](/writing/vector-database-overview/) · [2. 선택 기준과 기능 비교](/writing/vector-database-selection/) · [3. AWS 전용 벡터 검색](/writing/aws-vector-search/) · [4. 스키마와 컬렉션 설계](/writing/vector-database-schema-design/) · [5. 벡터 구조와 청킹 전략](/writing/vector-database-vector-design/) · [6. 메타데이터 설계](/writing/vector-database-metadata-design/) · [7. 관계 설계](/writing/vector-database-relationship-design/) · [8. 검색·응답 검증](/writing/vector-database-rag-failure-diagnosis/) · [9. RAG 구조와 발전](/writing/vector-database-rag-architecture/) · [10. Advanced RAG 기법](/writing/vector-database-advanced-rag/) · [11. Modular RAG 조립](/writing/vector-database-modular-rag/) · **12. 그래프 DB 모델링과 온톨로지** · [13. Graph RAG 구축](/writing/vector-database-graph-rag/)

[9편](/writing/vector-database-rag-architecture/)에서 GraphRAG가 문서에서 엔티티와 관계를 뽑아 그래프를 만들고 그 그래프로 답한다는 것을 개요로 봤습니다. 이 연재의 마지막 두 편은 그 그래프를 다룹니다. 이 글은 지식을 그래프로 담는 방법을, [13편](/writing/vector-database-graph-rag/)은 문서에서 그래프를 자동으로 만들고 검색에 쓰는 방법을 다룹니다.

사내 운영 문서로 RAG를 만들었고 문서가 세 개 있다고 해 봅시다.

1. “결제 API는 승인 요청을 payments-db에 기록합니다. 담당은 결제팀입니다.”
2. “정산 API는 매일 새벽 payments-db에서 승인 내역을 읽어 정산합니다. 담당은 정산팀입니다.”
3. “payments-db 응답이 느려지면 커넥션 풀 사용률부터 확인합니다.”

여기에 “payments-db가 느려지면 어느 서비스와 팀이 영향을 받나요?”라는 질문이 들어옵니다. 질문과 가장 비슷한 청크는 3번이지만 3번에는 서비스도 팀도 없습니다. 답은 1번과 2번에 흩어져 있고, 둘을 “payments-db에 의존한다”는 관계로 이어야 나옵니다. 관계를 데이터로 저장해 두면 이 질문은 비슷한 문장을 찾는 검색 대신 연결을 따라가는 조회가 됩니다.

**이 글에서 알 수 있는 것**

- 벡터 검색만으로 관계를 묻는 질문에 답하기 어려운 이유
- 노드·관계·속성·레이블로 이루어진 속성 그래프 모델
- Cypher로 그래프를 만들고 여러 홉을 따라가는 조회
- 질문에서 출발해 무엇을 노드·관계·속성으로 둘지 정하는 모델링 절차와 문서를 나누는 깊이
- 온톨로지의 뜻과 RDF·RDFS·OWL로 개념을 정의하고 추론하는 방법, SHACL로 검증하는 방법
- Neo4j의 특징과 에디션 차이, Amazon Neptune과 ArangoDB의 특징

이 글의 자료 조사 기준일은 2026년 12월 18일입니다. Cypher 예제는 Neo4j 2026.11.0 Community Edition에서, RDF 예제는 rdflib 7.6.0·owlrl 7.6.2·pySHACL 0.40.2로, AQL 예제는 ArangoDB 3.12.15 Community Edition(Docker 공식 이미지)에서 실행했습니다. 예제의 문서·서비스·팀·사람 이름은 설명을 위해 만든 값입니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

| 용어 | 쉬운 설명 |
| --- | --- |
| 그래프 | 점(노드) 몇 개와 그 점들을 잇는 선(관계)의 모음입니다. |
| 노드(node) | 그래프의 점입니다. 서비스, 팀, 사람처럼 하나의 대상(엔티티)을 나타냅니다. |
| 관계(relationship) | 두 노드를 잇는 선입니다. 엣지(edge)라고도 부릅니다. “의존한다”, “담당한다” 같은 연결을 나타냅니다. |
| 속성(property) | 노드나 관계에 붙는 키-값 쌍입니다. `name: '결제 API'` 같은 것입니다. |
| 레이블(label) | 노드의 종류를 나타내는 이름표입니다. `Service`, `Team` 같은 것이고 노드 하나에 여러 개 붙일 수 있습니다. |
| 관계 타입 | 관계의 종류입니다. `DEPENDS_ON`, `OWNS` 같은 것이고 관계 하나에 정확히 하나가 붙습니다. |
| 속성 그래프(property graph) | 노드와 관계에 속성을 붙일 수 있는 그래프 모델입니다. Neo4j가 쓰는 모델입니다. |
| 홉(hop) | 관계 하나를 건너는 것입니다. A→B→C는 두 홉입니다. |
| Cypher | Neo4j의 선언형 그래프 쿼리 언어입니다. SQL처럼 “무엇을 찾을지”를 적습니다. |
| 지식 그래프(knowledge graph) | 사실을 엔티티와 그 관계로 표현하고, 데이터를 해석하는 기준(조직 원리, 예: 온톨로지)을 함께 둔 그래프입니다. |
| 온톨로지(ontology) | 한 분야의 개념(클래스), 개념 사이의 관계, 속성을 정의한 것입니다. 지식 그래프에 쓰는 어휘와 규칙을 정합니다. |
| 트리플(triple) | RDF에서 사실 하나를 주어·술어·목적어 세 요소로 적은 것입니다. |

[7편](/writing/vector-database-relationship-design/)에서는 벡터 DB 안에서 관계를 표현하는 방법(필드 복사, 참조, Weaviate의 교차 참조)을 봤습니다. 이 글은 관계 자체를 저장의 중심에 두는 그래프 DB를 봅니다.

## 2. 벡터 검색만으로는 왜 관계를 묻기 어려울까요

### 청크는 서로 모른 채 저장됩니다

벡터 DB는 청크마다 임베딩 벡터를 저장하고, 질문 벡터와 가까운 청크를 찾습니다. 벡터 검색은 청크끼리의 관계를 따라가지 않습니다. 도입부 예를 벡터 검색으로 처리해 아래 순서로 나왔다고 가정해 봅시다.

```text
질문: payments-db가 느려지면 어느 서비스와 팀이 영향을 받나요?

top-1   3번 청크  “payments-db 응답이 느려지면 …”   ← 서비스·팀 정보 없음
top-2   1번 청크  “결제 API는 … payments-db에 기록 … 결제팀”
top-3   2번 청크  “정산 API는 … payments-db에서 … 정산팀”
```

top-k를 3으로 잡으면 운 좋게 셋 다 들어와 LLM이 이어 붙일 수 있습니다. 하지만 payments-db에 의존하는 서비스가 30개이고 그 설명이 30개 문서에 흩어져 있다고 해 봅시다. 이때는 top-k 안에 다 들어온다는 보장이 없습니다. 의존 관계를 따라가야 답이 나오는 질문인데 검색은 비슷한 문장을 찾기 때문입니다.

### 관계를 저장하면 조회가 됩니다

같은 내용을 노드와 관계로 저장하면 이렇습니다.

```text
(결제팀)-[:OWNS]->(결제 API)-[:DEPENDS_ON]->(payments-db)
(정산팀)-[:OWNS]->(정산 API)-[:DEPENDS_ON]->(payments-db)
```

질문은 “payments-db에서 `DEPENDS_ON`을 거꾸로 한 번, `OWNS`를 거꾸로 한 번 따라가라”가 됩니다. 의존 관계가 그래프에 모두 들어 있다면 의존하는 서비스가 30개여도 빠지는 것이 없습니다. 대신 이 그래프를 누군가 미리 만들어야 합니다.

아래 표는 이 글에서 정리한 비교입니다.

| 구분 | 벡터 검색 기반 RAG | 그래프 기반 RAG |
| --- | --- | --- |
| 찾는 기준 | 질문과 청크의 임베딩 유사도 | 엔티티 사이의 관계(연결) |
| 잘 맞는 질문 | 비슷한 내용을 담은 문단을 찾는 질문 | 여러 사실을 관계로 이어야 하는 질문, 계층·의존을 따라가는 질문 |
| 미리 해야 하는 일 | 청킹과 임베딩 | 엔티티·관계를 정하고 그래프로 만드는 모델링 |
| 근거 제시 | 가져온 청크 | 따라간 노드와 관계(경로), 연결된 원문 청크 |

두 방식은 함께 쓸 수 있습니다. 벡터 검색으로 출발점이 될 노드를 찾고 그래프로 넓히는 방식은 [13편](/writing/vector-database-graph-rag/)에서 다룹니다.

## 3. 속성 그래프는 어떻게 생겼을까요

### 노드, 관계, 속성, 레이블

Neo4j는 데이터를 테이블이나 문서에 담지 않고 노드, 관계, 속성으로 저장합니다. Neo4j 문서가 정의하는 규칙은 다음과 같습니다.[^neo4j-gdb]

- 노드에는 레이블을 0개 이상 붙일 수 있고(`Person`), 키-값 쌍의 속성을 몇 개든 붙일 수 있습니다(`name`).
- 관계는 항상 시작 노드와 끝 노드가 있고 타입이 정확히 하나입니다.
- 관계는 방향이 있어야 합니다.
- 관계에도 노드처럼 속성을 붙일 수 있습니다.

도입부 예를 이 규칙대로 그리면 다음과 같습니다. 김하늘이 결제팀에 합류한 날짜는 사람의 속성도 팀의 속성도 아니고 “소속”이라는 관계의 속성이라 `MEMBER_OF` 관계에 붙였습니다.

{% include diagram.html src="ops-property-graph.svg" caption="두 Service가 같은 payments-db를 DEPENDS_ON으로 가리킨다" %}

### RDB의 조인과 무엇이 다를까요

같은 데이터를 RDB에 담으면 `service`, `team`, `service_dependency` 같은 테이블을 만들고 외래 키로 잇습니다. 연결을 따라가려면 질의할 때 조인합니다. Neo4j 문서는 그래프 DB가 조인을 쓰지 않고 관계를 데이터 요소(노드) 옆에 그대로 저장해, 연결을 따라가는 탐색을 최적화한다고 설명합니다.[^neo4j-gdb] 관계는 질의할 때 계산하지 않고 데이터로 저장해 둡니다.

Neo4j 문서는 그래프가 맞는 작업으로 깊은 계층 내려가기, 멀리 떨어진 항목 사이의 숨은 연결 찾기, 항목들의 상호 관계 찾기를 듭니다.[^neo4j-gdb]

## 4. Cypher로 만들고 찾아볼까요

### 노드와 관계 만들기

Cypher에서 노드는 괄호 `( )`, 관계는 대괄호와 화살표 `-[ ]->`로 씁니다. `CREATE`는 같은 것이 있는지 확인하지 않고 무조건 만듭니다. 같은 `CREATE`를 두 번 실행하면 중복이 생깁니다. `MERGE`는 같은 패턴이 있으면 그것을 쓰고, 없을 때만 만듭니다. 그래서 여러 번 실행해도 중복이 생기지 않습니다(멱등).[^cypher-create] 문서에서 뽑은 내용을 반복해서 넣는 RAG 색인에서는 `MERGE`가 맞습니다. 여러 트랜잭션이 동시에 넣을 때도 중복을 막으려면 노드를 `MERGE`할 속성에 유니크 제약을 함께 걸어야 합니다.[^cypher-create]

```cypher
CREATE CONSTRAINT service_name IF NOT EXISTS FOR (s:Service) REQUIRE s.name IS UNIQUE;

MERGE (pay:Service {name: '결제 API'})
MERGE (settle:Service {name: '정산 API'})
MERGE (db:Database {name: 'payments-db'})
MERGE (payTeam:Team {name: '결제팀'})
MERGE (settleTeam:Team {name: '정산팀'})
MERGE (kim:Person {name: '김하늘'})
MERGE (pay)-[:DEPENDS_ON]->(db)
MERGE (settle)-[:DEPENDS_ON]->(db)
MERGE (payTeam)-[:OWNS]->(pay)
MERGE (settleTeam)-[:OWNS]->(settle)
MERGE (kim)-[:MEMBER_OF {since: date('2024-03-01')}]->(payTeam);
```

첫 줄의 유니크 제약은 `Service` 노드의 `name`이 겹치지 않게 막습니다. 이 상태에서 `CREATE (:Service {name: '결제 API'})`를 실행하면 다음 오류로 실패합니다. 첫 줄(22N80)이 받는 오류이고 들여 쓴 둘째 줄(22N79)이 그 원인인 유니크 제약 위반입니다.

```text
22N80: data exception - index entry conflict. Index entry conflict: Node(0) already exists with label `Service` and property `name` = '결제 API'.
  22N79: data exception - property uniqueness constraint violated. Property uniqueness constraint violated: Node(0) already exists with label `Service` and property `name` = '결제 API'.
```

### 패턴으로 찾기

`MATCH`에는 찾을 모양을 그림처럼 적습니다. 도입부 질문은 화살표 방향을 거꾸로 두 번 따라가는 패턴입니다.

```cypher
MATCH (db:Database {name: 'payments-db'})<-[:DEPENDS_ON]-(s:Service)<-[:OWNS]-(t:Team)
RETURN s.name AS service, t.name AS team ORDER BY service;
```

```text
service, team
"결제 API", "결제팀"
"정산 API", "정산팀"
```

관계의 속성도 같은 방식으로 읽습니다.

```cypher
MATCH (p:Person {name: '김하늘'})-[m:MEMBER_OF]->(t:Team)
RETURN p.name AS person, t.name AS team, m.since AS since;
```

```text
person, team, since
"김하늘", "결제팀", 2024-03-01
```

### 몇 홉인지 모를 때

“김하늘은 어떤 DB와 이어져 있나요?”처럼 몇 홉을 건너야 할지 정해지지 않은 질문에는 길이를 범위로 줍니다. Cypher에서는 관계 패턴 뒤에 `{최소,최대}`를 붙여 같은 관계 패턴을 반복할 횟수를 정합니다(quantified relationship).[^cypher-varlen] 아래는 관계 타입과 방향을 가리지 않고 1~3홉 안에 닿는 경로를 찾습니다.

```cypher
MATCH path = (p:Person {name: '김하늘'})-[]-{1,3}(db:Database {name: 'payments-db'})
RETURN length(path) AS hops, [n IN nodes(path) | n.name] AS names;
```

```text
hops, names
3, ["김하늘", "결제팀", "결제 API", "payments-db"]
```

김하늘 → 결제팀 → 결제 API → payments-db의 세 홉입니다. 범위를 넓힐수록 따라가야 할 경로가 많아질 수 있으니 상한을 둡니다.

## 5. 무엇을 노드로, 무엇을 관계로 둘까요

### 질문에서 출발합니다

Neo4j의 데이터 모델링 가이드는 다음 순서를 제시합니다.[^neo4j-modeling]

1. 도메인을 이해하고 애플리케이션이 답해야 할 구체적인 질문(유스케이스)을 정합니다.
2. 엔티티를 뽑고 서로 어떻게 연결되는지 정해 첫 모델을 만듭니다.
3. 질문을 첫 모델에 대입해 봅니다.
4. Cypher로 테스트 데이터를 넣어 그래프를 만듭니다.
5. 질문을 실제로 실행하고 성능까지 확인합니다.
6. 질문이 바뀌거나 성능 문제가 있으면 모델을 고칩니다.

처음 모델을 잡을 때는 질문 속 주요 명사를 노드(레이블)로, 동사를 관계로 두는 방식이 출발점으로 쓰기 좋습니다.[^neo4j-modeling-tutorial] “어느 **팀**이 어느 **서비스**를 **담당하나요**?”라는 질문이면 팀과 서비스가 노드가 되고 “담당한다”가 `OWNS` 관계가 됩니다.

### 노드로 둘까, 속성으로 둘까

같은 정보를 속성으로도 노드로도 둘 수 있습니다. 서비스의 담당 팀을 `Service` 노드의 `team: '결제팀'` 속성으로 넣을 수도 있고, `Team` 노드를 따로 만들어 `OWNS`로 이을 수도 있습니다. 다음 기준으로 고릅니다(이 글에서 정리한 기준입니다).

| 이럴 때 | 두는 곳 | 예 |
| --- | --- | --- |
| 그 값에서 출발해 다른 것을 찾아가는 질문이 있음 | 노드 | “결제팀이 담당하는 서비스와 그 서비스가 쓰는 DB는?” |
| 여러 노드가 같은 값을 공유하고 그 값에도 정보가 붙음 | 노드 | 팀에 온콜 담당자, 슬랙 채널이 붙음 |
| 그 대상만 설명하고 다른 곳으로 이어지지 않음 | 속성 | 서비스의 포트 번호, 생성일 |
| 연결 자체를 설명함 | 관계의 속성 | 팀 합류일, 의존의 호출 빈도 |

Neo4j 튜토리얼도 “어떤 사람이 영화에서 어떤 역할을 맡았나요?”라는 질문을 `ACTED_IN` 관계의 `roles` 속성으로 푸는 예를 듭니다.[^neo4j-modeling-tutorial]

### 문서는 어디까지 나눌까요

그래프로 바꿀 문서를 얼마나 잘게 나누는지도 모델링입니다. 아래는 이 글에서 정리한 구분이고, 이 연재에서 다룬 곳을 함께 적었습니다.

| 깊이 | 단위 | 예(도입부 1번 문서) | 다룬 곳 |
| --- | --- | --- | --- |
| 1 | 원본 문서 | 문서 전체 | — |
| 2 | 청크(문단) | “결제 API는 승인 요청을 … 담당은 결제팀입니다.” | [5편](/writing/vector-database-vector-design/) |
| 3 | 명제 | “결제 API는 payments-db에 기록한다.” / “결제 API의 담당은 결제팀이다.” | [10편](/writing/vector-database-advanced-rag/) |
| 4 | 엔티티와 관계 | (결제 API)-[:DEPENDS_ON]->(payments-db), (결제팀)-[:OWNS]->(결제 API) | 이 글, [13편](/writing/vector-database-graph-rag/) |

벡터 검색 기반 RAG는 보통 2단계 청크를 검색 단위로 쓰고 명제 단위 검색은 3단계까지 내려갑니다. 그래프는 4단계의 엔티티와 관계를 저장 단위로 삼고, 원문 청크는 근거로 연결해 둡니다. 4단계로 갈수록 관계는 분명해지지만 나누는 비용(사람의 모델링 또는 LLM 호출)이 커집니다.

## 6. 온톨로지는 무엇일까요

### 개념을 위아래로 정리한 오래된 예

개념을 상위·하위로 정리하는 생각은 오래됐습니다. 신플라톤주의 철학자 포르피리오스(234?~305?)는 오랫동안 논리학 입문서로 쓰인 『이사고게(Isagoge, “입문”)』에서 실체(substance) 범주 안의 개념을 위에서 아래로 나누는 예를 들었습니다. 가장 일반적인 유(genus)인 실체에서 물체, 생명이 있는 물체, 동물, 이성적 동물을 거쳐 가장 구체적인 종(species)인 인간으로 내려갑니다. 그 아래에는 소크라테스와 플라톤 같은 개체만 있습니다. 각 단계는 “생명이 있다/없다”, “이성이 있다/없다” 같은 차이로 나뉩니다. 이 계열을 나무 모양으로 그린 것이 “포르피리오스의 나무”인데, 이름과 그림은 모두 포르피리오스 이후에 붙었습니다.[^sep-porphyry]

```text
실체
└─ 물체
   └─ 생명이 있는 물체   (생명이 없는 물체와 나뉨)
      └─ 동물
         └─ 이성적 동물   (이성이 없는 동물과 나뉨)
            └─ 인간
               └─ 소크라테스, 플라톤 (개체)
```

중간의 각 항목은 위에 대해서는 종이고 아래에 대해서는 유입니다.[^sep-porphyry] “인간은 동물이다”가 참이면 “소크라테스는 동물이다”도 참이라는 식의 추론이 이 위계에서 나옵니다. 지금의 온톨로지 언어도 이 위계를 클래스와 하위 클래스로 적습니다.

### RDF는 사실을 트리플로 적습니다

W3C의 RDF(Resource Description Framework)는 사실 하나를 `<주어> <술어> <목적어>`의 트리플로 적습니다. 트리플이 모이면 주어와 목적어가 노드, 술어가 관계(엣지)인 그래프가 됩니다.[^rdf-primer] RDF를 글로 적는 문법은 여러 가지이고 Turtle, JSON-LD, RDF/XML 등이 있습니다.[^rdf-primer]

### RDFS와 OWL은 개념과 관계의 뜻을 정합니다

RDF 위에 개념의 위계와 관계의 성질을 적는 어휘가 RDFS(RDF Schema)와 OWL(Web Ontology Language)입니다.

- `rdfs:subClassOf`: 한 클래스에 속한 모든 개체(인스턴스)가 다른 클래스에도 속한다는 뜻입니다. 이 관계는 추이적(transitive)입니다. A가 B의 하위 클래스이고 B가 C의 하위 클래스면 A는 C의 하위 클래스입니다.[^rdfs]
- `owl:inverseOf`: 두 관계가 서로 반대 방향이라는 뜻입니다. OWL 2 입문서는 `:hasParent owl:inverseOf :hasChild`를 예로 듭니다.[^owl-primer]
- `owl:TransitiveProperty`: 관계가 추이적이라는 뜻입니다. 입문서의 예는 `:hasAncestor`입니다.[^owl-primer]

OWL은 컴퓨터가 추론할 수 있는 논리 기반 언어라서, 표현된 지식이 모순이 없는지 확인하거나 적혀 있지 않은 지식을 끌어낼 수 있습니다.[^owl-primer] 도입부 예를 Turtle로 적고 추론해 보겠습니다.

```turtle
@prefix :     <https://example.com/ops#> .
@prefix rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .

# 온톨로지: 클래스 계층과 관계의 뜻
:Service   rdfs:subClassOf :Component .
:Component rdfs:subClassOf :Asset .
:owns      a owl:ObjectProperty ;
           owl:inverseOf :ownedBy .

# 데이터: 사실 트리플
:PaymentTeam  a :Team ;    :owns :PaymentAPI .
:PaymentAPI   a :Service .
:NotifyAPI    a :Service .
```

데이터에는 `PaymentAPI`가 `Service`라는 것과 `PaymentTeam`이 `PaymentAPI`를 `owns`한다는 것만 적었습니다. owlrl로 OWL 2 RL 규칙을 적용한 뒤 두 서비스를 세 줄로 뽑아 보면 이렇습니다(`Service`는 원래 적혀 있던 사실입니다).

```text
PaymentAPI types: ['Asset', 'Component', 'Service']
PaymentAPI ownedBy: ['PaymentTeam']
NotifyAPI ownedBy: []
```

`Component`는 `subClassOf`를 한 번, `Asset`은 두 번(추이성) 따라가 나왔고, `ownedBy`는 `inverseOf`에서 나왔습니다. 질문이 “Asset을 모두 보여 줘”나 “PaymentAPI의 owner는?”으로 들어와도 데이터를 고치지 않고 답할 수 있습니다.

### 빠진 사실은 오류가 아닙니다

`NotifyAPI`에는 담당 팀이 없는데 추론을 돌린 owlrl은 아무 오류도 내지 않았습니다. OWL은 개방 세계 가정(open-world assumption)을 따르기 때문입니다. 데이터베이스는 보통 없는 사실을 거짓으로 보지만(닫힌 세계 가정), OWL 문서에서는 사실이 빠져 있을 뿐 참일 수도 있다고 봅니다.[^owl-primer] OWL 2 입문서는 OWL 2가 데이터베이스 프레임워크가 아니라고 따로 적습니다.[^owl-primer]

“서비스에는 담당 팀이 반드시 있어야 한다”처럼 데이터를 검사하려면 W3C의 SHACL(Shapes Constraint Language)을 씁니다. SHACL은 RDF 그래프가 조건(shape)을 만족하는지 검증하는 언어입니다.[^shacl]

```turtle
@prefix :   <https://example.com/ops#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .

:ServiceShape a sh:NodeShape ;
    sh:targetClass :Service ;
    sh:property [
        sh:path [ sh:inversePath :owns ] ;
        sh:minCount 1 ;
        sh:message "서비스에는 담당 팀이 하나 이상 있어야 합니다." ;
    ] .
```

`sh:inversePath :owns`는 “이 서비스를 `owns`하는 쪽”을 뜻합니다. pySHACL로 검증하면 `NotifyAPI`가 걸립니다.

```text
conforms: False
	Focus Node: :NotifyAPI
	Message: 서비스에는 담당 팀이 하나 이상 있어야 합니다.
```

OWL은 뜻을 정하고 적혀 있지 않은 사실을 규칙으로 끌어내며, SHACL은 있어야 할 사실이 있는지 검사합니다.

## 7. 온톨로지와 속성 그래프는 어떻게 함께 쓸까요

### 속성 그래프에 온톨로지가 꼭 필요하지는 않습니다

3~5절의 Neo4j 그래프에는 온톨로지가 없었습니다. 레이블과 관계 타입을 정했을 뿐 `Service`가 `Component`의 하위 개념이라는 정의는 없습니다. 그래프는 이렇게 공식 온톨로지 없이도 만들 수 있습니다. 다만 분야가 복잡하거나 여러 시스템이 같은 지식을 써야 하면 온톨로지가 다음 일을 맡습니다(이 글에서 정리한 역할입니다).

- **어휘 맞추기**: 시스템마다 “서비스”, “애플리케이션”, “컴포넌트”로 다르게 부르는 것을 공유 어휘의 한 개념에 대응시킵니다. 그래야 여러 소스의 데이터를 한 그래프로 합칠 수 있습니다.
- **추론**: 6절처럼 하위 클래스, 역관계, 추이 관계에서 적혀 있지 않은 사실을 끌어냅니다.
- **검증**: SHACL 같은 제약으로 그래프가 규칙을 지키는지 검사합니다.
- **필터 탐색**: 개념의 계층을 따라 “Asset → Component → Service”처럼 범위를 좁혀 가는 패싯(facet) 탐색을 만들 수 있습니다. 패싯은 데이터를 거르는 기준이 되는 속성이나 범주입니다.

### 속성 그래프에서는 레이블과 스키마로 흉내 냅니다

속성 그래프에서는 노드 하나에 레이블을 여러 개 붙여 위계를 표현할 수 있습니다. Cypher 문서에도 `(:Person:Actor)`처럼 레이블 두 개를 붙인 예가 있습니다.[^cypher-create] 다만 Neo4j의 레이블에는 하위 클래스를 자동으로 끌어내는 추론이 없으므로, 넣을 때 레이블을 함께 붙이거나 질의에서 처리합니다.

LLM으로 문서에서 그래프를 뽑을 때도 온톨로지와 비슷한 역할을 하는 것이 있습니다. Neo4j의 `neo4j-graphrag` 패키지는 그래프를 만들 때 노드 타입, 관계 타입, 그리고 `("Person", "PARENT_OF", "Person")` 같은 (시작 노드, 관계, 끝 노드) 패턴 목록을 스키마로 넘길 수 있습니다. 스키마를 넘기면 LLM이 엔티티와 관계를 뽑을 때 그 틀을 따르도록 안내합니다. 스키마를 넘기지 않으면 기본으로 LLM이 입력 텍스트에서 스키마를 뽑습니다.[^ngr-kg-builder] 이 글에서는 이 스키마를 가벼운 온톨로지로 보고, [13편](/writing/vector-database-graph-rag/)에서 다시 다룹니다.

### 기업 데이터에 온톨로지를 쓰는 예

Palantir Foundry는 조직의 데이터셋과 모델을 객체 타입(object type), 속성(property), 링크 타입(link type), 액션 타입(action type)으로 대응시킨 것을 온톨로지라고 부릅니다.[^palantir-core] 데이터셋 하나가 객체 타입, 행 하나가 객체, 열이 속성에 대응하고, 데이터셋을 조인하듯 객체 사이에 링크를 둡니다.[^palantir-core] 노드·속성·관계라는 속성 그래프의 구성과 겹치고, 여기에 데이터를 바꾸는 동작(액션 타입)까지 온톨로지에 정의한다는 점이 다릅니다.[^palantir-overview]

## 8. Neo4j는 어떤 DB일까요

### 주요 특징

- **속성 그래프와 Cypher**: 3~4절에서 본 모델과 언어입니다. 현재 Cypher 매뉴얼은 Cypher 25를 다루고, Neo4j 2025.06부터 새 Cypher 기능은 Cypher 25에만 추가됩니다.[^cypher-intro]
- **ACID 트랜잭션**: 그래프, 인덱스, 스키마에 접근하는 작업은 트랜잭션 안에서 실행되고, 트랜잭션은 ACID(원자성, 일관성, 격리성, 지속성) 모델을 따릅니다.[^neo4j-tx]
- **드라이버**: Python, Go, Java, JavaScript, .NET 드라이버와 JDBC를 제공합니다.[^neo4j-drivers]
- **벡터 인덱스**: 노드나 관계의 속성에 벡터 인덱스를 만들 수 있습니다. 2026.01부터는 Cypher의 `SEARCH` 절로 조회하는 것을 권장합니다.[^neo4j-vector] [13편](/writing/vector-database-graph-rag/)에서 그래프 순회와 묶어 씁니다.

### 에디션

| 에디션 | 내용 |
| --- | --- |
| Community Edition | 단일 인스턴스 배포에 맞는 전 기능 에디션입니다. GPLv3 오픈 소스입니다. |
| Enterprise Edition | Community의 기능에 클러스터링, 온라인 백업, 장애 조치 같은 기능을 더합니다. |
| Infinigraph | Enterprise의 특수 에디션으로 자동 샤딩을 통한 수평 확장과 Graph Data Science 라이선스를 포함합니다. |

표는 Neo4j 운영 매뉴얼의 설명을 옮긴 것입니다.[^neo4j-editions] 비교표에서 오프라인 백업(덤프)과 ACID 트랜잭션, Cypher는 세 에디션 모두에 있고, 온라인 백업과 클러스터링은 Enterprise 이상에만 있습니다.[^neo4j-editions] 이 글의 예제는 Community Edition에서 실행했습니다.

## 9. Neo4j 말고는 어떤 그래프 DB가 있을까요

### Amazon Neptune

Amazon Neptune은 AWS가 운영하는 완전 관리형 그래프 DB 서비스입니다. 하드웨어 준비, 소프트웨어 패치, 설정, 백업 같은 관리 작업을 사용자가 맡지 않습니다.[^neptune-intro] Neo4j Community Edition은 내려받아 직접 설치하지만, Neptune Database는 AWS에서 DB 클러스터를 만들어 씁니다. 클러스터마다 쓰기를 맡는 기본 DB 인스턴스가 하나 있습니다.[^neptune-intro]

- **두 그래프 모델과 세 질의 언어**: 속성 그래프는 Gremlin이나 openCypher로, RDF 그래프는 W3C의 질의 언어 SPARQL로 다룹니다. Gremlin과 openCypher는 둘 다 속성 그래프용 질의 언어로, Gremlin은 Apache TinkerPop 프로젝트의 언어이고, openCypher는 Neo4j에서 나온 언어입니다. 속성 그래프 하나를 openCypher와 Gremlin으로 함께 조회할 수도 있습니다.[^neptune-intro] 3~4절의 속성 그래프도 6절의 RDF 그래프도 Neptune에 담을 수 있고, 어느 모델로 담았는지에 따라 쓸 질의 언어가 정해집니다.
- **클러스터 구성**: 쓰기를 맡는 기본 DB 인스턴스 하나와 읽기만 하는 Neptune 복제본 최대 15개가 같은 스토리지(클러스터 볼륨)를 씁니다. 클러스터 볼륨은 한 리전 안의 여러 가용 영역(Availability Zone)에 데이터를 자동으로 복제하므로 데이터가 잘 보존됩니다.[^neptune-intro]
- **Neptune Serverless**: 수요에 맞춰 DB 클러스터의 컴퓨팅 용량을 자동으로 늘리고 줄이는 구성입니다. 스토리지 볼륨은 이 조정의 영향을 받지 않습니다. 실제로 필요한 자원만큼 요금을 내고, 잠깐 몰렸다가 오래 한가한 작업에 특히 맞습니다.[^neptune-serverless]
- **Neptune Analytics**: 그래프의 넓은 부분을 건드리는 복잡한 분석 질의를 위한 별도 엔진입니다. 그래프 전체를 메모리에 올리고, PageRank 같은 그래프 알고리즘을 DB 안에서 돌립니다. PageRank는 노드가 어떻게 연결돼 있는지를 보고 노드마다 영향력(중요도) 점수를 매겨 순위를 정하는 알고리즘이고, 같은 엔진에서 서로 촘촘히 이어진 노드 묶음을 찾는 커뮤니티 탐지도 돌릴 수 있습니다. openCypher 질의 하나 안에서 벡터 유사도로 비슷한 항목을 찾고 그 항목의 연결을 따라갈 수 있습니다. Neptune Analytics 문서는 이 기능의 쓰임새로 GraphRAG를 듭니다.[^neptune-analytics] [9편](/writing/vector-database-rag-architecture/)에서 본 Amazon Bedrock Knowledge Bases의 GraphRAG도 Neptune Analytics 그래프를 씁니다.

Neptune을 처음 쓰는 계정은 AWS 프리 티어로 30일 동안 db.t3.medium 또는 db.t4g.medium 인스턴스 750시간, I/O 요청 1,000만 건, 스토리지 1GB, 백업 스토리지 1GB를 무료로 쓸 수 있습니다. 기간은 첫 Neptune Database 클러스터를 만든 날부터 시작하고, 기간이 끝나거나 무료 한도를 넘으면 일반 온디맨드 요금이 붙습니다.[^neptune-pricing]

### ArangoDB

ArangoDB는 그래프, 문서, 키-값, 검색, 벡터를 한 DB 코어에서 다루는 멀티모델 DB이고, 모든 데이터 모델을 질의 언어 하나로 조회합니다.[^arango-features] 이 언어가 AQL입니다. AQL은 쓰임새가 SQL과 비슷하고 주로 선언형인 언어지만, 일부 키워드가 겹칠 뿐 문법은 SQL과 다릅니다. 데이터를 읽고 바꾸는 데 쓰고, DB·컬렉션·인덱스를 만들거나 지우는 일은 하지 않습니다.[^arango-aql]

그래프의 노드와 엣지(관계)는 모두 JSON 문서입니다. 노드는 문서 컬렉션에, 엣지는 엣지 컬렉션에 담고, 엣지는 `_from`과 `_to` 속성으로 시작 노드와 끝 노드를 가리킵니다. 엣지는 항상 방향이 있지만 순회할 때 정의된 방향(`OUTBOUND`), 반대 방향(`INBOUND`), 방향을 가리지 않음(`ANY`) 가운데 고를 수 있습니다.[^arango-data-models]

3.12.5부터 Community Edition에는 예전에 Enterprise Edition에만 있던 기능이 시간 제한 없이 모두 들어 있고, 미리 빌드한 바이너리와 공식 컨테이너 이미지를 무료로 내려받을 수 있습니다. 사용 조건은 ArangoDB Community License가 정합니다.[^arango-features]

- 프로덕션에서 상업 목적으로 쓸 수 없습니다. 배포하거나 다른 제품에 넣을 수 없고, Enterprise Edition과 함께 묶어 쓸 수도 없습니다.
- 데이터셋 크기는 100GiB로 제한됩니다. 넘으면 먼저 이틀 동안 경고가 나옵니다. 그 안에 줄이지 않으면 DB가 이어서 이틀 동안 읽기 전용이 되고, 그 뒤 DB가 종료됩니다.

Arango 다운로드 페이지는 3.12.5부터 Community Edition이 비상업 용도와 100GB 이하 데이터셋에 무료라고 안내합니다.[^arango-downloads] 그래서 학습이나 개인 실험으로 그래프 DB를 처음 써 보기에는 부담이 적습니다. 회사 서비스에 넣으려면 라이선스 조건을 먼저 확인해야 합니다.

Docker로 띄워 써 볼 수 있습니다. ArangoDB는 기본으로 8529 포트를 씁니다.[^arango-docker] `<비밀번호>`를 원하는 값으로 바꿔 아래처럼 띄운 뒤 브라우저로 `http://localhost:8529`에 들어가면 웹 인터페이스가 열리고, `root` 계정과 지정한 비밀번호로 로그인합니다.[^arangodb-github]

```bash
docker run -d -p 8529:8529 -e ARANGO_ROOT_PASSWORD=<비밀번호> --name arangodb-instance arangodb:3.12.15
```

4절과 같은 서비스·팀·DB를 넣어 보겠습니다. AQL로는 컬렉션을 만들 수 없으므로 컬렉션은 셸에서 만듭니다. 문서는 AQL로도 넣을 수 있지만, 이 예제에서는 같은 셸에서 함께 넣습니다.[^arango-aql] 컨테이너 안의 JavaScript 셸 arangosh에 접속합니다.

```bash
docker exec -it arangodb-instance arangosh --server.password <비밀번호>
```

arangosh에서 문서 컬렉션 `services`·`teams`·`databases`와 엣지 컬렉션 `depends_on`·`owns`를 만들고 문서를 넣습니다. 문서마다 컬렉션 안에서 쓰는 키 `_key`를 주면, DB 전체에서 그 문서를 가리키는 ID `_id`는 `컬렉션 이름/키` 꼴이 됩니다. 엣지의 `_from`·`_to`에는 이 ID를 적습니다.[^arango-data-models]

```js
db._create('services'); db._create('teams'); db._create('databases');
db._createEdgeCollection('depends_on'); db._createEdgeCollection('owns');
db.databases.save({_key: 'payments-db', name: 'payments-db'});
db.services.save([{_key: 'pay', name: '결제 API'}, {_key: 'settle', name: '정산 API'}]);
db.teams.save([{_key: 'payTeam', name: '결제팀'}, {_key: 'settleTeam', name: '정산팀'}]);
db.depends_on.save([{_from: 'services/pay', _to: 'databases/payments-db'}, {_from: 'services/settle', _to: 'databases/payments-db'}]);
db.owns.save([{_from: 'teams/payTeam', _to: 'services/pay'}, {_from: 'teams/settleTeam', _to: 'services/settle'}]);
```

이제 같은 arangosh에서 AQL 질의를 `db._query()`로 실행합니다. ID가 `databases/payments-db`인 문서에서 출발해 엣지를 거꾸로 한 홉씩 따라갑니다. `1..1`은 순회의 최소·최대 깊이이고 `INBOUND`는 엣지의 반대 방향으로 따라가라는 뜻입니다.[^arango-traversals]

```js
db._query(`
FOR s IN 1..1 INBOUND 'databases/payments-db' depends_on
  FOR t IN 1..1 INBOUND s owns
    SORT s.name
    RETURN {service: s.name, team: t.name}
`).toArray();
```

```text
[
  {
    "service" : "결제 API",
    "team" : "결제팀"
  },
  {
    "service" : "정산 API",
    "team" : "정산팀"
  }
]
```

4절에서 Cypher 패턴 `(db:Database {name: 'payments-db'})<-[:DEPENDS_ON]-(s:Service)<-[:OWNS]-(t:Team)`으로 얻은 결과와 같습니다.

### 얼마나 주목받나요

DB-Engines의 2026년 12월 그래프 DBMS 순위에서 Neo4j는 점수 45.15로 1위이고, Microsoft Azure Cosmos DB가 20.75로 2위입니다. Cosmos DB는 문서·키-값·그래프 등을 함께 지원하는 멀티모델 DB로 이 순위에 들어 있습니다. DB-Engines에 Arango로 올라 있는 ArangoDB는 3.19로 4위이고 문서 저장소, 그래프, 키-값, 검색, 벡터 등을 함께 지원하는 멀티모델 DB로 분류됩니다. Amazon Neptune은 3.03으로 5위이고 그래프 DBMS와 RDF 저장소로 분류됩니다.[^db-engines] 이 순위는 사용량이 아니라 인기도를 잰 값입니다. 검색 엔진에 나오는 언급 수, Google Trends의 검색 빈도, Stack Overflow의 질문 수, 채용 공고 수, LinkedIn 프로필 언급 등을 합쳐 계산하고, 설치 수나 실제 사용량은 재지 않는다고 DB-Engines는 밝힙니다.[^db-engines-method]

## 정리

- 벡터 검색은 질문과 비슷한 청크를 찾을 뿐 청크 사이의 관계를 따라가지 않습니다. 여러 사실을 관계로 이어야 하는 질문은 관계를 데이터로 저장한 그래프에서 조회로 풀 수 있습니다.
- 속성 그래프는 레이블이 붙은 노드, 방향과 타입이 하나씩 있는 관계, 노드와 관계 양쪽의 속성으로 이루어집니다.
- Cypher는 찾을 모양을 패턴으로 적습니다. 색인처럼 반복해서 넣는 작업에는 중복을 만들지 않는 `MERGE`와 유니크 제약을 쓰고, 여러 홉 조회에는 `{1,3}` 같은 상한을 둡니다.
- 모델링은 답할 질문에서 출발합니다. 다른 곳으로 이어 가야 하는 값은 노드로, 그 대상만 설명하는 값은 속성으로, 연결을 설명하는 값은 관계의 속성으로 둡니다.
- 온톨로지는 개념의 위계와 관계의 뜻을 정합니다. RDFS·OWL로 적으면 하위 클래스와 역관계에서 사실을 끌어낼 수 있고, 빠진 사실을 검사하려면 SHACL 같은 제약을 따로 씁니다.
- Neo4j는 ACID 트랜잭션과 Cypher를 쓰는 속성 그래프 DB이고, Community Edition은 단일 인스턴스용 GPLv3 오픈 소스입니다.
- Amazon Neptune은 속성 그래프(Gremlin·openCypher)와 RDF(SPARQL)를 모두 지원하는 AWS의 관리형 그래프 DB이고, ArangoDB는 그래프·문서·키-값을 AQL 하나로 다루는 멀티모델 DB입니다. ArangoDB Community Edition은 상업적 프로덕션 사용과 배포가 금지되고 데이터셋이 100GiB로 제한되며, 그 조건 안에서 무료로 쓸 수 있습니다.

그래프 모델을 잡을 때 확인할 것도 남겨 둡니다.

- 그래프로 답할 질문 목록이 있고, 그 질문이 실제로 관계를 따라가야 하나요?
- 반복해서 넣을 노드에 유니크 제약을 걸고 `MERGE`로 넣나요?
- 여러 홉 조회에 상한이 있나요?
- 같은 대상을 시스템마다 다른 이름으로 부르고 있지는 않나요? 그렇다면 공유 어휘(온톨로지)가 필요한지 검토했나요?
- 그래프의 노드와 관계에서 근거가 된 원문 청크로 돌아갈 수 있나요?

## 참고 자료

[^neo4j-gdb]: [Neo4j — What is a graph database](https://neo4j.com/docs/getting-started/graph-database/). 2026-12-18 조회. 노드·관계·속성·레이블의 규칙, 조인 대신 관계를 저장하는 방식, 그래프가 맞는 질문.
[^cypher-create]: [Neo4j Cypher Manual — CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/). 2026-12-18 조회. 레이블 여러 개, 관계의 타입과 방향, `CREATE`와 `MERGE`의 차이, 유니크 제약과 중복, 동시 트랜잭션에서의 `MERGE`.
[^cypher-varlen]: [Neo4j Cypher Manual — Variable-length paths](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-patterns/). 2026-12-18 조회. quantified path pattern과 quantified relationship(`{1,3}`).
[^neo4j-modeling]: [Neo4j — Data modeling](https://neo4j.com/docs/getting-started/data-modeling/). 2026-12-18 조회. 질문에서 출발하는 모델링 6단계.
[^neo4j-modeling-tutorial]: [Neo4j — Tutorial: Create a graph data model](https://neo4j.com/docs/getting-started/data-modeling/tutorial-data-modeling/). 2026-12-18 조회. 명사는 노드, 동사는 관계, `ACTED_IN`의 `roles` 속성 예.
[^sep-porphyry]: [Stanford Encyclopedia of Philosophy — Porphyry](https://plato.stanford.edu/entries/porphyry/). 2026-11-10 개정, 2026-12-18 조회. 생몰년(234?~305?), 『이사고게』의 실체 범주 분류, 포르피리오스의 나무라는 이름과 그림이 후대의 것이라는 점.
[^rdf-primer]: [W3C — RDF 1.1 Primer](https://www.w3.org/TR/rdf11-primer/). 2014-06-24. 트리플과 그래프, Turtle·JSON-LD·RDF/XML 문법.
[^rdfs]: [W3C — RDF Schema 1.1](https://www.w3.org/TR/rdf-schema/). 2014-02-25. `rdfs:subClassOf`의 정의와 추이성.
[^owl-primer]: [W3C — OWL 2 Web Ontology Language Primer (Second Edition)](https://www.w3.org/TR/owl2-primer/). 2012-12-11. 추론 가능한 논리 기반 언어, `owl:inverseOf`·`owl:TransitiveProperty` 예, 개방 세계 가정과 데이터베이스와의 차이.
[^shacl]: [W3C — Shapes Constraint Language (SHACL)](https://www.w3.org/TR/shacl/). 2017-07-20. RDF 그래프를 shape로 검증하는 언어.
[^ngr-kg-builder]: [neo4j-graphrag — User Guide: Knowledge Graph Builder](https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html). 2026-12-18 조회. `SimpleKGPipeline`의 스키마(노드 타입, 관계 타입, 패턴).
[^palantir-core]: [Palantir Foundry — Ontology core concepts](https://www.palantir.com/docs/foundry/ontology/core-concepts/). 2026-12-18 조회. 객체 타입·속성·링크 타입·액션 타입과 데이터셋 구성의 대응.
[^palantir-overview]: [Palantir Foundry — Ontology building overview](https://www.palantir.com/docs/foundry/ontology/overview/). 2026-12-18 조회. 의미 요소(객체, 속성, 링크)와 동작 요소(액션, 함수).
[^cypher-intro]: [Neo4j Cypher Manual — Introduction](https://neo4j.com/docs/cypher-manual/current/introduction/). 2026-12-18 조회. Cypher 25와 2025.06 이후 기능 추가 정책.
[^neo4j-tx]: [Neo4j Operations Manual — Database transactions](https://neo4j.com/docs/operations-manual/current/database-internals/transaction-management/). 2026-12-18 조회. 트랜잭션과 ACID.
[^neo4j-drivers]: [Neo4j — Create applications](https://neo4j.com/docs/create-applications/). 2026-12-18 조회. 언어별 드라이버 목록.
[^neo4j-vector]: [Neo4j Cypher Manual — Vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/). 2026-12-18 조회. `CREATE VECTOR INDEX`, `SEARCH` 절(2026.01부터 권장), 프로시저 방식의 폐기 예정(2026.04).
[^neo4j-editions]: [Neo4j Operations Manual — Introduction](https://neo4j.com/docs/operations-manual/current/introduction/). 2026-12-18 조회. Community·Enterprise·Infinigraph 에디션과 기능 비교표.
[^neptune-intro]: [Amazon Neptune User Guide — What Is Amazon Neptune?](https://docs.aws.amazon.com/neptune/latest/userguide/intro.html). 2026-12-18 조회. 완전 관리형 서비스, Gremlin·openCypher·SPARQL 지원, 기본 인스턴스·복제본(최대 15개)·클러스터 볼륨.
[^neptune-serverless]: [Amazon Neptune User Guide — Amazon Neptune Serverless](https://docs.aws.amazon.com/neptune/latest/userguide/neptune-serverless.html). 2026-12-18 조회. 수요에 따른 자동 용량 조정과 쓰임새.
[^neptune-analytics]: [Neptune Analytics User Guide — What is Neptune Analytics?](https://docs.aws.amazon.com/neptune-analytics/latest/userguide/what-is-neptune-analytics.html). 2026-12-18 조회. 인메모리 분석, PageRank·커뮤니티 탐지, 그래프 순회 안의 벡터 검색, GraphRAG 쓰임새.
[^neptune-pricing]: [Amazon Neptune pricing](https://aws.amazon.com/neptune/pricing/). 2026-12-18 조회. 프리 티어 30일 체험 조건.
[^arango-features]: [ArangoDB — Features and Capabilities](https://docs.arango.ai/arangodb/stable/features/). 2026-12-18 조회. 한 DB 코어의 여러 데이터 모델과 단일 질의 언어, 3.12.5 이후 Community Edition의 기능과 ArangoDB Community License 조건(100GiB 제한).
[^arango-aql]: [ArangoDB — AQL Documentation](https://docs.arango.ai/arangodb/stable/aql/). 2026-12-18 조회. AQL의 성격(주로 선언형, 데이터 조회·변경은 하고 DB·컬렉션·인덱스 생성은 하지 않음).
[^arango-data-models]: [ArangoDB — Data models](https://docs.arango.ai/arangodb/stable/concepts/data-models/). 2026-12-18 조회. `_key`·`_id`(`<collection>/<key>`), 노드·엣지 문서, `_from`·`_to`, 엣지 컬렉션, 순회 방향.
[^arango-traversals]: [ArangoDB — Graph traversals in AQL](https://docs.arango.ai/arangodb/stable/aql/graph-queries/traversals/). 2026-12-18 조회. `IN min..max`, `OUTBOUND`·`INBOUND`·`ANY` 문법.
[^arango-downloads]: [Arango — Downloads](https://arango.ai/downloads/). 2026-12-18 조회. 3.12.5부터 Community Edition은 비상업 용도와 100GB 이하 데이터셋에 무료.
[^arangodb-github]: [GitHub — arangodb/arangodb README](https://github.com/arangodb/arangodb). 2026-12-18 조회. Docker 컨테이너를 띄운 뒤 브라우저로 8529 포트에 접속하는 안내.
[^arango-docker]: [Docker Hub — arangodb (Docker Official Image)](https://hub.docker.com/_/arangodb). 2026-12-18 조회. 3.12.15 태그, 기본 포트 8529, ARANGO_ROOT_PASSWORD로 root 비밀번호 지정, 공식 이미지에 적용되는 ArangoDB Community License.
[^db-engines]: [DB-Engines Ranking of Graph DBMS](https://db-engines.com/en/ranking/graph+dbms). 2026년 12월 순위, 2026-12-18 조회. 그래프 DBMS 44개의 순위와 점수, 각 시스템의 데이터 모델 분류.
[^db-engines-method]: [DB-Engines — Method of calculating the scores](https://db-engines.com/en/ranking_definition). 2026-12-18 조회. 인기도 지표의 구성과 설치 수·사용량을 재지 않는다는 설명.
