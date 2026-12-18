---
date: 2026-12-18 13:56:36 +0900
title: "Amazon Aurora, 여러 DB 클러스터를 한 묶음으로 운영하는 데이터베이스 클러스터 그룹 PostgreSQL 프리뷰 공개"
category: news
subcategory: new release
excerpt: "AWS가 12월 17일 Aurora PostgreSQL용 데이터베이스 클러스터 그룹을 프리뷰로 공개했습니다. Aurora MySQL 프리뷰는 12월 2일에 먼저 나왔습니다. 여러 Aurora DB 클러스터를 그룹으로 묶어 웨이브 업그레이드와 같은 시점 복구를 함께 하고, 원하면 엔드포인트 하나로 요청을 데이터가 있는 클러스터에 보내고, 함께 있어야 할 데이터 묶음을 다른 클러스터로 온라인 이동합니다. 무엇이 되고 무엇이 아직 안 되는지, 블로그 글과 사용자 가이드가 다르게 적은 조건까지 정리합니다."
last_modified_at: 2026-12-18 13:56:36 +0900
permalink: /news/:title/
image: /assets/img/og/aurora-database-cluster-groups-preview.png
---

AWS가 12월 17일(미국 시간, 한국 시간 18일 새벽) Amazon Aurora PostgreSQL용 데이터베이스 클러스터 그룹(database cluster groups)을 퍼블릭 프리뷰로 공개했습니다.[^blog][^wn-pg] Aurora MySQL용 프리뷰는 그보다 앞서 AWS re:Invent 2026에서 발표됐고 What's New 공지는 12월 2일에 올라왔습니다.[^blog][^wn-mysql] 한마디로 **따로 돌던 Aurora DB 클러스터 여러 개를 한 그룹으로 묶어 함께 운영하고, 원하면 엔드포인트 하나로 요청을 데이터가 있는 클러스터에 보내 주는 관리형 계층**입니다. 그룹에 들어간 클러스터는 각자 엔드포인트를 가진 표준 Aurora DB 클러스터로 남습니다.[^blog][^ug] 애플리케이션은 지금처럼 각 클러스터에 직접 접속할 수 있습니다.[^blog][^ug]

> **한눈에 보기**
>
> - **무엇인가**: 여러 Aurora DB 클러스터를 그룹으로 묶는 관리형 그룹·라우팅 계층입니다. 그룹 안의 클러스터를 멤버 클러스터라고 부릅니다.[^blog][^ug]
> - **세 가지 기능**: 모든 그룹에 적용되는 공동 운영(웨이브 업그레이드·그룹 백업·같은 시점 복구·모니터링)과, 선택해서 켜는 라우팅·데이터 이동입니다.[^ug]
> - **어디서 쓰나**: Aurora PostgreSQL은 19.0 버전으로 미국 동부(오하이오) 리전의 Amazon RDS 데이터베이스 프리뷰 환경에서, Aurora MySQL은 8.4.900 버전으로 9개 리전에서 쓸 수 있습니다.[^blog][^ug]
> - **아직 프리뷰입니다**: AWS는 프리뷰를 운영 환경이 아닌 곳의 테스트·평가용이라고 밝혔습니다.[^blog] Aurora MySQL 8.4.900은 정식 출시(GA) 버전으로 업그레이드할 경로가 없습니다.[^limits] 데이터베이스 프리뷰 환경의 Aurora PostgreSQL DB 클러스터는 만든 지 60일 뒤 백업·스냅샷과 함께 삭제됩니다.[^ug][^preview-env]
> - **요금**: 프리뷰 동안 그룹·라우터·데이터 이동에는 추가 요금이 없습니다. 멤버 클러스터는 표준 Aurora 요금을 냅니다.[^blog][^ug] 라우팅을 켜면 AWS PrivateLink 인터페이스 엔드포인트가 만들어지는데 이 엔드포인트와 데이터 이동의 데이터 전송에는 요금이 붙습니다.[^blog][^ug]

