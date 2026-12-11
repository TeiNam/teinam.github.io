---
date: 2026-12-11 11:00:00 +0900
title: "Amazon DocumentDB 쿼리 플래너 v1·v2·v3는 무엇이 다를까: 버전별 기본값과 켜는 법, 확인할 것"
category: database
excerpt: "Amazon DocumentDB의 쿼리 플래너 v1·v2·v3가 각각 어떤 엔진 버전에서 쓰이고 무엇을 다르게 처리하는지 공식 문서 기준으로 정리합니다. 5.0에서 v2를 켜는 절차, 8.0의 기본값인 v3가 집계에서 더하는 최적화, plan cache filter의 사용법과 한계, 플래너를 바꾸거나 8.0으로 올리기 전에 확인할 것을 작은 예제와 함께 설명합니다."
last_modified_at: 2026-12-11
image: /assets/img/og/documentdb-query-planner.png
---

주문 컬렉션에 `status` 필드 인덱스를 만들어 두었다고 생각해 봅시다. 취소되지 않은 주문만 보려고 `{ status: { $nin: ["CANCELED"] } }` 조건으로 찾았더니 응답이 느립니다. `explain()`을 찍어 보니 실행 계획에 인덱스 대신 `COLLSCAN`이 보입니다. 인덱스가 있는데 왜 컬렉션 전체를 읽었을까요?

Amazon DocumentDB에서는 이 질문의 답이 **쿼리 플래너 버전**에 달려 있을 수 있습니다. 쿼리 플래너(query planner)는 쿼리를 받아 실행 계획을 고르는 구성 요소입니다. 계획에는 어떤 인덱스를 어떤 순서로 읽을지가 담깁니다. DocumentDB 5.0에는 플래너 버전 1.0과 2.0이 있고 8.0의 기본 플래너는 3.0입니다.[^qp-v2][^qp-v3] 이 글에서는 세 버전을 v1·v2·v3로 줄여 부릅니다. 같은 쿼리라도 플래너 버전에 따라 실행 계획이 달라질 수 있고, 몇몇 경계 사례에서는 결과도 달라질 수 있습니다.

**이 글에서 알 수 있는 것**

- v1·v2·v3가 각각 어느 엔진 버전에서 쓰이고 기본값이 무엇인지
- v2가 `find`·`update` 계열 명령에서 인덱스를 더 쓰게 된 경우와, 결과가 v1과 달라지는 경우
- AWS가 밝힌 성능 수치(최대 10배·2배·7배)에 붙은 조건
- plan cache filter로 쿼리마다 쓸 인덱스를 서버에서 고정하는 방법과 그 한계
- v3가 집계 파이프라인과 `distinct`에서 더하는 최적화
- 5.0에서 v2를 켜고 되돌리는 절차, 8.0으로 올릴 때 플래너가 정해지는 방식

이 글의 문서 조사 기준일은 2026년 12월 11일입니다. 이날 기준 가장 최근 마이너 버전은 DocumentDB 5.0.2(엔진 패치 버전 3.0.23065, 2026-09-28)와 8.0.3(엔진 패치 버전 4.0.13572, 2026-11-11)입니다.[^relnotes] 인스턴스 기반 클러스터를 기준으로 쓰고 DocumentDB 3.6·4.0은 다루지 않습니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

| 용어 | 쉬운 설명 |
| --- | --- |
| 쿼리 플래너(query planner) | 쿼리를 실행하기 전에 인덱스를 쓸지, 쓴다면 어느 인덱스를 어떻게 읽을지 정하는 구성 요소입니다. |
| 실행 계획(query plan) | 플래너가 고른 실행 방법입니다. `explain()`을 붙여 실행하면 `winningPlan`으로 볼 수 있습니다. |
| `COLLSCAN` | 컬렉션의 문서를 처음부터 끝까지 읽는 단계입니다. |
| `IXSCAN` | 인덱스를 읽어 조건에 맞는 항목을 찾는 단계입니다. |
| `FETCH` | 인덱스에서 찾은 항목의 원래 문서를 읽어 오는 단계입니다. |
| `SORT` | 결과를 메모리에서 다시 정렬하는 단계입니다. 인덱스 순서로 이미 정렬돼 나오면 필요 없습니다. |
| 복합 인덱스(compound index) | `{x: 1, y: 1}`처럼 필드 여러 개를 순서대로 묶은 인덱스입니다. `x`로 먼저 정렬하고, `x`가 같으면 `y`로 정렬합니다. |
| 부분 인덱스(partial index) | `partialFilterExpression` 조건에 맞는 문서만 담는 인덱스입니다. |
| sparse 인덱스 | 인덱스 필드가 있는 문서만 담는 인덱스입니다. |
| 멀티키 인덱스(multikey index) | 배열 필드에 만든 인덱스입니다. 배열의 원소마다 인덱스 항목이 생깁니다. |
| 집계 파이프라인(aggregation pipeline) | `$match`, `$group`, `$lookup` 같은 스테이지(stage)를 순서대로 이어 문서를 가공하는 `aggregate` 명령의 형식입니다. |
| 클러스터 파라미터 그룹 | 클러스터의 모든 인스턴스에 적용되는 설정 묶음입니다. 문서는 직접 만든 커스텀 파라미터 그룹의 값을 바꾸는 절차를 안내합니다.[^pg-modify] |
| 엔진 패치 버전 | `3.0.15902`처럼 마이너 버전 아래에서 매기는 엔진 빌드 번호입니다. 5.0은 `3.0.`, 8.0은 `4.0.`으로 시작합니다.[^relnotes] |
| 쿼리 모양(query shape) | 조건식과 정렬, 컬렉션을 합친 것에서 값만 지운 형태입니다. 값만 다른 쿼리는 같은 모양입니다.[^pcf] |
| Elastic Cluster | 데이터를 샤드 키의 해시값으로 여러 샤드에 나눠 담는 DocumentDB의 클러스터 형태입니다. 샤드를 늘려 인스턴스 하나의 한계를 넘어 확장합니다.[^elastic] |

