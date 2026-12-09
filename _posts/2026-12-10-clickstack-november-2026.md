---
date: 2026-12-10 00:20:00 +0900
title: "ClickStack 11월 업데이트, 애드혹 대시보드 필터 정식 출시와 MCP 서버 도구 확대"
category: news
subcategory: new release
excerpt: "ClickHouse의 ClickStack 팀이 12월 7일 11월 업데이트를 정리했습니다. v2.43부터 v2.47까지 다섯 번의 마이너 릴리스에서 애드혹 대시보드 필터가 정식 기능(GA)이 됐고, 대시보드 하나를 여러 환경에 다시 쓰는 변수와 트레이스 검색의 RED 지표가 들어왔습니다. MCP 서버는 명령 하나로 AI 에이전트에 연결되고 실험 단계의 PromQL 도구가 생겼습니다. 바뀐 내용과 올리기 전에 확인할 것을 정리합니다."
last_modified_at: 2026-12-10
permalink: /news/:title/
image: /assets/img/og/clickstack-november-2026.png
---

ClickHouse의 ClickStack 팀이 12월 7일 블로그에 11월 업데이트를 정리했습니다.[^blog] 11월호는 v2.43부터 v2.47까지 마이너 릴리스 다섯 번을 다루고, 작업은 주로 트레이스 검색과 대시보드에 몰렸습니다.[^blog] ClickStack은 ClickHouse 위에 만든 오픈 소스 관측성(observability, 로그·트레이스·지표로 시스템 안에서 무슨 일이 일어나는지 파악하는 일) 플랫폼입니다. 로그, 트레이스, 지표, 세션 리플레이를 한곳에서 검색하고 서로 엮어 볼 수 있습니다.[^overview]

> **한눈에 보기**
>
> - **애드혹 필터가 정식 기능이 됐습니다**: 대시보드를 보다가 키·연산자·값을 골라 바로 조건을 거는 필터입니다. 10월에는 기능 플래그를 켜야 하는 실험 기능이었고, 이제 모든 배포에서 켜져 있습니다.[^blog]
> - **대시보드 하나를 여러 환경에 다시 씁니다**: 데이터 소스 변수와 연결 변수로 타일이 조회할 소스와 ClickHouse 연결을 화면에서 고릅니다. 드롭다운 값을 SQL 쿼리로 채우는 필터도 생겼습니다.[^blog]
> - **트레이스 검색에 RED 지표가 기본으로 나옵니다**: 처리량, 오류율, 소요 시간 차트 세 개가 검색 결과 위에 붙습니다.[^blog]
> - **AI 에이전트 연결이 쉬워졌습니다**: `npx @hyperdx/cli mcp install` 명령 하나로 Claude Code, Codex, Cursor, VS Code에 ClickStack MCP 서버를 추가합니다. PromQL 도구도 생겼지만 실험 단계입니다.[^blog]
> - **알림이 촘촘해졌습니다**: 대시보드 타일 알림을 1분마다 돌릴 수 있고, API로 알림을 일정 시각까지 꺼 둘 수 있습니다.[^blog]
> - 블로그는 ClickHouse Observability 소식 다음에 소개한 새 기능이 모두 오픈 소스 버전에서 쓸 수 있다고 밝혔습니다.[^blog]

이 글은 12월 7일 ClickStack 블로그 글, ClickStack 문서의 개요·대시보드·MCP 페이지, GitHub의 ClickStack v2.43~v2.47 릴리스 노트, 11월 9일 ClickHouse Observability 발표 글을 2026년 12월 10일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **OpenTelemetry**: 로그, 트레이스, 지표를 수집해 보내는 오픈 소스 표준과 도구 모음입니다. ClickStack은 OpenTelemetry를 기본으로 지원하고, 미리 설정한 OpenTelemetry 수집기(collector)를 구성 요소로 함께 냅니다.[^overview]
- **트레이스(trace)와 스팬(span)**: 트레이스는 요청 하나가 처리되는 동안(여러 서비스를 거칠 수 있습니다) 남긴 기록입니다. 스팬은 그 안의 작업 하나(예: HTTP 호출, DB 쿼리)입니다.
- **애드혹 필터(ad hoc filter)**: 필드를 미리 정해 두지 않고, 보는 사람이 그때그때 키와 값을 골라 거는 필터입니다.[^blog]
- **MCP(Model Context Protocol)**: AI 어시스턴트가 외부 도구와 데이터를 쓰게 하는 프로토콜입니다. ClickStack에는 MCP 서버가 들어 있어, 연결한 어시스턴트가 로그·트레이스·지표를 조회하고 대시보드와 알림을 관리할 수 있습니다.[^mcp]
- **PromQL**: Prometheus 지표를 조회하는 쿼리 언어입니다.[^blog]
- **ClickStack UI**: ClickStack의 화면 부분입니다. 11월에 HyperDX UI에서 이름이 바뀌었습니다.[^blog]

