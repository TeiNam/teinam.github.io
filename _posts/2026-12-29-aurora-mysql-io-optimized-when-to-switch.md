---
date: 2026-12-29 15:34:07 +0900
title: "AWS, Aurora MySQL의 I/O-Optimized 전환 기준 공개… I/O 비용 25%와 커밋 지연 확인해야"
category: news
subcategory: new release
excerpt: "AWS가 12월 28일 Aurora MySQL을 Aurora I/O-Optimized로 전환할지 판단하는 기준을 공개했습니다. I/O 비용이 전체의 25% 이상인지 확인하고, CPU와 바이너리 로그에 문제가 없는지 본 다음, 커밋이 스토리지를 기다리느라 느린지 지표로 확인하는 순서입니다. AWS의 성능 측정 결과와 함께, 25%를 넘어도 비용이 늘 수 있는 경우와 30일 전환 제한을 정리합니다."
last_modified_at: 2026-12-29 15:34:07 +0900
permalink: /news/:title/
image: /assets/img/og/aurora-mysql-io-optimized-when-to-switch.png
---

AWS가 12월 28일(미국 시간) AWS Database Blog에 Amazon Aurora MySQL을 Aurora I/O-Optimized로 전환할지 판단하는 기준을 공개했습니다.[^blog] I/O-Optimized는 **I/O 요금이 없는 대신 인스턴스와 스토리지 단가가 더 비싼 스토리지 구성**입니다.[^storage] 그래서 I/O가 많은 클러스터에서는 비용이 줄 수 있지만, 그렇지 않은 클러스터에서는 오히려 늘 수 있습니다. AWS는 어느 쪽에 해당하는지 청구서와 CloudWatch 지표로 확인하는 방법을 순서대로 설명하고, 두 구성의 쓰기 성능을 비교한 측정 결과도 함께 실었습니다.[^blog] I/O-Optimized 자체는 2023년 5월에 정식 출시됐습니다.[^wn2023]

> **한눈에 보기**
>
> - **비용 기준**: I/O가 전체 Aurora 비용의 25% 이상이면 전환을 검토할 만합니다. AWS는 25%보다 낮으면 전환 후 비용이 오히려 늘 가능성이 높다고 설명했습니다.[^blog]
> - **먼저 확인할 것**: 라이터의 CPU가 포화 상태이거나 바이너리 로그 때문에 커밋이 느리다면 그 문제부터 살펴봅니다.[^blog]
> - **성능 신호**: 먼저 대기 이벤트 1위가 `wait/io/redo_log_flush`인지 봅니다. 여기에 더해 CPU에 여유가 있는데도 `CommitLatency`가 `CommitThroughput`과 거의 같은 속도로 늘어난다면 전환을 검토할 만합니다.[^blog]
> - **AWS 측정 결과**: 쓰기 부하를 준 시험에서는 I/O-Optimized가 Standard보다 커밋 대기가 짧고 처리량도 높았습니다. 읽기 위주 워크로드는 측정하지 않았습니다.[^blog]
> - **전환 제한**: Standard에서 I/O-Optimized로는 30일에 한 번만 전환할 수 있습니다. Standard로 되돌리는 것은 언제든 가능합니다.[^storage]

이 글은 AWS Database Blog의 12월 28일 글과 Amazon Aurora 사용자 가이드, Aurora 요금 페이지를 2026년 12월 29일(KST)에 확인한 내용을 기준으로 썼습니다.

## 먼저 알아 둘 말