이 글은 AWS Database Blog의 12월 17일 발표 글, Aurora MySQL(12월 2일)·Aurora PostgreSQL(12월 17일) What's New 공지, Amazon Aurora 사용자 가이드의 database cluster groups 장을 2026년 12월 18일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **Aurora DB 클러스터**: Amazon Aurora의 데이터베이스 단위입니다. 쓰기를 받는 라이터(writer)와 읽기용 리더(reader), 페일오버, 파라미터 그룹, 백업, 엔드포인트를 각자 가집니다.[^arch]
- **파티셔닝(partitioning)**: 데이터를 기준에 따라 나누는 방식입니다. 이 글에서는 여러 클러스터에 나눠 담는 경우를 말합니다. 예를 들어 고객 ID에 따라 고객 행을 서로 다른 클러스터에 둡니다. AWS는 하나의 라이터가 감당할 수 있는 쓰기량을 넘어서려고 이 방식을 쓰는 고객이 많다고 설명했습니다.[^blog] 같은 종류의 행을 여러 데이터베이스에 나눠 담는 방식을 흔히 샤딩(sharding)이라고도 부릅니다.
- **시점 복구(point-in-time restore)**: 백업을 이용해 과거의 특정 시각 상태의 데이터베이스를 만들어 내는 기능입니다. 이 기능에서는 원본 그룹을 그대로 두고 새 그룹으로 복구합니다.[^backup]
- **라우팅 키(routing key)**: 어떤 행을 어느 멤버 클러스터에 둘지 정하는 열(또는 열 묶음)입니다.[^ug]
- **CDC(change data capture)**: 원본 데이터베이스에서 커밋된 변경을 읽어 다른 곳에 그대로 반영하는 방식입니다.
- **데이터베이스 프리뷰 환경**: Aurora PostgreSQL의 출시 전 버전을 시험해 보도록 Amazon RDS가 따로 운영하는 환경입니다. 프리뷰 버전은 운영 환경에 쓸 수 없고 만든 DB 인스턴스와 DB 클러스터는 60일 뒤 백업·스냅샷과 함께 삭제됩니다.[^preview-env]

![Aurora 데이터베이스 클러스터 그룹 구조. 라우팅을 켜고 연결 문자열을 바꾸면 애플리케이션은 VPC 서브넷에 만들어진 라우팅 엔드포인트로 접속하고, AWS가 관리하는 라우팅 계층이 문장마다 멤버 클러스터 A·B·C 중 하나의 라이터로 보낸다. 멤버 클러스터 사이에는 선택 기능인 콜로케이션 단위 데이터 이동이 있고, 애플리케이션은 각 멤버 클러스터에 직접 접속할 수도 있다. 아래에는 라우팅 없이도 적용되는 웨이브 업그레이드·같은 시점 복구 같은 그룹 공동 운영과 CloudWatch 지표가 있다](/assets/img/aurora-cluster-groups/architecture.webp)

## 클러스터가 늘수록 운영이 어려워지는 문제를 겨냥했다

AWS는 발표 글에서 하나의 애플리케이션이 여러 Aurora DB 클러스터에 걸쳐 도는 경우가 흔하다고 설명했습니다. 업무 기능마다 클러스터를 나누기도 하고 하나의 라이터가 감당하는 쓰기량을 넘어서려고 데이터를 여러 클러스터에 파티셔닝하기도 합니다.[^blog]

AWS가 꼽은 어려움은 운영 쪽입니다. 업그레이드·설정 변경·유지 관리를 클러스터마다 따로 계획하고 실행해야 합니다. 한 번의 업무 트랜잭션이 여러 클러스터에 기록된다면 클러스터 하나만 복구해서는 부족하므로 복구를 세심하게 조율해야 합니다. 데이터를 파티셔닝한 애플리케이션은 요청마다 그 데이터를 가진 클러스터를 찾아가는 라우팅 로직이 필요합니다.[^blog] 클러스터를 추가하거나 데이터를 재배치할 때마다 그 로직을 고쳐야 합니다.[^blog]