## 애드혹 대시보드 필터가 정식 기능(GA)이 됐다

애드혹 필터는 10월에 처음 들어왔을 때 실험 기능이었고 기능 플래그를 켜야 했습니다. 이제 정식 기능(GA, generally available)이 됐고 모든 배포에서 켜져 있습니다.[^blog] 문서는 v2.42부터 v2.46까지는 `NEXT_PUBLIC_ENABLE_ADHOC_FILTERS=true`로 켜야 하고, v2.47부터는 항상 쓸 수 있다고 적었습니다.[^dash]

이 필터는 드롭다운 하나 대신 "키, 연산자, 값"으로 된 조건 목록을 만들게 합니다. SQL 소스에서는 컬럼과 맵 키를, Prometheus 소스에서는 레이블을 키로 씁니다.[^dash] 11월에 바뀐 점은 다음과 같습니다.[^blog]

- **추천 범위를 좁힙니다.** 로그, 트레이스, 세션 소스에 "Keys and values" 필터를 둘 수 있습니다. 키와 값을 추천할 때 쓸 행을 SQL이나 Lucene 조건(`level:err`처럼 쓰는 검색 문법[^overview])으로 제한하는 선택 항목입니다. 예를 들어 `ServiceName = 'checkout'`으로 두면 그 서비스에서 나온 키와 값만 추천합니다.[^blog]
- **다른 변수를 따라갑니다.** 이 조건에 다른 대시보드 변수를 넣을 수 있습니다. `ServiceName IN ($service)`로 두면 서비스 드롭다운에서 고른 값에 맞춰 추천이 좁아집니다.[^blog]
- **같은 키에 값을 여러 개 겁니다.** `IN` 연산자로 checkout과 payment를 차례로 더하면 `IN ('checkout', 'payment')` 조건 하나가 되어 두 서비스 가운데 어느 쪽이든 결과에 나옵니다. 전에는 `=` 조건 두 개가 생겨 결과가 두 값을 모두 만족해야 했습니다.[^blog]
- **API와 MCP에서도 다룹니다.** `/api/v2/dashboards` 엔드포인트가 애드혹 필터를 받고 돌려줍니다. MCP 대시보드 도구로도 만들고 읽고 고칠 수 있습니다.[^blog]

실험 단계에서 이 필터를 썼다면 올리기 전에 대시보드를 확인해야 합니다. 애드혹 필터는 이제 그 소스를 쓰는 모든 타일에 항상 적용됩니다. 타일 쿼리에서 `$name`으로 참조할 수도 없습니다. `NEXT_PUBLIC_ENABLE_ADHOC_FILTERS`는 더 효과가 없으므로 설정에서 지워도 됩니다.[^blog]

## 대시보드 하나를 여러 환경과 클러스터에 다시 쓴다

전에는 대시보드 타일마다 조회할 소스가 고정돼 있었습니다. 같은 서비스를 여러 환경이나 ClickHouse 클러스터에서 돌리는 팀은 환경마다 대시보드를 따로 복사해야 했습니다.[^blog] 11월에 들어온 대시보드 기능은 다음과 같습니다.

