# rastalion.dev — Jekyll skin

GitHub Pages(Jekyll)에 그대로 올라가는 스킨입니다. 디자인 화면 01~04에 대응합니다.

## 설치

1. 리포지토리 이름을 `<username>.github.io`로 만들거나, 기존 리포에서 Settings → Pages → Source를 `Deploy from a branch` / `main` / `/ (root)`로 둡니다.
2. 이 폴더의 내용을 리포 루트에 복사합니다.
3. `_config.yml`의 `title`, `author`, `url`, `social`, `adsense` 값을 바꿉니다.
4. `git push` → 1~2분 후 배포됩니다.

로컬 미리보기 — macOS 기본 ruby(2.6)로는 `bundle install` 이 실패합니다. `.ruby-version` 과 같은 3.3.12 를 씁니다.

```bash
brew install ruby@3.3   # 없을 때만
echo 'export PATH="/opt/homebrew/opt/ruby@3.3/bin:/opt/homebrew/lib/ruby/gems/3.3.0/bin:$PATH"' >> ~/.zshrc
exec zsh

gem install bundler
bundle install
bundle exec jekyll serve            # http://127.0.0.1:4000
```

`--livereload` 를 붙이면 저장할 때마다 브라우저가 새로고침되고, `--drafts` 는 `_drafts/` 의 초안까지 같이 미리봅니다.

## 구조

| 경로 | 역할 |
| --- | --- |
| `_layouts/home.html` | 화면 01 — 홈 |
| `_layouts/post.html` | 화면 02 — 아티클 본문 (고정 TOC, 우측 레일) |
| `_layouts/archive.html` | 화면 03 — 글 목록 |
| `_layouts/docs.html` | 화면 04 — 문서 사이드바 레이아웃 |
| `_data/docs_nav.yml` | 문서 사이드바 트리 |
| `assets/css/main.css` | 토큰 + 라이트/다크 전체 스타일 |
| `assets/js/theme.js` | 다크모드 토글(로컬 저장), 목차 자동 생성·하이라이트, 코드 복사 |

## 글 쓰기

`_posts/2026-08-20-my-post.md`:

```markdown
---
layout: post
title: Postgres 17 의 스트리밍 복제 변경점
category: database
tags: [postgres, replication]
excerpt: 한 줄 요약. 홈·아카이브 카드에 그대로 쓰인다.
updated: 2026-08-24
---
```

`category` 는 아래 중 하나로 씁니다. `/writing/` 의 필터 버튼이 이 값에서 자동으로 생성되므로,
슬러그가 흔들리면 필터가 쪼개집니다.

| slug | 다루는 것 |
| --- | --- |
| `database` | 엔진에 매이지 않는 DB 주제 — 선택·모델링·벤치마크·직무 |
| `mysql` | MySQL·MariaDB |
| `postgresql` | PostgreSQL |
| `mongodb` | MongoDB |
| `redis` | Redis·Valkey |
| `etc` | DB 와 직접 관계없는 리눅스·인프라 일반 |
| `news` | 뉴스·이슈(보안 이슈·새 릴리스 등 시점 브리핑)만. `/writing/` 이 아니라 `/news/` 와 홈에 실리고, front matter 에 `permalink: /news/:title/` 와 `/news/` 필터에 쓰일 `subcategory`(`new release`·`security`)를 같이 적는다 |
| `products` | 직접 만들어 공개한 서비스·게임 소개. `/writing/` 이 아니라 `/products/` 와 홈에 실리고, front matter 에 `permalink: /products/:title/` 와 `subcategory`(예: `게임`)를 같이 적는다 |

필터 버튼 순서는 `_config.yml` 의 `category_order` 가 정합니다. 거기 없는 카테고리는 목록 뒤에
붙으므로, 새 카테고리를 만들면 필터에서 누락되지는 않지만 순서를 원하는 자리에 두려면
`category_order` 에도 넣어야 합니다.

문서 페이지는 `docs/` 폴더에 `layout: docs`로 둡니다.

## 애드센스

`_config.yml`의 `adsense.client`와 각 슬롯 ID를 채우면 본문 중간 / 사이드바 / 홈 리더보드 슬롯이 활성화됩니다. 비우면 슬롯이 렌더되지 않습니다.
