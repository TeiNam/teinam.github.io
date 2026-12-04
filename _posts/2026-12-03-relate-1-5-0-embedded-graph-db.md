---
date: 2026-12-03 00:30:00 +0900
title: "Neo4j의 임베디드 그래프 DB ‘relate’ 1.5.0, 서버 없이 에이전트가 Cypher로 질의"
category: news
subcategory: new release
excerpt: "Neo4j가 만든 오픈소스 임베디드 그래프 데이터베이스 relate가 12월 1일 1.5.0을 냈습니다. 애플리케이션 프로세스 안에서 돌고 그래프를 메모리·디렉터리·.rl 파일 하나에 두며, 코딩 에이전트용 스킬과 MCP 서버를 함께 줍니다. 1.5.0의 변경 사항과 쓰기 전에 알아 둘 제약을 정리합니다."
last_modified_at: 2026-12-03
permalink: /news/:title/
redirect_from: /notes/relate-1-5-0-embedded-graph-db/
image: /assets/img/og/relate-1-5-0-embedded-graph-db.png
---

Neo4j가 만든 오픈소스 임베디드(embedded, 애플리케이션 안에 라이브러리로 들어가는) 그래프 데이터베이스 relate가 12월 1일 1.5.0을 냈습니다.[^gh-release] 별도 서버 없이 애플리케이션이나 CLI 프로세스 안에서 엔진이 돌고, 그래프는 메모리, 디렉터리, `.rl` 파일 하나 중 한 곳에 둡니다. 질의 언어는 Neo4j와 같은 Cypher이고 Claude Code·Codex·Cursor 같은 코딩 에이전트가 쓰도록 에이전트 스킬과 MCP(Model Context Protocol, 에이전트가 외부 도구를 부르는 프로토콜) 서버를 함께 줍니다.[^home] 이번 버전에는 CSV·Parquet 일괄 가져오기가 들어갔고 벡터 데이터의 메모리 사용량이 약 45% 줄었습니다.[^changelog]

relate는 Rust로 작성됐고 Apache License 2.0으로 공개돼 있습니다. GitHub 조직 이름은 ‘Relate by Neo4j’이고 저장소 LICENSE의 저작권자는 Neo4j, Inc.입니다.[^gh-org][^license] 저장소는 11월 4일에 만들어졌고 1.0.0은 11월 11일에 나왔습니다. 1.5.0까지 3주 동안 마이너 릴리스가 다섯 번 나왔습니다.[^gh-release]

이 글은 relate 1.5.0과 2026년 12월 3일(KST)에 확인한 공식 문서·저장소를 기준으로 합니다.

## 1.5.0, CSV·Parquet 가져오기와 벡터 메모리 45% 절감

1.5.0에서 바뀐 점은 다음과 같습니다.[^changelog]

- **`relate import`**: CSV나 Parquet 파일을 한 번에 읽어 새 스토어(store, relate의 데이터베이스 하나)를 만듭니다. neo4j-admin 형식의 헤더, 파일 사이의 ID 연결, 구분자·컬럼 타입 자동 감지, presigned S3 URL, 벡터 컬럼을 지원합니다. 노드 7,800만 개짜리 Stack Overflow 덤프를 약 7분에 불러온다고 밝혔습니다.
- **벡터 저장 방식 변경**: 384차원 벡터 1만 개 기준으로 메모리를 약 45% 덜 쓰고, 벡터 `SEARCH`는 약 2배, 일괄 적재는 약 3배 빨라졌습니다. 답과 점수, 순서는 그대로입니다.
- **스토어별 설정 파일**: 스토어 루트의 `relate.yaml`에 그 스토어에서 허용할 프리뷰(preview, 미리 써 보는 실험) 기능을 적어 둘 수 있습니다.
- **원격 CSV**: `--load-csv-remote`를 주면 `LOAD CSV`가 http·https URL을 읽습니다. 기본값은 꺼져 있습니다.

기존 코드를 깨는(Breaking) 변경도 두 가지 있습니다. Bolt READ 세션에서 쓰기를 시도하면 이제 Neo4j처럼 `Neo.ClientError.Statement.AccessMode`로 거부합니다. 전에는 접근 모드를 무시하고 커밋했습니다. Go 클라이언트의 `relate.Vector`는 `relate.IntVector`와 `relate.FloatVector`로 나뉘었습니다.[^changelog]

나흘 전인 11월 27일에 나온 1.4.0은 `relate serve`에 문장당 30초 실행 제한을 기본으로 걸었습니다. 이것도 Breaking 변경이라 오래 걸리는 질의를 서버로 돌리던 사용자는 `--query-timeout-secs`를 확인해야 합니다.[^changelog]

## 프로세스 안에서 도는 Cypher 그래프 DB