**데이터 소스 변수와 연결 변수.** 연결 변수는 보는 사람이 팀의 ClickHouse 연결 가운데 하나를 고르게 합니다. 데이터 소스 변수는 소스를 고르게 합니다. 예를 들어 차트 빌더 타일은 `$logSource`를 소스로, raw SQL 타일은 `$connection`을 연결로 쓸 수 있습니다. 필터 바에서 값을 바꾸면 그 변수를 참조하는 모든 타일과 필터가 함께 바뀝니다. 두 변수는 하나만 고를 수 있고 반드시 골라야 합니다.[^blog] 선택한 값은 대시보드 URL에 저장되고, 링크에는 소스와 연결을 ID뿐 아니라 이름으로도 적을 수 있습니다. 환경마다 ID는 달라도 이름이 같으면 공유한 링크가 그대로 통합니다.[^blog] 문서에 따르면 이 변수를 쓰는 타일에는 알림을 걸 수 없고, 그런 타일을 저장하면 걸려 있던 알림이 지워집니다.[^dash]

{% include diagram.html src="clickstack-dashboard-variables.svg" caption="필터 바에서 고른 연결·소스를 따라 타일이 다른 클러스터를 조회한다" %}

**SQL 쿼리로 값을 채우는 필터.** 새 필터 유형 "SQL query values"는 드롭다운 값을 ClickHouse SQL 쿼리로 채웁니다. 결과의 첫 컬럼을 쓰고 쿼리가 돌려준 순서를 유지합니다. 시간 매크로와 대시보드 변수를 쓸 수 있습니다.[^blog] 아래 쿼리는 고른 시간 범위에 로그를 남긴 서비스를, `environment` 필터에서 고른 환경으로 좁혀 보여 줍니다.[^blog]

```sql
SELECT DISTINCT ServiceName
FROM otel_logs
WHERE $__timeFilter(TimestampTime)
  AND $__filter(ResourceAttributes['deployment.environment'], $environment)
ORDER BY ServiceName;
```

이 필터는 항상 변수로만 동작하고 타일을 자동으로 걸러 내지 않습니다. 타일 쿼리에서 `$name`으로 참조하거나 `$__filter` 매크로를 써야 적용됩니다.[^blog] 기존 "Queried values" 유형은 둘을 구분하려고 "SQL expression values"로 이름이 바뀌었습니다.[^blog]

**필터와 시간 범위를 넘기는 링크.** 표의 행을 눌러 다른 대시보드를 여는 동작에 "Include this dashboard's current filters" 옵션이 생겼습니다. 켜면 지금 고른 필터 값이 행의 값과 함께 넘어갑니다. 둘이 같은 필터에 값을 주면 누른 행의 값을 씁니다.[^blog] Markdown 타일의 링크에서는 `$__url_time_range`가 지금 시간 범위로, `$__all_variables`가 지금 필터 선택으로 바뀝니다.[^blog]

```markdown
[Service detail](/dashboards/<dashboard-id>?$__url_time_range&$__all_variables)
```

## 트레이스 검색 결과 위에 RED 지표가 나온다

전에는 로그든 트레이스든 검색 결과 위에 이벤트 수 히스토그램이 나왔습니다. 트레이스를 조사할 때는 보통 요청이 몇 개나 실패하고 얼마나 걸리는지가 더 궁금합니다.[^blog] 이제 트레이스 검색은 RED 지표(rate·errors·duration, 처리량·오류·소요 시간)를 기본으로 보여 줍니다.[^blog]

- **Throughput**: 상태별 스팬 수입니다.[^blog]
- **Errors**: 오류율입니다. Rate를 Vol로 바꾸면 상태별 오류 건수로 나눠 봅니다.[^blog]
- **Duration**: 스팬 소요 시간의 평균, P95, P99입니다.[^blog] P95는 소요 시간이 이 값 이하인 스팬이 95%라는 뜻입니다.

세 차트는 검색 필터와 시간 범위를 따라갑니다. 한 차트에 마우스를 올리면 나머지 두 차트에도 같은 시점이 표시됩니다. 차트에서 구간을 끌면 그 시간대로 확대되고, Throughput에서 상태 계열을 누르면 결과가 그 상태로 걸러집니다.[^blog] RED / Heatmap 스위치를 누르면 세 차트 대신 시간에 따른 소요 시간 분포를 히트맵으로 봅니다. 고른 화면은 URL에 저장됩니다.[^blog]

