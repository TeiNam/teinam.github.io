---
date: 2026-12-18 13:30:00 +0900
title: "Graph RAG는 어떻게 만들까: 지식 그래프 색인, 커뮤니티 요약, 벡터와 그래프를 함께 쓰는 검색"
category: ai/ml
excerpt: "문서에서 지식 그래프를 만들어 RAG에 쓰는 과정을 정리합니다. Microsoft GraphRAG의 색인 단계와 기본값, 커뮤니티를 나누는 모듈성과 Leiden 알고리즘, 커뮤니티 리포트와 Local·Global·DRIFT 검색, 색인 비용과 갱신, Neo4j에서 벡터 검색으로 출발해 그래프를 따라가는 검색, 의료·법률·기업 데이터의 적용 사례를 공식 문서와 논문에 근거해 직접 실행한 작은 예제와 함께 다루고 연재를 마무리합니다."
last_modified_at: 2026-12-18
series: "벡터 DB"
series_index: "13 / 13"
image: /assets/img/og/vector-database-graph-rag.png
---

**시리즈** · [1. 개념과 제품·사용 지표](/writing/vector-database-overview/) · [2. 선택 기준과 기능 비교](/writing/vector-database-selection/) · [3. AWS 전용 벡터 검색](/writing/aws-vector-search/) · [4. 스키마와 컬렉션 설계](/writing/vector-database-schema-design/) · [5. 벡터 구조와 청킹 전략](/writing/vector-database-vector-design/) · [6. 메타데이터 설계](/writing/vector-database-metadata-design/) · [7. 관계 설계](/writing/vector-database-relationship-design/) · [8. 검색·응답 검증](/writing/vector-database-rag-failure-diagnosis/) · [9. RAG 구조와 발전](/writing/vector-database-rag-architecture/) · [10. Advanced RAG 기법](/writing/vector-database-advanced-rag/) · [11. Modular RAG 조립](/writing/vector-database-modular-rag/) · [12. 그래프 DB 모델링과 온톨로지](/writing/vector-database-graph-modeling/) · **13. Graph RAG 구축**

[12편](/writing/vector-database-graph-modeling/)에서는 운영 문서 세 개를 읽고 서비스·팀·DB와 그 관계를 손으로 그래프에 넣었습니다. 문서가 수천 개면 손으로는 못 합니다. 이 글은 LLM으로 문서에서 엔티티와 관계를 뽑아 그래프를 만들고, 그 그래프로 질문에 답하는 과정을 다룹니다. 이 연재의 마지막 글입니다.

12편의 운영 문서 RAG에 이런 질문이 들어온다고 해 봅시다.

1. “payments-db가 느려지면 어느 서비스와 팀이 영향을 받나요?”
2. “지난 1년 장애 보고서에서 되풀이되는 원인은 무엇인가요?”
3. “결제팀이 맡은 서비스의 장애 대응 절차를 요약해 주세요.”

1번은 특정 엔티티(payments-db)에서 관계를 따라가는 질문입니다. 2번은 문서 전체를 훑어야 하는 질문입니다. 3번은 엔티티(결제팀)에서 출발하지만 답의 재료는 원문 청크에 있습니다. 질문마다 그래프를 쓰는 방식이 다릅니다.

| 질문 | 그래프를 쓰는 방식 | 절 |
| --- | --- | --- |
| 1번 | 엔티티에서 관계를 따라감(Local Search, 그래프 순회) | 5, 7 |
| 2번 | 미리 만든 커뮤니티 요약을 모아 답함(Global Search) | 4, 5 |
| 3번 | 엔티티(결제팀)에서 관계를 따라 연결된 원문 청크를 가져옴 | 7 |

**이 글에서 알 수 있는 것**

- Microsoft GraphRAG가 문서를 지식 그래프로 바꾸는 여섯 단계와 주요 기본값
- 그래프를 커뮤니티로 나누는 기준인 모듈성을 손으로 계산하는 방법과 Leiden 알고리즘
- 커뮤니티 리포트에 들어가는 것과 Local·Global·DRIFT·Basic 검색이 각각 쓰는 데이터
- 색인 비용이 어디서 생기는지와 FastGraphRAG, 증분 색인
- Neo4j에서 벡터 검색으로 출발점을 찾고 Cypher로 그래프를 넓히는 검색
- 의료·법률·기업 데이터에서 지식 그래프를 쓰는 예
- 연재 13편의 흐름 정리

이 글의 자료 조사 기준일은 2026년 12월 18일입니다. GraphRAG의 기본값은 저장소 main 브랜치의 설정 코드(`config/defaults.py`)를 따랐고, PyPI의 최신 배포는 graphrag 3.3.0(2026년 10월)입니다. Neo4j 예제는 Neo4j 2026.11.0 Community Edition과 neo4j-graphrag 1.24.0으로, 커뮤니티 예제는 networkx와 GraphRAG가 쓰는 graspologic-native로 실행했습니다. 예제의 문서·벡터·이름은 설명을 위해 만든 값입니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

| 용어 | 쉬운 설명 |
| --- | --- |
| 엔티티(entity) | 문서에 나오는 사람, 조직, 장소, 사건 같은 대상입니다. 그래프의 노드가 됩니다. |
| 엔티티·관계 추출 | LLM에게 텍스트를 주고 그 안의 엔티티와 엔티티 사이의 관계를 목록으로 뽑게 하는 일입니다. |
| TextUnit | GraphRAG가 문서를 자른 조각입니다. 다른 글의 청크와 같습니다. 뽑은 엔티티와 관계가 어느 원문에서 왔는지 가리키는 근거로도 쓰입니다. |
| 커뮤니티(community) | 그래프 안에서 서로 촘촘하게 연결된 노드 묶음입니다. 묶음 안은 빽빽하고 묶음 사이는 성깁니다. |
| 모듈성(modularity) | 노드를 묶은 방식이 얼마나 좋은지 재는 점수입니다. 묶음 안의 간선이 무작위로 이었을 때보다 많을수록 커집니다. |
| Leiden 알고리즘 | 모듈성 같은 점수를 높이는 방향으로 그래프를 커뮤니티로 나누는 알고리즘입니다. |
| 커뮤니티 리포트 | 커뮤니티 하나에 속한 엔티티와 관계를 LLM이 요약한 보고서입니다. |
| map-reduce | 여러 조각에서 따로 부분 결과를 만들고(map) 그것을 모아 하나로 합치는(reduce) 처리 방식입니다. |
| Parquet | 표 형태 데이터를 열 단위로 저장하는 파일 형식입니다. |
| 그래프 순회 | 노드에서 관계를 따라 이웃 노드로 옮겨 가는 일입니다. |

