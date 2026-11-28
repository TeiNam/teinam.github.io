---
date: 2026-11-28 00:00:00 +0900
title: "Rust 디자인 패턴 다시 읽기: AI 코딩에서 타입과 컴파일러에 맡길 것, 사람이 챙길 것"
category: rust
excerpt: "GoF 패턴이 Rust에서 어떻게 달라지는지 newtype·enum·typestate·채널 예제로 정리하고, AI가 만든 Rust 코드에서 컴파일러가 잡는 것과 사람이 챙길 것, Rust와 Python을 나눠 쓰는 기준을 다룹니다."
last_modified_at: 2026-11-28
image: /assets/img/og/rust-design-patterns-ai-coding.png
---

AI 코딩 에이전트에게 “지금은 PostgreSQL만 쓰는데 SQLite랑 메모리 저장소로도 바꿔 쓸 수 있게 해 줘”라고 시켰다고 생각해 봅시다. 돌아온 Rust 코드에는 트레이트 하나와 `Box<dyn Trait>` 필드, 구현체를 골라 주는 팩토리 함수가 들어 있습니다. 교과서에 나오는 전략 패턴 그대로입니다. 컴파일도 되고 테스트도 통과합니다. 그런데 저장소가 이 세 가지로 정해져 있다면 이 코드는 `enum` 하나와 `match` 하나로 줄일 수 있습니다.

이 차이는 컴파일러가 알려 주지 않습니다. Rust 컴파일러는 코드가 언어 규칙을 지키는지는 확인하지만 그 구현이 좋은 설계인지는 판단하지 않습니다.[^ardan] 이 때문에 AI에게 구현을 맡길수록 어떤 패턴을 왜 고르는지는 사람이 알고 있어야 합니다.

**이 글에서 알 수 있는 것**

- GoF 패턴 가운데 언어 기능으로 대체된 것과 지금도 남아 있는 설계 원리
- newtype·`enum`·typestate·채널·RAII처럼 Rust에서 실제로 쓰는 패턴과 고르는 기준
- AI가 만든 코드에서 자주 나오는 안티패턴과 사람이 챙길 점검 항목
- Rust 컴파일러가 잡는 것과 잡지 못하는 것
- Rust가 강한 영역과 약한 영역, Python과 일을 나누는 기준

이 글의 문서 조사 기준일은 2026년 11월 28일입니다. Rust 예제는 `/* ... */`로 생략한 부분을 채운 코드를 Rust 1.99.1에서 컴파일해 확인했고 외부 crate를 쓰는 예제는 tokio 1.54.1과 sqlx 0.9.1을 기준으로 합니다. 예제의 타입 이름과 값은 설명을 위해 만든 것입니다.

## 1. 먼저 알아 둘 용어는 무엇일까요

Rust를 써 보지 않았어도 따라올 수 있도록 이 글에 자주 나오는 용어를 먼저 정리합니다.

| 용어 | 쉬운 설명 |
| --- | --- |
| GoF 디자인 패턴 | 1994년에 나온 책 『Design Patterns』가 정리한 23개의 객체지향 설계 패턴입니다. 저자 네 명을 Gang of Four, 줄여서 GoF라고 부릅니다.[^gof] |
| 트레이트(trait) | 타입이 구현해야 할 메서드 목록입니다. 다른 언어의 인터페이스와 비슷합니다. |
| 제네릭(generic) | 타입을 매개변수로 받는 함수나 구조체입니다. `fn f<T: Trait>(x: T)`처럼 씁니다. |
| `enum` | 정해진 몇 가지 경우 중 하나를 나타내는 타입입니다. Rust의 `enum`은 경우마다 서로 다른 데이터를 담을 수 있습니다. |
| `match` | 값이 어느 경우인지에 따라 분기하는 식입니다. 빠뜨린 경우가 있으면 컴파일되지 않습니다. |
| 소유권·빌림 | 값마다 소유자가 하나이고, 다른 코드는 참조(`&T`, `&mut T`)로 빌려 쓰는 규칙입니다. 이 규칙을 검사하는 컴파일러 기능이 빌림 검사기(borrow checker)입니다. |
| `Result`·`Option` | 실패할 수 있는 결과와 없을 수 있는 값을 나타내는 표준 타입입니다. 실패와 부재를 반환 타입에 드러냅니다. |
| 디스패치(dispatch) | 호출할 메서드의 구현을 정하는 일입니다. 컴파일할 때 정하면 정적 디스패치, 실행 중에 정하면 동적 디스패치입니다. |
| 클로저(closure) | 주변 변수를 붙잡아 둘 수 있는 이름 없는 함수입니다. 값처럼 변수에 담거나 인자로 넘길 수 있습니다. |
| crate·Cargo | crate는 Rust의 패키지 단위이고, Cargo는 빌드·테스트·의존성 관리를 맡는 Rust의 기본 도구입니다. |
| 린트(lint)·Clippy | 린트는 컴파일은 되지만 문제가 될 만한 코드를 찾아 알려 주는 검사입니다. Clippy는 Rust의 린터입니다. |
| AI 코딩 에이전트 | 코드를 생성하고 명령을 실행하며 결과를 보고 다시 고치는 과정을 스스로 반복하는 AI 도구입니다. |
| 보일러플레이트·DTO | 보일러플레이트는 반복해서 쓰는 틀 코드이고, DTO(Data Transfer Object)는 계층 사이에 데이터를 실어 나르는 객체입니다. |
| 마이그레이션 | 데이터베이스 구조를 바꾸는 스크립트입니다. |
| 픽스처(fixture) | 테스트를 실행하기 전에 미리 준비해 두는 데이터나 환경입니다. |
| SLO | 서비스 수준 목표(Service Level Objective)입니다. “요청의 99.9%가 성공한다”처럼 서비스가 지키려는 목표 수치를 말합니다. |

## 2. 디자인 패턴은 아직 필요할까요

### 패턴 가운데 상당수는 언어 기능이 되었습니다

GoF 책은 C++와 Smalltalk로 예제를 썼습니다.[^gof] 그때는 객체와 클래스를 조합해 풀어야 했던 문제 가운데 일부를 지금은 언어 기능 하나로 처리합니다. 아래 표에 대표적인 패턴 여섯 개의 의도와 오늘날의 대응을 정리했습니다. 의도는 GoF 책의 요약을 옮겼습니다.

| GoF 패턴 | GoF가 밝힌 의도 | 지금 언어에서 |
| --- | --- | --- |
| Strategy | 알고리즘을 각각 캡슐화해 서로 바꿔 쓸 수 있게 합니다. | 일급 함수, 클로저, Rust의 `Fn` 트레이트 |
| Iterator | 내부 표현을 드러내지 않고 원소에 차례로 접근합니다. | `for` 문과 `IntoIterator` |
| Command | 요청을 객체로 캡슐화합니다. | 클로저, `enum` 메시지 |
| Factory Method | 어떤 클래스의 객체를 만들지 서브클래스가 정하게 합니다. | 연관 함수, `From`·`TryFrom`, 빌더 |
| Template Method | 알고리즘의 골격을 정의하고 일부 단계를 서브클래스에 미룹니다. | 제네릭과 트레이트, 함수 합성 |
| Singleton | 인스턴스가 하나뿐임을 보장하고 전역 접근점을 제공합니다. | `OnceLock`, 인스턴스를 인자로 넘기는 의존성 주입 |

이런 관찰은 오래전부터 있었습니다. Peter Norvig는 1996년 발표에서 GoF 패턴 23개 중 16개가 Lisp나 Dylan에서는 보이지 않거나 C++보다 단순하게 구현된다고 정리했습니다. 각 패턴의 용도 가운데 적어도 일부에서 그렇다는 단서가 붙어 있습니다. 원인으로는 일급 함수, 일급 타입, 매크로 같은 언어 기능을 들었고 Strategy·Command·Template Method·Visitor는 일급 함수 덕분에 단순해지는 패턴으로 분류했습니다.[^norvig]

다만 모든 패턴이 그렇지는 않습니다. Singleton은 Norvig의 16개에 들어 있지 않습니다. 전역 인스턴스가 하나만 필요하다는 요구는 언어 기능이 늘어도 남습니다. Rust에서는 표준 라이브러리의 `OnceLock`으로 한 번만 초기화되는 전역 값을 만들 수 있고, 필요한 인스턴스를 인자로 넘겨서 전역 상태를 아예 두지 않는 방법도 있습니다.[^oncelock]

### 남는 것은 세 가지 원리입니다

패턴의 구현 방법은 언어마다 달라져도 패턴이 풀려던 설계 문제는 남습니다. 이 글에서는 그 문제를 세 가지 원리로 묶어 부릅니다.

1. **변경 축 분리:** 자주 바뀌는 것과 바뀌지 않는 것 사이에 경계를 둡니다.
2. **의존 방향 역전:** 구체 구현이 아니라 추상(트레이트, 인터페이스)에 의존합니다.
3. **합성 우선:** 깊은 상속 트리 대신 작은 부품을 조합합니다.

세 원리는 언어와 무관하게 쓸 수 있습니다. AI가 만든 코드를 리뷰할 때도 이 세 가지를 기준으로 삼으면 “이 트레이트는 나중에 뭐가 바뀔 걸 대비해서 만든 건가요?”처럼 구체적인 질문을 할 수 있습니다.

## 3. Rust에서는 패턴이 왜 달라질까요

Rust 커뮤니티가 함께 쓰는 오픈소스 책 『Rust Design Patterns』는 서문에서 Rust가 객체지향 언어가 아니라고 밝힙니다. 함수형 요소, 강한 타입 시스템, 빌림 검사기가 합쳐져 있어서 Rust의 디자인 패턴은 전통적인 객체지향 언어의 패턴과 다르다고 설명합니다.[^patterns-intro] 이 책은 Rust 프로젝트의 공식 문서가 아니라 `rust-unofficial` 조직이 관리하는 커뮤니티 문서입니다.

