---
date: 2026-12-09 23:30:00 +0900
title: "DuckDB 2.0.1, 직접 운영하는 확장(플러그인) 저장소를 도메인 이름 하나로 등록하는 CREATE EXTENSION REPOSITORY"
category: news
subcategory: new release
excerpt: "DuckDB 팀이 12월 8일 블로그에서 서드파티 확장 저장소를 소개했습니다. DuckDB 확장(플러그인)을 내려받는 저장소를 회사나 개인이 직접 운영하고, 사용자는 `CREATE EXTENSION REPOSITORY extensions.example.org`처럼 도메인 이름 하나로 등록해 설치합니다. 등록이 어떻게 이뤄지는지, DuckDB가 무엇을 확인하고 무엇을 확인하지 않는지, 운영하는 쪽이 준비할 것과 관리자가 이 기능을 제한하는 설정을 정리합니다."
last_modified_at: 2026-12-09
permalink: /news/:title/
image: /assets/img/og/duckdb-extension-repositories.png
---

DuckDB 팀이 12월 8일 블로그에서 서드파티 확장 저장소를 소개했습니다.[^blog] 한마디로 **DuckDB 확장(플러그인)을 내려받는 저장소를 DuckDB 팀이 아닌 회사나 개인이 직접 운영할 수 있게 된 것**입니다. 사용자는 `CREATE EXTENSION REPOSITORY extensions.example.org`처럼 그 도메인 이름 하나로 저장소를 등록하고 그 저장소에서 확장을 설치합니다.[^blog][^repos] 사용자 지정 확장 저장소는 DuckDB 2.0.0에서 들어왔고 도메인 이름으로 등록하는 방식은 2.0.1에서 생겼습니다.[^release-201]

> **한눈에 보기**
>
> - **무엇이 바뀌었나**: 그전까지 서드파티가 확장을 배포하려면 DuckDB 코어 저장소나 커뮤니티 확장 저장소에 넣어야 했습니다. 이제는 저장소를 직접 운영하고 버전·릴리스·배포를 직접 정합니다.[^blog]
> - **쓰는 쪽**: 저장소를 한 번 등록한 뒤 `INSTALL my_ext FROM extensions.example.org`로 설치합니다. 등록은 기기마다 따로 하고 등록 정보는 기본으로 각 기기의 `~/.duckdb/extension_repositories`에 저장됩니다.[^repos]
> - **운영하는 쪽**: DuckDB 버전과 플랫폼별로 빌드한 확장 파일, 서명용 2048비트 RSA 키 한 쌍, `.well-known/duckdb-extension-repo.json` 메타데이터 파일이 필요합니다.[^blog] 확장 파일을 다른 곳에서 내보내면 메타데이터 파일은 호스트 쪽과 저장소 쪽에 하나씩 둡니다.[^publish] 저장소 틀(`extension-repository-template`)에 GitHub Pages 배포 설정이 들어 있습니다.[^blog]
> - **안전장치**: 등록할 때 저장소의 공개 키를 받아 고정하고, 확장을 설치할 때와 불러올 때마다 서명을 그 키로 검사합니다. 확장 코드가 안전한지는 확인하지 않습니다.[^repos]
> - **관리자**: 기본 설정에서는 데이터베이스의 어느 사용자든 도메인 이름으로 저장소를 추가할 수 있습니다. 막으려면 시작할 때 `allow_extension_repositories`를 `forbidden`으로 두거나(이미 등록한 저장소도 쓰지 못함) `lock_configuration`으로 설정을 잠급니다(이미 등록한 저장소는 그대로 씀).[^repos][^secure]
> - DuckDB 공식 저장소도 같은 방식으로 공개돼 있어 `CREATE EXTENSION REPOSITORY duckdb.org`로 등록해 볼 수 있습니다.[^blog][^repos]

리눅스에서 apt에 서드파티 패키지 저장소와 그 서명 키를 등록하는 것과 비슷한 구조입니다. 다만 도메인 이름으로 등록하면 사용자가 키를 직접 넣지 않고 DuckDB가 그 호스트에서 키를 받아 고정합니다.[^repos] 서명은 설치할 때뿐 아니라 불러올 때마다 다시 검사합니다.[^blog] DuckDB 문서는 이 기능을 아직 작업 중(work-in-progress)이라고 밝히고 문법이 바뀔 수 있다고 적었습니다.[^repos]