AWS는 게임 예를 들었습니다. 플레이어의 구매 기록과 그 구매로 얻은 이용 권한이 서로 다른 클러스터에 있을 때, 두 클러스터를 서로 다른 시점으로 복구하면 플레이어가 산 것을 쓰지 못하게 될 수 있다는 것입니다.[^blog]

## 공동 운영: 웨이브 업그레이드, 같은 시점 복구, 묶음 모니터링

공동 운영은 모든 그룹에 적용됩니다. 라우팅을 켜지 않아도 쓸 수 있습니다.[^ug]

**웨이브 업그레이드.** 마이너 버전 업그레이드, 엔진 패치, 운영체제 업데이트를 최대 10개의 웨이브(wave)로 나눠 그룹의 유지 관리 기간 안에 진행합니다. 웨이브는 번호 순서대로 하나씩 돌고 같은 웨이브 안의 멤버 클러스터는 동시에 업그레이드됩니다. 웨이브를 지정하지 않은 멤버 클러스터는 첫 웨이브에 들어갑니다.[^upg][^blog] 업그레이드 전에는 모든 멤버 클러스터에서 사전 점검을 돌리고 하나라도 실패하면 어느 멤버 클러스터에도 패치를 적용하기 전에 업그레이드를 멈춥니다.[^upg] 시작한 그룹 업그레이드를 취소하는 API는 없고 웨이브 사이에 멈춰 검증하는 단계도 없습니다. 그룹은 메이저 버전을 업그레이드하지 않으며 그룹 단위 자동 마이너 버전 업그레이드도 지원하지 않습니다.[^upg][^limits]

**같은 시점 복구.** 그룹은 멤버 클러스터를 함께 백업하고 API 호출 한 번으로 관련 클러스터를 같은 시점으로 복구합니다.[^blog] 사용자 가이드에 따르면 복구한 그룹에는 한 트랜잭션의 행이 전부 들어 있거나 하나도 들어 있지 않습니다. 트랜잭션이 일부만 복구되는 일은 없습니다. 클러스터 사이의 커밋 순서도 지킵니다. 한 클러스터에 커밋하고 확인을 받은 뒤 다른 클러스터에 커밋했다면, 두 번째 변경이 든 복구본에는 첫 번째 변경도 들어 있습니다. 다만 어떤 멤버 클러스터에 DB 인스턴스가 없거나 라이터가 멈추는 등의 문제가 생긴 뒤 시각으로 복구하면, 그 클러스터는 문제가 생긴 시점인 자신의 최신 복원 가능 시각까지만 복구됩니다.[^backup] 복구는 원본 그룹을 그대로 두고 새 그룹을 만듭니다.[^backup] 그룹 백업에서 멤버 클러스터 일부만 골라 복구할 수는 없습니다.[^backup][^limits]

AWS 블로그는 그룹에 넣은 클러스터에서 바뀌는 것은 시간 기반 동시성 제어(time-based concurrency control)를 켜는 것 하나뿐이라고 밝혔습니다. 이것이 그룹이 백업과 같은 시점 복구를 조율할 때 쓰는 공통 시간 기준이 되며 AWS는 부작용이 없다고 설명했습니다.[^blog] 사용자 가이드는 이와 달리 멤버가 된 클러스터에 적용되는 변화를 여럿 적었습니다. 클러스터가 들어갈 때 라우팅·데이터 이동에 필요한 내부 엔진 설정이 DB 인스턴스마다 들어가고, 라우팅된 문장은 라이터에서만 돌며, 업그레이드는 그룹과 함께 합니다.[^arch]