## 2. v1·v2·v3는 어떻게 나뉘어 있을까요

### 엔진 버전별로 쓸 수 있는 플래너

| 플래너 | 파라미터 참조 표의 지원 엔진 | 기본값 | 처리하는 명령 |
| --- | --- | --- | --- |
| v1 | 5.0 | 5.0의 기본값 | 모든 명령 |
| v2 | 5.0 (엔진 패치 3.0.15902 이상) | 직접 켜야 함 | `find`, `update`, `delete`, `findAndModify` |
| v3 | 8.0 | 8.0의 기본값 | 위 명령과 `aggregate`, `distinct` |

v2는 2025년 10월 28일에 5.0용으로 발표됐습니다.[^wn-v2] 쓰려면 클러스터가 5.0의 엔진 패치 3.0.15902 이상이어야 하고, v2를 기본 플래너로 고르는 일은 사용자가 직접 해야 합니다.[^qp-v2] 5.0.2 릴리스 노트도 v1을 기본(default)으로 적습니다.[^relnotes]

v2는 `find`, `update`, `delete`, `findAndModify` 같은 기본 명령을 최적화합니다. `aggregate`와 `distinct` 명령은 v2를 켜도 v1이 처리합니다.[^qp-v2] 그래서 5.0에서 v2를 켠 뒤에도 집계 파이프라인의 실행 계획은 v1 기준입니다.

v3는 2025년 11월에 나온 DocumentDB 8.0에 들어 있고, 8.0을 고르면 기본 플래너가 v3입니다.[^qp-v3][^relnotes] v3는 v2를 바탕으로 만들어졌고 최적화 범위를 집계와 `distinct`까지 넓혔습니다.[^blog-80] 클러스터 파라미터 참조 표는 v3를 “find, update, 집계 연산자를 개선한 플래너”로 설명합니다.[^params] v3는 8.0에서만 쓸 수 있습니다.[^pcf]

Elastic Cluster에서는 v2와 v3를 지원하지 않고 v1으로 처리합니다.[^qp-v2][^qp-v3]

{% include diagram.html src="documentdb-planner-versions.svg" caption="5.0은 v2를 켜도 집계·distinct는 v1이 맡고, 8.0은 v3가 둘 다 처리한다" %}

### 어떤 플래너가 처리했는지 확인하는 법

`explain()` 출력의 `queryPlanner.plannerVersion`에 그 쿼리를 처리한 플래너 버전이 나옵니다. v2로 처리한 쿼리는 `plannerVersion: 2`, v3로 처리한 `distinct`는 `plannerVersion: 3`으로 표시됩니다.[^qp-v2][^qp-v3][^blog-v2]

```javascript
db.foo.find({ "name": "bar" }).explain()
// queryPlanner: { plannerVersion: 2, namespace: 'test.foo', winningPlan: { ... } }
```

5.0에서 v2를 켰더라도 `aggregate` 명령은 v1이 처리하므로 집계 파이프라인의 출력에서는 `plannerVersion: 2`가 보이지 않을 수 있습니다. 확인은 바꾸려는 쿼리마다 따로 합니다.

## 3. v2는 v1보다 무엇이 나아졌을까요

### 작은 예로 보는 차이: `$in`과 복합 인덱스

AWS가 v2를 소개하며 든 예입니다.[^blog-v2] 인덱스는 `{x: 1, y: 1}` 복합 인덱스 하나이고, 쿼리는 `x`가 2이면서 `y`가 1~4 중 하나인 문서를 `x`, `y` 순으로 정렬해 가져옵니다.

```javascript
db.foo.createIndex({ "x": 1, "y": 1 })
db.foo.find({ "x": 2, "y": { $in: [1, 2, 3, 4] } }).sort({ x: 1, y: 1 })
```

같은 예에서 v1과 v2가 고른 실행 계획은 이렇습니다(블로그 출력을 간추려 다시 적었습니다).

```text
v1: SUBSCAN → SORT(x:1, y:1) → COLLSCAN
v2: IXSCAN(x_1_y_1, indexCond: x = 2 AND y $in [1, 2, 3, 4])
```

v1은 컬렉션을 모두 읽고(`COLLSCAN`) 정렬 단계(`SORT`)를 거쳤습니다. v2는 복합 인덱스를 스캔하는 계획(`IXSCAN`)을 고르고 정렬 단계를 없앴습니다.[^blog-v2][^qp-v2]

정렬 단계가 사라지는 이유는 숫자로 이렇게 설명할 수 있습니다. 설명을 위해 문서가 1,000,000개이고, 그중 `x`가 2이고 `y`가 1, 2, 3, 4 중 하나인 문서가 40개라고 가정해 봅시다.

- v1 계획: 문서 1,000,000개를 모두 읽고(`COLLSCAN`), 정렬 단계(`SORT`)를 거쳐 조건에 맞는 40개를 돌려줍니다. 공개된 출력만으로는 조건을 정렬 전에 거르는지 뒤에 거르는지 알 수 없습니다.
- v2 계획: `{x: 1, y: 1}` 인덱스에서 `(2, 1)`, `(2, 2)`, `(2, 3)`, `(2, 4)` 네 구간만 차례로 읽습니다. 인덱스는 `x` 다음 `y` 순으로 정렬돼 있으므로 네 구간을 `y`가 작은 쪽부터 읽으면 결과가 이미 `{x: 1, y: 1}` 순서입니다. 그래서 따로 정렬할 일이 없습니다.

AWS 블로그는 이 밖에도 `$in`에 원소가 100개를 넘게 들어가는 쿼리가 멀티키 인덱스를 쓸 때 성능이 나아진다고 적습니다.[^blog-v2][^qp-v2]

### 부정 연산자, `$type`, 중첩 `$elemMatch`