relate의 엔진은 relate를 연 프로세스 안에서 돌고 그래프 전체를 메모리에 올려 둔 채 질의에 답합니다. 커밋은 WAL(write-ahead log, 쓰기 전 로그)에 먼저 기록되고 나중에 체크포인트가 커밋된 그래프를 스토어에 씁니다. 여러 클라이언트가 한 스토어를 함께 써야 하면 `relate serve`가 프로세스 하나에서 스토어를 열고 Bolt, HTTP Query API, MCP로 내보냅니다.[^fits]

{% include diagram.html src="relate-process-store.svg" caption="엔진은 스토어를 연 프로세스 안에서 돌고, 쓰기는 그 프로세스만 합니다" %}

같은 엔진을 CLI와 Rust·Python·JavaScript·WebAssembly·Go·Java·.NET·Swift·C 클라이언트로 씁니다.[^home] Cypher는 openCypher, GQL, Cypher 25를 지원하고 openCypher TCK(언어 적합성 테스트 모음)로 검증하며 Neo4j와 다르게 동작하는 부분은 문서에 따로 정리돼 있습니다.[^home] `relate pull`과 `relate push`로 Neo4j나 Aura와 부분 그래프를 주고받을 수 있습니다.[^fits] 노드 속성에 벡터를 저장하고 `SEARCH` 절로 가까운 노드를 찾은 뒤, 같은 Cypher 문장 안에서 그 노드의 관계를 따라갈 수도 있습니다.[^vector]

macOS·Linux에서는 설치 스크립트 한 줄로 CLI를 받습니다. 스크립트는 서명된 SHA256SUMS로 바이너리를 검증하고 실패하면 아무것도 설치하지 않습니다.[^llms] 두 번째 명령은 Claude Code에 relate 스킬을 설치합니다.[^home]

```bash
curl -sSfL https://relatedb.ai/install.sh | bash
relate skill install --agent claude-code
```

## 에이전트를 먼저 생각한 CLI

relate는 코딩 에이전트가 직접 다루는 것을 전제로 만들어졌습니다. `relate skill install`은 claude-code, cursor, codex, gemini-cli 등 12개 에이전트에 사용 설명 파일(`SKILL.md`)을 넣고, `relate serve --mcp stdio`는 스토어를 `get_schema`, `read_cypher`, `write_cypher` 도구로 내보냅니다.[^home][^fits]

CLI는 `CLAUDECODE`, `CODEX_SANDBOX`, `CURSOR_AGENT` 같은 환경 변수가 있고 표준 출력이 터미널이 아니면 에이전트가 실행한 것으로 판단합니다. 이때 문장 하나당 최대 100행만 출력하고 잘린 사실을 알려 주며 출력 형식도 에이전트용 `toon`으로 바꿉니다. 쓰기를 막거나 종료 코드를 바꾸지는 않습니다.[^agent-mode] 홈페이지의 에이전트 설정 프롬프트는 질의를 `--read-only`로 실행하고, 값은 파라미터로 넘기고, 기존 데이터는 묻지 않고 지우거나 바꾸지 말라고 요구합니다.[^home]

## 한 머신·한 프로세스용, 클러스터는 없다

공식 문서는 relate가 맞는 경우를 “그래프가 애플리케이션·에이전트·도구 하나에 속하고, 한 머신에 있고, 그 머신의 메모리에 들어갈 때”로 정리합니다. 문서는 다음 제약이 relate 구조의 일부라고 설명합니다.[^fits]

- 그래프 전체가 메모리에 있고 디스크로 내리는 기능이 없습니다.
- 스토어 하나에 쓰는 프로세스는 하나뿐입니다. 쓰기용으로 여는 두 번째 프로세스는 `storage locked`(종료 코드 5)로 실패합니다.
- 복제·페일오버·샤딩이 없습니다.
- 스토어 안에 사용자·역할 같은 접근 제어가 없습니다.

`relate` CLI는 익명 사용 통계를 기본으로 Mixpanel에 보냅니다. 질의 문장, 스토어 경로, 파라미터 값은 수집하지 않고 `DO_NOT_TRACK=1`, `RELATE_TELEMETRY=0`, `relate telemetry off` 중 하나로 끕니다. 클라이언트 라이브러리와 WebAssembly 빌드는 통계를 보내지 않습니다.[^telemetry] 외부 기여는 이슈로만 받고 풀 리퀘스트는 받지 않습니다.[^project]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 써 보려는 사용자 | 그래프가 한 머신 메모리에 들어가는지, 쓰는 프로세스가 하나인지 |
| 이미 쓰는 사용자 | 1.5.0의 Bolt READ 세션 쓰기 거부, Go `relate.Vector` 교체 |
| 1.3 이하에서 올리는 사용자 | 1.4.0의 `relate serve` 30초 실행 제한 |
| 에이전트에 연결하는 사용자 | `--read-only`로 연결, CLI 사용 통계 설정 |
| CI·배포 환경 | relate 버전 고정 |