- **Aurora Standard와 Aurora I/O-Optimized**: Aurora DB 클러스터에서 고를 수 있는 두 가지 스토리지 구성입니다. Standard는 인스턴스·스토리지 요금과 별도로 I/O 요금을 요청 100만 건당으로 매깁니다. I/O-Optimized는 I/O 요금이 없는 대신 인스턴스와 스토리지 단가가 더 비쌉니다.[^storage]
- **라이터(writer)**: 클러스터에서 쓰기를 처리하는 DB 인스턴스입니다.
- **리두 로그(redo log)**: 장애가 나도 변경 내용을 복구할 수 있도록 남기는 기록입니다. 이 기록이 안전하게 저장돼야 커밋이 끝납니다.
- **대기 이벤트(wait event)**: 세션이 지금 무엇을 기다리는지 알려 주는 항목입니다.
- **`CommitLatency`와 `CommitThroughput`**: 커밋 성능을 보여 주는 CloudWatch 지표입니다. `CommitLatency`는 커밋 하나를 끝내는 데 걸린 평균 시간(밀리초)이고 `CommitThroughput`은 초당 평균 커밋 수입니다.[^metrics]

## 비용, CPU, 바이너리 로그부터 확인한다

AWS는 성능 지표를 보기 전에 세 가지를 먼저 확인하라고 했습니다. 여기까지만 확인하고도 I/O-Optimized가 맞지 않는다는 결론이 나올 수 있습니다.[^blog]

{% include diagram.html src="aurora-io-optimized-decision.svg" caption="I/O-Optimized 전환을 검토하기까지 확인하는 순서" %}

**I/O 비용이 전체의 25% 이상인가?** 예를 들어 한 달 Aurora 비용이 10,000달러이고 그중 I/O가 3,000달러라면 I/O 비중이 30%이므로 전환을 검토할 만합니다. I/O가 1,500달러라면 비중이 15%에 그쳐 전환하면 비용이 늘 가능성이 높습니다. AWS는 25%가 안 되면 여기서 검토를 멈추라고 했습니다. 뒤에 나올 성능 결과를 보고 생각이 바뀌는 경우만 예외입니다.[^blog]

**CPU가 이미 포화 상태는 아닌가?** 스토리지 구성을 바꾼다고 CPU가 늘어나지는 않으므로, 라이터의 CPU 사용률이 높다면 인스턴스 크기부터 조정해야 합니다. AWS는 `db.r6g.large` 라이터에 삽입 부하를 주면서 스레드 수를 늘려 간 사례를 들었습니다. 처리량은 더 늘지 않는데 커밋 지연만 계속 길어져서 얼핏 스토리지 병목처럼 보였습니다. 하지만 CPU 사용률이 256스레드부터 한계에 가까웠고 실제 병목은 CPU였습니다.[^blog]

**바이너리 로그 때문에 커밋이 느린 것은 아닌가?** 바이너리 로그(binary log)는 데이터 변경 내역을 남기는 로그로, 다른 데이터베이스로 복제할 때 씁니다.[^binlog] Aurora는 클러스터 내부 복제나 백업에 이 로그를 쓰지 않기 때문에 Aurora MySQL에서는 기본으로 꺼져 있습니다. 로그를 켜면 쓰기 I/O가 늘고 커밋 과정에 별도의 대기도 생깁니다. AWS는 예전에 켜 두었지만 지금은 쓰지 않는다면 먼저 끄라고 권했습니다.[^blog]

I/O-Optimized로 바꿔도 성능이 좋아지지 않는 경우도 있습니다. 데이터를 대부분 버퍼 캐시에서 읽는 읽기 위주 워크로드이거나, 인덱스가 없어서 불필요한 I/O가 생기는 경우입니다. AWS는 두 경우 모두 읽기 I/O 자체를 줄여야 한다고 설명했습니다. 다만 이런 경우에도 I/O-Optimized로 바꾸면 읽기 I/O 비용은 줄어들 수 있습니다.[^blog]

## 커밋이 스토리지를 기다리는지 지표로 확인한다

앞의 세 가지에 문제가 없다면 이제 지표를 볼 차례입니다.

