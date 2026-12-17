---
date: 2026-12-17 09:40:00 +0900
title: "DuckDB, 로컬 AI와 SQL 편집기를 한 창에 묶은 데스크톱 앱 dux 프리뷰 공개"
category: news
subcategory: new release
excerpt: "DuckDB가 12월 16일 macOS·Windows용 데스크톱 앱 dux를 프리뷰로 공개했습니다. 노트북에서 도는 언어 모델에 자연어로 묻고 답을 DuckDB 쿼리로 받는 Ask, 입력하는 동안 결과를 보여 주는 SQL 편집기, DuckDB 명령줄 클라이언트가 한 창의 세 모드입니다. 모델이 쓰는 쿼리는 읽기 전용 트랜잭션에서 돌고 데이터를 바꾸는 문장은 제안만 합니다. 무엇이 들어 있고 무엇이 필요한지, 블로그 글과 README가 다르게 적은 메모리 조건까지 정리합니다."
last_modified_at: 2026-12-17 09:40:00 +0900
permalink: /news/:title/
image: /assets/img/og/duckdb-dux-preview.png
---

DuckDB가 12월 16일 블로그에 새 데스크톱 앱 dux의 프리뷰를 공개했습니다.[^blog] 한마디로 **DuckDB와 노트북에서 도는 언어 모델을 하나로 묶은 macOS·Windows 앱**입니다. 데이터 파일을 창에 끌어다 놓고 자연어로 물으면 모델이 DuckDB 쿼리를 써서 답합니다. 같은 창에서 SQL 편집기와 DuckDB 명령줄 클라이언트도 쓸 수 있습니다.[^readme] 이름은 DuckDB User eXperience의 줄임말이고 "ducks"로 읽습니다.[^blog] 소스는 GitHub에 MIT 라이선스로 공개돼 있고 이 글을 쓰는 시점의 최신 릴리스는 UTC 기준 12월 16일(한국 시간 17일 새벽)에 나온 0.4.1입니다.[^readme][^rel]

> **한눈에 보기**
>
> - **무엇인가**: DuckDB와 로컬 언어 모델을 묶은 macOS·Windows용 네이티브 앱입니다. 한 창에 Ask(자연어 질문), SQL(편집기), Terminal(DuckDB 명령줄 클라이언트) 세 모드가 있습니다.[^blog][^readme]
> - **데이터가 어디로 가나**: README는 데이터·질문·답이 컴퓨터 밖으로 나가지 않고 텔레메트리(사용 통계 수집)·계정·로그인이 없다고 적습니다. 모델 내려받기, 업데이트 확인·설치, 확장 설치, 원격 파일 쿼리, 도움말의 문서 열기는 네트워크를 씁니다.[^readme]
> - **모델이 할 수 있는 일**: 모델의 쿼리는 행 수·시간 한도가 걸린 읽기 전용 트랜잭션에서 돕니다. 데이터를 바꾸는 문장은 제안만 하고 사용자가 Run This를 눌러야 실행됩니다.[^readme]
> - **무엇이 필요한가**: 블로그 글은 가장 작은 모델(Qwen 3.5 4B)이 RAM 8GB 노트북에서 무난히 돈다고 적었습니다.[^blog] 현재 README는 메모리 16GB 미만 컴퓨터에는 모델을 제안하지 않는다고 적습니다. 이때도 SQL 편집기와 터미널은 그대로 씁니다.[^readme]
> - **아직 프리뷰입니다**: 릴리스마다 바뀔 수 있다고 README가 밝혔습니다. Windows판은 0.4.0에서 처음 나왔고 Mac판 기능 일부가 아직 없습니다.[^readme][^rel]

이 글은 DuckDB 블로그의 12월 16일 dux 소개 글과 2025년 3월 12일 DuckDB UI 소개 글, GitHub `duckdb/dux` 저장소의 README와 0.4.1 릴리스 노트를 2026년 12월 17일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **로컬 언어 모델**: 클라우드 서비스에 요청을 보내지 않고 내 컴퓨터에서 직접 돌리는 대규모 언어 모델(LLM)입니다. dux는 llama.cpp(언어 모델을 내 컴퓨터에서 돌리는 오픈 소스 실행기)로 Qwen 3.5 모델을 돌립니다.[^blog] 모델 이름의 4B·9B는 매개변수가 약 40억·90억 개라는 뜻이고 대체로 클수록 메모리를 많이 씁니다.
- **GGUF**: llama.cpp가 읽는 모델 파일 형식입니다. dux는 이미 가진 GGUF 파일을 내려받는 대신 가져올(import) 수 있습니다.[^readme]
- **루프백 주소(127.0.0.1)**: 같은 컴퓨터 안에서만 닿는 네트워크 주소입니다. 이 주소에서만 요청을 받는 프로그램에는 다른 컴퓨터가 접속할 수 없습니다.
- **읽기 전용 트랜잭션**: 데이터베이스를 읽기만 하고 바꾸지는 못하게 묶은 트랜잭션입니다. 그 안에서 테이블을 만들거나 행을 고치는 문장은 오류로 거부됩니다.
- **Quick Look**: macOS Finder에서 파일을 고르고 스페이스 바를 누르면 열리는 미리보기 기능입니다.

