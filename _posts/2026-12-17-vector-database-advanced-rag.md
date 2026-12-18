---
date: 2026-12-17 20:00:00 +0900
title: "Advanced RAG 기법은 무엇을 바꿀까: 데이터 정비, 가상 질문과 가상 문서, 원자 단위 검색, 프롬프트 압축"
category: ai/ml
excerpt: "Advanced RAG의 기법을 하나씩 따라가며 무엇을 바꾸고 비용이 언제 드는지 정리합니다. 색인 전 데이터 정비와 의미 중복 제거, 청크마다 만든 가상 질문(HyQE)과 질문으로 만든 가상 문서(HyDE), Step-Back과 하위 질문, 계층 인덱스와 RAPTOR, 명제·원자 단위 검색, 프롬프트 압축을 논문과 공식 문서에 근거해 작은 예제와 함께 다룹니다."
last_modified_at: 2026-12-17
series: "벡터 DB"
series_index: "10 / 13"
image: /assets/img/og/vector-database-advanced-rag.png
---

**시리즈** · [1. 개념과 제품·사용 지표](/writing/vector-database-overview/) · [2. 선택 기준과 기능 비교](/writing/vector-database-selection/) · [3. AWS 전용 벡터 검색](/writing/aws-vector-search/) · [4. 스키마와 컬렉션 설계](/writing/vector-database-schema-design/) · [5. 벡터 구조와 청킹 전략](/writing/vector-database-vector-design/) · [6. 메타데이터 설계](/writing/vector-database-metadata-design/) · [7. 관계 설계](/writing/vector-database-relationship-design/) · [8. 검색·응답 검증](/writing/vector-database-rag-failure-diagnosis/) · [9. RAG 구조와 발전](/writing/vector-database-rag-architecture/) · **10. Advanced RAG 기법** · [11. Modular RAG 조립](/writing/vector-database-modular-rag/) · [12. 그래프 DB 모델링과 온톨로지](/writing/vector-database-graph-modeling/) · [13. Graph RAG 구축](/writing/vector-database-graph-rag/)

[9편](/writing/vector-database-rag-architecture/)에서는 Advanced RAG가 기본 RAG의 흐름은 그대로 두고 검색의 앞과 뒤를 다듬는다는 것을 봤습니다. 이 글에서는 기법마다 무엇을 바꾸는지, LLM 호출 비용이 색인할 때 드는지 질문할 때 드는지, 논문에서 어떤 조건으로 효과를 쟀는지를 함께 봅니다.

사내 기술 문서로 RAG를 만들었다고 해 봅시다. 운영해 보니 이런 일이 생깁니다.

1. 같은 장애 대응 절차가 팀마다 조금씩 다른 문서로 여러 벌 들어 있어 검색 결과 상위가 비슷한 청크로 채워집니다.
2. 사용자는 “배포 끝나고 롤백은 몇 분 안에 정해야 하나요?”처럼 묻는데 문서는 “롤백은 배포 후 30분 안에 결정한다”처럼 서술문으로 적혀 있습니다.
3. 청크 하나에 승인 절차, 알림 채널, 보고서 양식이 함께 들어 있어 셋 중 하나만 묻는 질문에는 점수가 애매하게 나옵니다.
4. 검색한 청크 다섯 개를 다 넣으니 프롬프트가 길어지고 답에 필요 없는 문장이 대부분입니다.

| 상황 | 바꿀 것 | 절 |
| --- | --- | --- |
| 1번 | 색인 전에 데이터를 거르고 의미 중복을 묶음 | 3 |
| 2번 | 질문과 문서의 모양을 맞춤(가상 질문, 가상 문서) | 4·5 |
| 3번 | 검색 단위를 뜻 하나로 줄임(명제, 원자 단위) | 8 |
| 4번 | LLM에 넘기기 전에 프롬프트를 줄임 | 9 |

**이 글에서 알 수 있는 것**

- Advanced RAG의 기법이 색인·질문·검색 뒤 가운데 어디에 들어가고 비용이 언제 드는지
- 색인하기 전에 범위 밖 데이터를 거르고 의미가 같은 청크를 찾는 방법(SemDeDup의 k-means와 코사인 임계값)
- 청크마다 가상 질문을 만드는 방법과 질문으로 가상 문서를 만드는 HyDE의 차이와 한계
- 질문을 한 걸음 물리는 Step-Back과 하위 질문으로 나누는 방법
- 요약을 층층이 쌓는 계층 인덱스(RAPTOR)와 뜻 하나 단위로 자르는 명제·원자 단위 검색
- 작은 언어 모델로 프롬프트를 줄이는 LLMLingua와 LongLLMLingua
- 하이브리드 검색·필터·컬렉션 분산을 이 시리즈의 어디서 다뤘는지와 Weaviate의 샤딩·복제 설정

이 글의 자료 조사 기준일은 2026년 12월 17일입니다. 기법의 분류는 Gao 외의 RAG 서베이(arXiv 2312.10997v5, 2024년 3월)를 따르고 각 기법의 수치는 해당 논문의 실험 조건에서 나온 값입니다. 예제의 문서·질문·벡터 값은 설명을 위해 만든 값입니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

| 용어 | 쉬운 설명 |
| --- | --- |
| 원천 데이터 | 청크로 자르기 전의 원본 문서입니다. 사내 위키 페이지, PDF, 티켓 같은 것입니다. |
| 의미 중복 | 글자는 다르지만 뜻이 거의 같은 데이터입니다. 문장 몇 개만 고친 사본이 대표적입니다. |
| 클러스터링 | 비슷한 데이터끼리 묶는 일입니다. k-means는 묶음 수 k를 정해 두고 각 묶음의 중심(centroid)에 가까운 것끼리 모읍니다. |
| 코사인 유사도 | 두 벡터의 방향이 얼마나 같은지를 −1~1로 나타낸 값입니다. 1에 가까울수록 뜻이 비슷합니다. |
| 가상 질문 | 청크를 보고 LLM이 미리 만들어 둔 “이 청크가 답할 수 있는 질문”입니다. |
| 가상 문서 | 질문을 보고 LLM이 지어낸 “답이 들어 있을 법한 문서”입니다. 사실과 다를 수 있습니다. |
| 질의 확장·변환 | 사용자 질문을 여러 개로 늘리거나(확장) 다른 문장으로 바꿔(변환) 검색하는 일입니다. |
| 명제(proposition) | 사실 하나만 담고 앞뒤 문맥 없이도 뜻이 통하는 짧은 문장입니다. |
| Recall@k | 정답 문서가 검색 결과 상위 k개 안에 든 질문의 비율입니다. 질문마다 정답 문서가 하나일 때의 값이고, [8편](/writing/vector-database-rag-failure-diagnosis/)에서 손으로 계산한 Hit rate와 같은 방식으로 셉니다. 정답이 여럿인 경우까지 다루는 정의는 [RAG 평가 데이터셋 글](/writing/rag-evaluation/)에 있습니다. |
| perplexity | 언어 모델이 다음 토큰을 얼마나 예상하기 어려워했는지를 나타내는 값입니다. 낮을수록 예상하기 쉬운 토큰입니다. |
| 샤드·복제본 | 샤드는 한 컬렉션의 데이터를 나눠 저장한 조각이고 복제본은 같은 샤드를 다른 노드에 둔 사본입니다. |

청크와 임베딩, dense·sparse 벡터는 [5편](/writing/vector-database-vector-design/)에서 정리했습니다.

## 2. 기법들은 RAG의 어디에 들어갈까요

