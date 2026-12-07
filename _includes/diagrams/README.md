# 다이어그램

`*.lifecycle.json` 같은 소스와 렌더된 `*.svg` 를 같이 둔다. `_includes/` 는 Jekyll 이
출력하지 않으므로 소스를 넣어도 사이트에 노출되지 않는다.

그림마다 그린 archify 버전이 다르다. 대부분 2.17 이고 최근 그림은 설치본(3.x)이다. 2.17 로 그린 그림은
`render.json` 에 `"archify": "2.17"` 로 적혀 있다.

## 다시 렌더하기

```bash
ARCHIFY=~/.claude/skills/archify
SPEC=_includes/diagrams/xa-states.lifecycle.json
OUT=_workspace/diagrams/xa-states.html

# 1. 검증 — showcase 는 검사 9개 전부 통과 + 오류 0 + 경고 0 이어야 한다
node $ARCHIFY/bin/archify.mjs validate lifecycle $SPEC --quality showcase --json

# 2. 최종 승인 — 사양·산출물의 sha256 과 바이트 수를 리시트로 남긴다
node $ARCHIFY/bin/archify.mjs deliver lifecycle $SPEC $OUT --quality showcase --json

# 3. 브라우저 증거 — 1440×900 부터 2048×1320 까지 담김·가독성 측정 + 스크린샷
node $ARCHIFY/bin/archify.mjs visual-check $OUT --json
```

`deliver` 가 0 이 아니면 성공이 아니다. `visual-check` 는 기계 측정이고, 보기 좋은지는
스크린샷(`*.visual-check.*.png`)을 사람이 봐야 한다.

### 본문 폭(980px)에 맞춘 간격

다이어그램은 글자·상자 크기는 그대로 두고 캔버스를 980px 로 맞춰 간격을 넓혔다. 본문 칼럼은
1680px 이상 화면에서 992px 이다. 간격을 넓힌 방법은 유형마다 다르다.

| 유형 | 넓힌 곳 |
|---|---|
| workflow·dataflow | `render.json` 의 `pitch`. archify 가 열 간격(120)·단계 간격(215)을 상수로 두어 사양으로는 못 바꾼다 |
| architecture(grid) | 사양의 `layout.gapX` |
| architecture(`pos` 좌표) | 사양의 `pos` x 좌표 (상자 `size` 는 그대로) |
| sequence | 사양의 `meta.viewBox` 폭 980 + `column_fit: "spread"`, `render.json` 의 `box` 로 참가자 상자 폭 고정 |

sequence 의 `spread` 는 viewBox 폭에 맞춰 참가자 상자까지 키운다(86 → 190px). 그래서 원래 상자 폭을 `box` 로
고정해 열 간격만 벌어지게 한다.

다시 렌더는 아래 스크립트로 한다. `render.json` 에 적힌 버전의 archify 를 임시 폴더에 복사해 `pitch`·`box` 를
환경 변수로 받게 고친 뒤 렌더하고 SVG 를 떼어 낸다. 끝나면 '가운데 맞추기' 를 돌린다.

```bash
python3 _tools/render_diagrams.py vmeta-filter-timing vrel-grouping
```

**2.17 그림을 설치본으로 다시 그리지 않는다.** 3.x 는 글자 크기 규칙이 달라 같은 사양으로도 글자가 8 → 8.5px,
9 → 9.3px 처럼 바뀌고 14px 글자가 새로 생긴다. 2.17 은 `~/.claude/skill-backups/archify-2.17.0-dev.1` 에
있다. 스크립트는 새 SVG 의 글자·상자 크기가 이전 SVG 와 다르면 ★ 경고를 낸다.

새 그림의 간격 값은 렌더해 본 캔버스 폭이 980 이 되도록 고른다. 3.x 의 workflow 는 캔버스가 넓어질수록 작은
글자(sublabel)를 키우고 상자를 넓히므로, 글자·상자가 그대로인 가장 넓은 값에서 멈춘다. 그래서
`vmeta-filter-timing` 은 930px, `vrel-three-ways` 는 945px 이다. `aurora-bluegreen-old-blue`·
`aurora-failover-recovery-paths` 는 아래쪽 면을 지정한 화살표가 있어 간격을 넓히면 검사에 걸려 원래 폭이다.

## SVG 떼어내기

`$OUT` 에서 **가장 큰** `<svg>…</svg>` 를 골라 `xa-states.svg` 로 덮어쓴다. 뷰어 아이콘
SVG 가 여러 개 섞여 있어 첫 번째를 집으면 안 된다. 그리고 세 가지를 처리한다.

