---
date: 2026-12-18 12:00:00 +0900
title: "PgBouncer 1.26.2, 비밀번호 'md5'로 로그인되는 인증 우회 등 CVE 10건 수정"
category: news
subcategory: security
excerpt: "PostgreSQL 커넥션 풀러 PgBouncer가 12월 15일 1.26.2를 내고 CVE 10건을 고쳤습니다. auth_query가 비밀번호로 NULL을 돌려주는 롤에 문자열 md5로 로그인할 수 있던 버그는 1.6.0부터 1.26.1까지 영향을 줍니다. 인증 우회 세 건, 다른 사용자 권한으로 SQL이 실행될 수 있는 두 건, 메모리 오류·서비스 거부 다섯 건이 들어 있습니다. 무엇이 고쳐졌고 누가 영향을 받는지, 지금 확인할 것을 정리합니다."
last_modified_at: 2026-12-18 12:00:00 +0900
permalink: /news/:title/
image: /assets/img/og/pgbouncer-1-26-2-security.png
---

PgBouncer 프로젝트가 12월 15일 PgBouncer 1.26.2를 내고 CVE 10건을 고쳤습니다.[^changelog][^news] 한마디로 **로그인 단계의 인증 우회, 다른 사용자 권한으로 SQL이 실행되는 문제, 메모리 오류를 한꺼번에 막은 보안 릴리스**입니다. 가장 눈에 띄는 것은 CVE-2026-145678입니다. `auth_query`가 어떤 사용자의 비밀번호로 NULL을 돌려주면 PgBouncer 1.6.0부터 1.26.1까지는 문자열 `md5`를 그 사용자의 비밀번호로 저장하고 `md5`를 맞는 비밀번호로 받아들였습니다.[^changelog] PgBouncer 프로젝트는 모든 사용자에게 업그레이드를 권고했습니다.[^news]

> **한눈에 보기**
>
> - **무엇이 나왔나**: PgBouncer 1.26.2(릴리스 이름 "Ten for the price of one")가 12월 15일에 나왔습니다. 보안 수정 10건과 일반 버그 수정 2건이 들어 있습니다.[^changelog][^release]
> - **가장 큰 문제**: `auth_query`를 쓸 때 비밀번호가 만료된 롤(기본 `auth_query` 기준)이나 비밀번호가 없는 롤에 비밀번호 `md5`로 로그인할 수 있었습니다. 그런 롤의 이름만 알면 인증 없이 들어올 수 있었고 `plain`·`md5`·`scram-sha-256` 인증 모두 해당합니다.[^changelog]
> - **다른 인증 우회**: `auth_type = hba`이고 HBA 파일에 복제가 아닌 연결용 `ldap` 규칙이 있을 때 복제(replication) 연결에 엉뚱한 규칙을 적용하던 버그와, `auth_type = scram-sha-256`일 때 저장된 비밀번호가 빈 사용자의 빈 비밀번호 로그인을 받아 주던 버그도 고쳤습니다.[^changelog]
> - **다른 사용자 권한으로 SQL 실행**: 트랜잭션·문장(statement) 풀링 모드에서 로그인 하나만 있으면 다른 데이터베이스에서 다른 사용자로 SQL을 실행할 수 있던 버그가 있었습니다. 기본값인 세션 풀링 모드는 해당하지 않습니다.[^changelog]
> - **지금 할 일**: 1.26.2로 올립니다. PgBouncer 프로젝트는 모든 사용자에게 업그레이드를 권고했습니다.[^news]

이 글은 PgBouncer 공식 사이트의 changelog·뉴스·설정 문서와 GitHub 릴리스 페이지를 2026년 12월 18일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **PgBouncer**: PostgreSQL 앞에 두는 가벼운 커넥션 풀러(connection pooler)입니다. 클라이언트 연결을 받아 PostgreSQL 서버 연결을 나눠 쓰게 합니다.[^news][^usage]
- **`auth_user`·`auth_query`**: `auth_user`를 설정하면 `auth_file`에 없는 사용자는 `auth_user` 권한으로 데이터베이스에 `auth_query`를 실행해 비밀번호를 가져옵니다. 기본 `auth_query`는 `pg_authid`에서 비밀번호를 읽되 `rolvaliduntil`이 지난 롤은 NULL을 돌려줍니다.[^config]
- **`VALID UNTIL`**: PostgreSQL 롤의 비밀번호 만료 시각입니다.[^changelog] 기본 `auth_query`는 이 값이 지금보다 이전이면 비밀번호 대신 NULL을 돌려줍니다.[^config]
- **풀링 모드(`pool_mode`)**: 서버 연결을 언제 다른 클라이언트에게 넘길지 정합니다. `session`(기본값)은 클라이언트 연결이 끊길 때, `transaction`은 트랜잭션이 끝날 때, `statement`는 쿼리 하나가 끝날 때 넘깁니다.[^config]
- **HBA 파일**: PostgreSQL의 `pg_hba.conf`와 같은 형식으로 접속 조건마다 인증 방법을 정하는 파일입니다. `auth_type = hba`일 때 씁니다.[^config]