**모니터링.** 멤버 클러스터마다 자체 Amazon CloudWatch 지표·경보·로그와 CloudWatch Database Insights가 그대로 남습니다. 그룹은 여기에 멤버 클러스터를 합친 CloudWatch 화면과 처리량·연결 수·지연 시간 같은 라우터 지표를 더합니다.[^blog] Aurora PostgreSQL의 프리뷰 환경은 Performance Insights를 지원하지 않습니다.[^ug]

## 라우터는 엔드포인트 하나로 요청을 데이터가 있는 클러스터에 보낸다

라우팅은 선택 기능입니다. 켜면 라우팅 엔드포인트가 하나 생기고 라우팅 계층이 요청마다 그 데이터를 가진 멤버 클러스터 하나로 보냅니다. AWS가 라우팅 계층을 관리하고 자동으로 확장합니다.[^ug] 라우팅을 켜도 기존 연결이 옮겨 가지는 않습니다. 애플리케이션의 연결 문자열을 라우팅 엔드포인트로 바꿔야 라우팅 계층을 거칩니다.[^ug] 멤버 클러스터에는 계속 직접 접속할 수 있습니다.[^ug]

AWS는 라우터가 연결 프록시 역할도 한다고 설명했습니다. 많은 클라이언트 연결을 훨씬 적은 데이터베이스 연결로 묶어(풀링·멀티플렉싱) 멤버 클러스터의 연결 부담을 던다는 것입니다.[^blog] 라우터는 DB 인스턴스와 별개인 서버리스 용량에서 돌며 연결·쿼리가 늘면 자동으로 확장한다고 AWS는 설명했습니다.[^blog] 라우팅 계층의 연결 풀링이나 용량은 사용자가 설정할 수 없습니다.[^limits]

데이터가 어디에 있는지는 사용자가 SQL로 알려 줍니다. 쓰는 구성 요소는 세 가지입니다.[^blog][^ug]

- **데이터 매핑(data mapping)**: 어떤 데이터베이스·스키마·테이블이 어느 멤버 클러스터에 있는지 기록합니다. Aurora MySQL은 데이터베이스·테이블 단위, Aurora PostgreSQL은 데이터베이스·스키마·테이블 단위입니다.[^ug]
- **스케일아웃 테이블(scaleout table)**: 여러 멤버 클러스터에 나뉜 테이블을 논리 테이블 하나로 묶습니다. 라우팅 키와 라우팅 함수로 행이 있는 클러스터를 찾습니다.[^ug][^arch]
- **콜로케이션(collocation)**: 함께 있어야 할 객체를 한 멤버 클러스터에 묶어 두는 논리 그룹입니다. 같은 콜로케이션 안의 테이블이면 여러 테이블에 걸친 트랜잭션도 한 멤버 클러스터에서 돕니다.[^ug]

라우팅 함수는 사용자 가이드와 What's New 공지 기준으로 `MOD`, `HASH`, `PREFIX`, `COLUMN`입니다.[^limits][^wn-pg] Aurora MySQL은 사용자 정의 라우팅 함수를 지원하지 않고, Aurora PostgreSQL은 SQL 본문을 가진 사용자 정의 라우팅 함수를 지원하지 않습니다.[^limits] AWS 블로그 글은 hash, modulo, array, column 함수라고 적어 `PREFIX` 자리에 array가 들어가 있습니다.[^blog]

AWS 블로그는 세션마다 라우팅 방식을 고를 수 있다고 설명합니다. 쿼리 라우팅 모드에서는 라우터가 문장마다 SQL을 분석해 대상 클러스터를 정합니다. 세션 고정(session-pinned) 모드에서는 사용자가 대상 클러스터를 정하고 라우터는 연결 프록시로만 일합니다.[^blog] 세션은 다시 접속하지 않고 두 모드를 오갈 수 있습니다.[^arch] Aurora PostgreSQL에는 문장을 분석하지 않고 멤버 클러스터 하나에 그대로 넘기는 패스스루(passthrough) 모드도 있습니다.[^blog] 사용자 가이드에 따르면 이 모드는 데이터베이스 수준 매핑이 있는 데이터베이스에 접속한 세션에 적용되고 접속할 때 정해집니다.[^arch] 어느 모드든 쿼리나 트랜잭션 하나는 멤버 클러스터 하나에서만 돕니다.[^blog]

