#!/usr/bin/env python3
"""다이어그램을 다시 렌더해 _includes/diagrams/<이름>.svg 를 만든다.

  python3 _tools/render_diagrams.py <이름>...      (예: python3 _tools/render_diagrams.py login-flow xa-architecture)

그림별 설정은 _includes/diagrams/render.json 에 둔다. 없는 그림은 설치본 기본값으로 렌더한다.
  archify  그 그림을 그린 archify 버전("2.17"). 없으면 설치본. 버전마다 글자 크기 규칙이 달라,
           옛 버전으로 그린 그림을 설치본으로 다시 그리면 글자 크기가 바뀐다.
  pitch    workflow 열 간격(기본 120)·dataflow 단계 간격(기본 215)
  box      sequence 참가자 상자 폭. spread 는 viewBox 폭에 맞춰 상자를 키우는데, 이 값으로 고정하면
           상자는 그대로 두고 열 간격만 벌어진다.

세 값은 archify 가 상수나 viewBox 로 정해 사양으로는 못 바꾼다. 그래서 버전별로 임시 폴더에 복사해
환경 변수로 받게 고친 사본으로 렌더한다. 끝나면 node _tools/center_diagrams.mjs 로 좌우 여백을 맞춘다.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / '_tools'))
from extract_svg import extract

SOURCES = {
    None: Path(os.environ.get('ARCHIFY_SRC', Path.home() / '.claude/skills/archify')),
    '2.17': Path(os.environ.get('ARCHIFY_217_SRC', Path.home() / '.claude/skill-backups/archify-2.17.0-dev.1')),
}
CHROME = os.environ.get('ARCHIFY_CHROME', '/Applications/ego lite.app/Contents/MacOS/ego lite')
KNOBS = {'pitch': ('ARCHIFY_WF_PITCH', 'ARCHIFY_DF_GAP'), 'box': ('ARCHIFY_SEQ_BOX',)}
DF_GAP = '(Number(process.env.ARCHIFY_DF_GAP) || 215)'
# (파일 glob, [(정규식, 바꿀 문자열)...]). 버전마다 후보 중 정확히 한 곳에 걸려야 한다.
PATCHES = [
    ('renderers/workflow/*.mjs', [
        (r'const baselinePitch = 120;', 'const baselinePitch = Number(process.env.ARCHIFY_WF_PITCH) || 120;'),
    ]),
    ('renderers/dataflow/*.mjs', [
        (r'leftX: 100,(\s+)colGap: 215,(\s+)stageW: 168,',
         rf'leftX: Math.max(100, ({DF_GAP} - 47) / 2 + 16),\1colGap: {DF_GAP},\2stageW: {DF_GAP} - 47,'),
    ]),
    ('renderers/sequence/*.mjs', [
        # 3.x: 상자 폭과 열 간격을 함께 내는 함수의 기본 폭
        (r'function spreadColumnGeometry\(canvasWidth, width = spreadParticipantWidth\(canvasWidth\)\)',
         ('function spreadColumnGeometry(canvasWidth, width = Number(process.env.ARCHIFY_SEQ_BOX)'
          ' || spreadParticipantWidth(canvasWidth))')),
        # 2.17: 열 간격은 이 폭을 받아 viewBox 에서 계산한다
        (r"const participantW = (columnFit === 'spread'\n\s+\? [^\n]+\n\s+: 86);",
         r'const participantW = Number(process.env.ARCHIFY_SEQ_BOX) || (\1);'),
    ]),
]


def engine(version: str | None) -> Path:
    """간격을 환경 변수로 받게 고친 archify 사본. 없거나 원본·패치가 바뀌었으면 새로 만든다."""
    src = SOURCES[version]
    if not (src / 'package.json').exists():
        sys.exit(f'★ archify {version or "설치본"} 이 {src} 에 없다')
    dst = Path(os.environ.get('ARCHIFY_WIDE_DIR', '/tmp')) / f'archify-wide-{version or "installed"}'
    stamp = hashlib.sha256((src / 'package.json').read_bytes() + repr(PATCHES).encode()).hexdigest()
    if (dst / '.patched-from').exists() and (dst / '.patched-from').read_text() == stamp:
        return dst
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, symlinks=True)
    for where, candidates in PATCHES:
        hits = [(f, old, new) for f in sorted(dst.glob(where)) for old, new in candidates
                for _ in re.finditer(old, f.read_text())]
        if len(hits) != 1:
            shutil.rmtree(dst)
            sys.exit(f'★ {src} {where}: 고칠 곳이 {len(hits)}곳이다(1곳이어야 한다).'
                     ' archify 코드가 바뀌었으니 PATCHES 를 새 코드에 맞춘다')
        f, old, new = hits[0]
        f.write_text(re.sub(old, new, f.read_text()))
    (dst / '.patched-from').write_text(stamp)
    return dst


def check_settings(name: str, entry: dict) -> dict:
    unknown = set(entry) - {'archify', *KNOBS}
    if unknown or entry.get('archify') not in SOURCES or not all(
            isinstance(entry[k], (int, float)) and entry[k] > 0 for k in KNOBS if k in entry):
        sys.exit(f'★ render.json "{name}": {entry} — archify 는 "2.17" 또는 생략, pitch·box 는 양수다')
    return entry


def deliver(kind: str, spec: dict, entry: dict, name: str) -> tuple[dict, Path]:
    """사양을 렌더해 (archify deliver 리포트, 출력 HTML) 을 돌려준다."""
    out = Path('_workspace/diagrams') / f'{name}.html'
    (ROOT / out).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / out).unlink(missing_ok=True)
    # 옛 사양에는 meta.output 이 없는데 3.x 는 필수로 요구한다 — 사양은 두고 임시 사본에 넣는다
    tmp_spec = out.parent / f'{name}.render.{kind}.json'
    (ROOT / tmp_spec).write_text(json.dumps({**spec, 'meta': {**spec['meta'], 'output': str(out)}},
                                            ensure_ascii=False))
    env = {k: v for k, v in os.environ.items() if k not in {e for es in KNOBS.values() for e in es}}
    env['ARCHIFY_CHROME'] = CHROME
    for knob, names in KNOBS.items():
        if knob in entry:
            env.update({e: str(entry[knob]) for e in names})
    cli = engine(entry.get('archify')) / 'bin/archify.mjs'
    r = subprocess.run(['node', str(cli), 'deliver', kind, str(tmp_spec), str(out), '--quality', 'showcase', '--json'],
                       capture_output=True, text=True, env=env, cwd=ROOT, check=False)
    try:
        report = json.loads(r.stdout)
    except json.JSONDecodeError:
        report = {'ok': False, 'diagnostics': [{'code': 'cli', 'message': (r.stderr or r.stdout)[-400:]}]}
    return report, ROOT / out


def sizes(svg: str) -> tuple[list, list]:
    """글자 크기 집합과 노드 상자 (폭, 높이) 목록 — 간격만 바꿔 다시 그렸다면 그대로여야 한다."""
    boxes = [re.search(r'<rect[^>]*\swidth="([\d.]+)"[^>]*\sheight="([\d.]+)"', g)
             for g in re.findall(r'<g[^>]*data-node-id="[^"]*"[^>]*>(.*?)</g>', svg, re.DOTALL)]
    return sorted(set(re.findall(r'font-size="([\d.]+)"', svg))), sorted(m.groups() for m in boxes if m)


def diagnostics(report: dict) -> list[str]:
    found = report.get('diagnostics') or report.get('validation', {}).get('diagnostics') or []
    return [f"{d.get('code')} {d.get('message', '')[:240]}" for d in found]


def main(names: list[str]) -> None:
    if not names:
        sys.exit(__doc__)
    os.chdir(ROOT)  # extract 가 _includes/·assets/ 를 상대 경로로 쓴다
    settings = json.loads(Path('_includes/diagrams/render.json').read_text())
    failed = []
    for name in names:
        specs = sorted(Path('_includes/diagrams').glob(f'{name}.*.json'))
        if len(specs) != 1:
            sys.exit(f'★ {name}: 사양 파일이 {len(specs)}개다')
        kind = specs[0].name.split('.')[-2]
        report, out = deliver(kind, json.loads(specs[0].read_text()),
                              check_settings(name, settings.get(name, {})), name)
        for line in diagnostics(report):
            print('   ', line)
        if not report.get('ok') or not out.exists():
            failed.append(name)
            print(f'★ {name}: deliver 실패')
            continue
        svg_path = Path('_includes/diagrams') / f'{name}.svg'
        before = sizes(svg_path.read_text()) if svg_path.exists() else None
        extract(out, name)
        if before and sizes(svg_path.read_text()) != before:
            print('    ★ 글자·상자 크기가 이전 SVG 와 다르다 — 내용을 고친 게 아니면 render.json 의 archify·간격을 확인한다')
    if failed:
        sys.exit(f'★ 실패 {len(failed)}개: {" ".join(failed)}')


if __name__ == '__main__':
    main(sys.argv[1:])