## 생각: SQLite·Realm·DuckDB에 이어 그래프 DB도 가볍게 쓰게 됐다

여기서부터는 개인적인 생각입니다.

서버 없이 프로세스 안에 넣어 쓰는 데이터베이스는 이미 익숙합니다. 관계형 데이터는 SQLite가, 모바일 앱의 객체 데이터는 Realm이, 분석용 데이터는 DuckDB가 그 자리를 맡아 왔습니다.[^sqlite][^realm][^duckdb] 반면 제가 다뤄 온 그래프 DB는 Neo4j처럼 서버를 따로 띄우는 방식이었고 서버 없이 관계를 따라가야 할 때는 관계형 테이블에 조인을 쌓았습니다. relate는 그 빈자리를 Cypher로 채운 제품이라고 봅니다. 그래프 DB를 SQLite처럼 가볍게 쓸 수 있는, 반가운 제품이 나왔다고 생각합니다.

코딩 플러그인과 지식 기반 애플리케이션 쪽이 특히 기대됩니다. 스토어가 `.rl` 파일 하나이고 에이전트 스킬과 MCP 서버가 처음부터 들어 있어서, 코드베이스나 문서의 연결 관계를 그래프로 담아 두고 에이전트가 Cypher로 읽게 하는 구성을 서버 운영 없이 만들 수 있습니다. relate 홈페이지도 에이전트 기억, 코드베이스, 추천을 예시 데이터로 듭니다.[^home] 지금까지는 마크다운 메모 파일이나 벡터 DB로 흉내 내던 것을, 관계와 벡터 검색을 함께 쓰는 질의 하나로 간단하게 구현할 수 있게 될 것 같습니다. Neo4j가 만든 만큼 Cypher를 이미 아는 사람에게는 진입 장벽도 낮습니다.

다만 아직 빠르게 바뀌는 중입니다. relate는 1.0.0부터 시맨틱 버저닝을 따른다고 밝히지만 1.0.1·1.0.2·1.1.0에도 Breaking 변경이 있었다고 스스로 적고 있습니다.[^project] 1.4.0과 1.5.0에도 Breaking 항목이 있습니다.[^changelog] 플러그인이나 애플리케이션에 넣는다면 버전을 고정하고, 올릴 때마다 변경 기록의 Breaking 항목부터 읽는 편이 안전합니다.

## 참고 자료

[^gh-release]: [relatedb/relate — Releases](https://github.com/relatedb/relate/releases). v0.1.0(2026-11-09)부터 v1.5.0(2026-12-01)까지의 릴리스 날짜.
[^gh-org]: [Relate by Neo4j — GitHub](https://github.com/relatedb). 조직 이름과 설명.
[^license]: [relatedb/relate — LICENSE](https://github.com/relatedb/relate/blob/main/LICENSE). Apache License 2.0, 저작권자 Neo4j, Inc.
[^home]: [relatedb.ai](https://relatedb.ai/). 설치 명령, 에이전트 설정 프롬프트, 스킬을 설치할 수 있는 에이전트 목록, 지원 언어와 Cypher 방언.
[^changelog]: [relate — Changelog](https://relatedb.ai/docs/reference/changelog/). 1.5.0·1.4.0의 추가·변경·Breaking 항목.
[^fits]: [relate — Where relate fits](https://relatedb.ai/docs/concepts/where-relate-fits/). 프로세스·메모리·스토어 구조, relate가 맞는 조건과 다른 DB가 맞는 조건.
[^vector]: [relate — Search by vector similarity](https://relatedb.ai/docs/guides/cypher/vector-search/). 벡터 인덱스, `SEARCH` 절, 검색 뒤 그래프 탐색 예제.
[^llms]: [relate docs — llms.txt](https://relatedb.ai/docs/llms.txt). 설치 검증 방식과 설치 위치.
[^agent-mode]: [relate — Agent mode](https://relatedb.ai/docs/reference/cli/agent-mode/). 에이전트 실행 감지 조건, 100행 제한, `toon` 출력.
[^telemetry]: [relate — Privacy and telemetry](https://relatedb.ai/docs/reference/privacy-and-telemetry/). CLI의 익명 사용 통계와 끄는 방법.
[^project]: [relate — Project](https://relatedb.ai/docs/reference/project/). 라이선스, 기여 방식, 버전 정책과 1.0 이후 Breaking 변경 기록.
[^sqlite]: [SQLite — About SQLite](https://www.sqlite.org/about.html). 서버 없이 프로세스 안에서 도는 임베디드 SQL 데이터베이스 엔진.
[^realm]: [realm/realm-swift README](https://github.com/realm/realm-swift). 휴대폰·태블릿 안에서 바로 도는 객체 지향 모바일 데이터베이스.
[^duckdb]: [DuckDB — Why DuckDB](https://duckdb.org/why_duckdb). 호스트 프로세스 안에 들어가 도는 분석(OLAP)용 데이터베이스.