라우팅 엔드포인트는 라이터 엔드포인트입니다. 라우팅된 문장은 각 멤버 클러스터의 라이터에서만 돌고 그룹용 리더 엔드포인트는 없습니다. 읽기 트래픽을 Aurora 복제본으로 보내려면 각 멤버 클러스터의 리더 엔드포인트에 직접 접속해야 합니다.[^arch]

{% include diagram.html src="aurora-cluster-groups-routing.svg" caption="라우팅 엔드포인트와 데이터 이동이 멤버 클러스터를 잇는 방식" %}

## 데이터 이동은 콜로케이션 하나를 다른 클러스터로 옮긴다

데이터 이동(data movement) 작업은 콜로케이션 하나를 한 멤버 클러스터에서 다른 멤버 클러스터로 옮깁니다. AWS 블로그는 시딩·CDC 복제·컷오버 세 단계로 설명하고, 사용자 가이드는 그 앞에 사전 점검 단계를 하나 더 둡니다.[^blog][^move]

1. **사전 점검(precheck)**: 이동을 막을 문제가 있는지 확인하고 대상 클러스터에 옮길 객체를 만듭니다.
2. **시딩(seeding)**: 원본 객체의 행을 대상 클러스터로 복사합니다.
3. **CDC 복제**: 원본에 계속 생기는 변경을 대상으로 복제해, 시딩이 끝난 뒤 두 사본을 맞춥니다.
4. **컷오버(cutover)**: 원본 객체의 읽기·쓰기를 막고 남은 변경을 복제한 뒤 소유권을 대상 클러스터로 넘깁니다.

시딩과 복제 동안 원본 클러스터는 읽기·쓰기를 계속 처리합니다.[^blog] AWS 블로그는 컷오버가 라우터를 쓰는 애플리케이션에 짧고 드러나지 않도록 설계됐다고 설명했습니다.[^blog] 사용자 가이드는 컷오버 동안 옮기는 객체에 대한 읽기·쓰기가 오류로 실패하므로 애플리케이션이 다시 시도해야 한다고 적습니다.[^ug][^move] Aurora PostgreSQL에서는 트랜잭션 안에서 이 오류를 받으면 `ROLLBACK`한 뒤 트랜잭션 전체를 다시 시도합니다. Aurora MySQL에서는 오류 코드에 따라 문장만 다시 시도하거나 트랜잭션 전체를 다시 시도합니다.[^move][^limits] 기본값에서는 복제 지연이 1초 이하가 되면 자동으로 컷오버하고, `MANUAL_CUTOVER = 1`로 시작하면 사용자가 명령을 내릴 때까지 복제 단계에 머뭅니다.[^move] 이동이 끝나면 데이터 매핑이 새 위치로 바뀌므로 라우팅 엔드포인트로 접속하는 애플리케이션은 연결 문자열을 바꾸지 않아도 됩니다.[^move][^blog]

사용자 가이드가 적은 제약도 있습니다.[^limits]

- 그룹 하나에서 데이터 이동 작업은 한 번에 하나만 돕니다.
- 작업 하나가 옮기는 양은 최대 테이블 10,000개, 인덱스를 포함한 테이블 데이터 1TiB입니다.
- 컷오버는 되돌릴 수 없습니다. 되돌리려면 반대 방향으로 새 이동 작업을 시작합니다.
- 데이터를 어디에 둘지는 사용자가 정합니다. Aurora는 데이터를 찾아 재배치하거나 클러스터를 나눠 주지 않습니다.

