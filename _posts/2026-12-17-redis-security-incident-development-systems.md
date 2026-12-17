---
date: 2026-12-17 20:30:00 +0900
title: "Redis, 개발 시스템 침해 확인…고객 데이터베이스 26개의 백업 데이터 8.4MB 유출"
category: news
subcategory: security
excerpt: "Redis가 12월 16일, 공격자가 탈취된 GitHub 토큰으로 Redis 저장소에 악성 워크플로를 넣었다고 밝혔습니다. 공격자는 서드파티 서비스로 구매한 엔트리 레벨 데이터베이스 26개의 백업 데이터 8.4MB도 가져갔습니다. 패키지와 컨테이너 이미지 변조는 Redis가 검토한 기록에서 지금까지 확인되지 않았고, packages.redis.io의 서명 키는 APT용과 RPM용으로 새로 바뀌었습니다. 무슨 일이 있었는지, 무엇이 확인됐고 무엇이 아직 검증 중인지, 지금 해야 할 일을 정리합니다."
last_modified_at: 2026-12-17 20:30:00 +0900
permalink: /news/:title/
image: /assets/img/og/redis-security-incident-development-systems.png
---

Redis가 12월 16일(UTC, 한국 시간 17일 새벽) 블로그에 개발 시스템과 소프트웨어 릴리스에 영향을 준 보안 사고를 공개했습니다. 글은 Riaz Lakhani 이름으로 나왔습니다.[^redis] 한마디로 **빌드·테스트 시스템 침해로 내부 자격 증명 일부가 노출됐고, 같은 사고에서 일부 고객 데이터베이스의 백업 데이터도 빠져나간 일**입니다. Redis에 따르면 12월 14일 공격자가 탈취된 GitHub 토큰으로 공개·내부 저장소에 악성 워크플로를 넣었습니다. Redis는 공격자가 Redis가 관리하는 스토리지에서 서드파티 서비스를 통해 구매한 엔트리 레벨 Redis 데이터베이스 26개의 백업 데이터 8.4MB를 가져간 사실도 확인했다고 밝혔습니다.[^redis] 지금까지 검토한 배포 로그와 Docker Hub 활동에서 Redis 패키지나 컨테이너 이미지가 변조된 사실은 확인되지 않았고 릴리스 검토는 계속되고 있습니다.[^redis]

> **한눈에 보기**
>
> - **무슨 일이**: 12월 13일 공격자가 Redis가 소프트웨어 테스트 결과 관리에 쓰는 서비스에 들어갔고 12월 14일 GitHub Actions로 Redis 빌드·테스트 시스템에서 허가받지 않은 코드를 실행했습니다.[^redis]
> - **고객 데이터**: 서드파티 서비스를 통해 구매한 엔트리 레벨 데이터베이스 26개의 백업 데이터 8.4MB가 유출됐습니다. Redis는 다른 등급에는 영향이 없고 해당 데이터베이스 소유자 모두에게 직접 연락했다고 밝혔습니다.[^redis]
> - **배포물**: 지금까지 검토한 기록에서 패키지·컨테이너 이미지 변조는 확인되지 않았습니다. 공식 Redis 클라이언트 라이브러리는 영향을 받지 않았습니다. Redis Cloud Terraform provider 2.21.0은 아직 검증 중입니다.[^redis]
> - **서명 키 교체**: packages.redis.io의 이전 서명 키를 APT용·RPM용 새 키로 바꾸고 패키지를 다시 서명했습니다. 이 저장소에서 Redis를 설치·업데이트한다면 다음 설치나 업데이트 전에 이전 키를 지우고 새 키를 설정해야 합니다.[^redis][^apt][^rpm]
> - **지금 할 일**: 12월 14일 이후 Redis Software를 설치·업데이트했다면 Redis의 안내를 따르라고 Redis는 권고했습니다. 업그레이드 문의는 현재·목표 버전을, Redis Cloud 백업 확인 문의는 구독 ID와 데이터베이스 ID를 적어 Redis 지원팀에 보냅니다.[^redis]

이 글은 Redis 블로그의 사고 보고(2026년 12월 16일 18:00 UTC 갱신본), Redis 문서의 APT·RPM 설치 페이지, 보안 업체 Aikido의 분석 글(12월 17일 갱신)을 2026년 12월 17일(KST)에 확인한 내용을 기준으로 합니다.

