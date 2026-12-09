---
date: 2026-12-10 00:10:00 +0900
title: "AWS가 정리한 2026년 Aurora·RDS 신기능, 브랜칭·데이터 그룹·클러스터 그룹은 아직 프리뷰"
category: news
subcategory: new release
excerpt: "AWS Database Blog가 Aurora와 RDS의 2026년 신기능을 네 가지 주제로 묶은 연말 정리 글을 올렸습니다. 새 기능 하나의 발표가 아니라 한 해 동안 나온 기능의 모음입니다. 데이터베이스 브랜칭, 데이터 그룹, 클러스터 그룹, Aurora 서버리스 384 ACU, Iceberg·Parquet 직접 조회, 기본 저장 암호화, Graviton5 인스턴스, PostgreSQL 19 프리뷰, MySQL 9.7을 기능별 상태·버전·리전과 함께 정리합니다."
last_modified_at: 2026-12-10
permalink: /news/:title/
image: /assets/img/og/aws-open-source-rdb-2026-innovations.png
---

AWS Database Blog가 12월 9일(한국 시각) "Rethink what's possible with AWS open source relational databases: Our 2026 innovations"라는 글을 올렸습니다.[^roundup] Amazon Aurora와 Amazon RDS(Relational Database Service), 그리고 관련 AWS 서비스에서 2026년에 나온 기능을 한데 모은 **연말 정리 글**입니다.[^roundup] 새 기능 하나를 처음 발표하는 글이 아닙니다. 한 해 동안 나온 기능을 네 가지 주제로 묶어 소개하고 기능마다 앞서 나온 공지나 문서로 연결합니다.[^roundup]

> **한눈에 보기**
>
> - **무엇인가**: Aurora·RDS의 2026년 신기능을 "개발·테스트", "확장", "데이터 활용", "보안·성능·오픈 소스" 네 주제로 묶은 연말 정리입니다.[^roundup]
> - **개발·테스트**: 운영 클러스터를 통째로 복사하지 않고 테스트용 사본을 만드는 데이터베이스 브랜칭이 Aurora PostgreSQL 17 이상에서 프리뷰로 나왔습니다. 쓸 수 있는 리전은 세 곳입니다.[^wn-branch]
> - **확장**: 테넌트 데이터를 클러스터 사이에서 옮기는 데이터 그룹(Aurora PostgreSQL)과 여러 클러스터를 한 단위로 운영하는 클러스터 그룹(Aurora MySQL)도 둘 다 프리뷰입니다.[^wn-datagroups][^wn-clustergroups]
> - **데이터 활용**: Aurora PostgreSQL에서 S3의 Iceberg·Parquet 데이터를 DuckDB로 바로 조회하는 기능은 모든 상용 리전에서 쓸 수 있고, 운영 데이터를 Iceberg 테이블로 계속 복제하는 S3 Tables 통합은 프리뷰입니다.[^blog-iceberg][^doc-s3tables]
> - **보안·엔진**: 새 Aurora 클러스터는 기본으로 저장 데이터가 암호화되고, Graviton5 기반 R9g 인스턴스가 정식 출시됐으며, RDS에서 MySQL 9.7을 쓸 수 있고 PostgreSQL 19는 프리뷰 환경에서 시험할 수 있습니다.[^blog-encryption][^wn-r9g][^wn-mysql97][^wn-pg19]
> - 브랜칭·데이터 그룹·클러스터 그룹은 대상 버전과 리전이 정해진 프리뷰이고, 정식 출시된 R9g 인스턴스도 4개 리전에서만 나왔습니다. 이 가운데 브랜칭, 클러스터 그룹, R9g의 발표 리전 목록에 서울 리전은 없습니다.[^wn-branch][^wn-datagroups][^wn-clustergroups][^wn-r9g]

이 글은 AWS Database Blog의 연말 정리 글, AWS What's New 공지 7건, AWS News Blog·AWS Database Blog 글 3건, Amazon Aurora 사용 설명서와 Amazon Aurora DSQL 사용 설명서의 해당 페이지를 2026년 12월 10일(KST)에 확인한 내용을 기준으로 합니다. 날짜는 따로 밝히지 않으면 각 원문에 적힌 게시일이며, 한국 날짜로 바꾸지 않았습니다.

## 주요 기능의 상태는 프리뷰와 정식이 섞여 있다

정리 글은 브랜칭·데이터 그룹·클러스터 그룹·S3 Tables 통합·DSQL 메이저 버전 업그레이드·PostgreSQL 19를 프리뷰라고 적습니다.[^roundup] 기능별 공지와 문서에 적힌 상태와 대상을 아래 표에 모았습니다.