Gao 외의 서베이는 Advanced RAG를 검색 전 처리와 검색 후 처리로 나눕니다. 검색 전 처리는 다시 색인하는 내용을 다듬는 색인 최적화와 사용자 질문을 다듬는 질의 최적화로 나뉩니다. 검색 후 처리의 주요 방법은 재순위화와 컨텍스트 압축(이 글에서는 프롬프트 압축이라 부릅니다)입니다.[^gao-survey] 이 글의 기법을 그 분류에 놓으면 다음과 같습니다. 데이터 정비는 서베이에서 기본 RAG 색인의 첫 단계인 원본 정제에 해당하고, 원자 단위 질문은 서베이보다 뒤에 나온 연구입니다.

| 기법 | 서베이의 분류 | LLM 호출이 드는 때 | 절 |
| --- | --- | --- | --- |
| 데이터 정비·의미 중복 제거 | 기본 RAG 색인의 정제 단계 | 색인 전(정제에 쓸 때) | 3 |
| 청크별 가상 질문 | 색인 최적화(메타데이터 부착) | 색인할 때 | 4 |
| HyDE, Step-Back | 질의 최적화(질의 변환) | 질문할 때마다 | 5·6 |
| 하위 질문 | 질의 최적화(질의 확장) | 질문할 때마다 | 6 |
| 계층 인덱스, RAPTOR | 색인 최적화(구조 인덱스), RAPTOR는 재귀 검색 | 색인할 때(요약) | 7 |
| 명제·원자 단위 | 검색 단위(명제), 원자 단위 질문은 서베이 이후 | 색인할 때 | 8 |
| 재순위화, 프롬프트 압축 | 검색 후 처리 | 질문할 때마다(모델 실행) | 9 |

서베이는 청크에 가상 질문을 붙이는 방법을 Reverse HyDE라고도 부르고 메타데이터를 붙이는 방법 가운데 하나로 둡니다.[^gao-survey] Raina와 Gales는 8절의 원자 단위 질문 검색을 제안했는데 이들도 자기 방법을 사용자 질문이 아니라 지식 저장소 쪽을 다루는 검색 전 처리로 분류합니다.[^raina]

{% include diagram.html src="advanced-rag-technique-map.svg" caption="색인 쪽 기법은 한 번, 질문 쪽·검색 뒤 기법은 질문마다 비용이 든다" %}

표의 셋째 열이 운영에서 중요합니다. 색인할 때 드는 LLM 호출은 문서 수에 비례하는 일회성 비용입니다. 청크 하나에서 끝나는 기법(가상 질문, 명제 분해)은 바뀐 청크만 다시 만들면 됩니다. RAPTOR의 요약 트리나 중복 묶음처럼 여러 청크를 함께 보는 기법은 영향을 받는 묶음을 다시 계산해야 합니다. 질문할 때 드는 호출은 질문마다 응답 시간과 비용에 더해집니다.

## 3. 색인하기 전에 원천 데이터는 어떻게 정비할까요

### 범위 밖 데이터를 먼저 거릅니다

검색할 문서가 늘면서 질문과 뜻은 비슷하지만 답이 없는 청크도 함께 늘면 정작 필요한 청크가 상위 k개 밖으로 밀립니다. [6편 3절](/writing/vector-database-metadata-design/)에서 두 연구를 소개했습니다. 하나는 인덱스에 넣은 문서 수가 늘수록 dense 검색 성능이 sparse 검색보다 빠르게 떨어진다는 연구입니다. 다른 하나는 점수는 높지만 답이 없는 문서가 LLM 답의 질을 떨어뜨린다는 연구입니다.

거를 대상은 세 가지로 나눠 볼 수 있습니다.

| 대상 | 예 | 처리 |
| --- | --- | --- |
| 시스템 목적에 맞지 않는 업무 유형 | 지식 문서 검색에 섞인 주간보고, 작업 중인 초안 | 색인에서 뺌 |
| 오래된 데이터 | 검색 요건이 거의 없는 10년 넘은 기술 문서 | 빼거나 별도 컬렉션에 둠 |
| 문서 안의 반복 요소 | 목차, 머리글·바닥글, 장식용 특수 기호 | 색인 전에 지움 |

다만 지울지 판단할 때 문서의 성격을 봐야 합니다. 기술 문서의 밑줄이나 비교 기호, 적용 제외 조건이 적힌 각주는 답의 근거일 수 있습니다. 전처리 규칙은 [RAG 데이터 준비 글 4절](/writing/rag-data-preparation/)에 정리했습니다. 오래된 문서를 별도 컬렉션으로 옮기는 설계는 [4편 6절](/writing/vector-database-schema-design/)의 날짜별 컬렉션 예와 같은 방식입니다.

### LLM으로 원문을 정리할 수도 있습니다

장황한 문서를 LLM으로 요약하거나, 핵심 사실만 뽑거나, 고객 정보처럼 특정 영역을 따로 떼어 메타데이터와 함께 저장하는 방법도 있습니다. 정리한 텍스트는 짧고 정보가 촘촘해 검색에 유리할 수 있습니다.

조심할 점이 두 가지 있습니다.

- 요약이 빠뜨린 내용은 검색되지 않습니다. 요약을 원문 대신 넣지 말고 원문 청크와 연결해 두면 검색은 요약으로 하고 답은 원문으로 만들 수 있습니다. 요약으로 찾고 원문을 돌려주는 구성은 [5편 9절](/writing/vector-database-vector-design/)의 요약 검색과 같습니다.
- LLM이 만든 텍스트에는 원문에 없는 내용이 섞일 수 있습니다. 7절의 RAPTOR 논문은 gpt-3.5-turbo로 만든 요약의 약 4%에서 사소한 환각을 발견했다고 보고했습니다.[^raptor] 생성한 텍스트에는 원문 위치와 “생성됨” 표시를 메타데이터로 남겨 두어야 나중에 출처를 추적할 수 있습니다.

### 의미가 같은 청크를 묶습니다

글자까지 똑같은 사본은 텍스트 해시를 비교하면 찾습니다. 문장 몇 개만 다른 사본은 해시로는 못 찾으니 임베딩으로 찾습니다. Abbas 외의 SemDeDup은 이 일을 세 단계로 합니다.[^semdedup]

1. 데이터마다 임베딩을 만듭니다.
2. k-means로 임베딩을 k개 클러스터로 묶습니다.
3. 클러스터 안에서 모든 쌍의 코사인 유사도를 계산합니다. 유사도가 1 − ε 이상이면 의미 중복으로 보고 중복 묶음마다 클러스터 중심에서 가장 먼 항목 하나만 남깁니다.

ε는 얼마나 다른 것까지 같은 것으로 볼지 정하는 값입니다. ε가 클수록 기준이 느슨해져 더 많이 지웁니다.[^semdedup] 세 청크의 벡터가 다음과 같다고 해 봅시다. 계산을 쉽게 하려고 2차원에 길이가 1인 벡터로 정했습니다.

```text
A: 장애 대응 절차(인프라팀판)   (0.8, 0.6)
B: 장애 대응 절차(서비스팀판)   (0.6, 0.8)
C: 장애 보고서 양식             (1.0, 0.0)

cos(A, B) = 0.8×0.6 + 0.6×0.8 = 0.96
cos(A, C) = 0.8×1.0 + 0.6×0.0 = 0.80
cos(B, C) = 0.6×1.0 + 0.8×0.0 = 0.60
```

길이가 1인 벡터끼리는 내적이 곧 코사인 유사도입니다. ε = 0.05로 두면 기준은 0.95이고 A와 B만 의미 중복입니다. ε = 0.25로 느슨하게 두면 기준이 0.75가 되어 A와 C도 중복으로 잡힙니다. 장애 대응 절차와 보고서 양식은 다른 문서이니 이 데이터에는 0.25가 너무 느슨합니다. 임계값은 이렇게 실제로 묶인 쌍을 눈으로 확인하며 정합니다.

k-means를 먼저 하는 이유는 계산량입니다. 모든 쌍을 비교하면 O(n²)이고 크기가 비슷한 클러스터 k개로 나누면 O(n²/k)로 줄어듭니다. 논문은 LAION-440M에서 약 1.9×10¹⁷번이던 비교가 약 4.6×10¹²번으로 줄었다고 적습니다.[^semdedup] 청크 10만 개로 계산해 보겠습니다.

