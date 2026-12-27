---
date: 2026-12-28 01:35:49 +0900
title: "Claude Code와 Kiro에 내 작업 규칙을 입히는 AI 코딩 하네스 두 가지"
category: products
subcategory: 개발 도구
excerpt: "AI 코딩 도구에 스킬, 에이전트, 규칙, 훅을 골라 설치하는 하네스 두 가지를 소개합니다. Claude Code용 my_harness_for_claude_code와 Kiro용 kiro-with-harness가 무엇을 설치하고 어떻게 다른지, 훅을 두 개만 둔 이유, 모델별로 리뷰 정확도와 비용을 재 본 결과, 설치 전에 알아 둘 점을 정리합니다."
last_modified_at: 2026-12-28
permalink: /products/:title/
thumbnail: /assets/img/ai-coding-harness/kiro-poster.webp
thumbnail_position: top
image: /assets/img/og/ai-coding-harness.png
---

AI 코딩 도구는 처음 켜면 내 작업 방식을 모릅니다. 어떤 기술 스택을 쓰는지, `main`에 바로 푸시해도 되는지, 리뷰는 누가 하는지 매번 설명해야 합니다. 이런 설명을 미리 만들어 도구에 설치해 두는 묶음을 하네스(harness)라고 부릅니다. 이 글에서는 제가 만들어 쓰는 하네스 두 가지를 소개합니다.