| 기능 | 대상 | 상태 |
| --- | --- | --- |
| 데이터베이스 브랜칭 | Aurora PostgreSQL 17 이상 | 프리뷰, 미국 동부(오하이오)·유럽(프랑크푸르트)·아시아 태평양(뭄바이)[^wn-branch] |
| 데이터 그룹 | Aurora PostgreSQL 19 Beta 4 | 프리뷰, 미국 동부(오하이오)의 RDS 데이터베이스 프리뷰 환경[^wn-datagroups][^doc-datagroups] |
| 데이터베이스 클러스터 그룹 | Aurora MySQL 8.4 | 프리뷰, 9개 리전[^wn-clustergroups] |
| Aurora DSQL 메이저 버전 업그레이드 | Aurora DSQL 단일 리전 임시 클러스터 | 프리뷰[^doc-dsql-upgrade] |
| S3 Tables 통합 | Aurora PostgreSQL | 프리뷰[^doc-s3tables] |
| Iceberg·Parquet 직접 조회 | Aurora PostgreSQL 17(17.11부터)·18(18.6부터) | 모든 상용 리전과 AWS GovCloud(US) 리전에서 사용 가능[^blog-iceberg] |
| GuardDuty RDS Protection 데이터 활동 탐지 | Aurora PostgreSQL, RDS for PostgreSQL | 사용 가능, 계정·리전당 30일 무료 체험[^wn-guardduty] |
| Graviton5 기반 R9g 인스턴스 | Aurora PostgreSQL·MySQL, RDS for PostgreSQL·MySQL·MariaDB | 정식 출시(GA), 4개 리전[^wn-r9g] |
| PostgreSQL 19.0 | RDS for PostgreSQL | RDS 데이터베이스 프리뷰 환경[^wn-pg19] |
| MySQL 9.7 | RDS for MySQL | RDS for MySQL을 쓸 수 있는 모든 리전[^wn-mysql97] |

## 먼저 알아 둘 말

- **프리뷰(preview)**: 정식 출시(GA, generally available) 전에 미리 써 보게 하는 단계입니다. 브랜칭 문서는 동작, 기본값, 한도가 GA 전에 바뀔 수 있다고 적고, 운영 워크로드에 쓰는 것을 권하지 않습니다.[^doc-branch-index]
- **RDS 데이터베이스 프리뷰 환경**: 정식 출시 전의 엔진 버전이나 기능을 시험하는 별도 환경입니다. 이 환경의 DB 클러스터는 최대 60일 동안 유지된 뒤 백업·스냅샷과 함께 자동 삭제됩니다. 여기서 만든 스냅샷은 운영 환경으로 복사할 수 없습니다.[^wn-pg19][^wn-datagroups]
- **카피 온 라이트(copy-on-write)**: 처음에는 원본의 데이터 페이지를 함께 쓰고 바뀐 데이터만 따로 저장하는 방식입니다. 데이터를 물리적으로 복사하지 않아서 빠르게 만들고 공간도 적게 씁니다.[^doc-branch-how]
- **ACU(Aurora capacity unit)**: Aurora 서버리스의 용량 단위입니다. 1 ACU는 메모리 약 2GiB와 그에 맞는 CPU, 네트워크를 묶은 양입니다.[^doc-serverless]
- **멀티테넌트(multi-tenant)**: 애플리케이션 하나가 여러 고객(테넌트)의 데이터를 함께 다루는 구조입니다. 고객마다 클러스터를 따로 두면 비용과 운영 부담이 늘고, 클러스터를 같이 쓰면 비용은 줄지만 고객별로 따로 다루기가 어렵습니다.[^wn-datagroups]
- **CDC(change data capture)**: 원본 데이터베이스의 삽입·갱신·삭제를 잡아 다른 곳으로 계속 보내는 방식입니다.[^doc-s3tables]
- **Apache Iceberg와 Parquet**: 데이터 레이크(S3 같은 저장소에 파일로 쌓은 데이터)에서 쓰는 공개 형식입니다. 공개 형식이라 여러 분석 엔진이 같은 데이터를 읽을 수 있습니다.[^doc-s3tables][^blog-iceberg]

## 개발·테스트: 브랜칭은 운영 클러스터를 복사하지 않고 테스트용 사본을 만든다

정리 글의 첫 주제는 개발자와 AI 코딩 에이전트가 데이터베이스를 바로 만들고 시험하게 하는 기능입니다. 중심은 데이터베이스 브랜칭입니다.[^roundup]

### 데이터베이스 브랜칭(프리뷰)

데이터베이스 브랜치(branch)는 Aurora 클러스터 데이터의 격리된 카피 온 라이트 사본입니다. 애플리케이션 코드를 브랜치하듯 운영 데이터를 바탕으로 스키마 변경이나 마이그레이션 스크립트를 시험하는 데 씁니다. 브랜치에서 바꾼 내용은 운영 클러스터와 다른 브랜치에 영향을 주지 않습니다.[^doc-branch-index][^roundup] 12월 2일에 프리뷰로 발표됐습니다.[^wn-branch]

브랜치의 동작은 다음과 같습니다.[^doc-branch-how]