```text
전체 쌍 비교            100,000 × 99,999 / 2          = 4,999,950,000번
클러스터 100개(각 1,000개)  100 × (1,000 × 999 / 2)   = 49,950,000번
```

클러스터 수만큼, 약 100분의 1로 줄었습니다. 대신 서로 다른 클러스터로 갈린 중복 쌍은 비교하지 않습니다.

논문의 결과는 학습 데이터에서 잰 것입니다. 이미지 데이터셋 LAION에서 데이터의 50%를 지워도 CLIP의 ImageNet 제로샷 정확도 하락은 0.5% 미만이었습니다. CLIP은 이미지와 텍스트를 같은 벡터 공간에 놓는 모델이고, 제로샷은 ImageNet 분류를 따로 학습하지 않고 바로 푸는 설정입니다. 텍스트 데이터셋 C4에서는 줄인 데이터로 여러 번 학습해 전체 데이터로 한 번 학습한 성능에 도달하는 데 드는 학습량이 10~15% 적었습니다.[^semdedup] RAG의 검색 인덱스에 적용한 실험은 이 논문에 없습니다. 논문은 관심 분야에 맞는 사전 학습 임베딩 모델이 있어야 한다는 점과, 나쁘거나 잘못된 데이터를 지우는 방법은 아니라는 점을 한계로 꼽았습니다.[^semdedup]

RAG에서는 지울 하나를 고를 때 기준이 하나 더 있습니다. 묶인 청크가 같은 규정의 개정 전과 후라면 뜻이 비슷해도 하나는 틀린 정보입니다. 이때는 시행일이나 버전 메타데이터로 최신본을 남깁니다. 묶음을 LLM으로 청크 하나로 합치는 방법도 있지만 서로 다른 버전의 내용이 섞이지 않는지 확인해야 합니다.

## 4. 청크마다 질문을 미리 만들어 두면 무엇이 좋을까요

### 질문과 질문을 비교합니다

사용자는 질문으로 묻고 문서는 서술문으로 적혀 있습니다. 도입부 2번처럼 “몇 분 안에 정해야 하나요?”와 “30분 안에 결정한다”는 같은 사실을 다른 모양으로 말합니다. 가상 질문 방식은 색인할 때 LLM으로 청크마다 그 청크가 답할 수 있는 질문을 만들어 둡니다. 검색할 때는 사용자 질문을 가상 질문과 비교하고 가장 비슷한 가상 질문이 가리키는 청크를 LLM에 넘깁니다.[^gao-survey]

```text
청크 c1: 롤백은 배포 후 30분 안에 결정한다. 결정은 서비스 오너가 한다.
  가상 질문 q1-1: 배포 후 롤백은 언제까지 결정해야 하나요?
  가상 질문 q1-2: 롤백 여부는 누가 결정하나요?

사용자 질문: 배포 끝나고 롤백은 몇 분 안에 정해야 하나요?
  → q1-1과 가장 비슷함 → c1을 LLM에 넘김
```

[5편 9절](/writing/vector-database-vector-design/)에서 LlamaIndex의 `QuestionsAnsweredExtractor`와 LangChain의 `MultiVectorRetriever`로 만드는 방법을 다뤘습니다.

### 비용은 색인할 때 듭니다

청크 2,000개에 질문을 5개씩 만든다면 다음과 같습니다.

```text
LLM 호출(청크당 한 번에 질문 5개)   2,000번
저장할 질문 벡터                   2,000 × 5 = 10,000개
```

질문 벡터만 청크 벡터의 5배이고 청크 벡터도 함께 두면 6배가 됩니다. 대신 질문할 때는 LLM 호출이 늘지 않습니다. Raina와 Gales는 8절에서 볼 원자 단위 질문을 두고 문서가 정해진 기업 RAG에서 질문 생성을 일회성 비용으로 봅니다.[^raina] 문서가 바뀌면 그 청크의 질문을 다시 만들어야 합니다. 가상 질문이 다루지 못한 내용으로 질문이 들어오면 비교할 대상이 없으니 원문 청크 벡터도 함께 검색해 두는 편이 안전합니다.

## 5. 질문 대신 가상의 답으로 검색하면 어떨까요

### HyDE는 질문으로 가상 문서를 만듭니다

HyDE(Hypothetical Document Embeddings)는 4절과 반대 방향입니다. 질문이 들어오면 LLM에 그 질문에 답하는 글을 쓰게 하고 그 가상 문서의 임베딩으로 실제 문서를 찾습니다.[^hyde] 질문과 문서를 비교하는 대신 문서와 문서를 비교하는 셈입니다. 서베이는 이를 “질문의 임베딩 유사도가 아니라 답과 답의 임베딩 유사도에 집중한다”고 설명합니다.[^gao-survey]

{% include diagram.html src="hyqe-vs-hyde.svg" caption="가상 질문은 색인할 때, 가상 문서는 질문할 때 LLM으로 만든다" %}

논문은 이렇게 구현했습니다.[^hyde]

- 가상 문서는 InstructGPT(`text-davinci-003`)가 만들고 임베딩은 정답 데이터 없이 학습한 인코더 Contriever가 만듭니다. 두 모델 모두 따로 학습하지 않습니다.
- 가상 문서를 여러 개(N개) 만들어 임베딩을 평균합니다. 질문 자체의 임베딩을 하나 더 넣어 N + 1개로 평균하는 식도 함께 제시합니다.
- 지시문은 데이터셋마다 다릅니다. 웹 검색용은 “Please write a passage to answer the question”입니다.

논문 그림 1에는 한국어 예가 있습니다. “인간은 언제 불을 사용했는가?”라는 질문에 LLM은 “약 800만 년 전부터”라는 틀린 내용이 든 가상 문서를 만들었습니다. 그 임베딩으로 찾은 실제 문서는 “142만 년 전”을 말하는 문서였습니다.[^hyde] 저자들은 가상 문서의 세부가 틀려도 관련 문서와 비슷한 패턴을 담고 있고 인코더가 손실 압축기처럼 틀린 세부를 걸러 줄 것이라고 기대한다고 적었습니다.[^hyde]

### 결과와 한계

정답 데이터로 학습하지 않은 조건에서 TREC DL19의 nDCG@10(상위 10개 결과의 관련도를 순위가 높을수록 크게 쳐서 매긴 점수)은 Contriever만 썼을 때 44.5, HyDE를 더하면 61.3이었습니다. MS MARCO로 미세 조정한 Contriever는 62.1이었습니다.[^hyde] 정답 데이터 없이도 미세 조정한 검색기에 가까운 수준까지 올라간 것입니다. 다국어 데이터셋 Mr.TyDi의 한국어 MRR@100(질문마다 첫 정답이 나온 순위의 역수를 구하고, 상위 100개 안에 정답이 없으면 0으로 쳐서 모든 질문에 대해 평균낸 값)은 22.3에서 30.6으로 올랐지만 미세 조정한 mContriever(34.2)에는 못 미쳤습니다.[^hyde]

한계는 네 가지입니다.

