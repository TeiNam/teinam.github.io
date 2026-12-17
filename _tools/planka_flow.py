#!/usr/bin/env python3
"""rss_scout 후보를 Planka 보드로 옮기고, To-Do 카드를 news 글 작성 워크트리로 넘긴다.

  python3 _tools/planka_flow.py [--dry-run] [--self-test]
  python3 _tools/planka_flow.py --comment <카드 id> --text-file <파일>   (워크트리 에이전트가 카드에 댓글을 단다)
  python3 _tools/planka_flow.py --done <카드 id>   (머지 뒤 워크트리 에이전트가 카드를 Done 으로 옮긴다)

launchd(dev.rastalion.planka-flow)가 10분마다 부른다. 한 번 돌 때 네 단계를 차례로 한다.
  1. backlog : seen.jsonl 에서 최근 STALE_DAYS 안에 채점된 3~5점 후보(창밖·제외 빼고)를 Backlog 카드로 만든다.
  2. discard : 이 스크립트가 만든 Backlog 카드 중 STALE_DAYS 가 지난 것을 discard 리스트로 옮긴다.
               작업(task) 리스트를 거친 적 없는 카드라 GitHub 이슈가 생기지 않는다.
  3. start   : To-Do 카드 중 GitHub 이슈 번호가 붙은 것을 in Progress 로 옮기고 Orca 워크트리 에이전트에게
               글 작성을 맡긴다. rss_scout 카드는 planka_prompts/news.md, 사용자가 직접 만든 카드는 카드 본문을
               담은 planka_prompts/card.md(writing·products·news 중 에이전트가 고름). in Progress 가 그 리스트의
               WIP 한도(없으면 보드 systemWipLimit)에 차면 남은 카드는 To-Do 에서 기다린다.
  4. cleanup : 맡긴 카드가 Done 에 있고 그 브랜치 PR 이 머지됐으면 워크트리 _workspace 를 메인으로 복사하고
               워크트리를 지운다(--force 없이 — 커밋 안 한 파일이 있으면 Orca 가 거부한다).
Done 이동 자체는 Planka 의 GitHub 동기화가 한다: PR 의 `Closes 저장소#N` 이 이슈를 닫으면 카드가 완료 리스트로 간다.
환경: ~/.config/planka/mcp.env 의 PLANKA_URL·PLANKA_API_KEY. 상태는 _external_rss/planka_state.json.
"""
import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
SEEN_PATH = ROOT / "_external_rss" / "seen.jsonl"
STATE_PATH = ROOT / "_external_rss" / "planka_state.json"
PROMPT_DIR = Path(__file__).resolve().parent / "planka_prompts"  # news·card 지시서 + common
ENV_PATH = Path.home() / ".config" / "planka" / "mcp.env"
ORCA = "/Applications/Orca.app/Contents/Resources/bin/orca"
REPO = "TeiNam/teinam.github.io"
BOARD_NAME = "teinam.github.io"
TODO_NAME, PROGRESS_NAME = "To-Do", "in Progress"  # 둘 다 task 리스트라 이름으로 가른다
MIN_SCORE = 3
SKIP_KINDS = {"제외", "창밖"}
STALE_DAYS = 3
POSITION_GAP = 65536  # Planka 화면·MCP 와 같은 간격
PORTS = range(4131, 4141)  # 워크트리마다 로컬 Jekyll 포트 하나
REQUEST_TIMEOUT_SEC = 15
# shortcut: Orca 1.4.312 CLI 가 시작 때 ORCA_PANE_KEY 를 지워 claude-agent-teams 가 "must be run inside an Orca terminal" 로
# 못 뜬다. Orca 가 고치면 claude-agent-teams 로 되돌린다.
AGENT = "claude"

log = logging.getLogger("planka_flow")


# ── Planka REST ──────────────────────────────────────────────────────────────

def load_env(path: Path) -> tuple[str, str]:
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip('"').strip("'")
    url, key = env.get("PLANKA_URL", "").rstrip("/"), env.get("PLANKA_API_KEY", "")
    if not url or not key:
        raise SystemExit(f"{path} 에 PLANKA_URL·PLANKA_API_KEY 가 있어야 한다")
    return url, key