GraphRAG의 개요와 Edge 외 논문의 평가 결과는 [9편 7절](/writing/vector-database-rag-architecture/)에서, 노드·관계·Cypher·온톨로지는 [12편](/writing/vector-database-graph-modeling/)에서 정리했습니다.

## 2. 문서는 어떻게 지식 그래프가 될까요

### 여섯 단계로 나뉩니다

Microsoft GraphRAG 문서는 기본 설정의 색인 과정을 여섯 단계로 설명합니다.[^gr-dataflow]

| 단계 | 하는 일 | 결과 |
| --- | --- | --- |
| 1. TextUnit 만들기 | 문서를 토큰 수 기준으로 자릅니다. | TextUnit |
| 2. 문서 처리 | 문서와 그 문서에서 나온 TextUnit을 잇습니다. | 문서 테이블 |
| 3. 그래프 추출 | TextUnit마다 LLM으로 엔티티와 관계를 뽑고, 같은 것끼리 합쳐 설명을 요약합니다. 주장(claim) 추출은 선택입니다. | 엔티티·관계 테이블 |
| 4. 그래프 보강 | 계층형 Leiden으로 커뮤니티를 나눕니다. | 커뮤니티 테이블 |
| 5. 커뮤니티 요약 | 커뮤니티마다 LLM으로 리포트를 씁니다. | 커뮤니티 리포트 테이블 |
| 6. 텍스트 임베딩 | 벡터 검색에 쓸 것을 임베딩해 벡터 저장소에 씁니다. | 벡터 |

결과 테이블은 기본으로 Parquet 파일로 저장되고 임베딩은 설정한 벡터 저장소에 들어갑니다.[^gr-index-overview]

{% include diagram.html src="graphrag-indexing-pipeline.svg" caption="LLM은 3·5단계에서, 임베딩 모델은 6단계에서 부른다" %}

### 1단계: 얼마나 잘게 자를까요

TextUnit의 크기는 토큰 수로 정하고 기본값은 1,200토큰입니다. 문서는 청크가 클수록 결과의 충실도가 떨어지고 근거로 돌려줄 원문도 덜 의미 있어지지만, 처리는 훨씬 빨라질 수 있다고 설명합니다.[^gr-dataflow] 설정 코드의 기본값은 토큰 기준 자르기, 크기 1,200, 겹침 100입니다.[^gr-defaults]

### 3단계: LLM이 엔티티와 관계를 뽑습니다

기본 추출 프롬프트는 엔티티마다 이름, 타입, 설명을, 관계마다 시작 엔티티, 끝 엔티티, 관계 설명, 관계 강도(숫자)를 뽑게 합니다.[^gr-extract-prompt] 기본 엔티티 타입은 `organization`, `person`, `geo`, `event`의 네 가지입니다.[^gr-defaults] 운영 문서처럼 서비스나 DB가 중요한 분야라면 `entity_types` 설정으로 타입을 바꿀 수 있습니다.[^gr-yaml]

12편의 1번 문서를 넣었을 때 LLM이 다음처럼 답했다고 가정해 봅시다. 형식은 기본 프롬프트가 요구하는 모양을 따랐고, 엔티티 타입은 `SERVICE`, `DATABASE`, `TEAM`으로, 출력 언어는 한국어로 바꾼 프롬프트라고 둡니다.

```text
입력 TextUnit: 결제 API는 승인 요청을 payments-db에 기록합니다. 담당은 결제팀입니다.

("entity"<|>결제 API<|>SERVICE<|>승인 요청을 받아 payments-db에 기록하는 서비스)
##
("entity"<|>PAYMENTS-DB<|>DATABASE<|>결제 승인 내역을 저장하는 DB)
##
("entity"<|>결제팀<|>TEAM<|>결제 API를 담당하는 팀)
##
("relationship"<|>결제 API<|>PAYMENTS-DB<|>결제 API가 승인 요청을 payments-db에 기록한다<|>8)
##
("relationship"<|>결제팀<|>결제 API<|>결제팀이 결제 API를 담당한다<|>9)
<|COMPLETE|>
```

TextUnit마다 이런 작은 그래프가 나오고, 이름과 타입이 같은 엔티티는 하나로 합쳐집니다. 합칠 때 설명은 배열로 모이고, 관계도 시작과 끝이 같으면 설명이 배열로 모입니다.[^gr-dataflow] 2번 문서에서도 `PAYMENTS-DB`가 나오면 두 TextUnit의 설명이 한 엔티티에 모입니다. 그다음 LLM이 설명 목록을 하나의 짧은 요약으로 줄입니다.[^gr-dataflow]

알아 둘 것이 세 가지 있습니다.

- **이름이 같아야 합쳐집니다.** 같은 DB를 문서마다 “payments-db”, “결제 DB”로 부르면 다른 엔티티가 됩니다. 12편 7절의 어휘 맞추기가 여기서 필요해집니다.
- **기본 프롬프트는 영어로 답하게 합니다.** 기본 추출 프롬프트에는 “Return output in English”라는 지시가 있습니다.[^gr-extract-prompt] 한국어 문서라면 `graphrag prompt-tune`으로 데이터에 맞춘 프롬프트를 만들 수 있고, `--language` 옵션으로 입력과 출력에 쓸 주 언어를 지정합니다.[^gr-cli]
- **주장 추출은 기본으로 꺼져 있습니다.** 주장은 시간 범위와 진위 판정이 붙은 사실 진술인데, 쓸모 있으려면 대개 프롬프트 조정이 필요해서입니다.[^gr-dataflow] 출력 문서는 기본 주장 프롬프트가 사기 같은 악의적 행위를 찾는 쪽에 맞춰져 있어 모든 데이터셋에 맞지는 않는다고 적습니다.[^gr-outputs]

### 6단계: 무엇을 임베딩할까요

기본으로 엔티티 설명, TextUnit 본문, 커뮤니티 리포트 본문의 세 가지를 임베딩합니다.[^gr-dataflow] Graph RAG에서도 벡터 검색을 씁니다. 5절의 Local Search는 엔티티 설명 임베딩으로 출발점을 찾습니다.

## 3. 커뮤니티는 어떻게 나눌까요

### 모듈성: 묶음 안의 간선이 기대보다 많은가

커뮤니티를 나누는 대표적인 기준이 모듈성입니다. 모듈성은 커뮤니티 안의 실제 간선 수와, 간선을 무작위로 이었을 때 기대되는 간선 수의 차이를 키우려 합니다.[^leiden] Newman과 Girvan이 제안한 모듈성을[^newman] 해상도(커뮤니티를 크게 나눌지 작게 나눌지 조절하는 값) 1로 두고 커뮤니티 단위로 쓰면 다음과 같습니다.[^nx-modularity]

