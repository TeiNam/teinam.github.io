---
date: 2026-12-08 21:00:00 +0900
title: "AWS, RDS·Aurora PostgreSQL에서 DB 사용자마다 접속할 수 있는 네트워크를 정하는 pg_tle 예제 소개"
category: news
subcategory: security
excerpt: "보안 그룹은 어느 네트워크가 DB에 닿을 수 있는지를 정하지만, 그 네트워크에서 어느 DB 사용자로 로그인하는지는 보지 않습니다. AWS Database Blog가 pg_tle의 clientauth 훅으로 같은 네트워크 안에서도 사용자마다 접속을 허용하거나 거부하는 예제를 소개했습니다. 보안 그룹과 무엇이 다른지, AWS 예제가 전제하는 pg_tle 버전과 켜는 법, 규칙 때문에 접속이 막히는 경우와 대비책을 정리합니다."
last_modified_at: 2026-12-08
permalink: /news/:title/
image: /assets/img/og/pg-tle-clientauth-access-control.png
---

AWS Database Blog가 12월 8일(한국 시각) Amazon RDS for PostgreSQL과 Amazon Aurora PostgreSQL에서 DB 사용자마다 접속할 수 있는 네트워크를 정하는 방법을 소개했습니다.[^aws-blog] 쓰는 도구는 pg_tle(Trusted Language Extensions for PostgreSQL)의 clientauth 훅입니다. pg_tle는 PostgreSQL 인스턴스의 파일 시스템에 접근하지 않고도 확장을 만들어 설치하게 해 주는 오픈소스 개발 키트이고[^rds-tle], 훅(hook)은 PostgreSQL 기능을 확장하도록 열어 둔 내부 콜백 지점입니다.[^rds-hooks]

보안 그룹은 어느 네트워크가 DB 인스턴스에 닿을 수 있는지를 정합니다. 규칙에는 IP 주소 범위, 포트, 다른 보안 그룹이 들어가고, DB 사용자는 들어가지 않습니다.[^sg][^aws-blog] 직접 운영하는 PostgreSQL이라면 사용자별 규칙을 pg_hba.conf(호스트 기반 인증 설정 파일)에 적습니다.[^pg-hba] RDS와 Aurora에서는 서비스가 이 파일을 관리해 사용자가 고칠 수 없습니다.[^aws-blog] clientauth 훅은 연결마다 DB 사용자 이름과 클라이언트 주소를 함께 보므로, 같은 네트워크에서 온 연결이라도 한 사용자는 받고 다른 사용자는 거부할 수 있습니다.[^aws-blog]

AWS 예제는 pg_tle 1.4.0 이상을 전제로 하고, 기능을 켜려면 파라미터를 바꾼 뒤 재부팅해야 합니다.[^aws-blog][^tle-hooks] 훅 함수가 오류를 내면 연결도 거부됩니다.[^aws-blog][^tle-hooks] 규칙에 막혀 관리자까지 접속하지 못할 수 있으므로, AWS는 관리용 사용자가 훅을 건너뛰게 해 두는 대비를 함께 권합니다.[^aws-blog]

이 글은 2026년 12월 8일(KST)에 확인한 AWS 블로그와 사용 설명서, pg_tle 저장소의 문서·릴리스 노트·소스, PostgreSQL 13·18 문서와 소스를 기준으로 합니다.

## 보안 그룹은 네트워크를 거르고, 훅은 같은 네트워크 안에서 사용자를 거른다

AWS 예제에 나오는 주소로 상황을 하나 가정해 봅시다.

- 애플리케이션 서버는 VPC 안의 172.31.1.0/24 대역에 있고 `app_user`로 접속합니다.
- 운영자는 VPN으로 연결된 사내망 192.168.1.0/24에서 권한이 큰 `admin_user`로 접속합니다.
- 보안 그룹은 두 대역 모두에 PostgreSQL 포트를 열어 둡니다.

세 연결 모두 비밀번호가 맞다면 결과는 다음과 같습니다. 오른쪽 열은 clientauth 규칙을 더한 경우입니다. 이 규칙은 `admin_user`가 172.31.0.0/16에서 접속하지 못하게 합니다.