RED 지표는 소요 시간 컬럼이 있는 트레이스 소스에서 나오고 기본으로 `StatusCode`로 묶습니다. 로그 소스는 계속 이벤트 수 히스토그램을 씁니다.[^blog]

## MCP 서버는 명령 하나로 에이전트에 연결된다

MCP 문서는 이 서버를 오픈 소스 ClickStack과 BYOC(Bring Your Own Cloud) 배포에서 쓸 수 있다고 적었습니다.[^mcp] 11월 9일 ClickHouse Observability 발표 글은 완전 관리 방식에도 ClickStack MCP 서버가 들어 있다고 소개했습니다.[^obs] 11월에는 설치가 쉬워지고 도구가 늘었습니다.[^blog]

- **명령 하나로 설치합니다.** 전에는 복사한 명령이나 에이전트 채팅에 키를 붙여 넣어야 했습니다. `npx @hyperdx/cli mcp install`은 개인 액세스 키나 조직 API 키를 화면에 보이지 않게 입력받고 키를 검증한 뒤 고른 에이전트에 ClickStack MCP 서버를 추가합니다. Claude Code, Codex, Cursor, VS Code를 지원합니다. ClickStack 인스턴스가 여럿이면 `--name`으로 서버 이름을 따로 붙일 수 있습니다.[^blog]
- **SQL 쿼리를 한 번에 여러 개 돌립니다.** `clickstack_sql`이 `queries` 배열을 받아 서로 독립된 쿼리를 한 호출에 10개까지 돌립니다. 쿼리마다 상태를 따로 돌려주므로 하나가 실패해도 나머지에 영향이 없습니다.[^blog]
- **테이블을 살펴봅니다.** 새 `clickstack_describe_table` 도구는 데이터베이스의 테이블 목록과 테이블 구조를 보여 줍니다. ClickStack 소스로 등록하지 않은 테이블도 볼 수 있습니다.[^blog]
- **PromQL로 지표를 조회합니다.** `clickstack_promql`로 PromQL 소스를 조회하고 `clickstack_describe_source`로 레이블과 지표 이름을 찾습니다. PromQL 지원은 아직 실험 단계이고, 켜 둔 동안에만 `clickstack_promql`을 쓸 수 있고 `clickstack_describe_source`에도 PromQL 소스가 보입니다.[^blog][^releases]
- **필터 값을 채운 대시보드를 만듭니다.** 대시보드 도구가 저장된 필터 값을 정할 수 있어, 어시스턴트가 원하는 선택이 이미 적용된 채 열리는 대시보드를 만들 수 있습니다.[^blog]

## 대시보드 타일 알림을 1분마다 돌린다

대시보드 타일 알림은 이제 1분마다 돌 수 있습니다. 전에는 최소 간격이 5분이었고, 이제 검색 알림의 최소 간격과 같습니다.[^blog]

API도 늘었습니다. 계획된 점검 시간에 스크립트로 알림을 꺼 둘 수 있습니다. `/api/v2/alerts/{id}/silenced`에 `mutedUntil` 시각을 담아 `POST`를 보내면 그 시각까지 알림이 꺼지고, 같은 경로에 `DELETE`를 보내면 다시 켜집니다. 알림 목록 엔드포인트는 `tag`, `search`, `source`, `state`로 거를 수 있습니다.[^blog] 알림 검사 한 번이 읽는 알림 이력도 줄었습니다. 블로그는 이 변경으로 검사당 작업이 줄고, 특히 알림이 많거나 이력이 긴 배포에서 효과가 있을 것이라고 설명했습니다.[^blog]

## 큰 테이블에서 검색 필터 패널이 빨라졌다

큰 테이블에서는 검색 필터 패널이 뜨는 데 오래 걸릴 수 있었고, 그러고도 일부 키에 값이 비기도 했습니다. 블로그가 든 사례에서는 로그 5억 3,700만 행짜리 테이블에서 키 100개 가운데 22개의 값을 받는 데 약 30초가 걸렸습니다. 이제 패널이 더 빨리 뜨고 100개 키 모두의 값을 돌려줍니다.[^blog]