```text
Q = Σ (커뮤니티마다) [ (커뮤니티 안 간선 수 / 전체 간선 수 m) − (커뮤니티 노드들의 차수 합 / 2m)² ]
```

차수(degree)는 노드에 붙은 간선 수입니다. 앞 항은 “간선 중 이 커뮤니티 안에 있는 비율”, 뒤 항은 “간선을 무작위로 이었을 때 기대되는 비율”입니다. 앞 항이 뒤 항보다 클수록 묶음이 좋습니다.

12편의 운영 그래프를 조금 바꿔 노드 6개, 간선 7개로 만들어 보겠습니다. 결제 쪽 세 노드(결제 API, 결제팀, 김하늘)가 서로 이어지고, 정산 쪽 세 노드(정산 API, 정산팀, 정산 배치)가 서로 이어지며, 결제 API와 정산 API 사이에 간선이 하나 있습니다.

```text
간선(7개)
  결제 쪽: 결제 API–결제팀, 결제 API–김하늘, 결제팀–김하늘
  정산 쪽: 정산 API–정산팀, 정산 API–정산 배치, 정산팀–정산 배치
  사이:   결제 API–정산 API

m = 7
차수: 결제 API 3, 결제팀 2, 김하늘 2, 정산 API 3, 정산팀 2, 정산 배치 2
```

세 가지 묶음을 계산하면 이렇습니다.

| 묶음 | 커뮤니티별 계산 | Q |
| --- | --- | --- |
| {결제 API, 결제팀, 김하늘} / {정산 API, 정산팀, 정산 배치} | 2 × (3/7 − (7/14)²) = 2 × (0.429 − 0.25) | 0.357 |
| {결제 API, 결제팀, 정산 API} / {김하늘, 정산팀, 정산 배치} | (2/7 − (8/14)²) + (1/7 − (6/14)²) | −0.082 |
| 6개 모두 한 커뮤니티 | 7/7 − (14/14)² | 0 |

결제와 정산으로 나눈 첫 번째 묶음이 가장 높습니다. networkx의 `modularity` 함수도 같은 값을 돌려줍니다. GraphRAG가 쓰는 `graspologic_native.hierarchical_leiden`을 GraphRAG와 같은 인자(모듈성 사용, 해상도 1.0, 무작위 선택의 시작값인 시드는 기본값)로 이 그래프에 돌리면 첫 번째 묶음이 나옵니다.[^gr-leiden-code]

### Louvain 대신 Leiden을 쓰는 이유

모듈성을 가장 크게 만드는 묶음을 찾는 문제는 NP-hard(문제가 커지면 최적 묶음을 빠르게 찾는 방법이 알려져 있지 않은 문제)입니다. 그래서 여러 휴리스틱(최적을 보장하지는 않지만 적당한 시간 안에 좋은 답을 찾는 방법) 알고리즘이 쓰입니다. 널리 쓰인 것이 Louvain 알고리즘입니다.[^leiden] Traag 외는 Louvain이 내부 연결이 아주 약한 커뮤니티를 만들 수 있고, 최악에는 안쪽이 끊어진 커뮤니티까지 만든다는 것을 보였습니다. 실험에서 커뮤니티의 최대 25%가 약하게 연결됐고 최대 16%가 끊어져 있었습니다.[^leiden]

Leiden 알고리즘은 노드 옮기기, 분할 다듬기(refinement), 그래프 합치기의 세 단계를 반복합니다. 다듬기 단계에서 커뮤니티를 더 작은 하위 커뮤니티로 나눠 볼 기회를 주기 때문에, 만들어진 커뮤니티가 안쪽에서 연결돼 있음을 보장합니다. 논문은 Leiden이 Louvain보다 빠르고 더 좋은 분할을 찾는다고 보고했습니다.[^leiden]

### 계층으로 나눕니다

GraphRAG는 계층형 Leiden을 씁니다. 커뮤니티를 다시 나누는 군집화를 커뮤니티 크기 기준에 닿을 때까지 반복해서, 그래프 전체를 넓게 보는 상위 커뮤니티부터 좁은 하위 커뮤니티까지 계층을 만듭니다.[^gr-dataflow] 더 나눌지 정하는 이 크기 기준이 `cluster_graph.max_cluster_size`이고 기본값은 10입니다. 실행마다 같은 결과를 내도록 시드도 기본값을 둡니다.[^gr-defaults][^gr-yaml] 커뮤니티 테이블에는 부모·자식 커뮤니티 ID와 계층 깊이(level)가 함께 저장됩니다.[^gr-outputs]

## 4. 커뮤니티 리포트에는 무엇이 들어갈까요

커뮤니티마다 LLM이 리포트를 씁니다. 리포트에는 요약과 커뮤니티 안의 주요 엔티티·관계·주장에 대한 참조가 들어갑니다. 최상위 커뮤니티의 리포트는 그래프 전체를 다루고 아래 계층의 리포트는 좁은 영역을 다루는 보고서가 됩니다.[^gr-dataflow]

출력 테이블에 저장되는 주요 필드는 다음과 같습니다.[^gr-outputs]

| 필드 | 내용 |
| --- | --- |
| `title`, `summary`, `full_content` | LLM이 만든 제목, 요약, 전체 보고서 |
| `rank`, `rating_explanation` | 구성 엔티티의 중요도를 바탕으로 LLM이 매긴 관련도 순위와 그 이유 |
| `findings` | 커뮤니티에서 뽑은 주요 통찰 5~10개 |
| `level`, `parent`, `children` | 계층의 깊이와 부모·자식 커뮤니티 |

3절의 예라면 “결제” 커뮤니티 리포트에는 결제 API, 결제팀, 김하늘의 관계가, “정산” 커뮤니티 리포트에는 정산 쪽 관계가 요약됩니다. 리포트는 색인할 때 미리 만들어 두므로, 질문 시점에는 리포트를 읽기만 합니다.

## 5. 질문할 때는 그래프를 어떻게 쓸까요

GraphRAG의 질의 엔진에는 Local, Global, DRIFT, Basic의 네 검색 방식이 있습니다.[^gr-query]

### Local Search: 엔티티에서 출발합니다

