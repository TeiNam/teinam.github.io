---
date: 2026-12-04 23:33:30 +0900
title: "테이블 정의서를 Excel·Markdown·SQL로 뽑는 ‘RDBMS Table Definer’: CLI와 데스크톱 앱"
category: products
subcategory: 개발 도구
excerpt: "MySQL·PostgreSQL에 접속해 테이블 정의서를 Excel·Markdown·SQL 파일로 내보내는 도구 RDBMS Table Definer를 소개합니다. 터미널·자동화용 CLI td-export와, 접속 목록을 저장해 두고 여러 DB의 정의서를 한 번에 만드는 데스크톱 앱 Table Definer(베타)를 다룹니다. SSH 터널, 그대로 실행되는 SQL 출력, 원본 Go 판과 달라진 점까지 0.1.65 기준으로 정리합니다."
last_modified_at: 2026-12-28
permalink: /products/:title/
image: /assets/img/og/rdbms-table-definer.png
---

운영 중인 DB의 테이블 정의서를 만들어 달라는 요청은 잊을 만하면 옵니다. 감사 대응, 신규 입사자 온보딩, 다른 팀과의 연동 협의, 마이그레이션 전 현황 파악 때마다 테이블·컬럼·인덱스·제약 조건을 정리한 문서가 필요합니다. 손으로 옮긴 문서는 다음 스키마 변경 때 다시 실제 DB와 어긋납니다. RDBMS Table Definer는 MySQL·PostgreSQL에 접속해 이 정의서를 Excel(.xlsx), Markdown(.md), SQL(.sql) 파일로 뽑아 주는 도구입니다.

