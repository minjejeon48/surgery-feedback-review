"""문제은행 로딩·검증·검색.

data/question_bank.json 하나만 기준 파일로 쓴다. Markdown 문제은행은 이 파일에서
자동 생성하므로(core/export_md.py) 두 파일을 따로 고칠 일이 없다.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from . import config

DIFFICULTIES = ["하", "중", "상"]
REVIEW_STATUSES = {
    "draft_unreviewed": "미검토 초안",
    "draft_evidence_incomplete": "초안·근거 보완 필요",
    "expert_reviewed": "전문가 검토 완료",
    "legacy_textbook_unreviewed": "교재 유래·전문가 검토 전",
}
ORIGINS = {
    "new_generated": "신규 생성",
    "legacy_textbook": "교재 기반(내부용)",
}
REQUIRED_ITEM_FIELDS = [
    "id", "version", "origin", "title", "topic", "keywords", "difficulty_expected",
    "difficulty_reason", "stem", "choices", "answer_key", "answer_key_status",
    "correct_rationale", "distractor_rationales", "learning_objectives", "evidence_ids",
    "choice_evidence_map", "generation", "review", "distribution",
]


class BankError(ValueError):
    pass


def load_bank(path: Path = config.BANK_PATH) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    problems = validate_bank(data)
    if problems:
        raise BankError("문제은행 형식 오류:\n- " + "\n- ".join(problems[:30]))
    return data


def validate_bank(data: dict) -> list[str]:
    """형식·참조 무결성 검사. 의학적 내용의 정확성은 검사하지 않는다."""
    p: list[str] = []
    sources = data.get("sources", {})
    evidence = data.get("evidence", {})
    items = data.get("items", [])
    if not isinstance(items, list) or not items:
        return ["items가 비어 있습니다."]
    for eid, ev in evidence.items():
        if ev.get("source_id") not in sources:
            p.append(f"근거 {eid}: 존재하지 않는 출처 {ev.get('source_id')}")
        if not str(ev.get("text_ko", "")).strip():
            p.append(f"근거 {eid}: text_ko가 비어 있음")
    seen = set()
    for it in items:
        iid = it.get("id", "?")
        for f in REQUIRED_ITEM_FIELDS:
            if f not in it:
                p.append(f"{iid}: 필드 누락 {f}")
        if iid in seen:
            p.append(f"{iid}: 중복 ID")
        seen.add(iid)
        choices = it.get("choices", {})
        if set(choices) != set("12345"):
            p.append(f"{iid}: 선택지는 1~5 다섯 개여야 함")
        if it.get("answer_key") not in choices:
            p.append(f"{iid}: 참고 정답이 선택지에 없음")
        if it.get("difficulty_expected") not in DIFFICULTIES:
            p.append(f"{iid}: 예상 난이도는 상·중·하 중 하나")
        if it.get("origin") not in ORIGINS:
            p.append(f"{iid}: origin 값 오류")
        if it.get("review", {}).get("status") not in REVIEW_STATUSES:
            p.append(f"{iid}: review.status 값 오류")
        wrong = {k for k in choices if k != it.get("answer_key")}
        if set(it.get("distractor_rationales", {})) != wrong:
            p.append(f"{iid}: 모든 오답 선택지에 대한 부적절 이유가 필요")
        for e in it.get("evidence_ids", []):
            if e not in evidence:
                p.append(f"{iid}: 존재하지 않는 근거 ID {e}")
        for ch, eids in it.get("choice_evidence_map", {}).items():
            if ch not in choices:
                p.append(f"{iid}: choice_evidence_map에 없는 선택지 {ch}")
            for e in eids:
                if e not in it.get("evidence_ids", []):
                    p.append(f"{iid}: choice_evidence_map의 {e}가 evidence_ids에 없음")
        if it.get("difficulty_empirical") not in (None, {}) and not isinstance(it.get("difficulty_empirical"), dict):
            p.append(f"{iid}: difficulty_empirical 형식 오류")
    return p


def items_by_id(bank: dict) -> dict[str, dict]:
    return {it["id"]: it for it in bank["items"]}


def topics(bank: dict) -> list[str]:
    order = bank.get("topic_order") or []
    found = {it["topic"] for it in bank["items"]}
    return [t for t in order if t in found] + sorted(found - set(order))


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().lower()


def search_text(item: dict) -> str:
    """검색 대상: 제목·문제 본문·키워드 (선택지·해설은 제외)."""
    return _norm(" ".join([item.get("title", ""), item.get("stem", ""), " ".join(item.get("keywords", []))]))


def filter_items(items: list[dict], query: str = "", topic_sel: list[str] | None = None,
                 difficulty_sel: list[str] | None = None, origin_sel: list[str] | None = None,
                 only_ids: set[str] | None = None) -> list[dict]:
    """모든 조건을 AND로 결합한다. 빈 선택은 '전체'로 본다.
    검색어는 공백으로 나눈 모든 단어가 들어 있어야 일치한다(대소문자 무시)."""
    terms = [t for t in _norm(query).split(" ") if t]
    out = []
    for it in items:
        if topic_sel and it["topic"] not in topic_sel:
            continue
        if difficulty_sel and it["difficulty_expected"] not in difficulty_sel:
            continue
        if origin_sel and it["origin"] not in origin_sel:
            continue
        if only_ids is not None and it["id"] not in only_ids:
            continue
        if terms:
            hay = search_text(it)
            if not all(t in hay for t in terms):
                continue
        out.append(it)
    return out


def pick_random(items: list[dict], exclude_id: str | None = None, rng: random.Random | None = None,
                avoid_ids: set[str] | None = None) -> dict | None:
    """주어진 범위(items) 안에서만 무작위 선택.

    1순위: 현재 문항(exclude_id)과 이미 푼 문항(avoid_ids)을 모두 뺀 문항
    2순위: 범위의 문항을 모두 풀었으면 현재 문항만 뺀 문항
    3순위: 범위에 문항이 하나뿐이면 그 문항
    """
    if not items:
        return None
    rng = rng or random.Random()
    avoid = avoid_ids or set()
    pool = ([it for it in items if it["id"] != exclude_id and it["id"] not in avoid]
            or [it for it in items if it["id"] != exclude_id] or items)
    return rng.choice(pool)


def fields(bank: dict) -> list[dict]:
    """분야 색인: [{key, name, desc, count}] — 은행에 실제로 들어 있는 문항 수로 센다."""
    from collections import Counter
    cnt = Counter(it.get("field") for it in bank["items"])
    out = [dict(f, count=cnt[f["key"]]) for f in bank.get("field_order", []) if cnt.get(f["key"])]
    known = {f["key"] for f in out}
    for k in sorted(k for k in cnt if k and k not in known):      # field_order에 없는 분야도 빠뜨리지 않음
        out.append({"key": k, "name": k, "desc": "", "count": cnt[k]})
    return out


def field_items(items: list[dict], field_key: str | None) -> list[dict]:
    return [it for it in items if field_key is None or it.get("field") == field_key]


def is_textbook_draft(item: dict) -> bool:
    """교재 PDF를 근거로 AI가 새로 쓴 내부용 초안(v3.3 내부 시연판에서 추가)."""
    return item.get("origin_detail") == "textbook_based_ai_draft"


def answer_label(item: dict) -> str:
    """참고 정답 표시 문구. 미검토 문항의 답을 공식 정답처럼 보이지 않게 한다."""
    status = item.get("answer_key_status")
    if is_textbook_draft(item) and status != "expert_reviewed":
        return "참고 정답(교재 근거 AI 초안·검토 전)"
    if status == "expert_reviewed":
        return "참고 정답(전문가 검토)"
    if status == "legacy_textbook":
        return "참고 정답(교재 해설 기준·검토 전)"
    return "참고 정답(AI 초안·미검토)"