## 비밀번호가 NULL이면 'md5'가 비밀번호가 됐다

CVE-2026-145678은 `auth_query`가 사용자 비밀번호로 NULL을 돌려줄 때 생깁니다. PgBouncer 1.6.0부터 1.26.1까지는 이때 문자열 `md5`를 그 사용자의 비밀번호로 저장했고 이후 클라이언트가 `md5`를 비밀번호로 보내면 맞는 비밀번호로 받아들였습니다.[^changelog]

설정 문서는 비밀번호 칸의 NULL을 사용자는 있지만 쓸 수 있는 비밀번호가 없다는 뜻으로 정하고 이 경우 클라이언트가 어떤 비밀번호를 보내도 받아들이지 않는다고 적고 있습니다.[^config] 버그는 문서가 정한 이 뜻과 반대로 동작했습니다.

changelog가 든 경우는 두 가지입니다.[^changelog]

- 기본 `auth_query`를 쓸 때 비밀번호가 만료된 롤(`VALID UNTIL`이 과거인 롤)
- 어떤 `auth_query`를 쓰든 비밀번호가 없는 롤

이런 롤의 이름을 아는 공격자는 인증 없이 비밀번호 `md5`로 그 롤로 로그인할 수 있었습니다. `plain`, `md5`, `scram-sha-256` 인증 모두 해당합니다.[^changelog]

{% include diagram.html src="pgbouncer-md5-null-password.svg" caption="auth_query가 NULL을 돌려줄 때 md5 로그인이 통하던 흐름" %}

이 버그는 CVE-2025-2291 수정도 무력화합니다.[^changelog] CVE-2025-2291은 `auth_query`가 `VALID UNTIL`을 보지 않아, PgBouncer를 PostgreSQL 앞의 투명 프록시로 쓸 때 이미 만료된 비밀번호가 통할 수 있던 문제였고 2025년 4월 16일 1.24.1에서 기본 `auth_query`가 만료된 롤에 NULL을 돌려주도록 바뀌었습니다.[^changelog][^config] 만료된 롤을 막으려고 넣은 NULL이 이번 버그에서는 `md5`라는 비밀번호로 바뀐 셈입니다.

## 인증 우회는 두 건이 더 있다

- **CVE-2026-145679(1.25.0~1.26.1)**: `auth_type = hba`이고 HBA 파일에 복제가 아닌 연결용 `ldap` 규칙이 있으면, PgBouncer가 복제 연결에 엉뚱한 HBA 규칙을 확인했습니다. 인증받지 않은 클라이언트가 이를 이용해 `auth_file`에 항목이 없는 아무 사용자로 로그인할 수 있었습니다.[^changelog]
- **CVE-2026-145680(1.26.2 이전)**: `auth_type = scram-sha-256`일 때 저장된 비밀번호가 빈 사용자에게 빈 비밀번호로 SCRAM 로그인을 허용했습니다. `auth_file`에 비밀번호 없이 적힌 사용자, `auth_file`에서 지운 뒤 설정을 다시 읽은(reload) 사용자, 그리고 `auth_user`가 설정돼 있을 때 비밀번호 없는 항목(내장 `pgbouncer` 사용자 등)이 있고 `auth_query`가 행을 돌려주지 않는 사용자가 여기에 들어갑니다. 이제 이런 사용자는 틀린 비밀번호와 똑같이 SCRAM 인증에 실패합니다.[^changelog]

## 다른 사용자 권한으로 SQL이 실행될 수 있었다