| 연결 | 보안 그룹만 있을 때 | clientauth 규칙을 더하면 |
| --- | --- | --- |
| `app_user`, 172.31.1.0/24(애플리케이션 서버) | 허용 | 허용 |
| `admin_user`, 192.168.1.0/24(사내망) | 허용 | 허용 |
| `admin_user`, 172.31.1.0/24(애플리케이션 서버) | 허용 | 거부 |

보안 그룹은 172.31.1.0/24를 열어 둔 이상 그 대역에서 PostgreSQL 포트로 오는 연결을 모두 들여보냅니다. 어느 DB 사용자로 로그인하는지는 보안 그룹 규칙에 없기 때문입니다.[^sg][^aws-blog] 그래서 셋째 줄처럼 `admin_user`의 비밀번호만 맞으면 애플리케이션 서버에서도 `admin_user`로 접속할 수 있습니다. 애플리케이션 서버에 침입한 사람이 이 비밀번호까지 알아내면, 그 서버에서 곧바로 `admin_user`의 권한을 얻는다는 뜻입니다.

clientauth 규칙을 더하면 셋째 줄만 거부로 바뀝니다. 172.31.1.0/24는 172.31.0.0/16 안에 들기 때문입니다. 첫째 줄은 사용자가 다르고, 둘째 줄은 주소가 172.31.0.0/16 밖이라 규칙에 걸리지 않습니다.[^aws-blog]

두 장치는 서로를 대신하지 않습니다. 보안 그룹이 허용하지 않은 트래픽은 DB 인스턴스에 닿지 않으므로[^sg], 훅이 보는 것은 보안 그룹을 통과한 연결뿐입니다. 보안 그룹이 네트워크를 거른 다음 훅이 그 네트워크에서 온 연결에 사용자별 판단을 더합니다.[^aws-blog]

## 훅은 인증이 끝난 뒤에 돌고, 연결을 더 막을 수만 있다

PostgreSQL은 접속을 받으면 먼저 pg_hba.conf에서 연결 유형, 클라이언트 주소, 데이터베이스, 사용자 이름이 처음으로 맞는 줄(레코드) 하나를 고릅니다. 그리고 그 줄에 적힌 방식으로 인증합니다.[^pg-hba] 맞는 줄이 없거나 `reject` 줄에 걸린 연결은 여기서 끊깁니다.[^pg-hba][^pg-auth]

clientauth 훅은 그다음, 인증 결과를 클라이언트에 알리기 전에 불립니다.[^pg-auth] 훅은 먼저 건너뛰기 목록(훅을 거치지 않을 사용자·데이터베이스를 적어 두는 파라미터)을 확인합니다. 접속한 사용자나 데이터베이스가 목록에 있으면 clientauth가 꺼진 것처럼 진행되고, 없으면 등록된 함수를 실행합니다.[^tle-hooks][^tle-src]

함수는 접속 정보(`port`)와 인증 결과(`status`)를 받습니다. `port`에는 클라이언트 주소(`remote_host`), 데이터베이스 이름(`database_name`), DB 사용자 이름(`user_name`) 같은 값이 들어 있습니다.[^tle-hooks] 함수가 돌려주는 값에 따라 다음처럼 됩니다.[^tle-hooks][^pg-auth]

- 빈 문자열이 아닌 값을 돌려주거나 예외를 던지면, 그 내용이 오류로 사용자에게 전달되고 연결이 실패합니다.
- 빈 문자열이나 `void`를 돌려주면 clientauth는 연결을 막지 않고 연결 여부는 인증 결과대로 정해집니다.

그래서 clientauth 함수는 연결을 더 막을 수는 있어도 실패한 인증을 통과시키지는 못합니다. 훅은 인증 결과를 값으로 넘겨받을 뿐이고, 연결을 받을지는 훅이 끝난 뒤 그 결과로 정해지기 때문입니다. 비밀번호가 틀린 연결은 함수가 무엇을 돌려주든 실패합니다.[^pg-auth][^tle-hooks]