같은 서문은 이디엄(idiom)을 코딩할 때 따르는 지침이자 커뮤니티의 사회적 규범이라고 정의하고 타당한 이유가 있을 때만 어기라고 권합니다.[^patterns-intro] 다른 언어의 패턴을 그대로 옮기기 전에 Rust의 관용적인 방법이 있는지 먼저 확인하라는 뜻으로 읽을 수 있습니다.

구조적인 차이는 네 가지입니다.

- **상속이 없습니다.** 대신 트레이트로 공통 동작을 정의하고, 제네릭으로 정적 디스패치를, `enum`으로 닫힌 경우의 집합을 표현합니다.
- **`enum`이 데이터를 담습니다.** 상태를 문자열이나 여러 개의 불리언 플래그로 표현하지 않고 타입으로 표현할 수 있습니다.
- **소유권과 빌림 규칙이 있습니다.** 여러 곳에서 동시에 고칠 수 있는 공유 상태를 만들기가 어렵습니다. 콜백을 서로 등록해 두는 옵서버 패턴 같은 구조는 빌림 검사기와 충돌하기 쉽습니다.
- **`Result`와 `Option`이 실패를 타입에 드러냅니다.** 실패할 수 있는 함수는 반환 타입이 그 사실을 말해 줍니다.

그래서 Rust에서는 패턴을 구현하기보다 **타입으로 제약을 걸어 그 패턴이 필요 없게 만드는** 쪽이 맞는 경우가 많습니다.

## 4. Rust에서 실제로 쓰는 패턴은 무엇일까요

### 한눈에 보는 패턴 목록

| 패턴 | 해결하는 문제 | Rust 구현 | 쓸 때와 피할 때 |
| --- | --- | --- | --- |
| Newtype | 같은 타입의 값을 서로 혼동합니다. | `struct AccountId(u64);` | ID·단위·검증된 값에 씁니다. 구분할 의미가 없는 값까지 감싸지는 않습니다. |
| Typestate | 메서드를 잘못된 순서로 호출합니다. | 제네릭 상태 마커와 `PhantomData` | 프로토콜·커넥션처럼 순서가 정해진 곳에 씁니다. 상태가 실행 중 데이터로 정해지면 `enum`이 낫습니다. |
| Builder | 인자가 많거나 일부만 설정합니다. | 메서드 체이닝으로 값을 채우는 빌더 타입 | 설정 객체나 복잡한 요청에 씁니다. 인자가 두세 개면 구조체로 충분합니다. |
| Strategy | 알고리즘을 바꿔 끼웁니다. | 제네릭, `dyn Trait`, `enum` | 정책이나 백엔드를 교체할 때 씁니다. 구현이 하나뿐이고 늘어날 계획이 없으면 필요 없습니다. |
| Command | 요청을 값으로 만들어 큐에 넣거나 기록합니다. | `enum`과 실행 함수 | 작업 큐·이벤트 기록·CLI 하위 명령에 씁니다. 함수 호출로 충분하면 쓰지 않습니다. |
| Observer | 상태 변화를 여러 곳에 알립니다. | `tokio::sync::broadcast`·`mpsc` 채널 | 알림과 이벤트 전달에 씁니다. 서로를 참조하는 콜백 등록은 피합니다. |
| Visitor | 여러 종류의 노드를 순회하며 연산합니다. | `enum`과 `match`, 필요하면 `trait Visitor` | 구문 트리·인터프리터에 씁니다. 순회를 공유할 연산이 여럿일 때만 트레이트로 분리합니다. |
| RAII | 자원 해제를 빠뜨립니다. | `Drop`과 가드 타입 | 락·트랜잭션·파일에 씁니다. 해제 시점을 직접 정해야 하면 `drop`을 명시적으로 호출합니다. |
| Adapter·Facade | 외부 API를 내 코드에서 격리합니다. | 래퍼 구조체와 트레이트 | 외부 SDK와 레거시 코드에 씁니다. `Deref`로 상속을 흉내 내지는 않습니다. |
| Factory | 생성 로직을 한곳에 모읍니다. | 연관 함수, `From`·`TryFrom`, 빌더 | 역직렬화(저장·전송된 데이터를 객체로 되살리는 일)와 플러그인 로딩에 씁니다. 실행 중에 등록하는 레지스트리는 꼭 필요할 때만 둡니다. |
| 오류 타입 설계 | 실패 원인을 구분합니다. | `thiserror`, `anyhow` | 운영 환경에 나가는 모든 코드에 씁니다. 문자열만 담은 오류는 피합니다. |
| Extension Trait | 외부 타입에 메서드를 더합니다. | 내 crate에 트레이트를 정의해 외부 타입에 구현 | 유틸리티와 도메인 용어에 씁니다. 공개 API에 불필요한 메서드를 늘리지 않도록 범위를 좁힙니다. |
| Sealed Trait | 외부 crate가 트레이트를 구현하지 못하게 합니다. | 비공개 모듈의 슈퍼트레이트[^api-sealed] | 호환성을 지켜야 하는 공개 API에 씁니다. 내부 코드에는 필요 없습니다. |

Builder는 빌더를 값으로 주고받는 방식과 `&mut`로 주고받는 방식이 있습니다. 『Rust Design Patterns』는 `&mut` 방식이 더 편하고 효율적인 경우가 많다고 설명합니다.[^patterns-builder]

### 잘못된 값은 타입으로 만들 수 없게 합니다

이 글의 평가로는 Rust에서 가장 쓸모가 큰 패턴은 GoF 목록에 없습니다. 검증을 통과한 값만 그 타입으로 존재하게 만드는 방법입니다. Alexis King은 2019년 글에서 이 방법을 “Parse, don’t validate”라고 불렀습니다. 입력을 검사만 하고 원래 타입으로 돌려주지 말고 더 구조화된 타입으로 바꿔 돌려주라는 뜻입니다.[^parse]

먼저 newtype입니다. 필드가 하나인 튜플 구조체로 기존 타입을 감싸 새 타입을 만듭니다.[^patterns-newtype]

```rust
// 세 인자가 모두 u64라서 순서를 바꿔 호출해도 컴파일됩니다
fn add_to_cart(account: u64, product: u64, discount: u64) { /* ... */ }

// 타입이 달라서 순서를 바꾸면 컴파일 오류가 납니다
struct AccountId(u64);
struct ProductId(u64);
struct DiscountId(u64);

fn add_to_cart(account: AccountId, product: ProductId, discount: DiscountId) { /* ... */ }
```

위쪽 함수는 `add_to_cart(product_id, account_id, discount_id)`처럼 계정과 상품을 바꿔 넣어도 그대로 컴파일됩니다. 아래쪽 함수는 `ProductId`를 `AccountId` 자리에 넣을 수 없습니다.

다음은 검증된 값만 만들 수 있는 타입입니다. 필드가 비공개이므로 모듈 밖에서는 `parse`를 거쳐야만 `Email`을 얻습니다. 검증 조건은 예제를 짧게 하려고 단순하게 썼습니다.

```rust
pub struct Email(String);

impl Email {
    pub fn parse(raw: &str) -> Result<Self, EmailError> {
        if raw.contains('@') && !raw.starts_with('@') {
            Ok(Self(raw.to_owned()))
        } else {
            Err(EmailError::Invalid)
        }
    }
}
```

검증되지 않은 문자열은 `Email` 타입이 될 수 없으므로 `Email`을 인자로 받는 함수는 값이 검증됐는지 다시 확인할 필요가 없습니다.

AI가 만든 코드에서 이 패턴이 특히 필요한 곳이 상태 값입니다. Ardan Labs는 코딩 에이전트가 애플리케이션 상태를 문자열로 표현하는 경우가 많다고 지적합니다. 한쪽 코드가 `"processing"`이라고 쓰고 다른 쪽이 `"in_progress"`라고 써도 컴파일러는 알려 주지 않습니다.[^ardan] 상태를 `enum`으로 바꾸면 달라집니다.

```rust
enum Status { Starting, Processing, Completed, Failed }
```

존재하지 않는 상태는 쓸 수 없고 `match`에서 한 경우를 빠뜨리면 컴파일 오류(E0004)가 납니다.[^e0004]

### 전략 패턴은 세 가지로 구현할 수 있습니다

알고리즘을 바꿔 끼우는 방법은 Rust에 세 가지가 있습니다.

```rust
trait Strategy {
    fn run(&self, input: &Input) -> Output;
}

// (1) 제네릭: 정적 디스패치. 쓰이는 타입마다 코드가 따로 생성됩니다
fn process_static<S: Strategy>(s: &S, input: &Input) -> Output { s.run(input) }

// (2) 트레이트 객체: 동적 디스패치. 실행 중에 구현을 바꿀 수 있습니다
fn process_dyn(s: &dyn Strategy, input: &Input) -> Output { s.run(input) }

// (3) enum: 경우가 정해져 있고 match가 모든 분기를 강제합니다
enum Backend { Postgres(PgConfig), Sqlite(SqliteConfig), Memory }
```

제네릭 함수는 컴파일할 때 실제로 쓰인 타입마다 전용 코드로 바뀝니다. 이 과정을 단형화(monomorphization)라고 하고 실행 중에 구현을 찾는 비용이 없습니다.[^book-generics] 트레이트 객체(`dyn Trait`)는 실행 중에 가상 메서드 테이블(vtable)에서 구현을 찾아 호출합니다. 조회 비용이 들고 컴파일러가 호출을 인라인하지 못합니다.[^book-dyn][^ref-vtable]

고르는 기준은 다음과 같습니다.

- 구현이 컴파일할 때 정해지면 제네릭을 씁니다.
- 실행 중에 구현을 주입하거나 바꿔야 하고, 외부에서 새 구현을 추가할 수 있어야 하면 `dyn Trait`을 씁니다.
- 경우의 수가 정해져 있고 설정 파일로 읽거나 직렬화해야 하면 `enum`을 씁니다.