v2는 부정 연산자 `$nin`, `$ne`, `$not {$eq}`, `$not {$in}`과 `$type`, `$elemMatch`에 인덱스를 쓸 수 있게 했습니다.[^qp-v2] AWS 블로그의 `$nin` 예에서 v1은 `COLLSCAN`을, v2는 `FETCH` 아래의 `IXSCAN`을 골랐습니다.[^blog-v2]

```javascript
db.foo.createIndex({ "x": 1, "y": 1 })
db.foo.find({ "x": { $nin: [20, 30] } })
// v1: winningPlan: { stage: 'COLLSCAN' }
// v2: winningPlan: { stage: 'FETCH', inputStage: { stage: 'IXSCAN', indexName: 'x_1_y_1', ... } }

db.foo.createIndex({ "x.y": 1 })
db.foo.find({ "x": { $elemMatch: { "y": { $elemMatch: { "$gt": 3 } } } } })
```

### 부분 인덱스와 sparse 인덱스

`$exists: true`를 필터로 쓰는 부분 인덱스라면 v1에서는 쿼리에도 `$exists` 조건을 함께 적어야 이 인덱스를 썼습니다. v2는 `$exists`가 없어도 sparse 인덱스나 부분 인덱스를 씁니다.[^qp-v2][^blog-v2]

```javascript
db.foo.createIndex({ "email": 1 }, { partialFilterExpression: { "email": { $exists: true } } })

// v1에서 부분 인덱스를 쓰게 하려면
db.foo.find({ email: "example@fake.com", email: { $exists: true } })
// 문서 예시 그대로다. 셸에서는 같은 키가 겹쳐 뒤의 조건만 남는다
// v2에서는 이것으로 충분하다
db.foo.find({ email: "example@fake.com" })
```

조건이 부분 인덱스의 필터식과 똑같지 않아도 됩니다. 인덱스 필터가 `age < 50`일 때 v1은 쿼리 조건이 `age < 50`인 경우에만 이 인덱스를 썼고, v2는 `age < 30` 쿼리에도 씁니다.[^qp-v2] `age < 30`을 만족하는 문서는 모두 `age < 50`도 만족하므로 인덱스에 빠진 문서 중에는 답이 없습니다. v2는 `$elemMatch` 쿼리에서도 부분 인덱스를 읽습니다.[^qp-v2]

### 접두 `$regex`

v1에서 `$regex` 쿼리가 인덱스를 쓰게 하려면 애플리케이션 코드에 힌트를 줘야 했습니다. v2는 힌트 없이도 `$regex`에 인덱스 스캔을 씁니다.[^wn-v2][^qp-v2] 단, `^`로 시작하는 접두(prefix) 검색만 인덱스를 씁니다.[^qp-v2]

```javascript
db.col.createIndex({ x: 1 })
db.col.find({ x: /^x/ })   // v2: IXSCAN
db.col.find({ x: /x$/ })   // v2: COLLSCAN
```

MongoDB는 접두가 아닌 정규식에도 인덱스 스캔을 쓸 수 있다는 점이 다릅니다.[^qp-v2]

### 여러 조건이 걸린 쿼리와 멀티키 등호 조건

v2 문서는 다음 두 경우의 성능도 나아졌다고 적습니다.[^qp-v2]

- 필터 조건이 여러 개인 쿼리. 문서 크기가 8KB를 넘는 컬렉션에서 특히 나아졌다고 합니다.
- 멀티키 필드에 등호 조건을 건 쿼리. 예: `{x: 1, y: 1}` 인덱스에서 배열 필드 `x`에 `x: 2`, `y`에 `$gt: 1`을 건 경우.

아래는 첫 번째 경우(필터 조건이 여러 개인 쿼리)에 대한 v2 문서의 예입니다.

```javascript
db.foo.find({ $and: [{ "x": { $gt: 1 }, "y": { $gt: 3 }, "z": { $lt: 10 }, "t": { $lt: 100 } }] })
```

### `explain()` 출력에 `indexCond`와 `filter`가 생겼습니다

v2의 `explain()`에는 `indexCond`와 `filter` 필드가 나올 수 있습니다. `indexCond`는 인덱스로 거른 조건이고, `filter`는 읽어 온 뒤에 다시 확인한 조건입니다. 아래는 `price_1` 인덱스를 고른 같은 쿼리를 v1과 v2에서 실행한 출력입니다.[^qp-v2]

```javascript
db.col.find({ $and: [{ price: { $eq: 300 } }, { item: { $eq: "apples" } }] }).explain()

// v2
"winningPlan" : {
  "stage" : "IXSCAN", "indexName" : "price_1", "direction" : "forward",
  "indexCond" : { "$and" : [ { "price" : { "$eq" : 300 } } ] },
  "filter" : { "$and" : [ { "item" : { "$eq" : "apples" } } ] }
}
// v1
"winningPlan" : { "stage" : "IXSCAN", "indexName" : "price_1", "direction" : "forward" }
```

v1 출력만으로는 `item` 조건을 어디서 확인했는지 알 수 없습니다. v2 출력에서는 `price`는 인덱스로, `item`은 읽어 온 문서에서 걸렀다는 것이 드러납니다.

### “최대 10배”에는 어떤 조건이 붙어 있을까요

AWS는 v2가 이전 플래너보다 최대 10배 빠르다고 발표했습니다. 발표문과 v2 문서가 밝힌 범위는 **인덱스를 쓰는 `find`와 `update` 연산**입니다.[^wn-v2][^qp-v2] AWS 블로그는 `$nin`, `$ne`, `$not`, 중첩 `$elemMatch`를 쓰는 쿼리가 인덱스를 쓸 때 최대 10배를 기대할 수 있다고 설명합니다.[^blog-v2] 성능 향상은 주로 더 나은 인덱스 계획을 고르고 부정 연산자 등에 인덱스 스캔을 쓰게 된 데서 나온다고 합니다.[^qp-v2]

`aggregate`와 `distinct`는 v2를 켜도 v1이 처리하므로 이 범위에 들지 않습니다.[^qp-v2]

## 4. v2에서는 무엇이 다르게 동작할까요

