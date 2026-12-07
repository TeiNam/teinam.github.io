// 다이어그램 SVG 의 좌우 여백을 맞춘다. 크기(viewBox 폭)는 그대로 두고 viewBox x 만 옮긴다.
//
//   node _tools/center_diagrams.mjs [base-url]      (기본 http://127.0.0.1:4123, jekyll serve 가 떠 있어야 한다)
//
// 옛 archify 렌더는 캔버스를 그림보다 넓게 잡아 그림이 왼쪽에 몰린다. 다시 렌더하면 캔버스가 줄어
// 크기가 바뀌므로, 실제 페이지에서 그림의 bbox 를 재서 남는 여백을 좌우에 반씩 나눈다.
// 배경 격자 rect(width="100%")는 옮긴 viewBox 에 맞춰 x 를 같이 옮긴다. 다시 실행해도 결과가 같다.
// 재렌더(extract_svg.py) 뒤에는 이 스크립트를 한 번 더 돌린다.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, existsSync, writeFileSync, rmSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const BIN = process.env.CHROME_BIN || '/Applications/ego lite.app/Contents/MacOS/ego lite';
const BASE = process.argv[2] || 'http://127.0.0.1:4123';
const DIAGRAMS = '_includes/diagrams';
const TOLERANCE = 4; // 이보다 작은 좌우 차는 반올림 오차로 본다

// _site 에서 다이어그램이 있는 페이지 경로를 모은다
function pagesWithDiagrams(dir = '_site', prefix = '') {
  const out = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) out.push(...pagesWithDiagrams(p, `${prefix}/${e.name}`));
    else if (e.name === 'index.html' && readFileSync(p, 'utf8').includes('class="diagram"')) out.push(`${prefix}/`);
  }
  return out;
}

// 각 다이어그램의 viewBox 와 실제 그림(배경 격자 제외)의 좌우 여백을 사용자 좌표로 잰다
const MEASURE = `[...document.querySelectorAll('.diagram-canvas > svg')].map(s => {
  const vb = s.viewBox.baseVal; let x0 = Infinity, x1 = -Infinity;
  const toRoot = s.getCTM().inverse();
  for (const el of s.querySelectorAll('rect,path,line,polyline,polygon,text,circle,ellipse')) {
    if (el.closest('defs,marker,pattern') || el.getAttribute('width') === '100%') continue;
    const b = el.getBBox(); if (!b.width && !b.height) continue;
    const m = toRoot.multiply(el.getCTM());
    for (const px of [b.x, b.x + b.width]) for (const py of [b.y, b.y + b.height]) {
      const p = new DOMPoint(px, py).matrixTransform(m); x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x);
    }
  }
  const t = s.querySelector('title');
  return { name: (t && t.id || '').replace(/-archify-diagram-title$/, ''), left: x0 - vb.x, right: vb.x + vb.width - x1 };
})`;

async function measureAll(pages) {
  const prof = mkdtempSync(join(tmpdir(), 'center-cdp-'));
  const br = spawn(BIN, ['--headless=new', '--remote-debugging-port=0', '--disable-gpu', '--no-first-run', `--user-data-dir=${prof}`, 'about:blank'], { stdio: 'ignore' });
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  try {
    let port;
    for (let i = 0; i < 100 && !port; i++) {
      await sleep(200);
      const f = join(prof, 'DevToolsActivePort');
      if (existsSync(f)) port = readFileSync(f, 'utf8').split('\n')[0];
    }
    if (!port) throw new Error(`브라우저를 띄우지 못했다: ${BIN}`);
    const found = new Map();
    for (const path of pages) {
      const t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
      const ws = new WebSocket(t.webSocketDebuggerUrl);
      await new Promise((ok, fail) => { ws.onopen = ok; ws.onerror = fail; });
      let id = 0; const pend = new Map();
      ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); } };
      const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
      await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
      await send('Page.navigate', { url: BASE + path });
      await sleep(2000);
      const r = await send('Runtime.evaluate', { returnByValue: true, expression: MEASURE });
      if (r.result.exceptionDetails) throw new Error(`${path} 측정 실패: ${r.result.exceptionDetails.text}`);
      for (const d of r.result.result.value) if (d.name) found.set(d.name, d);
      ws.close();
    }
    return found;
  } finally {
    br.kill(); await sleep(500); rmSync(prof, { recursive: true, force: true });
  }
}

// viewBox x 를 옮겨 좌우 여백을 같게 하고, 배경 격자 rect 의 x 를 새 viewBox x 에 맞춘다
export function center(svg, left, right) {
  const shift = Math.round((left - right) / 2);
  const root = svg.match(/^<svg[^>]*\sviewBox="([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)"/);
  if (!root) throw new Error('루트 <svg> 의 viewBox 를 찾지 못했다');
  const [, x, y, w, h] = root;
  const nx = +x + shift;
  return svg
    .replace(`viewBox="${x} ${y} ${w} ${h}"`, `viewBox="${nx} ${y} ${w} ${h}"`)
    .replace(/<rect(?: x="[-\d.]+")? width="100%" height="100%"/, `<rect x="${nx}" width="100%" height="100%"`);
}

async function main() {
  const pages = pagesWithDiagrams();
  if (!pages.length) throw new Error('_site 에 다이어그램 페이지가 없다 — jekyll build 를 먼저 한다');
  const found = await measureAll(pages);
  let changed = 0;
  for (const [name, { left, right }] of found) {
    const file = join(DIAGRAMS, `${name}.svg`);
    if (!existsSync(file)) { console.warn(`  ★ ${name}: ${file} 없음, 건너뜀`); continue; }
    if (Math.abs(left - right) <= TOLERANCE) continue;
    writeFileSync(file, center(readFileSync(file, 'utf8'), left, right));
    console.log(`  ${name}: 좌 ${Math.round(left)} / 우 ${Math.round(right)} → 각 ${Math.round((left + right) / 2)}`);
    changed++;
  }
  console.log(`다이어그램 ${found.size}개 중 ${changed}개를 가운데로 옮겼다`);
}

// self-check: 오른쪽이 300 더 비면 viewBox 를 왼쪽으로 150 옮기고 격자 rect 도 따라간다
const sample = '<svg viewBox="0 0 1000 400" role="img"><rect width="100%" height="100%" fill="url(#g)" /></svg>';
const moved = center(sample, 16, 316);
console.assert(moved.includes('viewBox="-150 0 1000 400"') && moved.includes('<rect x="-150" width="100%"'), 'center() self-check 실패');
console.assert(center(moved, 166, 166) === moved, 'center() 재실행 self-check 실패');

if (process.argv[1] && process.argv[1].endsWith('center_diagrams.mjs')) await main();