**대기 이벤트 1위가 `wait/io/redo_log_flush`인가?** CloudWatch Database Insights의 Database Load 화면에서 확인할 수 있습니다. 이 이벤트가 계속 1위라면 커밋할 때 스토리지 저장이 끝나기를 기다리고 있다는 뜻입니다. 이름에 flush가 들어 있지만 로컬 디스크에 로그를 쓰는 시간은 아닙니다. Aurora는 커밋할 때 리두 로그를 클러스터 볼륨으로 보낸 뒤 스토리지 노드 6개 중 4개가 받았다고 응답할 때까지 기다리는데, 그 시간이 이 이벤트로 잡힙니다. 다만 바쁜 데이터베이스라면 대개 무엇이 됐든 1위인 대기 이벤트가 있기 때문에, 1위라는 사실만으로는 문제라고 단정할 수 없습니다. 이 이벤트가 시간을 얼마나 차지하는지, 부하가 늘 때 함께 늘어나는지도 확인해야 합니다.[^blog]

**커밋 지연이 처리량과 거의 같은 속도로 늘어나는가?** 어느 데이터베이스든 부하가 늘면 지연도 어느 정도 늘어납니다. 그래서 `CommitLatency`만 봐서는 문제인지 알기 어렵고 `CommitThroughput`과 함께 봐야 합니다. 커밋 처리에 여유가 있을 때는 연결이 늘어도 주로 커밋 수가 늘고 지연은 천천히 길어집니다. 반대로 커밋이 병목이면 CPU에 여유가 있어도 지연이 처리량과 거의 같은 속도로 늘어납니다. AWS는 Standard에서 이런 패턴이 보이면 I/O-Optimized를 검토할 만하다고 했습니다.[^blog]

**`BlockedTransactions`는 참고만 한다.** 이 값이 높다면 원인은 대개 애플리케이션에 있습니다. 여러 세션이 같은 행을 동시에 수정하거나, 잠금을 거는 순서가 서로 다르거나, 트랜잭션을 너무 오래 열어 두는 경우입니다. `BlockedTransactions`는 높은데 `CommitLatency`는 그대로라면 I/O 문제보다는 특정 행에 잠금이 몰렸을 가능성이 큽니다. Aurora MySQL 버전 3에서는 이때 `wait/synch/cond/innodb/row_lock_wait` 이벤트가 나타납니다.[^blog][^rowlock]

AWS는 `CommitLatency`에 경보를 걸어 두라고도 권했습니다. 임계값을 직접 정하려면 평소 트래픽에서 `CommitLatency`를 2주 동안 관찰해 p99(전체의 99%가 이 값 이하인 지점)를 구하고 그 2~3배로 잡습니다. 아니면 CloudWatch 이상 탐지를 쓰면 됩니다.[^blog] 경보는 특정 인스턴스가 아니라 `WRITER` 역할의 지표에 걸어야 합니다. 그래야 페일오버로 라이터가 바뀌어도 새 라이터를 계속 감시할 수 있습니다.[^blog][^alarm]

## AWS 측정에서는 I/O-Optimized의 쓰기 성능이 더 좋았다

AWS는 스토리지 구성만 다르고 나머지 조건은 같은 클러스터를 쌍으로 만들어 두 차례 비교했습니다. 바이너리 로그는 두 번 모두 껐습니다.[^blog]

| 항목 | 첫 번째 측정 | 두 번째 측정 |
| --- | --- | --- |
| 인스턴스와 버전 | `db.r6g.8xlarge`(3.10.5) | `db.r6g.2xlarge`(3.10.5), `db.r8g.8xlarge`(3.13.0) |
| 데이터 | 1,200만 행 테이블 8개, 약 620GB(버퍼 풀보다 큼) | 100만 행 테이블 8개(버퍼 캐시 적중률 100%) |
| 부하 | 임의의 행을 하나씩 갱신, 8~2,040스레드 | sysbench 삽입 전용·쓰기 혼합, 8~128스레드 |
| I/O-Optimized의 결과 | 모든 스레드 수에서 커밋이 더 많고 커밋 지연이 짧음 | 모든 스레드 수에서 트랜잭션당 리두 대기와 p99 트랜잭션 지연이 짧고 처리량이 높음 |