class Planka:
    def __init__(self, url: str, key: str, dry_run: bool):
        self.url, self.key, self.dry_run = url, key, dry_run

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        if self.dry_run and method != "GET":
            log.info("[dry-run] %s %s %s", method, path, json.dumps(body, ensure_ascii=False)[:200])
            return {"item": {"id": "dry-run"}}
        request = urllib.request.Request(
            self.url + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"X-Api-Key": self.key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SEC) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:  # 키는 오류 메시지에 넣지 않는다
            raise RuntimeError(f"Planka {method} {path} → {error.code} {error.read().decode()[:300]}") from None

    def board(self) -> dict:
        boards = self.call("GET", "/api/projects").get("included", {}).get("boards", [])
        board_id = next((b["id"] for b in boards if b["name"] == BOARD_NAME), None)
        if board_id is None:
            raise RuntimeError(f"보드 {BOARD_NAME} 를 찾지 못했다")
        return self.call("GET", f"/api/boards/{board_id}")

    def create_card(self, list_id: str, card_type: str, name: str, description: str, position: float) -> str:
        body = {"type": card_type, "name": name, "description": description, "position": position}
        return self.call("POST", f"/api/lists/{list_id}/cards", body)["item"]["id"]

    def move_card(self, card_id: str, list_id: str, position: float) -> None:
        self.call("PATCH", f"/api/cards/{card_id}", {"listId": list_id, "position": position})

    def comment(self, card_id: str, text: str) -> None:
        self.call("POST", f"/api/cards/{card_id}/comments", {"text": text})


def find_lists(board: dict) -> dict[str, dict]:
    lists = board["included"]["lists"]
    pick = lambda pred: next((item for item in lists if pred(item)), None)  # noqa: E731
    found = {
        "backlog": pick(lambda item: item["type"] == "backlog"),
        "todo": pick(lambda item: item["type"] == "task" and item.get("name") == TODO_NAME),
        "progress": pick(lambda item: item["type"] == "task" and item.get("name") == PROGRESS_NAME),
        "done": pick(lambda item: item["type"] == "closed"),
        "discard": pick(lambda item: item["type"] == "discard"),
    }
    missing = [key for key, value in found.items() if value is None]
    if missing:
        raise RuntimeError(f"보드에 리스트가 없다: {missing}")
    return found


def top_position(cards: list[dict], list_id: str) -> float:
    positions = [c["position"] for c in cards if c["listId"] == list_id and c.get("position") is not None]
    return min(positions) / 2 if positions else POSITION_GAP


# ── 순수 로직 (self-test 대상) ────────────────────────────────────────────────

def pick_candidates(seen: list[dict], known: set[str], today: datetime) -> list[dict]:
    """Backlog 에 넣을 후보: 3~5점, 창밖·제외 아님, 최근 STALE_DAYS 안에 채점, 아직 카드 없음. 높은 점수 먼저."""
    since = (today - timedelta(days=STALE_DAYS)).date().isoformat()
    rows = [r for r in seen
            if (r.get("score") or 0) >= MIN_SCORE and r.get("kind") not in SKIP_KINDS
            and (r.get("scored_on") or r.get("first_seen") or "") >= since and r["id"] not in known]
    return sorted(rows, key=lambda r: (r["score"], r.get("published") or ""))


def is_stale(created: str, now: datetime) -> bool:
    return now - datetime.fromisoformat(created) >= timedelta(days=STALE_DAYS)


def free_port(used: set[int]) -> int | None:
    return next((port for port in PORTS if port not in used), None)


def card_description(row: dict) -> str:
    return "\n".join([
        f"**[{row['score']}점 · {row.get('kind')}]** {row.get('source')} · {(row.get('published') or '')[:10]}",
        "", row.get("link", ""), "", f"분류 이유: {row.get('reason') or '-'}", "",
        f"요약: {row.get('summary') or '-'}", "", f"rss_scout id: `{row['id']}`"])


def build_prompt(card: dict, row: dict | None, name: str, issue: int, branch: str, port: int) -> str:
    """rss_scout 카드(row 있음)는 news 지시서, 사용자가 직접 만든 카드는 카드 본문을 그대로 담은 card 지시서."""
    read = lambda name: (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")  # noqa: E731
    common = Template(read("common")).substitute(card_id=card["id"], name=name, issue=issue, branch=branch, port=port)
    if row is None:
        return Template(read("card")).substitute(
            card_name=card["name"], description=(card.get("description") or "(본문 없음)").strip(), common=common)
    return Template(read("news")).substitute(
        card_name=card["name"], title=row.get("title", ""), score=row.get("score", "?"),
        kind=row.get("kind", "?"), source=row.get("source", "?"),
        published=(row.get("published") or "")[:10], link=row.get("link", ""),
        reason=row.get("reason") or "", common=common)


# ── 상태·외부 명령 ────────────────────────────────────────────────────────────

def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"backlog": {}, "started": {}}
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict) -> None:
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_PATH)  # 중간에 죽어도 옛 상태가 남게 바꿔치기한다