- **저장소**: 처음에는 부모 클러스터의 데이터 페이지를 함께 쓰고 브랜치에서 바뀐 데이터만 저장합니다.
- **컴퓨팅**: 브랜치마다 Aurora 서버리스 컴퓨팅이 따로 붙습니다. 수요에 따라 늘고 줄며, 쓰지 않으면 0으로 줄어듭니다. 인스턴스 타입은 고르지 않습니다.
- **엔드포인트**: 브랜치마다 읽기·쓰기 엔드포인트가 따로 있습니다. VPC와 보안 그룹 같은 연결 설정은 부모 클러스터를 따릅니다.
- **보안**: 저장·전송 암호화, 데이터베이스 사용자와 역할, 동적 데이터 마스킹(dynamic data masking, 민감한 값을 가려서 보여 주는 정책)을 부모 클러스터에서 물려받습니다.
- **자동 삭제**: 브랜치에는 TTL(time-to-live, 유지 기간)이 반드시 있고, TTL이 끝나면 Aurora가 브랜치를 지웁니다.
- **브랜치의 브랜치**: 기존 브랜치에서 브랜치를 한 단계까지 더 만들 수 있습니다.

{% include diagram.html src="aurora-database-branching.svg" caption="브랜치는 처음에 부모의 데이터 페이지를 함께 쓰고 바뀐 데이터만 저장하며, TTL이 끝나면 지워진다" %}

한도와 제약도 정해져 있습니다.[^doc-branch-limits]

- 클러스터당 브랜치는 AWS 프리 티어에서 10개, 그 밖에는 50개까지입니다. 계정 전체로는 2,000개까지입니다.
- 브랜치 컴퓨팅의 최솟값은 0 ACU입니다. 최댓값은 기본 16 ACU이고 64 ACU까지 고를 수 있습니다. 프리 티어에서는 4 ACU가 최대입니다.
- TTL은 1시간부터 90일(1~2160시간) 사이로 정합니다.
- 브랜치는 Multi-AZ 장애 조치, 자동 백업, SLA가 없는 단일 컴퓨팅 인스턴스입니다. 엔진 버전과 파라미터는 따로 바꿀 수 없고, 프리뷰 동안은 만든 뒤 설정을 바꿀 수 없습니다.

브랜칭에는 추가 요금이 없습니다. 브랜치가 쓴 서버리스 컴퓨팅과 브랜치 안에서 바뀐 데이터만 기존 Aurora 서버리스 요금으로 냅니다.[^wn-branch] 브랜치는 AWS 관리 콘솔, AWS CLI, SDK, AWS MCP Server로 만들고 관리합니다.[^wn-branch] 풀 리퀘스트가 열릴 때 AWS API, AWS CLI, Amazon EventBridge 작업으로 브랜치를 자동으로 만들어 CI/CD에 넣을 수도 있습니다.[^doc-branch-how]

Aurora에는 운영 데이터의 사본을 쓰거나 운영 변경을 준비하는 방법이 이미 둘 있습니다. 문서는 셋을 다음처럼 나눕니다.[^doc-branch-choose]

| 방법 | 용도 | 수명 |
| --- | --- | --- |
| 데이터베이스 브랜치 | CI/CD와 AI 에이전트 작업에서 애플리케이션·스키마 변경 시험 | 짧음, 필수 TTL로 자동 만료 |
| Amazon RDS 블루/그린 배포 | 메이저 엔진 버전 업그레이드 같은 운영 변경을 준비하고 검증 | 운영으로 전환하는 임시 준비 환경 |
| Aurora 클론 | 오래 쓰는 개발·테스트·분석용 독립 사본 | 길음, 다 쓰면 직접 삭제 |

브랜치의 컴퓨팅은 운영과 다를 수 있어서 부하 테스트나 벤치마크 용도는 아닙니다. 운영과 같은 인스턴스 타입, 파라미터 변경, 읽기 복제본이 필요하면 클론을 씁니다.[^doc-branch-choose]

### 익스프레스 구성

정리 글은 Aurora PostgreSQL 서버리스 클러스터를 몇 초 만에 만드는 익스프레스 구성(express configuration)도 함께 소개합니다.[^roundup] 콘솔에서 두 번 클릭하거나 CLI·SDK에서 `--with-express-configuration` 파라미터를 주면 클러스터와 서버리스 인스턴스가 한 번에 만들어집니다.[^doc-express] 이렇게 만든 클러스터는 기본으로 VPC에 속하지 않고 인터넷 액세스 게이트웨이로 연결합니다. VPC 안에 만들거나 나중에 엔드포인트를 바꾸지 않고 VPC로 옮길 수 있습니다.[^doc-express] 고객 관리형 암호화 키나 특정 엔진 버전처럼 전체 구성(full configuration)에서만 고를 수 있는 옵션도 있습니다.[^doc-express]

## 확장: 데이터 그룹과 클러스터 그룹은 둘 다 프리뷰다

두 번째 주제인 확장에는 테넌트, 클러스터, 리전, 용량 방향으로 애플리케이션을 키우는 기능이 들어갑니다.[^roundup]

### 데이터 그룹(프리뷰, Aurora PostgreSQL)

데이터 그룹(data group)은 멀티테넌트 애플리케이션에서 한 클러스터를 같이 쓰면서도 테넌트 데이터를 따로 다루게 하는 기능입니다. 정리 글은 데이터 그룹을 논리 데이터베이스 하나 이상을 담는, 클러스터 저장소의 독립된 부분이라고 설명합니다.[^roundup] 테넌트 하나를 데이터 그룹 하나로 두면 다음을 테넌트별로 할 수 있습니다.[^wn-datagroups][^doc-datagroups]