- **모호한 질문**: 논문은 질문이 모호하지 않다고 가정하고 모호한 질문은 후속 연구로 남겼습니다.[^hyde] LlamaIndex 문서의 실패 예가 이 경우입니다. 폴 그레이엄의 에세이로 만든 인덱스에 “What is Bel?”이라고 물으면 HyDE는 Bel을 고대 셈족의 신으로 풀어 가상 문서를 쓰고 엉뚱한 검색 결과를 냅니다. 에세이 속 Bel은 프로그래밍 언어입니다.[^li-hyde]
- **LLM이 모르는 내용**: Raina와 Gales는 소설로 만든 데이터셋(BiPaR)에서 HyDE를 시험했습니다. LLM이 알 수 없는 내용이라 가상 답이 도움이 되지 않았고, all-mpnet-base-v2 기준으로 청크 단위 R@1(정답 청크가 1위에 오른 비율)이 33.7에서 31.2로(e5-base-v2에서는 42.1에서 36.6으로) 오히려 떨어졌습니다.[^raina] 사내 문서처럼 모델이 학습하지 않은 내용일수록 가상 문서가 빗나갈 가능성을 생각해 둬야 합니다.
- **열린 질문의 치우침**: LlamaIndex 문서는 “예술과 공학에 대해 저자는 뭐라고 할까?” 같은 열린 질문에서는 HyDE를 쓰면 답이 한쪽으로 치우칠 수 있다고 적습니다.[^li-hyde]
- **질문마다 드는 LLM 호출**: 가상 문서를 만들어야 검색을 시작할 수 있어 응답 시간에 LLM 생성 시간이 더해집니다.

HyDE 논문은 검색 로그가 쌓이기 전 초기에 HyDE를 쓰고 로그가 쌓이면 정답 데이터로 학습한 검색기로 점차 옮겨 가는 방식을 제안합니다.[^hyde]

LlamaIndex에서는 질의 변환으로 붙입니다.[^li-hyde]

```python
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader
from llama_index.core.indices.query.query_transform import HyDEQueryTransform
from llama_index.core.query_engine import TransformQueryEngine

documents = SimpleDirectoryReader("./data/paul_graham/").load_data()
index = VectorStoreIndex.from_documents(documents)

query_engine = index.as_query_engine()
hyde = HyDEQueryTransform(include_original=True)
hyde_query_engine = TransformQueryEngine(query_engine, hyde)
response = hyde_query_engine.query(query_str)
```

`query_str`은 사용자 질문 문자열입니다.

### 가상 질문과 가상 문서 비교

| 구분 | 청크별 가상 질문 | HyDE |
| --- | --- | --- |
| LLM이 만드는 것 | 청크가 답할 질문 | 질문에 답하는 가상 문서 |
| 만드는 때 | 색인할 때 한 번 | 질문할 때마다 |
| 무엇끼리 비교하나 | 사용자 질문 ↔ 가상 질문 | 가상 문서 ↔ 실제 청크 |
| 약한 경우 | 가상 질문이 다루지 못한 내용 | 모호한 질문, LLM이 모르는 내용 |

## 6. 질문을 한 걸음 물리거나 나누려면 어떻게 할까요

### Step-Back은 더 일반적인 질문을 먼저 합니다

Zheng 외의 Step-Back 프롬프팅은 두 단계로 답합니다.[^stepback]

1. **추상화**: 원래 질문에 바로 답하지 않고 더 높은 수준의 개념이나 원리를 묻는 질문(step-back 질문)을 LLM이 만듭니다. 그 개념에 대한 사실을 찾습니다.
2. **추론**: 찾은 원리와 사실을 근거로 원래 질문에 답합니다.

논문의 물리 문제 예를 손으로 따라가 보겠습니다.

```text
원래 질문     이상기체의 온도를 2배, 부피를 8배로 늘리면 압력 P는 어떻게 되나요?
step-back 질문  이 질문 뒤에 있는 물리 원리는 무엇인가요?
원리           이상기체 법칙 PV = nRT → P = nRT / V
계산           P' = nR(2T) / (8V) = (2/8) × nRT / V = P / 4
답             압력은 4분의 1로 줄어듭니다.
```

논문에서 기본 프롬프트는 “16분의 1로 줄어든다”, 단계별 풀이를 시키는 CoT 프롬프트는 “8분의 1”로 틀렸습니다.[^stepback] RAG와 함께 쓸 때 서베이는 step-back 질문과 원래 질문을 **둘 다** 검색에 쓰고 두 결과를 함께 답의 근거로 쓴다고 설명합니다.[^gao-survey] 사내 문서라면 “결제 API가 어제 오후 3시에 왜 느렸나요?”를 받으면 “결제 API의 응답 지연은 보통 어떤 원인으로 생기나요?”를 먼저 물어 장애 대응 가이드를 함께 가져오는 식입니다.

논문의 결과는 PaLM-2L 모델 기준입니다.[^stepback]

| 데이터셋 | 기본 | Step-Back 적용 |
| --- | --- | --- |
| MMLU 물리 | 66.4% | 73.2% |
| MMLU 화학 | 70.9% | 81.8% |
| TimeQA | 41.5% | 68.7%(RAG 포함) |
| MuSiQue | 35.5% | 42.8%(RAG 포함) |

TimeQA에서 RAG만 더했을 때는 57.4%였습니다.[^stepback] 오류 분석을 보면 step-back 질문을 만드는 단계는 거의 틀리지 않았습니다. MMLU 물리에서 남은 오류의 90% 넘는 것이 추론 단계에서 나왔고, TimeQA에서는 오류의 45%가 맞는 정보를 검색하지 못해서 생겼습니다.[^stepback] 논문은 추상화가 모든 상황에 필요하거나 가능하지는 않다고도 덧붙입니다. “빛의 속도는 얼마인가?” 같은 질문은 물러설 곳이 없습니다.[^stepback]

### 하위 질문은 하나를 여럿으로 나눕니다

Step-Back이 여러 질문을 하나의 일반적인 질문으로 모은다면, 하위 질문은 질문 하나를 여럿으로 나눕니다. 논문은 이 차이를 “many-to-one”과 “one-to-many”로 구분합니다.[^stepback] 서베이는 하위 질문을 질의 확장으로 분류하고 더 쉬운 하위 질문으로 차례로 나누는 least-to-most 프롬프팅을 예로 듭니다.[^gao-survey]

LlamaIndex의 `SubQuestionQueryEngine`은 복잡한 질문을 데이터 소스별 하위 질문으로 나누고 중간 답을 모아 최종 답을 만듭니다.[^li-subq]

```python
from llama_index.core.tools import QueryEngineTool, ToolMetadata
from llama_index.core.query_engine import SubQuestionQueryEngine

query_engine_tools = [
    QueryEngineTool(
        query_engine=vector_query_engine,
        metadata=ToolMetadata(
            name="pg_essay",
            description="Paul Graham essay on What I Worked On",
        ),
    ),
]

query_engine = SubQuestionQueryEngine.from_defaults(
    query_engine_tools=query_engine_tools,
    use_async=True,
)
response = query_engine.query(
    "How was Paul Grahams life different before, during, and after YC?"
)
```

`vector_query_engine`은 문서를 색인해 만든 질의 엔진이라고 가정한 변수입니다. 문서의 실행 예에서는 이 질문이 YC 이전·도중·이후의 세 하위 질문으로 나뉩니다.[^li-subq] 데이터 소스가 여럿이면 소스마다 도구를 만들고 이름과 `description`을 적어 둡니다. 하위 질문 수만큼 검색과 LLM 호출이 늘어나니 응답 시간을 함께 봐야 합니다. 같은 문서의 실행 기록에서 전체 66.49초 가운데 하위 질문 하나가 62.39초를 차지했습니다.[^li-subq] 하위 질문을 나눠 병렬로 돌리는 흐름은 [9편 6절](/writing/vector-database-rag-architecture/)의 분기 패턴과 같습니다.

## 7. 큰 단위에서 작은 단위로 찾아 내려가려면 어떻게 할까요

### 계층 인덱스는 위에서 범위를 좁힙니다

[5편 9절](/writing/vector-database-vector-design/)의 부모-자식 검색은 작은 청크로 찾고 큰 청크를 넘깁니다. 계층 인덱스는 방향이 반대입니다. 위층에서 범위를 먼저 좁히고 그 안의 작은 청크를 찾습니다. 서베이는 계층 인덱스를 파일을 부모-자식 관계로 놓고 청크를 연결하며 각 노드에 데이터 요약을 저장하는 구조로 설명합니다.[^gao-survey]