## 먼저 알아 둘 말

- **GitHub Actions 워크플로**: 저장소에 YAML 파일로 넣어 두면 푸시 같은 이벤트가 생길 때 GitHub가 실행하는 자동화 작업입니다. 빌드·테스트·배포(CI/CD)에 씁니다.
- **CI/CD 시크릿(secret)**: 워크플로가 클라우드나 패키지 저장소에 접근할 때 쓰도록 저장해 둔 접근 키·토큰입니다. 워크플로 안에서 읽을 수 있으므로 악성 워크플로가 실행되면 그 워크플로에 주어진 시크릿이 노출될 수 있습니다.
- **패키지 서명 키**: APT(Debian·Ubuntu)와 RPM(Rocky Linux·AlmaLinux 등)은 패키지나 저장소 메타데이터의 서명을 공개 키로 확인한 뒤 설치합니다. 서명 키를 바꾸면 사용자 시스템에 등록된 공개 키도 새것으로 바꿔야 합니다.
- **엔트리 레벨 등급**: Redis가 이번에 영향을 받았다고 밝힌 데이터베이스는 서드파티 서비스를 통해 구매한 엔트리 레벨 등급이고 Redis가 관리하는 스토리지에 백업이 있었습니다.[^redis]

## 12월 13일 테스트 결과 서비스, 12월 14일 GitHub 저장소

Redis가 밝힌 경과는 다음과 같습니다.[^redis]

- **12월 13일**: 공격자가 Redis가 소프트웨어 테스트 결과 관리에 쓰는 서비스에 접근했습니다. 그날 늦게는 탈취된 접근 키로 저장된 자격 증명을 읽었습니다.
- **12월 14일**: 탈취된 GitHub 토큰으로 공개·내부 저장소에 악성 워크플로를 추가했고 GitHub Actions로 빌드·테스트 시스템에서 허가받지 않은 코드를 실행했습니다. Redis는 같은 날 GitHub 토큰을 폐기했습니다.
- **12월 15일까지**: 사고 대상 목록에 오른 저장소 208개에서 GitHub Actions가 꺼진 것을 확인했습니다.

{% include diagram.html src="redis-incident-timeline.svg" caption="Redis가 밝힌 사고 경과와 대응(점선은 시간 순서만 뜻함)" %}

내부 저장소에서는 악성 워크플로가 실행돼 작업 출력(job output)에 자격 증명을 드러냈고 일부 저장소에서는 자격 증명을 파일로 썼습니다. Redis는 감사 로그로 그 작업들에 넘겨진 자격 증명을 찾아냈고 노출된 자격 증명의 위험을 완화했다고 밝혔습니다.[^redis]

공개 저장소에서는 악성 워크플로 파일이 9개 저장소에서 발견됐습니다. 여기에는 Redis 8과 Redis Stack의 Redis Search, RedisJSON, Redis Time Series 기능을 제공하는 프로젝트가 들어 있습니다. 이 워크플로는 자격 증명을 작업 로그나 임시 브랜치에 커밋한 파일로 드러내도록 만들어졌습니다. Redis는 삭제된 실행(run)에 대한 GitHub 감사 기록을 검토하고 위험에 놓인 자격 증명을 교체했다고 밝혔습니다.[^redis]

Aikido는 공개 기록을 바탕으로 더 자세한 경과를 내놓았습니다.[^aikido]

- 12월 14일 18:45 UTC에 공격자가 탈취한 Redis 엔지니어 GitHub 계정 하나로 시험용 워크플로를 푸시했고 18:46 UTC부터 시크릿을 빼내는 워크플로를 푸시했습니다. 이 워크플로는 `toJSON(secrets)`로 그 작업이 쓸 수 있는 시크릿을 모두 꺼내도록 짜여 있었습니다. 처음 버전은 시크릿을 작업 로그에 출력하게, 뒤 버전은 시크릿을 파일로 브랜치에 커밋하게 돼 있었습니다.
- 공격자는 이 계정으로 이후 15분 동안 저장소 9개를 돌았고 푸시할 때마다 브랜치를 지웠습니다.
- 공격자는 탈취한 두 번째 엔지니어 계정으로 Redis Cloud Terraform provider 저장소에 같은 이름의 브랜치를 만들었다 지웠지만 워크플로는 푸시하지 않았습니다.
- Aikido는 StepSecurity 분석을 인용해, 이 두 번째 계정이 18:48 UTC에 푸시한 태그가 2.21.0 릴리스 워크플로를 시작했다고 적었습니다. 공개 기록으로는 계정 주인과 공격자 가운데 누가 태그를 푸시했는지 알 수 없고 태그가 가리키는 커밋은 첫 악성 푸시 전인 18:38 UTC의 PR 병합이며 v2.20.0 이후 변경은 통상적이라고 덧붙였습니다.