함수는 백그라운드 워커(background worker, 서버가 따로 띄워 두는 작업 프로세스)에서 실행됩니다. 접속을 처리하는 프로세스는 접속 정보를 워커에 넘기고 워커가 처리를 마칠 때까지 기다립니다. 워커가 오류를 돌려주면 연결을 거부합니다.[^tle-src] 클라이언트가 어느 데이터베이스로 접속하든, 실행되는 함수는 `pgtle.clientauth_db_name` 데이터베이스에 등록된 것입니다.[^tle-hooks]

{% include diagram.html src="pgtle-clientauth-flow.svg" caption="clientauth 함수는 인증이 끝난 뒤 돌고, 실패한 인증을 통과시키지는 못합니다" %}

## AWS 예제는 거부 목록과 허용 목록 두 가지다

AWS 예제는 규칙을 테이블에 담습니다. pg_tle 확장 `my_customized_hba` 안에 규칙 테이블 `client_hba_rules`와 훅 함수를 만들고 `pgtle.register_feature`로 함수를 clientauth에 등록합니다.[^aws-blog] 규칙 한 행에는 DB 사용자 이름, 네트워크(`cidr` 타입), 효과(`allow` 또는 `deny`)가 들어갑니다. 함수는 접속 주소(`remote_host`)를 `inet`으로 바꿔 규칙의 네트워크 안에 드는지(`<<=`) 비교합니다.[^aws-blog]

- **거부 목록**: `deny` 규칙에 맞는 연결만 막고 나머지는 받습니다. 앞 절의 규칙(`admin_user`, `172.31.0.0/16`, `deny`)이 이 예제입니다.
- **허용 목록**: `deny` 규칙에 맞는 연결을 막고, 맞는 `allow` 규칙이 없는 연결도 거부합니다. 예제는 앞의 거부 규칙에 `app_user`, `0.0.0.0/0`, `allow` 규칙을 더합니다.[^aws-blog]

허용 목록으로 바꾸면 결과가 이렇게 달라집니다.[^aws-blog]

| 연결 | 거부 목록 | 허용 목록 |
| --- | --- | --- |
| `admin_user`, 172.31.1.0/24에서 | 거부 | 거부 |
| `admin_user`, 192.168.1.0/24에서 | 허용 | 거부 |
| `app_user`, 172.31.1.0/24에서 | 허용 | 허용 |

둘째 줄이 바뀐 까닭은 `admin_user`에 맞는 `allow` 규칙이 없기 때문입니다. 예제 함수는 `deny` 규칙을 먼저 보고, 걸리지 않은 연결에만 `allow` 규칙을 찾습니다.[^aws-blog] 그래서 앞 절의 구성에서 허용 목록을 쓰면서 사내망의 `admin_user`를 받으려면, 그 주소를 덮는 `admin_user`의 `allow` 규칙이 있어야 합니다. 예를 들어 `admin_user`, `192.168.1.0/24`, `allow` 규칙을 더하면 됩니다.

두 예제의 규칙은 IPv4 주소만 덮습니다. 거부 목록에서는 `admin_user`가 IPv6(`2001:db8::/64`)로 접속하면 거부 규칙을 피해 허용되고, 허용 목록에서는 `app_user`도 IPv6로는 거부됩니다. `0.0.0.0/0`은 IPv6 주소와 맞지 않기 때문입니다.[^aws-blog] DB 인스턴스가 IPv6 연결을 받는다면 클라이언트가 쓸 수 있는 주소 체계마다 규칙을 넣으라고 AWS는 권합니다.[^aws-blog]

허용 목록은 같은 확장의 버전을 1.0에서 1.1로 올려 함수만 바꿉니다. `pgtle.install_update_path`로 업데이트 경로를 만들고 `ALTER EXTENSION my_customized_hba UPDATE TO '1.1'`로 적용합니다. 이렇게 하면 규칙 테이블과 먼저 넣은 거부 규칙이 그대로 남습니다.[^aws-blog] 확장을 지우면 규칙 테이블과 규칙도 함께 지워집니다. 그래서 AWS는 훅 로직을 바꿀 때 확장을 지우지 말고 업데이트 경로를 쓰라고 권합니다.[^aws-blog]