{% include diagram.html src="rust-strategy-choice.svg" caption="조건에 따라 제네릭·dyn Trait·enum 중에서 고르는 기준" %}

도입부의 예처럼 AI에게 “바꿔 쓸 수 있게 해 줘”라고만 하면 `Box<dyn Trait>`으로 구현한 코드가 나올 수 있습니다. 저장소 종류가 정해져 있다면 `enum` 하나로 끝나는지 먼저 확인합니다.

### 호출 순서는 타입으로, 바뀌는 상태는 enum으로 표현합니다

typestate는 상태를 타입 매개변수로 표현해서 잘못된 순서의 호출을 컴파일 오류로 만드는 방법입니다.

```rust
struct Connection<S>(TcpStream, PhantomData<S>);
struct Disconnected;
struct Connected;
struct Authenticated;

impl Connection<Disconnected> {
    fn connect(self) -> io::Result<Connection<Connected>> { /* ... */ }
}
impl Connection<Connected> {
    fn auth(self, token: &str) -> io::Result<Connection<Authenticated>> { /* ... */ }
}
impl Connection<Authenticated> {
    fn query(&self, sql: &str) -> io::Result<Rows> { /* ... */ }  // 인증된 상태에서만 호출됩니다
}
```

`query`는 `Connection<Authenticated>`에만 정의돼 있어서 인증하지 않은 연결에서 `query`를 호출하는 코드는 컴파일되지 않습니다. `connect`와 `auth`는 `self`를 값으로 받아 소비하므로 이전 상태의 연결을 다시 쓸 수도 없습니다. `PhantomData<S>`는 크기 0의 타입입니다. `S` 타입의 값을 실제로 저장하지 않으면서 구조체가 `S`와 묶여 있다고 컴파일러에 알려 줍니다.[^phantom]

상태가 실행 중에 들어오는 데이터로 정해진다면 `enum`이 맞습니다. 주문 상태처럼 DB에서 읽어 오는 값이 그렇습니다.

```rust
enum Order { Created, Paid { paid_at: u64 }, Shipped }

fn pay(order: Order, now: u64) -> Result<Order, &'static str> {
    match order {
        Order::Created => Ok(Order::Paid { paid_at: now }),
        Order::Paid { .. } | Order::Shipped => Err("이미 결제된 주문입니다"),
    }
}
```

| 비교 항목 | typestate | enum |
| --- | --- | --- |
| 잘못된 전이 | 컴파일 오류 | 실행 중 `Err` |
| 실행 중 데이터로 상태가 정해질 때 | 표현하기 어렵습니다 | 자연스럽습니다 |
| 맞는 곳 | 프로토콜, 커넥션, 빌더 | 워크플로, 주문, 작업 큐 |

### 상태 변화는 채널로 알리는 경우가 많습니다

다른 언어에서는 옵서버를 콜백 목록(`Vec<Box<dyn Fn(&Event)>>`)으로 구현합니다. Rust에서는 콜백이 붙잡은 값의 수명과 소유권을 맞추기 어렵고 발행자와 구독자가 서로를 참조하면 순환 참조가 생깁니다. 이 때문에 비동기 런타임 Tokio를 쓰는 코드에서는 채널로 이벤트를 전달하는 경우가 많습니다.

```rust
use tokio::sync::broadcast::{self, error::RecvError};

let (tx, _rx) = broadcast::channel::<Event>(1024);

// 발행자
tx.send(Event::OrderPaid { id })?;

// 구독자
let mut rx = tx.subscribe();
loop {
    match rx.recv().await {
        Ok(event) => { /* 이벤트 처리 */ }
        Err(RecvError::Lagged(skipped)) => { /* 놓친 개수를 기록하고 계속 받습니다 */ }
        Err(RecvError::Closed) => break,
    }
}
```

`broadcast` 채널은 보낸 값을 모든 구독자에게 전달하며 용량(위 예에서는 1,024개)이 차면 가장 오래된 값을 덮어씁니다. 구독자가 느려서 값을 놓치면 다음 `recv`가 `RecvError::Lagged(n)`을 돌려주고, `n`은 놓친 메시지 수입니다. 이 오류가 나도 구독은 끊기지 않습니다. 모든 발행자가 사라졌을 때는 `RecvError::Closed`가 옵니다.[^tokio-broadcast]

구독 루프를 `while let Ok(event) = rx.recv().await`로 쓰면 `Lagged`에서도 루프가 끝납니다. 용량 2인 채널에 메시지 다섯 개를 보낸 뒤 이 루프로 받으면 이벤트를 하나도 처리하지 못하고 끝나는 것을 확인할 수 있습니다. `Lagged`와 `Closed`는 위 예제처럼 나눠서 처리합니다.

채널을 쓰면 발행자는 구독자가 누구인지 몰라도 됩니다. 값을 보내기만 할 뿐 구독자의 코드를 직접 호출하지 않습니다. 락을 잡은 채 콜백을 호출하다가 그 콜백이 같은 락을 다시 잡으려 해서 생기는 교착 상태도 피할 수 있습니다.

### 트리를 돌며 계산하는 일은 대부분 match로 충분합니다

```rust
enum Expr { Num(f64), Add(Box<Expr>, Box<Expr>), Mul(Box<Expr>, Box<Expr>) }

fn eval(e: &Expr) -> f64 {
    match e {
        Expr::Num(v) => *v,
        Expr::Add(a, b) => eval(a) + eval(b),
        Expr::Mul(a, b) => eval(a) * eval(b),
    }
}
```

`2 + 3 × 4`를 이 타입으로 만들면 `Add` 노드 아래에 `Num(2.0)`과 `Mul` 노드가 있고, `Mul` 아래에 `Num(3.0)`과 `Num(4.0)`이 있는 트리가 됩니다. 이 트리를 `eval`에 넣으면 결과는 14입니다. 출력용 함수나 최적화 함수 같은 새 연산이 필요하면 기존 코드는 고치지 않고 `match`를 쓰는 함수를 하나 더 만들면 됩니다. 반대로 `Sub` 같은 새 노드를 추가하면 `Expr`을 `match`하는 모든 함수가 컴파일 오류를 내서 고칠 곳을 알려 줍니다.

객체지향 언어에서 Visitor는 클래스를 고치지 않고 새 연산을 추가하려고 씁니다. Rust의 `enum`과 `match`는 그 일을 언어 기능으로 해 주므로 노드 종류가 정해진 트리에서는 Visitor를 따로 만들 이유가 줄어듭니다.

`trait Visitor`가 필요한 경우는 순회 코드를 여러 연산이 공유해야 할 때입니다. 『Rust Design Patterns』는 Visitor의 장점으로 자료 구조를 순회하는 코드와 각 노드에서 하는 연산을 분리할 수 있다는 점을 듭니다. Visitor가 상태를 가지고 노드 사이에 정보를 전달할 수도 있습니다.[^patterns-visitor] 트리가 크고 타입 검사·최적화·코드 생성처럼 순회 방식이 같은 연산이 여럿이면 순회를 한 번만 작성하는 쪽이 낫습니다.

새 연산은 추가하기 쉽지만 새 종류는 추가하기 어려운 구조가 있고 그 반대인 구조도 있습니다. 둘 사이의 선택은 오래된 문제입니다. Philip Wadler는 1998년에 이 문제에 표현 문제(expression problem)라는 이름을 붙였습니다. 기존 코드를 다시 컴파일하지 않고 타입 안전성을 지키면서 종류와 연산을 모두 추가할 수 있는가를 묻는 문제입니다.[^wadler] `enum`은 연산을 추가하기 쉬운 쪽이고 트레이트 객체는 반대로 새 타입을 추가하기 쉽습니다.

### 자원 해제와 인자 타입은 소유권에 맡깁니다

RAII(Resource Acquisition Is Initialization)는 자원의 해제를 값의 수명에 묶는 방법입니다. Rust에서는 값이 스코프를 벗어날 때 `Drop` 구현이 호출됩니다. 락이나 트랜잭션을 가드 객체로 감싸 두면 해제 코드를 따로 호출하지 않아도 됩니다.[^patterns-raii]

```rust
let mut tx = pool.begin().await?;
sqlx::query("UPDATE accounts SET balance = balance - $1 WHERE id = $2")
    .bind(amount)
    .bind(from)
    .execute(&mut *tx)
    .await?;
tx.commit().await?;
```

sqlx의 트랜잭션은 `commit`이나 `rollback`을 호출하지 않은 채 스코프를 벗어나면 롤백됩니다.[^sqlx-tx] 중간의 `?`에서 오류가 나 함수가 일찍 끝나도 트랜잭션이 열린 채 남지 않습니다. `tx`는 쿼리를 실행할 때 가변으로 빌려야 하므로 `let mut`으로 선언합니다.

함수 시그니처를 정할 때도 소유권이 기준이 됩니다.

- 읽기만 하면 `&str`·`&[T]`처럼 빌린 타입을 받고, 소유해야 하면 `String`·`Vec<T>`를 받습니다. 호출하는 쪽이 복사 여부를 정할 수 있습니다.[^api-flex][^patterns-borrowed]
- 컬렉션 인자는 `IntoIterator`를 구현한 타입으로 받으면 `Vec`·배열·이터레이터를 모두 넘길 수 있습니다.[^api-flex]
- 반환 타입을 `impl Trait`으로 쓰면 구체 타입을 드러내지 않고 바꿀 수 있습니다.
- 실패할 수 있는 변환은 `TryFrom`으로 구현합니다.

오류 타입은 crate의 성격에 따라 고릅니다. 호출자가 실패 원인을 구분해 처리해야 하는 라이브러리 성격의 코드에는 전용 오류 타입을 정의하는 `thiserror`가 맞습니다. 어떤 오류 타입이 돌아오든 쉽게 전파하면 되는 애플리케이션 성격의 코드에는 `anyhow`가 맞습니다. 두 crate의 README가 이렇게 안내합니다.[^thiserror][^anyhow]