## 보안은 기존 Aurora 모델을 따른다

AWS에 따르면 멤버 클러스터마다 저장 데이터 암호화용 AWS KMS 키(고객 관리형 키 포함)를 그대로 씁니다. 클라이언트는 TLS로 라우터에 접속하고 라우터는 AWS가 관리하는 인증서로 멤버 클러스터와 상호 TLS(mutual TLS) 연결을 맺습니다. 그룹 API 작업은 AWS IAM이 권한을 확인합니다. 원래 클라이언트 사용자가 그대로 멤버 클러스터에 닿으므로 행 수준 보안, 소유권, 감사 로그에 실제 사용자가 남습니다.[^blog] 라우팅 엔드포인트는 TLS 1.2 또는 1.3을 요구하고 TLS 없는 연결은 거부합니다.[^arch] 라우터 사용자에 대한 IAM 데이터베이스 인증과 Kerberos 인증은 지원하지 않습니다.[^limits]

## 프리뷰에서 쓸 수 있는 곳과 제약

| 엔진 | 지원 버전 | 리전 |
| --- | --- | --- |
| Aurora PostgreSQL | 19.0 | 미국 동부(오하이오)의 Amazon RDS 데이터베이스 프리뷰 환경 |
| Aurora MySQL | 8.4.900 | 미국 동부(버지니아 북부·오하이오), 미국 서부(오레곤), 아시아 태평양(뭄바이·도쿄·말레이시아·태국), 유럽(아일랜드·스페인) |

위 표의 버전은 사용자 가이드 기준이고 두 버전 모두 프리뷰 버전입니다. AWS 블로그 글은 버전을 '이상'으로 적었습니다.[^ug][^blog] 사용자 가이드가 적은 주요 제약은 이렇습니다.[^limits]

- 그룹은 엔진 하나만 씁니다. 그룹을 만들 때 Aurora MySQL과 Aurora PostgreSQL 중에서 고르고 나중에 바꿀 수 없습니다.
- 그룹과 모든 멤버 클러스터는 같은 AWS 계정, 같은 리전에 있어야 합니다.
- 버스트 가능 인스턴스 클래스(`db.t2`, `db.t3`, `db.t4g`)는 쓸 수 없습니다. 프로비저닝 인스턴스와 Aurora Serverless v2를 쓸 수 있습니다. Serverless v2의 최소 용량은 0.5 ACU 이상이어야 합니다.
- 프리뷰에서는 DB 인스턴스가 없는 클러스터만 그룹에 들어가거나 나올 수 있습니다. 인스턴스를 지운 뒤 추가하고 들어간 뒤 인스턴스를 다시 만듭니다.
- 기본 할당량은 리전당 그룹 5개, 그룹당 멤버 클러스터 20개(AWS Support로 최대 1,000개까지 증가), 리전당 그룹 수동 스냅샷 10개입니다.
- 여러 클러스터에 걸친 쿼리·트랜잭션과 분산 트랜잭션은 지원하지 않습니다. 여러 클러스터에 걸친 전역 유니크 제약, 전역 인덱스, 외래 키도 지원하지 않습니다.
- Aurora 글로벌 데이터베이스에 속한 클러스터와 멤버 클러스터의 블루/그린 배포는 지원하지 않습니다.

시퀀스 값도 멤버 클러스터마다 따로 만들어집니다. Aurora MySQL의 `AUTO_INCREMENT`, Aurora PostgreSQL의 identity·serial 열 값이 클러스터 사이에서 겹칠 수 있으므로, 그룹 전체에서 유일해야 하는 키는 애플리케이션이 만들어야 합니다.[^ug]