- [my_harness_for_claude_code](https://github.com/TeiNam/my_harness_for_claude_code): Anthropic의 터미널 코딩 에이전트 Claude Code용
- [kiro-with-harness](https://github.com/TeiNam/kiro-with-harness): AWS의 AI IDE이자 명령줄 에이전트인 Kiro용

둘 다 MIT 라이선스로 공개했습니다. 이 글은 2026년 12월 26일 기준 Claude Code용 0.56.0과 Kiro용 8.1.0을 다룹니다.

## 하네스에는 무엇이 들어 있나요

| 종류 | 하는 일 |
|---|---|
| 스킬 | 특정 작업의 방법과 주의점을 적은 문서. 그 작업을 할 때 AI가 읽습니다 |
| 에이전트 | 조사, 리뷰, 번역처럼 한 가지 일을 맡는 보조 AI의 설정 |
| 규칙 | 코딩 스타일, git 사용법, 보안처럼 늘 지킬 내용. Kiro에서는 스티어링이라고 부릅니다 |
| 훅 | 파일 쓰기, 명령 실행, 보조 AI 시작 같은 시점에 자동으로 도는 스크립트 |

전부 설치하지는 않습니다. 설치기에서 내가 하는 일을 고르면 거기에 맞는 것만 들어갑니다. 아래 표는 빈 폴더에 직접 설치해 본 결과입니다.

| 하네스 | 고른 것 | 설치된 것 |
|---|---|---|
| Claude Code용 | 프론트엔드, Python | 스킬 61개 가운데 31개와 에이전트, 커맨드, 규칙 |
| Kiro용(CLI) | 프론트엔드 | 파일 40개. 에이전트 6개, 스킬 7개, 훅, 규칙 |

Claude Code용은 공통 항목과 글쓰기, 기술 문서 스킬이 고르지 않아도 함께 설치됩니다.

아래 영상은 Claude Code용 설치 메뉴입니다. 개발과 데이터 작업을 고르면 필요한 것만 설치되고, 마지막에 설치 상태를 확인합니다.

<video class="post-video" src="/assets/img/ai-coding-harness/claude-code.mp4" poster="/assets/img/ai-coding-harness/claude-code-poster.webp" width="960" height="560" autoplay muted loop playsinline controls aria-label="터미널에서 install.sh를 실행해 개발과 데이터 작업을 고르면 스킬과 규칙이 링크로 설치되고, check-drift가 불일치 0건을 보여 주는 화면. 소리는 없다"></video>

## 두 하네스는 이렇게 다릅니다

| | Claude Code용 | Kiro용 |
|---|---|---|
| 설치 방식 | 저장소 파일을 가리키는 심볼릭 링크. 저장소에서 고치면 바로 적용 | 파일 복사. 고친 뒤 설치기를 다시 실행 |
| 설치 위치 | `~/.claude` | CLI는 `~/.kiro`, IDE는 프로젝트의 `.kiro` |
| `main` 직접 푸시 | 훅을 설치하면 먼저 물어봄. 설정을 바꾸면 막음 | 막음 |
| 훅이 그 밖에 막는 것 | 커밋·푸시 검사를 건너뛰는 명령 | 시크릿이 들었거나 800줄이 넘는 파일 쓰기 |
| 다른 모델의 리뷰 | `/cross-review`가 Claude와 Codex에 따로 읽힘 | `peer-reviewer`가 Claude Code에, 옵션에 따라 Codex에도 물음 |

Claude Code용은 커맨드 중심입니다. `/plan`으로 계획을 세우고, 내가 승인하면 구현하고, `/cross-review`로 검토합니다.

{% include diagram.html src="claude-harness-flow.svg" caption="계획은 사람이 승인하고, 리뷰 지적은 고친 뒤 다시 검토합니다" %}

Kiro CLI용은 오케스트레이터가 중심입니다. 평소처럼 요청하면 오케스트레이터가 작은 수정은 직접 하고, 설계나 조사, 코드 정리, 번역은 전담 에이전트에게 맡기도록 했습니다. 다른 모델의 리뷰는 요청하거나 오케스트레이터가 필요하다고 볼 때만 합니다.

{% include diagram.html src="kiro-harness-flow.svg" caption="훅은 파일 쓰기와 푸시를 매번 검사하고, 리뷰는 필요할 때만 합니다" %}

## 훅은 두 개만 둡니다

훅은 AI가 하려는 일을 중간에 막을 수 있어서 많이 붙이고 싶어집니다. Claude Code용 하네스는 반대로 훅을 두 개까지 줄였습니다. 남은 것은 git 명령을 검사하는 훅과 서브에이전트에게 작업 범위를 알려 주는 훅입니다. 파일을 고칠 때마다 끼어드는 훅은 하나도 없습니다.

모델이 스스로 판단해 하려던 일을 훅이 매번 되돌리면, 서로 반대되는 지시가 쌓여 결과가 오히려 나빠진다고 보기 때문입니다. 그래서 새 훅은 두 가지를 모두 만족할 때만 넣습니다.

1. 막으려는 행동이 되돌리기 어렵거나, 다른 방법으로는 내용을 전달할 수 없습니다.
2. 규칙이나 커맨드로 적어 두었는데도 문제가 실제로 생겼습니다.

코드 품질 점검은 훅 대신 필요할 때 사람이 커맨드로 부릅니다. 훅은 실수를 잡는 장치라 마음먹으면 우회할 수 있습니다. 그래서 기본 브랜치는 GitHub 같은 저장소 설정에서도 보호해야 합니다.

## 비싼 모델이 늘 나은 것은 아니었습니다

두 하네스 모두 일의 종류에 따라 모델을 나눠 씁니다. 답의 형태가 정해진 일은 싼 모델에, 설계나 원인 분석처럼 답을 찾아야 하는 일은 비싼 모델에 맡깁니다.

이 배정이 맞는지 보려고 Kiro CLI 3.12.0에서 모델별로 코드 리뷰를 시켜 봤습니다. 리뷰 대상은 SQL 주입과 잘못된 권한 검사 같은 결함 5개를 일부러 심은 코드입니다. 아래 표는 2026년 12월 18일에 여러 번 실행한 평균이고, 전체 10개 조합 가운데 4개입니다.

| 모델과 추론 강도 | 찾은 결함 | 크레딧 | 시간 |
|---|---|---|---|
| Haiku 5.5, medium | 5/5 | 0.05 | 20초 |
| Sonnet 5.5, high | 5/5 | 0.67 | 19초 |
| Opus 5.5, high | 5/5 | 1.31 | 34초 |
| Opus 5.5, max | 5/5 | 7.39 | 244초 |

네 조합 모두 결함을 다 찾았고, 차이는 비용과 시간에서 났습니다. 같은 Opus 5.5라도 추론 강도를 `max`로 올리니 결과는 같은데 크레딧을 5배 넘게 썼습니다. 그래서 모델 배정은 그대로 두고, Opus와 Sonnet의 기본 강도만 `max`에서 `high`로 내렸습니다.

이 시험의 결함은 비교적 찾기 쉬웠고 과제 수도 적습니다. 더 어려운 문제에서도 모델 차이가 없다는 뜻은 아닙니다. 전체 결과와 방법은 [모델 라우팅 문서](https://github.com/TeiNam/kiro-with-harness/blob/main/docs/kr/model-routing.md)에 있습니다.

## 설치

### Claude Code용

Node.js 22 이상과 Claude Code가 필요하고, `~/.claude` 폴더가 이미 있어야 합니다.

```bash
git clone https://github.com/TeiNam/my_harness_for_claude_code.git
cd my_harness_for_claude_code
./install.sh
npm run check-drift
```

메뉴에서 `space`로 고르고 `enter`로 넘어갑니다. `check-drift`가 `No drift`를 보여 주면 설치된 것이고, 새 세션부터 적용됩니다. 훅은 설치 중에 따로 물어보고, 기본값은 설치하지 않는 것입니다. 앞에서 설명한 git 검사를 쓰려면 `y`를 입력합니다. 제거는 `./install.sh --uninstall`입니다.

### Kiro용

Node.js 22.12 이상, `bash`, `python3`, Kiro가 필요합니다. 먼저 `--dry-run`으로 어떤 파일이 바뀌는지 봅니다.

```bash
git clone https://github.com/TeiNam/kiro-with-harness.git
cd kiro-with-harness
node install.js cli --dev=frontend --dry-run
node install.js cli --dev=frontend
kiro-cli settings chat.agentEngine v3
kiro-cli chat
```

Kiro IDE에서는 내 프로젝트 폴더로 이동해 `node /path/to/kiro-with-harness/install.js ide --dev=frontend`를 실행합니다.

<video class="post-video" src="/assets/img/ai-coding-harness/kiro.mp4" poster="/assets/img/ai-coding-harness/kiro-poster.webp" width="1080" height="620" autoplay muted loop playsinline controls aria-label="Kiro IDE용 하네스를 프로젝트에 설치하는 터미널 화면. 설치가 끝나면 에이전트, 훅, 스킬 목록과 설치 상태를 확인한다. 소리는 없다"></video>

## 설치하기 전에 알아 둘 점

- **한국어로 답합니다.** 저에게 맞춘 설정이라 Claude Code용과 Kiro CLI용은 따로 요청하지 않으면 AI가 한국어로 답하게 합니다. 설치 메뉴는 둘 다 한국어입니다.
- **Kiro용은 같은 이름의 파일을 백업 없이 덮어씁니다.** 직접 만든 설정이 있다면 CLI는 `~/.kiro`, IDE는 프로젝트의 `.kiro` 폴더를 먼저 복사해 둡니다. 다시 설치하면 설치된 파일을 직접 고친 내용도 사라집니다. IDE의 MCP 서버 설정(`mcp.json`)만은 합쳐서 남깁니다.
- **Kiro CLI용은 기본값도 바꿉니다.** 기본 에이전트와 기본 모델을 하네스의 것으로 지정합니다.
- **Claude Code용은 저장소 폴더를 옮기면 깨집니다.** 링크로 설치하기 때문입니다. 옮기거나 지우기 전에 먼저 제거합니다.
- **Codex 리뷰는 따로 준비해야 합니다.** Claude Code용 `/cross-review`의 Codex 쪽은 Codex CLI가 설치되고 로그인돼 있어야 돕니다. 없으면 Claude 혼자 리뷰합니다. Kiro용에서 Claude Code 없이 리뷰하려면 `--review-backend=kiro`를 고릅니다.
- **자주 바뀝니다.** 제가 쓰면서 계속 고치는 개인용 구성이라, 그대로 쓰기보다 포크해서 필요한 부분만 가져가는 쪽을 권합니다.

두 저장소 모두 많은 부분이 다른 공개 하네스에서 출발했습니다. Claude Code용의 외부 스킬은 각 폴더의 라이선스를 따릅니다. Kiro용의 MIT는 직접 만든 부분에만 적용되고, 가져온 스킬과 에이전트의 라이선스는 저장소의 `THIRD_PARTY_NOTICES.md`에 있습니다.

## 생각: 모델이 바뀔 때마다 하네스도 같이 바뀌었습니다

토큰을 아끼면서 일은 더 정확하고 빠르게 시키고 싶어서 하네스를 만들었습니다. Kiro를 먼저 썼고, 지금은 주로 Claude를 씁니다. 그래도 업무에서는 Kiro를 쓸 일이 많아서 하네스도 둘 다 만들어 계속 고쳐 쓰고 있습니다.

오래 쓰는 동안 새 모델이 나올 때마다 어떤 일을 어느 모델에 맡길지 다시 정하고, 스킬과 규칙도 최신 버전에 맞게 고쳤습니다. 그러면서 덜어 낸 것도 많습니다. Kiro용 스킬은 64개에서 38개로 줄였습니다. Kiro 기본 기능과 겹치거나 요즘 모델이 이미 해내는 일을 적어 둔 스킬을 뺐습니다. AI가 읽을 글이 줄면 토큰도 덜 듭니다.