이 글은 12월 8일 DuckDB 블로그 글, DuckDB 2.0.1 릴리스 공지, DuckDB 2.0 문서의 확장 개요·확장 저장소·저장소 배포·확장 보안 페이지, DuckDB 메타데이터 파일 두 개를 2026년 12월 9일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **확장(extension)**: DuckDB에 함수나 파일 형식 같은 기능을 더하는 플러그인입니다. `INSTALL`은 확장 파일을 내려받아 검사한 뒤 로컬 폴더에 두는 단계이고 한 번이면 됩니다. `LOAD`는 그 파일을 실행 중인 DuckDB에 불러오는 단계이고 DuckDB를 다시 시작할 때마다 필요합니다.[^ext]
- **확장 저장소(extension repository)**: 확장 파일을 DuckDB 버전과 플랫폼별 폴더에 모아 두고 내려받게 하는 곳입니다.[^blog]
- **서명과 공개 키**: 배포하는 쪽이 개인 키로 확장 파일에 서명하고 DuckDB는 짝이 되는 공개 키로 그 서명을 검사합니다. 서명이 맞으면 그 개인 키를 가진 쪽이 서명했고 서명한 뒤로 파일이 바뀌지 않았다는 뜻입니다.[^repos]
- **키 고정(pin)**: 저장소를 등록할 때 받은 공개 키를 로컬에 저장해 두고 그 뒤로는 키를 다시 받지 않는 방식입니다.[^repos]
- **지문(fingerprint)**: 공개 키를 SHA-256으로 해시한 값입니다. 사용자는 등록할 때 나온 이 값을 배포자가 따로 공개한 값과 비교합니다.[^publish]

## 쓰는 쪽: 도메인 이름 하나로 등록하고 설치한다

저장소는 한 번만 등록하면 됩니다. 그다음부터는 저장소 이름을 붙여 확장을 설치하고 불러옵니다.[^repos] 문서에서는 이 방식을 호스트(host)로 등록한다고 부릅니다.[^repos]

```sql
CREATE EXTENSION REPOSITORY extensions.example.org;
INSTALL AND LOAD my_ext FROM extensions.example.org;
```

`CREATE EXTENSION REPOSITORY`를 실행하면 DuckDB는 다음 순서로 움직입니다.[^repos][^publish]

1. **호스트 쪽 파일을 읽습니다.** `https://extensions.example.org/.well-known/duckdb-extension-repo.json`을 인증서를 검증한 HTTPS로 읽습니다. 이 파일의 `repository_url`이 실제 저장소 주소를 알려 줍니다.
2. **저장소 쪽 파일을 읽습니다.** `repository_url` 아래에 있는 같은 이름의 파일을 읽고 거기 적힌 공개 키(`signature_keys`)를 로컬에 고정합니다.
3. **결과를 돌려줍니다.** 저장소 이름, 접두어(prefix, 저장소 주소), 고정한 키마다 SHA-256 지문을 보여 줍니다. 이 뒤로 키를 다시 받지 않습니다.

{% include diagram.html src="duckdb-extension-repo-flow.svg" caption="호스트 파일은 저장소 위치만 알려 주고, 키는 저장소 쪽 파일에서 고정한다" %}

**파일을 두 번 읽는 이유.** 첫 파일은 저장소 위치를 알려 주는 안내판 역할을 합니다. 그래서 이름은 회사 도메인으로 두고 확장 파일은 CDN, S3 버킷, GitHub Pages 같은 다른 곳에서 내보낼 수 있습니다.[^release-201] 저장소가 그 호스트에 바로 있으면 두 번 모두 같은 파일을 읽습니다.[^publish]

**`.well-known/` 경로.** 호스트 전체에 해당하는 정보를 두도록 RFC 8615가 정한 경로입니다.[^publish] DuckDB는 중앙 등록소를 따로 두지 않고, 이 경로에 파일을 올릴 수 있다는 것을 그 호스트를 운영한다는 증거로 봅니다.[^release-201]