이전 버전의 클러스터에 대해서는 두 문서의 설명이 다릅니다. AWS 블로그 글은 이전 버전 Aurora MySQL·Aurora PostgreSQL 클러스터를 먼저 각각 8.4와 19.0으로 업그레이드하라고 적고 Amazon RDS 블루/그린 배포가 도움이 될 수 있다고 덧붙였습니다.[^blog] 사용자 가이드는 Aurora PostgreSQL 프리뷰에서는 이전 버전 클러스터를 19.0으로 업그레이드할 수 없으니 19.0 클러스터를 새로 만들고 데이터를 넣으라고 적습니다.[^limits] Aurora MySQL은 기존 8.4 클러스터의 스냅샷을 8.4.900으로 복원해 넣거나 8.4.900 클러스터를 새로 만들어 데이터를 넣으라고 적습니다.[^arch] 사용자 가이드는 Aurora MySQL 버전 3 같은 이전 메이저 버전에서 8.4.900으로 복원하는 것은 지원하지 않는다고 적습니다.[^arch] 또 8.4.900은 정식 출시된 Aurora MySQL 8.4 이상 버전으로 업그레이드할 수 없으니 프리뷰 동안 테스트·평가용으로 쓰라고 적습니다.[^limits]

## 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 운영 중인 클러스터를 넣어 보려는 팀 | 프리뷰는 비운영 환경 테스트·평가용. Aurora MySQL 8.4.900은 GA 버전으로 업그레이드 경로가 없고, PostgreSQL 프리뷰 환경 클러스터는 60일 뒤 삭제됨[^blog][^limits][^ug] |
| 데이터를 이미 여러 클러스터에 나눠 둔 팀 | 데이터 매핑으로 기존 배치를 설명하면 데이터를 옮기지 않고 라우팅할 수 있음. 문장·트랜잭션 하나가 멤버 클러스터 하나에서 끝나는지 확인. 프리뷰에서는 멤버 클러스터가 8.4.900·19.0이어야 함[^ug][^limits] |
| 읽기 복제본으로 읽기를 나누던 팀 | 라우팅 엔드포인트는 라이터로만 보냄. 읽기는 각 멤버 클러스터의 리더 엔드포인트로 직접 접속[^arch] |
| `AUTO_INCREMENT`·시퀀스로 키를 만드는 팀 | 멤버 클러스터 사이에서 값이 겹칠 수 있음. 그룹 전체에서 유일한 키는 애플리케이션에서 생성[^ug] |
| 비용을 따져 보는 팀 | 프리뷰 동안 그룹·라우터·데이터 이동 추가 요금 없음. 멤버 클러스터 표준 요금, PrivateLink 인터페이스 엔드포인트, 데이터 이동의 데이터 전송 요금은 붙음[^blog][^ug] |

## 생각: 샤딩의 운영 부담을 덜지만 데이터 배치는 여전히 내 몫이다

여기서부터는 개인적인 생각입니다.

여러 Aurora 클러스터로 쓰기를 나눠 온 팀이 직접 만들어 쓰던 것은 크게 세 가지였다고 봅니다. 클러스터를 차례로 업그레이드하는 스크립트, 요청을 맞는 클러스터로 보내는 라우팅 코드, 클러스터 사이에 데이터를 옮기는 절차입니다. 이번 기능은 이 셋을 웨이브 업그레이드, 라우팅 엔드포인트, 데이터 이동 작업으로 제공합니다.[^ug] 특히 관련 클러스터를 같은 시점으로 복구하면서 트랜잭션이 일부만 복구되지 않고 클러스터 사이 커밋 순서까지 지키는 부분은, 직접 만들기 가장 어려운 부분이라고 생각해 눈에 띕니다.[^backup]

라우터만 떼어 보면 연결을 풀에 모아 다시 쓰는 Amazon RDS Proxy에, 샤딩 방식을 보고 요청을 맞는 서버로 보내는 Vitess의 VTGate를 더한 모양이라고 봅니다.[^blog][^rds-proxy][^vtgate] VTGate가 여러 서버에서 받은 결과를 모아 클라이언트에 돌려주는 것과 달리 프리뷰의 이 라우터는 문장 하나와 트랜잭션 하나를 멤버 클러스터 하나에서 끝내야 합니다.[^vtgate][^ug][^limits]