### 제약

- Elastic Cluster에서는 v2를 쓸 수 없고 v1이 쓰입니다.[^qp-v2]
- `aggregate`와 `distinct` 명령은 v1으로 처리합니다.[^qp-v2]
- 일부 쿼리 모양에는 plan cache filter를 걸 수 없습니다(5절).[^qp-v2]

### 결과가 v1과 달라지는 경우

v2 문서는 v1·v2·MongoDB의 동작이 다른 경계 사례와, v2가 MongoDB에 맞춘 동작을 따로 듭니다.[^qp-v2] 그중 애플리케이션에서 마주치기 쉬운 것을 골랐습니다.

| 경우 | v1 | v2 |
| --- | --- | --- |
| `{x: 100}` 문서를 같은 값으로 update | `nModified`가 바뀜 (MongoDB와 같음) | 같은 값으로 바꾸면 `nModified`가 바뀌지 않음 |
| `$(update)`를 `$setOnInsert`와 함께 씀 | 오류 (MongoDB와 같음) | 오류가 나지 않음 |
| 없는 필드를 `$rename` | 바뀌는 것 없음 (MongoDB와 같음) | 오류 |
| 맞지 않는 인덱스로 `hint()` | 오류 없음 (MongoDB와 같음) | 오류 |
| 프로젝션에 문자열 값 `{x: "string"}` | 그 필드를 제외 | 문자열 값을 그대로 출력 (MongoDB와 같음) |
| 하위 문서 프로젝션 `{"x": {"y": 1}}` | 오류 | 허용 (MongoDB와 같음) |
| 필터 없는 쿼리에 `hint("x_1")` | 오류 | 허용 (MongoDB와 같음) |

맞지 않는 인덱스로 `hint()`를 준 경우를 예로 들면, `{x: {$gt: 2}}`를 필터로 쓰는 부분 인덱스 `x_1`에 `find({x: 1}).hint("x_1")`을 보내면 v2는 `"Cannot use Hint for this Query..."` 오류를 냅니다.[^qp-v2] 이 쿼리의 답인 `{x: 1}` 문서가 부분 인덱스에 들어 있지 않기 때문입니다.

문서에는 위치 연산자 `$`로 배열 원소를 고치는 update 사례도 실려 있습니다. v2가 v1이나 MongoDB와 다른 원소를 고치거나 아무것도 고치지 않는 경우입니다.[^qp-v2] DML(Data Manipulation Language) 감사 로그의 형식도 v1과 조금 다릅니다.[^qp-v2] 감사 로그를 파싱하는 도구가 있다면 v2로 바꾸기 전에 확인합니다.

## 5. plan cache filter는 무엇이고 어떻게 쓸까요

### 쓸 인덱스를 서버에서 고정합니다

plan cache filter는 index filter라고도 부릅니다. 특정 쿼리 모양을 처리할 때 플래너가 고려할 인덱스를 지정한 목록으로 제한하는 기능입니다.[^pcf] v2에서 처음 지원하고 v3에서도 씁니다.[^qp-v2][^qp-v3]

애플리케이션의 `hint()`와 다른 점은 데이터베이스 명령으로 서버에 설정한다는 것입니다. 그래서 어떤 쿼리가 갑자기 느린 인덱스를 고르기 시작했을 때, 코드를 배포하지 않고 서버에서 바로 완화할 수 있습니다.[^pcf]

쿼리 모양은 값을 지운 형태라서 값만 다른 쿼리는 필터 하나로 함께 묶입니다. 아래 명령은 `foo` 컬렉션에서 `a`와 `b`에 각각 등호 조건을 걸고 정렬은 없는 모양에 `a_1` 인덱스만 쓰게 합니다.[^pcf]

```javascript
db.runCommand({ planCacheSetFilter: "foo",
                query: { a: 1, b: 1 },
                sort: {},
                indexes: [ "a_1" ] })
```

이 필터는 `{a: 1, b: 1}`에도, `{a: 6, b: 10}`에도 적용됩니다. 같은 모양에 필터를 다시 설정하면 이전 필터를 덮어씁니다.[^pcf] 목록은 `planCacheListFilters`로 보고, 삭제는 `planCacheClearFilters`로 합니다. `planCacheListFilters` 출력에서는 값이 `"@"`로 표시됩니다.[^pcf]

```javascript
db.runCommand({ planCacheListFilters: "foo" })
db.runCommand({ planCacheClearFilters: "foo" })                                   // 컬렉션의 필터 전부
db.runCommand({ planCacheClearFilters: "foo", query: { a: 1 }, sort: {} })        // 정렬 없는 그 모양만
```

### 적용됐는지는 `explain()`의 두 필드로 봅니다

- `indexFilterSet`: 그 쿼리 모양에 필터가 있으면 `true`입니다.
- `indexFilterApplied`: 필터 목록의 인덱스로 계획을 세웠을 때만 `true`입니다.

5.0.2·8.0.2부터는 필터를 지원하는 모든 명령의 `explain()`과 프로파일러 출력에 두 필드가 나옵니다. 그 전 마이너 버전에서는 `find` 명령에만 나옵니다.[^pcf]

필터가 있어도 목록의 인덱스로 그 쿼리를 처리할 수 없으면, 플래너는 필터 없이 다시 계획을 세웁니다. 이때는 `indexFilterSet`이 `true`, `indexFilterApplied`가 `false`입니다.[^pcf] 다음 경우에 그렇습니다.

- 목록의 인덱스가 쿼리 필드를 다루지 못할 때
- 그 인덱스가 없을 때
- `$regex` 패턴이 접두가 아니거나 대소문자를 무시하는 패턴일 때[^pcf]

필터는 `hint()`보다 먼저 적용됩니다. 힌트가 필터 목록에 있는 인덱스를 가리키면 그 인덱스를 쓰고, 목록에 없는 인덱스를 가리키면 힌트를 무시하고 목록 안에서 비용으로 고릅니다.[^pcf]