### AI가 자주 만드는 안티패턴을 알아 둡니다

아래 표의 코드는 모두 컴파일되므로 리뷰에서 사람이 찾아야 합니다.

| 안티패턴 | 증상 | 대응 |
| --- | --- | --- |
| `clone()`으로 빌림 오류 피하기 | 컴파일은 되지만 곳곳에서 값을 복사합니다. | 함수가 값을 소유해야 하는지 따져 보고 `&str`·`&T`로 받습니다.[^patterns-clone] |
| `unwrap()`·`expect()` 남발 | 설정 파일이 없으면 프로그램이 패닉(복구하지 않고 스레드를 중단시키는 오류 처리)으로 죽습니다. | `Result`를 반환하고 Clippy의 `unwrap_used`·`expect_used` 린트를 켭니다.[^clippy-unwrap] |
| `Rc<RefCell<T>>` 남용 | 실행 중 빌림 규칙 위반으로 패닉이 나거나 순환 참조가 생깁니다. | 소유 구조를 다시 설계하거나 채널로 메시지를 주고받습니다. |
| `Deref`로 상속 흉내 내기 | 메서드가 어느 타입의 것인지 알기 어렵습니다. | 필요한 메서드만 위임하는 메서드를 직접 작성합니다.[^patterns-deref] |
| 거대한 트레이트 | 테스트용 가짜 구현을 만들기 어렵고 결합이 커집니다. | 작은 트레이트 여러 개로 나눕니다. |
| 과한 제네릭·매크로 | 빌드 시간이 늘고 오류 메시지를 읽기 어렵습니다. | 구체 타입으로 시작하고 필요할 때 일반화합니다. |
| 의존성부터 추가하기 | 의존성 트리와 빌드 시간이 커집니다. | 표준 라이브러리를 먼저 확인하고 `cargo tree --duplicates`로 중복 버전을 봅니다.[^cargo-tree] |

`unwrap_used` 린트는 `expect()`를 검사하지 않아서 `expect()`까지 막으려면 `expect_used`를 함께 켜야 합니다. 두 린트 모두 기본으로는 꺼져 있으므로 crate 루트에 다음처럼 적습니다.[^clippy-unwrap]

```rust
#![deny(clippy::unwrap_used, clippy::expect_used)]
```

`Deref`는 스마트 포인터 같은 포인터 타입을 구현하려고 만든 트레이트입니다. 구조체를 다른 구조체처럼 보이게 하려고 쓰면 상속을 흉내 내는 셈이 됩니다. 『Rust Design Patterns』는 이것을 안티패턴으로 분류합니다.[^patterns-deref]

## 5. AI가 만든 코드에서 사람은 무엇을 챙겨야 할까요

### 조사 결과로 본 현재 상황

2026년에 나온 두 조사가 AI 생성 코드의 상태를 숫자로 보여 줍니다.

| 지표 | 값 | 출처 |
| --- | --- | --- |
| 테스트에서 위험한 보안 취약점을 만든 AI 코드 생성 작업 | 약 44% | Veracode[^veracode] |
| 모델 전체의 평균 보안 통과율 | 56% (첫 보고서는 55%) | Veracode[^veracode] |
| SQL 인젝션 항목의 평균 통과율 | 83% | Veracode[^veracode] |
| 암호 알고리즘 항목의 평균 통과율 | 87% | Veracode[^veracode] |
| 크로스 사이트 스크립팅(XSS) 항목의 평균 통과율 | 15% | Veracode[^veracode] |
| 로그 인젝션 항목의 평균 통과율 | 12% | Veracode[^veracode] |
| AI가 쓴 코드와 사람이 쓴 코드를 안정적으로 구분하지 못한다는 응답 | 43% | GitLab[^gitlab] |
| AI가 병목을 코드 작성에서 리뷰·검증으로 옮겼다는 데 동의 | 85% | GitLab[^gitlab] |
| 조직이 관리할 준비가 안 된 새로운 기술 부채가 될 위험이 있다는 응답 | 82% | GitLab[^gitlab] |
| 조직이 AI 도구를 관리 정책을 만드는 속도보다 빠르게 도입했다는 데 동의 | 80% | GitLab[^gitlab] |

Veracode의 수치는 100개가 넘는 모델을 80개 작업으로 시험한 결과입니다. SQL 인젝션부터 로그 인젝션까지 네 행은 프로그래밍 언어별이 아니라 취약점 유형별 통과율입니다. GitLab의 수치는 The Harris Poll이 6개국의 개발자와 기술 구매자 1,528명을 조사한 결과입니다.

Veracode는 최신 모델이 문법에 맞는 코드를 거의 100% 생성하지만 보안 통과율은 그만큼 오르지 않았다며 이 결과를 “문법은 해결됐고 보안은 아직이다”라고 요약합니다.[^veracode] 컴파일되고 테스트를 통과한다는 사실만으로는 그 코드를 믿을 수 없습니다.

### AI에 맡길 일과 사람이 할 일을 나눕니다

아래 표는 이 글에서 제안하는 분담입니다. 조사 결과는 아닙니다. 앞 표의 Veracode·GitLab 수치와 4절의 안티패턴 표를 바탕으로 기준을 정리했습니다.

| 작업 | AI에 맡기는 정도 | 사람이 할 일 |
| --- | --- | --- |
| 보일러플레이트, DTO, 마이그레이션 | 대부분 맡깁니다 | 결과를 검토합니다 |
| 테스트 케이스 초안, 픽스처 | 초안을 맡깁니다 | 테스트가 요구사항을 검증하는지 확인합니다 |
| 리팩터링 | 타입이 엄격할수록 맡기기 쉽습니다 | 모듈 경계와 공개 API 변경을 승인합니다 |
| 라이브러리 API 사용 | 초안을 맡깁니다 | 없는 버전·없는 함수를 쓰지 않았는지 문서와 컴파일로 확인합니다 |
| 아키텍처와 경계 설정 | 의견을 참고합니다 | 사람이 주도합니다 |
| 인증·인가·데이터 흐름 같은 보안 모델 | 맡기지 않습니다 | 사람이 설계하고 검증합니다 |
| 성능 특성과 자원 예산 | 맡기지 않습니다 | 프로파일링으로 확인합니다 |
| 실패 모드, SLO, 운영 | 맡기지 않습니다 | 사람이 설계합니다 |
| 라이선스와 공급망 | 맡기지 않습니다 | 정책으로 통제합니다 |

### 실무에서 점검할 열 가지

1. **인터페이스를 먼저 정합니다.** 함수 시그니처, 타입, 오류 타입을 사람이 정하고 구현을 맡깁니다. 경계를 정해 주지 않으면 에이전트가 경계를 스스로 만듭니다.
2. **실패하는 테스트를 먼저 쓰고, 구현이 그 테스트를 통과하게 합니다.** 입력과 출력을 고정해 두는 골든 테스트와, 임의의 입력으로 성질을 검사하는 속성 기반 테스트(Rust에서는 `proptest`)를 함께 씁니다.[^proptest]
3. **보안은 입력이 어디로 흘러가는지 따라가며 확인합니다.** Veracode 조사에서 통과율이 낮았던 XSS와 로그 인젝션을 포함해[^veracode] 인증·인가 지점, SQL 파라미터화, 출력 인코딩, 코드에 박힌 비밀값을 직접 확인합니다.
4. **의존성을 리뷰합니다.** `cargo tree --duplicates`로 중복 버전을 보고, `cargo audit`으로 알려진 취약점을 검사하고, 라이선스를 확인합니다.[^cargo-tree][^cargo-audit] Ardan Labs는 의존성 관리를 구현 세부 사항이 아니라 엔지니어링 정책으로 다루라고 권합니다.[^ardan]
5. **오류 정책을 문서로 정합니다.** 애플리케이션 경계에서는 `anyhow`에 맥락을 붙이고 라이브러리에서는 `thiserror`로 오류 타입을 정의합니다. `unwrap`을 허용하는 위치도 팀 규칙으로 정합니다.
6. **응답 시간과 메모리의 목표치를 숫자로 정합니다.** 응답 시간 p99, 메모리, 콜드 스타트 시간, 요청당 쿼리 수가 대상입니다. p99는 요청의 99%가 그 시간 안에 끝난다는 뜻의 지연 시간이고, 콜드 스타트 시간은 인스턴스를 새로 띄워 첫 요청을 처리하기까지 걸리는 시간입니다. 동작한다고 해서 목표치 안에서 동작하는 것은 아닙니다.
7. **로그와 메트릭을 처음부터 넣습니다.** 구조화 로그, 트레이스 ID, 메트릭을 기능과 함께 요구합니다.
8. **추적성을 남깁니다.** 커밋이나 PR 단위로 무엇을 왜 생성했는지 적습니다. GitLab 조사에서 응답자의 43%가 AI가 쓴 코드와 사람이 쓴 코드를 안정적으로 구분하지 못한다고 답했습니다.[^gitlab]
9. **diff 크기를 제한합니다.** SmartBear는 Cisco 개발팀의 코드 리뷰를 분석해 한 번에 200~400줄 넘게 리뷰하지 말라고 권합니다. 400줄을 넘으면 결함을 찾는 능력이 떨어진다는 것입니다.[^smartbear] 이보다 큰 변경은 나눠 달라고 요구합니다.
10. **설명을 요구합니다.** 이 설계를 고른 이유와 버린 대안을 받아 둡니다. 설명이 틀렸다면 코드도 다시 봐야 합니다.

### 에이전트에게 일을 시키는 구조를 만듭니다