도구는 CLI와 데스크톱 앱 두 가지입니다. 터미널과 자동화에는 CLI `td-export`를 씁니다. 여러 DB의 정의서를 자주 만드는 사람은 데스크톱 앱 Table Definer(베타)에 접속 목록을 저장해 두고 버튼으로 실행하면 됩니다. 코드는 [GitHub](https://github.com/TeiNam/rdbms-table-definer)에 MIT 라이선스로 공개했고, 이 글은 0.1.65(2026년 12월 27일 릴리스) 기준입니다. 저장소 이름은 예전 `table-define-exporter`에서 `rdbms-table-definer`로 바뀌었습니다.

이 프로젝트는 [sizzlei/TD-EXPORT](https://github.com/sizzlei/TD-EXPORT)(Go)를 원작자의 허락을 받아 Rust로 다시 구현하고 기능을 더한 포트입니다. 원본의 출력 형식은 가능한 한 바이트 단위로 맞췄습니다.

<aside class="download-banner" aria-label="RDBMS Table Definer 내려받기">
  <p class="download-banner-title"><strong>RDBMS Table Definer 내려받기</strong></p>
  <div class="download-banner-group">
    <p class="download-banner-label">데스크톱 앱 Table Definer · v0.1.65</p>
    <div class="download-banner-links">
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/download/v0.1.65/Table.Definer_0.1.65_aarch64.dmg">macOS · Apple Silicon (.dmg)</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/download/v0.1.65/Table.Definer_0.1.65_x64_en-US.msi">Windows (.msi)</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/download/v0.1.65/Table.Definer_0.1.65_x64-setup.exe">Windows (.exe)</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/download/v0.1.65/Table.Definer_0.1.65_amd64.AppImage">Linux (.AppImage)</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/download/v0.1.65/Table.Definer_0.1.65_amd64.deb">Linux (.deb)</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/download/v0.1.65/Table.Definer-0.1.65-1.x86_64.rpm">Linux (.rpm)</a>
    </div>
  </div>
  <div class="download-banner-group">
    <p class="download-banner-label">CLI td-export · 최신 릴리스</p>
    <div class="download-banner-links">
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/latest/download/td-export-macos-aarch64.tar.gz">macOS · Apple Silicon</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/latest/download/td-export-macos-x86_64.tar.gz">macOS · Intel</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/latest/download/td-export-linux-x86_64.tar.gz">Linux · x86_64</a>
      <a class="btn-ghost" href="https://github.com/TeiNam/rdbms-table-definer/releases/latest/download/td-export-windows-x86_64.zip">Windows · x86_64</a>
    </div>
  </div>
  <p class="download-banner-note"><a href="https://github.com/TeiNam/rdbms-table-definer/releases">모든 버전 보기</a> · 데스크톱 앱은 코드 서명이 없어 처음 실행할 때 OS 경고가 나옵니다. <a href="#설치">설치</a> 절을 참고하세요</p>
</aside>

## 무엇을 하는 도구인가요

테이블 정의서(table definition document)는 DB에 어떤 테이블이 있고, 각 테이블에 어떤 컬럼·타입·기본값·인덱스·제약 조건이 있는지를 사람이 읽을 수 있게 정리한 문서입니다. Table Definer는 이 정보를 `information_schema`와 시스템 카탈로그에서 읽어 세 가지 형식으로 씁니다. 메타데이터만 읽고 테이블에 든 행은 조회하지 않습니다.

| 형식 | 파일 이름 | 쓰임 |
|---|---|---|
| Excel | `{endpoint}.xlsx` | 스키마마다 시트 하나. 문서로 전달하거나 인쇄할 때 |
| Markdown | `{schema}({endpoint}).md` | 스키마마다 파일 하나. 위키·Git 저장소에 둘 때 |
| SQL | `{schema}({endpoint}).sql` | 스키마마다 파일 하나. CREATE DDL(MySQL은 서버가 돌려준 원문, PostgreSQL은 카탈로그로 재구성). 다른 DB에 같은 구조를 만들 때 |

대상은 MySQL 5.7 이상과 PostgreSQL 13~18입니다. 테이블과 뷰를 모두 다루고, 스키마를 골라 뽑거나 `tmp_%`처럼 와일드카드 패턴으로 테이블을 뺄 수 있습니다.

아래 영상은 CLI를 대화식으로 실행해 `shop` 스키마를 Markdown으로 뽑는 과정입니다. 뒤쪽은 만들어진 파일을 연 화면입니다.

<video class="post-video" src="/assets/img/rdbms-table-definer/demo.mp4" poster="/assets/img/rdbms-table-definer/demo-poster.webp" width="900" height="580" autoplay muted loop playsinline controls aria-label="터미널에서 td-export를 실행해 형식, DB 종류, 주소, 사용자, 비밀번호, 스키마, 제외할 테이블을 차례로 입력하고, 만들어진 shop(localhost).md 파일에서 컬럼·인덱스·외래 키를 훑어보는 화면. 비밀번호는 화면에 나오지 않는다. 소리는 없다"></video>

## 설치

[GitHub Releases](https://github.com/TeiNam/rdbms-table-definer/releases)에서 플랫폼에 맞는 CLI 압축 파일을 받습니다.

| 플랫폼 | 아키텍처 | 파일 |
|---|---|---|
| Linux | x86_64 | `td-export-linux-x86_64.tar.gz` |
| macOS | x86_64 | `td-export-macos-x86_64.tar.gz` |
| macOS | aarch64(Apple Silicon) | `td-export-macos-aarch64.tar.gz` |
| Windows | x86_64 | `td-export-windows-x86_64.zip` |

소스에서 빌드하려면 Rust 1.101 이상(stable)이 필요합니다.

```bash
cargo build --release
# 결과: target/release/td-export
```

코드가 바뀐 커밋이 `main` 브랜치에 들어올 때마다 패치 버전을 올려 네 플랫폼 바이너리를 만들고 릴리스를 자동으로 올립니다.

### 데스크톱 앱 설치 파일

0.1.56부터 릴리스에 데스크톱 앱 Table Definer 설치 파일도 함께 올라옵니다. 버전은 CLI와 같습니다.

| 플랫폼 | 파일 |
|---|---|
| macOS(Apple Silicon) | `Table.Definer_<버전>_aarch64.dmg` |
| Windows x86_64 | `Table.Definer_<버전>_x64_en-US.msi` 또는 `Table.Definer_<버전>_x64-setup.exe` |
| Linux x86_64 | `.AppImage`, `.deb`, `.rpm` |

설치 파일에 코드 서명이 없어서 처음 실행할 때 OS가 경고를 띄웁니다.

- **macOS**: “손상되었기 때문에 열 수 없습니다” 또는 “확인할 수 없습니다”라는 메시지가 나올 수 있습니다. `.dmg`에서 앱을 `응용 프로그램`(Applications) 폴더로 끌어다 놓은 뒤, 격리(quarantine) 속성을 한 번 지웁니다. 그다음부터는 정상으로 열립니다. 새 버전을 설치할 때마다 다시 해야 합니다. Intel 맥용 설치 파일은 아직 없습니다.

  ```bash
  xattr -dr com.apple.quarantine "/Applications/Table Definer.app"
  ```

- **Windows**: SmartScreen이 “Windows의 PC 보호” 창을 띄우면 **추가 정보 → 실행**을 누릅니다.
- **Linux**: AppImage에 실행 권한을 주거나(`chmod +x Table.Definer_*.AppImage`) `.deb`·`.rpm` 패키지로 설치합니다.

## CLI로 정의서 뽑기

플래그는 모두 선택입니다. 빠진 값은 실행할 때 대화식으로 묻습니다.

```bash
# 모두 대화식으로 입력 (기본 출력: Markdown)
./td-export

# PostgreSQL + Markdown
./td-export --db-type postgres --endpoint db.example.com --user postgres --database myapp

# 특정 스키마만, 제외 패턴과 함께
./td-export --target-db public,app_schema --except-tables 'tmp_%,log_%'

# 서버 인증서 검증 (예: RDS CA 번들)
./td-export --endpoint mydb.xxxx.rds.amazonaws.com --ssl-mode verify-full --ssl-ca global-bundle.pem

# 비밀번호는 환경 변수로, 결과는 다른 폴더에 (자동화용)
TD_EXPORT_PASSWORD="$DB_PASSWORD" ./td-export --endpoint db.example.com --user admin --target-db shop --output-dir ./out --strict </dev/null
```

스크립트에서는 마지막 예처럼 표준 입력을 `/dev/null`로 돌립니다. 플래그로 답하지 않은 질문은 기본값으로 넘어가고, 꼭 필요한 값이 빠졌으면 기다리지 않고 오류로 끝납니다.

비밀번호는 플래그로 받지 않습니다. 프로세스 목록(`ps`)이나 셸 기록에 남지 않도록 화면에 보이지 않는 프롬프트나 `TD_EXPORT_PASSWORD` 환경 변수로만 받습니다.

자동화에 쓸 때 알아 둘 플래그는 세 가지입니다.

| 플래그 | 하는 일 |
|---|---|
| `--check-connection` | 접속해 스키마 목록만 확인하고 끝냅니다. 파일은 만들지 않습니다 |
| `--strict` | 경고(건너뛴 객체, 조회 실패)가 하나라도 있으면 파일은 그대로 두고 종료 코드 1로 끝냅니다 |
| `--output-dir` | 결과를 쓸 폴더를 정합니다. 폴더는 미리 있어야 합니다 |

TLS 기본값 `prefer`는 서버가 지원하면 TLS로 접속하되 인증서는 검증하지 않습니다. 인증서까지 확인하려면 `verify-ca`나 `verify-full`에 `--ssl-ca`로 CA 파일을 줍니다. MySQL 8의 기본 인증(`caching_sha2_password`)은 서버 재시작 직후처럼 전체 인증이 필요할 때 TLS 없이 접속하지 못하므로, `--ssl-mode disable`에서 인증 오류가 나면 `prefer` 이상을 씁니다.

## 실제로 뽑아 보면

MySQL 8.4 컨테이너에 고객·주문 테이블 두 개를 만들고 0.1.65 CLI로 뽑아 봤습니다. `--target-db shop`으로 스키마를 고르고, 출력 형식만 바꿔 세 번 실행했습니다. 아래는 실행 로그의 끝부분입니다.

```bash
TD_EXPORT_PASSWORD=*** ./td-export --db-type mysql --output markdown \
  --endpoint rtd-mysql-demo --user root --target-db shop --output-dir ./out
```

```text
INFO td_export::run: shop Table Count : 2
INFO td_export::run: shop Table Column/Index/Const Load
INFO td_export::run: shop metadata in memory: 3.0KiB
INFO td_export::run: Export Complete.
```

`out/` 아래에 `shop(rtd-mysql-demo).md`, `shop(rtd-mysql-demo).sql`, `rtd-mysql-demo.xlsx` 세 파일이 생겼습니다. Markdown 파일의 `orders` 테이블 부분은 다음과 같습니다.

```markdown
## orders
**Information**
|Table type|Engine|Row format|Collate|Comment|
|---|---|---|---|---|
|BASE TABLE|InnoDB|Dynamic|utf8mb4_0900_ai_ci|주문|

**Columns**
|Name|Type|Nullable|Default|Charset|Collation|Key|Extra|Comment|
|---|---|---|---|---|---|---|---|---|
|id|bigint unsigned|NO||||PRI|auto_increment|주문 ID|
|customer_id|bigint unsigned|NO||||MUL||고객 ID|
|total_amount|decimal(12,2)|NO|0.00|||||주문 금액|
|status|varchar(20)|NO|'pending'|utf8mb4|utf8mb4_0900_ai_ci|||주문 상태|
|ordered_at|datetime|NO||||||주문 시각|

**Index**
- [Normal]idx_orders_customer_ordered(customer_id,ordered_at)

**Constraint**
- fk_orders_customer FOREIGN KEY (customer_id) Reference customer.id ON DELETE NO ACTION ON UPDATE NO ACTION
```

파일 맨 위에는 테이블 목록(Table List)이 목차로 붙습니다. 기본값 칸에서 문자열은 `'pending'`처럼 따옴표로 감싸서 기본값이 없는 컬럼(빈칸)과 기본값이 문자열 `'NULL'`이나 빈 문자열 `''`인 컬럼을 구분합니다.

SQL 파일은 빈 데이터베이스 `shop_copy`에 그대로 실행해 봤고, 두 테이블과 한글 코멘트가 그대로 만들어졌습니다.

## SQL 출력은 그대로 실행되게 만듭니다

SQL 출력은 문서이면서 다른 DB에 같은 구조를 만드는 스크립트이기도 합니다. 그래서 파일을 실행할 때 문제가 생기지 않도록 다음 일곱 가지를 정해 두었습니다.

- **외래 키 순서**: MySQL은 mysqldump처럼 파일 처음에 `FOREIGN_KEY_CHECKS`를 잠시 끄고 끝에서 원래 값으로 되돌립니다. PostgreSQL은 pg_dump처럼 외래 키를 `CREATE TABLE`에서 빼서 파일 끝의 `ALTER TABLE ... ADD CONSTRAINT`로 모읍니다.
- **다른 스키마를 참조하는 외래 키(PostgreSQL)**: `{schema}({endpoint}).cross-schema-fk.sql`이라는 별도 파일에 모읍니다. 모든 스키마 파일을 실행한 뒤에 이 파일들을 실행합니다. 이름순으로는 스키마 파일보다 앞에 오므로 `*.sql`을 순서대로 돌리면 안 됩니다.
- **뷰**: 참조하는 테이블이 먼저 만들어지도록 모든 테이블 뒤에 씁니다.
- **함수·확장**: 테이블이 쓰는 함수와 PostgreSQL 확장(`CREATE EXTENSION IF NOT EXISTS`)도 함께 씁니다. 트리거, 이벤트, 집계 함수, 권한은 쓰지 않습니다.
- **`DEFINER=`**: MySQL 뷰·루틴의 `DEFINER=` 절은 mysqldump처럼 그대로 둡니다. RDS 마스터 계정처럼 다른 계정으로 실행해 `ERROR 1227`이 나면 `--skip-definer`로 다시 뽑습니다.
- **`DROP TABLE`**: 쓰지 않습니다. CREATE DDL만 씁니다.
- **완료 표시(PostgreSQL)**: 0.1.61부터 파일 끝에 `/* PostgreSQL database dump complete */`를 써서 파일이 중간에 끊기지 않았음을 알립니다. 조회에 실패했거나 건너뛴 객체의 자리에는 실패 표시 주석을 남깁니다.

## 데스크톱 앱 Table Definer (베타)

데스크톱 앱은 CLI와 같은 입력을 폼으로 채워 실행하는 Tauri 앱입니다. 앱 안에 `td-export` CLI를 함께 넣어 두고 이 CLI를 실행하며, 진행 로그를 화면에 실시간으로 보여 줍니다.

![Table Definer 메인 화면. 환경별로 묶인 접속 목록과 저장 방식·저장 경로, 선택 생성·전체 생성 버튼이 있다](/assets/img/rdbms-table-definer/desktop.webp)

스크린샷의 프로필은 예시 데이터입니다. DB 접속 정보를 프로필로 한 번 저장해 두면, 하나든 여러 개든 전체든 버튼 한 번으로 정의서를 만듭니다.

- **접속 목록**: 프로필마다 환경(`prd`·`stg`·`dev`, 고르지 않으면 “미지정”)과 자유 태그를 붙입니다. 기본 보기는 환경별 그룹이고, 그룹 체크박스로 환경 단위로 고를 수 있습니다.
- **비밀번호**: OS 키체인(macOS 키체인, Windows 자격 증명 관리자, Linux Secret Service)에만 저장합니다. 프로필 파일(`profiles.json`)에는 남지 않습니다.
- **일괄 생성**: 고른 프로필을 하나씩 차례로 실행합니다. 고른 순서와 관계없이 prd → stg → dev → 미지정 순서로 돌고, 한 프로필이 실패해도 나머지는 계속합니다.
- **결과 폴더**: 같은 서버를 가리키는 프로필끼리 파일을 덮어쓰지 않도록 `<저장 폴더>/<프로필 이름>/` 아래에 저장합니다.
- **접속 테스트**: 저장하기 전에 접속만 확인합니다(CLI `--check-connection`, 제한 시간 10초). 대상 스키마가 0개면 성공 대신 경고를 보여 줍니다.
- **언어·테마**: 한국어와 English를 고를 수 있고, 처음에는 OS 언어를 따릅니다. 테마는 OS의 다크·라이트 설정을 따릅니다.
- **업데이트 확인**: 앱을 켤 때 GitHub의 최신 릴리스와 버전을 비교하고, 새 버전이 있으면 화면 아래에 표시합니다. 설정에서 끌 수 있습니다.

{% include diagram.html src="table-definer-batch-run.svg" caption="고른 프로필을 차례로 돌며, 필요하면 SSH 터널을 열고 CLI로 정의서를 만듭니다" %}

### SSH 터널로 bastion 너머의 DB에 접속합니다

DB가 bastion(점프 호스트, 외부에서 내부망으로 들어가는 중계 서버) 뒤에 있어 바로 접속할 수 없을 때가 있습니다. 편집 창에서 “SSH 터널 사용”을 켜면, 앱이 실행 직전에 시스템 `ssh`(OpenSSH)로 로컬 포트 포워딩을 열고 끝나면 닫습니다.

- 터널을 쓰면 프로필의 Endpoint·Port에는 **bastion에서 보이는 DB 주소**를 적습니다.
- 인증은 ssh-agent·`~/.ssh/config`(별칭·ProxyJump 포함), 키 파일, SSH 비밀번호 가운데 고릅니다. 비밀번호와 키 암호는 키체인에 저장하고 실행할 때 `SSH_ASKPASS`로 ssh에 넘기므로 명령줄 인자에 나타나지 않습니다.
- 로컬 포트는 기본으로 실행할 때마다 비어 있는 포트를 자동으로 고르고, 포워딩은 항상 `127.0.0.1`에만 엽니다.
- 처음 보는 서버의 호스트 키는 자동으로 `known_hosts`에 추가하고(`StrictHostKeyChecking=accept-new`), 나중에 키가 바뀌면 접속을 거부합니다.
- CLI가 `127.0.0.1`로 접속하므로 SSL 모드 `verify-full`은 인증서 호스트 이름이 맞지 않아 쓸 수 없습니다. 대신 `verify-ca`를 씁니다.
- `--source-label`로 원래 DB 주소를 넘기므로 결과 파일 이름은 직접 접속했을 때와 같습니다.

여러 DB가 같은 bastion을 쓰면 메뉴의 “SSH 접속 관리…”에 bastion 정보를 한 번 저장해 두고, 프로필에서는 그 접속을 가리키게 할 수 있습니다. 접속 정보나 비밀번호를 바꾸면 그 접속을 쓰는 모든 프로필에 바로 반영됩니다.

### 실행과 빌드

설치 파일을 쓰지 않고 소스에서 직접 빌드하려면 Rust 1.101 이상과 Node.js 22 이상이 있어야 합니다. Linux에서는 Tauri가 요구하는 패키지(webkit2gtk 4.1 등)와 Secret Service 구현(gnome-keyring, KWallet 등)도 필요합니다.

```bash
cd desktop
npm ci
npm run tauri dev     # 개발 실행 (루트 CLI 를 릴리즈 빌드해 사이드카로 복사)
npm run tauri build   # 설치 파일 생성
```

베타라서 검증 범위가 정해져 있습니다. macOS에서는 앱 빌드·실행, 키체인 저장·조회·삭제, Docker의 MySQL 8.4·PostgreSQL 18에 앱과 같은 인자로 CLI를 실행하는 것까지 확인했습니다. SSH 터널은 macOS에서 Docker sshd·MySQL로 확인했습니다. Windows·Linux는 CI에서 빌드와 단위 테스트만 확인하고, Windows 내장 OpenSSH에서 `SSH_ASKPASS`가 동작하는지는 아직 검증 범위에 들어 있지 않습니다.

## 원본 TD-EXPORT와 달라진 점

| 항목 | Go 판 | Rust 판 |
|---|---|---|
| PostgreSQL | 지원 안 함 | 13~18 지원 |
| 메타데이터 수집 | 순차 | 병렬(순서 유지) |
| 파셜 인덱스 `WHERE` | 없음 | 보존 |
| 추출 계측 | 없음 | 느린 테이블 경고, 메모리 추정 |
| 데스크톱 앱 | 없음 | Table Definer(베타) |

출력은 원본 Go 판과 바이트 단위로 최대한 맞췄습니다. 다만 버그를 고치면서 일부러 달라진 곳이 있습니다. Markdown 뷰 코드 블록을 표준 펜스로 바꿨고, 인덱스 종류(`[Unique]`·`[Fulltext]`·`[Spatial]`)를 구분하며, SQL 출력에서 `DROP TABLE IF EXISTS`를 빼고 CREATE만 씁니다. 원본의 오타 `Referance`는 `Reference`로 고쳤습니다.

## 사용 안내

라이선스는 원본과 같은 MIT이고, 원본 저작권(© 2023 Sizzlei)과 이 포트의 저작권(© 2026 teinam) 고지를 함께 담았습니다. 회사 업무에는 그대로 쓰셔도 됩니다. 사내 문서화, 교육, 오픈소스 기여, 개인 프로젝트도 마찬가지입니다. 다만 코드를 고쳐 팔거나 이 코드로 유료 제품·서비스를 만드는 일은 하지 말아 주시기를 부탁드립니다. MIT 라이선스가 법적으로 막는 것은 아니지만, 원작자와 포트 기여자의 노력을 존중해 달라는 뜻입니다. 그런 용도로 써야 한다면 원작자와 이 포트의 기여자에게 먼저 문의해 주세요.

PostgreSQL에서 쓰려면 접속 계정에 데이터베이스 `CONNECT`, 스키마 `USAGE`, `information_schema`·`pg_catalog` 조회 권한이 있어야 합니다.

## 생각: CLI만으로는 번거로워서 GUI를 붙였습니다

여기서부터는 도구를 만든 사람으로서 하는 개인적인 이야기입니다.

sizzlei님의 TD-EXPORT는 테이블 정의서를 명령 하나로 뽑아 주는 도구였습니다. 원작자의 허락을 받아 이것을 Rust로 옮기면서 PostgreSQL 지원을 더했습니다.

그런데 CLI만으로 쓰다 보니 제약이 많았습니다. 접속할 DB가 늘어날수록 매번 플래그를 다시 채워야 했고, bastion을 거치는 환경에서는 터널을 따로 열어 두고 실행해야 해서 번거로웠습니다. 그래서 접속 목록을 저장해 두고 계속 관리할 수 있도록 GUI를 붙였습니다. 그렇게 나온 것이 데스크톱 앱 Table Definer이고, SSH 터널도 앱이 실행할 때마다 알아서 열고 닫게 했습니다.

이렇게 뽑은 스키마 정의를 버전으로 관리하고 비교하는 도구 [Database Diff](/products/database-diff/)도 따로 만들었습니다. 두 버전의 차이와 그 변경을 적용하고 되돌리는 DDL을 만들어 줍니다.
