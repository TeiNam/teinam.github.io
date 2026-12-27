---
date: 2026-12-28 00:00:31 +0900
title: "두 DB 스키마의 차이를 비교해 적용·롤백 DDL까지 만드는 ‘Database Diff’"
category: products
subcategory: 개발 도구
excerpt: "MySQL·PostgreSQL 스키마를 버전으로 쌓아 두고, 두 버전의 차이와 그 변경을 적용하고 되돌리는 DDL을 만드는 도구 Database Diff를 소개합니다. MySQL 8.4에서 이름 변경이 든 스키마를 비교하고 DDL을 적용한 뒤 되돌려 본 결과, Docker 서버와 데스크톱 앱 설치, 비교하는 것과 하지 않는 것까지 0.2.15 기준으로 정리합니다."
last_modified_at: 2026-12-28
permalink: /products/:title/
thumbnail: /assets/img/database-diff/demo-poster.webp
thumbnail_position: top
image: /assets/img/og/database-diff.png
---

배포를 앞두고 스테이징과 운영의 스키마가 정확히 어떻게 다른지 확인해야 할 때가 있습니다. 덤프 파일 두 개를 열어 눈으로 대조하면 컬럼 하나, 인덱스 하나를 놓치기 쉽고, 차이를 찾은 뒤에도 `ALTER` 문과 되돌리는 문장을 손으로 써야 합니다. Database Diff는 MySQL·PostgreSQL 스키마를 버전으로 쌓아 두고, 아무 두 버전이나 비교해 한쪽을 다른 쪽으로 바꾸는 DDL(스키마를 만들고 바꾸는 SQL)을 만드는 도구입니다. 반대 방향 DDL도 함께 만들기 때문에 배포 전에 롤백 스크립트를 준비할 수 있습니다.