- **규칙 파일을 저장소에 둡니다.** `AGENTS.md`는 여러 코딩 에이전트가 읽는 개방형 형식이고, `CLAUDE.md`는 Claude Code가 세션마다 읽는 지침 파일입니다. Cursor는 `.cursor/rules` 디렉터리의 `.mdc` 파일을 읽습니다.[^agents-md][^claude-md][^cursor-rules] 빌드·테스트 명령, 금지하는 crate, 오류 정책, 커밋 규칙을 적습니다.
- **계획, 구현, 검증을 나눕니다.** 한 번의 요청에 전부 맡기면 검증 단계가 빠지기 쉽습니다.
- **컴파일러·린터·테스트를 작업 순서에 넣습니다.** 코드를 고치고 `cargo test`를 돌리고, 실패 로그를 다시 에이전트에 넣는 순서입니다. 이 순서는 컴파일러가 많이 잡아 주는 언어에서 효과가 큽니다.
- **PR을 작게 만들고 자주 통합합니다.**

{% include diagram.html src="rust-ai-verify-loop.svg" caption="에이전트의 작업 순서와 사람이 맡는 앞뒤 단계" %}

## 6. Rust는 왜 AI 코딩에 유리할까요

### 컴파일러가 리뷰의 일부를 맡습니다

Rust 컴파일러와 디버그 빌드가 잡아 주는 문제와, 잡지 못하면 생기는 일을 정리하면 다음과 같습니다.

| 문제 | Rust가 잡는 방식 | 잡지 못하면 생기는 일 |
| --- | --- | --- |
| 타입 불일치 | 컴파일 오류 | 실행 중 타입 오류나 잘못된 값 |
| 소유권·수명 위반 | 컴파일 오류 | 해제된 메모리 사용(use-after-free), 댕글링 참조 |
| 데이터 레이스 | 컴파일 오류 | 재현하기 어려운 간헐적 오동작 |
| `match`에서 빠뜨린 경우 | 컴파일 오류(E0004) | 처리하지 않은 상태가 운영 환경에서 발생 |
| 무시한 `Result` | 컴파일 경고(`unused_must_use`) | 실패를 모른 채 계속 실행 |
| 정수 오버플로 | 디버그 빌드에서 실행 중 패닉 | 조용히 틀린 값 |

표를 읽을 때 주의할 점이 네 가지 있습니다.

- 소유권 보장과 데이터 레이스 방지는 `unsafe`를 쓰지 않은 코드에 적용됩니다.[^book-refs][^nomicon-races]
- Rust가 막는 것은 데이터 레이스입니다. 데이터 레이스는 여러 스레드가 같은 메모리에 동시에 접근하는데 그중 하나 이상이 쓰기이고 하나 이상이 동기화되지 않은 경우를 말합니다. 실행 순서에 따라 결과가 달라지는 일반적인 경쟁 조건(race condition)은 막지 않습니다.[^nomicon-races]
- 무시한 `Result`는 오류가 아니라 경고입니다. 빌드를 막으려면 `#![deny(unused_must_use)]`처럼 린트 수준을 올려야 합니다.[^must-use]
- 정수 오버플로는 컴파일할 때가 아니라 디버그 빌드를 실행할 때 패닉으로 드러납니다. `--release` 빌드는 이 검사를 하지 않고 값을 2의 보수로 넘겨 버립니다(wrapping).[^book-overflow]

Ardan Labs의 정리대로 컴파일러는 코드가 언어 규칙을 만족하는지는 알려 주지만 그 구현이 좋은 엔지니어링 결정인지는 알려 주지 않습니다.[^ardan] 그래도 사람이 보기 전에 컴파일러가 걸러 주는 범위가 넓어서 리뷰어는 설계와 요구사항에 집중할 수 있습니다.

### 실행할 명령이 정해져 있습니다

Rust 프로젝트에서는 `cargo build`, `cargo test`, `cargo doc`, `cargo tree`가 Cargo의 기본 명령입니다. 포매터와 린터도 `cargo fmt`와 `cargo clippy`로 실행합니다. 의존성 취약점을 검사하는 `cargo audit`은 기본 명령이 아니라 `cargo install cargo-audit`으로 따로 설치하는 도구입니다.[^cargo-commands][^cargo-audit]

Python 프로젝트는 테스트 도구(`pytest`, `unittest`), 패키지 관리자(`pip`, `poetry`, `uv`), 타입 검사기(`mypy`, `pyright`)의 조합이 프로젝트마다 달라서 에이전트가 저장소를 읽고 어떤 조합을 쓰는지 먼저 알아내야 합니다. 명령이 정해져 있으면 에이전트가 추측할 것이 줄어듭니다.

### 리팩터링 결과를 컴파일러가 확인합니다

타입이 엄격하면 고치지 않은 곳이 있을 때 컴파일되지 않으므로 필드 이름을 바꾸는 작업이 기계적인 일이 됩니다. 타입 검사기를 쓰지 않는 동적 타입 코드에서는 빠뜨린 곳이 그 코드가 실행될 때에야 드러납니다. AI가 한 번에 많은 파일을 고칠 때 이 차이가 커집니다.

### 컴파일러가 잡지 못하는 것도 있습니다

아래 표의 앞 다섯 가지는 컴파일러가 잡지 못하는 문제로 Ardan Labs가 꼽은 항목입니다.[^ardan] 뒤의 두 가지는 이 글에서 더한 항목입니다.

| 문제 | 잡지 못하는 이유 | 사람이 볼 것 |
| --- | --- | --- |
| 불필요한 `clone()`과 할당 | 의미상 올바른 코드입니다. | 프로파일, 코드 리뷰 |
| `unwrap()`으로 실패를 패닉으로 처리 | 타입상 올바른 코드입니다. | 오류 정책과 Clippy 린트 |
| 과한 추상화(불필요한 트레이트·제네릭) | 컴파일됩니다. | 구조 리뷰 |
| 의존성 증가 | 컴파일됩니다. | `cargo tree`, 빌드 시간 |
| 구현 세부만 검증하는 테스트 | 테스트가 통과합니다. | 테스트 리뷰 |
| `unsafe` 블록이 안전 조건을 지키는지 | 컴파일러가 검사하지 않는 영역입니다. | 별도 리뷰와 Miri |
| 알고리즘 복잡도 | 컴파일됩니다. | 벤치마크, 프로파일 |

Miri는 Rust 코드를 실행하면서 정의되지 않은 동작을 찾는 도구입니다. 범위를 벗어난 메모리 접근이나 해제된 메모리 사용처럼 `unsafe` 코드가 안전 조건을 어긴 경우를 잡아냅니다.[^miri]

### 언어별로 비교하면 어떨까요

아래 두 표는 이 글의 평가이고 측정값이 아닙니다. 네 언어를 AI가 만든 코드를 검증하는 쪽과 AI가 코드를 만드는 쪽으로 나눠 비교했습니다.

| 언어 | 컴파일할 때 검증 | 실행 중 사고 억제 | 리팩터링 안전성 |
| --- | --- | --- | --- |
| Rust | 높음 | 높음 | 높음 |
| Go | 보통 | 보통 | 보통 |
| TypeScript | 보통 | 보통 | 보통 |
| Python | 낮음(타입 검사기는 선택) | 낮음 | 낮음 |

| 언어 | 검증 명령의 통일성 | 학습 데이터 양 | 프로토타이핑 속도 |
| --- | --- | --- | --- |
| Rust | 높음(Cargo) | 낮음 | 낮음 |
| Go | 높음 | 보통 | 보통 |
| TypeScript | 보통 | 높음 | 보통 |
| Python | 보통(도구 조합이 다양) | 높음 | 높음 |

Rust는 AI가 만든 코드를 검증하는 비용을 낮추고 Python은 AI가 코드를 만드는 비용을 낮추므로 이 글은 두 언어를 함께 쓰는 구성을 권합니다.

## 7. Rust로 어디까지 만들 수 있을까요

### 영역별 성숙도

아래 표의 성숙도는 대표 crate의 상태를 보고 이 글에서 다섯 단계로 매긴 평가입니다. 별 다섯 개는 기본 선택지로 삼아도 되는 영역을 뜻합니다.

| 영역 | 대표 스택 | 성숙도 | 판단 |
| --- | --- | --- | --- |
| 백엔드 API | axum, actix-web, poem, sqlx, tonic(gRPC) | ★★★★★ | 기본 선택지로 쓸 수 있습니다. Encore의 비교 글은 신규 프로젝트에서 axum이 보통 기본값이라고 씁니다.[^encore] |
| CLI·DevOps 도구 | clap, ratatui, indicatif | ★★★★★ | ripgrep·fd·bat·uv·ruff가 Rust로 작성됐습니다.[^ripgrep][^uv][^ruff] |
| 네트워크·프록시 | hyper, h2, quinn(QUIC) | ★★★★★ | Cloudflare와 AWS가 프록시·QUIC·가상화 계층을 Rust로 만들었습니다. |
| 데이터 엔진 | arrow-rs, Polars, DataFusion, delta-rs | ★★★★☆ | 단일 노드 분석, ETL(추출·변환·적재), 쿼리 엔진에 강합니다. |
| ML 추론·서빙 | candle, ort(ONNX Runtime), tract, mistral.rs | ★★★☆☆ | 학습된 모델을 Python 없이 서빙하는 데 맞습니다. |
| ML 학습 | burn, candle(일부) | ★★☆☆☆ | Burn에는 사전 학습 가중치·PEFT·다중 노드 학습이 아직 없습니다. 학습은 Python을 권합니다.[^awl] |
| 프런트엔드(WebAssembly, WASM) | Leptos, Dioxus, Yew | ★★★☆☆ | 프런트와 백엔드를 Rust 하나로 쓸 수 있지만 생태계는 아직 얇습니다. |
| 데스크톱 앱 | Tauri | ★★★★☆ | Electron의 대안으로 쓸 수 있습니다. |
| 모바일 | Tauri 2, uniffi, flutter_rust_bridge | ★★★☆☆ | 핵심 로직을 Rust로 쓰고 앱에서 불러 쓰는 구성이 현실적입니다. |
| 임베디드 | embassy, RTIC | ★★★★☆ | 운영체제 없이 동작하는 펌웨어를 만들 수 있습니다. |
| 블록체인 | Agave(Solana), Polkadot SDK, reth | ★★★★★ | Solana·Polkadot·Ethereum에 Rust로 작성된 클라이언트와 SDK가 있습니다.[^blockchain] |
| 게임 | bevy | ★★★☆☆ | 엔진 생태계는 C#·C++ 쪽보다 얇습니다. |
| 서버리스 | lambda_runtime, cargo-lambda | ★★★★☆ | AWS Lambda가 Rust를 정식 지원합니다.[^lambda-rust] |