1. **`id` 에 접두어를 붙인다.** archify 는 `arrowhead`·`grid`·`node-active` 같은 고정 id 를
   쓴다. 한 페이지에 다이어그램이 둘 이상 오면 충돌해 화살촉이 엉킨다. `id="x"` 와
   `url(#x)` 를 같이 바꿔야 한다.
2. **`font-family` 속성을 지운다.** archify 는 자기 mono 글꼴을 루트에 박는다. 지우면
   `main.css` 의 `.diagram svg { font-family: var(--mono) }` 가 사이트 글꼴을 준다.
3. **`>Legend<` 를 `>범례<` 로 바꾼다.** 렌더러가 찍는 유일한 영어 UI 문자열이다.
   `meta.locale` 은 `en` 과 `zh-CN` 만 지원해서 한국어로는 지정할 수 없다. 범례 **항목**은
   `meta.legend.entries.<kind>.label` 로 한국어를 줄 수 있으므로 사양에서 처리한다.

## 손대지 말 것

- **SVG 안의 색을 직접 칠하지 않는다.** archify 는 색을 CSS 변수로만 칠하고,
  `main.css` 의 `.diagram` 블록이 그 변수를 사이트 변수(`--ink`·`--accent`·`--warn-*`)에
  이어 준다. 그래서 사이트의 다크 모드 토글이 다이어그램까지 그대로 끌고 간다.
  직접 칠하면 그 연결이 끊긴다.
- **클래스 정의를 SVG 안에 넣지 않는다.** archify 는 `.c-mask`·`.t-primary`·`.semantic-sigil`
  같은 정의를 생성 HTML 의 `<head>` 에 둔다. SVG 만 떼어 오면 정의가 따라오지 않아 전부
  기본 검정이 된다. 그래서 `main.css` 로 옮겨 두었다. **버전을 올리면 새 클래스가 생기는지
  반드시 확인한다** — 2.10 → 2.17 에서 `semantic-sigil`·`sigil-fill`·`s-*`·`a-dashed`·
  `t-messagebus` 9종이 새로 생겼다.
- **`meta.viewBox` 를 좁히지 않는다.** 폭을 줄이면 종횡비가 세로로 길어져 표준 뷰어가
  1440×900 에서 넘치고 `visual-check` 가 실패한다. 반대로 본문 칼럼(672px)에서는 폭이
  넓을수록 글자가 작아진다. **980×566 이 양쪽을 만족하는 값**이라 찾은 것이다.

## 가운데 맞추기

SVG 를 떼어 낸 뒤 `jekyll serve` 를 띄운 상태에서 한 번 돌린다. 실제 페이지에서 그림의 bbox 를 재서
viewBox x 만 옮긴다 — 폭과 표시 크기는 바뀌지 않는다. 다시 돌려도 결과가 같다.

```bash
node _tools/center_diagrams.mjs            # 기본 http://127.0.0.1:4123
```

표시 크기는 `diagram.html` 이 viewBox 폭을 `--vbw` 로 넘기고 `main.css` 가 그 폭까지만 키운다.
viewBox 가 본문 칼럼보다 좁은 그림은 원래 크기로 가운데에 놓인다.

## 알려진 제약

- lifecycle 은 밴드 3개를 항상 그린다. 상태가 없는 밴드도 라벨과 구분선이 나온다.
  선언하지 않은 레인은 **영어 기본 라벨**(`Outcomes` 등)을 쓰므로, 비어 있어도 레인을
  선언해 한국어 라벨을 줘야 한다.
- `cards` 는 SVG 밖 HTML 로 렌더되어 추출본에 들어오지 않는다. 표준 뷰어에서만 보이고,
  1440×900 담김을 깨뜨리기도 한다. 내용이 본문 산문과 겹치면 넣지 않는다.
- `states[].tag` 는 박스 안 세 번째 줄에 텍스트로 찍힌다. 2.17 이 추가한 타입별 기호
  (semantic sigil)는 그와 별개로 박스 오른쪽 위에 들어간다 — tag 를 대체하지 않는다.
- viewBox 가 콘텐츠보다 넓으면 그림이 왼쪽에 몰린다. viewBox 를 좁히면 표준 뷰어가 깨지므로
  (위 참조) 폭은 그대로 두고 아래 '가운데 맞추기' 로 좌우 여백만 나눈다.