## 켜기 전에는 pg_tle 버전을, 켠 뒤에는 워커를 확인한다

clientauth 훅은 2023년 9월 GitHub에 릴리스된 pg_tle 1.2.0에서 처음 구현됐습니다.[^tle-releases] AWS 예제는 DB 엔진에 pg_tle 1.4.0 이상이 들어 있다는 전제로 쓰였습니다.[^aws-blog] pg_tle 1.4.0 이상이 들어간 엔진 버전은 다음과 같습니다.[^rds-ext][^aurora-ext]

| 메이저 버전 | RDS for PostgreSQL | Aurora PostgreSQL |
| --- | --- | --- |
| 18 | 18.1부터 1.5.2 | 18.3부터 1.5.2 |
| 17 | 17.1부터 1.4.0, 17.7부터 1.5.2 | 17.4부터 1.4.0, 17.7부터 1.5.2 |
| 16 | 16.2-R3부터 1.4.0, 16.11부터 1.5.2 | 16.3부터 1.4.0, 16.11부터 1.5.2 |
| 15 | 15.6-R3부터 1.4.0, 15.15부터 1.5.2 | 15.7부터 1.4.0, 15.15부터 1.5.2 |
| 14 | 14.11-R3부터 1.4.0, 14.20부터 1.5.2 | 14.12부터 1.4.0, 14.20부터 1.5.2 |
| 13 | 13.14-R3부터 1.4.0, 13.23은 1.5.2 | 표에 pg_tle 없음 |

pg_tle를 설정하려면 `rds_superuser` 권한과 사용자 지정 DB 파라미터 그룹이 필요합니다.[^rds-req][^aurora-req] AWS 예제는 그 파라미터 그룹의 `shared_preload_libraries`에 pg_tle가 들어 있고, `postgres` 사용자가 `rds_superuser`와 `pgtle_admin` 권한을 갖고 접속하는 환경을 전제로 합니다.[^aws-blog] clientauth는 다음 파라미터로 설정합니다.[^tle-hooks]

| 파라미터 | 기본값 | 하는 일 |
| --- | --- | --- |
| `pgtle.enable_clientauth` | `off` | `on`이면 등록된 함수가 있을 때만 실행하고, `require`면 등록된 함수가 없을 때 건너뛰기 목록에 없는 접속을 모두 거부 |
| `pgtle.clientauth_db_name` | `postgres` | 등록된 clientauth 함수를 찾는 데이터베이스 |
| `pgtle.clientauth_num_parallel_workers` | `1` | 접속 요청을 병렬로 처리할 워커 수 |
| `pgtle.clientauth_users_to_skip` | 빈 값 | 훅을 건너뛸 사용자 목록(쉼표로 구분) |
| `pgtle.clientauth_databases_to_skip` | 빈 값 | 훅을 건너뛸 데이터베이스 목록(쉼표로 구분) |

`pgtle.clientauth_db_name`과 워커 수는 재시작해야 바뀌고, 나머지 세 값은 설정을 다시 읽으면 바뀝니다.[^tle-hooks] 다만 `pgtle.enable_clientauth`를 `off`에서 `on`이나 `require`로 켤 때는 재시작해야 합니다. 서버가 시작할 때 이 값이 `off`면 pg_tle가 훅과 워커를 아예 등록하지 않기 때문입니다.[^tle-hooks][^tle-src] 끌 때는 재시작하지 않아도 되지만 워커가 자원을 쓰지 않도록 재시작을 권합니다.[^tle-hooks]

AWS 예제는 DB 파라미터 그룹에서 `pgtle.clientauth_db_name`, `pgtle.enable_clientauth`, `pgtle.clientauth_users_to_skip` 세 값을 바꾸고 DB 인스턴스를 재부팅합니다. Aurora PostgreSQL에서는 리더를 포함한 클러스터의 모든 인스턴스에 설정을 적용하고 인스턴스마다 재부팅합니다. DB 클러스터 파라미터 그룹에서 설정할 수도 있습니다.[^aws-blog]