첫 번째 측정에서 I/O-Optimized는 512스레드까지 처리량이 지연보다 훨씬 빠르게 늘었습니다. 두 번째 측정에서는 두 구성의 차이가 `db.r6g.2xlarge`보다 `db.r8g.8xlarge`에서 더 컸습니다. AWS는 인스턴스 클래스와 엔진 버전에 따라 효과가 다를 수 있다고 덧붙였습니다.[^blog]

다만 AWS는 성능이 몇 퍼센트 좋아졌는지 밝히지 않았고, 두 구성을 비교한 그래프에도 세로축 눈금 값이 없습니다. 두 번째 측정에서는 I/O-Optimized로 대기 시간이 줄었는데도 네 클러스터 모두에서 `wait/io/redo_log_flush`가 여전히 대기 이벤트 1위였습니다. AWS는 두 번째 측정이 쓰기 성능만 다룬 것이며 비용을 비교한 결과는 아니라고 밝혔습니다.[^blog]

## I/O 비중이 25%를 넘어도 비용이 늘 수 있다

I/O-Optimized로 바꾸면 인스턴스와 스토리지 단가가 모두 오르지만 오르는 폭은 서로 다릅니다. Aurora 요금 페이지의 미국 동부(버지니아 북부) 예시를 보면 `db.r6i.large`는 시간당 0.29달러에서 0.377달러로 30% 오르고, 스토리지는 GB-월당 0.10달러에서 0.225달러로 2.25배가 됩니다.[^pricing]

그래서 I/O 비중이 같아도 스토리지를 얼마나 쓰는지에 따라 결과가 달라집니다. 한 달 비용 10,000달러 중 I/O가 3,000달러(30%)인 클러스터 두 개를 가정해 보겠습니다. 아래 표는 위 인상률로 직접 계산한 값이며 AWS가 제시한 수치는 아닙니다.

| 나머지 7,000달러의 구성 | Standard | I/O-Optimized | 차이 |
| --- | --- | --- | --- |
| 인스턴스 6,500달러 + 스토리지 500달러 | 10,000달러 | 8,450 + 1,125 = 9,575달러 | 425달러 감소 |
| 인스턴스 5,000달러 + 스토리지 2,000달러 | 10,000달러 | 6,500 + 4,500 = 11,000달러 | 1,000달러 증가 |

두 클러스터 모두 25% 기준을 넘지만 스토리지를 많이 쓰는 쪽은 비용이 오히려 늘었습니다. 사용자 가이드도 인스턴스·스토리지·I/O 비용을 두 구성에서 각각 계산해 비교하라고 안내합니다.[^storage]

AWS가 2023년에 낸 비용 추정 글에는 비용이 줄어드는 예가 나옵니다. 한 달에 인스턴스 374.40달러, 스토리지 419.80달러, I/O 1,194달러를 합쳐 1,988.20달러가 드는 클러스터입니다. AWS는 이 클러스터를 I/O-Optimized로 바꾸면 비용을 1,434.22달러로 28% 줄일 수 있다고 추정했습니다.[^estimate] 이 클러스터의 I/O 비중을 직접 계산해 보면 약 60%입니다.

같은 글에 따르면 AWS Cost Explorer는 한 리전에 있는 Aurora 클러스터의 비용을 모두 합쳐서 보여 줍니다. 클러스터별 I/O 비용을 알고 싶다면 비용 할당 태그나 AWS 비용 및 사용 보고서(CUR)를 쓰면 됩니다. CloudWatch 지표에서 I/O 사용량을 확인해 추정할 수도 있습니다.[^estimate]

예약 인스턴스를 쓰고 있다면 따져 볼 것이 하나 더 있습니다. I/O-Optimized는 정규화 단위(예약 할인을 적용할 때 인스턴스 크기를 환산하는 단위)를 Standard보다 시간당 30% 더 씁니다. 그래서 지금 받는 할인을 전부 유지하려면 비슷한 예약 인스턴스를 30% 더 사야 합니다.[^ri]