```text
1층  문서 요약 500개      → 질문과 비슷한 문서 요약 3개를 고름
2층  그 3개 문서의 청크만 → 질문과 비슷한 청크 5개를 고름
```

문서가 500개이고 문서마다 청크가 40개라고 하면 전체 청크는 20,000개입니다. 2층에서는 3개 문서의 청크 120개만 비교합니다. 다른 문서의 비슷한 청크가 끼어들 여지가 줄어듭니다. 대신 1층에서 문서를 잘못 고르면 2층에서 되돌릴 방법이 없습니다.

### RAPTOR는 요약을 여러 층으로 쌓습니다

Sarthi 외의 RAPTOR는 이 구조를 자동으로 여러 층 쌓습니다.[^raptor]

1. 문서를 100토큰 길이의 청크로 잘라 맨 아래 층(리프)으로 둡니다.
2. 청크 임베딩을 클러스터링하고 클러스터마다 LLM(gpt-3.5-turbo)으로 요약을 만듭니다.
3. 요약을 다시 임베딩하고 클러스터링하고 요약하기를 더 묶을 수 없을 때까지 되풀이합니다.

클러스터링은 노드 하나가 여러 클러스터에 속할 수 있는 GMM(가우시안 혼합 모델)을 쓰고 UMAP으로 차원을 줄인 뒤 묶습니다. 클러스터 수는 BIC라는 기준으로 고릅니다.[^raptor]

질문할 때는 두 방식이 있습니다.[^raptor]

- **tree traversal**: 맨 위층에서 질문과 비슷한 노드 k개를 고르고 그 자식 가운데 다시 k개를 고르며 리프까지 내려갑니다.
- **collapsed tree**: 모든 층의 노드를 한 층에 펼쳐 놓고 질문과 비슷한 순서로 토큰 한도까지 담습니다.

QASPER의 이야기 20개로 비교했을 때 collapsed tree가 일관되게 나았습니다. tree traversal은 층마다 고르는 비율이 고정돼 질문이 넓은 주제를 묻든 세부를 묻든 요약과 세부의 비율이 같아지기 때문입니다. 본 실험은 collapsed tree에 최대 2,000토큰(상위 노드 약 20개)으로 했습니다.[^raptor] 결과로는 GPT-4와 함께 썼을 때 긴 글 독해 데이터셋 QuALITY에서 정확도 82.6%로 그때까지의 최고 기록 62.3%를 넘었습니다.[^raptor] collapsed tree는 모든 노드와 유사도를 계산해야 하므로 노드가 많아지면 FAISS 같은 근사 검색 라이브러리가 필요하다고 논문은 적습니다.[^raptor]

## 8. 청크를 뜻 하나 단위로 나누면 어떨까요

### 청크 벡터는 여러 사실이 섞인 값입니다

Raina와 Gales는 청크의 임베딩을 청크 안에 든 여러 정보 조각의 평균 표현으로 볼 수 있다고 설명합니다.[^raina] 서로 다른 사실이 한 청크에 섞이면 그 가운데 하나만 묻는 질문과의 유사도가 낮아집니다. 설명을 위해 사실 하나를 2차원 벡터 하나로 놓고 평균을 내 보겠습니다. 실제 임베딩 모델이 이렇게 계산하지는 않습니다.

```text
사실 f1(롤백 결정 시한)  (1, 0)
사실 f2(알림 채널)       (0, 1)
청크 = f1과 f2의 평균    (0.5, 0.5) → 길이 1로 맞추면 (0.707, 0.707)

질문 q(롤백 시한)        (1, 0)
cos(q, 청크) = 1×0.707 + 0×0.707 = 0.707
cos(q, f1)   = 1×1 + 0×0         = 1.0
```

같은 사실을 담고 있어도 청크 전체와 비교하면 0.707이고 사실 하나와 비교하면 1.0입니다. 도입부의 3번 상황입니다.

### 명제 단위로 검색하기

Chen 외의 Dense X Retrieval은 검색 단위를 명제로 바꿨습니다. 명제는 세 원칙을 따릅니다.[^densex]

1. 글의 서로 다른 뜻 하나에 대응하고, 명제를 모두 합치면 원문 전체의 뜻이 됩니다.
2. 더 나눌 수 없을 만큼 작습니다.
3. 앞뒤 문맥 없이도 뜻이 통합니다. 대명사 대신 가리키는 대상을 직접 씁니다.

“그 탑은 지금 약 3.99도 기울어 있다”는 문장이라면 명제는 “피사의 사탑은 지금 약 3.99도 기울어 있다”가 됩니다. 영어 Wikipedia를 이렇게 나누자 100단어 단위 문단 약 4,139만 개가 평균 11.2단어짜리 명제 약 2억 5,689만 개가 됐습니다.[^densex] 검색 단위가 6배 넘게 늘어난 셈입니다.

명제는 GPT-4로 만든 문단-명제 쌍으로 Flan-T5-large를 미세 조정한 Propositionizer가 만듭니다.[^densex] 명제로 색인해도 평가는 그 명제가 속한 문단을 돌려주는 방식으로 했고, 문단 단위로 색인했을 때보다 Recall@20이 정답 데이터 없이 학습한 검색기에서 평균 10.1포인트, 정답 데이터로 학습한 검색기에서 평균 2.7포인트 높았습니다.[^densex] 효과는 주로 드물게 등장하는 대상(롱테일 엔티티)을 묻는 질문에서 나왔고 정답 데이터로 학습한 검색기는 학습에 쓴 데이터셋에서 오히려 문단 단위보다 약간 낮기도 했습니다.[^densex] 논문은 영어 Wikipedia에서만 실험했다는 점을 한계로 꼽았습니다.[^densex]

### 원자 단위에 질문을 붙이기

Raina와 Gales는 원자 단위와 4절의 가상 질문을 합쳤습니다.[^raina]

1. 청크를 원자로 나눕니다. 문장 하나를 원자 하나로 두거나(구조적), LLM에 “이 문단을 독립된 원자적 사실로 나눠 달라”고 시킵니다(비구조적).
2. 원자마다 그 원자가 답이 되는 질문(논문의 합성 질문, 4절의 가상 질문과 같은 방식)을 청크를 문맥으로 주고 만듭니다. 원자당 최대 15번 만듭니다.
3. 검색할 때 사용자 질문을 합성 질문과 비교하고 가장 가까운 질문이 속한 **청크**를 LLM에 넘깁니다.

원자 대신 질문을 비교하는 이유는 원자는 정보를 담은 서술문이고 사용자 질문은 빠진 정보를 찾는 질문이라 모양이 다르기 때문입니다.[^raina] 결과는 R@1(정답 청크가 1위에 오른 비율)로 쟀습니다.[^raina]

| 데이터셋(임베딩 모델) | 청크 원문 | 원자 원문 | 원자 질문 |
| --- | --- | --- | --- |
| SQuAD(all-mpnet-base-v2) | 65.5% | 72.6% | 76.3% |
| BiPaR(e5-base-v2) | 42.1% | 47.7% | 55.9% |

SQuAD는 비구조적 원자, BiPaR는 구조적 원자의 값입니다. 저장량은 크게 늘어납니다. SQuAD에서 청크 임베딩 2,067개가 비구조적 원자 16,793개가 되고, 질문은 원자마다 최대 15개라 최대 그 15배입니다. 논문은 거의 같은 질문을 지워 질문을 절반 넘게 줄여도 최고 성능을 유지했다고 보고합니다.[^raina] 한계로는 원자 하나에 답이 있는 닫힌 질문만 다뤘고 계산 자원 때문에 작은 데이터셋으로만 실험했다고 밝혔습니다.[^raina]

## 9. LLM에 넘기기 전에 프롬프트를 줄이려면 어떻게 할까요

### 재순위화로 순서를 바꿉니다