CVE-2026-145683은 트랜잭션·문장 풀링 모드에서 생깁니다. PgBouncer 1.26.2 이전은 클라이언트가 서버 연결로 패킷(예: 큰 `CopyData` 메시지)을 아직 넘기는 중인데도 그 서버 연결을 풀에 돌려놓을 수 있었습니다. 그러면 패킷의 나머지는 같은 슬롯을 다음에 재사용한 서버 연결로 갔고 그 연결은 다른 사용자로 인증된 다른 풀의 연결일 수도 있었습니다. 유효한 로그인 하나만 가진 클라이언트가 이를 이용해 다른 데이터베이스에서 다른 사용자로 SQL을 실행할 수 있었습니다. 기본값인 세션 풀링 모드는 해당하지 않습니다.[^changelog]

CVE-2026-145682는 `auth_query`를 쓸 때 생깁니다. PgBouncer 1.26.2 이전은 `auth_query`를 실행한 `auth_user` 서버 연결에서 클라이언트를 떼어 내기 전에 그 클라이언트의 로그인을 이어 갔습니다. 로그인에 필요한 나머지 메시지를 이미 보내 둔 클라이언트는 그 연결을 쥔 채 로그인을 마칠 수 있었고 그 클라이언트의 쿼리는 대상 데이터베이스(또는 `auth_dbname`)에서 `auth_user` 권한으로 실행됐습니다. `plain`, `trust`, `cert`, `peer` 인증이 해당하고 `md5`, `scram-sha-256`, `pam` 인증은 해당하지 않습니다.[^changelog]

## 메모리 오류와 서비스 거부 다섯 건

| CVE | 영향 버전 | 조건과 결과 |
| --- | --- | --- |
| CVE-2026-145681 | 1.21.0~1.26.1 | prepared statement 지원(`max_prepared_statements`)이 켜진 상태에서 `Parse` 메시지 처리 중 메모리 부족 오류가 나면 prepared statement 데이터를 두 번 해제(double free)할 수 있습니다. 이때 상태가 어긋난 서버 연결이 닫히지 않고 풀로 돌아갈 수도 있습니다.[^changelog] |
| CVE-2026-145684 | 1.26.2 이전 | `KILL`이나 설정에서 지운 뒤 reload로 데이터베이스를 없앨 때, 해제된 풀을 가리키는 대기 클라이언트가 남아 해제 후 사용(use-after-free)과 크래시가 생길 수 있습니다.[^changelog] |
| CVE-2026-145685 | 1.26.2 이전 | 1.25.2의 CVE-2026-6665 수정이 불완전했습니다. 악성 백엔드가 긴 nonce가 든 SCRAM server-first-message를 보내면 최대 45바이트의 스택 버퍼 오버플로가 생길 수 있었습니다. 이제 이런 nonce는 오류로 거부합니다.[^changelog] |
| CVE-2026-145686 | 1.26.2 이전 | 저장된 비밀번호가 SCRAM 시크릿인 사용자에 평문 비밀번호 인증(`auth_type = plain`이나 HBA 파일의 `password` 규칙)을 쓸 때, 인증받지 않은 클라이언트가 너무 긴 평문 비밀번호를 보내 PgBouncer가 모든 클라이언트에 응답하지 못하게 하거나 크래시를 낼 수 있습니다. 크래시는 `max_packet_size`를 기본값보다 올렸을 때만 날 수 있습니다.[^changelog] |
| CVE-2026-145687 | 1.23.0~1.26.1 | `log_connections`가 켜져 있으면(기본값) 인증받지 않은 클라이언트가 사용자 이름이 너무 긴 큰 StartupMessage를 보내 PgBouncer가 해제된 메모리를 읽게 할 수 있고, 이때 크래시가 날 수도 있습니다.[^changelog] |

CVE-2026-145686 수정으로 지원하는 최대 길이를 넘는 비밀번호는 비밀번호 확인 전에 거부됩니다. 이 변경은 이전에 그런 비밀번호를 잘라서 처리하던 LDAP·PAM 인증에도 적용됩니다.[^changelog]