특정 엔티티를 묻는 질문에 씁니다. 질문(과 대화 기록)과 의미가 가까운 엔티티를 엔티티 설명 임베딩으로 찾고, 그 엔티티를 그래프의 입구로 삼습니다. 거기에 연결된 엔티티, 관계, 주장, 커뮤니티 리포트, 그리고 그 엔티티가 나온 원문 TextUnit을 후보로 모읍니다. 후보에 순위를 매기고 걸러 정해진 크기의 컨텍스트 창에 맞춘 뒤 답을 만듭니다.[^gr-local] 도입부 1번 질문이 여기에 해당합니다.

### Global Search: 커뮤니티 리포트를 모읍니다

데이터셋 전체를 묻는 질문에 씁니다. 지정한 계층의 커뮤니티 리포트를 컨텍스트로 삼아 map-reduce로 답합니다.[^gr-global]

1. **map**: 리포트를 정해진 크기의 조각으로 나누고, 조각마다 질문에 대한 중간 답을 만듭니다. 중간 답은 요점 목록이고 요점마다 중요도 점수가 붙습니다.[^gr-global] 기본 프롬프트에서 이 점수는 0~100 사이의 정수이고, “모르겠다”에 해당하는 요점은 0점입니다.[^gr-map-prompt]
2. **reduce**: 중간 답에서 중요한 요점만 골라 모으고, 그것으로 최종 답을 만듭니다.[^gr-global]

어느 계층의 리포트를 쓰는지가 답의 질을 크게 좌우할 수 있습니다. 아래 계층의 리포트는 자세해서 더 꼼꼼한 답을 내는 경향이 있지만 리포트 수가 많아 시간과 LLM 자원이 더 들 수 있습니다.[^gr-global] 도입부 2번 질문이 여기에 해당합니다.

### DRIFT Search와 Basic Search

DRIFT Search는 Local Search에 커뮤니티 정보를 더합니다. 먼저 질문과 의미가 가장 가까운 커뮤니티 리포트 상위 K개로 넓은 첫 답과 후속 질문을 만들고, 후속 질문은 Local Search로 다듬어 중간 답과 새 후속 질문을 만듭니다. 결과는 질문과 답의 계층으로 모입니다.[^gr-drift] Basic Search는 비교용으로 넣은 기본 벡터 RAG이고, 요약 컨텍스트에 넣을 TextUnit 수 k를 정합니다.[^gr-query] 설정 코드의 기본 k는 10입니다.[^gr-defaults]

| 방식 | 출발점 | 주로 쓰는 데이터 | 맞는 질문 |
| --- | --- | --- | --- |
| Local | 질문과 가까운 엔티티 | 이웃 엔티티·관계, 원문 TextUnit, 리포트 | 특정 엔티티에 대한 질문 |
| Global | 지정한 계층의 모든 리포트 | 커뮤니티 리포트 | 데이터셋 전체의 주제·경향 |
| DRIFT | 질문과 가까운 리포트 상위 K개 | 리포트 + Local Search | Local Search보다 넓은 사실이 필요한 질문 |
| Basic | 질문과 가까운 TextUnit | TextUnit | 기본 RAG로 충분한 질문 |

어느 방식을 쓸지는 질문마다 다르므로 [11편](/writing/vector-database-modular-rag/)의 라우팅으로 고를 수 있습니다.

## 6. 색인 비용은 얼마나 들까요

### 그래프 추출이 비용의 대부분입니다

GraphRAG 시작 문서는 GraphRAG가 LLM 자원을 많이 쓸 수 있다고 경고하고, 튜토리얼 데이터셋과 빠르고 저렴한 모델로 먼저 실험해 보라고 권합니다.[^gr-start] Microsoft는 그래프 추출이 색인 비용의 약 75%를 차지한다고 추정합니다.[^gr-methods] 표준 방식은 TextUnit마다 LLM으로 엔티티와 관계를 뽑고, 합친 엔티티와 관계마다 LLM으로 설명을 요약합니다.[^gr-methods] Edge 외 논문의 설정에서 팟캐스트 데이터셋(약 100만 토큰) 색인에 281분이 걸렸다는 것은 [9편](/writing/vector-database-rag-architecture/)에서 봤습니다.[^edge]

### FastGraphRAG는 추출을 NLP로 바꿉니다

비용을 줄이는 색인 방식으로 FastGraphRAG가 있습니다(`graphrag index --method fast`). 엔티티는 자연어 처리(NLP) 라이브러리로 뽑은 명사구이고, 관계는 두 엔티티가 같은 TextUnit에 함께 나오는지(동시 출현)로 정합니다. 엔티티와 관계에 설명이 없고 주장 추출도 하지 않습니다. 커뮤니티 리포트만 LLM이 씁니다.[^gr-methods]

대가도 있습니다. 문서는 FastGraphRAG의 그래프가 잡음이 꽤 많고 GraphRAG 밖에서 쓰기에는 덜 적합하다고 적습니다. 엔티티와 그래프 탐색이 중요하면 표준 방식을, 주로 Global Search로 요약 질문에 답하려면 FastGraphRAG를 권합니다.[^gr-methods] 기본 명사구 추출은 NLTK와 정규식이라 주로 영어에 맞고, 동시 출현 그래프를 위해 청크를 훨씬 작게(50~100토큰) 잡는 것이 일반적이라고 합니다.[^gr-methods]

### 문서가 늘면 증분 색인을 씁니다

`graphrag index`의 `--method`에는 `standard`, `fast`와 함께 `standard-update`, `fast-update`가 있습니다.[^gr-cli] 설정의 `update_output_storage`는 증분 색인을 할 때 원래 결과를 보존하려고 두는 두 번째 저장 위치입니다.[^gr-yaml] 커뮤니티와 리포트 테이블에는 증분 병합에 쓰는 수집 날짜(`period`)와 크기(`size`) 필드가 있습니다.[^gr-outputs] `graphrag index`는 LLM 캐시를 쓰는 것(`--cache`)이 기본값입니다.[^gr-cli]

## 7. 벡터 검색과 그래프 순회는 어떻게 함께 쓸까요

### 벡터로 입구를 찾고 관계로 넓힙니다

GraphRAG처럼 커뮤니티 리포트까지 만들지 않아도 그래프를 RAG에 쓸 수 있습니다. 원문 청크를 노드로 저장해 엔티티와 잇고, 청크에 벡터 인덱스를 만든 뒤, 벡터 검색으로 찾은 청크에서 관계를 따라갑니다. [9편](/writing/vector-database-rag-architecture/)에서 본 Amazon Bedrock Knowledge Bases의 GraphRAG도 벡터 검색 뒤 그래프를 순회해 청크를 더 가져옵니다.