def load_seen() -> list[dict]:
    rows = []
    for number, line in enumerate(SEEN_PATH.read_text(encoding="utf-8").splitlines(), 1):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            log.warning("seen.jsonl %d행을 건너뛴다", number)
    return rows


def run_cmd(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, timeout=120, check=False)


def worktree_path(branch: str, name: str) -> str | None:
    """브랜치로 찾고, 머지 때 --delete-branch 로 브랜치가 바뀌었으면 워크트리 폴더 이름으로 찾는다."""
    result = run_cmd([ORCA, "worktree", "list", "--json"])
    if result.returncode != 0:
        raise RuntimeError(f"orca worktree list 실패: {result.stderr.strip()[:300]}")
    data = json.loads(result.stdout)
    items = data.get("result", data) if isinstance(data, dict) else data
    items = items.get("worktrees", items) if isinstance(items, dict) else items
    return next((w["path"] for w in items
                 if w.get("branch") == f"refs/heads/{branch}" or Path(w["path"]).name == name), None)


def is_orca_running() -> bool:
    """Orca 앱이 꺼져 있으면 워크트리를 못 만든다. 그때는 카드를 건드리지 않고 다음 주기를 기다린다."""
    try:
        result = run_cmd([ORCA, "status", "--json"])
        return result.returncode == 0 and bool(json.loads(result.stdout)["result"]["app"]["running"])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return False


def is_pr_merged(branch: str) -> bool:
    result = run_cmd(["gh", "pr", "list", "--repo", REPO, "--head", branch, "--state", "merged",
                      "--json", "number"])
    if result.returncode != 0:
        raise RuntimeError(f"gh pr list 실패: {result.stderr.strip()[:300]}")
    return bool(json.loads(result.stdout or "[]"))


# ── 단계 ──────────────────────────────────────────────────────────────────────

def step_backlog(api: Planka, board: dict, lists: dict, state: dict, now: datetime) -> None:
    cards, card_type = board["included"]["cards"], board["item"].get("defaultCardType") or "project"
    for row in pick_candidates(load_seen(), set(state["backlog"]), now):  # 낮은 점수부터 넣어 높은 점수가 위에 온다
        position = top_position(cards, lists["backlog"]["id"])
        card_id = api.create_card(lists["backlog"]["id"], card_type, row["title"][:1024], card_description(row), position)
        cards.append({"id": card_id, "listId": lists["backlog"]["id"], "position": position})
        state["backlog"][row["id"]] = {"card_id": card_id, "created": now.isoformat()}
        log.info("backlog 카드: [%s점] %s", row["score"], row["title"][:60])


def step_discard(api: Planka, board: dict, lists: dict, state: dict, now: datetime) -> None:
    in_backlog = {c["id"] for c in board["included"]["cards"] if c["listId"] == lists["backlog"]["id"]}
    for item_id, entry in state["backlog"].items():
        if entry["card_id"] in in_backlog and not entry.get("discarded") and is_stale(entry["created"], now):
            api.move_card(entry["card_id"], lists["discard"]["id"], POSITION_GAP)
            entry["discarded"] = now.isoformat()
            log.info("discard: %s (%s)", entry["card_id"], item_id)