- 데이터 그룹마다 AWS KMS 키를 따로 써서 암호화합니다.
- 데이터 그룹별로 부하를 모니터링합니다.
- 데이터 크기와 관계없이 몇 초 안에 다른 클러스터로 옮깁니다. 데이터 그룹 엔드포인트를 쓰면 옮긴 뒤에도 애플리케이션의 엔드포인트가 그대로입니다.
- 클러스터 전체가 아니라 데이터 그룹 하나만 백업에서 복원합니다.

지금은 Amazon RDS 데이터베이스 프리뷰 환경의 Aurora PostgreSQL 19 Beta 4에서만 쓸 수 있고 리전은 미국 동부(오하이오)입니다.[^wn-datagroups][^doc-datagroups]

### 데이터베이스 클러스터 그룹(프리뷰, Aurora MySQL)

클러스터 그룹(database cluster group)은 서로 관련된 여러 Aurora 클러스터를 한 그룹으로 운영하게 하는 기능입니다. 각 클러스터는 독립된 클러스터로 남습니다.[^wn-clustergroups]

- **운영 조정**: 마이너 버전 롤링 업그레이드, 유지 관리, 모니터링, 백업을 그룹 단위로 맞춥니다. 그룹 안 클러스터들을 같은 시점으로 일관되게 복원할 수 있습니다.[^wn-clustergroups]
- **라우팅(선택)**: 클러스터마다 데이터를 나눠 둔 애플리케이션에는 서버리스 라우팅 계층이 라우팅 엔드포인트 하나를 줍니다. 이 엔드포인트가 쿼리를 데이터가 있는 클러스터로 보냅니다. 라우팅 방식은 스키마, 해시, 모듈로, 접두어, 칼럼 함수 기반을 지원합니다.[^wn-clustergroups][^doc-clustergroups]
- **데이터 이동**: 원본 클러스터가 계속 트래픽을 받는 동안 테이블이나 데이터베이스를 다른 클러스터로 옮깁니다. 라우팅 엔드포인트를 쓰는 애플리케이션은 옮긴 위치의 데이터를 그대로 읽습니다.[^wn-clustergroups]

프리뷰 대상은 Aurora MySQL 8.4이고 리전은 미국 동부(버지니아 북부·오하이오), 미국 서부(오리건), 아시아 태평양(뭄바이·도쿄·말레이시아·태국), 유럽(아일랜드·스페인) 9곳입니다. 프리뷰 동안 클러스터 그룹 자체에는 추가 요금이 없고, 그룹에 넣은 클러스터는 표준 Aurora 요금으로 과금됩니다.[^wn-clustergroups] 문서는 8.4.900 버전의 Aurora MySQL 클러스터를 데이터 복사 없이 그룹에 넣을 수 있다고 설명합니다. 이 버전에서는 클러스터가 그룹에 들어간 뒤에야 DB 인스턴스를 받습니다.[^doc-clustergroups] 정리 글은 Aurora PostgreSQL 지원도 곧 나온다고 밝혔습니다.[^roundup]

### Aurora DSQL

정리 글은 Aurora DSQL을 AWS의 가장 새로운 데이터베이스로 소개하고 서버리스이며 PostgreSQL과 호환된다고 설명합니다. 정리 글에 따르면 AWS는 2026년에 DSQL 기능 56개를 내놓았고 새 리전 11곳에 출시했습니다. 외래 키 제약 조건, 압축을 쓰는 JSON·JSONB, PL/pgSQL 함수 덕분에 PostgreSQL 앱을 적게 고치고 옮길 수 있다고 설명하고, 대륙 사이 다중 리전 클러스터는 17개 리전에서 쓸 수 있다고 적었습니다.[^roundup] 메이저 버전 업그레이드는 프리뷰입니다. 클러스터가 같은 데이터 위에서 두 버전을 함께 돌리는 동안 클라이언트마다 새 버전으로 옮길 시점을 고르는 방식이라 중단 없이 진행됩니다. 이 프리뷰는 단일 리전 임시(ephemeral) 클러스터에서만 지원합니다.[^doc-dsql-upgrade] 정리 글은 이 업그레이드가 PostgreSQL 16에서 18로 올린다고 적었습니다.[^roundup]

### Aurora 서버리스: 플랫폼 버전 4와 384 ACU

Aurora 서버리스는 수요에 따라 용량을 자동으로 늘리고 줄이는 구성입니다. 최소 용량을 0 ACU로 두면, 이를 지원하는 엔진 버전에서는 쓰지 않을 때 0 ACU까지 줄어듭니다.[^doc-serverless] 올해 바뀐 점은 플랫폼 버전 4와 최대 384 ACU 두 가지입니다.