패널은 텍스트 인덱스로 키와 값을 찾습니다. 이 조회는 이제 시간 범위 안의 모든 파트(part, ClickHouse가 테이블 데이터를 나눠 저장하는 단위)가 아니라 기본 20개 파트만 읽습니다. 값이 빠져 있으면 그 키의 Load more를 눌러 모든 파트를 읽습니다.[^blog] 로그·트레이스 소스에는 이 동작을 조정하는 설정이 두 개 생겼습니다. Map key index parts는 읽을 파트 수를, Map key index part size는 중간 크기·가장 작은·가장 큰 파트 가운데 무엇을 쓸지 정합니다.[^blog]

수집기는 기본 테이블의 텍스트 인덱스 사전 블록을 키웁니다.[^blog] 릴리스 노트에 따르면 ClickHouse 26.6 이상에서 `otel_logs`, `otel_traces`, `hyperdx_sessions`에 `text_index_dictionary_block_size = 8192`(기본값 512)를 설정합니다.[^releases] 이미 설치한 곳에도 적용되고(이미 이 값을 설정한 테이블은 그대로 둡니다), 새 파트부터 이 크기를 쓰며 기존 파트는 병합될 때까지 그대로입니다. 테이블을 직접 관리한다면 `HYPERDX_OTEL_EXPORTER_SET_TEXT_INDEX_BLOCK_SIZE=false`로 이 변경을 끌 수 있습니다. ClickHouse 26.2~26.5에는 이 설정이 없어 512 블록을 유지합니다.[^blog][^releases]

## HyperDX UI가 ClickStack UI로 이름을 바꿨다

ClickHouse는 11월에 ClickHouse Observability를 발표했습니다.[^blog][^obs] ClickHouse Cloud에서 관측성을 운영하는 방식이 둘입니다.[^blog]

- **자체 관리(self-managed) 방식**: 예전 Managed ClickStack입니다. 스키마, 컴퓨팅 자원, 크기와 튜닝은 사용자가 정하고, 그 밑의 인프라는 ClickHouse Cloud가 운영합니다.[^blog]
- **완전 관리(fully managed) 방식**: 새로 나왔고 퍼블릭 베타입니다. 수집, 스키마, 인프라, 크기 조정과 확장을 ClickHouse가 맡습니다. 사용자는 OpenTelemetry 데이터를 관리형 OTLP 엔드포인트로 보내고 ClickStack UI에서 조사합니다.[^blog][^obs]

ClickHouse는 ClickStack이 오픈 소스로 남고 두 방식의 기반이 된다고 밝혔습니다.[^blog][^obs] 이에 맞춰 HyperDX UI는 ClickStack UI로 이름을 바꿨습니다. 오픈 소스 앱에도 ClickStack 브랜딩(로고와 이름)이 들어갔고, 예전 색상표·글꼴 선택은 빠졌습니다. 라이트·다크·시스템 색상 모드는 그대로 있습니다.[^blog] 저장소는 `ClickHouse/ClickStack`로 옮겼고 옛 주소의 링크는 새 주소로 넘어갑니다. 앱 이미지는 `hyperdx/hyperdx`와 함께 `clickhouse/clickstack` 이름으로도 받을 수 있습니다.[^blog]

## 그 밖의 변경