## 자연어로 묻고 DuckDB 쿼리로 답을 받는다

Ask 모드에서는 파일이나 폴더를 시작 화면에 끌어다 놓습니다. README에 따르면 CSV, Parquet, JSON, Excel 파일과 압축 파일, DuckDB 데이터베이스를 읽을 수 있고 앱이 받은 파일을 살펴 무엇이 들어 있는지 먼저 알려 줍니다. 데이터가 없으면 앱에 들어 있는 Palmer penguins 표본으로 시작할 수 있습니다.[^readme]

질문을 입력하면 모델이 DuckDB 쿼리를 쓰고 앱이 그 쿼리를 실행합니다. 답에는 근거가 된 결과 테이블과 거친 단계가 각 단계의 SQL과 함께 붙습니다. 차트를 그려 달라고 하면 답에 차트가 들어갑니다.[^readme] 블로그 글은 로컬 AI가 DuckDB와만 상호작용하며 SQL 쿼리를 만들고 파일을 살펴 요약한다고 설명했고 차트는 dux 자체의 VegaLite 렌더러로 그린다고 밝혔습니다.[^blog] 후속 질문은 앞의 대화를 이어받습니다. "세미콜론으로 구분한 CSV는 어떻게 읽나요?" 같은 DuckDB 사용법 질문에는 앱 안에 든 DuckDB 문서 사본을 찾아 답합니다.[^readme]

모델에는 쓰기 권한이 없습니다. 모델이 쓴 쿼리는 행 수와 시간에 한도가 걸린 읽기 전용 트랜잭션에서 돕니다. 새 테이블이나 디스크에 쓰는 파일처럼 데이터를 바꾸는 요청에는 "dux proposes a change. Nothing has been run."이라는 문구와 함께 문장을 제안만 하고 사용자가 Run This를 누를 때만 실행합니다.[^readme]

{% include diagram.html src="duckdb-dux-ask-flow.svg" caption="Ask 모드에서 질문이 쿼리와 답이 되는 경로" %}

README는 모델이 작고 로컬에서 돌며 실수를 한다고 적었습니다. 그래서 답마다 실행한 쿼리를 보여 주고 결과의 SQL 버튼으로 그 문장을 확인할 수 있게 했습니다.[^readme]

## 모델은 앱 안의 별도 프로세스에서 돈다

README가 설명하는 구조는 이렇습니다. 모델은 디스크에 있는 파일이고 앱에 속한 도우미(helper) 프로세스에서 돕니다. 이 프로세스는 루프백 주소(127.0.0.1)에서만 요청을 받고 포트는 시작할 때마다 시스템이 고릅니다. 요청마다 시작할 때 새로 만든 키가 있어야 하고 무언가를 내려받는 기능은 빼고 빌드했습니다.[^readme] 블로그 글은 macOS에서는 Metal을, Windows에서는 Vulkan(둘 다 그래픽 처리 장치(GPU)를 쓰는 API)을 써서 맞는 하드웨어에서 로컬 모델을 적당히 빠르게 돌린다고 밝혔습니다.[^blog]

네트워크를 쓰는 경우도 README가 표로 밝혔습니다.[^readme]