### 재시작과 패치를 거쳐도 남습니다

DocumentDB의 plan cache filter는 인스턴스를 재시작하거나 엔진 패치를 적용해도 남아 있습니다. 컬렉션을 삭제하면 그 컬렉션의 필터도 사라집니다. 인덱스를 삭제해도 필터의 인덱스 이름은 그대로 남고 같은 이름으로 인덱스를 다시 만들면 다시 후보가 됩니다.[^pcf]

재시작 뒤에 필터가 남는지는 MongoDB와 다르고, v2 문서에도 이 차이가 나옵니다. 두 제품을 비교하면 다음과 같습니다.

| 항목 | DocumentDB | MongoDB |
| --- | --- | --- |
| 재시작 후 유지 | 유지됨 | 서버 프로세스가 도는 동안만 있고, 종료하면 사라짐[^mongo-pcsf] |
| 필터에 프로젝션·collation 지정 | v2는 지원하지 않음[^qp-v2] | 지원함[^qp-v2] |

MongoDB는 8.0부터 index filter를 deprecated로 두고 대신 query settings(`setQuerySettings`)를 쓰라고 안내합니다.[^mongo-pcsf]

### 어떤 명령과 쿼리 모양에 걸 수 있을까요

필터를 걸 수 있는 명령은 플래너 버전과 마이너 버전에 따라 다릅니다.[^pcf]

| 명령 | 최소 플래너 버전 | 최소 마이너 버전 |
| --- | --- | --- |
| `find`, `count` | 2.0 | 5.0.0, 8.0.0 |
| `update`, `delete`, `findAndModify` | 2.0 | 5.0.2, 8.0.2 |
| `distinct` | 3.0 | 8.0.0 |
| `aggregate` | 3.0 | 8.0.2 |

`aggregate`는 파이프라인 맨 앞의 `$match`가 조건을, 바로 뒤의 `$sort`가 정렬을 정합니다. 모양은 최적화된 파이프라인 기준이라 맨 앞에 붙은 `$match` 두 개는 `$and` 조건 하나로 합쳐진 모양에 필터를 걸어야 합니다. 8.0.2부터는 `$lookup`·`$graphLookup`이 외부 컬렉션을 읽을 때, 그 컬렉션에 건 필터가 쓸 인덱스를 정합니다.[^pcf][^qp-v3]

5.0.2와 8.0.2부터는 `$text`, `$near`·`$nearSphere`, `$geoWithin`·`$geoIntersects`, 필드에 직접 쓴 `$regex`가 들어간 쿼리 모양에도 필터를 걸 수 있습니다.[^pcf] `$jsonSchema`, `$expr`, `$sampleRate`를 쓰는 모양에 필터를 설정하면 오류 코드 303으로 실패합니다. 다음 두 모양도 설정이 실패하고, 이런 쿼리는 필터 없이 계획됩니다.[^pcf]

- `$in`, `$nin`, `$all` 안에 `$regex`가 들어간 모양
- 정렬이 `{$natural: 1}`인 모양

## 6. v3는 무엇을 더할까요

### 8.0의 기본 플래너이고, 집계와 `distinct`까지 다룹니다

DocumentDB 8.0은 2025년 11월 11일에 엔진 패치 4.0.4448로 나왔고, MongoDB 8.0 API 드라이버를 지원합니다.[^relnotes] 이 버전에 들어간 v3는 집계 스테이지 연산자로 성능 개선을 넓히고 집계 파이프라인 최적화와 `distinct` 명령을 지원합니다.[^relnotes][^wn-80]

v3 문서는 v3가 집계 스테이지 21개를 지원하고, 그중 6개는 8.0에서 새로 추가된 `$replaceWith`, `$vectorSearch`, `$merge`, `$set`, `$unset`, `$bucket`이라고 적습니다. collation, view, `$pow`, `$rand`, `$dateTrunc`, `$dateToParts`, `$dateFromParts`도 v3에서 씁니다.[^qp-v3] 릴리스 노트에는 v3가 처리하는 스테이지가 늘어난 기록이 있습니다.[^relnotes]

- 2026-04-20 패치: `$out`, `$collStats`, `$indexStats`, `$geoNear`
- 8.0.1: `$sortByCount`, `$listSearchIndexes`
- 8.0.2: `$setWindowFields`, `$bucketAuto`, `$facet`, `$graphLookup`, 상관 `$lookup` 하위 쿼리

`$vectorSearch` 스테이지는 v1이 지원하지 않습니다. v3에서는 `$vectorSearch`가 파이프라인의 첫 스테이지가 아니어도 동작합니다. 같은 경우 MongoDB는 오류를 냅니다.[^qp-v3]

### 집계 파이프라인 최적화 세 가지

**`$match`를 앞으로 당깁니다.** 아래 파이프라인은 `$project`로 필드를 고른 뒤 `$match`로 거릅니다. `customerId`는 원래 문서에 있는 필드이므로 v3는 내부에서 `$match`를 `$project` 앞으로 옮겨 실행합니다. 뒤 스테이지가 처리할 문서 수가 줄어듭니다.[^qp-v3]

```javascript
db.orders.aggregate([
  { $project: { customerId: 1, orderDate: 1, totalAmount: 1 } },
  { $match: { customerId: { $gt: 1000 } } }
])
// v3는 내부에서 이렇게 바꿔 실행한다
// [ { $match: { customerId: { $gt: 1000 } } }, { $project: { ... } } ]
```

주문이 100,000건이고 그중 `customerId > 1000`인 주문이 10,000건이라고 가정해 봅시다. 원래 순서에서는 `$project`가 100,000건을 처리한 뒤 `$match`가 10,000건을 남깁니다. 순서를 바꾸면 `$match`가 먼저 10,000건을 남기고, `$project`는 10,000건만 처리합니다.