재부팅한 뒤에는 `pgtle.enable_clientauth` 값이 아니라 워커를 봐야 합니다. 값은 바꾸는 즉시 `on`으로 보이지만 워커는 인스턴스가 재시작해야 뜹니다. 워커가 없으면 훅이 동작하지 않아 기능을 끈 것처럼 인증됩니다.[^aws-blog] 다음 쿼리에서 행이 나오지 않으면 훅이 아직 동작하지 않는 상태입니다.[^aws-blog]

```sql
SELECT pid, backend_type FROM pg_stat_activity WHERE backend_type = 'pg_tle_clientauth worker';
```

함수를 등록한 뒤에는 규칙에 걸리는 연결을 직접 시도해 거부되는지 확인합니다.[^aws-blog]

## 함수가 실패하면 연결도 거부된다

clientauth 훅은 실패하면 닫히는(fail closed) 방식입니다. 함수가 예외를 던지거나 실행 중 오류가 나면 그 메시지가 클라이언트에 전달되고 연결이 거부됩니다. 함수의 버그가 거부 규칙처럼 연결을 막는다는 뜻입니다.[^aws-blog][^tle-hooks] `pgtle.enable_clientauth`가 `require`인데 등록된 함수가 없을 때도, 건너뛰기 목록에 든 사용자·데이터베이스를 뺀 모든 접속이 거부됩니다.[^tle-hooks][^tle-src]

다음 경우에도 접속이 막히거나 규칙이 뜻대로 걸리지 않습니다.

- **`log_hostname`을 켠 경우**: 서버가 클라이언트의 역방향 DNS를 조회하면 `remote_host`에 IP 주소 대신 호스트 이름이 들어갑니다. 그러면 예제 함수의 `inet` 변환이 실패해 연결이 거부됩니다. 대처는 `log_hostname`을 `off`로 두는 것입니다.[^aws-blog]
- **RDS Proxy나 커넥션 풀러를 거치는 경우**: `remote_host`가 프록시의 주소여서 훅이 클라이언트의 출발 네트워크를 판단할 수 없습니다. 대처는 규칙을 프록시의 서브넷 기준으로 쓰고, 프록시에 닿을 수 있는 클라이언트 네트워크를 프록시의 보안 그룹으로 제한하는 것입니다.[^aws-blog]
- **허용 목록의 행을 실수로 지운 경우**: 허용 규칙이 없어진 사용자의 새 연결이 모두 거부됩니다.[^aws-blog]
- **워커를 등록하지 못한 경우**: pg_tle 1.3.3부터는 clientauth 워커를 설정한 수만큼 등록하지 못하면 서버가 시작하지 않습니다.[^tle-releases] 워커 수는 늘 `max_worker_processes`보다 작게, 다른 워커가 뜰 여유를 남겨 두어야 합니다.[^tle-hooks]

규칙 때문에 관리자까지 접속하지 못하게 되는 경우에 대비해, AWS는 관리용 사용자로 접속할 길 세 가지를 듭니다. 관리용 사용자를 `pgtle.clientauth_users_to_skip`에 넣기, clientauth를 설치한 데이터베이스를 `pgtle.clientauth_databases_to_skip`에 넣기, `pgtle.enable_clientauth`를 잠시 `off`로 바꾸기입니다.[^aws-blog] 설정 예제도 마스터 사용자 `postgres`를 건너뛰기 목록에 넣어, 규칙에 막혀도 이 사용자로는 접속할 수 있게 합니다. 다만 건너뛰는 사용자는 모든 규칙을 우회하므로, 그 사용자로 인증할 수 있는 사람은 보안 그룹이 열어 둔 어느 네트워크에서든 접속할 수 있습니다.[^aws-blog][^sg]

규칙은 인증에 영향을 주지 않고 시험할 수 있습니다. `jsonb_populate_record`로 만든 `port` 값으로 훅 함수를 직접 부르면, 거부될 연결은 정책 오류를 내고 허용될 연결은 오류 없이 끝납니다.[^aws-blog] 예제 함수는 판단의 자세한 내용을 `RAISE LOG`로 서버 로그에 남기고 클라이언트에는 일반적인 메시지만 돌려줍니다. 그래서 거부된 사용자는 어느 규칙에 걸렸는지 알 수 없고, 관리자는 로그에서 사용자, 데이터베이스, 출발지 주소를 확인할 수 있습니다.[^aws-blog]