**DuckDB 공식 저장소의 예.** `https://duckdb.org/.well-known/duckdb-extension-repo.json`에는 키가 없습니다. DuckDB는 이 파일에서 `version`과 `repository_url`(`https://extensions.duckdb.org`)만 읽고 키는 `https://extensions.duckdb.org`의 같은 이름 파일에서 읽습니다.[^publish][^wk] `CREATE EXTENSION REPOSITORY duckdb.org`를 실행하면 키 지문 목록이 나옵니다. 첫 지문이 지금 DuckDB 확장에 서명하는 키이고 나머지는 예비로 둔 키입니다. 내장 코어 저장소가 주는 것 이상을 더하지는 않고 등록 과정을 처음부터 끝까지 보여 주는 예입니다.[^repos]

**등록할 수 있는 이름.** 공개 인터넷의 호스트 이름만 됩니다. 점으로 나뉜 이름이 둘 이상이고 마지막 이름이 글자로만 돼 있어야 하므로 한 단어로 된 이름, IP 주소, `localhost`는 거절됩니다. 호스트의 파일은 httpfs 확장으로 읽고 httpfs는 쓸 수 있으면 자동으로 불러옵니다. 그 호스트의 인증서 검증을 끄는 시크릿이나 설정이 있으면 등록이 실패합니다.[^repos]

**접근 권한이 필요한 저장소.** 지금은 호스트로 등록하는 저장소를 공개 HTTPS 주소로 내보내야 합니다. DuckDB가 인증 헤더를 보내지 않아서 접근 권한이 필요한 주소에서는 확장을 받지 못합니다. DuckDB 팀은 사내 기기에서 접근할 수 있고 인증서가 유효한 HTTPS로 내보내는 사내망 저장소는 쓸 수 있다고 설명했습니다.[^blog] 자격 증명을 보내는 비공개 저장소는 이후 릴리스에서 지원할 계획이라고도 밝혔습니다.[^blog]

## 주소를 직접 적는 접두어 방식도 있다

도메인 이름 대신 저장소 주소를 직접 적을 수도 있습니다. 접두어에는 로컬 경로, https, s3처럼 DuckDB가 읽을 수 있는 곳을 씁니다. 이 방식에서는 어떤 키를 믿을지 호스트가 아니라 사용자가 정하므로 먼저 허용 설정을 바꿔야 합니다.[^repos]

```sql
SET allow_extension_repositories = 'allowed';
CREATE EXTENSION REPOSITORY my_repo
    WITH PREFIX 'https://extensions.example.org';
```

접두어 방식은 접두어 아래의 메타데이터 파일에서 `signature_keys`만 읽습니다. 네트워크에서 받은 키도 믿지 않으려면 `USING PUBLIC KEY`로 키를 직접 넣고, 키 교체에 대비해 `USING PUBLIC KEYS`로 여러 개를 넣을 수도 있습니다. 호스트 방식에서는 키를 직접 넣을 수 없습니다.[^repos][^publish] 로컬 경로, IP 주소, 점이 없는 사내 호스트의 저장소는 접두어로만 등록할 수 있습니다.[^publish]

## 설치한 뒤에는 저장소 이름을 붙여 불러온다

등록한 저장소의 확장은 저장소마다 따로 만든 하위 폴더에 설치됩니다. 그래서 DuckDB 공식 확장과 쓰는 법이 몇 가지 다릅니다.[^repos]

- **불러올 때 저장소 이름이 필요합니다.** `LOAD my_ext;`처럼 저장소 이름 없이 부르면 찾지 못하고 자동으로 불러오지도 않습니다. 다음 세션부터는 `LOAD my_ext FROM extensions.example.org;`로 불러옵니다.
- **`UPDATE EXTENSIONS`가 건너뜁니다.** 새 버전은 `FORCE INSTALL my_ext FROM extensions.example.org;`로 받습니다.
- **어디서 받았는지 볼 수 있습니다.** `duckdb_extensions()`는 설치한 확장의 `installed_from`에 저장소 이름을, `signature_key_fingerprint`에 서명한 키의 지문을 보여 줍니다.

고정한 키는 저장소를 **이름으로** 부를 때만 쓰입니다. `INSTALL my_ext FROM 'https://extensions.example.org'`처럼 주소로 설치하거나 `custom_extension_repository` 설정, 파일 경로로 설치·로드하면 DuckDB의 내장 코어 키로 검사합니다. 그래서 배포하는 쪽의 키로 서명한 확장은 `allow_unsigned_extensions`를 켜지 않는 한 거부됩니다.[^repos]