**`$lookup`과 `$unwind`를 합칩니다.** 두 스테이지가 같은 필드를 다루면 v3는 둘을 하나로 묶어 처리해 중간 데이터를 덜 만듭니다.[^qp-v3] 2026-04-20 패치부터는 `$unwind`에 `includeArrayIndex`가 있어도 합칩니다.[^relnotes]

```javascript
db.orders.aggregate([
  { $lookup: { from: "products", localField: "productId", foreignField: "_id", as: "productInfo" } },
  { $unwind: "$productInfo" },
  { $project: { orderDate: 1, "productInfo.name": 1, "productInfo.price": 1 } }
])
```

**`distinct`에 DISTINCT_SCAN을 씁니다.** 서로 다른 값이 적은(카디널리티가 낮은) 필드에 인덱스가 있으면, v3는 인덱스만 읽는 `IXONLYSCAN` 위에서 `DISTINCT_SCAN`으로 고유값을 뽑는 계획을 고를 수 있습니다.[^qp-v3]

```javascript
db.explain().products.distinct("category")
// "plannerVersion" : 3,
// "winningPlan" : { "stage" : "AGGREGATE",
//   "inputStage" : { "stage" : "DISTINCT_SCAN",
//     "inputStage" : { "stage" : "IXONLYSCAN", "indexName" : "category_1", "direction" : "forward" } } }
```

8.0.2에서는 `find`의 여러 필드 index-only scan, `$group` 같은 집계 스테이지의 index-only scan, 증분 정렬(incremental sort), `$expr` 조건의 인덱스 스캔이 v3에 더해졌습니다.[^relnotes]

### “최대 2배”와 “최대 7배”는 무엇과 비교한 값일까요

v3 문서는 v3가 5.0의 v2보다 전체적으로 최대 2배 성능이 나아졌다고 밝힙니다.[^qp-v3] AWS의 8.0 블로그는 같은 2배에 더해 집계 파이프라인의 쿼리 지연이 최대 7배 빨라졌다고 씁니다.[^blog-80] 8.0 발표문은 7배를 “쿼리 지연”의 개선으로 적고, 집계로 한정하지 않습니다.[^wn-80]

블로그의 예시 측정은 py-tpcc로 만든 데이터를 r6g.2xlarge 인스턴스에서 5.0과 8.0의 기본 설정으로 돌린 것입니다.[^blog-80] 예를 들어 저카디널리티 인덱스 필드의 `distinct`는 5.0에서 5,285ms, 8.0에서 6ms가 걸렸습니다.[^blog-80] 이 비교는 엔진 버전과 기본 설정을 함께 바꾼 결과입니다.

### v1과 결과가 달라지는 경우

v3 문서도 v1과 결과가 다른 경계 사례를 듭니다.[^qp-v3]

| 경우 | v1 | v3 (MongoDB와 같음) |
| --- | --- | --- |
| 빈 컬렉션이나 앞 스테이지가 문서를 모두 거른 경우 | `"field": 0` 같은 출력을 냄 | 출력 없음 |
| 앞 스테이지가 n개보다 적게 낸 뒤 `{$skip: n}` | 건너뛰지 않음 | 개수와 상관없이 건너뜀 |
| `$lookup`의 외부 컬렉션이 없음 | 오류 | 빈 컬렉션으로 보고 실행 |

파이프라인에 `$search`를 두 번 쓰는 것은 v1만 허용하고, v2·v3는 오류를 냅니다. MongoDB는 지원하지 않습니다.[^qp-v3]

v3 문서는 v1에서는 쓸 수 있는 `planHint`를 v3에서는 쓸 수 없고, v3는 내부 최적화로 계획을 고른다고 적습니다.[^qp-v3] Elastic Cluster에서는 v3도 쓸 수 없고 v1으로 처리합니다.[^qp-v3]

## 7. 플래너는 어떻게 켜고 되돌릴까요

### 5.0에서 v2를 켜는 순서

**① 엔진 패치 버전을 확인합니다.** 3.0.15902 이상이어야 합니다.[^qp-v2] 클러스터에 접속해 다음 명령을 실행합니다.[^relnotes]

```javascript
db.runCommand({ getEngineVersion: 1 })
```

5.0.2 이상이면 `5.0.2+3.0.12345`처럼 마이너 버전과 엔진 패치 버전이 `+`로 이어진 문자열이 나오고, 그 전 버전에서는 `3.0.12345`처럼 엔진 패치 버전만 나옵니다.[^relnotes] 버전이 낮으면 엔진 패치 업데이트부터 합니다.[^qp-v2]

**② 커스텀 파라미터 그룹을 씁니다.** AWS 블로그는 v2를 켜려면 클러스터가 커스텀 파라미터 그룹을 써야 한다고 적습니다.[^blog-v2] 값을 바꾸는 절차는 파라미터 그룹 문서에 있습니다.[^pg-modify] 파라미터 그룹을 고치려면 IAM 권한도 필요합니다.[^qp-v2]

**③ 플래너 파라미터를 `2.0`으로 바꾸고 Apply immediately를 고릅니다.** 파라미터 참조 표와 AWS 블로그가 쓰는 이름은 `planner_version`입니다.[^params][^blog-v2] v2 문서는 같은 파라미터를 ‘plannerVersion’이라고 부릅니다.[^qp-v2] 값은 `1.0`, `2.0`, `3.0` 중 하나이고 적용 유형은 동적(Dynamic)입니다.[^params]

v2 문서는 Apply at reboot를 고르면 다음 재부팅까지 바뀌지 않는다고 적습니다.[^qp-v2] 파라미터 참조 문서는 동적 파라미터가 Apply immediately 설정과 상관없이 바로 적용된다고 설명합니다.[^params] Apply immediately를 고르면 두 설명 모두에서 바로 적용됩니다.

```bash
aws docdb modify-db-cluster-parameter-group \
    --db-cluster-parameter-group-name my-docdb50-params \
    --parameters "ParameterName=planner_version,ParameterValue=2.0,ApplyMethod=immediate"
```