## I/O-Optimized로는 30일에 한 번만 전환할 수 있다

전환은 AWS Management Console, AWS CLI, AWS SDK로 할 수 있습니다. 클러스터 단위 설정이라 바꾸는 즉시 모든 인스턴스에 적용됩니다.[^blog]

- **다운타임**: NVMe 기반이 아닌 인스턴스 클래스와 Aurora Serverless v2는 재부팅이나 다운타임 없이 전환됩니다. 반면 `db.r6gd`, `db.r6id` 같은 NVMe 기반 클래스는 어느 방향으로 바꾸든 데이터베이스 엔진이 재시작되므로 잠시 다운타임이 생길 수 있습니다.[^blog][^storage]
- **30일 제한**: Standard에서 I/O-Optimized로는 30일에 한 번만 전환할 수 있습니다. AWS는 일주일 써 보고 Standard로 되돌리면 한 달 동안 다시 켤 수 없다고 설명했습니다. 전환하기 전에 평소와 비슷한 일주일을 골라 `CommitLatency`와 대기 이벤트 1위를 기록해 두는 것이 좋습니다. 그래야 전환한 뒤의 값과 비교할 수 있습니다.[^blog]
- **지원 버전**: Aurora MySQL 3.03.1 이상과 8.4.7 이상에서 쓸 수 있습니다.[^regions]

전환한 뒤 `VolumeWriteIOPs`가 늘었다고 해서 성능이 나빠진 것은 아닙니다. AWS의 두 번째 측정에서도 I/O-Optimized 클러스터의 쓰기 I/O가 더 많았는데, 같은 부하에서 트랜잭션을 더 많이 처리했기 때문입니다. I/O-Optimized는 I/O에 요금을 매기는 방식을 바꾸는 것이고, I/O 자체를 없애지는 않습니다. 전환 효과는 `CommitLatency`와 대기 이벤트 1위를 보고 판단해야 합니다.[^blog]

## 전환 전에 확인할 것

| 확인할 곳 | 확인할 것 |
| --- | --- |
| 청구서 | I/O가 전체 Aurora 비용의 25% 이상인지 봅니다. 그렇다면 인스턴스·스토리지·I/O 비용을 두 구성의 단가로 각각 계산해 비교합니다.[^blog][^storage] |
| 라이터의 `CPUUtilization` | 한계에 가깝다면 인스턴스 크기부터 조정합니다.[^blog] |
| 바이너리 로그 | 켜져 있는데 쓰지 않는다면 끕니다.[^blog] 설정을 적용하려면 라이터를 재부팅해야 하고, Aurora MySQL 2.10 이상에서는 리더도 모두 직접 재부팅해야 합니다.[^binlog] |
| Database Load | `wait/io/redo_log_flush`가 계속 1위인지, 부하가 늘 때 함께 늘어나는지 봅니다.[^blog] |
| `CommitLatency`와 `CommitThroughput` | CPU에 여유가 있는데도 둘이 거의 같은 속도로 늘어나는지 봅니다. 전환 전 값도 기록해 둡니다.[^blog] |
| 인스턴스 클래스 | NVMe 기반이라면 엔진이 재시작되므로 전환 시간을 따로 잡습니다.[^storage] |
| 예약 인스턴스 | 정규화 단위를 30% 더 써도 지금 보유한 예약으로 충분한지 계산합니다.[^ri] |

## 생각: 25%만 보고 결정하기는 이르다

이번 글에서는 측정 결과보다 확인 순서가 더 도움이 된다고 생각합니다. 커밋 지연 그래프만 보면 CPU가 부족한 것인지 스토리지가 느린 것인지 구분하기 어렵습니다. AWS가 든 `db.r6g.large` 사례도 그랬습니다.[^blog] 스토리지 구성을 바꾸기 전에 CPU부터 확인하면 헛수고를 꽤 줄일 수 있을 것 같습니다.

