#!/usr/bin/env python3
"""archify 산출물 HTML 에서 다이어그램 SVG 만 떼어내 _includes/diagrams/ 에 넣는다.

사용법: python3 _tools/extract_svg.py <archify.html> <이름>
        → _includes/diagrams/<이름>.svg

_includes/diagrams/README.md 에 적어 둔 세 가지 처리를 자동화한다. 손으로 하면
버전이 올라가 새 id 나 새 영어 문자열이 생겼을 때 빠뜨린다.
"""
import re
import sys
import pathlib

# 렌더러가 찍는 영어 UI 문자열. meta.locale 이 en·zh-CN 만 지원해 사양으로는 못 바꾼다.
UI_STRINGS = {'>Legend<': '>범례<'}


def extract(html_path, name):
    src = pathlib.Path(html_path).read_text(encoding='utf-8')
    # 뷰어 아이콘 SVG 가 여러 개 섞여 있다. 가장 큰 것이 다이어그램이다.
    svgs = re.findall(r'<svg[^>]*>.*?</svg>', src, re.S)
    if not svgs:
        raise SystemExit(f'★ {html_path} 에 <svg> 가 없다')
    svg = max(svgs, key=len)

    # 고정 id(arrowhead·grid·node-*)는 한 페이지에 다이어그램이 둘 이상 오면 충돌한다
    ids = sorted(set(re.findall(r'\sid="([^"]+)"', svg)))
    for i in ids:
        svg = svg.replace(f'id="{i}"', f'id="{name}-{i}"')
        svg = svg.replace(f'url(#{i})', f'url(#{name}-{i})')
        svg = svg.replace(f'href="#{i}"', f'href="#{name}-{i}"')
    # aria-labelledby·describedby 는 공백으로 나뉜 id 목록이라 위 치환에 안 걸린다 — 바꾸지 않으면
    # 화면 낭독기가 제목·설명을 찾지 못한다
    idset = set(ids)
    svg = re.sub(r'(aria-(?:labelledby|describedby))="([^"]+)"',
                 lambda m: m.group(1) + '="' + ' '.join(f'{name}-{t}' if t in idset else t
                                                         for t in m.group(2).split()) + '"', svg)

    # 루트에 박힌 글꼴을 지워 사이트 mono 를 쓰게 한다
    svg = re.sub(r'\sfont-family="[^"]*"', '', svg)

    for old, new in UI_STRINGS.items():
        svg = svg.replace(old, new)

    out = pathlib.Path('_includes/diagrams') / f'{name}.svg'
    out.write_text(svg + '\n', encoding='utf-8')

    vb = re.search(r'viewBox="([^"]+)"', svg)
    hard = re.findall(r'(?:fill|stroke)="(?:#|rgb)', svg)
    texts = [t.strip() for t in re.findall(r'>([^<>]+)</text>', svg) if t.strip()]
    left = [t for t in texts if re.search(r'[a-z]', t)]
    classes = sorted({c for a in re.findall(r'class="([^"]+)"', svg) for c in a.split()})

    print(f'  {out}  {len(svg) / 1024:.1f} KB · viewBox {vb.group(1) if vb else "?"}')
    print(f'    id {len(ids)}개에 {name}- 접두어 · 하드코딩 색 {len(hard)}건')
    if left:
        print(f'    ★ 소문자 영어 텍스트 남음: {left}')
    # main.css 에 정의가 없는 클래스는 기본 검정으로 칠해진다
    css = pathlib.Path('assets/css/main.css').read_text(encoding='utf-8')
    miss = [c for c in classes
            if f'.diagram svg .{c} ' not in css and f'.diagram svg .{c},' not in css
            and f' .{c} {{' not in css]
    if miss:
        print(f'    ★ main.css 에 정의 없는 클래스: {miss}')
    return out


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    extract(sys.argv[1], sys.argv[2])