보안 수정 밖에서는 클라이언트가 아직 로그인하는 중에 그 데이터베이스를 `KILL`하거나 설정에서 지우고 reload하면 크래시가 나던 버그(#1640)를 고쳤고 OpenSSL 4.0에서 빌드가 되도록 고쳤습니다.[^changelog]

## 확인할 것

| 확인할 곳 | 확인할 것 |
| --- | --- |
| PgBouncer 버전 | 관리 콘솔의 `SHOW VERSION`으로 버전을 보고 1.26.2로 올립니다.[^usage][^news] |
| `auth_user`·`auth_query` 설정 | 쓰고 있다면 비밀번호가 만료됐거나 없는 로그인 가능 롤이 있는지 봅니다. 1.6.0~1.26.1에서는 이런 롤에 비밀번호 `md5`로 로그인할 수 있었습니다(만료 롤은 1.24.1에서 바뀐 기본 `auth_query` 쿼리를 쓸 때 기준, CVE-2026-145678). `auth_type`이나 HBA 파일 규칙의 인증 방법이 `plain`(HBA 파일에서는 `password` 규칙)·`trust`·`cert`·`peer`라면 CVE-2026-145682도 해당합니다.[^changelog] |
| `pool_mode`(전역·데이터베이스별·사용자별) | 어느 한 곳이라도 `transaction`·`statement`라면 CVE-2026-145683이 해당합니다.[^changelog][^config] |
| `auth_type`·HBA 파일 | `hba`에 복제가 아닌 연결용 `ldap` 규칙이 있으면(1.25.0~1.26.1) CVE-2026-145679, `scram-sha-256`에 저장된 비밀번호가 빈 사용자가 있으면 CVE-2026-145680, 저장된 비밀번호가 SCRAM 시크릿인 사용자에 평문 비밀번호 인증을 쓰면 CVE-2026-145686이 해당합니다.[^changelog] |
| `max_prepared_statements`·`max_packet_size`·`log_connections` | 각각 CVE-2026-145681, CVE-2026-145686의 크래시 조건, CVE-2026-145687과 관계가 있습니다.[^changelog] |

## 생각: 커넥션 풀러도 인증 경계다

여기서부터는 개인적인 생각입니다.

PgBouncer는 2026년에만 1.25.2(5월 8일, CVE 4건), 1.26.0(9월 23일, 3건), 1.26.1(10월 14일, 3건), 1.26.2(12월 15일, 10건)로 보안 수정을 네 번 냈습니다.[^changelog] 이번 10건 가운데 4건은 changelog가 인증받지 않은 클라이언트나 공격자가 일으킬 수 있다고 적었습니다(CVE-2026-145678·145679·145686·145687).[^changelog] 애플리케이션과 PostgreSQL 사이에 둔 커넥션 풀러는 성능 부품처럼 보이지만 실제로는 로그인을 먼저 받는 인증 경계라는 점을 다시 보여 준다고 봅니다.

CVE-2026-145678은 운영 방식과 맞물립니다. 쓰지 않는 계정을 비밀번호 만료(`VALID UNTIL`)로 막아 두었다면, 기본 `auth_query`를 쓰는 1.24.1~1.26.1에서는 바로 그런 롤이 비밀번호 `md5`로 열려 있었습니다.[^changelog] 업그레이드와 함께, 막아 둔 계정은 만료가 아니라 `NOLOGIN`으로 로그인 자체를 막아 두는 편이 낫다고 봅니다. 기본 `auth_query`는 `rolcanlogin`인 롤만 찾습니다.[^config]

## 참고 자료

[^changelog]: [PgBouncer changelog — PgBouncer](https://www.pgbouncer.org/changelog.html). 2026-12-18 조회. 1.26.2(2026-12-15) 보안 수정 10건·일반 수정 2건, 1.24.1의 CVE-2025-2291, 1.25.2·1.26.0·1.26.1의 CVE 목록.
[^news]: [PgBouncer 1.26.2 — PgBouncer News](https://www.pgbouncer.org/). 2026-12-15 게시, 2026-12-18 조회. 보안 릴리스 공지와 업그레이드 권고.
[^release]: [pgbouncer_1_26_2 — GitHub Releases](https://github.com/pgbouncer/pgbouncer/releases/tag/pgbouncer_1_26_2). 2026-12-15 12:31 UTC 게시, 2026-12-18 조회.
[^config]: [PgBouncer configuration — PgBouncer Documentation](https://www.pgbouncer.org/config.html). 2026-12-18 조회. `auth_user`·`auth_query`(기본 쿼리와 NULL의 뜻)·`pool_mode`·`auth_type`·`log_connections`·`max_packet_size`.
[^usage]: [PgBouncer usage — PgBouncer Documentation](https://www.pgbouncer.org/usage.html). 2026-12-18 조회. 관리 콘솔의 `SHOW VERSION`.
