"""로컬 SQLite 저장소: 풀이 기록, 작성 중 초안, AI 실행 기록.

- 단일 사용자 시연용. 파일: data/study_records.sqlite3
- 같은 제출은 client_submission_id(UNIQUE)로 한 번만 저장된다.
- AI 요청은 (attempt_id, request_no) UNIQUE 예약 행으로 중복 호출을 막는다.
- API 키는 어떤 테이블에도 저장하지 않는다.
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_submission_id TEXT UNIQUE NOT NULL,
  question_id TEXT NOT NULL,
  question_version TEXT NOT NULL,
  bank_version TEXT,
  selected_choice TEXT NOT NULL,
  reasoning TEXT NOT NULL,
  reasoning_status TEXT NOT NULL,
  answer_key TEXT NOT NULL,
  answer_key_status TEXT NOT NULL,
  is_correct INTEGER NOT NULL,
  submitted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_attempts_q ON attempts(question_id, id);
CREATE TABLE IF NOT EXISTS drafts (
  question_id TEXT PRIMARY KEY,
  selected_choice TEXT,
  reasoning TEXT,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  attempt_id INTEGER NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
  request_no INTEGER NOT NULL,
  status TEXT NOT NULL,
  provider_json TEXT,
  requested_model TEXT,
  returned_model TEXT,
  model_mismatch INTEGER,
  prompt_version TEXT,
  question_version TEXT,
  app_version TEXT,
  structured_mode TEXT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  latency_ms INTEGER,
  http_attempts_json TEXT,
  input_json TEXT,
  raw_output TEXT,
  parsed_json TEXT,
  validation_json TEXT,
  error_kind TEXT,
  error_message TEXT,
  usage_json TEXT,
  finish_reason TEXT,
  has_reasoning INTEGER,
  UNIQUE(attempt_id, request_no)
);
"""

PENDING_STALE_SECONDS = config.DEFAULT_TIMEOUT_SECONDS * 3 + 60


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def to_local(iso: str | None) -> str:
    """UTC ISO → 한국 시각 문자열."""
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    return dt.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M:%S")


