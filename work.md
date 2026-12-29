---
layout: page
title: Work
permalink: /work/
subtitle: 만든 것과 다뤄 온 것.
last_modified_at: 2026-12-27
side_ad: true
---
## 개인 프로젝트

GitHub 에 공개한 프로젝트입니다.

### 데이터베이스

| 이름 | 한 일 | 스택 |
| --- | --- | --- |
| [easy-rdbms](https://github.com/TeiNam/easy-rdbms) | DB 선택, 이름 규칙, 단계별 모델링, 스키마·쿼리·마이그레이션 리뷰를 AI 코딩 에이전트에 맡길 수 있게 하는 플러그인 | Claude Code / Codex / Kiro · MySQL / PostgreSQL / SQLite |
| [rdbms-table-definer](https://github.com/TeiNam/rdbms-table-definer) | 운영 중인 DB 의 스키마를 읽어 테이블 정의서를 Excel·Markdown·SQL 파일로 내보내는 CLI 와 데스크톱 앱 | Rust · Tauri · MySQL 5.7+ / PostgreSQL 13–18 |
| [database-diff](https://github.com/TeiNam/database-diff) | rdbms-table-definer 로 추출한 스키마를 버전으로 관리하고, 두 버전의 차이와 양방향 DDL 을 만드는 웹·데스크톱 도구 | Rust · React · Tauri · MySQL 8.0 / 8.4 · PostgreSQL 13–18 |
| [aws-mysql-monitor](https://github.com/TeiNam/aws-mysql-monitor) | 슬로우 쿼리를 실시간 수집해 실행 계획·CloudWatch 지표·Bedrock 튜닝 조언과 한 화면에 모은다 | Rust · React · RDS / Aurora MySQL 8.0+ |
| [rds_exporter](https://github.com/TeiNam/rds_exporter) | 태그로 고른 RDS·Aurora 인스턴스의 CloudWatch 지표를 Prometheus 로 내보낸다 | Rust · RDS / Aurora · Prometheus |
| [rds-cost-calculator](https://github.com/TeiNam/rds-cost-calculator) | 인스턴스 사양 목록을 AWS Pricing API 로 조회해 월·연 비용 리포트를 만든다 | Python · RDS / DMS / ElastiCache |
| [aws_rds_utils](https://github.com/TeiNam/aws_rds_utils) | RDS·Aurora 스냅샷을 만들고 보관 기간이 지난 것을 지우는 스크립트와 스케줄러 | Python · RDS / Aurora |
| [oracle-migration-analyzer](https://github.com/TeiNam/oracle-migration-analyzer) | Oracle SQL·PL/SQL 복잡도와 AWR·Statspack 지표로 이관 난이도를 평가하고 전략을 추천한다 | Python · RDS for Oracle / Aurora MySQL / PostgreSQL |
| [mongo-mcp-server](https://github.com/TeiNam/mongo-mcp-server) | MongoDB CRUD 를 위한 MCP 서버 | Python · MongoDB / SSE |
{: .col-table}

### AI 와 에이전트

| 이름 | 한 일 | 스택 |
| --- | --- | --- |
| [ai-talk](https://github.com/TeiNam/ai-talk) | 화면 속 캐릭터와 소리 내어 영어·일본어·한국어 회화를 연습하는 macOS 앱 | Rust · Tauri · TypeScript |
| [obsidian-agent-llms](https://github.com/TeiNam/obsidian-agent-llms) | 노트를 검색해 출처와 함께 답하고, 승인을 받아 노트를 고치는 옵시디언 AI 사이드바 | TypeScript · Bedrock / Gemini / OpenAI / Ollama |
| [obsidian-youtube-llm-summarizer](https://github.com/TeiNam/obsidian-youtube-llm-summarizer) | 유튜브 자막을 가져와 원하는 AI 모델로 요약하고 공부 노트로 저장하는 옵시디언 플러그인 | TypeScript · Bedrock / OpenAI / Claude / Gemini |
| [kure-v3-korean-embedding-api](https://github.com/TeiNam/kure-v3-korean-embedding-api) | 한국어 임베딩·희소 임베딩·리랭크 모델 KURE 3종을 로컬에서 띄우는 API 서버. 공식 KURE API 와 형식이 같다 | Python · FastAPI · PyTorch |
| [my_harness_for_claude_code](https://github.com/TeiNam/my_harness_for_claude_code) | 하는 일에 맞는 에이전트·스킬·커맨드·훅·규칙만 골라 설치하는 Claude Code 하네스 | JavaScript · Claude Code |
| [kiro-with-harness](https://github.com/TeiNam/kiro-with-harness) | 하는 일에 맞는 에이전트·스킬·규칙·안전 훅을 골라 설치하는 Kiro 하네스 | JavaScript · Kiro CLI / IDE |
| [my_harness_for_codex](https://github.com/TeiNam/my_harness_for_codex) | 개발·기술 문서·데이터 분석용 스킬과 지침을 모은 Codex 하네스 | JavaScript · Codex |
{: .col-table}

### 라이브러리와 앱

| 이름 | 한 일 | 스택 |
| --- | --- | --- |
| [holiday-kr](https://github.com/TeiNam/holiday-kr) | API 키와 네트워크 없이 대한민국 공휴일을 확인하는 Rust 크레이트. 대체·임시공휴일과 선거일까지 담았다 | Rust |
| [pdf-to-gp-converter](https://github.com/TeiNam/pdf-to-gp-converter) | 악보 PDF 와 스캔한 멜로디 악보에서 음·리듬·코드·한글 가사를 읽어 Guitar Pro 파일로 바꾸는 CLI | Python · Guitar Pro (.gp5) |
| [RingMaBell](https://github.com/TeiNam/RingMaBell) | 노래에서 원하는 구간을 잘라 아이폰 벨소리로 저장하는 macOS 앱 | Swift · SwiftUI · macOS 15+ |
| [AirComix-Server-Python](https://github.com/TeiNam/AirComix-Server-Python) | NAS 나 PC 에 있는 만화를 AirComix iOS 앱에서 바로 읽게 하는 서버. PHP 판을 Python 으로 옮겼다 | Python · FastAPI · Docker |
{: .col-table}

전체 목록은 [github.com/TeiNam](https://github.com/TeiNam) 에 있습니다.

## 경력

- AWS Korea ProServe Database Architect
- T-Order
- 밀리의서재
- 그 외 Start-up 다수
- Oracle SI 다수

직무와 한 일은 [About]({{ '/about/' | relative_url }}) 에 정리해 두었습니다.

