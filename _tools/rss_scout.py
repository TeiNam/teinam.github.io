#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["feedparser==6.0.14"]
# ///
"""DB 블로그 피드에서 notes 기사 후보를 모아 점수를 매긴 일일 목록을 만든다.

  uv run _tools/rss_scout.py [--no-score] [--self-test]

처음 보는 글만 _external_rss/seen.jsonl 에 쌓고, 최근 WINDOW_DAYS 일 안의 글을
`claude -p` 한 번으로 일괄 채점해 _external_rss/digest/YYYY-MM-DD.md 로 쓴다.
채점이 실패한 글은 score 가 비어 남고 다음 실행 때 다시 채점한다.
"""

import argparse
import html
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser

FEEDS = {
    "AWS Database": "https://aws.amazon.com/blogs/database/feed/",
    "DuckDB": "https://duckdb.org/feed.xml",
    "PostgreSQL": "https://www.postgresql.org/versions.rss",
    "PostgreSQL News": "https://www.postgresql.org/news.rss",
    "ClickHouse": "https://clickhouse.com/rss.xml",
    "relate": "https://relatedb.ai/blog/rss.xml",
    "MongoDB": "https://www.mongodb.com/company/blog/rss",
    "GeekNews": "https://feeds.feedburner.com/geeknews-feed",
}
WINDOW_DAYS = 14
FETCH_TIMEOUT_SEC = 30
CLAUDE_TIMEOUT_SEC = 300
SUMMARY_CHARS = 300
FOLD_AT_OR_BELOW = 2
OUT_OF_WINDOW = "창밖"  # 창 밖 글: 기록만 하고 채점·목록에서 뺀다
KINDS = ["새 릴리스", "보안", "실무", "제외"]
USER_AGENT = "Mozilla/5.0 (rss-scout)"
KST = ZoneInfo("Asia/Seoul")  # 날짜 판정·표시·로그를 Mac 시간대와 무관하게 한국 시간으로

DATA_DIR = Path(__file__).resolve().parent.parent / "_external_rss"
SEEN_PATH = DATA_DIR / "seen.jsonl"
DIGEST_DIR = DATA_DIR / "digest"

log = logging.getLogger("rss_scout")

SCORE_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "score": {"type": "integer", "minimum": 1, "maximum": 5},
                    "kind": {"type": "string", "enum": KINDS},
                    "reason": {"type": "string"},
                },
                "required": ["id", "score", "kind", "reason"],
            },
        }
    },
    "required": ["items"],
}

PROMPT = """DB 엔지니어 대상 기술 블로그의 notes(뉴스) 섹션에 실을 기사 후보를 고른다.
아래 각 글에 1~5 점수, 분류, 한국어 한 줄 이유를 매겨라.

높게: 버전 출시·GA·주요 기능 발표, 보안 취약점·패치, DB 엔지니어가 바로 써먹을 변화
낮게: 고객 사례, 웨비나·이벤트·컨퍼런스 홍보, 채용·마케팅·회사 소식
분류: 새 릴리스 / 보안 / 실무 / 제외 (기사감이 아니면 제외)

모든 id 에 대해 하나씩 답한다.

{items}"""


def strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def entry_published(entry: dict) -> str | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    return datetime(*parsed[:6], tzinfo=UTC).isoformat()


def fetch_items(source: str, url: str) -> list[dict]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SEC) as response:
        feed = feedparser.parse(response.read())
    if not feed.entries:
        raise ValueError(f"항목 없음 (bozo={feed.get('bozo_exception')})")
    return [
        {
            "id": entry.get("id") or entry.get("link"),
            "source": source,
            "title": strip_html(entry.get("title", "")),
            "link": entry.get("link", ""),
            "published": entry_published(entry),
            "summary": strip_html(entry.get("summary", ""))[:SUMMARY_CHARS],
        }
        for entry in feed.entries
        if entry.get("id") or entry.get("link")
    ]


def is_fresh(item: dict, now: datetime) -> bool:
    # 날짜가 없으면 판단할 수 없으니 놓치지 않도록 후보로 둔다
    if not item.get("published"):
        return True
    return datetime.fromisoformat(item["published"]) >= now - timedelta(days=WINDOW_DAYS)


def load_seen(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    records = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            records[record["id"]] = record
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            # 줄 하나 때문에 매일 실행이 죽지 않게 한다. 버린 글은 다음 수집 때 새 글로 다시 들어온다
            log.warning("seen.jsonl %d행을 건너뛴다: %s", number, error)
    return records


def save_seen(path: Path, seen: dict[str, dict]) -> None:
    # 재채점으로 바뀐 줄이 중복되지 않도록 통째로 다시 쓰고 교체한다
    tmp = path.with_suffix(".tmp")
    body = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in seen.values())
    with tmp.open("w", encoding="utf-8") as handle:
        handle.write(body)
        handle.flush()
        os.fsync(handle.fileno())
    tmp.replace(path)