{% include diagram.html src="vector-graph-retrieval.svg" caption="MENTIONS로 청크에서 엔티티로 건너가 그래프 순회가 시작된다" %}

[12편 4절](/writing/vector-database-graph-modeling/)의 `MERGE` 문을 먼저 실행한 DB에서 시작합니다. 그 그래프에 청크 노드 세 개를 더했습니다. 벡터는 설명을 위해 손으로 정한 3차원 값입니다.

```cypher
MATCH (pay:Service {name: '결제 API'}), (settle:Service {name: '정산 API'}), (db:Database {name: 'payments-db'})
CREATE (c1:Chunk {text: 'payments-db 응답이 느려지면 커넥션 풀 사용률부터 확인합니다.', embedding: [0.9, 0.1, 0.0]})-[:MENTIONS]->(db)
CREATE (c2:Chunk {text: '결제 API는 승인 요청을 payments-db에 기록합니다.', embedding: [0.6, 0.7, 0.1]})-[:MENTIONS]->(pay)
CREATE (c2)-[:MENTIONS]->(db)
CREATE (c3:Chunk {text: '정산 API는 매일 새벽 정산 배치를 실행합니다.', embedding: [0.1, 0.2, 0.95]})-[:MENTIONS]->(settle);

CREATE VECTOR INDEX chunkEmbedding IF NOT EXISTS
FOR (c:Chunk) ON c.embedding
OPTIONS { indexConfig: {
  `vector.dimensions`: 3,
  `vector.similarity_function`: 'cosine'
}};

CALL db.awaitIndexes(60);
```

인덱스는 만든 직후 `POPULATING` 상태라 쓸 수 없고 `ONLINE`이 되어야 쓸 수 있습니다. 상태는 `SHOW VECTOR INDEXES`로 볼 수 있습니다.[^neo4j-vector] `db.awaitIndexes`는 모든 인덱스가 온라인이 될 때까지 기다리는 프로시저이고 인자는 기다릴 최대 초입니다.[^neo4j-procedures]

Neo4j 2026.01부터는 벡터 인덱스를 Cypher의 `SEARCH` 절로 조회하는 것을 권장하고, 이전의 `db.index.vector.queryNodes` 프로시저는 2026.04부터 폐기 예정(deprecated)입니다.[^neo4j-vector] 질문 벡터를 `[0.85, 0.15, 0.05]`로 두고 청크 세 개를 모두 받아 보면 이렇습니다.

```cypher
MATCH (c:Chunk)
SEARCH c IN (
  VECTOR INDEX chunkEmbedding
  FOR [0.85, 0.15, 0.05]
  LIMIT 3
) SCORE AS score
RETURN c.text AS chunk, round(score, 3) AS score;
```

```text
chunk, score
"payments-db 응답이 느려지면 커넥션 풀 사용률부터 확인합니다.", 0.998
"결제 API는 승인 요청을 payments-db에 기록합니다.", 0.887
"정산 API는 매일 새벽 정산 배치를 실행합니다.", 0.596
```

점수는 코사인 유사도 그대로가 아니니 주의해야 합니다. Neo4j의 코사인 점수는 (1 + 코사인 유사도) / 2라서 0~1 범위에 들어옵니다.[^neo4j-vector] 세 번째 청크를 직접 계산해 보면 코사인 유사도는 0.1625 / (0.8646 × 0.9760) = 0.193이고, (1 + 0.193) / 2 = 0.596으로 출력과 같습니다. Neo4j 문서는 벡터 점수를 전문 검색 점수 같은 다른 점수와 섞을 때 원래 값을 직접 비교하지 말고 소스마다 따로 순위를 매기라고 권합니다.[^neo4j-vector]

이제 1위 청크에서 관계를 따라갑니다. 청크에는 서비스도 팀도 없지만 청크가 가리키는 DB에서 의존과 담당을 거꾸로 따라가면 도입부 1번 질문의 답이 나옵니다.

```cypher
MATCH (c:Chunk)
SEARCH c IN (
  VECTOR INDEX chunkEmbedding
  FOR [0.85, 0.15, 0.05]
  LIMIT 1
) SCORE AS score
MATCH (c)-[:MENTIONS]->(:Database)<-[:DEPENDS_ON]-(s:Service)<-[:OWNS]-(t:Team)
RETURN c.text AS chunk, s.name AS service, t.name AS team ORDER BY service;
```

```text
chunk, service, team
"payments-db 응답이 느려지면 커넥션 풀 사용률부터 확인합니다.", "결제 API", "결제팀"
"payments-db 응답이 느려지면 커넥션 풀 사용률부터 확인합니다.", "정산 API", "정산팀"
```

[12편 2절](/writing/vector-database-graph-modeling/)에서 벡터 검색만으로는 top-k 안에 들어온 청크만 쓸 수 있었습니다. 여기서는 벡터 검색이 top-1만 가져와도 관계를 따라 두 서비스와 두 팀을 모두 찾았습니다.

도입부 3번 질문처럼 엔티티가 질문에 드러나 있으면 벡터 검색 없이 그 엔티티에서 출발할 수도 있습니다. 결제팀이 담당하는 서비스를 언급한 청크를 모아 LLM에 요약을 맡기는 식입니다.

```cypher
MATCH (t:Team {name: '결제팀'})-[:OWNS]->(s:Service)<-[:MENTIONS]-(c:Chunk)
RETURN s.name AS service, c.text AS chunk;
```

```text
service, chunk
"결제 API", "결제 API는 승인 요청을 payments-db에 기록합니다."
```

### neo4j-graphrag의 VectorCypherRetriever

앞에서는 벡터 검색으로 찾은 청크에서 관계를 따라갔습니다. 이 질의는 Neo4j의 Python 패키지 `neo4j-graphrag`의 `VectorCypherRetriever`로도 짤 수 있습니다. 질문을 임베딩해 벡터 인덱스에서 노드를 찾고, 그 노드에서 출발하는 Cypher 질의(`retrieval_query`)를 실행합니다. 질의 안에서는 찾은 노드를 `node`, 유사도 점수를 `score`라는 변수로 씁니다.[^ngr-rag] 아래는 임베딩 API 없이 확인하려고 항상 같은 벡터를 돌려주는 임베더를 만들어 실행한 예입니다.