- **Event Patterns**: 비슷한 로그나 트레이스를 패턴으로 묶어 보여 주는 기능입니다. 패턴을 결과에서 빼거나 그 패턴만 보는 동작이 생겼습니다. 빼기는 여러 개 할 수 있고, 그 패턴만 보기는 한 번에 하나입니다.[^blog]
- **서비스 맵**: Group by 입력으로 서비스를 표현식 세 개까지 더 나눕니다. `ResourceAttributes['k8s.pod.name']`을 넣으면 파드마다 노드가 따로 생겨, 오류나 지연을 일으키는 파드를 찾기 쉽습니다.[^blog]
- **브라우저 SDK**: 세션 리플레이와 트레이스 폭포 차트(waterfall)가 OpenTelemetry 브라우저 SDK를 지원합니다.[^blog]
- **조직 API 키**: 개인 액세스 키는 주인이 팀을 떠나면 더 동작하지 않습니다. Team Settings > API & Agents에서 팀 소유의 조직 API 키를 만들 수 있고, 키마다 설명과 만료일이 있습니다. 블로그는 이 기능이 지금은 OSS에서만 지원된다고 밝혔습니다.[^blog]
- **압축**: 수집기가 새로 만드는 테이블은 `ZSTD(1)` 대신 `ZSTD(3)`을 씁니다. 삽입할 때 CPU를 조금 더 쓰고 압축률이 좋아지며, 읽기 성능은 그대로입니다. 기존 테이블은 코덱이 바뀌지 않습니다.[^blog]
- **Helm 차트**: `clickstack`과 `clickstack-operators` 차트가 Artifact Hub의 인증된 `clickhouse` 조직에 올라갔고 릴리스마다 취약점 검사를 거칩니다. GHCR에도 OCI 아티팩트로 올라가 저장소를 추가하지 않고 `helm install my-clickstack oci://ghcr.io/clickhouse/charts/clickstack`으로 설치할 수 있습니다.[^blog]
- **PromQL 백엔드 설정**: ClickHouse 기반 PromQL 소스에서 ClickHouse의 Prometheus HTTP API와 `prometheusQuery` 테이블 함수 가운데 무엇을 쓸지 고를 수 있습니다. 기본값 Auto는 서버를 확인해 HTTP API가 있으면 쓰고, 둘 중 하나를 고르면 확인 없이 그 방식만 씁니다. HTTP API는 ClickHouse 26.6 이상과 `prometheus_api_v1` 핸들러 설정이 필요합니다. PromQL 지원은 아직 실험 단계입니다.[^blog]
- **고정 수집 키**: 팀을 다시 만들면 수집 API 키가 바뀌어 외부 수집기를 다시 설정해야 했습니다. API에 `ENABLE_INGESTION_API_KEY=true`를 두면 `INGESTION_API_KEY`에 적은 고정 키도 받습니다.[^blog]
- **연결 호스트 변경**: 연결의 호스트를 바꾸면서 비밀번호를 보내지 않으면 저장된 비밀번호가 남아 다음 쿼리 때 새 호스트로 전송됐습니다. v2.47부터 `PUT /connections/:id`와 `PUT /api/v2/connections/:id`는 이 경우 400을 돌려줍니다. Prometheus 엔드포인트는 저장된 비밀번호를 쓰지 않으므로, 이때는 400 대신 비밀번호를 지운다고 릴리스 노트는 적었습니다.[^releases]
- **시간대와 편의 기능**: 검색·대시보드 페이지의 시간 선택기에서 시간대를 바로 고르고, 임시 대시보드를 타일째 저장하며, `Cmd+K`(Windows·Linux는 `Ctrl+K`) 메뉴에서 설정으로 바로 갑니다.[^blog]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 실험 단계 애드혹 필터를 쓰던 팀 | 필터가 그 소스의 모든 타일에 적용되는지, 타일 쿼리의 `$name` 참조가 없는지, `NEXT_PUBLIC_ENABLE_ADHOC_FILTERS` 정리[^blog] |
| 데이터 소스·연결 변수를 넣으려는 팀 | 그 변수를 쓰는 타일은 알림을 걸 수 없고, 저장하면 기존 알림이 지워짐[^dash] |
| 연결 정보를 API로 바꾸는 스크립트 | v2.47부터 호스트를 바꿀 때 비밀번호를 함께 보내야 함(안 보내면 400, Prometheus 엔드포인트는 400 대신 저장된 비밀번호를 지움)[^releases] |
| 수집 테이블을 직접 관리하는 운영자 | ClickHouse 26.6 이상에서 텍스트 인덱스 블록 크기 변경이 기존 설치에도 적용됨, 끄려면 `HYPERDX_OTEL_EXPORTER_SET_TEXT_INDEX_BLOCK_SIZE=false`[^blog][^releases] |
| MCP로 AI 에이전트를 붙이려는 사용자 | MCP 문서는 지원 배포를 오픈 소스·BYOC로 적음(ClickHouse Observability 발표 글은 완전 관리 방식에도 MCP 서버가 들어 있다고 소개), PromQL 도구는 실험 기능을 켰을 때만 씀[^mcp][^obs][^blog] |
| 자동화에 개인 키를 쓰는 팀 | 주인이 팀을 떠나면 키가 멈춤, OSS에서는 조직 API 키로 옮길 수 있음[^blog] |