| 무엇 | 언제 | 어디로 |
| --- | --- | --- |
| 모델 파일 | 모델 목록에서 Download를 누를 때(멈춘 내려받기를 이어 받을 때도) | `huggingface.co`와 그곳이 넘겨 주는 저장 호스트. 파일은 알려진 SHA-256 값과 대조 |
| 업데이트 확인 | 앱이 열려 있는 동안 하루 한 번쯤, 또는 직접 확인할 때(설정에서 자동 확인을 끌 수 있음). PATH에 `duckdb`를 더했다면 터미널에서 쓸 때도 24시간에 한 번까지 확인 | `github.com`의 `duckdb/dux` 업데이트 피드(GitHub 파일 호스트로 넘어감) |
| DuckDB 확장 | 확장을 설치할 때, 또는 Excel 파일 읽기처럼 쿼리에 아직 설치되지 않은 핵심 확장이 필요할 때(자동 설치는 설정에서 끌 수 있음) | DuckDB 확장 저장소 |
| 원격 데이터 | 쿼리가 `https://`, `s3://` 같은 원격 파일이나 데이터베이스를 가리킬 때 | 쿼리에 적힌 곳 |
| 문서 | 도움말 메뉴에서 DuckDB Documentation이나 The Command Line Client를 고를 때 | 브라우저가 `duckdb.org`를 엶 |

원격 데이터에는 모델이 쓴 쿼리도 들어갑니다. 질문이 원격 파일에 관한 것이면 모델의 쿼리도 그 주소로 요청을 보냅니다. 설정의 "Preview remote files while typing"을 "Ask first"나 "Off"로 바꾸면 모델의 쿼리에도 똑같이 적용됩니다.[^readme] 업데이트는 사용자가 동의할 때만 설치하고 앱 안의 키로 서명된 것만 받아들입니다.[^readme]

## SQL 편집기는 입력하는 동안 결과를 보여 준다

두 번째 모드는 쿼리 탭이 있는 SQL 편집기입니다. 블로그 글은 입력하는 동안 쿼리가 이미 실행되는 instant SQL execution을 내세웠습니다. 입력하는 동안 SQL 서식을 자동으로 맞춰 주고 DuckDB의 새 파서로 자동 완성을 한다고 밝혔습니다.[^blog] README에서 instant SQL execution에 해당하는 기능은 Live Preview(⇧⌘L)입니다. README는 이 미리보기가 읽기만 하며 아무것도 바꾸지 않는다고 적습니다.[^readme]

README는 그 밖에 이런 편집기 기능도 소개했습니다. 앞의 세 가지는 블로그 글에도 나옵니다.[^readme][^blog]

- 결과 열마다 통계를 보여 주는 Column Explorer(⌘I)
- 결과와 실행 프로필을 오가는 Results | Execution 스위치. 실제 실행에서 연산자별 시간과 행 수를 보여 줍니다
- GEOMETRY 값은 셀 안에 모양을 작게 그려 보여 줍니다. 누르면 그 행 아래 지도에 모양이 뜨고 지도는 앱에 들어 있어 아무것도 밖으로 보내지 않습니다
- 결과 셀과 행을 텍스트, CSV, Markdown, SQL로 복사
- 사이드바에서 창의 데이터베이스·스키마·테이블·뷰 보기, Attach Database…로 다른 DuckDB 데이터베이스 파일을 현재 창에 붙이기

Ask 대화에 넣은 파일은 SQL 편집기 사이드바의 `files` 데이터베이스에 뷰로 나타납니다. 그래서 어느 쿼리 탭에서든 `FROM files.<이름>`으로 읽을 수 있고 이때 원본 파일에는 아무것도 쓰지 않습니다.[^readme]

## 터미널 모드는 공식 DuckDB 명령줄 클라이언트다

세 번째 모드는 앱 안의 터미널에서 공식 DuckDB 명령줄 클라이언트를 바꾸지 않고 그대로 돌립니다.[^readme] 설정의 "Add to PATH"를 켜면 어느 터미널에서든 `duckdb`를 입력해 앱 안의 DuckDB를 실행할 수 있습니다. 이를 위해 앱은 사용자에게 물은 뒤 셸 시작 파일에 표시를 붙인 몇 줄을 더하고 그 줄을 지우면 원래대로 돌아갑니다.[^readme] 블로그 글은 이 앱이 처음에는 DuckDB 명령줄 버전을 더 쉽게 설치하는 방법을 고민하다가 시작됐다고 밝혔습니다.[^blog]

0.4.1 릴리스 노트에 따르면 dux 0.4.1에는 DuckDB 2.0.1이 들어 있습니다.[^rel]

## Mac에서는 Finder에서 데이터 파일을 미리 본다

Mac판은 Quick Look 플러그인을 함께 설치합니다. Finder에서 Parquet 파일을 고르고 스페이스 바를 누르면 처음 1,000행이 열 이름·타입·전체 행 수와 함께 표로 나옵니다. DuckDB 데이터베이스(`.duckdb`, `.ddb`, `.db`)와 SQLite 데이터베이스(`.sqlite`, `.sqlite3`, `.db3`, `.db`)는 테이블과 뷰 목록, 행 수, 고른 테이블의 열과 처음 100행을 보여 줍니다.[^readme][^blog] README는 이 미리보기가 시스템 샌드박스 안에서 돌아 보여 주는 파일만 읽을 수 있고 네트워크에 접근할 수 없다고 적습니다.[^readme]