표에 덧붙일 사실이 몇 가지 있습니다.

- **axum:** 2026년 11월 28일 crates.io 기준으로 최근 90일 다운로드는 axum이 약 1억 8,093만 회, actix-web이 약 1,411만 회입니다.[^crates-axum] 다운로드 수에는 CI(지속적 통합) 빌드와 다른 crate의 의존성으로 받은 횟수가 섞여 있어서 신규 프로젝트의 선택 비율을 그대로 보여 주지는 않습니다.
- **네트워크:** QUIC은 UDP 위에서 동작하는 전송 프로토콜로 HTTP/3의 기반입니다. Cloudflare는 2022년에 Rust로 만든 HTTP 프록시 Pingora가 하루 1조 건이 넘는 요청을 처리한다고 밝혔습니다. Pingora는 hyper를 쓰지 않고 자체 HTTP 라이브러리를 씁니다. Cloudflare의 HTTP/3는 자체 QUIC 구현인 quiche가 처리합니다.[^pingora][^quiche] AWS는 Lambda의 가상화 계층인 Firecracker와 QUIC 구현 s2n-quic을 Rust로 작성했습니다.[^firecracker][^s2n-quic]
- **ML 추론:** ort 2.0은 2026년 11월 기준으로 릴리스 후보(RC) 단계입니다.[^ort]
- **모바일:** Tauri는 2.0부터 iOS와 Android를 지원합니다. 다만 Tauri의 2.0 발표문은 공식 플러그인 가운데 일부가 모바일을 지원하지 않는다고 밝혔습니다.[^tauri2]
- **블록체인:** Solana에는 Rust로 작성된 Agave 말고도 Firedancer 같은 다른 검증자 클라이언트가 있고 Ethereum에도 reth 외에 다른 언어로 작성된 실행 클라이언트가 있습니다.[^blockchain]
- **서버리스:** AWS는 2025년 11월 14일에 Lambda의 Rust 지원을 정식 출시(GA)했습니다. Rust 전용 런타임이 따로 있는 것은 아니고 `lambda_runtime` crate로 빌드한 실행 파일을 OS 전용 런타임에 올립니다. cargo-lambda는 AWS가 아닌 서드파티가 만든 Cargo 확장입니다.[^lambda-rust]

### Rust가 불리한 영역도 있습니다

- **탐색적 데이터 분석과 노트북:** Jupyter에서 pandas와 matplotlib으로 결과를 바로 확인하는 작업 방식을 대체하기 어렵습니다.
- **모델 학습과 파인튜닝:** Are We Learning Yet는 Rust ML 생태계를 정리하는 사이트입니다. 이 사이트는 Burn을 학습도 추론만큼 잘하는 유일한 순수 Rust 프레임워크로 소개합니다. 그러면서도 사전 학습 가중치, PEFT, 다중 노드 학습이 필요하면 맞지 않는 선택이라고 적습니다. Burn에 아직 없는 기능이라서 이런 경우에는 Python에서 학습하고 결과물을 ort나 tract로 실행하라고 권합니다.[^awl] PEFT(Parameter-Efficient Fine-Tuning)는 모델 전체가 아니라 적은 수의 파라미터만 학습시키는 파인튜닝 기법을 말합니다.
- **일회성 스크립트와 빠른 실험:** 컴파일 시간과 타입 설계에 드는 비용이 얻는 이득보다 큽니다.
- **개발자가 아닌 사람과 함께 고치는 코드:** 분석가가 읽고 고쳐야 하는 코드는 Python이 낫습니다.

### 언어를 바꾸지 말고 느린 부분만 Rust로 옮깁니다

현실적인 방법은 비용이 큰 부분만 Rust로 옮기고 Python에는 실험, 오케스트레이션(여러 작업의 실행 순서를 조율하는 일), 대시보드를 남기는 것입니다. Rust로는 파서, 검증, 연산이 몰리는 구간(핫패스), 서빙, 데이터 엔진을 만듭니다. 두 언어 사이는 PyO3 바인딩이나 Arrow 메모리 형식, HTTP로 연결합니다.

{% include diagram.html src="rust-python-boundary.svg" caption="Python 코드에서 Rust로 만든 부분을 쓰는 세 가지 연결 방법" %}

핫패스는 PyO3 확장 모듈로 만들어 Python에서 함수처럼 호출하고, 데이터 엔진과는 Arrow 형식으로 데이터를 주고받고, 서빙은 별도 서비스로 띄워 HTTP로 호출하는 식입니다.

PyO3는 Python용 Rust 바인딩이고 maturin은 Rust로 만든 확장을 Python 패키지로 빌드하고 배포하는 도구입니다.[^pyo3] Apache Arrow는 언어에 독립적인 컬럼형 메모리 형식을 정의합니다. 같은 메모리를 직렬화 없이 읽을 수 있어서 한 프로세스 안에서는 두 언어 사이에 데이터를 복사하지 않고 넘길 수 있습니다.[^arrow]

이 구조를 쓰는 도구가 이미 많습니다. DataFrame 라이브러리 Polars, 검증 라이브러리 Pydantic v2, Hugging Face Tokenizers, 린터 Ruff, 패키지 관리자 uv가 Python 사용자를 위한 도구이면서 핵심을 Rust로 작성했습니다.[^polars][^pydantic][^tokenizers][^ruff][^uv]

## 8. Rust와 Python은 어떻게 나눠 쓸까요

### 성능 차이는 작업 종류에 따라 다릅니다

아래 수치는 Rust 교육 업체 Rustify가 공개한 비교표에서 가져왔습니다. 이 글은 측정 환경, 언어와 라이브러리 버전, 측정 코드를 공개하지 않았고 Python 쪽이 순수 Python인지 NumPy 같은 C 확장을 썼는지도 밝히지 않았습니다. 수치는 모두 어림값으로 표시돼 있습니다.[^rustify] 그러니 배수는 정확한 값으로 보지 말고 자릿수 정도로만 읽어야 합니다.

| 작업 | Python | Rust | 배수 |
| --- | --- | --- | --- |
| JSON 파싱(큰 파일) | 약 2.5초 | 약 0.08초 | 약 30배 |
| CSV 1,000만 행 처리 | 약 45초 | 약 0.8초 | 약 56배 |
| 코사인 유사도(1,000차원, 100만 쌍) | 약 120초 | 약 1.2초 | 약 100배 |
| BPE 토크나이징 | 약 8초 | 약 0.15초 | 약 50배 |
| 정규식 매칭(큰 말뭉치) | 약 12초 | 약 0.8초 | 약 15배 |
| DB 쿼리(PostgreSQL, 1,000행) | 약 0.05초 | 약 0.04초 | 약 1.2배 |

CPU로 계산하는 작업은 수십 배 차이가 나지만 DB 응답을 기다리는 작업은 약 1.2배로, 언어를 바꿔도 거의 달라지지 않습니다. 같은 글은 최소 구성의 프로세스 메모리를 Python 80~150MB, axum 실행 파일 5~15MB로 적었습니다.[^rustify] 표의 BPE(Byte Pair Encoding)는 자주 함께 나오는 글자 쌍을 합쳐 토큰을 만드는 방식입니다.

웹 API를 비교한 표도 같은 글에 있습니다. 역시 측정 조건은 공개되지 않았습니다.[^rustify]

| 지표 | FastAPI | axum |
| --- | --- | --- |
| 처리량(단순 JSON) | 초당 약 1만 5천 건 | 초당 약 8만~15만 건 |
| 메모리 기준선 | 약 80MB | 약 5MB |
| 콜드 스타트 | 2~5초 | 100ms 미만 |
| p99 지연의 일관성 | 변동 있음(가비지 컬렉션, GC) | 예측 가능 |
| 코드 분량 | 비슷함 | 비슷함 |
| 생태계 성숙도 | 우수 | 양호, 성장 중 |
| 개발 속도 | 빠름 | 느림(학습 곡선) |

초당 수천 건 이하의 CRUD(생성·조회·수정·삭제) API라면 FastAPI로 충분합니다. 동시 연결이 매우 많거나 p99 지연 기준이 엄격하거나 콜드 스타트가 문제인 서비스에서 axum을 검토할 만합니다. 어느 쪽이든 결정하기 전에 자기 워크로드로 직접 재야 합니다.

### 성능 밖의 기준도 함께 봅니다

| 기준 | Rust | Python | 유리한 쪽 |
| --- | --- | --- | --- |
| 동시성 | `unsafe` 밖에서는 데이터 레이스를 컴파일할 때 차단 | GIL이 있고, free-threaded 빌드는 선택 사항 | Rust |
| 타입 안전성 | 정적 타입과 타입 추론 | 동적 타입, 타입 힌트는 선택 | Rust |
| 개발 속도 | 학습 곡선과 컴파일 시간이 있음 | 빠름 | Python |
| 생태계 폭 | 좁음 | 매우 넓음 | Python |
| ML·AI | 추론과 서빙 | 학습과 실험 | 용도에 따라 다름 |
| 데이터 분석 | Polars·DataFusion 엔진 | pandas, 노트북 | 용도에 따라 다름 |
| 배포 | 실행 파일 하나 | 인터프리터와 의존성 | Rust |
| 채용 | 지원자가 적음 | 지원자가 많음 | Python |
| AI 코드 검증 비용 | 컴파일러가 일부를 맡음 | 테스트에 의존 | Rust |
| 장기 유지보수 | 리팩터링을 컴파일러가 확인 | 회귀를 테스트로 잡아야 함 | Rust |

