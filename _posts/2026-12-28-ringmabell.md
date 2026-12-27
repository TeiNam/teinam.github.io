---
date: 2026-12-28 01:33:49 +0900
title: "노래에서 좋아하는 부분만 잘라 아이폰 벨소리로 만드는 맥 앱 ‘RingMaBell’"
category: products
subcategory: 데스크톱 앱
excerpt: "노래에서 원하는 구간을 잘라 아이폰 벨소리(.m4r)로 저장하는 macOS 앱 RingMaBell을 소개합니다. 파형을 보며 구간을 고르고 페이드를 넣어 미리 듣는 방법, 만든 벨소리를 아이폰에 옮기고 설정하는 순서, 설치할 때 나오는 경고를 푸는 법을 2.0.0 기준으로 정리합니다."
last_modified_at: 2026-12-28
permalink: /products/:title/
thumbnail: /assets/img/ringmabell/demo-poster.webp
image: /assets/img/og/ringmabell.png
---

아이폰 벨소리를 좋아하는 노래로 바꾸려면 손이 많이 갑니다. 원하는 부분을 자르고, 형식을 바꾸고, 확장자를 `.m4r`로 고쳐야 합니다. RingMaBell은 이 과정을 창 하나에서 끝내는 작은 macOS 앱입니다. 노래를 끌어다 놓고 구간을 고른 뒤, 들어 보고 저장하면 됩니다.

코드는 [GitHub](https://github.com/TeiNam/RingMaBell)에 공개했습니다. 이 글은 2.0.0을 기준으로 합니다. macOS 15 이상을 쓰는 Apple Silicon 맥(M1 이상)에서 동작하고 Intel 맥은 지원하지 않습니다.

<video class="post-video" src="/assets/img/ringmabell/demo.mp4" poster="/assets/img/ringmabell/demo-poster.webp" width="800" height="572" autoplay muted loop playsinline controls aria-label="RingMaBell 영어 화면. 노래의 구간을 후렴으로 옮겨 22.8초로 줄이고, 페이드 인과 페이드 아웃을 켜서 미리 들은 뒤 Summer Night.m4r 파일을 만든다. 소리는 없다"></video>

영상은 영어 화면이지만, 시스템 언어가 한국어면 앱도 한국어로 나옵니다.

<aside class="download-banner" aria-label="RingMaBell 내려받기">
  <p class="download-banner-title"><strong>RingMaBell 내려받기</strong></p>
  <div class="download-banner-group">
    <p class="download-banner-label">macOS 앱 · v2.0.0</p>
    <div class="download-banner-links">
      <a class="btn-ghost" href="https://github.com/TeiNam/RingMaBell/releases/download/v2.0.0/RingMaBell-2.0.0.dmg">macOS 15+ · Apple Silicon (.dmg)</a>
    </div>
  </div>
  <p class="download-banner-note"><a href="https://github.com/TeiNam/RingMaBell/releases">모든 버전 보기</a> · Apple 공증을 받지 않아 처음 실행할 때 경고가 나옵니다. <a href="#설치">설치</a> 절을 참고하세요</p>
</aside>

## 무엇이 편한가요

- **좋은 부분이 눈에 보입니다.** 곡 전체의 음량을 파형으로 그려 줍니다. 후렴에서 소리가 커지는 곡이라면 위치를 찾기 쉽고, 파형을 클릭하면 그 위치로 이동합니다.
- **대충 잡고 정확히 맞춥니다.** 노란 손잡이를 끌어 구간을 잡고, 시작과 끝을 0.1초 단위로 입력해 다듬습니다. 구간의 길이를 그대로 두고 위치만 옮길 수도 있습니다.
- **길이를 신경 쓰지 않아도 됩니다.** 손잡이는 40초에서 멈추고, 더 긴 구간을 입력하면 만들기 전에 알려 줍니다.
- **만들기 전에 들어 봅니다.** 소리가 서서히 커지고 작아지는 페이드까지 미리듣기에 반영됩니다.
- **음악이 맥 밖으로 나가지 않습니다.** 앱에 네트워크 코드가 없고 원본 파일도 바꾸지 않습니다.

`mp3`, `m4a`, `wav`, `aiff`처럼 macOS가 재생할 수 있는 오디오 파일을 엽니다.

## 벨소리 만들고 아이폰에 넣기

{% include diagram.html src="ringmabell-flow.svg" caption="맥에서 벨소리를 만들고, Finder로 아이폰에 옮긴 뒤 설정에서 고릅니다" %}

1. 노래 파일을 창에 끌어다 놓습니다. `⌘O`로 열어도 됩니다.
2. 노란 손잡이를 끌어 구간을 고릅니다. 노래를 듣다가 **현재 위치**를 누르면 그 순간이 시작이나 끝으로 들어갑니다.
3. 필요하면 **페이드 인**과 **페이드 아웃**을 켜고 **구간 미리듣기**로 들어 봅니다. 페이드는 각각 최대 2초입니다.
4. **벨소리 만들기**를 누릅니다. 만들어진 파일 아이콘을 Finder로 끌어내거나 **저장…**을 누릅니다.
5. 아이폰을 맥에 연결하고 Finder 사이드바에서 아이폰을 고른 뒤, 그 창에 `.m4r` 파일을 놓습니다.
6. 아이폰의 **설정 › 사운드 및 햅틱 › 벨소리**에서 새 벨소리를 고릅니다.

## 설치

1. 위에서 받은 `.dmg` 파일을 열고 `RingMaBell`을 `Applications`로 끌어다 놓습니다.
2. 응용 프로그램 폴더에서 RingMaBell을 엽니다. Apple 공증을 받지 않은 앱이라 처음에는 macOS가 막습니다.
3. 경고창을 닫고 **시스템 설정 › 개인정보 보호 및 보안** 아래쪽에서 **그래도 열기**를 누릅니다.

직접 빌드하면 이 경고 없이 열립니다. Xcode 전체는 필요 없고, Swift 6.2 이상이 든 Xcode Command Line Tools만 있으면 됩니다.

```bash
git clone https://github.com/TeiNam/RingMaBell.git
cd RingMaBell
./build.sh
open build/RingMaBell.app
```

## 라이선스

CC BY-NC-SA 4.0을 따릅니다. 비상업적으로 자유롭게 쓰고 고칠 수 있습니다. 앱이나 고친 버전을 다른 사람에게 공유할 때는 출처를 밝혀야 하고, 고친 버전에는 같은 라이선스를 붙여야 합니다. 벨소리로 만들 노래의 저작권은 별개이므로, 이 앱은 내가 가진 음원으로 벨소리를 만들어 개인적으로 쓰는 용도에 맞습니다.

## 생각: 쓰던 앱의 지원이 끝난다고 해서 새로 만들었습니다

벨소리를 만들 때 쓰던 맥 앱이 따로 있었습니다. 그런데 더 이상 업데이트가 나오지 않았고, 다음 macOS 버전에서는 지원이 끝난다고 했습니다. 그럴 바에는 그냥 제가 새로 만들기로 했습니다.