다만 분산 데이터베이스처럼 쓸 수 있는 것은 아닙니다. 쿼리와 트랜잭션은 여전히 클러스터 하나 안에서 끝나야 하고 데이터를 어디에 둘지와 언제 옮길지는 사용자가 정합니다.[^limits][^ug] 그래서 저는 이 기능을 "샤딩을 대신 해 주는 기능"보다 "이미 나눠 둔 클러스터를 덜 힘들게 운영하게 해 주는 기능"으로 읽습니다. 지금 시험해 본다면 운영 클러스터 대신 프리뷰 버전으로 새 클러스터를 몇 개 만들어 같은 시점 복구와 컷오버 때 애플리케이션이 받는 오류부터 확인해 보겠습니다.[^limits][^ug]

## 참고 자료

[^blog]: [Database cluster groups for Amazon Aurora is now available in preview — AWS Database Blog](https://aws.amazon.com/blogs/database/database-cluster-groups-for-amazon-aurora-is-now-available-in-preview/). Abhinav Dhandh. 2026-12-17 게시. 발표 배경, 세 구성 요소, 공동 운영, 라우터, 데이터 이동, 보안, 프리뷰 버전·리전·제약, 요금.
[^wn-pg]: [Announcing database cluster groups for Amazon Aurora PostgreSQL (Preview) — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/database-cluster-groups-aurora-postgresql-preview/). 2026-12-17 게시. Aurora PostgreSQL 19.0 프리뷰, 라우팅 방식, 요금.
[^wn-mysql]: [Announcing database cluster groups for Amazon Aurora MySQL (Preview) — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/announcing-database-cluster-groups-amazon-aurora-mysql-preview/). 2026-12-02 게시. Aurora MySQL 8.4 프리뷰, 9개 리전.
[^ug]: [Overview of database cluster groups for Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups-what-is.html). 2026-12-18 조회. 세 가지 기능, 데이터 매핑·스케일아웃 테이블·콜로케이션, 고려 사항, 지원 버전·리전, 요금.
[^arch]: [Architecture of a database cluster group for Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups-architecture.html). 2026-12-18 조회. 멤버 클러스터 구성, 라이터 전용 라우팅 엔드포인트, TLS 요구.
[^limits]: [Limitations and considerations for database cluster groups for Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups-limitations.html). 2026-12-18 조회. 엔진 버전 조건, 인스턴스 클래스, 할당량, 라우팅·데이터 이동·백업 제약, 지원하지 않는 기능.
[^upg]: [Upgrading a database cluster group for Aurora in waves — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups-upgrades.html). 2026-12-18 조회. 웨이브 수, 실행 순서, 사전 점검, 취소 불가.
[^backup]: [Backing up and restoring a database cluster group for Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups-backups.html). 2026-12-18 조회. 같은 시점 복구, 트랜잭션 단위 보장, 새 그룹으로 복구.
[^move]: [Moving data between member clusters — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups-data-movement.html). 2026-12-18 조회. 이동 단계, 자동·수동 컷오버, 매핑 갱신.
[^preview-env]: [Working with the database preview environment — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/working-with-the-apg-database-preview-environment.html). 2026-12-18 조회. 운영 사용 불가, 60일 뒤 삭제.
[^rds-proxy]: [Amazon RDS Proxy — Amazon RDS User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html). 2026-12-18 조회. 연결 풀링과 연결 재사용.
[^vtgate]: [VTGate — Vitess Docs](https://vitess.io/docs/24.0/concepts/vtgate/). v24.0 문서, 2025-10-29 갱신, 2026-12-18 조회. 샤딩 방식을 보고 요청을 보내고 결과를 모아 돌려주는 프록시.