GIL(Global Interpreter Lock)은 CPython에서 한 번에 한 스레드만 Python 바이트코드를 실행하게 하는 잠금입니다. GIL을 없앤 free-threaded 빌드는 Python 3.13에서 실험적 기능으로 들어왔고 3.14에서 공식 지원 대상이 됐습니다. 다만 선택해서 설치하는 빌드이고 기본 빌드로 바꿀지는 정해지지 않았습니다.[^pep779]

### 판단 규칙 다섯 가지

1. 병목이 파싱·토크나이징·압축·암호화·집계 같은 CPU 작업이면 Rust를 씁니다.
2. 병목이 DB나 외부 API 응답 대기라면 언어는 중요하지 않습니다. Python을 그대로 씁니다.
3. 실험 속도와 라이브러리 접근성이 중요하면 Python을 씁니다.
4. 메모리, 콜드 스타트, 엣지 환경의 제약이 있으면 Rust를 씁니다.
5. 판단이 어려우면 Python으로 시작합니다. 프로파일러로 시간이 몰리는 구간을 찾아 그 부분만 PyO3로 Rust로 옮깁니다.

### ML에서는 이렇게 나눕니다

| 단계 | 권장 |
| --- | --- |
| 데이터 탐색과 실험 | Python(Jupyter, pandas) |
| 모델 학습과 파인튜닝 | Python(PyTorch) |
| 모델 변환과 양자화 | Python 또는 Rust 도구 |
| 지연이 짧고 동시 요청이 많은 추론 서빙 | Rust(candle, ort, tract) |
| 대용량 피처 파이프라인 | Rust(Polars, DataFusion) 또는 Python에서 Polars 사용 |
| 오케스트레이션 | Python |

Are We Learning Yet도 같은 방향으로 정리합니다. 이 사이트는 학습이 생태계가 이미 있는 곳에 남는다는 커뮤니티의 결론을 소개하면서 Rust가 제공하는 것은 Python 런타임이 들어 있지 않은 학습 바이너리라고 설명합니다.[^awl]

## 9. AWS 데이터 파이프라인에서는 어디에 쓸까요

| 시나리오 | 적합도 | 스택 | 살펴볼 점 |
| --- | --- | --- | --- |
| Lambda API·이벤트 핸들러 | 높음 | lambda_runtime, cargo-lambda | 인터프리터 없이 실행 파일로 동작합니다. 콜드 스타트와 실행 시간은 직접 재야 합니다. |
| S3 데이터 변환(Parquet·Delta Lake·Iceberg) | 높음 | arrow-rs, parquet, delta-rs, iceberg-rust | 메모리가 빠듯한 컨테이너에서 유리합니다. |
| 단일 노드 ETL·쿼리 엔진 | 높음 | Polars, DataFusion | 한 대로 처리할 수 있는 크기라면 Spark 클러스터 없이 처리합니다. |
| 고처리량 API·게이트웨이 | 높음 | axum, tokio, sqlx | p99 지연과 인스턴스 수를 줄이는 데 목적을 둡니다. |
| 스트림 처리 | 중간~높음 | tokio, rdkafka | rdkafka는 C 라이브러리 librdkafka의 래퍼입니다. 생태계는 Java 쪽보다 얇습니다. |
| Glue·EMR 잡 대체 | 중간 | DataFusion | 카탈로그·권한·팀 작업 방식과 통합하는 비용을 따져야 합니다. |
| BI·분석 대시보드 로직 | 낮음 | 해당 없음 | Python과 SQL을 유지합니다. |
| 모델 학습 파이프라인 | 낮음 | 해당 없음 | SageMaker와 PyTorch를 유지합니다. |

Lambda의 비용을 따질 때는 함수 메모리 설정의 최솟값이 128MB라는 점을 기억해야 합니다. 프로세스가 실제로 그보다 훨씬 적은 메모리를 써도 128MB 아래로는 설정할 수 없습니다.[^lambda-memory] 비용 효과는 기존 함수의 메모리 설정과 실행 시간을 기준으로 직접 계산해야 합니다. AWS의 정식 출시 발표문과 Lambda Rust 문서에는 콜드 스타트나 메모리 사용량 수치가 없습니다.[^lambda-rust]

데이터 조직에서 Rust를 쓸 때는 플랫폼 전체를 바꾸기보다 다음 네 곳부터 적용하는 것이 효율적입니다.

- Lambda 핸들러
- 파티션 단위 데이터 변환기
- 스키마와 데이터 계약을 확인하는 검증기
- 팀 내부용 CLI

코드 분량이 적어서 옮기는 부담이 작고 자주 실행되거나 실패했을 때 비용이 큰 곳들입니다.

## 10. 4주 동안 어떻게 익힐까요

| 주차 | 목표 | 산출물 |
| --- | --- | --- |
| 1주 | 문법과 도구에 익숙해지기 | Cargo 프로젝트 세 개(CLI, axum API, 파서)를 만들고 `cargo clippy`·`cargo fmt`·`cargo audit`을 습관으로 만듭니다. |
| 2주 | 타입 설계 | 기존 스크립트 하나를 newtype, `enum` 상태, `Result` 오류 설계로 다시 씁니다. |
| 3주 | AI와 협업하는 순서 | 규칙 파일을 쓰고, 테스트 작성 → 구현 → `cargo clippy` 순서로 기능 두 개를 완성합니다. |
| 4주 | 한 부분을 Rust로 옮기기 | Python 서비스의 핫패스 하나를 PyO3 확장이나 별도 프로세스(사이드카, 본 서비스 옆에서 함께 도는 보조 프로세스)로 옮기고 전후를 벤치마크합니다. |

팀에 도입할 때는 다음 항목을 미리 정합니다.

- 빌드와 테스트에 쓸 시간 예산. `cargo build --timings`로 crate별 컴파일 시간을 볼 수 있습니다.[^cargo-commands]
- `#![deny(clippy::unwrap_used)]` 같은 린트 정책
- 오류 타입 규칙(`thiserror`와 `anyhow`를 어디에 쓸지)
- 의존성 승인 절차(`cargo audit`, 라이선스 확인)
- AI가 만든 코드의 리뷰 규칙(diff 크기, 설명 요구, 보안 점검 항목)
- `unsafe`를 쓸 때의 리뷰어 지정과 Miri 실행
- 트레이싱과 메트릭의 표준 템플릿

## 정리

GoF 패턴 가운데 상당수는 언어 기능으로 흡수됐지만 변경 축을 나누고 추상에 의존하고 작은 부품을 조합한다는 원리는 남아 있습니다. Rust에서는 그 원리를 타입으로 표현합니다. newtype과 `enum`으로 잘못된 값을 만들 수 없게 하고, typestate로 잘못된 순서를 막고, 채널과 RAII로 공유 상태와 자원 해제를 다룹니다.

AI가 만든 코드에서는 컴파일러가 타입 불일치와 `match` 누락을 걸러 주고 `unsafe`를 쓰지 않은 코드에서는 소유권 위반과 데이터 레이스도 걸러 줍니다. 불필요한 `clone()`, `unwrap()`, 과한 추상화, 의존성 증가, 보안 모델은 걸러 주지 않습니다. 자기 프로젝트에서는 다음을 확인해 보면 됩니다.

- 상태와 ID를 문자열이나 정수 그대로 쓰는 곳이 있는가
- `Box<dyn Trait>`으로 만든 구조 가운데 `enum`으로 충분한 것이 있는가
- `unwrap_used`·`expect_used` 린트와 오류 타입 규칙이 정해져 있는가
- 에이전트가 읽는 규칙 파일에 빌드·테스트 명령과 금지 사항이 적혀 있는가
- 병목이 CPU 작업인지 DB·외부 API 대기인지 프로파일러로 확인했는가

성능 수치는 측정 조건에 따라 크게 달라지고 보안 통과율은 모델과 버전에 따라 달라집니다. 결정하기 전에 자기 워크로드와 지금 쓰는 모델로 다시 확인해야 합니다.

## 참고 자료