class Store:
    def __init__(self, path: Path = config.DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextlib.contextmanager
    def _conn(self):
        """연결을 열고, 정상 종료 시 커밋, 예외 시 롤백한 뒤 항상 닫는다."""
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        try:
            yield c
            if c.in_transaction:
                c.commit()
        except BaseException:
            if c.in_transaction:
                c.rollback()
            raise
        finally:
            c.close()

    # ---------- 초안 ----------
    def save_draft(self, qid: str, choice: str | None, reasoning: str | None) -> None:
        with self._conn() as c:
            c.execute("INSERT INTO drafts(question_id, selected_choice, reasoning, updated_at) VALUES(?,?,?,?) "
                      "ON CONFLICT(question_id) DO UPDATE SET selected_choice=excluded.selected_choice, "
                      "reasoning=excluded.reasoning, updated_at=excluded.updated_at",
                      (qid, choice, reasoning, now_iso()))

    def get_draft(self, qid: str) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM drafts WHERE question_id=?", (qid,)).fetchone()
        return dict(r) if r else None

    def clear_draft(self, qid: str) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM drafts WHERE question_id=?", (qid,))

    # ---------- 풀이 기록 ----------
    def record_attempt(self, *, client_submission_id: str, item: dict, bank_version: str,
                       selected_choice: str, reasoning: str, reasoning_status: str) -> int:
        """같은 client_submission_id는 한 번만 저장된다(멱등). 저장된 attempt id를 돌려준다."""
        is_correct = 1 if selected_choice == item["answer_key"] else 0
        with self._conn() as c:
            c.execute(
                "INSERT OR IGNORE INTO attempts(client_submission_id, question_id, question_version, bank_version, "
                "selected_choice, reasoning, reasoning_status, answer_key, answer_key_status, is_correct, submitted_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (client_submission_id, item["id"], item["version"], bank_version, selected_choice, reasoning,
                 reasoning_status, item["answer_key"], item["answer_key_status"], is_correct, now_iso()))
            row = c.execute("SELECT id FROM attempts WHERE client_submission_id=?", (client_submission_id,)).fetchone()
        return int(row["id"])

    def get_attempt(self, attempt_id: int) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM attempts WHERE id=?", (attempt_id,)).fetchone()
        return dict(r) if r else None

    def attempts(self) -> list[dict]:
        """전체 기록(최신순). 문항별 몇 번째 풀이인지, 최신 풀이인지 함께 계산."""
        with self._conn() as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM attempts ORDER BY id ASC")]
            runs = {r["attempt_id"]: r["status"] for r in c.execute(
                "SELECT attempt_id, status FROM ai_runs WHERE id IN (SELECT MAX(id) FROM ai_runs GROUP BY attempt_id)")}
        count: dict[str, int] = {}
        last_id: dict[str, int] = {}
        for r in rows:
            count[r["question_id"]] = count.get(r["question_id"], 0) + 1
            r["attempt_no"] = count[r["question_id"]]
            last_id[r["question_id"]] = r["id"]
            r["ai_status"] = runs.get(r["id"])
        for r in rows:
            r["is_latest"] = int(last_id[r["question_id"]] == r["id"])
        return list(reversed(rows))

    def latest_by_question(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for r in self.attempts():  # 최신순
            out.setdefault(r["question_id"], r)
        return out

    def wrong_question_ids(self) -> set[str]:
        """가장 최근 풀이가 오답인 문항."""
        return {q for q, r in self.latest_by_question().items() if not r["is_correct"]}

    def delete_attempt(self, attempt_id: int) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM ai_runs WHERE attempt_id=?", (attempt_id,))
            c.execute("DELETE FROM attempts WHERE id=?", (attempt_id,))

    def reset_all(self) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM ai_runs")
            c.execute("DELETE FROM attempts")
            c.execute("DELETE FROM drafts")

    # ---------- AI 실행 기록 ----------
    def last_run(self, attempt_id: int) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM ai_runs WHERE attempt_id=? ORDER BY request_no DESC LIMIT 1",
                          (attempt_id,)).fetchone()
        return dict(r) if r else None

    def runs_for_attempt(self, attempt_id: int) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM ai_runs WHERE attempt_id=? ORDER BY request_no",
                                               (attempt_id,))]

    def all_runs(self) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute(
                "SELECT r.*, a.question_id FROM ai_runs r JOIN attempts a ON a.id=r.attempt_id ORDER BY r.id DESC")]

    def is_pending_alive(self, run: dict | None) -> bool:
        if not run or run["status"] != "pending":
            return False
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(run["started_at"])).total_seconds()
        except ValueError:
            return False
        return age < PENDING_STALE_SECONDS

    def reserve_run(self, attempt_id: int, expected_last_run_id: int | None, meta: dict) -> int | None:
        """AI 요청 예약. 화면이 그려진 뒤 다른 요청이 이미 생겼으면(중복 클릭) None을 돌려준다."""
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            last = c.execute("SELECT * FROM ai_runs WHERE attempt_id=? ORDER BY request_no DESC LIMIT 1",
                             (attempt_id,)).fetchone()
            last_id = last["id"] if last else None
            if last_id != expected_last_run_id:
                c.execute("ROLLBACK")
                return None
            if last is not None and self.is_pending_alive(dict(last)):
                c.execute("ROLLBACK")
                return None
            if last is not None and last["status"] == "pending":
                c.execute("UPDATE ai_runs SET status='interrupted', finished_at=? WHERE id=?", (now_iso(), last_id))
            request_no = (last["request_no"] + 1) if last else 1
            cur = c.execute(
                "INSERT INTO ai_runs(attempt_id, request_no, status, provider_json, requested_model, prompt_version, "
                "question_version, app_version, structured_mode, started_at, input_json) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (attempt_id, request_no, "pending", json.dumps(meta.get("provider", {}), ensure_ascii=False),
                 meta.get("requested_model"), meta.get("prompt_version"), meta.get("question_version"),
                 meta.get("app_version"), meta.get("structured_mode"), now_iso(),
                 json.dumps(meta.get("input", {}), ensure_ascii=False)))
            run_id = cur.lastrowid
            c.execute("COMMIT")
        return int(run_id)

    def finish_run(self, run_id: int, **fields) -> None:
        allowed = {"status", "returned_model", "model_mismatch", "latency_ms", "http_attempts_json", "raw_output",
                   "parsed_json", "validation_json", "error_kind", "error_message", "usage_json", "finish_reason",
                   "has_reasoning", "structured_mode"}
        cols = {k: v for k, v in fields.items() if k in allowed}
        cols["finished_at"] = now_iso()
        sets = ", ".join(f"{k}=?" for k in cols)
        with self._conn() as c:
            c.execute(f"UPDATE ai_runs SET {sets} WHERE id=?", (*cols.values(), run_id))

    def get_run(self, run_id: int) -> dict | None:
        with self._conn() as c:
            r = c.execute("SELECT * FROM ai_runs WHERE id=?", (run_id,)).fetchone()
        return dict(r) if r else None

    # ---------- 내보내기 ----------
    def export_json(self) -> str:
        data = {"exported_at": now_iso(), "app_version": config.APP_VERSION,
                "note": "API 키와 모델의 비공개 추론은 저장·내보내기 대상이 아닙니다.",
                "attempts": list(reversed(self.attempts())), "ai_runs": list(reversed(self.all_runs()))}
        return json.dumps(data, ensure_ascii=False, indent=2)

    def export_attempts_csv(self) -> str:
        cols = ["id", "submitted_at", "question_id", "question_version", "attempt_no", "is_latest", "selected_choice",
                "answer_key", "answer_key_status", "is_correct", "reasoning_status", "reasoning", "ai_status"]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in reversed(self.attempts()):
            w.writerow(r)
        return "﻿" + buf.getvalue()  # 엑셀에서 한글이 깨지지 않도록 BOM