## 규칙 테이블의 잠금과 워커 수가 인증을 늦출 수 있다

예제 함수는 연결마다 `client_hba_rules`를 `SELECT`로 읽고 그 결과로 접속을 판단합니다. 그래서 충돌하는 잠금 때문에 이 `SELECT`가 기다리면 인증도 늦어집니다.[^aws-blog] `SELECT`가 잡는 ACCESS SHARE 잠금은 ACCESS EXCLUSIVE 잠금(잡은 트랜잭션만 테이블에 접근하게 하는 잠금)과만 충돌합니다. ACCESS EXCLUSIVE 잠금은 `VACUUM FULL`, `TRUNCATE`, 여러 형태의 `ALTER TABLE` 등이 잡습니다.[^pg-lock]

`VACUUM`과 autovacuum이 테이블 끝의 빈 페이지를 잘라낼 때도 이 잠금이 필요합니다. 이 잘라내기는 테이블 저장 파라미터 `vacuum_truncate`로 테이블마다 정하고 기본값은 `true`입니다.[^pg-vacuum] AWS 예제는 규칙 테이블에 `vacuum_truncate=false`를 걸어 `VACUUM`과 autovacuum이 빈 페이지를 잘라내려고 이 잠금을 잡지 않게 했습니다.[^aws-blog]

접속을 처리하는 프로세스는 워커가 함수를 다 실행할 때까지 기다리고 워커 수의 기본값은 1입니다.[^tle-src][^tle-hooks] 짧은 시간에 접속이 몰려 인증이 늦어지면 `pgtle.clientauth_num_parallel_workers` 조정을 검토하라고 AWS는 권합니다. 이 파라미터는 재시작해야 적용됩니다.[^aws-blog][^tle-hooks]

## 훅 함수는 rds_superuser 권한으로 돈다

clientauth 함수는 슈퍼유저 권한으로 실행되고, RDS와 Aurora에서는 그 권한이 `rds_superuser`입니다. 그래서 함수는 클라이언트가 접속할 때마다 특권 명령을 실행할 수 있습니다.[^aws-blog][^tle-hooks] 함수를 `SECURITY DEFINER`로 정의하고 필요한 권한만 가진 역할을 소유자로 두면, 함수는 `rds_superuser` 대신 그 소유자의 권한으로 돕니다.[^aws-blog]

예제 함수는 `search_path`를 `pg_catalog, pg_temp`로 고정해 public 스키마에 있는 같은 이름의 객체가 훅의 동작을 바꾸지 못하게 합니다. 새 스키마는 원래 `PUBLIC`에 접근 권한을 주지 않습니다. 예제는 `REVOKE ALL ON SCHEMA my_customized_hba FROM PUBLIC`으로 이를 명시해 다른 사용자가 규칙을 읽거나 바꾸지 못하게 합니다.[^aws-blog] 다만 `rds_superuser`를 가진 역할은 소유자와 관계없이 함수와 테이블을 모두 바꿀 수 있어서 모든 연결의 인증 판단을 좌우할 수 있습니다.[^aws-blog]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 보안 그룹에 여러 대역을 열어 둔 사용자 | 대역마다 접속해야 하는 DB 사용자, 권한이 큰 사용자를 받지 않을 대역 |
| clientauth를 도입하려는 사용자 | 엔진 버전에 들어간 pg_tle가 AWS 예제의 전제인 1.4.0 이상인지(위 표) |
| 파라미터를 바꾼 사용자 | 재부팅 뒤 `pg_tle_clientauth worker`가 떴는지, Aurora는 리더를 포함한 모든 인스턴스 |
| 거부 목록·허용 목록을 쓰려는 사용자 | IPv6 규칙, 관리용 사용자·데이터베이스 건너뛰기 설정 |
| RDS Proxy나 풀러를 거치는 사용자 | 훅이 보는 `remote_host`는 프록시 주소, 규칙은 프록시 서브넷 기준 |
| `log_hostname`을 켠 사용자 | 켜 두면 `inet` 변환 실패로 연결이 거부될 수 있음, `off` 유지 |
| 규칙 테이블을 관리하는 사용자 | `VACUUM FULL`이나 여러 형태의 `ALTER TABLE`처럼 ACCESS EXCLUSIVE 잠금을 잡는 작업이 인증을 늦출 수 있음 |

