# 작업 지시: Planka 카드 "$card_name"

한국어로 응답한다. 이 워크트리는 teinam.github.io(Jekyll 블로그) 저장소의 새 워크트리이고, Planka 보드 teinam.github.io 의 카드가 To-Do 에 들어와 `_tools/planka_flow.py` 가 자동으로 맡긴 작업이다. **사용자가 직접 만든 카드**라서 카드 제목과 본문이 곧 사용자의 요청이다.

## 카드 내용
제목: $card_name

본문(카드 설명 그대로):

<<<카드 본문 시작>>>
$description
<<<카드 본문 끝>>>

## 목표
- 카드 본문을 끝까지 읽고 무엇을 쓰라는 요청인지, 근거로 쓸 자료(링크·저장소·문서)가 무엇인지, 원하는 범위·관점이 무엇인지 정리한 뒤 시작한다. 본문에 적힌 지시가 아래 기본값과 다르면 본문을 따른다(단 정확성·감사·커밋 전 확인 규칙은 그대로).
- 본문에 링크·저장소·파일이 있으면 그것을 1차 근거로 삼는다. 없는 사실은 공식 문서로 확인될 때만 쓴다.
- 요청이 모호해서 카테고리나 범위를 정할 수 없으면 쓰기 전에 사용자에게 묻는다.

## 카테고리 고르기
본문에 카테고리를 적었으면 그대로 따른다. 없으면 내용으로 고른다.

| 카테고리 | 이럴 때 | front matter |
| --- | --- | --- |
| writing | 기술 개념·도구·실측을 설명하는 기술 블로그 글 | `category` 는 기존 글이 쓰는 값 중 맞는 것(mongodb, mysql, postgresql, redis, database, ai/ml, rust 등). permalink 는 기본값(`/writing/:title/`)이라 적지 않는다 |
| products | 사용자가 직접 만든 서비스·앱·도구·게임 소개 | `category: products`, `subcategory`(예: 개발 도구), `permalink: /products/:title/` |
| news | 특정 시점의 발표·릴리스·보안 이슈 소식 | `category: news`, `subcategory`(`new release`·`security`), `permalink: /news/:title/` |

- 공통: `last_modified_at`, `image: /assets/img/og/<slug>.png`.
- 양식·문체 기준은 고른 카테고리의 가장 최근 글 두 편(메모리 posts-follow-previous-post-style).
- writing: 메모리 posts-written-for-junior-developers(개념 절·용어 표·첫 등장 풀이·계산 가능한 작은 예제), posts-use-archify-diagrams.
- products: 메모리 products-thumbnails-and-video, github-release-asset-names-differ. 제품 저장소·릴리스를 근거로 기능·설치 방법을 확인한다.
- news: 메모리 notes-category-news-style(리드, 한눈에 보기 상자, 역피라미드, 의견 절).

## 순서
- writing·products: 메모리 post-writing-pipeline-order 그대로 — 초안 → 사실 감사 → 포스트 설치(기준선 먼저) → tech-writer 윤문 → humanize-korean 윤문 → archify 다이어그램 → 로컬 서버 검증.
- news: tech-writer 를 건너뛰고 나머지는 같다.
- 시작할 때 고른 카테고리와 그 이유를 한 줄로 사용자에게 알린다.

$common