등록한 저장소는 `~/.duckdb/extension_repositories`에 저장돼 재시작해도 남습니다. 대신 기기나 컨테이너 이미지마다 한 번씩 등록해야 합니다. 저장 위치는 시작할 때 `extension_repository_directory`로 바꿀 수 있고 `home_directory` 설정은 이 위치를 바꾸지 않습니다.[^repos] 등록한 목록은 `duckdb_extension_repositories()`로 보고 `DROP EXTENSION REPOSITORY`로 지웁니다. 이 함수의 `host` 열은 호스트로 등록한 저장소에만 값이 있고 접두어로 등록한 저장소는 `NULL`입니다.[^repos]

## DuckDB가 확인하는 것은 서명 하나뿐이다

DuckDB가 보장하는 것은 한 가지입니다. 사용자 지정 저장소에서 설치하거나 불러온 확장의 서명이 그 저장소에 고정한 키 가운데 하나로 검증된다는 것입니다. 즉 배포하는 쪽의 서명 키를 가진 사람이 서명했고 서명한 뒤로 파일이 바뀌지 않았습니다.[^repos]

두 경우를 견줘 보면 이 보장이 어디까지인지 보입니다.

- **누군가 배포자가 서명하지 않은 파일로 바꿔치기한 경우**: 서명이 고정한 키로 검증되지 않으므로 DuckDB가 거부합니다. 내려받는 중에 바뀐 파일, 악의적인 미러, 침해된 CDN 모두 배포자가 서명하지 않은 확장을 DuckDB가 불러오게 하지 못합니다. 다만 배포자가 예전에 정상적으로 서명한 빌드로 바꿔치기하는 것은 막지 못합니다.[^repos]
- **배포자가 서명한 확장 자체에 해로운 코드가 든 경우**: 서명은 맞으므로 검사를 통과합니다. DuckDB는 확장의 코드를 검토하지 않기 때문입니다.[^repos]

그 밖에 DuckDB가 확인하지 않는 것은 다음과 같습니다.[^repos]

- 확장의 코드를 검토하지 않고, 불러온 뒤 무엇을 하는지 모릅니다. 불러온 확장은 DuckDB 프로세스와 같은 권한으로 돕니다.
- 배포하는 쪽을 보증하지 않고, 저장소가 계속 같은 확장을 내보내는지도 확인하지 않습니다. DuckDB 문서는 저장소를 등록하는 것을 그 배포자의 소프트웨어를 다른 방법으로 설치할 때만큼 믿기로 하는 결정이라고 설명합니다.
- 키를 폐기하거나 만료하는 장치가 없습니다. 유출된 키도 사용자마다 직접 지울 때까지 DuckDB가 계속 믿는 키로 남습니다.
- 서명에 시각이 없습니다. 저장소에 쓸 수 있는 사람은 예전에 정상적으로 서명한 빌드를 다시 내보낼 수 있고 키 고정으로는 이런 되돌리기(rollback)를 막지 못합니다.
- DuckDB가 도는 기기를 장악한 사람은 막지 못합니다. 고정한 키는 홈 디렉터리 아래 파일에 있고, `extension_repository_directory`가 그 파일을 고르며, `allow_unsigned_extensions`는 검사를 끕니다. 그래서 사용자 파일에 쓰거나 이 설정을 바꿀 수 있는 사람은 검사를 우회할 수 있습니다. 이 보장은 호스트, DuckDB를 실행하는 사용자, 실행하는 SQL을 믿는다는 전제 위에 있습니다.

호스트 방식은 DNS와 HTTPS에 기댑니다. 호스트 이름을 적는 것은 **등록하는 순간** 그 호스트의 루트에 파일을 올리는 사람을 믿는다는 뜻입니다. 그래서 DuckDB 문서는 등록할 때 돌려받은 지문을 배포자가 다른 경로로 공개한 값과 비교하라고 권합니다.[^repos] 배포하는 쪽은 두 메타데이터 파일의 쓰기 권한을 개인 키만큼 지켜야 합니다. 그 파일에 쓸 수 있는 사람이 사용자가 고정할 키를 고르기 때문입니다. 확장 파일의 쓰기 권한도 지켜야 합니다. 서명에 시각이 없어 예전 빌드를 다시 내보내는 것을 막지 못하기 때문입니다.[^publish]