## 생각: 권한이 큰 계정을 운영자 네트워크에 묶어 두는 데 쓸 만하다

여기서부터는 개인적인 생각입니다.

보안 그룹이 있는데 이 기능이 왜 필요하냐고 묻는다면, 둘이 거르는 대상이 다르다고 답하겠습니다. 보안 그룹은 출발지와 포트를 보고[^sg], clientauth 훅은 그 출발지에서 어느 DB 사용자로 로그인하는지를 봅니다.[^aws-blog] 애플리케이션 서버 대역을 DB에 열어 두면 그 대역에서는 관리자 계정으로도 로그인을 시도할 수 있습니다.[^sg] 그러니 권한이 큰 계정을 운영자 네트워크에만 묶어 두는 데 이 훅이 쓸 만하다고 봅니다. 애플리케이션이 RDS Proxy를 거친다면 훅이 보는 주소는 프록시 주소여서[^aws-blog], 애플리케이션 계정보다 사람이 직접 붙는 운영 계정에 더 잘 맞는다고 봅니다.

대신 실패하는 방식이 달라집니다. pg_hba.conf는 서버가 시작할 때와 설정을 다시 읽으라는 SIGHUP 신호를 받을 때 읽히고, 바꾼 내용은 `pg_hba_file_rules` 뷰로 미리 점검할 수 있습니다.[^pg-hba] clientauth 함수는 접속마다 돌고 함수의 버그나 실수로 지운 허용 규칙 한 행이 곧바로 새 연결을 막습니다.[^aws-blog] 접근 제어가 테이블과 함수로 옮겨 온 만큼 이 확장은 애플리케이션 스키마처럼 다루는 편이 맞다고 생각합니다. 로직은 업데이트 경로로만 바꾸고, 바꾸기 전에 함수를 직접 불러 규칙을 시험하고, 테스트 인스턴스를 먼저 거치는 식입니다.[^aws-blog]

규칙에서 가장 놓치기 쉬운 것은 주소 체계라고 봅니다. 두 예제는 IPv4 규칙만 넣으면 IPv6 연결이 거부 목록을 빠져나가거나 허용 목록에 막힌다는 것을 보여 줍니다.[^aws-blog] pg_hba.conf도 맞는 레코드가 없으면 거부하므로[^pg-hba] 기본을 거부로 두는 허용 목록 쪽이 pg_hba.conf의 동작에 더 가깝습니다. 그만큼 잠김 사고에 대비해야 하니, 저라면 허용 목록을 켜기 전에 건너뛰기 사용자부터 정하고 그 계정의 자격 증명을 따로 관리하겠습니다. 건너뛰기 사용자는 모든 규칙을 우회하기 때문입니다.[^aws-blog]

## 참고 자료