```python
from neo4j import GraphDatabase
from neo4j_graphrag.embeddings.base import Embedder
from neo4j_graphrag.retrievers import VectorCypherRetriever


class FixedEmbedder(Embedder):
    """설명용: 어떤 질문이 와도 미리 정한 3차원 벡터를 돌려준다."""

    def embed_query(self, text: str) -> list[float]:
        return [0.85, 0.15, 0.05]


RETRIEVAL_QUERY = """
MATCH (node)-[:MENTIONS]->(:Database)<-[:DEPENDS_ON]-(s:Service)<-[:OWNS]-(t:Team)
RETURN node.text AS chunk, collect(s.name + ' / ' + t.name) AS impacted, score
"""

driver = GraphDatabase.driver("neo4j://localhost:7687", auth=("neo4j", "<비밀번호>"))
retriever = VectorCypherRetriever(
    driver,
    index_name="chunkEmbedding",
    retrieval_query=RETRIEVAL_QUERY,
    embedder=FixedEmbedder(),
)
result = retriever.search(query_text="payments-db가 느려지면 어디가 영향을 받나요?", top_k=1)
for item in result.items:
    print(item.content)
driver.close()
```

```text
<Record chunk='payments-db 응답이 느려지면 커넥션 풀 사용률부터 확인합니다.' impacted=['결제 API / 결제팀', '정산 API / 정산팀'] score=0.998140811920166>
```

실제 서비스에서는 `FixedEmbedder` 대신 패키지가 제공하는 임베딩 클래스(예: `OpenAIEmbeddings`)를 넣고, 검색 결과를 LLM에 넘기는 `GraphRAG` 클래스와 함께 씁니다.[^ngr-rag] 문서는 `retrieval_query`가 노드 자체보다 노드의 속성을 돌려주도록 권합니다.[^ngr-rag]

### 그래프는 누가 만들까요

청크와 엔티티를 잇는 그래프도 LLM으로 만들 수 있습니다. 같은 패키지의 `SimpleKGPipeline`은 문서를 읽어 청크로 자르고, 청크를 임베딩하고, LLM으로 엔티티와 관계를 뽑아 Neo4j에 씁니다. `SimpleKGPipeline`을 포함한 지식 그래프 빌더는 아직 실험 단계(experimental) 기능이라 API가 바뀔 수 있다고 문서에 적혀 있습니다.[^ngr-kg] 기본으로는 실행마다 엔티티 해소(entity resolution) 단계가 돌아가 레이블과 `name` 속성이 같은 노드를 하나로 합칩니다.[^ngr-kg]

[12편 7절](/writing/vector-database-graph-modeling/)에서 본 것처럼 노드 타입·관계 타입·패턴을 스키마로 줄 수 있습니다. 주지 않으면 기본값으로 LLM이 입력 텍스트에서 스키마를 한 번 뽑아 모든 청크에 같은 틀을 씁니다.[^ngr-kg]

### 무엇을 고를까요

아래 표는 2~7절을 바탕으로 이 글에서 정리한 비교입니다.

| 방식 | 미리 만드는 것 | 잘 맞는 질문 | 드는 비용 |
| --- | --- | --- | --- |
| 벡터 RAG | 청크 임베딩 | 비슷한 내용의 문단을 찾는 질문 | 임베딩 |
| 벡터 + 그래프 순회 | 청크 임베딩, 엔티티·관계 그래프 | 찾은 내용에서 관계로 이어지는 사실이 필요한 질문 | 그래프 추출(LLM 또는 규칙) |
| GraphRAG(Global) | 그래프, 계층 커뮤니티, 커뮤니티 리포트 | 데이터셋 전체의 주제·경향을 묻는 질문 | 그래프 추출, 리포트 생성, 질문마다 map-reduce |

한 시스템에 셋을 함께 두고 질문마다 고르는 구성도 가능합니다. GraphRAG에서도 Basic Search는 벡터 RAG를, Local Search는 엔티티에서 출발해 관계를 따라가는 검색을 맡습니다.

## 8. 어떤 분야에서 지식 그래프를 쓸까요

### 의료: 생물학 지식 그래프와 LLM

Insilico Medicine의 PandaOmics는 오믹스(유전자·단백질 같은 생체 분자를 대량으로 측정하는 분야) 데이터와 생의학 텍스트에 AI를 적용해 치료 표적과 바이오마커(질병 상태나 치료 반응 같은 몸의 상태를 객관적으로 보여 주는 측정 지표)를 찾는 클라우드 플랫폼입니다.[^pandaomics] 2024년 논문에 따르면 PandaOmics는 개체명 인식(글에서 유전자·질병 같은 이름을 찾아내는 일)과 관계 추출로 생물학 지식 그래프를 만들고, 여기에 유전자, 질병, 생물학적 과정, 화합물 정보를 담습니다. 논문은 이 그래프로 유전자-질병 연관 같은 오믹스 데이터를 문헌의 근거와 잇는다고 설명합니다. LLM 기반의 ChatPandaGPT는 메타 분석과 지식 그래프가 주는 맥락 안에서 사용자의 질문에 답합니다.[^pandaomics] 이 논문의 저자는 모두 Insilico Medicine 소속이고, 논문의 이해충돌 공시에도 그렇게 적혀 있습니다.[^pandaomics]

### 법률: 법령끼리의 인용 관계

KAIST 연구팀은 2023년 6월, 국내 법령 데이터를 전부 모아 법률 사이의 연결 관계를 네트워크로 분석하겠다고 밝혔습니다. 이를 바탕으로 법률정보를 검색할 수 있는 그래프 형태의 데이터베이스를 2023년 6월 1일부터 3년에 걸쳐 구축할 계획이라고도 밝혔습니다.[^kaist-law] 발표 자료는 법령이 서로 다섯 단계 이내로 연결된 좁은 세상(small-world) 네트워크 특성을 보인다고 소개했습니다.[^kaist-law] 공동연구팀의 박주용 교수는 법령끼리 서로를 인용하는 상호연결성에 주목해 법체계를 분석하는 과학적 방법론이 필요하다고 밝혔습니다.[^kaist-law]

### 기업 데이터: 온톨로지 위의 AI

[12편 7절](/writing/vector-database-graph-modeling/)에서 본 Palantir Foundry의 온톨로지는 조직의 데이터셋과 모델을 객체 타입·속성·링크 타입·액션 타입에 대응시킨 것입니다.[^palantir-core] Palantir의 AIP는 AIP Logic, AIP Chatbot Studio 같은 도구로 이 온톨로지 위에서 AI 워크플로와 에이전트를 만들게 합니다.[^palantir-aip] 데이터의 관계와 의미를 먼저 정의해 두고 그것을 LLM 애플리케이션의 바탕으로 씁니다.

## 9. 언제 Graph RAG를 쓰면 될까요

그래프를 만드는 데는 비용이 듭니다. 다음 질문에 “예”가 많을수록 그래프를 검토할 만합니다(이 글에서 정리한 기준입니다).