- **플랫폼 버전 4**: 플랫폼 버전 3보다 성능이 최대 30% 좋습니다. 여러 작업이 자원을 두고 다툴 때를 반영하도록 용량 조정 알고리즘도 바뀌었습니다. 새 클러스터, 복원, 새 클론은 해당 리전의 최신 플랫폼 버전으로 시작합니다. 기존 클러스터는 보류 중인 유지 관리 작업을 적용하거나, 클러스터를 중지 후 다시 시작하거나, 블루/그린 배포로 올립니다.[^blog-serverless]
- **최대 384 ACU**: 용량 범위가 0~384 ACU로 넓어졌습니다.[^doc-serverless] 정리 글은 이것이 메모리 768GiB에 해당한다고 설명합니다.[^roundup] 384 ACU 범위는 플랫폼 버전 4와, Aurora MySQL 3.14.0 이상·8.4.10 이상 또는 Aurora PostgreSQL 14.23·15.18·16.14·17.10·18.4 이상이 필요합니다. 실제 범위는 엔진 버전과 플랫폼 버전 가운데 낮은 쪽이 정합니다.[^doc-serverless]

## 데이터 활용: 운영 데이터를 Iceberg로 복제하거나 Aurora 안에서 바로 읽는다

운영 데이터와 분석 데이터를 잇는 기능은 세 번째 주제로 묶였습니다. 정리 글은 이 주제에서 AWS Glue Data Catalog와 AWS Context도 다룹니다.[^roundup] 여기서는 Aurora 쪽 기능 두 가지를 정리합니다.

### Aurora PostgreSQL과 Amazon S3 Tables 통합(프리뷰)

이 통합은 Aurora PostgreSQL 클러스터의 운영 데이터를 Amazon S3 Tables에 Apache Iceberg 테이블로 복제합니다. ETL(추출·변환·적재) 파이프라인을 직접 만들 필요가 없습니다.[^doc-s3tables]

- 복제할 데이터베이스, 스키마, 테이블, 칼럼을 고릅니다. 칼럼 추가·삭제·이름 변경 같은 스키마 변경도 반영됩니다.
- 처음에 고른 데이터를 한 번 동기화하고 그다음 CDC로 삽입·갱신·삭제를 계속 복제합니다. 커밋된 변경은 몇 분 안에 Iceberg V2 테이블로 쓰입니다.
- 테이블 하나 안에서는 트랜잭션 일관성이 유지됩니다. 테이블 사이에서는 최종 일관성(eventually consistent)입니다.
- 복제된 테이블은 Amazon Athena, Amazon Redshift, Amazon EMR, Aurora, 그 밖의 Iceberg 호환 엔진으로 분석합니다.

프리뷰 동안 변경 내용을 계속 복제하는 데는 요금이 없습니다. 다만 첫 전체 동기화의 Aurora 내보내기 요금, 통합이 켜는 확장 binlog의 Aurora I/O·저장 요금, S3 Tables의 저장·압축 요금은 냅니다.[^doc-s3tables]

### Iceberg·Parquet 데이터 직접 조회(DuckDB 기반)

9월 30일 AWS News Blog가 발표한 기능입니다. Aurora PostgreSQL에서 데이터 레이크의 Apache Iceberg·Parquet 데이터를 운영 데이터와 함께 바로 조회합니다.[^blog-iceberg]

- **동작**: DuckDB가 Aurora PostgreSQL 안에 들어가 Parquet 데이터의 분석 스캔을 맡습니다. 쿼리 처리는 Aurora 안에서 이뤄집니다. AWS News Blog는 DuckDB 프로젝트를 관리하는 팀이 최근 Amazon에 합류했다고 밝혔습니다.[^blog-iceberg]
- **설정**: `AuroraAnalytics` 기능이 있는 IAM 역할을 클러스터에 붙이고 `aurora_analytics` 확장을 켭니다. 그다음 외부 테이블(foreign table, 데이터베이스 밖의 데이터를 테이블처럼 조회하게 하는 PostgreSQL 객체)을 만들어 S3의 데이터를 가리킵니다. `IMPORT FOREIGN SCHEMA` 한 문장으로 Glue Data Catalog 데이터베이스의 테이블을 한꺼번에 외부 테이블로 만들 수도 있습니다.[^blog-iceberg]
- **대상**: Glue Data Catalog로 관리하는 Iceberg 테이블, S3와 S3 Tables의 Parquet·Iceberg 데이터, Glue Data Catalog 연동으로 등록한 외부 Iceberg REST 카탈로그의 테이블을 읽습니다.[^blog-iceberg]
- **실행 위치**: 읽기 쿼리는 쓰기 인스턴스와 읽기 복제본 어디서나 돌릴 수 있습니다. `CREATE TABLE AS SELECT`처럼 데이터를 Aurora 테이블로 옮겨 담는 명령은 쓰기 인스턴스에서 돕니다.[^blog-iceberg]

```sql
CREATE EXTENSION aurora_analytics;

CREATE FOREIGN TABLE transaction_history ()
SERVER aurora_analytics_server
OPTIONS (
 location 's3://<my-bucket>/finance/transaction_history.parquet',
 format 'parquet'
);
```

괄호를 비워 두면 Parquet 파일의 메타데이터에서 스키마를 읽습니다.[^blog-iceberg] 지원 버전은 Aurora PostgreSQL 17은 17.11부터, 18은 18.6부터입니다. 모든 상용 AWS 리전과 AWS GovCloud(US) 리전에서 추가 요금 없이 쓸 수 있고 쿼리가 더 쓰는 Aurora 컴퓨팅과 S3 요청 요금만 냅니다.[^blog-iceberg]