## 관리자는 allow_extension_repositories로 범위를 정한다

기본 설정에서는 데이터베이스의 어느 사용자든 호스트 이름으로 저장소를 추가할 수 있고 등록된 모든 저장소의 확장을 설치하고 불러올 수 있습니다.[^repos][^secure] 이 범위는 `allow_extension_repositories`로 정하고 값은 넷입니다.[^repos]

| 값 | 새로 추가할 수 있는 저장소 | 확장을 설치·로드할 수 있는 저장소 |
| --- | --- | --- |
| `hosts`(기본) | 호스트로 등록한 저장소 | 이미 등록한 모든 저장소 |
| `allowed` | 호스트와 접두어 모두 | 이미 등록한 모든 저장소 |
| `hosts_only` | 호스트로 등록한 저장소 | 호스트로 등록한 저장소만 |
| `forbidden` | 없음 | 사용자 지정 저장소 없음 |

이 값은 데이터베이스가 실행되는 동안 한 방향으로만 바꿀 수 있습니다. `hosts` → `allowed` → `hosts_only` → `forbidden` 순서로 조이기만 할 수 있고 거꾸로 풀지는 못하므로, 먼저 값을 정한 쪽이 이깁니다. 그 뒤의 문장은 그 값을 더 조일 수는 있어도 풀 수는 없습니다. 그래서 애플리케이션이나 운영자가 `hosts_only`나 `forbidden`을 먼저 정해 두면, 그 뒤의 문장은 사용자든 스크립트든 확장이든 사용자 지정 저장소를 되살리지 못합니다. 이 값과 `lock_configuration`은 저장되지 않으므로 세션마다, 보통 시작할 때 다시 설정합니다.[^repos] `hosts_only`도 호스트로 저장소를 추가하는 것은 허용합니다. 이 값이 막는 것은 접두어로 등록한 저장소입니다.[^repos][^secure]

- DuckDB 팀이 서명한 확장만 쓰게 하려면 `SET allow_extension_repositories = 'forbidden';`을 씁니다.[^secure][^release-201]
- 이미 등록한 저장소는 그대로 쓰되 추가와 삭제를 막으려면 `SET lock_configuration = true;`로 설정 전체를 잠급니다.[^repos][^secure]

`hosts`와 `hosts_only`는 2.0.1에서 생긴 값입니다. 2.0.0에서는 저장소를 접두어로만 추가할 수 있었고 설정값은 `undecided`(기본), `allowed`, `forbidden`이었습니다. 2.0.1은 `undecided`를 더 받지 않습니다.[^repos][^release-201] 2.0.0의 기본값 `undecided`는 저장소 추가를 막았지만[^secure] 2.0.1의 기본값 `hosts`는 허용 설정 없이도 호스트로 저장소를 추가하게 합니다.[^release-201] 그래서 2.0.0에서 2.0.1로 올리기만 해도 기본으로 허용되는 범위가 넓어집니다.

## 운영하는 쪽이 준비할 것

저장소는 확장 파일을 담은 폴더, 서명 키 한 쌍, 메타데이터 파일로 이뤄집니다.[^blog] 메타데이터 파일은 다음처럼 생겼습니다.[^blog]

```json
{
    "version": 1,
    "repository_url": "https://extensions.example.org",
    "signature_keys": ["-----BEGIN PUBLIC KEY-----\n...\n-----END PUBLIC KEY-----\n"]
}
```

배포 문서는 이 파일 형식도 아직 바뀔 수 있다고 적었습니다.[^publish] 항목별로 준비할 것은 다음과 같습니다.[^publish]