검색 후 처리의 첫째는 재순위화입니다. 서베이는 가장 관련 있는 내용을 프롬프트의 가장자리로 옮기는 것을 주요 전략으로 듭니다.[^gao-survey] 크로스 인코더로 후보를 다시 점수 매기는 방법과 계산량은 [시맨틱 검색 글 4절](/writing/semantic-search-vs-vector-search/)에, 긴 입력의 가운데 정보를 모델이 덜 쓰는 현상(Lost in the Middle)은 [8편](/writing/vector-database-rag-failure-diagnosis/)에 정리했습니다.

### LLMLingua는 덜 중요한 토큰을 지웁니다

Jiang 외의 LLMLingua는 작은 언어 모델로 프롬프트에서 덜 중요한 토큰을 지웁니다. 작은 모델이 보기에 perplexity가 낮은 토큰, 즉 앞 내용으로 쉽게 예상되는 토큰은 지워도 LLM이 내용을 이해하는 데 영향이 작다는 생각에서 출발합니다.[^llmlingua] 구성은 세 가지입니다.[^llmlingua]

- **예산 조정기**: 지시문·예시·질문에 압축률을 다르게 배정하고 예시는 통째로 먼저 덜어 냅니다.
- **토큰 단위 반복 압축**: 프롬프트를 구간으로 나눠, 앞 구간을 압축한 결과를 붙인 상태에서 다음 구간 토큰의 perplexity를 계산해 기준보다 높은 토큰만 남깁니다.
- **분포 정렬**: 작은 모델을 대상 LLM이 만든 데이터로 튜닝해 두 모델이 보는 중요도를 맞춥니다.

LLM의 내부에 손댈 필요가 없어 API로만 쓰는 모델에도 적용됩니다.[^llmlingua] 수학 문제 데이터셋 GSM8K에서 GPT-3.5-Turbo로 답하게 했을 때 정답 일치율(Exact Match)은 예시를 다 넣은 2,366토큰 프롬프트에서 78.85, 117토큰(20배 압축)으로 줄였을 때 77.33이었습니다.[^llmlingua] 논문은 GSM8K에서 25~30배처럼 지나치게 높은 압축률을 노리면 성능이 크게 떨어질 수 있다고 한계에 적었습니다.[^llmlingua]

README의 사용 예입니다.[^llmlingua-readme]

```python
from llmlingua import PromptCompressor

llm_lingua = PromptCompressor()
compressed_prompt = llm_lingua.compress_prompt(
    prompt, instruction="", question="", target_token=200
)
# 반환값 예: {'compressed_prompt': '...', 'origin_tokens': 2365,
#            'compressed_tokens': 211, 'ratio': '11.2x', ...}
```

`target_token`은 압축 뒤 목표로 하는 토큰 수입니다. 정확히 맞추지는 않으며 README 예제에서는 200을 주고 211토큰이 나왔습니다. README는 `PromptCompressor("microsoft/phi-2")`처럼 압축에 쓸 작은 모델을 고를 수 있다고 안내하고 LLMLingua가 LangChain과 LlamaIndex에 통합돼 있다고 적습니다.[^llmlingua-readme]

### LongLLMLingua는 질문을 보고 줄입니다

RAG처럼 문서 여러 개를 넣는 긴 프롬프트를 위해 같은 연구진이 LongLLMLingua를 냈습니다. 질문에 비춰 각 문서가 얼마나 중요한지 재서 문서 단위로 먼저 덜고 토큰 단위로 다시 줄입니다. 중요도가 높은 문서를 앞으로 옮겨 위치 편향도 줄입니다.[^longllmlingua] NaturalQuestions에서 문서 20개 가운데 정답 문서 하나가 어디에 있느냐에 따라 GPT-3.5-Turbo의 정확도는 다음과 같았습니다.[^longllmlingua]

| 정답 문서 위치 | 원래 프롬프트(2,946토큰) | LongLLMLingua 4배 압축(748토큰) |
| --- | --- | --- |
| 1번째 | 75.7% | 75.0% |
| 10번째 | 54.1% | 71.2% |
| 20번째 | 63.1% | 74.7% |

원래 프롬프트는 정답이 가운데 있을 때 크게 떨어지는데 압축한 프롬프트는 위치에 덜 흔들렸습니다. 문서를 중요도 순으로 다시 배치하면 75.5%였습니다.[^longllmlingua] 논문은 한계로 같은 문서라도 질문이 바뀌면 다시 압축해야 해서 컨텍스트를 캐시할 수 없고, 계산량이 LLMLingua의 두 배라는 점을 들었습니다.[^longllmlingua]

### 줄이는 비용과 아끼는 비용

검색한 청크 5개가 각각 400토큰이라고 해 봅시다.

```text
압축 전   5 × 400 = 2,000토큰 → LLM
4배 압축  2,000 / 4 = 500토큰 → LLM (압축용 작은 모델을 한 번 더 실행)
```

LLM에 보내는 토큰은 1,500개 줄지만 작은 모델을 실행하는 시간과 자원이 더해집니다. 넘기는 청크 수를 줄이는 것만으로 충분한지, 압축이 답의 근거가 되는 문장까지 지우지 않는지를 [8편](/writing/vector-database-rag-failure-diagnosis/)의 응답 평가로 확인합니다.

## 10. 하이브리드 검색·필터·컬렉션 분산은 어떻게 이어질까요

### 이 시리즈에서 다룬 곳

키워드 검색과 벡터 검색을 섞는 하이브리드 검색, 메타데이터 필터, 컬렉션 분리는 Advanced RAG에서도 자주 함께 쓰입니다.

| 주제 | 다룬 글 | 요점 |
| --- | --- | --- |
| dense·sparse 벡터를 한 레코드에 | [5편 2·3절](/writing/vector-database-vector-design/) | 정확한 단어 일치와 뜻의 유사도를 함께 |
| 검색 결과 결합(RRF·점수 기반) | [시맨틱 검색 글 4절](/writing/semantic-search-vs-vector-search/)·[2편 5절](/writing/vector-database-selection/) | 점수 척도가 달라 순위나 정규화로 합침 |
| 사전·사후 필터 | [6편 3·4절](/writing/vector-database-metadata-design/) | 사후 필터는 결과가 k개보다 적을 수 있음 |
| 날짜별 컬렉션, 컬렉션과 샤드 | [4편 6·8절](/writing/vector-database-schema-design/) | 컬렉션은 성격이 다른 데이터, 샤드는 한 컬렉션의 수평 조각 |
| 제품별 샤딩·복제 | [2편 7절](/writing/vector-database-selection/) | 샤드 수를 나중에 바꿀 수 있는지가 핵심 |

Pinecone은 dense와 sparse 벡터를 한 인덱스에 두던 하이브리드 방식을 현재 문서에서 레거시로 분류합니다. 새 문서 검색 워크로드에는 두 방식을 안내합니다. 하나는 Documents API에서 메타데이터 필터나 전문 필드의 텍스트 일치 필터로 후보를 좁힌 뒤 dense·sparse·전문(BM25) 점수 가운데 하나로 순위를 매기는 방식(filter, then rank)입니다. 다른 하나는 검색을 따로 돌린 뒤 클라이언트에서 RRF로 합치는 방식입니다.[^pinecone-hybrid]

### Weaviate에서 샤딩과 복제는 이렇게 정합니다

Advanced RAG 기법 가운데 가상 질문과 원자 단위 색인은 저장할 벡터 수를 늘립니다. 4절의 예처럼 청크마다 가상 질문을 5개 만들면 질문 벡터만 청크 벡터의 5배가 됩니다. 8절의 원자 단위 검색에서는 SQuAD의 청크 임베딩 2,067개가 비구조적 원자 16,793개가 됐고 원자마다 질문을 붙이면 더 늘어납니다.[^raina] 그래서 컬렉션을 샤드로 나누는 설정은 지금 문서 수가 아니라 기법을 넣은 뒤의 색인 크기를 보고 정합니다. 샤드 수를 컬렉션을 만든 뒤에 바꿀 수 없다면 이 판단을 처음에 해야 합니다. Weaviate의 단일 테넌트 컬렉션이 그런 예입니다.[^weaviate-cluster]