Aikido는 공개 저장소의 실행 기록이 GitHub에 남아 있지 않다고 적었습니다. 그러면서 근거 네 가지를 들어 워크플로가 실행됐고 공격자가 시크릿을 얻었을 가능성이 높다고 평가했습니다.[^aikido] Redis는 공개 저장소의 실행이 끝까지 돌았는지 따로 밝히지 않았습니다.[^redis][^aikido]

## 노출된 자격 증명과 교체한 키

Redis는 대응으로 영향을 받은 개발·테스트 시스템을 격리하고 자동 배포를 제한하고 백업 스토리지 접근에 쓰인 접근 키를 비활성화했습니다.[^redis]

- Redis JSON, Redis Time Series, Redis Bloom 릴리스에 쓰는 GitHub App 키 3개를 새것으로 바꿨습니다. 이전 키는 폐기했고 앱마다 새 키 하나만 등록돼 있는지 확인했습니다.[^redis]
- 더 넓은 자격 증명 검토는 클라우드 접근 키, AI 서비스 자격 증명, `jsonpath_rs`의 crates.io 배포 토큰을 다룹니다.[^redis]

Aikido는 공개 저장소의 워크플로가 접근할 수 있던 시크릿으로 AWS·EC2 키, GitHub App 개인 키 두 개, `jsonpath_rs` crate의 crates.io 배포 토큰, OpenAI·Claude Code 토큰을 들었습니다.[^aikido]

## 고객 데이터는 엔트리 레벨 데이터베이스 26개

Redis는 서드파티 서비스용 엔트리 레벨 등급에서 고객 데이터베이스 백업 일부가 노출된 것을 확인했다고 밝혔습니다. 노출은 데이터베이스 26개에 해당하고 다른 등급으로는 번지지 않았다고 적었습니다. 공격자가 가져간 양은 백업 데이터 8.4MB입니다. Redis는 해당 데이터베이스 소유자 모두에게 직접 연락했다고 밝혔습니다.[^redis]

자기 계정을 확인하고 싶은 Redis Cloud 사용자는 지원 요청에 구독 ID와 데이터베이스 ID를 적어 보내면 됩니다.[^redis]

## 배포물 변조는 지금까지 확인되지 않았다

Redis는 소프트웨어 릴리스에 대해 다음을 확인했다고 밝혔습니다.[^redis]

- **소프트웨어 배포 스토리지**: 공격자가 Redis Software 배포용 스토리지의 파일을 읽었습니다. Redis가 검토한 그 스토리지의 12월 14일 감사 기록에서는 공격자의 쓰기나 삭제를 찾지 못했습니다.
- **컨테이너 이미지**: `redis`와 `redislabs` 조직의 Docker Hub 활동을 12월 15일 04:55 UTC까지 검토했고 그 기록에서 확인된 공격자 활동은 없었습니다.
- **Redis Cloud Terraform provider**: 2.21.0은 12월 14일에 배포됐습니다. GitHub 감사로 악성 워크플로가 provider 저장소에 푸시되지 않은 것을 확인했습니다. 임시 브랜치 활동은 따로 검토 중이고 2.21.0을 소스·빌드 기록과 대조하는 검증은 아직 끝나지 않았습니다.
- **클라이언트 라이브러리**: 공식 Redis 클라이언트 라이브러리는 영향을 받지 않았습니다.

## packages.redis.io 서명 키가 APT용과 RPM용으로 바뀌었다