## 모델 크기와 메모리 조건은 README 쪽이 더 자세하다

블로그 글은 자원을 많이 먹는 쪽이 DuckDB가 아니라 로컬 AI라고 설명했습니다. SQL 편집기와 터미널은 거의 어떤 노트북에서도 잘 돌고 로컬 AI를 쾌적하게 쓰려면 어떤 식으로든 하드웨어 가속이 있어야 한다는 것입니다. RAM도 필요하다며 가장 작은 모델(Qwen 3.5 4B)은 내려받기 2.7GB로 RAM 8GB 노트북에서 무난히 돌고 가장 큰 모델(35B-A3B)은 RAM 24GB 이상을 원한다고 적었습니다. 대체로 큰 모델일수록 쿼리를 더 잘 쓰고 정리되지 않은 질문도 더 잘 다루며 작은 모델은 더 빨리 답한다고 했습니다.[^blog]

README가 적은 앱의 동작은 조금 다릅니다. 모델 파일은 앱 내려받기에 들어 있지 않고 앱은 그 컴퓨터에서 얼마나 빨리 답할지를 보고 모델을 제안합니다.[^readme]

| 컴퓨터 | 제안하는 모델(내려받기 크기) |
| --- | --- |
| Apple silicon Mac, 메모리 16GB 이상 | Qwen3.5 9B(약 5.7GB) |
| Apple silicon Mac, 메모리 32GB 이상 | Qwen3.5 27B(16.7GB) |
| Apple silicon Mac, 메모리 48GB 이상 | Qwen3.5 35B-A3B(22GB) |
| 모델을 프로세서(CPU)에서 계산하는 컴퓨터(Windows판 등) | Qwen3.5 4B(2.7GB) |
| 메모리 16GB 미만 | 제안하지 않음 |

Apple silicon Mac에서는 그래픽 처리 장치가 모델 전체를 계산합니다. 32GB 이상 Mac도 목록에서 9B를 고를 수 있습니다. CPU에서 계산하는 경우 4B를 제안하는 이유는 그 환경에서 가장 빠르기 때문이고 대신 쿼리를 더 자주 틀린다고 README는 적었습니다. 더 큰 모델은 목록에 "Will be slow on this computer" 표시와 함께 나옵니다.[^readme] 필요한 메모리는 9B가 약 7.5GB, 더 큰 두 모델이 20.5GB와 24GB입니다.[^readme]

GPU 사용에 대해서도 두 문서의 설명이 다릅니다. 블로그 글은 Windows에서 Vulkan을 쓴다고 적었고[^blog] README는 Windows판을 모델을 프로세서에서 계산하는 예로 들었습니다.[^readme]

## 내려받기와 지원 환경

| 운영체제 | 파일 | 요구 사항 |
| --- | --- | --- |
| macOS | `dux.dmg` | macOS 13 이상, Apple silicon 또는 Intel |
| Windows x64 | `dux-windows-x64.msi` | Windows 11, AVX2를 지원하는 프로세서 |
| Windows ARM64 | `dux-windows-arm64.msi` | ARM용 Windows 11 |

위 표는 README 기준입니다.[^readme] Mac 앱과 디스크 이미지는 Stichting DuckDB Foundation의 Developer ID로 서명됐고 Apple의 공증(notarization)을 받았습니다. Windows 설치 파일은 관리자 권한 없이 현재 계정에 설치됩니다.[^readme] Windows판은 0.4.0에서 처음 나왔습니다. 0.4.1 릴리스 노트는 Extensions… 메뉴, 글꼴 설정, 데이터베이스를 읽기 전용으로 열기, File Explorer 미리보기 등을 Windows판에 아직 없는 기능으로 적었습니다.[^readme][^rel]

DuckDB는 앞으로 웹 버전, 더 다듬은 터미널 UI, 휴대폰 앱처럼 다른 플랫폼으로 dux를 넓힐 계획이라고 밝혔습니다.[^blog]

## 2025년의 브라우저 UI와는 다른 앱이다