Weaviate는 컬렉션 정의의 `shardingConfig`로 샤딩을 정합니다. 이 값들은 컬렉션을 만든 뒤에는 바꿀 수 없습니다.[^weaviate-collections]

| 키 | 기본값 | 뜻 |
| --- | --- | --- |
| `desiredCount` | 클러스터 노드 수 | 물리 샤드 수. 노드 수보다 크면 한 노드가 샤드 여러 개를 맡음 |
| `virtualPerPhysical` | 128 | 물리 샤드당 가상 샤드 수. 재배치 때 옮길 데이터를 줄임 |
| `strategy` | `hash` | 지원하는 값은 `hash`뿐 |
| `key` | `_id` | 해시에 쓰는 값. 지금은 객체의 내부 UUID만 가능 |
| `function` | `murmur3` | 지원하는 값은 `murmur3`(64비트 해시)뿐 |

설정에는 샤드를 어느 노드에 둘지 정하는 키가 없습니다. 컬렉션을 만들 때 Weaviate가 디스크 여유가 가장 많은 노드를 고르려고 합니다. 기존 클러스터에 노드를 더해도 기존 샤드는 그대로이고 노드 사이에 샤드를 다시 분산하려면 v1.32부터 제공하는 복제본 이동(replica movement)으로 옮깁니다.[^weaviate-cluster] 해시 키도 `_id`만 쓸 수 있으니 `doc_id` 같은 속성 값으로 샤드를 정할 수는 없습니다.

복제는 `replicationConfig`의 `factor`로 정합니다. 샤드마다 둘 사본 수이고 기본값은 1입니다. 컬렉션 정의를 고쳐 바꿀 수는 없고 v1.32부터는 복제본 이동으로 샤드의 복제 수를 바꿀 수 있습니다.[^weaviate-collections] Weaviate 문서의 예로 복제본 3개에 샤드 3개면 샤드는 모두 9개이고 노드마다 서로 다른 샤드 3개를 맡습니다.[^weaviate-replication]

RAG 청크를 담을 컬렉션을 Python 클라이언트 v4로[^weaviate-collections] 만들면 다음과 같습니다. 속성은 원문 문서 ID, 출처, 청크 본문이고 컬렉션 설정은 샤드 수와 복제 수만 정했습니다. `client`는 미리 연결해 둔 Weaviate 클라이언트입니다.

```python
from weaviate.classes.config import Configure, DataType, Property

client.collections.create(
    "DocChunks",
    properties=[
        Property(name="doc_id", data_type=DataType.TEXT),
        Property(name="source", data_type=DataType.TEXT),
        Property(name="text", data_type=DataType.TEXT),
    ],
    sharding_config=Configure.sharding(desired_count=4),  # 생성 후 변경 불가
    replication_config=Configure.replication(factor=3),   # 샤드마다 사본 3개
)
```

예제에서 문자열 속성은 `DataType.TEXT`로 둡니다. Weaviate의 `string` 타입은 v1.19부터 더 이상 권장하지 않으며 문서는 `text`를 쓰라고 안내합니다.[^weaviate-datatypes] 벡터는 속성의 데이터 타입이 아니라 벡터 설정으로 둡니다. 문서는 새 컬렉션에 이름 붙인 벡터(named vectors)를 `vectorConfig`로 설정하라고 권합니다.[^weaviate-collections] 이 예제에서는 벡터 설정을 생략했습니다. v1.40부터는 벡터 설정이 없는 정의가 벡터가 없는 컬렉션을 만듭니다. 청크를 벡터로 검색하려면 만들 때 `vectorConfig`를 넣거나 나중에 이름 붙인 벡터를 더합니다.[^weaviate-collections]

사용자나 고객사마다 문서를 나눠야 한다면 샤딩보다 멀티테넌시가 맞습니다. 멀티테넌시를 켜면 테넌트마다 샤드 하나에 저장되고 한 테넌트의 데이터는 다른 테넌트에서 보이지 않습니다.[^weaviate-multitenancy] 테넌트마다 컬렉션을 만드는 것보다 오버헤드가 적어 테넌트 수가 많을 때 확장하기 쉽습니다.[^weaviate-collections] 켜는 설정 `Configure.multi_tenancy(enabled=True)`도 컬렉션을 만들 때 정해야 하고 나중에 바꿀 수 없습니다.[^weaviate-collections] 다른 제품의 멀티테넌시와 비교한 내용은 [2편 4절](/writing/vector-database-selection/)과 [4편 3절](/writing/vector-database-schema-design/)에 있습니다.

## 11. 무엇부터 해 볼까요

기법은 문제에 맞춰 하나씩 더합니다. 다음 표는 3~9절을 바탕으로 이 글에서 정리한 출발점입니다.

| 증상 | 먼저 볼 기법 | 비용 |
| --- | --- | --- |
| 비슷한 사본이 상위를 채움 | 범위 밖 데이터 거르기, 의미 중복 묶기 | 색인 전 한 번 |
| 질문과 문서의 표현 모양이 다름 | 청크별 가상 질문 | 색인할 때 LLM, 인덱스 증가 |
| 검색 로그가 거의 없는 초기 | HyDE(모호한 질문은 제외) | 질문마다 LLM |
| 구체적인 질문에 배경 원리가 필요 | Step-Back | 질문마다 LLM, 검색 2번 |
| 여러 문서·소스를 비교해야 함 | 하위 질문 | 하위 질문 수만큼 검색·LLM |
| 다른 문서의 비슷한 청크가 끼어듦 | 계층 인덱스, RAPTOR | 색인할 때 요약 |
| 한 청크에 여러 사실이 섞임 | 명제·원자 단위 질문 | 색인할 때 LLM, 인덱스 크게 증가 |
| 프롬프트가 길고 답의 근거가 가운데 묻힘 | 재순위화, 프롬프트 압축 | 질문마다 모델 실행 |

한 번에 여러 개를 넣으면 어느 기법이 효과를 냈는지 알 수 없습니다. 기법을 넣기 전과 뒤에 같은 평가 질문 세트로 검색 지표, 응답 평가, 응답 시간을 함께 잽니다. 재는 방법은 [8편](/writing/vector-database-rag-failure-diagnosis/)에서 다뤘습니다.

## 정리

- Advanced RAG의 기법은 색인 쪽(데이터 정비, 가상 질문, 계층 인덱스, 원자 단위)과 질문 쪽(HyDE, Step-Back, 하위 질문), 검색 뒤(재순위화, 압축)로 나뉩니다. 색인 쪽은 비용이 한 번 들고 질문 쪽은 질문마다 듭니다.
- SemDeDup은 임베딩을 k-means로 묶고 클러스터 안에서 코사인 유사도가 1 − ε 이상인 것을 의미 중복으로 봅니다. 논문의 실험은 학습 데이터 대상이고, RAG에서는 버전이 다른 사본을 구분하는 기준이 더 필요합니다.
- 청크별 가상 질문은 질문과 질문을, HyDE는 가상 문서와 실제 문서를 비교합니다. HyDE는 TREC DL19에서 정답 데이터 없이도 MS MARCO로 미세 조정한 검색기에 가까운 성능을 냈지만 모호한 질문과 LLM이 모르는 내용에 약합니다.
- Step-Back은 더 일반적인 질문으로 원리를 먼저 가져오고, 하위 질문은 질문 하나를 여럿으로 나눕니다.
- 계층 인덱스와 RAPTOR는 요약으로 범위를 좁히거나 요약과 세부를 함께 검색합니다. RAPTOR 실험에서는 모든 층을 펼쳐 검색하는 collapsed tree가 나았습니다.
- 명제·원자 단위 검색은 여러 사실이 섞인 청크의 약점을 줄이지만 벡터 수가 크게 늘어납니다. Raina와 Gales의 설정에서는 청크 2,067개가 질문 최대 약 25만 개가 됩니다.
- LLMLingua는 GSM8K에서 프롬프트를 20배 줄이고도 정답 일치율(EM)이 1.52포인트 떨어졌고 LongLLMLingua는 정답 문서가 가운데 있을 때의 하락을 줄였습니다.
- 가상 질문과 원자 단위 색인은 벡터 수를 크게 늘리므로 샤드 수는 기법을 넣은 뒤의 색인 크기를 보고 정합니다. Weaviate의 샤딩 설정은 생성 후 바꿀 수 없고 노드 배치는 Weaviate가 정합니다. 사용자별 분리는 멀티테넌시로 합니다.