[^aws-blog]: [Access control with Trusted Language Extensions for PostgreSQL — AWS Database Blog](https://aws.amazon.com/blogs/database/access-control-with-trusted-language-extensions-for-postgresql/). 2026-12-07(UTC−7) 게시, 한국 시각 12월 8일. 서비스가 pg_hba.conf를 관리해 고칠 수 없다는 점(페이지 요약문), 보안 그룹과 훅의 역할 차이, clientauth 훅의 동작, 전제 조건, 파라미터 설정과 재부팅 절차, 워커 확인 쿼리, 거부 목록·허용 목록 예제와 함수 코드, 성능·보안·운영 고려 사항.
[^sg]: [Controlling access with security groups — Amazon RDS User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Overview.RDSSecurityGroups.html), [Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/Overview.RDSSecurityGroups.html). 보안 그룹이 DB 인스턴스(Aurora는 DB 클러스터)로 드나드는 트래픽을 제어하고, 규칙은 IP 주소 범위·포트·다른 보안 그룹으로 접근을 허용한다는 설명.
[^tle-hooks]: [Trusted Language Extensions hooks — aws/pg_tle (GitHub)](https://github.com/aws/pg_tle/blob/main/docs/04_hooks.md). main 브랜치, 2025-03-18 마지막 수정. clientauth 함수 정의와 `port`·`status`, 반환값의 의미, 파라미터 5개의 값·적용 시점·기본값, 건너뛰기 목록의 동작, 슈퍼유저 실행 경고.
[^tle-releases]: [Releases — aws/pg_tle (GitHub)](https://github.com/aws/pg_tle/releases). v1.2.0은 2023-09-07 게시. 1.2.0의 clientauth 구현과 1.3.3의 워커 등록 실패 처리.
[^tle-src]: [src/clientauth.c — aws/pg_tle (GitHub)](https://github.com/aws/pg_tle/blob/main/src/clientauth.c). main 브랜치, 2026-06-17 마지막 수정. 훅과 워커를 등록하는 조건, 건너뛰기 목록을 함수보다 먼저 확인하는 순서, 백엔드가 워커 결과를 기다렸다가 오류면 거부하는 흐름.
[^rds-ext]: [Extension versions for Amazon RDS for PostgreSQL — Amazon RDS for PostgreSQL Release Notes](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-extensions.html). 메이저·마이너 엔진 버전별 pg_tle 버전.
[^aurora-ext]: [Extensions supported for Amazon Aurora PostgreSQL — Release Notes for Aurora PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraPostgreSQLReleaseNotes/AuroraPostgreSQL.Extensions.html). 메이저·마이너 엔진 버전별 pg_tle 버전.
[^rds-tle]: [Working with Trusted Language Extensions for PostgreSQL — Amazon RDS User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL_trusted_language_extension.html). TLE가 오픈소스 개발 키트이고 파일 시스템에 접근할 수 없는 환경에서도 쓸 수 있다는 설명.
[^rds-req]: [Requirements for using Trusted Language Extensions for PostgreSQL — Amazon RDS User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL_trusted_language_extension-requirements.html). `rds_superuser` 권한과 사용자 지정 DB 파라미터 그룹 요구 사항.
[^aurora-req]: [Requirements for using Trusted Language Extensions for PostgreSQL — Amazon Aurora User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/PostgreSQL_trusted_language_extension-requirements.html). Aurora의 `rds_superuser` 권한과 사용자 지정 DB 파라미터 그룹 요구 사항.
[^rds-hooks]: [Hooks reference for Trusted Language Extensions for PostgreSQL — Amazon RDS User Guide](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL_trusted_language_extension-hooks-reference.html). 훅의 정의.
[^pg-hba]: [20.1. The pg_hba.conf File — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/auth-pg-hba-conf.html). 레코드 일치 규칙, 맞는 레코드가 없을 때의 거부, 파일을 읽는 시점과 `pg_hba_file_rules` 뷰. 위 내용은 13판도 같음.
[^pg-auth]: [src/backend/libpq/auth.c — PostgreSQL (REL_18_STABLE)](https://github.com/postgres/postgres/blob/REL_18_STABLE/src/backend/libpq/auth.c). `ClientAuthentication()`의 처리 순서, `reject` 레코드와 맞는 레코드가 없을 때의 종료, `ClientAuthentication_hook` 호출 위치와 그 뒤의 최종 판정. REL_13_STABLE도 순서가 같음.
[^pg-lock]: [13.3. Explicit Locking — PostgreSQL 18 Documentation](https://www.postgresql.org/docs/18/explicit-locking.html). `SELECT`가 잡는 ACCESS SHARE 잠금, ACCESS EXCLUSIVE 잠금의 충돌 범위와 이 잠금을 잡는 명령. 위 내용은 13판도 같음.
[^pg-vacuum]: [CREATE TABLE — PostgreSQL 13 Documentation](https://www.postgresql.org/docs/13/sql-createtable.html). 테이블 저장 파라미터 `vacuum_truncate`의 기본값과 잘라내기에 필요한 ACCESS EXCLUSIVE 잠금.