def parse_scores(output: object, ids: set[str]) -> dict[str, dict]:
    if not isinstance(output, dict) or not isinstance(output.get("items"), list):
        return {}
    valid = {}
    for row in output["items"]:
        if not isinstance(row, dict) or row.get("id") not in ids:
            continue
        score = row.get("score")
        if not isinstance(score, int) or not 1 <= score <= 5 or row.get("kind") not in KINDS:
            continue
        valid[row["id"]] = {"score": score, "kind": row["kind"], "reason": str(row.get("reason", ""))}
    return valid


def claude_command() -> list[str]:
    # 사용자 설정·MCP·기본 시스템 프롬프트를 빼야 호출당 비용이 1/100 수준으로 준다
    return [
        shutil.which("claude") or "claude", "-p",
        "--output-format", "json",
        "--model", "sonnet",
        "--tools", "",
        "--setting-sources", "",
        "--strict-mcp-config",
        "--no-session-persistence",
        "--system-prompt", "You are a precise news triage assistant.",
        "--json-schema", json.dumps(SCORE_SCHEMA),
    ]


def score_items(items: list[dict]) -> dict[str, dict]:
    if not items:
        return {}
    payload = [{k: item[k] for k in ("id", "source", "title", "summary")} for item in items]
    prompt = PROMPT.format(items=json.dumps(payload, ensure_ascii=False, indent=1))
    try:
        result = subprocess.run(
            claude_command(), input=prompt, capture_output=True, text=True,
            timeout=CLAUDE_TIMEOUT_SEC, cwd=tempfile.gettempdir(), check=True,
        )
        response = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        # 로그인 실패 같은 원인은 stderr 가 아니라 stdout JSON 에 담겨 온다
        detail = (getattr(error, "stdout", "") or "") + (getattr(error, "stderr", "") or "")
        log.error("채점 실패, 다음 실행에 다시 채점한다: %s %s", type(error).__name__, detail[-500:])
        return {}
    if response.get("is_error"):
        log.error("채점 실패: %s", str(response.get("result"))[:500])
        return {}
    scores = parse_scores(response.get("structured_output"), {item["id"] for item in items})
    log.info("채점 %d/%d건, 비용 $%s", len(scores), len(items), response.get("total_cost_usd"))
    return scores


def local_date(published: str | None) -> str:
    if not published:
        return "날짜 없음"
    return datetime.fromisoformat(published).astimezone(KST).date().isoformat()


def render_row(row: dict) -> str:
    score = "미채점" if row.get("score") is None else f"{row['score']}점"
    kind = f" · {row['kind']}" if row.get("kind") else ""
    date = local_date(row.get("published"))
    lines = [f"- **[{score}{kind}]** [{row['title']}]({row['link']}) — {row['source']}, {date}"]
    if row.get("reason"):
        lines.append(f"  - {row['reason']}")
    return "\n".join(lines)


def is_folded(row: dict) -> bool:
    return row.get("kind") == "제외" or (row.get("score") is not None and row["score"] <= FOLD_AT_OR_BELOW)


def render_digest(rows: list[dict], day: str) -> str:
    ordered = sorted(rows, key=lambda r: (r.get("score") is None, -(r.get("score") or 0)))
    shown = [render_row(r) for r in ordered if not is_folded(r)]
    folded = [render_row(r) for r in ordered if is_folded(r)]
    parts = [f"# notes 후보 {day}\n", "\n".join(shown) or "_기사감 후보 없음_"]
    if folded:
        parts.append(f"\n<details><summary>낮은 점수·제외 {len(folded)}건</summary>\n\n"
                     + "\n".join(folded) + "\n\n</details>")
    return "\n".join(parts) + "\n"


def is_known(item: dict, seen: dict[str, dict], links: set[str]) -> bool:
    # 피드가 guid 형식을 바꿔도 같은 링크면 같은 글로 본다
    return item["id"] in seen or bool(item.get("link")) and item["link"] in links


def pending_items(seen: dict[str, dict], now: datetime) -> list[dict]:
    # 채점이 계속 실패해도 창이 지난 글은 빠져서 대기열이 끝없이 쌓이지 않는다
    return [r for r in seen.values()
            if r["score"] is None and r["kind"] != OUT_OF_WINDOW and is_fresh(r, now)]


def digest_rows(seen: dict[str, dict], today: str) -> list[dict]:
    # 같은 날 다시 돌려도 오늘 채점된 글이 목록에서 빠지지 않는다
    return [r for r in seen.values() if r["kind"] != OUT_OF_WINDOW
            and (r["first_seen"] == today or r.get("scored_on") == today)]