## 보안·엔진: 기본 암호화, 데이터 활동 탐지, 새 인스턴스와 엔진 버전

정리 글은 마지막 네 번째 주제로 보안, 성능, 오픈 소스 엔진 버전을 다룹니다.[^roundup]

### 새 Aurora 클러스터는 기본으로 암호화된다

2월 17일 AWS Database Blog 글에 따르면 새 Aurora 클러스터는 AWS 소유 키(AWS owned key)로 저장 데이터가 기본 암호화됩니다. 이 기본 암호화에는 추가 요금이 없습니다.[^blog-encryption] 확인할 때 주의할 점이 있습니다.[^blog-encryption]

- AWS 소유 키로 암호화된 새 클러스터는 `StorageEncrypted`가 `false`로, 새 필드 `StorageEncryptionType`이 `sse-rds`로 나옵니다.
- `StorageEncryptionType`은 AWS 소유 키면 `sse-rds`, AWS 관리형 키나 고객 관리형 키면 `sse-kms`, 암호화되지 않았으면 `none`입니다.
- 기존 클러스터의 암호화 상태는 바뀌지 않습니다. 암호화되지 않은 기존 클러스터의 자동 백업, 스냅샷, 클론도 암호화되지 않은 채로 남습니다.
- 암호화되지 않은 스냅샷에서 KMS 키를 지정하지 않고 복원한 클러스터는 AWS 소유 키로 암호화됩니다.

### GuardDuty가 PostgreSQL의 데이터 유출·파괴 시도를 탐지한다

10월 8일 Amazon GuardDuty RDS Protection에 데이터 활동 탐지(RDS Protection for data activity)가 추가됐습니다. 그전에는 로그인 이상 징후를 봤는데, 이제 쿼리 패턴까지 봅니다. 대상은 Aurora PostgreSQL과 RDS for PostgreSQL입니다.[^wn-guardduty]

- 머신러닝 이상 탐지와 위협 인텔리전스로 정상 쿼리 패턴의 기준선을 만들고 피싱 등으로 얻은 유효한 자격 증명을 쓴 공격의 데이터 유출과 데이터 파괴를 찾습니다.
- 에이전트 설치, 별도 인프라, 데이터베이스 설정 변경이 필요 없습니다.
- 로그인 활동용 RDS Protection에 덧붙이는 기능이고 계정·리전당 30일 무료 체험이 있습니다.

### Graviton5 기반 R9g 인스턴스(정식 출시)

11월 12일 Graviton5 기반 R9g DB 인스턴스가 정식 출시됐습니다. 대상은 Aurora PostgreSQL·MySQL과 RDS for PostgreSQL·MySQL·MariaDB입니다.[^wn-r9g]

- Aurora에서 같은 크기의 Graviton4 인스턴스보다 성능이 최대 30%, 온디맨드 가격 대비 성능이 최대 22% 좋습니다. 엔진, 버전, 워크로드에 따라 다릅니다.
- 크기는 large부터 48xlarge까지 9가지이고 vCPU는 최대 192개, 메모리와 vCPU 비율은 8:1입니다.
- 리전은 미국 동부(버지니아 북부·오하이오), 미국 서부(오리건), 유럽(프랑크푸르트)입니다. 지원 엔진 버전은 Aurora·RDS 문서에서 확인해야 합니다.

### PostgreSQL 19 프리뷰와 MySQL 9.7