[^gof]: Erich Gamma·Richard Helm·Ralph Johnson·John Vlissides, *Design Patterns: Elements of Reusable Object-Oriented Software*, Addison-Wesley, 1994. 23개 패턴의 의도와 C++·Smalltalk 예제.
[^norvig]: Peter Norvig, [Design Patterns in Dynamic Languages](https://norvig.com/design-patterns/). 1996년 5월 5일 발표, 슬라이드 9~10의 “16 of 23 patterns” 분류.
[^oncelock]: [Rust 표준 라이브러리 — `std::sync::OnceLock`](https://doc.rust-lang.org/std/sync/struct.OnceLock.html). Rust 1.70.0에서 안정화.
[^patterns-intro]: [Rust Design Patterns — Introduction](https://rust-unofficial.github.io/patterns/intro.html), [저장소](https://github.com/rust-unofficial/patterns). Rust의 패턴이 객체지향 언어와 다른 이유, 이디엄의 정의.
[^patterns-builder]: [Rust Design Patterns — Builder](https://rust-unofficial.github.io/patterns/patterns/creational/builder.html). 값으로 주고받는 방식과 가변 참조 방식의 비교.
[^patterns-newtype]: [Rust Design Patterns — Newtype](https://rust-unofficial.github.io/patterns/patterns/behavioural/newtype.html).
[^patterns-visitor]: [Rust Design Patterns — Visitor](https://rust-unofficial.github.io/patterns/patterns/behavioural/visitor.html). 순회와 연산의 분리, 상태를 가진 방문자.
[^patterns-raii]: [Rust Design Patterns — RAII with guards](https://rust-unofficial.github.io/patterns/patterns/behavioural/RAII.html).
[^patterns-borrowed]: [Rust Design Patterns — Use borrowed types for arguments](https://rust-unofficial.github.io/patterns/idioms/coercion-arguments.html).
[^patterns-clone]: [Rust Design Patterns — Clone to satisfy the borrow checker](https://rust-unofficial.github.io/patterns/anti_patterns/borrow_clone.html).
[^patterns-deref]: [Rust Design Patterns — Deref polymorphism](https://rust-unofficial.github.io/patterns/anti_patterns/deref.html).
[^parse]: Alexis King, [Parse, don’t validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/). 2019년 11월 5일.
[^wadler]: Philip Wadler, [The Expression Problem](https://homepages.inf.ed.ac.uk/wadler/papers/expression/expression.txt). 1998년 11월 12일 메일링 리스트 글.
[^ardan]: Ardan Labs, [Writing Better Rust with AI Coding Agents: What the Compiler Can’t Catch](https://www.ardanlabs.com/news/2026/writing-better-rust-with-ai-coding-agents-what-the-compiler-cant-catch/). 2026년 11월 18일. Herbert Wolverson의 발표를 정리한 글.
[^e0004]: [Rust 오류 코드 E0004](https://doc.rust-lang.org/error_codes/E0004.html). `match`가 모든 경우를 다루지 않을 때의 컴파일 오류.
[^book-generics]: [The Rust Programming Language — Performance of Code Using Generics](https://doc.rust-lang.org/book/ch10-01-syntax.html#performance-of-code-using-generics). 단형화.
[^book-dyn]: [The Rust Programming Language — Using Trait Objects](https://doc.rust-lang.org/book/ch18-02-trait-objects.html). 정적 디스패치와 동적 디스패치의 차이.
[^ref-vtable]: [The Rust Reference — Trait objects](https://doc.rust-lang.org/reference/types/trait-object.html). 가상 메서드 테이블.
[^phantom]: [Rust 표준 라이브러리 — `std::marker::PhantomData`](https://doc.rust-lang.org/std/marker/struct.PhantomData.html).
[^tokio-broadcast]: [tokio::sync::broadcast](https://docs.rs/tokio/latest/tokio/sync/broadcast/index.html). 용량, `Lagged`·`Closed` 오류의 의미.
[^sqlx-tx]: [sqlx::Transaction](https://docs.rs/sqlx/latest/sqlx/struct.Transaction.html). 커밋하지 않고 스코프를 벗어나면 롤백.
[^api-flex]: [Rust API Guidelines — Flexibility](https://rust-lang.github.io/api-guidelines/flexibility.html). C-CALLER-CONTROL, C-GENERIC.
[^api-sealed]: [Rust API Guidelines — Future proofing](https://rust-lang.github.io/api-guidelines/future-proofing.html#c-sealed). C-SEALED.
[^thiserror]: [thiserror](https://github.com/dtolnay/thiserror). 라이브러리 성격의 코드와 애플리케이션 성격의 코드에 대한 안내.
[^anyhow]: [anyhow](https://github.com/dtolnay/anyhow).
[^clippy-unwrap]: [Clippy Lints](https://rust-lang.github.io/rust-clippy/master/index.html#unwrap_used). `unwrap_used`·`expect_used`는 restriction 그룹이고 기본으로 꺼져 있습니다.
[^cargo-tree]: [The Cargo Book — cargo tree](https://doc.rust-lang.org/cargo/commands/cargo-tree.html). `--duplicates` 옵션.
[^cargo-commands]: [The Cargo Book — Build Commands](https://doc.rust-lang.org/cargo/commands/build-commands.html), [cargo build](https://doc.rust-lang.org/cargo/commands/cargo-build.html). `--timings` 옵션.
[^cargo-audit]: [RustSec — cargo-audit](https://github.com/rustsec/rustsec/tree/main/cargo-audit). RustSec Advisory Database로 의존성의 취약점을 검사하는 별도 설치 도구.
[^miri]: [Miri](https://github.com/rust-lang/miri). 정의되지 않은 동작을 탐지하는 도구.
[^veracode]: Veracode, [2026 GenAI Code Security Report 소개 글](https://www.veracode.com/blog/2026-genai-code-security-report-ai-risk/)(2026년 7월 28일), [보고서 안내 페이지](https://www.veracode.com/resources/analyst-reports/2026-genai-code-security-report/). 작업 수와 모델 수는 안내 페이지 기준.
[^gitlab]: GitLab, [AI Accountability Report 보도자료](https://ir.gitlab.com/news/news-details/2026/GitLab-Research-Reveals-Organizations-Are-Generating-AI-Code-Faster-Than-They-Can-Control-It/default.aspx). 2026년 6월 23일. The Harris Poll 조사, 1,528명.
[^smartbear]: SmartBear, [Best Practices for Peer Code Review](https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/). Cisco Systems 개발팀 대상 연구.
[^proptest]: [proptest](https://docs.rs/proptest/latest/proptest/). Rust의 속성 기반 테스트 crate.
[^agents-md]: [AGENTS.md](https://agents.md/). 코딩 에이전트용 지침 파일 형식.
[^claude-md]: [Claude Code 문서 — 메모리와 CLAUDE.md](https://code.claude.com/docs/en/memory).
[^cursor-rules]: [Cursor 문서 — Rules](https://cursor.com/docs/context/rules).
[^book-refs]: [The Rust Programming Language — References and Borrowing](https://doc.rust-lang.org/book/ch04-02-references-and-borrowing.html). 댕글링 참조 방지.
[^nomicon-races]: [The Rustonomicon — Data Races and Race Conditions](https://doc.rust-lang.org/nomicon/races.html).
[^must-use]: [Rust 표준 라이브러리 — `std::result`](https://doc.rust-lang.org/std/result/index.html), [rustc 린트 `unused_must_use`](https://doc.rust-lang.org/rustc/lints/listing/warn-by-default.html#unused-must-use).
[^book-overflow]: [The Rust Programming Language — Integer Overflow](https://doc.rust-lang.org/book/ch03-02-data-types.html). 디버그 빌드의 패닉과 릴리스 빌드의 래핑.
[^encore]: Encore, [Axum vs Actix Web in 2026](https://encore.dev/articles/axum-vs-actix-web). 2026년 11월 5일 갱신.
[^crates-axum]: crates.io의 [axum](https://crates.io/crates/axum), [actix-web](https://crates.io/crates/actix-web). 최근 90일 다운로드 수(2026-11-28 조회).
[^ripgrep]: [ripgrep](https://github.com/BurntSushi/ripgrep), [fd](https://github.com/sharkdp/fd), [bat](https://github.com/sharkdp/bat).
[^uv]: [uv](https://github.com/astral-sh/uv). Rust로 작성한 Python 패키지·프로젝트 관리자.
[^ruff]: [Ruff](https://github.com/astral-sh/ruff). Rust로 작성한 Python 린터·포매터.
[^pingora]: Cloudflare, [How we built Pingora, the proxy that connects Cloudflare to the Internet](https://blog.cloudflare.com/how-we-built-pingora-the-proxy-that-connects-cloudflare-to-the-internet/). 2022년 9월 14일.
[^quiche]: [Cloudflare quiche](https://github.com/cloudflare/quiche).
[^firecracker]: [Firecracker](https://firecracker-microvm.github.io/).
[^s2n-quic]: [s2n-quic](https://github.com/aws/s2n-quic).
[^ort]: [ort](https://github.com/pykeio/ort). ONNX Runtime의 Rust 래퍼. 버전은 crates.io 기준(2026-11-28 조회).
[^awl]: [Are We Learning Yet — Deep Learning](https://www.arewelearningyet.com/deep-learning/). crate 데이터 갱신일 2026년 11월 23일.
[^tauri2]: [Tauri 2.0 Stable Release](https://v2.tauri.app/blog/tauri-20/). 2024년 10월 2일.
[^blockchain]: [Agave](https://github.com/anza-xyz/agave), [Firedancer](https://github.com/firedancer-io/firedancer), [Polkadot SDK](https://github.com/paritytech/polkadot-sdk), [reth](https://github.com/paradigmxyz/reth).
[^lambda-rust]: AWS, [AWS Lambda adds support for Rust](https://aws.amazon.com/about-aws/whats-new/2025/11/aws-lambda-rust/)(2025년 11월 14일), [Building Lambda functions with Rust](https://docs.aws.amazon.com/lambda/latest/dg/lambda-rust.html).
[^lambda-memory]: [AWS Lambda — Configure Lambda function memory](https://docs.aws.amazon.com/lambda/latest/dg/configuration-memory.html). 128MB~10,240MB.
[^pyo3]: [PyO3 사용자 가이드](https://pyo3.rs/), [maturin](https://www.maturin.rs/).
[^arrow]: [Apache Arrow](https://arrow.apache.org/). 언어 독립적인 컬럼형 메모리 형식과 zero-copy 읽기.
[^polars]: [Polars](https://github.com/pola-rs/polars).
[^pydantic]: [Pydantic 문서](https://pydantic.dev/docs/validation/latest/get-started/). 핵심 검증 로직을 Rust로 작성.
[^tokenizers]: [Hugging Face Tokenizers](https://github.com/huggingface/tokenizers).
[^rustify]: Rustify, [Rust vs Python Speed 2026](https://rustify.rs/articles/rust-vs-python-performance-2026). 2026년 3월 9일 게시, 2026년 11월 27일 갱신.
[^pep779]: [PEP 779 — Criteria for supported status for free-threaded Python](https://peps.python.org/pep-0779/), [What’s New In Python 3.14](https://docs.python.org/3.14/whatsnew/3.14.html).