- **메타데이터 파일**: `.well-known/duckdb-extension-repo.json`에 둡니다. 64KiB 이하의 JSON이고 `version`(지금은 1), `repository_url`(https, 끝에 `/` 없음), `signature_keys`(지금 쓰는 공개 키 전부)를 적습니다.
- **키**: 2048비트 RSA 키 쌍을 씁니다. 개인 키는 저장소와 버전 관리 밖에 둡니다. 지문은 DER로 인코딩한 공개 키의 SHA-256 해시이고 웹 페이지나 README처럼 다른 경로로 공개합니다.
- **서명**: 서명은 확장 파일 마지막 256바이트에 들어갑니다. 그 앞의 바이트를 1MiB 조각으로 나눠 조각마다 SHA-256을 구하고 그 해시값들을 이어 붙여 다시 SHA-256으로 해시한 값에 서명합니다. 마지막 256바이트만 바뀌므로 다시 빌드하지 않고 서명만 새로 할 수 있습니다.
- **폴더 구조**: DuckDB 저장소와 같이 DuckDB 버전과 플랫폼별로 둡니다. 특정 확장 버전을 설치하게 하려면 `extension_name/extension_version/vduckdb_version/platform_name/` 경로에도 둡니다.

블로그가 든 폴더 구조 예입니다.[^blog]

```text
repository/
├── .well-known/
│   └── duckdb-extension-repo.json
└── v2.0.0/
    ├── linux_amd64/
    │   ├── my_ext.duckdb_extension.gz
    │   └── other_ext.duckdb_extension.gz
    └── osx_arm64/
        └── my_ext.duckdb_extension.gz
```

확장에는 버전 정보가 들어 있어서 설치하려는 DuckDB와 버전이 다르면 설치를 거부합니다. DuckDB 팀은 이것을 가장 흔한 문제로 꼽고 지원할 DuckDB 버전마다 빌드하라고 권합니다.[^blog] 저장소 틀은 `extension-repository-template`에 있습니다. 키를 만들어 GitHub Actions 시크릿으로 넣는 스크립트, DuckDB 공식 저장소의 확장을 가져와 자기 키로 다시 서명하는 워크플로, GitHub Pages 배포 설정이 들어 있습니다.[^blog]

키를 바꿀 때는 순서를 지켜야 합니다.[^publish]

1. 새 공개 키를 기존 키와 함께 `signature_keys`에 넣고 알립니다. 사용자는 `CREATE OR REPLACE EXTENSION REPOSITORY`로 두 키를 고정합니다.
2. 확장을 새 키로 다시 서명합니다.
3. 사용자가 다시 설치할 시간을 둔 뒤 옛 키를 뺍니다.

처음부터 예비 키를 함께 공개해 두면 1단계가 필요 없습니다.[^publish] 사용자 쪽에서는 배포자가 새 키로 다시 서명한 뒤 `FORCE INSTALL`로 확장을 다시 받고 그다음에 옛 키를 지웁니다. 키를 먼저 지우면 그 키로 서명한 확장이 다음 `LOAD`에서 실패합니다.[^repos]

## 지금 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| 서드파티 저장소를 쓰려는 사용자 | DuckDB 2.0.1 이상, 등록할 때 나오는 지문과 배포자가 따로 공개한 지문이 같은지 |
| 신뢰하지 않는 SQL을 실행하는 서비스 운영자 | 시작할 때 `allow_extension_repositories`를 `forbidden`으로 두거나 `lock_configuration`으로 잠금(`hosts_only`는 호스트 등록을 막지 않음) |
| 컨테이너·여러 기기에서 쓰는 사용자 | 저장소 정의는 기기마다 `~/.duckdb/extension_repositories`에 따로 저장됨 |
| 확장을 업데이트하는 사용자 | `UPDATE EXTENSIONS`는 사용자 지정 저장소 확장을 건너뜀, `FORCE INSTALL ... FROM` 사용 |
| 저장소를 운영하려는 배포자 | 두 메타데이터 파일과 확장 파일의 쓰기 권한, 예비 키 공개, DuckDB 버전별 빌드 |
| 2.0.0에서 올리는 사용자 | 설정값 `undecided`는 2.0.1에서 받지 않음, 기본값이 `hosts`로 바뀌어 호스트 등록이 기본 허용 |

## 생각: 편한 기본값과 남은 신뢰 문제

여기서부터는 개인적인 생각입니다.