- **PostgreSQL 19.0(프리뷰 환경)**: 11월 23일부터 RDS 데이터베이스 프리뷰 환경에서 RDS for PostgreSQL 19.0을 시험할 수 있습니다. 공지는 `CONCURRENTLY` 옵션을 붙인 `REPACK` 명령, 병렬 autovacuum, 시퀀스 값을 구독자로 동기화하는 논리 복제, 플래너 결정을 이끄는 `pg_plan_advice`·`pg_stash_advice` 확장을 소개합니다.[^wn-pg19] 공지에 따르면 `CONCURRENTLY`를 붙인 `REPACK`은 잠금을 적게 잡고 테이블·인덱스 블로트(bloat, 지우거나 갱신한 행이 남긴 공간이 쌓여 테이블·인덱스가 실제 데이터보다 커진 상태)를 없앱니다.[^wn-pg19] 프리뷰 환경의 스냅샷은 운영 환경으로 복사할 수 없고, 데이터를 꺼내거나 넣을 때는 PostgreSQL 덤프·로드를 쓸 수 있습니다.[^wn-pg19]
- **MySQL 9.7(RDS for MySQL)**: 11월 18일부터 RDS for MySQL에서 MySQL 커뮤니티의 최신 LTS(장기 지원) 버전인 9.7을 쓸 수 있습니다. 첫 버전은 9.7.4입니다. Replication Applier Metrics 컴포넌트, 관계형 테이블을 JSON 문서로 읽고 쓰는 JSON Duality Views, 직접 켜야 하는 Hypergraph Optimizer를 지원합니다. Replication Applier Metrics 컴포넌트는 복제 지연 원인을 진단하도록 채널별 적용(applier) 백로그·처리량·대기 통계를 Performance Schema 테이블 두 개로 보여 줍니다. 업그레이드는 블루/그린 배포, 제자리(in-place) 업그레이드, 스냅샷 복원으로 합니다.[^wn-mysql97]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 브랜칭을 시험하려는 Aurora PostgreSQL 사용자 | 클러스터가 17 이상인지, 오하이오·프랑크푸르트·뭄바이 리전인지, 부하 테스트 용도가 아닌지[^wn-branch][^doc-branch-choose] |
| 멀티테넌트 서비스 운영자 | 데이터 그룹은 프리뷰 환경의 PostgreSQL 19 Beta 4 전용이라 지금 운영 클러스터에는 쓸 수 없음[^doc-datagroups] |
| 샤딩한 Aurora MySQL 운영자 | 클러스터 그룹은 Aurora MySQL 8.4 프리뷰, 발표 리전 9곳에 서울은 없음[^wn-clustergroups] |
| Aurora 서버리스 사용자 | 클러스터의 플랫폼 버전과 엔진 버전, 둘 중 낮은 쪽이 최대 ACU를 정함[^doc-serverless] |
| 암호화 상태를 점검하는 보안 담당자 | `StorageEncrypted`만 보지 말고 `StorageEncryptionType`을 함께 볼 것, 기존 비암호화 클러스터는 그대로[^blog-encryption] |
| Aurora·RDS PostgreSQL 사용자 | GuardDuty RDS Protection 데이터 활동 탐지 30일 무료 체험, 지원 버전은 GuardDuty 문서[^wn-guardduty] |
| MySQL 8.x·PostgreSQL 18 사용자 | MySQL 9.7은 RDS에서 사용 가능, PostgreSQL 19.0은 프리뷰 환경 전용(최대 60일 보존 후 자동 삭제)[^wn-mysql97][^wn-pg19] |

## 생각: 발표 목록과 쓸 수 있는 범위는 다르다

여기서부터는 개인적인 생각입니다.

연말 정리 글은 한 해의 방향을 한눈에 보기에는 좋습니다. 다만 글 끝에서 써 보라고 권한 브랜칭, 데이터 그룹, 클러스터 그룹은 모두 프리뷰입니다.[^roundup][^wn-branch][^wn-datagroups][^wn-clustergroups] 데이터 그룹은 PostgreSQL 19 Beta 4가 도는 프리뷰 환경에서만 쓸 수 있습니다.[^doc-datagroups] PostgreSQL 19.0 공지에 따르면 그 환경의 DB 클러스터는 최대 60일 동안 유지된 뒤 지워집니다.[^wn-pg19] 그래서 이 기능은 당장 도입할 기능이라기보다 설계를 미리 시험해 볼 기능으로 보는 편이 맞다고 생각합니다.

브랜칭은 당장 손에 잡힙니다. 마이그레이션을 운영과 비슷한 데이터로 먼저 돌려 보는 일은 클론이나 직접 만든 스테이징 환경으로 하는 경우가 많았는데, 브랜치는 TTL로 알아서 지워지고 쓴 만큼만 냅니다.[^wn-branch][^doc-branch-how] 프리뷰 리전에 Aurora PostgreSQL 17 이상 클러스터가 있다면 CI에서 마이그레이션 검증 단계 하나를 브랜치로 바꿔 보는 정도가 무리 없는 시작일 것 같습니다. 브랜치는 Multi-AZ도 SLA도 없으니 그 이상을 맡기지는 않겠습니다.[^doc-branch-limits]

기본 암호화는 조용히 바뀐 기능이라 오히려 점검이 필요합니다. AWS 소유 키로 기본 암호화된 새 클러스터는 `StorageEncrypted`가 `false`로 나오므로,[^blog-encryption] 이 값 하나로 미암호화 클러스터를 찾는 점검 스크립트가 있다면 `StorageEncryptionType`을 보도록 고쳐 두는 것이 좋겠습니다.

## 참고 자료