def step_start(api: Planka, board: dict, lists: dict, state: dict, seen_by_card: dict) -> None:
    cards = board["included"]["cards"]
    # in Progress 리스트의 WIP 한도가 우선, 없으면 보드 전체 한도. 차 있으면 카드는 To-Do 에서 기다린다
    wip_limit = lists["progress"].get("wipLimit") or board["item"].get("systemWipLimit") or 1
    in_progress = sum(c["listId"] == lists["progress"]["id"] for c in cards)
    for card in sorted((c for c in cards if c["listId"] == lists["todo"]["id"]), key=lambda c: c["position"]):
        if card["id"] in state["started"]:
            continue
        issue = (card.get("githubIssue") or {}).get("number")
        if not issue:
            log.info("이슈 번호 대기: %s", card["name"][:60])  # To-Do 로 옮긴 뒤 5분 동기화를 기다린다
            continue
        if in_progress >= wip_limit:
            log.info("in Progress %d/%d — 남은 카드는 To-Do 에서 기다린다", in_progress, wip_limit)
            return
        if not api.dry_run and not is_orca_running():
            log.warning("Orca 앱이 꺼져 있어 작성 시작을 다음 주기로 미룬다")
            return
        used = {s["port"] for s in state["started"].values() if not s.get("cleaned")}
        port = free_port(used)
        if port is None:
            log.warning("빈 Jekyll 포트가 없다 — 다음 주기로 미룬다")
            return
        row = seen_by_card.get(card["id"])  # None 이면 사용자가 직접 만든 카드
        name = f"{'news' if row else 'post'}-{issue}"
        branch = f"docs/{name}"
        api.move_card(card["id"], lists["progress"]["id"], top_position(cards, lists["progress"]["id"]))
        result = (subprocess.CompletedProcess([], 0, "{}", "") if api.dry_run else run_cmd([
            ORCA, "worktree", "create", "--repo", f"path:{ROOT}", "--name", name,
            "--branch", branch, "--no-parent", "--agent", AGENT, "--surface", "terminal", "--issue", str(issue),
            "--prompt", build_prompt(card, row, name, issue, branch, port), "--json"]))
        if result.returncode != 0:  # 에이전트 없이 in Progress 에 남지 않게 되돌린다
            api.move_card(card["id"], lists["todo"]["id"], card["position"])
            api.comment(card["id"], f"자동 작성 시작 실패: {result.stderr.strip()[:500]}")
            log.error("worktree 생성 실패 #%s: %s", issue, result.stderr.strip()[:300])
            continue
        api.comment(card["id"], f"글 작성을 시작했습니다. 워크트리 {name}, 브랜치 `{branch}`, "
                                f"로컬 검수 주소 http://127.0.0.1:{port}/")
        state["started"][card["id"]] = {"name": name, "issue": issue, "branch": branch, "port": port}
        in_progress += 1
        log.info("작성 시작 #%s → %s (포트 %d)", issue, branch, port)


def step_cleanup(api: Planka, board: dict, lists: dict, state: dict) -> None:
    done = {c["id"] for c in board["included"]["cards"] if c["listId"] == lists["done"]["id"]}
    for card_id, entry in state["started"].items():
        if entry.get("cleaned") or card_id not in done or not is_pr_merged(entry["branch"]):
            continue
        if not entry.get("done_seen"):  # 에이전트가 --done 직후 보고를 마칠 수 있게 한 주기 쉬고 지운다
            entry["done_seen"] = datetime.now(UTC).isoformat()
            continue
        if not is_orca_running():
            log.warning("Orca 앱이 꺼져 있어 워크트리 정리를 다음 주기로 미룬다")
            return
        path = worktree_path(entry["branch"], entry.get("name", f"news-{entry['issue']}"))
        if path is None:
            entry["cleaned"] = "already-gone"
            continue
        source = Path(path) / "_workspace"
        if source.is_dir() and not api.dry_run:
            target = ROOT / "_workspace" / entry.get("name", f"news-{entry['issue']}")
            shutil.copytree(source, target, dirs_exist_ok=True)
        if api.dry_run:
            log.info("[dry-run] worktree rm %s", path)
            continue
        result = run_cmd([ORCA, "worktree", "rm", "--worktree", f"path:{path}", "--delete-branch"])
        if result.returncode != 0:
            log.error("worktree 제거 실패 %s: %s", path, result.stderr.strip()[:300])
            continue
        entry["cleaned"] = datetime.now(UTC).isoformat()
        log.info("정리 완료 #%s: %s", entry["issue"], path)


def run(dry_run: bool) -> None:
    api = Planka(*load_env(ENV_PATH), dry_run=dry_run)
    state, now = load_state(), datetime.now(UTC)
    board = api.board()
    lists = find_lists(board)
    seen_by_card = {}
    rows = {r["id"]: r for r in load_seen()}
    for item_id, entry in state["backlog"].items():
        if item_id in rows:
            seen_by_card[entry["card_id"]] = rows[item_id]
    steps = [("backlog", lambda: step_backlog(api, board, lists, state, now)),
             ("discard", lambda: step_discard(api, board, lists, state, now)),
             ("start", lambda: step_start(api, board, lists, state, seen_by_card)),
             ("cleanup", lambda: step_cleanup(api, board, lists, state))]
    for name, step in steps:
        try:
            step()
        except Exception as error:  # noqa: BLE001 — 한 단계가 깨져도 나머지 단계와 상태 저장은 한다
            log.error("%s 단계 실패: %s", name, error)
        finally:
            if not dry_run:
                save_state(state)