def collect(seen: dict[str, dict], now: datetime, today: str) -> dict[str, dict]:
    updated = dict(seen)
    for source, url in FEEDS.items():
        try:
            items = fetch_items(source, url)
        except Exception as error:  # noqa: BLE001 — 피드 하나가 깨져도 나머지는 계속 본다
            log.error("%s 수집 실패: %s", source, error)
            continue
        links = {r.get("link") for r in updated.values()}
        new = [item for item in items if not is_known(item, updated, links)]
        new = list({item["id"]: item for item in new}.values())  # 피드 안 중복 제거
        for item in new:
            fresh = is_fresh(item, now)
            updated[item["id"]] = {**item, "first_seen": today, "score": None,
                                   "kind": None if fresh else OUT_OF_WINDOW, "reason": None,
                                   "scored_on": None}
        log.info("%s: %d건 중 새 글 %d건", source, len(items), len(new))
    return updated


def run(should_score: bool) -> None:
    now = datetime.now(KST)
    today = now.date().isoformat()
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    seen = collect(load_seen(SEEN_PATH), now, today)
    scores = score_items(pending_items(seen, now)) if should_score else {}
    seen = {key: {**record, **scores[key], "scored_on": today} if key in scores else record
            for key, record in seen.items()}
    save_seen(SEEN_PATH, seen)
    rows = digest_rows(seen, today)
    if not rows:
        log.info("오늘 새 후보 없음, digest 를 만들지 않는다")
        return
    path = DIGEST_DIR / f"{today}.md"
    path.write_text(render_digest(rows, today), encoding="utf-8")
    log.info("digest %s (%d건)", path, len(rows))


def self_test() -> None:
    now = datetime(2026, 12, 5, tzinfo=UTC)
    ago = lambda days: {"published": (now - timedelta(days=days)).isoformat()}
    assert is_fresh(ago(13), now) and not is_fresh(ago(15), now) and is_fresh({"published": None}, now)

    ids = {"a", "b"}
    out = {"items": [{"id": "a", "score": 4, "kind": "보안", "reason": "r"},
                     {"id": "x", "score": 3, "kind": "실무", "reason": "r"},
                     {"id": "b", "score": 9, "kind": "실무", "reason": "r"}]}
    assert parse_scores(out, ids) == {"a": {"score": 4, "kind": "보안", "reason": "r"}}
    assert parse_scores(None, ids) == {} and parse_scores({"items": "bad"}, ids) == {}

    base = {"source": "S", "link": "L", "published": None, "reason": None}
    rows = [{**base, "title": "low", "score": 2, "kind": "실무"},
            {**base, "title": "high", "score": 5, "kind": "새 릴리스"},
            {**base, "title": "none", "score": None, "kind": None},
            {**base, "title": "drop", "score": 4, "kind": "제외"}]
    text = render_digest(rows, "2026-12-05")
    head, fold = text.split("<details>")
    assert head.index("high") < head.index("none") and "미채점" in head
    assert "low" in fold and "drop" in fold and "low" not in head

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "seen.jsonl"
        seen = {"a": {"id": "a", "title": "한글"}, "b": {"id": "b", "title": "x"}}
        save_seen(path, seen)
        save_seen(path, seen)
        assert load_seen(path) == seen and len(path.read_text().splitlines()) == 2
        path.write_text(path.read_text() + '{"id": "c", "tit\n')  # 잘린 줄
        assert load_seen(path) == seen

    old, fresh = ago(20)["published"], ago(1)["published"]
    rec = {"score": None, "kind": None, "first_seen": "2026-12-01", "scored_on": None}
    seen = {"old": {**rec, "id": "old", "published": old}, "new": {**rec, "id": "new", "published": fresh},
            "done": {**rec, "id": "done", "published": fresh, "score": 3, "scored_on": "2026-12-05"},
            "far": {**rec, "id": "far", "published": fresh, "kind": OUT_OF_WINDOW}}
    assert [r["id"] for r in pending_items(seen, now)] == ["new"]
    assert {r["id"] for r in digest_rows(seen, "2026-12-05")} == {"done"}

    late_utc = {**base, "title": "t", "score": 5, "kind": "실무", "published": "2026-12-04T20:00:00+00:00"}
    assert "2026-12-05" in render_row(late_utc)
    assert is_known({"id": "z", "link": "L"}, {"x": {"id": "x", "link": "L"}}, {"L"})
    print("self-test ok")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-score", action="store_true", help="채점 없이 수집·목록만")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger().handlers[0].formatter.converter = lambda ts: datetime.fromtimestamp(ts, KST).timetuple()
    if args.self_test:
        self_test()
        return
    run(should_score=not args.no_score)


if __name__ == "__main__":
    sys.exit(main())