`ApplyMethod`에 쓸 수 있는 값은 `immediate`와 `pending-reboot`입니다.[^pg-modify] 위 명령의 파라미터 그룹 이름은 예시입니다.

**④ `explain()`으로 확인합니다.** 바꾸려던 쿼리의 출력에 `plannerVersion: 2`가 보이는지 살펴봅니다.[^blog-v2]

AWS 발표문은 이 변경에 클러스터 재시작이 필요 없고 다운타임도 없으며 필요하면 이전 플래너로 되돌릴 수 있다고 적습니다.[^wn-v2] 되돌릴 때는 같은 파라미터를 `1.0`으로 바꿉니다.[^params]

### 바꿀 때 조심할 점

- 워크로드가 돌고 있을 때 플래너 버전을 바꾸면 오류율이 오를 수 있습니다. v2 문서는 예정된 유지 관리 시간이나 트래픽이 적은 때 바꾸라고 권합니다.[^qp-v2] AWS 블로그는 실행 중인 쿼리가 취소될 수 있다고 적습니다.[^blog-v2]
- 글로벌 클러스터에서는 기본 리전과 보조 리전의 파라미터 그룹에 같은 플래너 값을 고릅니다. 리전마다 값이 다르면 쿼리 동작과 성능이 리전마다 달라질 수 있습니다.[^qp-v2][^qp-v3]

### 8.0에서는

8.0을 고르면 기본 플래너가 v3입니다.[^qp-v3] 파라미터 참조 표의 기본값도 `3.0`입니다.[^params] v3 문서는 8.0에서 기본 플래너를 바꿨다가 v3로 되돌리는 절차를 안내합니다. 같은 파라미터를 `3.0`으로 바꾸고 Apply immediately를 고르면 됩니다.[^qp-v3] 따로 바꾸지 않았다면 할 일이 없습니다.

### 5.0에서 8.0으로 올릴 때

5.0에서 8.0으로는 엔드포인트와 스토리지를 그대로 두는 제자리 메이저 버전 업그레이드(MVU)를 할 수 있습니다.[^mvu] 업그레이드하는 동안 클러스터를 쓸 수 없고 올린 뒤에는 이전 버전으로 내릴 수 없습니다. 글로벌 클러스터와 Elastic Cluster는 제자리 MVU를 지원하지 않습니다.[^mvu] AWS DMS(Database Migration Service)로 옮기는 방법도 있습니다.[^wn-80]

MVU 문서는 업그레이드 전에 대상 버전용 커스텀 파라미터 그룹을 준비하라고 권합니다. 지정하지 않으면 대상 버전의 기본 파라미터 그룹(`default.docdb8.0`)이 쓰입니다.[^mvu] 커스텀 파라미터 그룹이 없었다면 8.0용 기본 파라미터 그룹이 새로 만들어지고 v3가 자동으로 선택됩니다.[^mvu] 8.0용 커스텀 파라미터 그룹을 지정한다면 그 그룹의 `planner_version` 값을 확인해야 합니다.

8.0으로 올린 뒤에는 6절의 동작 차이를 기준으로 애플리케이션을 시험합니다. MVU 문서도 업그레이드한 클러스터에서 애플리케이션을 충분히 시험하라고 권합니다.[^mvu]

## 8. 바꾸기 전에 무엇을 확인할까요

- [ ] 클러스터가 5.0인지 8.0인지, 인스턴스 기반인지 Elastic Cluster인지 확인했다
- [ ] 5.0이면 `getEngineVersion`으로 엔진 패치가 3.0.15902 이상인지 확인했다
- [ ] 클러스터가 커스텀 파라미터 그룹을 쓰고, 그 그룹의 `planner_version` 값을 알고 있다
- [ ] 느린 쿼리의 `explain()`에서 `plannerVersion`과 `winningPlan`을 봤다. 집계라면 5.0에서는 v1이 처리한다는 점을 감안했다
- [ ] 4절·6절의 동작 차이(위치 연산자 update, `nModified`, `hint()` 오류, 프로젝션, `$skip`, `$lookup`)에 걸리는 코드가 있는지 시험 환경에서 확인했다
- [ ] DML 감사 로그를 파싱하는 도구가 v2 형식을 읽는지 확인했다
- [ ] 글로벌 클러스터라면 두 리전의 파라미터 그룹 값을 같게 맞췄다
- [ ] 트래픽이 적은 시간에 바꾸고, 되돌릴 값(`1.0` 또는 `3.0`)을 정해 두었다
- [ ] plan cache filter를 쓴다면 `planCacheListFilters`로 목록을 기록하고, `explain()`의 `indexFilterApplied`로 적용 여부를 확인했다(5.0.2·8.0.2 전에는 `find`만 확인 가능)

## 정리

- DocumentDB 5.0의 기본 플래너는 v1입니다. v2는 엔진 패치 3.0.15902 이상에서 커스텀 파라미터 그룹의 `planner_version`을 `2.0`으로 바꿔 켭니다.
- v2는 `find`·`update` 계열 명령에서 부정 연산자, `$type`, 중첩 `$elemMatch`, `$exists` 없는 부분 인덱스, 접두 `$regex`에 인덱스를 쓸 수 있고, `$in`과 복합 인덱스를 쓰면서 인덱스 순서로 정렬하는 쿼리에서 정렬 단계를 없앱니다. `aggregate`와 `distinct`는 여전히 v1이 처리합니다.
- v2와 v3에서는 몇몇 경계 사례의 결과가 v1과 다릅니다. v3 문서가 든 사례는 모두 MongoDB와 같아지는 쪽이지만 v2에는 `nModified`, `$setOnInsert`, `$rename`, 맞지 않는 `hint()`, 위치 연산자 update처럼 v1이 MongoDB와 같고 v2만 다른 경우가 있습니다. 4절 표에서는 일곱 건 중 네 건이 그렇습니다.
- plan cache filter는 쿼리 모양마다 쓸 인덱스를 서버에서 제한합니다. 재시작과 패치를 거쳐도 남고, `explain()`의 `indexFilterApplied`로 적용 여부를 확인합니다.
- DocumentDB 8.0의 기본 플래너는 v3입니다. v3는 `$match` 끌어올리기, `$lookup`·`$unwind` 합치기, `DISTINCT_SCAN`으로 집계와 `distinct`를 최적화합니다.
- “10배”, “2배”, “7배”는 모두 조건이 붙은 최댓값입니다. 내 쿼리에서 얼마나 달라지는지는 바꾸기 전후의 `explain()`과 실행 시간으로 직접 확인합니다.
- Elastic Cluster에서는 v2와 v3를 쓸 수 없고 v1이 처리합니다.