DuckDB에는 이미 2025년 3월에 나온 로컬 UI가 있습니다. DuckDB 1.2.1부터 `ui` 확장으로 제공되고 `duckdb -ui`나 `CALL start_ui();`를 실행하면 확장이 없을 때 먼저 설치한 뒤 브라우저에 UI를 엽니다. DuckLabs와 MotherDuck이 함께 만들었습니다.[^ui] dux는 이와 달리 macOS·Windows에 따로 설치하는 네이티브 앱이고 대부분 Swift로 작성됐습니다.[^blog]

## 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 메모리 16GB 미만 노트북 사용자 | 현재 README 기준 모델을 제안하지 않음. SQL 편집기와 터미널은 그대로 씀[^readme] |
| Windows에서 Ask를 쓰려는 사용자 | README는 Windows판을 모델을 CPU에서 계산하는 예로 들고 4B를 제안함(메모리 16GB 미만이면 제안 없음). 4B는 그 환경에서 가장 빠르지만 쿼리를 더 자주 틀림. 블로그 글은 Windows에서 Vulkan을 쓴다고 적음[^readme][^blog] |
| 민감한 데이터를 다루는 팀 | 모델 내려받기, 업데이트 확인·설치, 확장 설치, 원격 파일 쿼리, 도움말의 문서 열기는 네트워크를 씀. 원격 파일 미리보기는 "Ask first"나 "Off"로 바꿀 수 있고 모델의 쿼리에도 적용됨[^readme] |
| 터미널에서 `duckdb`를 이미 쓰는 사용자 | "Add to PATH"를 켜면 셸 시작 파일에 줄이 더해지고 `duckdb`가 앱 안의 DuckDB(0.4.1 기준 2.0.1)를 실행함. 터미널에서 `duckdb`를 쓰면 앱이 업데이트를 확인함(24시간에 한 번까지)[^readme][^rel] |
| 업무에 들이려는 팀 | 프리뷰라 릴리스마다 바뀔 수 있음. 답마다 실행한 쿼리가 붙어 있어 확인할 수 있음[^readme] |

## 생각: 모델 성능보다 권한 경계가 먼저 보인다

여기서부터는 개인적인 생각입니다.

dux에서 눈에 띄는 것은 모델 성능보다 모델에 준 권한의 범위입니다. 모델의 쿼리는 읽기 전용 트랜잭션에 행 수·시간 한도까지 걸려 있고, 데이터를 바꾸는 문장은 사람이 눌러야 돌며, 모델을 돌리는 프로세스는 루프백 주소에서만 요청을 받습니다.[^readme] 데이터 분석을 맡기는 AI 도구를 고를 때 "얼마나 똑똑한가"만큼 "무엇을 못 하게 막아 두었나"를 봐야 한다고 생각하는데, dux는 그 답을 README의 개인정보·보안 절에 목록과 표로 적어 두었습니다.

다만 이 앱을 처음 깔아 볼 독자라면 블로그 글의 8GB 문장보다 README의 모델 제안 기준을 따르는 편이 낫다고 봅니다. 현재 README는 메모리 16GB 미만 컴퓨터에 모델을 제안하지 않는다고 적었기 때문입니다.[^readme] README 스스로 작은 모델이 틀린다고 밝힌 만큼,[^readme] 저는 Ask를 답을 받는 도구보다 쿼리 초안을 받는 도구로 쓰고 답에 붙은 SQL을 한 번씩 읽어 보겠습니다.

## 참고 자료

[^blog]: [The dux Local User Interface for DuckDB (Preview) — DuckDB Blog](https://duckdb.org/2026/12/16/dux-preview.html). 2026-12-16 게시, Hannes Mühleisen. dux 소개, 세 모드, llama.cpp와 Qwen 3.5, Metal·Vulkan, 모델 크기와 RAM, 내려받기 링크, 향후 계획.
[^readme]: [duckdb/dux README — GitHub](https://github.com/duckdb/dux). 2026-12-17 조회. 지원 환경, 모델 제안 기준, Ask·SQL·Terminal 기능, 개인정보와 보안, 네트워크 사용 표, Quick Look, MIT 라이선스.
[^rel]: [dux 0.4.1 — GitHub Releases](https://github.com/duckdb/dux/releases/tag/v0.4.1). 2026-12-16 15:22 UTC 게시. 포함된 DuckDB 버전(2.0.1), Windows판에 아직 없는 기능.
[^ui]: [The DuckDB Local UI — DuckDB Blog](https://duckdb.org/2025/03/12/duckdb-ui.html). 2025-03-12 게시. `ui` 확장, DuckDB 1.2.1부터 제공, DuckLabs·MotherDuck 협업.