[^roundup]: [Rethink what's possible with AWS open source relational databases: Our 2026 innovations — AWS Database Blog](https://aws.amazon.com/blogs/database/rethink-whats-possible-with-aws-open-source-relational-databases-our-2026-innovations/). 2026-12-08 게시(UTC−7 기준, 한국 시각 12월 9일). Aurora·RDS의 2026년 신기능을 네 주제로 묶은 연말 정리, Aurora DSQL의 올해 기능 수·리전 수, 클러스터 그룹의 Aurora PostgreSQL 지원 예고.
[^wn-branch]: [Announcing database branching for Amazon Aurora PostgreSQL (Preview) — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/aurora-postgresql-branching-preview/). 2026-12-02 게시. 브랜칭 프리뷰 발표, 대상 버전과 리전, 요금, 관리 도구.
[^doc-branch-index]: [Using database branches — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-branching.html). 2026-12-10 조회. 브랜치 정의, 프리뷰 안내와 운영 사용 비권장.
[^doc-branch-how]: [How database branches work — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-branching-how-it-works.html). 2026-12-10 조회. 카피 온 라이트 저장소, 서버리스 컴퓨팅, 엔드포인트, 상속되는 보안 설정, TTL, CI/CD 활용.
[^doc-branch-limits]: [Branch capabilities, limitations, and quotas — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-branching-limitations.html). 2026-12-10 조회. 브랜치에서 할 수 있는 일, 제약, 개수·ACU·TTL 한도, 리전.
[^doc-branch-choose]: [Choosing between Aurora clones, Blue/Green Deployments, and database branches — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-branching-choosing.html). 2026-12-10 조회. 브랜치·블루/그린 배포·클론의 용도와 수명 비교.
[^doc-express]: [Create with express configuration — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/CHAP_GettingStartedAurora.AuroraPostgreSQL.ExpressConfig.html). 2026-12-10 조회. 익스프레스 구성으로 클러스터 만들기, 인터넷 액세스 게이트웨이, VPC로 옮기기.
[^wn-datagroups]: [Announcing data groups to simplify multi-tenancy in Amazon Aurora (Preview) — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/amazon-aurora-data-groups/). 2026-12-02 게시. 데이터 그룹 프리뷰 발표, 테넌트별 암호화·이동·복원, 대상 버전과 리전.
[^doc-datagroups]: [Working with Aurora data groups — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-data-groups.html). 2026-12-10 조회. 데이터 그룹 개요, 데이터 그룹 엔드포인트, 프리뷰 환경 전용 안내.
[^wn-clustergroups]: [Announcing database cluster groups for Amazon Aurora MySQL (Preview) — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/announcing-database-cluster-groups-amazon-aurora-mysql-preview/). 2026-12-02 게시. 클러스터 그룹 프리뷰 발표, 운영 조정, 라우팅 방식, 데이터 이동, 리전과 요금.
[^doc-clustergroups]: [Using database cluster groups for Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/databaseclustergroups.html). 2026-12-10 조회. 클러스터 그룹 개요, 8.4.900 클러스터 편입 조건.
[^doc-dsql-upgrade]: [Upgrading cluster versions in Aurora DSQL — Amazon Aurora DSQL User Guide](https://docs.aws.amazon.com/aurora-dsql/latest/userguide/version-upgrade.html). 2026-12-10 조회. 무중단 메이저 버전 업그레이드 절차와 프리뷰 조건.
[^blog-serverless]: [Aurora serverless: Faster performance, enhanced scaling, and still scales down to zero — AWS Database Blog](https://aws.amazon.com/blogs/database/aurora-serverless-faster-performance-enhanced-scaling-and-still-scales-down-to-zero/). 2026-04-20 게시. 플랫폼 버전 4의 성능과 용량 조정 개선, 기존 클러스터 업그레이드 방법.
[^doc-serverless]: [How Aurora serverless works — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.how-it-works.html). 2026-12-10 조회. ACU 정의, 용량 범위별 지원 엔진 버전, 플랫폼 버전별 ACU 범위.
[^doc-s3tables]: [Integration with Amazon S3 Tables (Preview) — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/s3tables-integration.html). 2026-12-10 조회. 복제 방식과 일관성, 분석 엔진, 프리뷰 요금.
[^blog-iceberg]: [Amazon Aurora PostgreSQL now supports direct querying of Apache Iceberg and Parquet data in your data lake — AWS News Blog](https://aws.amazon.com/blogs/aws/amazon-aurora-postgresql-now-supports-direct-querying-of-apache-iceberg-and-parquet-data-in-your-data-lake/). 2026-09-30 게시. DuckDB 내장, 설정 절차와 예제, 지원 버전·리전·요금.
[^blog-encryption]: [Use default encryption at rest for new Amazon Aurora clusters — AWS Database Blog](https://aws.amazon.com/blogs/database/use-default-encryption-at-rest-for-new-amazon-aurora-clusters/). 2026-02-17 게시. AWS 소유 키 기본 암호화, `StorageEncryptionType` 필드, 기존 클러스터와 스냅샷 복원 동작.
[^wn-guardduty]: [Amazon GuardDuty RDS Protection now detects data exfiltration and destruction in Aurora and RDS databases — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/10/guardduty-rds-data-exfiltration/). 2026-10-08 게시. 데이터 활동 탐지 대상, 탐지 방식, 활성화와 무료 체험, 리전.
[^wn-r9g]: [Amazon Aurora and RDS now support Graviton5-based R9g database instances — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-aurora-rds-postgresql-mysql-mariadb-r9g-instances/). 2026-11-12 게시. 대상 엔진, Graviton4 대비 성능, 크기, 리전.
[^wn-pg19]: [RDS PostgreSQL now supports PostgreSQL 19.0 in the Amazon RDS Database Preview Environment — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/postgresql-19-amazon-rds-database-preview-environment/). 2026-11-23 게시. PostgreSQL 19.0 주요 기능, 프리뷰 환경의 보존 기간과 제약.
[^wn-mysql97]: [Amazon RDS for MySQL now supports MySQL major version 9.7 — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-rds-mysql-974-available/). 2026-11-18 게시. MySQL 9.7.4 지원, 새 기능, 업그레이드 방법, 리전.