- 질문에 답하려면 여러 문서에 흩어진 사실을 관계로 이어야 하나요?
- “전체에서 되풀이되는 주제”처럼 데이터셋 전체를 묻는 질문이 자주 들어오나요?
- 서비스·팀·조직·법령처럼 이름이 분명한 엔티티와 관계가 데이터의 중심인가요?
- 답의 근거로 “어떤 관계를 따라 이 답이 나왔는지”를 보여 줘야 하나요?

반대로 질문 대부분이 “이 내용이 적힌 문단을 찾아 달라”는 종류라면 [10편](/writing/vector-database-advanced-rag/)의 검색 개선과 [8편](/writing/vector-database-rag-failure-diagnosis/)의 평가부터 하는 편이 낫습니다. 그래프를 도입할 때도 같은 평가 질문 세트로 도입 전후의 검색 지표와 응답 평가, 색인 비용을 함께 잽니다.

## 10. 연재를 돌아보면

13편 동안 벡터 DB를 고르고 설계하는 데서 시작해 그 위에 RAG를 만들고 발전시키는 데까지 다뤘습니다.

| 편 | 다룬 것 |
| --- | --- |
| [1편](/writing/vector-database-overview/) | 벡터 DB의 개념, 주요 제품, 사용 지표 |
| [2편](/writing/vector-database-selection/) | 선택 기준과 제품별 기능 비교 |
| [3편](/writing/aws-vector-search/) | AWS의 벡터 검색 서비스 |
| [4편](/writing/vector-database-schema-design/) | 스키마와 컬렉션 설계 |
| [5편](/writing/vector-database-vector-design/) | 벡터 구조와 청킹 전략 |
| [6편](/writing/vector-database-metadata-design/) | 메타데이터 설계 |
| [7편](/writing/vector-database-relationship-design/) | 벡터 DB 안에서 관계를 표현하는 방법 |
| [8편](/writing/vector-database-rag-failure-diagnosis/) | 검색과 응답을 검증하는 방법 |
| [9편](/writing/vector-database-rag-architecture/) | 기본 RAG에서 Advanced·Modular RAG, GraphRAG까지의 구조 |
| [10편](/writing/vector-database-advanced-rag/) | Advanced RAG의 검색 전후 기법 |
| [11편](/writing/vector-database-modular-rag/) | Modular RAG의 라우팅·스케줄링·융합 |
| [12편](/writing/vector-database-graph-modeling/) | 그래프 DB 모델링, Cypher, 온톨로지, Neo4j·Neptune·ArangoDB |
| 13편 | 지식 그래프 색인, 커뮤니티 요약, 벡터와 그래프를 함께 쓰는 검색 |

## 정리

- Microsoft GraphRAG는 문서를 TextUnit으로 자르고, LLM으로 엔티티와 관계를 뽑아 합치고, 계층형 Leiden으로 커뮤니티를 나누고, 커뮤니티 리포트를 쓰고, 엔티티 설명·TextUnit·리포트를 임베딩합니다. 기본값은 TextUnit 1,200토큰(겹침 100), 엔티티 타입 네 가지, 커뮤니티를 더 나눌지 정하는 크기 기준 10, 주장 추출 꺼짐입니다.
- 모듈성은 커뮤니티 안의 간선이 무작위로 이었을 때보다 얼마나 많은지를 잽니다. Leiden은 Louvain과 달리 커뮤니티 안이 연결돼 있음을 보장합니다.
- Local Search는 엔티티에서 출발해 이웃과 원문을 모으고, Global Search는 커뮤니티 리포트로 map-reduce를 하며, DRIFT는 리포트로 시작해 Local Search로 다듬습니다.
- 색인 비용의 대부분은 그래프 추출입니다. FastGraphRAG는 추출을 NLP로 바꿔 비용을 줄이는 대신 그래프의 잡음이 늘고, 증분 색인은 `standard-update`·`fast-update`로 합니다.
- Neo4j에서는 벡터 인덱스를 `SEARCH` 절로 조회해 출발점을 찾고 Cypher로 관계를 따라갈 수 있습니다. 코사인 점수는 (1 + 코사인 유사도) / 2입니다.

Graph RAG를 만들 때 확인할 것도 남겨 둡니다.

- 엔티티 타입을 데이터에 맞게 정했나요? 기본값(조직, 사람, 지리, 사건)이 운영 문서에 맞지 않을 수 있습니다.
- 같은 엔티티가 문서마다 다른 이름으로 나오지는 않나요? 합치는 규칙이나 공유 어휘가 있나요?
- 한국어 문서라면 추출 프롬프트의 출력 언어를 확인했나요?
- 색인 비용을 작은 데이터셋으로 먼저 재 봤나요? 문서가 늘 때 증분 색인을 쓰나요?
- 질문 종류마다 어떤 검색 방식으로 보낼지 정했고, 그 경로를 평가 질문으로 따로 재나요?

## 참고 자료