def self_test() -> None:
    now = datetime(2026, 12, 17, tzinfo=UTC)
    seen = [{"id": "a", "score": 5, "kind": "새 릴리스", "scored_on": "2026-12-17", "published": "2026-12-17"},
            {"id": "b", "score": 3, "kind": "실무", "scored_on": "2026-12-15", "published": "2026-12-15"},
            {"id": "c", "score": 2, "kind": "실무", "scored_on": "2026-12-17"},
            {"id": "d", "score": 4, "kind": "창밖", "scored_on": "2026-12-17"},
            {"id": "e", "score": 4, "kind": "보안", "scored_on": "2026-12-13"},
            {"id": "f", "score": 4, "kind": "보안", "scored_on": "2026-12-16"},
            {"id": "g", "score": None, "kind": None, "first_seen": "2026-12-17"}]
    assert [r["id"] for r in pick_candidates(seen, {"f"}, now)] == ["b", "a"]
    assert is_stale((now - timedelta(days=3)).isoformat(), now)
    assert not is_stale((now - timedelta(days=2, hours=23)).isoformat(), now)
    assert free_port({4131, 4132}) == 4133 and free_port(set(PORTS)) is None
    assert top_position([], "x") == POSITION_GAP
    assert top_position([{"listId": "x", "position": 100}, {"listId": "y", "position": 2}], "x") == 50
    board = {"included": {"lists": [{"type": "backlog", "name": "Backlog", "id": 1},
                                    {"type": "task", "name": TODO_NAME, "id": 2},
                                    {"type": "task", "name": PROGRESS_NAME, "id": 3},
                                    {"type": "closed", "name": "Done", "id": 4},
                                    {"type": "discard", "name": "Cancle", "id": 5}]}}
    assert {k: v["id"] for k, v in find_lists(board).items()} == {
        "backlog": 1, "todo": 2, "progress": 3, "done": 4, "discard": 5}
    card = {"id": "C1", "name": "카드", "description": "제 앱 소개 글 부탁합니다. 가격 $5"}
    news = build_prompt(card, {"title": "T", "score": 5, "kind": "보안", "source": "S", "link": "L"}, "news-7", 7, "docs/news-7", 4131)
    manual = build_prompt(card, None, "post-8", 8, "docs/post-8", 4132)
    for prompt, issue in ((news, 7), (manual, 8)):
        assert f"Closes TeiNam/teinam.github.io#{issue}" in prompt and "--comment C1" in prompt
        assert "$common" not in prompt and "$port" not in prompt and "$issue" not in prompt
    assert "_workspace/post-8/" in manual and "news 글" in news and "가격 $5" in manual and "카테고리 고르기" in manual and "127.0.0.1:4132" in manual
    print("self-test ok")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="Planka 를 읽기만 하고 바꾸지 않는다")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--comment", metavar="CARD_ID", help="카드에 --text-file 내용을 댓글로 단다")
    parser.add_argument("--text-file", type=Path)
    parser.add_argument("--done", metavar="CARD_ID", help="카드를 완료 리스트로 옮긴다(동기화 5분을 기다리지 않게)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if args.self_test:
        self_test()
        return
    if args.comment:
        if not args.text_file:
            parser.error("--comment 에는 --text-file 이 필요하다")
        text = args.text_file.read_text(encoding="utf-8").strip()
        if not text:
            parser.error(f"{args.text_file} 이 비어 있다")
        Planka(*load_env(ENV_PATH), dry_run=args.dry_run).comment(args.comment, text)
        log.info("댓글 완료: 카드 %s (%d자)", args.comment, len(text))
        return
    if args.done:
        api = Planka(*load_env(ENV_PATH), dry_run=args.dry_run)
        board = api.board()
        lists = find_lists(board)
        api.move_card(args.done, lists["done"]["id"], top_position(board["included"]["cards"], lists["done"]["id"]))
        log.info("완료 처리: 카드 %s → %s", args.done, lists["done"].get("name"))
        return
    run(args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