도메인 이름 하나로 저장소를 등록하는 방식은 깔끔합니다. 중앙 등록소를 두지 않고, `.well-known` 파일을 올릴 수 있다는 사실을 호스트를 운영한다는 증거로 삼고,[^release-201] 키를 등록할 때 한 번 고정한 뒤 설치와 로드마다 서명을 다시 검사합니다.[^repos] 사내에서 만든 매크로나 연동 확장을 회사 도메인 이름으로 나눠 줄 수 있다는 점은 DuckDB를 여러 팀이 쓰는 곳에서 꽤 쓸모 있어 보입니다.

다만 기본값이 `hosts`라서 데이터베이스의 어느 사용자든 호스트 이름만으로 저장소를 추가할 수 있다는 점은 말해 둘 만합니다.[^repos] 불러온 확장은 DuckDB 프로세스와 같은 권한으로 돌고 DuckDB는 서명 말고는 아무것도 확인하지 않습니다.[^repos] 사용자가 보낸 SQL을 DuckDB로 실행하는 서비스라면 DuckDB 문서가 커뮤니티 확장을 끄라고 권하는 것과 같은 이유로,[^secure] 시작할 때 `allow_extension_repositories`를 `forbidden`으로 두거나 `lock_configuration`으로 잠가 두는 편이 맞다고 봅니다. `hosts_only`는 호스트로 추가하는 것을 막지 않으므로 이 용도에는 맞지 않습니다.[^repos] 이 값은 저장되지 않으니 애플리케이션 시작 코드에 넣어 두는 것이 안전합니다.[^repos]

키 폐기와 만료가 없고 서명에 시각이 없다는 점도 운영에서 부담이 될 수 있습니다.[^repos] 키가 유출되면 사용자 쪽에서 하나하나 지워야 하니, 배포하는 쪽이라면 처음부터 예비 키를 함께 공개하고[^publish] 지문을 공개할 다른 경로를 정해 두는 것부터 하겠습니다.

## 참고 자료

[^blog]: [Third-Party Extension Repositories for DuckDB — DuckDB Blog](https://duckdb.org/2026/12/08/create-extension-repository.html). 2026-12-08 게시. 기능 소개, 쓰기 좋은 경우, 등록·설치 예, 메타데이터 파일 예, 신뢰 모델, 서명 절차, 폴더 구조, 저장소 템플릿, 인증 헤더 미지원과 사내망 사용, 문제 해결.
[^release-201]: [Announcing DuckDB 2.0.1 LTS — DuckDB Blog](https://duckdb.org/2026/11/20/announcing-duckdb-201.html). 2026-11-20 게시. 호스트로 저장소 등록(#28719), 호스트 파일을 거치는 리다이렉트, 중앙 등록소 없음, `allow_extension_repositories`의 새 값과 `undecided` 폐지.
[^ext]: [Extensions — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/extensions/overview). 확장의 설치(INSTALL)와 로드(LOAD) 단계, 자동 로드.
[^repos]: [Extension Repositories — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/extensions/extension_repositories.html). 호스트·접두어 등록, 키 고정과 지문, 저장 위치, `allow_extension_repositories` 네 값과 한 방향으로만 바뀌는 규칙, 사용자 지정 저장소 확장의 설치·로드 동작, 키 교체, DuckDB가 확인하는 것과 보안 고려 사항.
[^publish]: [Publishing an Extension Repository — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/extensions/publishing_extension_repositories.html). 메타데이터 파일 형식과 64KiB 제한, 두 단계 읽기, 호스트 이름 조건, 폴더 구조, RSA 키와 지문, 서명 방식, 키 교체 순서, 보안 고려 사항.
[^secure]: [Securing Extensions — DuckDB 2.0 Documentation](https://duckdb.org/docs/2.0/operations_manual/securing_duckdb/securing_extensions.html). 서명 범주 네 가지, 사용자 지정 저장소의 기본 동작과 제한 설정, 신뢰하지 않는 SQL을 실행하는 서비스에서 커뮤니티 확장 끄기.
[^wk]: [duckdb.org](https://duckdb.org/.well-known/duckdb-extension-repo.json)·[extensions.duckdb.org](https://extensions.duckdb.org/.well-known/duckdb-extension-repo.json)의 `duckdb-extension-repo.json`. 2026-12-09 조회. 앞 파일에는 키가 없고(`version`·`repository_url`), 뒤 파일에는 `signature_keys`가 있음.