[^gr-dataflow]: [Microsoft GraphRAG — Indexing Dataflow](https://microsoft.github.io/graphrag/index/default_dataflow/). 2026-12-18 조회. 지식 모델(Document, TextUnit, Entity, Relationship, Covariate, Community, Community Report), 여섯 단계, TextUnit 기본 1,200토큰, 엔티티·관계 병합과 요약, 주장 추출이 기본으로 꺼진 이유, 계층형 Leiden, 커뮤니티 리포트, 기본 임베딩 대상.
[^gr-index-overview]: [Microsoft GraphRAG — Indexing Overview](https://microsoft.github.io/graphrag/index/overview/). 2026-12-18 조회. 표준 파이프라인이 하는 일, Parquet 출력과 벡터 저장소.
[^gr-defaults]: [microsoft/graphrag — config/defaults.py](https://github.com/microsoft/graphrag/blob/main/packages/graphrag/graphrag/config/defaults.py). main 브랜치, 2026-12-18 조회(PyPI 최신 graphrag 3.3.0, 2026-10-08 배포). 청킹(토큰, 1,200, 겹침 100), 기본 엔티티 타입, `max_cluster_size` 10과 시드, Basic Search k 10.
[^gr-extract-prompt]: [microsoft/graphrag — prompts/index/extract_graph.py](https://github.com/microsoft/graphrag/blob/main/packages/graphrag/graphrag/prompts/index/extract_graph.py). main 브랜치, 2026-12-18 조회. 엔티티·관계 추출 형식, 관계 강도, 영어 출력 지시.
[^gr-yaml]: [Microsoft GraphRAG — Detailed Configuration](https://microsoft.github.io/graphrag/config/yaml/). 2026-12-18 조회. `chunking`, `extract_graph.entity_types`, `cluster_graph`(`max_cluster_size`, `seed`), `update_output_storage`.
[^gr-cli]: [Microsoft GraphRAG — CLI Reference](https://microsoft.github.io/graphrag/cli/). 2026-12-18 조회. `index --method`(standard, fast, standard-update, fast-update), `--cache` 기본값, `prompt-tune --language`.
[^gr-outputs]: [Microsoft GraphRAG — Outputs](https://microsoft.github.io/graphrag/index/outputs/). 2026-12-18 조회. communities·community_reports·covariates 테이블의 필드, 주장 프롬프트의 성격.
[^leiden]: [Traag, Waltman, van Eck — From Louvain to Leiden: guaranteeing well-connected communities](https://www.nature.com/articles/s41598-019-41695-z). Scientific Reports 9, 5233, 2019. 모듈성의 정의, 모듈성 최적화가 NP-hard라 휴리스틱을 쓴다는 점, Louvain의 약하게 연결된·끊어진 커뮤니티(최대 25%·16%), Leiden의 세 단계와 연결성 보장, 속도와 분할 품질.
[^newman]: [Newman, Girvan — Finding and evaluating community structure in networks](https://arxiv.org/abs/cond-mat/0308217). Physical Review E 69, 026113, 2004. 모듈성을 제안한 논문.
[^nx-modularity]: [NetworkX — modularity](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.community.quality.modularity.html). 2026-12-18 조회. 커뮤니티 단위의 모듈성 식(L_c, k_c, 해상도 γ).
[^gr-leiden-code]: [microsoft/graphrag — graphs/hierarchical_leiden.py](https://github.com/microsoft/graphrag/blob/main/packages/graphrag/graphrag/graphs/hierarchical_leiden.py). main 브랜치, 2026-12-18 조회. `graspologic_native.hierarchical_leiden` 호출 인자(모듈성 사용, 해상도 1.0).
[^gr-query]: [Microsoft GraphRAG — Query Engine Overview](https://microsoft.github.io/graphrag/query/overview/). 2026-12-18 조회. Local·Global·DRIFT·Basic Search와 질문 생성.
[^gr-local]: [Microsoft GraphRAG — Local Search](https://microsoft.github.io/graphrag/query/local_search/). 2026-12-18 조회. 엔티티 설명 임베딩으로 찾는 입구, 후보 데이터, 순위 매기기와 컨텍스트 창.
[^gr-global]: [Microsoft GraphRAG — Global Search](https://microsoft.github.io/graphrag/query/global_search/). 2026-12-18 조회. map-reduce, 중요도가 붙은 요점, 계층 선택과 비용.
[^gr-map-prompt]: [microsoft/graphrag — prompts/query/global_search_map_system_prompt.py](https://github.com/microsoft/graphrag/blob/main/packages/graphrag/graphrag/prompts/query/global_search_map_system_prompt.py). main 브랜치, 2026-12-18 조회. 0~100 중요도 점수.
[^gr-drift]: [Microsoft GraphRAG — DRIFT Search](https://microsoft.github.io/graphrag/query/drift_search/). 2026-12-18 조회. 리포트 상위 K개로 시작하는 첫 단계, Local Search로 하는 후속 질문, 질문·답 계층.
[^gr-start]: [Microsoft GraphRAG — Getting Started](https://microsoft.github.io/graphrag/get_started/). 2026-12-18 조회. LLM 자원 사용 경고, `graphrag init`·`index`·`query`.
[^gr-methods]: [Microsoft GraphRAG — Indexing Methods](https://microsoft.github.io/graphrag/index/methods/). 2026-12-18 조회. Standard와 FastGraphRAG, 그래프 추출이 색인 비용의 약 75%라는 추정, 선택 기준, NLTK 기본값과 작은 청크.
[^edge]: [Edge 외 — From Local to Global: A GraphRAG Approach to Query-Focused Summarization](https://arxiv.org/abs/2404.16130). arXiv 2404.16130v2, 2025-02-19. 팟캐스트 데이터셋 색인 시간(281분).
[^neo4j-vector]: [Neo4j Cypher Manual — Vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/semantic-indexes/vector-indexes/). 2026-12-18 조회. `CREATE VECTOR INDEX`, `SEARCH` 절(2026.01부터 권장), 프로시저 폐기 예정(2026.04), 0~1 범위 점수와 코사인 점수 식, 다른 점수와 섞을 때의 주의.
[^neo4j-procedures]: [Neo4j Operations Manual — Built-in procedures](https://neo4j.com/docs/operations-manual/current/procedures/). 2026-12-18 조회. `db.awaitIndexes([timeOutSeconds])`.
[^ngr-rag]: [neo4j-graphrag — User Guide: RAG](https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_rag.html). 2026-12-18 조회(PyPI 최신 1.24.0). `VectorCypherRetriever`와 `retrieval_query`의 `node`·`score` 변수, `GraphRAG` 클래스, 속성을 돌려주라는 권고.
[^ngr-kg]: [neo4j-graphrag — User Guide: Knowledge Graph Builder](https://neo4j.com/docs/neo4j-graphrag-python/current/user_guide_kg_builder.html). 2026-12-18 조회. 파이프라인 구성 요소(엔티티 해소 포함), `SimpleKGPipeline`과 스키마 옵션.
[^pandaomics]: [Kamya 외 — PandaOmics: An AI-Driven Platform for Therapeutic Target and Biomarker Discovery](https://pmc.ncbi.nlm.nih.gov/articles/PMC11134400/). Journal of Chemical Information and Modeling 64(10), 2024. 플랫폼 개요, 생물학 지식 그래프와 ChatPandaGPT, 저자 소속과 이해충돌 공시.
[^kaist-law]: [KAIST — 한국 법체계 발전 메커니즘 규명에 나선다](https://www.kaist.ac.kr/news/html/news/?mode=V&mng_no=29530). 2023-06-16. 법령 복합계 네트워크 분석, 그래프 데이터베이스 구축 계획(2023-06-01부터 3년), 다섯 단계 이내의 연결.
[^palantir-core]: [Palantir Foundry — Ontology core concepts](https://www.palantir.com/docs/foundry/ontology/core-concepts/). 2026-12-18 조회. 객체 타입·속성·링크 타입·액션 타입.
[^palantir-aip]: [Palantir — AIP overview](https://www.palantir.com/docs/foundry/aip/overview/). 2026-12-18 조회. 온톨로지 위에서 AI 워크플로·에이전트를 만드는 AIP 빌더 도구.