Redis는 12월 16일 18:00 UTC 갱신에서 이전 오픈 소스 Redis 서명 키를 바꾸고 APT용과 RPM용 서명 키를 따로 만들었다고 밝혔습니다. 또 서명을 AWS Key Management Service(AWS KMS)에서 만들어 개인 서명 키를 GitHub Actions 밖에 두는 방식으로 보안을 강화하고 있다고 밝혔습니다. packages.redis.io의 APT 저장소 메타데이터와 현재 제공 중인 RPM 패키지는 다시 서명했습니다.[^redis]

Redis 문서는 이전 키를 "침해되어 폐기됐다(compromised and is revoked)"고 적고 있습니다.[^apt][^rpm]

| 구분 | 키 |
| --- | --- |
| 이전 키 (폐기) | 지문 `5431 8FA4 052D 1E61 A6B6 F7BB 5F43 49D6 BF53 AA0C`, 키 ID `5F4349D6BF53AA0C`, 받던 주소 `https://packages.redis.io/gpg`[^apt] |
| 새 APT 키 | 지문 `7D18B3118601AE8E7164060C1DAFBC586C45B649`, 주소 `https://packages.redis.io/keys/deb`[^apt] |
| 새 RPM 키 | 지문 `5DAA5A7FCE7450B903D32E3729433865E9392AB4`, 주소 `https://packages.redis.io/keys/rpm`[^rpm] |

이전 키를 지워도 이미 설치된 패키지가 지워지거나 멈추지는 않습니다.[^apt][^rpm] Redis 문서가 안내하는 절차는 이렇습니다.

- **APT**: 이전 키가 들어 있는 파일을 찾아 지웁니다. `/etc/apt/trusted.gpg`에 들어 있다면 파일을 지우지 말고 `sudo apt-key del 5F4349D6BF53AA0C`를 실행합니다. 그다음 설치 절차를 다시 따르면 새 키가 설치되고 이전 소스 파일이 바뀝니다. Dockerfile과 스크립트에서는 `https://packages.redis.io/gpg`를 `https://packages.redis.io/keys/deb`로 바꿉니다.[^apt]
- **RPM**: `sudo rpm -e gpg-pubkey-bf53aa0c`로 이전 키를 지우고, 키를 `/etc/pki/rpm-gpg/redis-archive-keyring.gpg`에 저장해 뒀다면 그 파일도 지웁니다. 그다음 설치 절차의 1·2단계를 따르면 새 키를 가져오고 이전 저장소 파일을 바꿉니다.[^rpm]

APT에서 이전 키를 찾는 명령은 Redis 문서에 이렇게 나와 있습니다.[^apt]

```bash
for f in /usr/share/keyrings/* /etc/apt/keyrings/* /etc/apt/trusted.gpg /etc/apt/trusted.gpg.d/*; do
  gpg --show-keys "$f" 2>/dev/null | grep -q 54318FA4052D1E61A6B6F7BB5F4349D6BF53AA0C && echo "$f"
done
```

새 키가 설치되지 않은 상태에서는 `apt-get update`가 `NO_PUBKEY 1DAFBC586C45B649`(gpgv, Ubuntu·Debian 12 이하)나 `Missing key 7D18B3118601AE8E7164060C1DAFBC586C45B649`(sqv, Debian 13 이상) 오류를 냅니다. RPM에서는 새 키를 가져오지 않았으면 `key ID e9392ab4: NOKEY`와 함께 `Error: GPG check FAILED`가 나오고, `.repo` 파일의 `gpgkey=`가 아직 이전 키를 가리키면 `The GPG keys listed for the "Redis" repository are already installed but they are not correct for this package.`가 나옵니다.[^apt][^rpm]

## 확인할 것