운영하는 RAG에서 확인할 것도 남겨 둡니다.

- 색인한 문서 가운데 검색 대상이 아닌 업무 유형이나 오래된 문서가 섞여 있지 않나요?
- 의미 중복을 찾았다면 묶인 쌍을 직접 보고 임계값을 정했나요? 버전이 다른 사본은 어떻게 구분하나요?
- 질문할 때 LLM을 부르는 기법을 넣었다면 그 호출이 응답 시간에서 얼마를 차지하나요?
- 가상 질문이나 명제를 만들었다면 인덱스 크기가 몇 배가 됐고 원문 청크 검색도 함께 남겨 두었나요?
- 프롬프트를 압축했다면 답의 근거 문장이 지워진 사례가 없는지 응답 평가로 확인했나요?
- 샤드 수를 정할 때 가상 질문이나 원자 단위 색인으로 늘어날 벡터 수를 셈에 넣었나요? 샤드 수와 복제 수가 나중에 바꿀 수 있는 값인지 제품 문서에서 확인했나요?

## 참고 자료

[^gao-survey]: [Gao 외 — Retrieval-Augmented Generation for Large Language Models: A Survey](https://arxiv.org/abs/2312.10997). arXiv 2312.10997v5, 2024-03-27. Advanced RAG의 검색 전 처리(색인 최적화·질의 최적화)와 검색 후 처리(재순위화·컨텍스트 압축), 가상 질문(Reverse HyDE)·구조 인덱스·하위 질문·HyDE·Step-Back의 분류.
[^semdedup]: [Abbas 외 — SemDeDup: Data-efficient learning at web-scale through semantic deduplication](https://arxiv.org/abs/2303.09540). arXiv 2303.09540v3, 2023-03-22. 임베딩·k-means·클러스터 내 코사인 임계값(1 − ε) 절차, O(n²/k) 계산량, LAION·C4 결과, 한계.
[^raptor]: [Sarthi 외 — RAPTOR: Recursive Abstractive Processing for Tree-Organized Retrieval](https://arxiv.org/abs/2401.18059). ICLR 2024. 100토큰 리프, GMM·UMAP·BIC 클러스터링, 요약의 약 4% 환각, tree traversal과 collapsed tree, QuALITY 결과.
[^raina]: [Raina·Gales — Question-Based Retrieval using Atomic Units for Enterprise RAG](https://arxiv.org/abs/2405.12363). arXiv 2405.12363v2, 2024-08-30. 청크 임베딩을 정보 조각의 평균으로 보는 관점, 구조적·비구조적 원자, 원자당 최대 15개 합성 질문, SQuAD·BiPaR의 R@1, HyDE 결과, 저장량과 질문 중복 제거, 한계.
[^hyde]: [Gao·Ma·Lin·Callan — Precise Zero-Shot Dense Retrieval without Relevance Labels](https://arxiv.org/abs/2212.10496). ACL 2023. InstructGPT·Contriever 구성, N개 가상 문서의 임베딩 평균, 한국어 예(그림 1), TREC DL19·Mr.TyDi 결과, 모호한 질문 가정, 검색 로그가 쌓인 뒤의 전환 제안.
[^li-hyde]: [LlamaIndex — HyDE Query Transform](https://developers.llamaindex.ai/python/examples/query_transformations/hydequerytransformdemo/). 2026-12-17 조회. `HyDEQueryTransform`·`TransformQueryEngine` 예제, 실패 예(“What is Bel?”, 열린 질문의 치우침).
[^stepback]: [Zheng 외 — Take a Step Back: Evoking Reasoning via Abstraction in Large Language Models](https://arxiv.org/abs/2310.06117). ICLR 2024. 추상화·추론 두 단계, 이상기체 예, PaLM-2L의 MMLU·TimeQA·MuSiQue 결과, 오류 분석, 분해와의 차이, 적용 한계.
[^li-subq]: [LlamaIndex — Sub Question Query Engine](https://developers.llamaindex.ai/python/examples/query_engine/sub_question_query_engine/). 2026-12-17 조회. 데이터 소스별 하위 질문 생성과 답 합성, `SubQuestionQueryEngine.from_defaults` 예제, 실행 기록의 시간.
[^densex]: [Chen 외 — Dense X Retrieval: What Retrieval Granularity Should We Use?](https://arxiv.org/abs/2312.06648). EMNLP 2024. 명제의 세 원칙, 영어 Wikipedia의 단위별 개수, Propositionizer, 문단·문장·명제 단위의 Recall@k, 롱테일 질문, 한계.
[^llmlingua]: [Jiang 외 — LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models](https://arxiv.org/abs/2310.05736). EMNLP 2023. perplexity 기반 압축, 예산 조정기·토큰 단위 반복 압축·분포 정렬, GSM8K 결과, 한계.
[^llmlingua-readme]: [microsoft/LLMLingua README](https://github.com/microsoft/LLMLingua). 2026-12-17 조회. `PromptCompressor`·`compress_prompt` 사용 예와 반환값, 압축 모델 선택, LangChain·LlamaIndex 통합.
[^longllmlingua]: [Jiang 외 — LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression](https://arxiv.org/abs/2310.06839). ACL 2024. 질문을 고려한 문서·토큰 단위 압축, 문서 재배치, NaturalQuestions 위치별 결과, 한계.
[^pinecone-hybrid]: [Pinecone — Hybrid search overview](https://docs.pinecone.io/guides/search/hybrid-search). 2026-12-17 조회. Filter, then rank와 클라이언트 측 RRF, 레거시 인덱스의 하이브리드 방식.
[^weaviate-collections]: [Weaviate — Collection definition](https://docs.weaviate.io/weaviate/config-refs/collections). 2026-12-17 조회. `shardingConfig` 키와 기본값·변경 불가, `replicationConfig.factor`, 이름 붙인 벡터 권장, 멀티테넌시의 오버헤드와 생성 시 정하는 `enabled`, Python v4 예제.
[^weaviate-cluster]: [Weaviate — Horizontal Scaling](https://docs.weaviate.io/weaviate/concepts/cluster). 2026-12-17 조회. 샤드의 노드 배치, 노드 추가와 기존 샤드, v1.32의 복제본 이동, 멀티테넌트 컬렉션의 샤드 수.
[^weaviate-replication]: [Weaviate — Replication Architecture](https://docs.weaviate.io/weaviate/concepts/replication-architecture). 2026-12-17 조회. 복제 3개·샤드 3개의 예.
[^weaviate-datatypes]: [Weaviate — Property data types](https://docs.weaviate.io/weaviate/config-refs/datatypes). 2026-12-17 조회. v1.19부터 권장하지 않는 `string`과 대체 타입 `text`.
[^weaviate-multitenancy]: [Weaviate — Multi-tenancy operations](https://docs.weaviate.io/weaviate/manage-collections/multi-tenancy). 2026-12-17 조회. 테넌트마다 별도 샤드, 데이터 격리.