## 생각: 대시보드가 템플릿이 되어 간다

여기서부터는 개인적인 생각입니다.

이번 달 변경의 중심은 대시보드를 한 번 만들어 여러 곳에 다시 쓰게 하는 쪽입니다. 소스와 연결을 변수로 바꾸고 링크가 필터와 시간 범위를 들고 다니게 했습니다.[^blog] 환경마다 대시보드를 복사해 두면 어느 하나만 고쳐지고 나머지는 낡기 쉽습니다. 이 문제를 겪어 본 팀이라면 반길 만한 변경입니다. 다만 데이터 소스·연결 변수를 쓰는 타일에서는 알림이 지워지므로,[^dash] 알림용 대시보드와 조사용 대시보드는 나눠 두는 편이 안전해 보입니다.

MCP 쪽에서는 에이전트가 쿼리를 여러 개 한 번에 돌리고 등록하지 않은 테이블까지 살펴보게 됐습니다.[^blog] 에이전트가 직접 조사하는 범위가 넓어지는 만큼 어떤 키로 붙이느냐가 중요해집니다. 사람이 떠나도 멈추지 않고 만료일을 정할 수 있는 조직 API 키가 같은 달에 들어온 것은 그런 점에서 자연스러워 보입니다.[^blog] 다만 PromQL 도구는 실험 단계라서,[^blog] 운영 지표 조사를 여기에 맡기기 전에 결과를 직접 쿼리와 맞춰 보겠습니다.

## 참고 자료

[^blog]: [What's new in ClickStack - November — ClickHouse Blog](https://clickhouse.com/blog/whats-new-in-clickstack-november-2026). 2026-12-07 게시. v2.43~v2.47 요약, ClickHouse Observability와 이름 변경, RED 지표, 애드혹 필터 GA, SQL 쿼리 필터, 데이터 소스·연결 변수, 대시보드 링크, Event Patterns, 검색 필터 성능, 서비스 맵, MCP 서버, 알림, 작은 개선 사항.
[^overview]: [ClickStack - the ClickHouse observability stack — ClickHouse Docs](https://clickhouse.com/docs/clickstack/overview). 2026-12-10 조회. ClickStack의 정의, 기능 목록, 구성 요소(ClickStack UI·ClickHouse·OpenTelemetry 수집기).
[^dash]: [Visualizations and dashboards with ClickStack — ClickHouse Docs](https://clickhouse.com/docs/clickstack/features/dashboards/overview). 2026-12-10 조회. 필터 유형 표, 애드혹 필터의 버전별 사용 조건과 연산자, SQL query values 필터, 데이터 소스·연결 변수와 알림 제한.
[^mcp]: [ClickStack MCP server — ClickHouse Docs](https://clickhouse.com/docs/clickstack/mcp). 2026-12-10 조회. MCP 서버가 할 수 있는 일, 지원 배포(오픈 소스·BYOC), 엔드포인트와 인증, 클라이언트 연결.
[^releases]: [ClickStack Releases — GitHub](https://github.com/ClickHouse/ClickStack/releases). 2026-10-30~2026-11-23 게시. `@hyperdx/app`·`@hyperdx/api`·`@hyperdx/otel-collector` 2.43.0~2.47.0 변경 기록, 텍스트 인덱스 블록 크기, 연결 호스트 변경 시 비밀번호 요구.
[^obs]: [Announcing ClickHouse Observability — ClickHouse Blog](https://clickhouse.com/blog/announcing-clickhouse-observability). 2026-11-09 게시. ClickHouse Observability 퍼블릭 베타, Managed ClickStack과 오픈 소스 ClickStack의 위치.