| 해당 사용자 | 확인할 것 |
| --- | --- |
| packages.redis.io에서 APT로 설치·업데이트하는 서버 | 이전 키 파일 제거, 새 키(`/keys/deb`) 설치, 소스 파일 교체[^apt] |
| packages.redis.io에서 RPM으로 설치·업데이트하는 서버 | `gpg-pubkey-bf53aa0c` 제거, 새 키(`/keys/rpm`) 가져오기, `.repo` 파일의 `gpgkey=` 교체[^rpm] |
| Dockerfile·프로비저닝 스크립트 | `https://packages.redis.io/gpg`를 `https://packages.redis.io/keys/deb`로 교체[^apt] |
| 12월 14일 이후 Redis Software를 설치·업데이트한 팀 | Redis 안내를 따르고, 업그레이드 문의 시 현재·목표 버전과 쓰는 패키지·이미지·Helm 차트·Terraform provider를 적어 문의. APT 서명 검증은 켜 둠[^redis] |
| Redis Cloud Terraform provider 2.21.0 사용자 | 소스·빌드 기록 대조 검증이 아직 끝나지 않음. 버전 고정·업그레이드는 Redis 지원팀에 문의[^redis] |
| Redis Cloud 사용자 | 백업 확인이 필요하면 지원 요청에 구독 ID·데이터베이스 ID를 적어 문의[^redis] |

Aikido는 Redis가 릴리스 검토를 마칠 때까지 Redis 패키지·컨테이너 이미지·Helm 차트·Terraform provider의 자동 업그레이드를 멈추고 12월 14일 전에 나온 버전에 고정해 두라고 권고했습니다.[^aikido]

## 생각: 백업 스토리지와 파이프라인 시크릿도 데이터베이스만큼 지켜야 한다

여기서부터는 개인적인 생각입니다.

이번 사고에서 고객 데이터는 Redis가 관리하는 스토리지에 있던 백업에서 빠져나갔고 Redis는 대응으로 백업 스토리지 접근에 쓰인 접근 키를 비활성화했습니다.[^redis] 공격자가 그 키를 어디서 얻었는지는 Redis가 밝히지 않았습니다.[^redis] 사고는 테스트 결과 관리 서비스 접근에서 시작했고 다음 날 GitHub Actions에서 허가받지 않은 코드가 실행됐습니다.[^redis] 데이터베이스를 운영하는 쪽에서는 백업 스토리지의 접근 키가 어디에 저장돼 있고 어떤 자동화가 그 키를 읽을 수 있는지를 데이터베이스 접근 권한만큼 따져 봐야 한다고 봅니다.

Aikido가 공개한 워크플로는 `toJSON(secrets)` 한 줄로 그 작업이 쓸 수 있는 시크릿을 전부 꺼내도록 돼 있었습니다.[^aikido] 저장소 하나에 시크릿이 많이 모여 있을수록 토큰 하나를 잃었을 때 함께 잃는 것도 많아집니다. Redis가 서명을 AWS KMS에서 만들어 개인 서명 키를 GitHub Actions 밖에 두기로 한 것[^redis]도 같은 방향의 조치로 읽힙니다.

당장 할 일은 단순합니다. packages.redis.io를 쓰는 서버와 이미지 빌드 스크립트에서 서명 키를 바꾸는 것입니다. 새 키를 설치하지 않으면 다음 설치·업데이트에서 서명 확인 오류가 납니다.[^apt][^rpm] 이때 서명 검증을 끄는 식으로 우회하지 말고 키를 바꾸는 편이 맞다고 봅니다. Redis도 APT 서명 검증을 켜 두라고 권고했습니다.[^redis]

## 참고 자료

[^redis]: [Security Incident: Update on Redis development systems and software releases — Redis Blog](https://redis.io/blog/security-incident-redis-development-systems-122026/). Riaz Lakhani. 2026-12-16 16:14 UTC 게시, 같은 날 18:00 UTC 갱신. 사고 경과, 대응 조치, 소프트웨어 릴리스 검증, 고객 데이터, 고객 안내, 서명 키 교체.
[^apt]: [Install Redis Open Source on Linux (APT) — Redis Documentation](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/apt/). 2026-12-17 조회. 새 APT 키 지문, 이전 키 제거 절차, 키 미설치 시 오류.
[^rpm]: [Install Redis Open Source on Linux (RPM) — Redis Documentation](https://redis.io/docs/latest/operate/oss_and_stack/install/install-stack/rpm/). 2026-12-17 조회. 새 RPM 키 지문, 이전 키 제거 절차, 키 미설치 시 오류.
[^aikido]: [Compromised Redis CI/CD environment puts Redis Stack users at risk — Aikido Blog](https://www.aikido.dev/blog/redis-github-accounts-compromised). Oliver Smith. 2026-12-17 갱신. 공개 기록으로 재구성한 경과, 워크플로 내용, 실행 여부 평가, 권고.