25%라는 숫자는 검토를 시작할 기준 정도로 보는 것이 좋겠습니다. 앞에서 계산한 것처럼 스토리지를 많이 쓰는 클러스터는 25%를 넘어도 비용이 늘 수 있습니다. 비용을 줄이는 것이 목적이라면 단가를 넣어 직접 계산해 봐야 한다고 생각합니다. 커밋 지연을 줄이는 것이 목적이라면 비용을 얼마까지 더 낼 수 있는지 먼저 정한 다음 시험하는 순서가 맞다고 봅니다.

커밋 대기가 문제라면 여러 쓰기를 한 트랜잭션으로 묶는 방법부터 시도해 볼 만합니다. AWS 문서도 `io/redo_log_flush` 대기를 줄이는 방법으로 이 방식을 권합니다.[^redo]

## 참고 자료

[^blog]: [Know when to switch Amazon Aurora MySQL-Compatible Edition to Aurora I/O-Optimized — AWS Database Blog](https://aws.amazon.com/blogs/database/know-when-to-switch-amazon-aurora-mysql-compatible-edition-to-aurora-i-o-optimized/). Jodi Farrell, Shiv Bhatt, 2026-12-28 게시, 2026-12-29 조회.
[^storage]: [Amazon Aurora storage — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.Overview.StorageReliability.html#aurora-storage-type). 2026-12-29 조회. 두 스토리지 구성의 과금 방식, 25% 기준, 30일 제한, NVMe 기반 인스턴스의 재시작.
[^wn2023]: [AWS announces Amazon Aurora I/O-Optimized — AWS What's New](https://aws.amazon.com/about-aws/whats-new/2023/05/amazon-aurora-i-o-optimized/). 2023-05-11 게시, 2026-12-29 조회.
[^metrics]: [Amazon CloudWatch metrics for Amazon Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Aurora.AuroraMonitoring.Metrics.html). 2026-12-29 조회. `CommitLatency`, `CommitThroughput` 정의.
[^binlog]: [Configuring Aurora MySQL binary logging — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/USER_LogAccess.MySQL.BinaryFormat.html). 2026-12-29 조회.
[^rowlock]: [synch/cond/innodb/row_lock_wait — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/ams-waits.row-lock-wait.html). 2026-12-29 조회.
[^alarm]: [Creating CloudWatch alarms to monitor Amazon Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/creating_alarms.html). 2026-12-29 조회. `WRITER`·`READER` 역할 지표로 경보를 거는 권고.
[^pricing]: [Amazon Aurora Pricing — AWS](https://aws.amazon.com/rds/aurora/pricing/). 2026-12-29 조회. 스토리지·I/O 요금 예시와 Aurora Global Database 요금 예시의 미국 동부(버지니아 북부) 단가.
[^estimate]: [Estimate cost savings for the Amazon Aurora I/O-Optimized feature using Amazon CloudWatch — AWS Database Blog](https://aws.amazon.com/blogs/database/estimate-cost-savings-for-the-amazon-aurora-i-o-optimized-feature-using-amazon-cloudwatch/). Sarabjeet Singh, Poulami Maity, 2023-08-02 게시, 2026-12-29 조회. us-east-1 온디맨드 단가 기준 계산 예.
[^ri]: [Reserved DB instances for Amazon Aurora — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/USER_WorkingWithReservedDBInstances.html). 2026-12-29 조회. 정규화 단위와 I/O-Optimized의 추가 예약 인스턴스 계산.
[^regions]: [Supported Regions and Aurora DB engines for cluster storage configurations — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Concepts.Aurora_Fea_Regions_DB-eng.Feature.storage-type.html). 2026-12-29 조회.
[^redo]: [io/redo_log_flush — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/ams-waits.io-redologflush.html). 2026-12-29 조회. 쓰기 작업을 한 커밋으로 묶는 권고.