팀이 함께 쓰는 Docker 서버와 PC 한 대에서 쓰는 데스크톱 앱이 있고, 화면은 한국어로만 나옵니다. 코드는 [GitHub](https://github.com/TeiNam/database-diff)에 공개했고 이 글은 0.2.15(2026년 12월 27일 릴리스)를 기준으로 합니다.

<video class="post-video" src="/assets/img/database-diff/demo.mp4" poster="/assets/img/database-diff/demo-poster.webp" width="900" height="564" autoplay muted loop playsinline controls aria-label="Database Diff 화면. 쇼핑몰 스키마의 v1과 v2를 고르면 추가된 테이블 1개와 바뀐 테이블 3개가 나오고, orders 테이블의 차이를 나란히 본 뒤 DDL 탭에서 적용하는 문장과 되돌리는 문장을 확인한다. 소리는 없다"></video>

<aside class="download-banner" aria-label="Database Diff 데스크톱 앱 내려받기">
  <p class="download-banner-title"><strong>Database Diff 내려받기</strong></p>
  <div class="download-banner-group">
    <p class="download-banner-label">데스크톱 앱 · v0.2.15</p>
    <div class="download-banner-links">
      <a class="btn-ghost" href="https://github.com/TeiNam/database-diff/releases/download/desktop-v0.2.15/ddm-desktop-0.2.15-macos-arm64.dmg">macOS 13+ · Apple Silicon (.dmg)</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/database-diff/releases/download/desktop-v0.2.15/ddm-desktop-0.2.15-windows-x64-setup.exe">Windows 10/11 · x64 (.exe)</a>
    </div>
  </div>
  <p class="download-banner-note"><a href="https://github.com/TeiNam/database-diff/releases">모든 버전 보기</a> · 설치 파일에 서명이 없어 처음 실행할 때 OS 경고가 나옵니다. <a href="#데스크톱-앱">데스크톱 앱</a> 절을 참고하세요</p>
</aside>

## 어떻게 동작하나요

Database Diff는 DB에 직접 접속하지 않습니다. 스키마를 파일로 뽑아 올리면 그 파일을 읽어 비교합니다. 파일은 [RDBMS Table Definer](/products/rdbms-table-definer/)의 CLI인 `td-export`로 만듭니다.

{% include diagram.html src="database-diff-workflow.svg" caption="DDL은 앱이 만들고, 이름 변경 확정과 검토와 실행은 사람이 합니다" %}

1. `td-export`로 스키마를 `.sql` 파일로 뽑아 올립니다. 올릴 때마다 버전이 하나씩 쌓이고, 직전 버전과 내용이 같으면 새 버전을 만들지 않습니다.
2. 기준이 되는 버전(BASE)과 바꾸려는 모습의 버전(TARGET)을 고릅니다. 바뀐 객체가 요약으로 나옵니다.
3. 컬럼이나 테이블이 이름만 바뀐 것 같으면 앱이 후보로 알려 줍니다. 맞는지는 사람이 확정합니다.
4. **DDL** 탭에서 적용하는 문장과 되돌리는 문장을 복사하거나 `.sql` 파일로 내려받습니다.

앱은 DDL을 보여 주기만 하고 실행하지 않습니다. 안전하게 만들 수 없는 변경은 이유를 적은 `[수동 확인 필요]` 주석으로 남깁니다.

## 실제로 비교해 보면

MySQL 8.4에 고객·주문 테이블을 만들고 `td-export` 0.1.65로 뽑아 v1로 올렸습니다. 그다음 스키마를 이렇게 바꾸고 다시 뽑아 v2로 올렸습니다.

- `coupon` 테이블을 새로 만들었습니다.
- `customer`의 `phone` 컬럼 이름을 `mobile`로 바꾸고 `fax` 컬럼을 지웠습니다.
- `orders`에 `coupon_id` 컬럼과 외래 키, 인덱스를 더하고 `status`를 `varchar(10)`에서 `varchar(20)`으로 늘리면서 기본값도 `'new'`에서 `'pending'`으로 바꿨습니다.

### 이름 변경은 사람이 확정합니다

파일 두 개만 보고는 `phone`이 `mobile`로 바뀐 것인지, `phone`을 지우고 `mobile`을 새로 만든 것인지 알 수 없습니다. 그래서 아무것도 확정하지 않은 상태의 DDL은 삭제와 추가로 나옵니다.

```sql
-- [~] TABLE customer
ALTER TABLE `customer`
  DROP COLUMN `phone`,
  DROP COLUMN `fax`,
  ADD COLUMN `mobile` varchar(20) DEFAULT NULL COMMENT '연락처';
```

이 문장을 그대로 실행하면 `phone`에 들어 있던 값이 사라집니다. 화면에는 `customer.phone` 삭제와 `mobile` 추가가 이름 변경일 수 있다는 안내가 함께 나옵니다. **이름 변경으로 처리**를 누르면 DDL이 바뀝니다.

```sql
-- [~] TABLE customer
ALTER TABLE `customer`
  DROP COLUMN `fax`,
  RENAME COLUMN `phone` TO `mobile`;
```

확정한 내용은 두 버전 사이에 저장되고, 반대 방향으로 비교할 때도 뒤집어서 반영됩니다.

### 외래 키는 순서를 맞춰 나눕니다

`orders`의 변경은 두 문장으로 나뉩니다. 컬럼과 인덱스를 먼저 바꾸고, 외래 키는 참조할 `coupon` 테이블을 만든 뒤에 따로 추가합니다.

```sql
-- [~] TABLE orders
ALTER TABLE `orders`
  ADD COLUMN `coupon_id` bigint unsigned DEFAULT NULL COMMENT '쿠폰 ID' AFTER `customer_id`,
  MODIFY COLUMN `status` varchar(20) NOT NULL DEFAULT 'pending' COMMENT '주문 상태',
  ADD INDEX `idx_orders_status_ordered` (`status`,`ordered_at`),
  ADD INDEX `idx_orders_coupon` (`coupon_id`);

-- [~] TABLE orders
ALTER TABLE `orders`
  ADD CONSTRAINT `fk_orders_coupon` FOREIGN KEY (`coupon_id`) REFERENCES `coupon` (`id`);
```

되돌리는 DDL은 순서가 반대입니다. 외래 키를 먼저 지우고, 컬럼과 인덱스를 되돌리고, 마지막에 `coupon` 테이블을 지웁니다.

### 적용하고 되돌려 봤습니다

v1 스키마에 고객 한 명을 넣어 둔 DB를 따로 만들어 적용 DDL과 롤백 DDL을 차례로 실행했습니다.

| 한 일 | 결과 |
|---|---|
| 적용 DDL 실행 후 다시 뽑아 v2와 비교 | 차이 없음. `phone`에 있던 값이 `mobile`에 남아 있음 |
| 롤백 DDL 실행 후 다시 뽑아 v1과 비교 | 차이 없음. 같은 값이 `phone`에 남아 있음 |

롤백 DDL은 스키마를 되돌릴 뿐 지운 데이터를 살리지는 못합니다. `fax`는 빈 컬럼으로 돌아옵니다. 데이터가 든 컬럼이나 테이블을 지우는 변경이라면 적용하기 전에 백업이 필요합니다.

## 설치

### Docker 서버

여러 사람이 같은 이력을 볼 때 씁니다. 두 번째 명령이 첫 관리자의 비밀번호를 묻습니다.

```bash
docker run -d --name database-diff -p 127.0.0.1:3000:3000 \
  -e COOKIE_SECURE=false -v database-diff-data:/data \
  ghcr.io/teinam/database-diff:latest
docker exec -it database-diff tdm-server create-admin admin
```

`http://127.0.0.1:3000`에 접속해 `admin`으로 로그인합니다. 이 설정으로는 실행한 컴퓨터에서만 접속됩니다. 다른 사람에게 열려면 앞에 HTTPS 리버스 프록시를 두고 `COOKIE_SECURE=false`를 뺍니다.

계정 역할은 세 가지입니다.

| 역할 | 할 수 있는 일 |
|---|---|
| `viewer` | 조회, 비교, DDL 복사·다운로드, HTML 리포트 내보내기 |
| `dba` | 위에 더해 업로드, 이름 변경 확정, ALTER 적용, DB 전환 매핑, Database 생성·수정, 버전·Schema·Database 삭제, 내보내기·가져오기 |
| `admin` | 위에 더해 계정 관리 |

### 데스크톱 앱

혼자 쓴다면 데스크톱 앱을 고르면 됩니다. Docker가 필요 없고 로그인도 하지 않으며 데이터는 그 PC에 남습니다. macOS 13 이상(Apple Silicon)과 Windows 10/11(x64)을 지원합니다.

설치 파일에 서명이 없어서 처음 실행할 때 OS가 막습니다.

- **macOS**: 앱을 응용 프로그램 폴더로 옮겨 한 번 실행하고 경고를 닫습니다. 그다음 **시스템 설정 › 개인정보 보호 및 보안**에서 **그래도 열기**를 누릅니다.
- **Windows**: SmartScreen 창에서 **추가 정보 → 실행**을 누릅니다. 스마트 앱 컨트롤이 켜진 PC에서는 설치 파일이 막히고, 이 앱만 따로 허용할 방법이 없습니다.

앱 상단의 **서버**를 누른 뒤 **켜기**를 누르면 같은 네트워크의 동료도 **계정 관리**에서 만든 계정으로 접속할 수 있습니다. 이때는 암호화하지 않은 HTTP로 비밀번호와 DDL이 오가므로 믿을 수 있는 네트워크에서만 켭니다.

### 스키마 뽑아 올리기

```bash
td-export --output sql --db-type mysql --endpoint db.example.com --user readonly --target-db shop
```

비밀번호와 빠뜨린 항목은 실행하면 묻습니다. 만들어진 `shop(db.example.com).sql`을 **업로드** 버튼으로 올립니다. 스키마가 바뀌면 다시 뽑아 올리고, 두 버전을 골라 비교합니다.

## 비교 말고도 하는 일

- **HTML 리포트**: 지금 보는 비교를 HTML 파일 하나로 내려받습니다. 계정이 없는 사람도 브라우저로 열어 볼 수 있어 리뷰 자료로 넘기기 좋습니다.
- **ALTER 적용(MySQL)**: `.sql`로 올린 버전에 `ALTER` 스크립트를 붙여 넣으면 다음 버전을 계산해 만듭니다. 실제 DB에 적용하고 다시 뽑지 않아도 결과를 미리 비교할 수 있습니다. 뷰 생성이나 파티션처럼 받지 않는 문장은 이유를 알려 주고 거부합니다. MySQL의 검사를 모두 재현하지는 않으므로, 여기서 통과한 문장도 실제 DB에서는 거부될 수 있습니다.
- **DB 전환 매핑(MySQL)**: AWS DMS(Database Migration Service)의 테이블 매핑 JSON을 올리면 이전 스키마와 새 스키마의 테이블·컬럼 대응을 보여 주고, 같은 매핑을 비교와 DDL에 이름 변경으로 반영합니다.
- **내보내기·가져오기**: 쌓아 둔 버전과 이력을 암호화한 `.tdm` 파일로 다른 서버나 데스크톱 앱에 옮깁니다. 암호를 잊으면 파일을 열 수 없습니다.

## 비교하는 것과 하지 않는 것

| | MySQL 8.0, 8.4 | PostgreSQL 13–18 |
|---|---|---|
| 입력 | `td-export` 0.1.15 이상의 `.sql`, 또는 일부 정보가 빠지는 `.md` | `td-export` 0.1.54 이상의 `.sql` |
| 비교함 | 테이블, 컬럼, 인덱스, 키, 뷰, 파티션, 함수, 프로시저 | MySQL 항목에 더해 머티리얼라이즈드 뷰, 시퀀스, 타입, 확장 |
| 비교하지 않음 | 트리거, 이벤트 | 트리거, RLS(행 수준 보안) 정책, 권한, 다른 스키마를 참조하는 외래 키, 컬럼 순서 등 |

MySQL 함수와 프로시저는 두 버전이 모두 `td-export` 0.1.52 이상의 `.sql`일 때만 비교합니다. 전체 목록은 저장소의 [비교 범위와 한계](https://github.com/TeiNam/database-diff/blob/main/docs/comparison.ko.md)에 있습니다.

MySQL 버전과 PostgreSQL 버전은 서로 비교할 수 없습니다. PostgreSQL은 스키마 이름이 같은 버전끼리만 비교합니다.

삭제 문장은 더 조심해서 만듭니다. 파일이 중간에 끊겼다면 뒤쪽 테이블이 없어진 것처럼 보이기 때문입니다. 그래서 TARGET 파일이 끝까지 쓰였다고 확인될 때만 삭제를 실행할 수 있는 SQL로 내고, 아니면 `[수동 확인 필요]` 주석으로 남깁니다. MySQL `.sql`은 `td-export` 0.1.30부터, PostgreSQL은 0.1.61부터 이 확인이 되므로 최신 버전으로 뽑는 편이 좋습니다. PostgreSQL은 파일에 조회 실패 표시가 남아 있어도 삭제를 주석으로 둡니다.

저장소의 CI는 시험용 스키마로 만든 DDL을 실제 MySQL 8.0·8.4와 PostgreSQL 13·17·18에 실행해 검증합니다. 내 스키마로 만든 DDL까지 검증된 것은 아니므로 운영 DB에 실행하기 전에는 사람이 읽어야 합니다. 제약 조건, 뷰, 함수 같은 정의는 올린 파일의 내용이 그대로 DDL에 들어가므로, 믿을 수 있는 출처의 파일만 올립니다.

## 라이선스

회사 업무에는 그대로 써도 됩니다. 코드를 고쳐 팔거나 이 코드로 유료 제품·서비스를 만들어 내놓는 것은 안 됩니다. 라이선스는 두 가지이고, 용도에 맞는 하나를 골라 씁니다.

- [PolyForm Noncommercial 1.0.0](https://github.com/TeiNam/database-diff/blob/main/LICENSE): 개인 사용, 학습, 학교·자선 단체·정부 기관 같은 비상업적 용도
- [PolyForm Internal Use 1.0.0](https://github.com/TeiNam/database-diff/blob/main/LICENSE-INTERNAL-USE): 회사 내부 업무용. 업무에 맞게 고쳐 쓸 수 있지만 회사 밖으로 배포할 수는 없습니다

판매나 유료 제공이 필요하다면 먼저 문의해 주세요.

## 생각: 스키마 버전 관리를 DBA도 편하게 하고 싶었습니다

여기서부터는 도구를 만든 사람으로서 하는 개인적인 이야기입니다.

Flyway 같은 스키마 관리 도구는 개발자에게 친숙합니다. 변경할 내용을 SQL 파일로 써서 Git에 올리고, 그 파일을 순서대로 DB에 적용합니다. 이미 Git으로 일하는 개발자라면 하던 방식 그대로입니다. 하지만 Git이 손에 익지 않은 DBA에게는 이 방식이 벽이었습니다. 스키마를 가장 자주 들여다보는 사람이 정작 스키마의 이력에는 다가가기 어려웠습니다.

보이는 것도 아쉬웠습니다. 제가 겪은 현장에서 Git에 남는 것은 그때그때의 변경 DDL이었습니다. 컬럼을 더한 파일, 인덱스를 바꾼 파일은 차곡차곡 쌓이는데, 그래서 지금 이 테이블이 어떻게 생겼는지는 파일을 처음부터 따라가며 머릿속으로 조립하거나 DB에 접속해서 봐야 했습니다. DBA가 알고 싶은 것은 대개 "무슨 문장을 실행했나"보다 "그때는 어떤 모습이었고 지금은 무엇이 달라졌나"입니다.

그래서 순서를 뒤집었습니다. 변경 문장을 모아 스키마를 짐작하는 대신, 스키마의 모습을 통째로 버전으로 남기고 변경 문장은 두 버전을 비교해 만들게 했습니다. 어느 버전이든 골라 테이블의 전체 정의를 볼 수 있고, 바뀐 곳은 나란히 놓고 볼 수 있습니다. SQL이 불편하면 엑셀 같은 표로 봐도 됩니다. 사용법은 파일을 올리고 버전 두 개를 고르는 것이 전부라서 Git을 몰라도 됩니다.

혼자 보고 끝나는 도구로 만들고 싶지도 않았습니다. 스키마 변경은 DBA와 개발자가 같은 화면을 놓고 이야기해야 하는 일입니다. 그래서 팀이 한 서버에서 같은 이력을 보게 했고, 계정이 없는 사람에게는 HTML 리포트를 건넬 수 있게 했습니다. 프로젝트 현장처럼 따로 떨어진 곳에서 일할 때는 이력을 파일로 가져갔다가 다시 가져올 수 있습니다.

Flyway를 대신하려는 도구는 아닙니다. Database Diff는 DDL을 만들 뿐 실행하지 않으므로, 여기서 만든 문장을 검토해 Flyway의 마이그레이션 파일로 넣어도 됩니다. 개발자는 하던 대로 Git에서 일하고, DBA는 눈에 보이는 스키마로 같은 변경을 이야기할 수 있으면 좋겠습니다.