## 참고 자료

[^qp-v2]: [Query planner v2 — Amazon DocumentDB Developer Guide](https://docs.aws.amazon.com/documentdb/latest/devguide/query-planner.html). 2026-12-11 조회. 전제 조건(엔진 패치 3.0.15902), 선택 절차, 권장 사항, 제약, `find`·`update` 개선 항목, plan cache filter 지원 범위, v1·v2·MongoDB 동작 차이, `explain()`의 `indexCond`·`filter`.
[^qp-v3]: [Query planner v3 — Amazon DocumentDB Developer Guide](https://docs.aws.amazon.com/documentdb/latest/devguide/query-planner-v3.html). 2026-12-11 조회. 지원 스테이지 수와 8.0 신규 스테이지, v2 대비 최대 2배, 기본값, 제약(`planHint`, Elastic Cluster), 집계·`distinct` 최적화, v1·v3·MongoDB 동작 차이.
[^params]: [Amazon DocumentDB cluster parameters reference](https://docs.aws.amazon.com/documentdb/latest/devguide/cluster_parameter_groups-list_of_parameters.html). 2026-12-11 조회. 동적 파라미터의 적용 시점, `planner_version`의 기본값·허용값·적용 유형.
[^pg-modify]: [Modifying Amazon DocumentDB cluster parameters](https://docs.aws.amazon.com/documentdb/latest/devguide/cluster_parameter_groups-parameters.html). 2026-12-11 조회. 커스텀 파라미터 그룹의 값 변경 절차, `modify-db-cluster-parameter-group`의 `ApplyMethod` 값.
[^pcf]: [Plan cache filters — Amazon DocumentDB Developer Guide](https://docs.aws.amazon.com/documentdb/latest/devguide/plan-cache-filter.html). 2026-12-11 조회. 쿼리 모양의 정의, 지원 명령과 최소 버전, 지원·미지원 쿼리 모양, 설정·조회·삭제 명령, `indexFilterSet`·`indexFilterApplied`, 힌트·인덱스 삭제와의 관계, 재시작·패치 후 유지.
[^relnotes]: [Release notes — Amazon DocumentDB Developer Guide](https://docs.aws.amazon.com/documentdb/latest/devguide/release-notes.html). 2026-12-11 조회. `getEngineVersion` 명령, 5.0·8.0의 마이너 버전과 엔진 패치별 변경(8.0 출시 4.0.4448, 2026-04-20 패치, 8.0.1~8.0.3, 5.0.2), 5.0 엔진 패치 3.0.15902의 플래너 버전 2.0 도입.
[^mvu]: [Amazon DocumentDB in-place major version upgrade](https://docs.aws.amazon.com/documentdb/latest/devguide/docdb-mvu.html). 2026-12-11 조회. 업그레이드 중 사용 불가·되돌릴 수 없음·글로벌 클러스터와 Elastic Cluster 미지원, 대상 버전 파라미터 그룹 준비, 8.0으로 올린 뒤 바뀌는 것(플래너 버전 3 선택), 업그레이드 후 시험.
[^wn-v2]: [Amazon DocumentDB (with MongoDB compatibility) announces upgraded query planner that can run queries up to 10x faster — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2025/10/new-query-planner/). 2025-10-28 게시. 인덱스를 쓰는 `find`·`update` 기준 최대 10배, `$regex` 힌트 불필요, 재시작·다운타임 없음과 되돌리기.
[^wn-80]: [Announcing Amazon DocumentDB (with MongoDB compatibility) version 8.0 — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2025/11/documentdb-8-o/). 2025-11-14 게시. 쿼리 지연 최대 7배, Planner Version 3, 신규 집계 스테이지, DMS를 통한 5.0→8.0 업그레이드.
[^blog-v2]: [Amazon DocumentDB (with MongoDB compatibility) introduces new query planner that delivers up to 10x performance improvements — AWS Database Blog](https://aws.amazon.com/blogs/database/amazon-documentdb-with-mongodb-compatibility-introduces-new-query-planner-that-delivers-up-to-10x-performance-improvements/). 2025-11-11 게시. `planner_version` 파라미터와 커스텀 파라미터 그룹, 실행 중 쿼리 취소 가능성, v1·v2 실행 계획 예시(`$nin`, 부분 인덱스, `$regex`, `$in`과 복합 인덱스).
[^blog-80]: [Turbocharge your applications with Amazon DocumentDB 8.0 — AWS Database Blog](https://aws.amazon.com/blogs/database/turbocharge-your-applications-with-amazon-documentdb-8-0/). 2026-04-02 게시. v2 대비 최대 2배와 집계 파이프라인 지연 최대 7배, py-tpcc 데이터와 r6g.2xlarge 기본 설정의 예시 측정.
[^mongo-pcsf]: [planCacheSetFilter (database command) — MongoDB Manual](https://www.mongodb.com/docs/manual/reference/command/planCacheSetFilter/). 2026-12-11 조회. index filter가 서버 프로세스 종료 후 사라진다는 설명, 8.0부터 deprecated와 query settings 권장.
[^elastic]: [Amazon DocumentDB elastic clusters: how it works](https://docs.aws.amazon.com/documentdb/latest/devguide/elastic-how-it-works.html). 2026-12-11 조회. 해시 기반 샤딩, 샤드와 샤드 키의 정의, 샤드 수와 vCPU 조정.
