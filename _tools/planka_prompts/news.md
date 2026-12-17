# 작업 지시: Planka 카드 "$card_name" news 글

한국어로 응답한다. 이 워크트리는 teinam.github.io(Jekyll 블로그) 저장소의 새 워크트리이고, Planka 보드 teinam.github.io 의 카드가 To-Do 에 들어와 `_tools/planka_flow.py` 가 자동으로 맡긴 작업이다. rss_scout 가 만든 후보 카드다.

## 목표
아래 RSS 스카우트 후보로 news 글을 쓴다. 요약·점수는 자동 분류기 출력이라 근거가 아니다. 원 글을 찾아 1차 근거로 삼는다.

```
[$score점 · $kind] $title — $source, $published
$link
$reason
```

- 원 글이 말하는 사실(버전, 기능, 수치, 조건, 날짜)을 정확히 옮기고 "최대"·"프리뷰"·벤치마크 조건 같은 한정어를 지우지 않는다. 원 글에 없는 내용은 공식 문서·릴리스 노트로 확인될 때만 쓴다.
- 벤더 주장·벤치마크는 귀속("○○는 …라고 밝혔습니다")으로 분명히 한다.
- 원 글을 읽어 보니 news 글감이 아니라고 판단되면(마케팅·고객 사례 등) 글을 쓰지 말고 이유를 사용자에게 보고한다.

## 글 형식 (news)
- `category: news`, `permalink: /news/:title/`, `subcategory` 는 `new release` 또는 `security` 중 맞는 것(분류 "$kind" 는 참고만), `last_modified_at`, `image: /assets/img/og/<slug>.png`.
- 양식·문체 기준은 `_posts/` 의 가장 최근 `category: news` 글 두 편.
- 합니다체. 첫 문단 리드(누가·무엇을·언제, 한마디로 무엇인지), 바로 아래 `> **한눈에 보기**` 상자(굵은 라벨 불릿 4~6개, 각주 포함), 필요하면 `## 먼저 알아 둘 말` 불릿, 역피라미드, 평서문 소제목, 확인할 것 표, 맨 끝 짧은 개인 의견 절(첫 줄에 개인 의견임을 밝힘, 의견 안의 사실도 출처 필요).
- 메모리 notes-category-news-style 을 따른다.

## 순서
news 글은 tech-writer 를 건너뛴다: 원문 확인·초안 → 사실 감사 → 포스트 설치(기준선 먼저) → humanize-korean 윤문 → (흐름·구조 설명이 필요하면) archify 다이어그램 → 로컬 서버 검증.

$common
