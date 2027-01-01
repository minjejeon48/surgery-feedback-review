"""외과 학습 피드백 v3.4 검토용 데모 — Streamlit 웹앱 (진입점: 이 파일).

v3.4: 처음 화면에 두 시작 경로(① 분야별로 풀기 ② 전체 랜덤으로 풀기), 분야 색인, 분야 안 랜덤,
      이미 푼 문항을 피하는 랜덤, AI 진행 상태 표시. 문항은 data/question_bank.json에 미리 저장된 것만 쓴다
      (랜덤 버튼을 눌러도 AI로 새 문제를 만들지 않는다).
기본은 공개(배포) 모드다(core/config.py의 public_demo 참고). 내 컴퓨터 전체 설정 모드는 SFB_LOCAL_MODE=1.
실행:  streamlit run app.py
"""
from __future__ import annotations

import hmac
import html
import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

from core import config, export_md, llm_client, service
from core.bank import (DIFFICULTIES, REVIEW_STATUSES, BankError, answer_label, field_items, fields, filter_items,
                       is_textbook_draft, items_by_id, load_bank, pick_random)
from core.feedback import ISSUE_TYPES
from core.segmenter import is_no_reasoning
from core.storage import Store, to_local

def _ver(v: str) -> tuple:
    out = []
    for part in v.split(".")[:2]:
        digits = "".join(ch for ch in part if ch.isdigit())
        out.append(int(digits or 0))
    return tuple(out)


# 버전별 너비 인자 (구버전 use_container_width / 신버전 width="stretch")
WIDE = {"width": "stretch"} if _ver(st.__version__) >= (1, 50) else {"use_container_width": True}

st.set_page_config(page_title="외과 학습 피드백 · 검토용 데모", page_icon="🩺", layout="wide",
                   initial_sidebar_state="auto")

CSS = """
<style>
html, body, [class*="css"], .stMarkdown, .stTextInput, .stTextArea, .stRadio, .stButton button, .stSelectbox {
  font-family: 'Malgun Gothic','맑은 고딕','Apple SD Gothic Neo','Noto Sans KR',sans-serif; }
.block-container {padding-top: 4rem; max-width: 1420px;}   /* 위쪽 Streamlit 머리줄(약 60px)에 가려지지 않게 */
.sfb-hero {background: linear-gradient(90deg,#0F2747,#1E4E8C); color:#fff; border-radius:10px; padding:8px 16px; margin-bottom:8px;}
.sfb-hero h1 {font-size:1.1rem; margin:0; padding:0; color:#fff; font-weight:700;}
.sfb-hero p {margin:2px 0 0 0; font-size:0.8rem; color:#D6E2F5;}
.sfb-badge {display:inline-block; padding:1px 9px; border-radius:999px; font-size:0.76rem; margin:0 4px 4px 0;
  border:1px solid transparent; line-height:1.6; white-space:nowrap;}
.b-topic{background:#E3EBF7;color:#1E3A66;} .b-diff{background:#EEF2F7;color:#334155;border-color:#D5DDE8;}
.b-new{background:#FFF4E5;color:#8A4B00;border-color:#F3D3A6;} .b-legacy{background:#F1F5F9;color:#475569;border-color:#CBD5E1;}
.b-unrev{background:#FDECEC;color:#9B1C1C;} .b-ok{background:#E7F6EC;color:#14532D;} .b-bad{background:#FDECEC;color:#9B1C1C;}
.b-info{background:#E8F1FD;color:#1E4E8C;} .b-warn{background:#FFF7E0;color:#7A5200;} .b-prev{background:#EDE9FE;color:#4C1D95;}
.sfb-stem {background:#FFFFFF; border:1px solid #DCE3EE; border-radius:10px; padding:16px 18px; line-height:1.8;
  font-size:1.02rem; color:#1B2A41; margin:6px 0 10px 0;}
.sfb-card {background:#FFFFFF; border:1px solid #DCE3EE; border-left:5px solid #1E4E8C; border-radius:10px;
  padding:12px 16px; margin:8px 0; line-height:1.7; color:#1B2A41;}
.sfb-card.good{border-left-color:#2E7D4F;} .sfb-card.fix{border-left-color:#C2410C;} .sfb-card.ev{border-left-color:#64748B;}
.sfb-card.q{border-left-color:#6D28D9;} .sfb-card.key{border-left-color:#0F2747;}
.sfb-card h4 {margin:0 0 6px 0; font-size:0.97rem; color:#1E3A66; font-weight:700;}
.sfb-quote {background:#F6F8FB; border-radius:6px; padding:5px 10px; margin:4px 0; color:#1B2A41; font-size:0.94rem;}
.sfb-muted {color:#5B6B82; font-size:0.84rem;}
.seg {padding:2px 3px; border-radius:4px; line-height:2.0;}
.seg sup {font-size:0.66rem; color:#334155; margin-left:2px; font-weight:700;}
.seg.good{background:#DCF3E4;} .seg.fix{background:#FDE2CF;} .seg.both{background:#EDE4FB;} .seg.none{background:#EEF2F7;}
.evchip {display:inline-block; background:#EEF2F7; color:#1E3A66; border-radius:6px; padding:0 6px; font-size:0.76rem;
  margin-right:4px; font-family:Consolas,'Courier New',monospace;}
.sfb-choice {padding:6px 10px; border-radius:8px; margin:4px 0; border:1px solid #E2E8F0; background:#FFFFFF;}
.sfb-choice.key {border-color:#2E7D4F; background:#F3FBF6;} .sfb-choice.picked {border-color:#C2410C;}
.sfb-listtitle {font-weight:700; color:#1B2A41; font-size:0.93rem;}
.sfb-scope {display:inline-block; background:#FFFFFF; color:#0F2747; border-radius:6px; padding:1px 8px; font-size:0.78rem;
  font-weight:700; margin-left:8px; vertical-align:middle;}
.sfb-start h3 {margin:0 0 2px 0; font-size:1.35rem; color:#0F2747;}
.sfb-start .no {display:inline-block; width:1.7rem; height:1.7rem; line-height:1.7rem; text-align:center; border-radius:50%;
  background:#0F2747; color:#fff; font-weight:700; margin-right:8px; font-size:1rem;}
.sfb-start p {margin:4px 0 8px 0; color:#334155; font-size:0.95rem; line-height:1.55;}
.st-key-home_start_field button, .st-key-home_start_random button {min-height:3.4rem; font-size:1.12rem; font-weight:700;}
.st-key-home_start_field button p, .st-key-home_start_random button p {font-size:1.12rem; font-weight:700;}
.sfb-tools {color:#5B6B82; font-size:0.86rem; margin:2px 0 4px 0;}
.sfb-where {font-size:0.92rem; color:#1B2A41; padding:2px 0;}
.st-key-navrow1 [data-testid="stHorizontalBlock"], .st-key-navrow2 [data-testid="stHorizontalBlock"] {flex-wrap: nowrap !important;}
.st-key-navrow1 [data-testid="stColumn"], .st-key-navrow2 [data-testid="stColumn"] {min-width: 0 !important; flex: 1 1 0 !important;}
@media (max-width: 640px) {
  .block-container {padding-top: 4rem;}
  .sfb-hero h1 {font-size:1.0rem;} .sfb-hero p {font-size:0.76rem;}
  .sfb-start h3 {font-size:1.2rem;}
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

ss = st.session_state
PUBLIC = config.public_demo()   # v3.1: 공개 시연 모드
QUOTA_SLOT = None               # v3.4: 사이드바의 '남은 AI 요청' 자리


# ---------------------------------------------------------------- v3.1 공개 시연 모드: 서버 비밀값
def _server_secret(name: str) -> str:
    """Streamlit Secrets에서만 읽는다. 값은 세션 상태·입력칸에 넣지 않는다."""
    try:
        v = st.secrets.get(name)
    except Exception:  # secrets.toml이 없으면 예외가 날 수 있음
        v = None
    return str(v).strip() if v else ""


def _secret_bool(name: str) -> bool:
    return _server_secret(name).lower() in ("1", "true", "yes", "on", "예")


def _secret_int(name: str, default: int, lo: int, hi: int) -> int:
    try:
        v = int(float(_server_secret(name)))
    except ValueError:
        return default
    return max(lo, min(hi, v))


def _access_codes() -> dict:
    """접속 코드(선택). Secrets의 [ACCESS_CODES] 표(이름 = "코드") 또는 ACCESS_CODE = "공용 코드".

    값은 이 함수 안에서만 쓰고 세션 상태·화면에는 이름(라벨)만 남긴다."""
    out: dict = {}
    try:
        table = st.secrets.get("ACCESS_CODES")
    except Exception:
        table = None
    if table is not None and hasattr(table, "items"):
        for label, code in table.items():
            code = str(code).strip()
            if len(code) >= 6 and not code.startswith("여기에"):   # 너무 짧은 코드·예시 문구는 쓰지 않는다
                out[str(label).strip()[:40] or "검토자"] = code
    shared = _server_secret("ACCESS_CODE")
    if len(shared) >= 6 and not shared.startswith("여기에"):
        out.setdefault("공용 코드", shared)
    return out


if PUBLIC:
    _SERVER_KEY = _server_secret("OPENROUTER_API_KEY")
    SERVER_MODEL = _server_secret("OPENROUTER_MODEL") or config.DEFAULT_OPENROUTER_MODEL
    SERVER_MODEL_FREE = SERVER_MODEL.endswith(":free")
    ALLOW_PAID = _secret_bool("ALLOW_PAID_MODEL")    # 운영자가 Secrets에서 명시적으로 켠 경우만 유료 모델 호출
    SERVER_MODEL_OK = SERVER_MODEL_FREE or ALLOW_PAID
    SERVER_AI_ON = bool(_SERVER_KEY) and SERVER_MODEL_OK
    _ACCESS = _access_codes()
    if SERVER_MODEL_FREE:
        _d_person, _d_day, _d_tokens = config.DEMO_AI_LIMIT_PER_SESSION, config.DEMO_AI_LIMIT_PER_DAY, config.MAX_OUTPUT_TOKENS
    else:
        _d_person, _d_day, _d_tokens = (config.PAID_AI_LIMIT_PER_PERSON, config.PAID_AI_LIMIT_PER_DAY,
                                        config.PAID_MAX_OUTPUT_TOKENS)
    LIMIT_PERSON = _secret_int("AI_LIMIT_PER_PERSON_PER_DAY", _d_person, 1, 500)
    LIMIT_DAY = _secret_int("AI_LIMIT_APP_PER_DAY", _d_day, 1, 5000)
    SERVER_MAX_TOKENS = _secret_int("AI_MAX_OUTPUT_TOKENS", _d_tokens, 512, config.MAX_OUTPUT_TOKENS)
else:
    _SERVER_KEY, SERVER_MODEL, SERVER_MODEL_OK, SERVER_AI_ON = "", "", False, False
    SERVER_MODEL_FREE, ALLOW_PAID, _ACCESS = True, False, {}
    LIMIT_PERSON, LIMIT_DAY, SERVER_MAX_TOKENS = 0, 0, config.MAX_OUTPUT_TOKENS


# ---------------------------------------------------------------- v3.4: 접속 코드 화면(Secrets에 코드가 있을 때만)
def access_gate() -> None:
    """접속 코드가 설정돼 있으면 맞는 코드를 넣기 전까지 문항·AI를 보여 주지 않는다."""
    if not _ACCESS or ss.get("reviewer"):
        return
    st.markdown('<div class="sfb-hero"><h1>🩺 외과 학습 피드백</h1>'
                '<p>외과 교육용 · 전문가 검토용 데모</p></div>', unsafe_allow_html=True)
    st.markdown("#### 접속 코드를 입력하세요")
    st.caption("이 데모는 초대받은 검토자만 씁니다. 코드는 운영자에게서 받은 것을 그대로 넣으세요. "
               "코드는 이 화면에서 확인에만 쓰고 저장하지 않습니다.")
    now = datetime.now(timezone.utc).timestamp()
    wait_until = ss.get("_gate_wait_until", 0)
    if now < wait_until:
        st.error(f"코드를 여러 번 틀렸습니다. {int(wait_until - now) + 1}초 뒤에 다시 시도하세요.")
        st.stop()
    with st.form("access_form", clear_on_submit=True):
        code = st.text_input("접속 코드", type="password", key="gate_code")
        sent = st.form_submit_button("들어가기", type="primary")
    if sent:
        typed = (code or "").strip().encode("utf-8")
        match = None
        for label, real in _ACCESS.items():
            if hmac.compare_digest(typed, real.encode("utf-8")):
                match = label
        if match:
            ss.reviewer = match
            ss.pop("_gate_fails", None)
            st.rerun()
        ss["_gate_fails"] = ss.get("_gate_fails", 0) + 1
        if ss["_gate_fails"] >= config.ACCESS_FAIL_LIMIT:
            ss["_gate_fails"] = 0
            ss["_gate_wait_until"] = now + config.ACCESS_FAIL_WAIT_SECONDS
            st.rerun()                                  # 바로 '잠시 기다리세요' 화면으로
        st.error("코드가 맞지 않습니다.")
    st.stop()


# ---------------------------------------------------------------- AI 요청 횟수 제한(모든 방문자가 공유하는 서버 메모리)
@st.cache_resource
def _usage_counter() -> dict:
    """하루(KST) 단위 AI 요청 수: 서버 전체 합계와 사람(접속 코드)·세션별 합계. 앱이 재시작되면 0부터 다시 센다."""
    return {"day": None, "total": 0, "who": {}, "lock": threading.Lock()}


def _kst_today() -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=9)).strftime("%Y-%m-%d")


def _who() -> str:
    if ss.get("reviewer"):
        return "code:" + ss.reviewer
    ss.setdefault("_sid", uuid.uuid4().hex)
    return "session:" + ss["_sid"]


def _who_label() -> str:
    return f"접속 코드 ‘{ss.reviewer}’" if ss.get("reviewer") else "이 브라우저 세션"


def _roll(c: dict) -> None:
    if c["day"] != _kst_today():
        c["day"], c["total"], c["who"] = _kst_today(), 0, {}


def ai_usage() -> tuple[int, int]:
    """(지금 사람·세션이 오늘 쓴 수, 서버 전체 오늘 쓴 수)"""
    c = _usage_counter()
    with c["lock"]:
        _roll(c)
        return c["who"].get(_who(), 0), c["total"]


def ai_limit_message() -> str:
    mine, total = ai_usage()
    if mine >= LIMIT_PERSON:
        return f"{_who_label()}로 오늘 쓸 수 있는 AI 요청 {LIMIT_PERSON}회를 모두 썼습니다. 내일(한국 시간) 다시 열립니다."
    if total >= LIMIT_DAY:
        return "오늘 서버 전체 AI 요청 한도를 모두 썼습니다. 내일(한국 시간) 다시 열립니다."
    return ""


def ai_take() -> str:
    """한도 안이면 1회를 차감하고 빈 문자열, 아니면 안내 문구."""
    c = _usage_counter()
    with c["lock"]:
        _roll(c)
        who = _who()
        if c["who"].get(who, 0) >= LIMIT_PERSON:
            return f"{_who_label()}로 오늘 쓸 수 있는 AI 요청 {LIMIT_PERSON}회를 모두 썼습니다. 내일(한국 시간) 다시 열립니다."
        if c["total"] >= LIMIT_DAY:
            return "오늘 서버 전체 AI 요청 한도를 모두 썼습니다. 내일(한국 시간) 다시 열립니다."
        c["who"][who] = c["who"].get(who, 0) + 1
        c["total"] += 1
        return ""


access_gate()   # 접속 코드가 설정돼 있으면 여기서 멈추고 코드 입력 화면만 보여 준다


def shareable(it: dict) -> bool:
    """공유(배포) 화면에 내보내도 되는 문항인가: 교재 유래·교재 근거 초안·검토용 공유 불가 표시 문항은 뺀다."""
    return (it["origin"] != "legacy_textbook" and not is_textbook_draft(it)
            and it.get("distribution", {}).get("review_demo_allowed", True) is not False)


def public_bank(bank: dict) -> dict:
    """공개(배포) 모드: 공유 가능한 문항과 그 문항이 쓰는 근거·출처만 남긴다."""
    items = [it for it in bank["items"] if shareable(it)]
    ev_ids = {e for it in items for e in it["evidence_ids"]}
    evidence = {k: v for k, v in bank["evidence"].items() if k in ev_ids}
    src_ids = {v["source_id"] for v in evidence.values()}
    out = dict(bank)
    out["items"] = items
    out["evidence"] = evidence
    out["sources"] = {k: v for k, v in bank["sources"].items() if k in src_ids}
    found = {it["topic"] for it in items}
    out["topic_order"] = [t for t in bank.get("topic_order", []) if t in found]
    return out


# ---------------------------------------------------------------- 자원
@st.cache_resource
def get_store(path: str) -> Store:
    return Store(Path(path))


def load_bank_cached() -> dict:
    path = Path(os.environ.get("SFB_BANK_PATH") or config.BANK_PATH)
    key = (str(path), path.stat().st_mtime, PUBLIC)
    if ss.get("_bank_key") != key:
        bank = load_bank(path)
        ss["_bank"] = public_bank(bank) if PUBLIC else bank
        ss["_bank_key"] = key
    return ss["_bank"]


try:
    BANK = load_bank_cached()
except (BankError, OSError, ValueError) as exc:
    st.error(f"문제은행 파일을 읽지 못했습니다: {exc}")
    st.stop()
if PUBLIC:
    # 방문자(브라우저 세션)마다 따로 쓰는 임시 DB. 다른 방문자의 기록을 보거나 지울 수 없다.
    ss.setdefault("_demo_db", str(Path(tempfile.gettempdir()) / "sfb_demo" / f"{uuid.uuid4().hex}.sqlite3"))
    STORE = get_store(ss["_demo_db"])
else:
    STORE = get_store(os.environ.get("SFB_DB_PATH") or str(config.DB_PATH))
ITEMS = BANK["items"]
BY_ID = items_by_id(BANK)

FIELD_IDX = fields(BANK)                      # 분야 색인(실제 은행에 든 문항 수 기준)
FIELD_NAME = {f["key"]: f["name"] for f in FIELD_IDX}
ss.setdefault("current_qid", ITEMS[0]["id"])
ss.setdefault("field", None)                  # 지금 고른 분야(None = 전체)
ss.setdefault("view", "처음 화면")
ss.setdefault("tokens", {})
ss.setdefault("active_attempt", {})
ss.setdefault("fresh_runs", set())
ss.setdefault("flash", [])
ss.setdefault("model_support", {})
ss.setdefault("submit_error", {})
ss.setdefault("cfg_provider", "openrouter")
# v3.1: 공개 시연 모드에서는 환경변수의 키를 입력칸에 미리 채우지 않는다.
# (Streamlit Cloud는 Secrets 최상위 값을 환경변수로도 넣으므로, 미리 채우면 입력칸의 표시 버튼으로 키가 보일 수 있음)
ss.setdefault("cfg_key", "" if PUBLIC else os.environ.get("OPENROUTER_API_KEY", ""))
ss.setdefault("cfg_model", os.environ.get("OPENROUTER_MODEL", config.DEFAULT_OPENROUTER_MODEL))
ss.setdefault("cfg_local_url", config.DEFAULT_LOCAL_BASE_URL)
ss.setdefault("cfg_local_model", "local-model")
ss.setdefault("cfg_local_key", "")
ss.setdefault("cfg_structured", "auto")
ss.setdefault("cfg_timeout", config.DEFAULT_TIMEOUT_SECONDS)
ss.setdefault("cfg_retries", config.DEFAULT_MAX_RETRIES)
ss.setdefault("cfg_temp", 0.2)
ss.setdefault("consent_external", False)
ss.setdefault("show_tools", False)

HOME, FIELD_VIEW, SOLVE = "처음 화면", "분야 선택", "문제 풀이"
VIEWS = [HOME, FIELD_VIEW, SOLVE, "학습 기록·오답 보기", "AI 실행 기록", "문제은행 정보"]
if ss.get("view") not in VIEWS:
    ss.view = HOME


# ---------------------------------------------------------------- 공통 표시 도우미
def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def badge(text: str, cls: str) -> str:
    return f'<span class="sfb-badge {cls}">{esc(text)}</span>'


def item_badges(it: dict) -> str:
    b = [badge(FIELD_NAME.get(it.get("field"), it["topic"]), "b-topic"), badge(f"예상 난이도 {it['difficulty_expected']}", "b-diff")]
    if it["origin"] == "new_generated":
        b.append(badge("AI 초안 · 외과 전문의 검토 전", "b-new"))
    elif is_textbook_draft(it):
        b.append(badge(f"교재 {it.get('chapter', '?')}장 근거 · AI 초안 · 내부용", "b-legacy"))
    else:
        b.append(badge("교재 유래 · 내부용", "b-legacy"))
    status = it["review"]["status"]
    if status != "expert_reviewed":
        b.append(badge(REVIEW_STATUSES[status], "b-unrev"))
    return "".join(b)


def provider_config(structured_override: str | None = None) -> tuple[llm_client.ProviderConfig, str]:
    if PUBLIC:
        # 공개(배포) 모드: 서버 키·서버 지정 모델로 고정. 방문자가 주소·모델·키를 바꿀 수 없다.
        cfg = llm_client.ProviderConfig(kind="openrouter", base_url=config.OPENROUTER_BASE_URL,
                                        api_key=_SERVER_KEY if SERVER_AI_ON else "", model=SERVER_MODEL,
                                        max_tokens=SERVER_MAX_TOKENS)
        cfg.timeout = config.DEFAULT_TIMEOUT_SECONDS
        cfg.max_retries = config.DEFAULT_MAX_RETRIES
        cfg.temperature = 0.2
        return cfg, (structured_override or "auto")
    if ss.cfg_provider == "openrouter":
        cfg = llm_client.ProviderConfig(kind="openrouter", base_url=config.OPENROUTER_BASE_URL,
                                        api_key=ss.cfg_key or "", model=ss.cfg_model or "")
    else:
        cfg = llm_client.ProviderConfig(kind="local_openai", base_url=ss.cfg_local_url or "",
                                        api_key=ss.cfg_local_key or "", model=ss.cfg_local_model or "")
    cfg.timeout = int(ss.cfg_timeout)
    cfg.max_retries = int(ss.cfg_retries)
    cfg.temperature = float(ss.cfg_temp)
    return cfg, (structured_override or ss.cfg_structured)


def support_key(cfg: llm_client.ProviderConfig) -> str:
    return f"{cfg.base_url}|{cfg.model.strip()}"


def flash(kind: str, msg: str) -> None:
    ss.flash.append((kind, msg))


# ---------------------------------------------------------------- 콜백 (화면 갱신 전에 실행)
def cb_select(qid: str) -> None:
    ss.current_qid = qid
    ss.view = SOLVE


def _solved_ids() -> set[str]:
    """이 기록 저장소(공개 모드: 이 브라우저 세션)에 한 번이라도 제출한 문항."""
    return set(STORE.latest_by_question())


def cb_random(pool_ids: list[str], scope: str = "") -> None:
    """pool_ids 안에서만 고른다. 현재 문항과 이미 푼 문항을 피하고, 다 풀었으면 알려 준 뒤 푼 문항에서 다시 고른다."""
    pool = [BY_ID[i] for i in pool_ids if i in BY_ID]
    solved = _solved_ids()
    if pool and all(it["id"] in solved for it in pool):
        flash("info", f"{scope or '이 범위'}의 {len(pool)}문항을 모두 한 번씩 풀었습니다. 이미 푼 문항 가운데서 다시 고릅니다.")
    pick = pick_random(pool, exclude_id=ss.current_qid, avoid_ids=solved)
    if pick:
        ss.current_qid = pick["id"]
        ss.view = SOLVE


def _clear_filters() -> None:
    ss.f_query, ss.f_diff, ss.f_wrong_only = "", [], False


def cb_random_all() -> None:
    """처음 화면 ② · 문제 화면 '전체 랜덤': 분야 선택을 풀고 전체 문항에서 고른다."""
    ss.field = None
    _clear_filters()
    cb_random([it["id"] for it in ITEMS], "전체")


def cb_random_field() -> None:
    """'이 분야에서 랜덤': 지금 고른 분야 안에서만 고른다(검색·필터는 적용하지 않음)."""
    if ss.field:
        cb_random([it["id"] for it in field_items(ITEMS, ss.field)], FIELD_NAME.get(ss.field, ""))


def cb_start_field(key: str) -> None:
    """분야 색인에서 분야를 누르면: 그 분야의 아직 안 푼 첫 문항(없으면 첫 문항)으로 바로 간다."""
    ss.field = key
    _clear_filters()
    its = field_items(ITEMS, key)
    solved = _solved_ids()
    first = next((it for it in its if it["id"] not in solved), its[0] if its else None)
    if first:
        ss.current_qid = first["id"]
    ss.view = SOLVE


def cb_go(view: str) -> None:
    ss.view = view


def token_for(qid: str) -> str:
    if qid not in ss.tokens:
        ss.tokens[qid] = uuid.uuid4().hex
    return ss.tokens[qid]


def cb_save_draft(qid: str, tok: str) -> None:
    STORE.save_draft(qid, ss.get(f"choice_{qid}_{tok}"), ss.get(f"reason_{qid}_{tok}"))


def cb_submit(qid: str, tok: str) -> None:
    item = BY_ID[qid]
    choice = ss.get(f"choice_{qid}_{tok}")
    reasoning = (ss.get(f"reason_{qid}_{tok}") or "").strip()
    if choice not in item["choices"]:
        ss.submit_error[qid] = "선택지를 먼저 골라주세요."
        return
    if not reasoning:
        ss.submit_error[qid] = '선택 이유를 적어주세요. 모르면 "모르겠습니다"라고 입력해도 됩니다.'
        return
    status = "no_reasoning" if is_no_reasoning(reasoning) else "provided"
    attempt_id = STORE.record_attempt(client_submission_id=tok, item=item, bank_version=BANK["bank_version"],
                                      selected_choice=choice, reasoning=reasoning, reasoning_status=status)
    STORE.clear_draft(qid)
    ss.active_attempt[qid] = attempt_id
    ss.submit_error.pop(qid, None)


def cb_retry_question(qid: str) -> None:
    """다시 풀기: 새 제출 토큰을 만든다. 이전 기록은 그대로 남는다."""
    ss.tokens[qid] = uuid.uuid4().hex
    ss.active_attempt.pop(qid, None)
    ss.current_qid = qid
    ss.view = "문제 풀이"


def cb_open_attempt(qid: str, attempt_id: int) -> None:
    ss.active_attempt[qid] = attempt_id
    ss.current_qid = qid
    ss.view = "문제 풀이"


def cb_request_ai(attempt_id: int, expected_last_run_id, structured_override=None) -> None:
    ss.ai_request = {"attempt_id": attempt_id, "expected": expected_last_run_id, "override": structured_override}


def cb_check_models() -> None:
    cfg, _ = provider_config()
    try:
        models = llm_client.list_models(cfg, timeout=10)
    except llm_client.LLMError as exc:
        ss.model_support[support_key(cfg)] = {"status": "error", "message": exc.user_message()}
        return
    if cfg.kind == "openrouter":
        sup = llm_client.structured_support(models, cfg.model.strip())
        ss.model_support[support_key(cfg)] = {"status": "ok", "support": sup, "count": len(models)}
    else:
        ids = [m.get("id") for m in models if isinstance(m, dict)]
        sup = llm_client.structured_support(models, cfg.model.strip())
        ss.model_support[support_key(cfg)] = {"status": "ok", "support": sup, "count": len(models), "ids": ids[:10]}


def cb_reset_all() -> None:
    if ss.get("confirm_reset"):
        STORE.reset_all()
        ss.active_attempt = {}
        ss.tokens = {}
        ss.fresh_runs = set()
        ss.confirm_reset = False
        flash("success", "모든 풀이 기록, AI 실행 기록, 작성 중 초안을 삭제했습니다.")
    else:
        flash("warning", "초기화하려면 먼저 확인 상자에 체크하세요.")


def cb_delete_attempt() -> None:
    aid = ss.get("delete_attempt_id")
    if aid and ss.get("confirm_delete_one"):
        STORE.delete_attempt(int(aid))
        for q, a in list(ss.active_attempt.items()):
            if a == int(aid):
                ss.active_attempt.pop(q)
        ss.confirm_delete_one = False
        flash("success", f"풀이 기록 #{aid}와 연결된 AI 실행 기록을 삭제했습니다.")
    else:
        flash("warning", "삭제할 기록을 고르고 확인 상자에 체크하세요.")


def cb_rebuild_md() -> None:
    p = export_md.write(BANK)
    flash("success", f"{p.name}를 question_bank.json에서 다시 만들었습니다.")


# ---------------------------------------------------------------- v3.4 화면 배치
#  - 처음 화면: ① 분야별로 풀기 ② 전체 랜덤으로 풀기 (두 시작 경로만 크게) · 그 아래 구분선 뒤에 기타 도구
#  - 분야 선택: 은행의 분야(field)별 문항 수 색인 → 누르면 그 분야 문항으로 바로 이동
#  - 문제 풀이: 지금 범위(분야/전체) 안에서 이전·다음·이 분야에서 랜덤·전체 랜덤. 검색·필터는 접힌 '보조 도구'로 분리
#  - 왼쪽 사이드바: 화면 이동, AI 연결 정보(기술 설정)
FILTER_KEYS = ("f_query", "f_diff", "f_wrong_only")
for _k in FILTER_KEYS:          # 다른 화면에 다녀와도 선택이 유지되게(위젯이 안 그려진 실행에서 값이 지워지지 않도록)
    if _k in ss:
        ss[_k] = ss[_k]
if ss.field not in FIELD_NAME:
    ss.field = None

wrong_ids = STORE.wrong_question_ids()
POOL = field_items(ITEMS, ss.field)                       # 지금 범위: 고른 분야 또는 전체
FILTERED = filter_items(POOL, ss.get("f_query", ""), None, ss.get("f_diff"), None,
                        wrong_ids if ss.get("f_wrong_only") else None)
FILTERED_IDS = [it["id"] for it in FILTERED]
FILTER_ON = bool((ss.get("f_query") or "").strip() or ss.get("f_diff") or ss.get("f_wrong_only"))

with st.sidebar:
    st.markdown("### 🩺 외과 학습 피드백")
    st.caption(f"v{config.APP_VERSION} · " + ("검토용 데모(배포 모드)" if PUBLIC else "내 컴퓨터 전체 설정 모드"))
    if ss.get("reviewer"):
        st.caption(f"접속: {esc(ss.reviewer)}")
    st.radio("화면 이동", VIEWS, key="view")
    st.divider()
    if PUBLIC:
        with st.expander("⚙️ AI 연결 정보", expanded=False):
            if SERVER_AI_ON:
                kind_txt = "무료 모델" if SERVER_MODEL_FREE else "유료 모델 · 운영자 예산으로 호출"
                st.markdown(f"OpenRouter · 모델 `{esc(SERVER_MODEL)}` ({kind_txt})")
                st.caption("운영자 키는 서버 비밀값에만 있고 화면·기록·내보내기에 나오지 않습니다. 모델과 연결 주소는 바꿀 수 없습니다.")
                QUOTA_SLOT = st.empty()          # 남은 횟수는 화면을 다 그린 뒤(이번 요청 반영 후) 채운다
                if not SERVER_MODEL_FREE and not _ACCESS:
                    st.caption("⚠️ 접속 코드가 설정되지 않았습니다. 앱이 공개 상태라면 주소를 아는 누구나 "
                               "하루 한도까지 운영자 예산으로 AI를 부를 수 있습니다.")
            elif _SERVER_KEY and not SERVER_MODEL_OK:
                st.warning("서버 설정의 모델이 무료 모델(:free)이 아니어서 AI 피드백을 껐습니다. "
                           "유료 모델을 쓰려면 운영자가 Secrets에 ALLOW_PAID_MODEL = true 를 넣어야 합니다.")
            else:
                st.info("이 데모 서버에는 AI 키가 설정되어 있지 않아 AI 맞춤 피드백이 꺼져 있습니다. "
                        "채점·해설·오답 복습은 그대로 쓸 수 있습니다.")
    else:
        with st.expander("⚙️ AI 연결 설정", expanded=False):
            st.radio("연결 대상", ["openrouter", "local_openai"], key="cfg_provider", horizontal=False,
                     format_func=lambda k: {"openrouter": "OpenRouter (외부 API)",
                                            "local_openai": "OpenAI 호환 로컬 엔드포인트"}[k])
            if ss.cfg_provider == "openrouter":
                st.text_input("OpenRouter API 키", type="password", key="cfg_key",
                              help="키는 이 실행 중인 서버의 메모리에만 있고 파일·DB·로그·내보내기에 저장하지 않습니다.")
                st.text_input("모델 ID", key="cfg_model", help="OpenRouter 모델 페이지의 ID를 그대로 붙여 넣으세요.")
                st.caption("유료 모델로 자동 전환하지 않습니다. 모델 ID는 직접 바꿔야만 바뀝니다.")
            else:
                st.text_input("Base URL", key="cfg_local_url", help="예: http://127.0.0.1:8000/v1 (vLLM), http://127.0.0.1:11434/v1 (Ollama)")
                st.text_input("모델 이름", key="cfg_local_model")
                st.text_input("키(필요한 서버만)", type="password", key="cfg_local_key")
                st.caption("로컬 서버는 이 프로그램에 포함되어 있지 않습니다. 실제 로컬 모델로는 아직 시험하지 않았습니다.")
            st.selectbox("구조화 출력", list(service.STRUCTURED_MODES), key="cfg_structured",
                         format_func=lambda k: service.STRUCTURED_MODES[k])
            c1, c2 = st.columns(2)
            c1.number_input("대기(초)", min_value=30, max_value=300, step=10, key="cfg_timeout")
            c2.number_input("429 재시도", min_value=0, max_value=2, step=1, key="cfg_retries",
                            help="429·502·503에만, Retry-After를 따름. 20초보다 길게 기다리라고 하면 중단합니다.")
            st.number_input("temperature", min_value=0.0, max_value=1.0, step=0.1, key="cfg_temp")
            label = "이 모델이 JSON 형식 지정을 지원하는지 확인" if ss.cfg_provider == "openrouter" else "연결 확인"
            st.button(label, on_click=cb_check_models, key="btn_check_models", **WIDE)
            cfg_now, _ = provider_config()
            info = ss.model_support.get(support_key(cfg_now))
            if info is None:
                st.caption("아직 확인하지 않음" + (" → 로컬 서버 연결 상태 모름" if cfg_now.kind == "local_openai" else ""))
            elif info["status"] == "error":
                st.error(("연결되지 않음. " if cfg_now.kind == "local_openai" else "확인 실패. ") + info["message"])
            else:
                sup = {"json_schema": "JSON 스키마 지원", "json_object": "JSON 객체 모드만 지원", "none": "구조화 출력 지원 표시 없음",
                       "unknown": "목록에서 이 모델을 찾지 못함"}[info["support"]]
                st.success(("연결됨. " if cfg_now.kind == "local_openai" else "") + f"모델 {info['count']}개 확인 · {sup}")
                if info.get("ids"):
                    st.caption("서버 모델: " + ", ".join(map(str, info["ids"])))
            mode_used, mode_note = service.resolve_structured_mode(ss.cfg_structured, (info or {}).get("support"))
            st.caption(f"이번 요청에 쓸 구조화 출력: **{mode_used}** ({mode_note})")


# ---------------------------------------------------------------- 상단(모든 화면 공통, 짧게)
st.markdown(
    '<div class="sfb-hero"><h1>외과 문항 학습 피드백 <span class="sfb-scope">외과 교육용 · 전문가 검토용</span></h1>'
    f'<p>미리 만들어 저장한 {len(ITEMS)}문항 · 모두 AI 초안(외과 전문의 검토 전) · 환자 정보는 입력하지 마세요</p></div>',
    unsafe_allow_html=True)
for kind, msg in ss.flash:
    getattr(st, kind)(msg)
ss.flash = []


# ---------------------------------------------------------------- 피드백 표시
def render_reasoning_segments(reasoning: str, segments: list[dict], sup: set, cor: set) -> str:
    out, cursor = [], 0
    for s in sorted(segments, key=lambda x: x["start"]):
        out.append(esc(reasoning[cursor:s["start"]]))
        cls = "both" if (s["id"] in sup and s["id"] in cor) else "good" if s["id"] in sup else "fix" if s["id"] in cor else "none"
        out.append(f'<span class="seg {cls}">{esc(reasoning[s["start"]:s["end"]])}<sup>{esc(s["id"])}</sup></span>')
        cursor = s["end"]
    out.append(esc(reasoning[cursor:]))
    return "".join(out).replace("\n", "<br>")


def ev_chips(local_ids: list[str], ev_map: dict) -> str:
    return "".join(f'<span class="evchip">{esc(e)} · {esc(ev_map.get(e, "?"))}</span>' for e in local_ids)


def render_feedback(run: dict, attempt: dict, item: dict, fresh: bool) -> None:
    inp = json.loads(run.get("input_json") or "{}")
    ev_map = inp.get("evidence_id_map", {})
    segments = inp.get("segments", [])
    seg_text = {s["id"]: attempt["reasoning"][s["start"]:s["end"]] for s in segments}
    report = json.loads(run.get("validation_json") or "{}")
    acc = report.get("accepted") or {}
    head = []
    if fresh:
        head.append(badge(f"이번 요청 결과 · 요청 #{run['request_no']}", "b-info"))
    else:
        head.append(badge(f"이전 실행 결과 · {to_local(run.get('finished_at') or run['started_at'])} · 요청 #{run['request_no']}", "b-prev"))
    head.append(badge(f"요청 모델 {run.get('requested_model')}", "b-diff"))
    head.append(badge(f"응답 모델 {run.get('returned_model') or '-'}", "b-diff"))
    if run.get("model_mismatch"):
        head.append(badge("요청·응답 모델 다름", "b-warn"))
    head.append(badge({"passed": "형식·ID 검사 통과", "partial": "일부 항목 거부됨"}.get(report.get("status"), "검사 실패"),
                      "b-ok" if report.get("status") == "passed" else "b-warn"))
    if run.get("latency_ms"):
        head.append(badge(f"{run['latency_ms'] / 1000:.1f}초", "b-diff"))
    st.markdown("".join(head), unsafe_allow_html=True)
    if not fresh:
        st.caption("이 결과는 이전에 저장된 실행 결과입니다. 지금 새로 생성한 응답이 아닙니다.")
    for w in report.get("warnings", []):
        if "모델" in w and "다릅니다" in w:
            st.warning(w)

    sup = acc.get("supported_parts", [])
    cor = acc.get("needs_correction", [])
    correct = bool(attempt["is_correct"])
    if attempt["reasoning_status"] == "no_reasoning":
        st.info("‘모름’으로 입력되어 학생 풀이 분석(맞는 부분·교정할 부분)은 생략했습니다. 프로그램은 오개념을 추정하지 않도록 지시하고, "
                "AI가 분석을 만들어 내면 거부합니다.")
    elif correct and cor:
        st.warning("정답을 골랐지만, 선택 이유에 교정할 부분이 있습니다.")
    elif (not correct) and sup:
        st.info("오답이지만, 선택 이유에 맞게 이해한 전제가 있습니다.")

    sup_ids = {s for b in sup for s in b["segment_ids"]}
    cor_ids = {s for b in cor for s in b["segment_ids"]}
    if segments:
        st.markdown('<div class="sfb-card"><h4>내 선택 이유 (프로그램이 원문 그대로 표시 · 초록=맞는 부분, 주황=교정할 부분)</h4>'
                    + render_reasoning_segments(attempt["reasoning"], segments, sup_ids, cor_ids) + "</div>",
                    unsafe_allow_html=True)

    def blocks_html(blocks: list, kind: str) -> str:
        if not blocks:
            if attempt["reasoning_status"] == "no_reasoning":
                return '<div class="sfb-muted">해당 없음(풀이 이유가 ‘모름’)</div>'
            return ('<div class="sfb-muted">AI가 이 부분을 제시하지 않았습니다. 실제로 해당 내용이 없는지, AI가 놓친 것인지 '
                    "검토가 필요합니다.</div>")
        parts = []
        for b in blocks:
            quotes = "".join(f'<div class="sfb-quote"><b>{esc(s)}</b> “{esc(seg_text.get(s, ""))}”</div>' for s in b["segment_ids"])
            tag = f' <span class="sfb-badge b-warn">{esc(ISSUE_TYPES.get(b.get("issue_type"), "기타"))}</span>' if kind == "fix" else ""
            parts.append(f"{quotes}<div>{esc(b['feedback'])}{tag}</div><div>{ev_chips(b['evidence_ids'], ev_map)}</div>")
        return '<hr style="margin:8px 0;border:none;border-top:1px dashed #DCE3EE">'.join(parts)

    c1, c2 = st.columns(2)
    c1.markdown(f'<div class="sfb-card good"><h4>✅ 맞게 이해한 부분</h4>{blocks_html(sup, "good")}</div>', unsafe_allow_html=True)
    c2.markdown(f'<div class="sfb-card fix"><h4>🛠 교정할 부분</h4>{blocks_html(cor, "fix")}</div>', unsafe_allow_html=True)
    if acc.get("tailored_explanation"):
        st.markdown(f'<div class="sfb-card"><h4>📘 나에게 맞춘 교정 설명</h4>{esc(acc["tailored_explanation"])}</div>',
                    unsafe_allow_html=True)
    ac = acc.get("answer_comparison")
    if ac:
        st.markdown(f'<div class="sfb-card key"><h4>선택한 답 vs 참고 정답</h4>{esc(ac["feedback"])}'
                    f'<div>{ev_chips(ac["evidence_ids"], ev_map)}</div></div>', unsafe_allow_html=True)
    c3, c4 = st.columns(2)
    topics_html = "".join(badge(t, "b-topic") for t in acc.get("review_topics", [])) or '<span class="sfb-muted">없음</span>'
    c3.markdown(f'<div class="sfb-card q"><h4>🔁 복습할 개념</h4>{topics_html}</div>', unsafe_allow_html=True)
    c4.markdown(f'<div class="sfb-card q"><h4>❓ 이해 확인 질문</h4>{esc(acc.get("check_question") or "없음")}</div>',
                unsafe_allow_html=True)
    used = acc.get("used_evidence_ids", [])
    ev_lines = []
    for local in used:
        gid = ev_map.get(local)
        ev = BANK["evidence"].get(gid)
        if not ev:
            ev_lines.append(f"<div><b>{esc(local)}</b> · {esc(gid)} — 현재 문제은행에서 찾을 수 없음</div>")
            continue
        src = BANK["sources"][ev["source_id"]]
        ev_lines.append(f'<div style="margin:6px 0"><span class="evchip">{esc(local)} · {esc(gid)}</span> {esc(ev["text_ko"])}'
                        f'<div class="sfb-muted">{esc(src["short_citation"])} · {esc(ev["location"])}</div></div>')
    st.markdown('<div class="sfb-card ev"><h4>📎 설명에 사용한 근거 (프로그램이 보관한 근거 요약을 표시 · 원문 그대로 아님)</h4>'
                + ("".join(ev_lines) or '<span class="sfb-muted">사용한 근거 없음</span>') + "</div>", unsafe_allow_html=True)
    if acc.get("limitations"):
        st.caption("AI가 적은 한계: " + acc["limitations"])
    st.caption(report.get("scope", ""))
    with st.expander("검사 상세 · 원문 응답 · 진단"):
        if report.get("rejected"):
            st.markdown("**거부되어 화면에 표시하지 않은 항목**")
            for r in report["rejected"]:
                st.write(f"- {r['section']}[{r['index']}]: " + "; ".join(r["reasons"]))
                st.json(r["item"], expanded=False)
        if report.get("warnings"):
            st.markdown("**경고**")
            for w in report["warnings"]:
                st.write("- " + w)
        st.markdown(f"구조화 출력: `{run.get('structured_mode')}` · 프롬프트 `{run.get('prompt_version')}` · "
                    f"문항 v{run.get('question_version')} · finish_reason `{run.get('finish_reason')}` · "
                    f"추론 데이터 존재: {'예(본문 저장 안 함)' if run.get('has_reasoning') else '아니오'}")
        st.markdown("사용량: `" + (run.get("usage_json") or "{}") + "`")
        st.markdown("HTTP 시도: `" + (run.get("http_attempts_json") or "[]") + "`")
        st.markdown("**원문 응답 (모델 출력 그대로)**")
        st.code(run.get("raw_output") or "", language="json")


def render_failure(run: dict) -> None:
    kind = run.get("error_kind") or "unknown"
    titles = {"json_format": "JSON 형식 오류", "validation": "응답 검사 실패", "unexpected": "예상하지 못한 오류"}
    title = titles.get(kind) or llm_client.ERROR_GUIDE.get(kind, kind).split(":")[0]
    st.error(f"**AI 요청 실패 · {title}** (요청 #{run['request_no']}, {to_local(run.get('finished_at') or run['started_at'])})\n\n"
             + (run.get("error_message") or ""))
    st.caption("입력한 답과 이유, 채점 기록은 그대로 저장되어 있습니다. 자동으로 다른 모델로 바꾸지 않았습니다. "
               "‘선택지별 해설’과 ‘연결된 근거 자료’ 탭은 AI 없이 그대로 볼 수 있습니다.")
    with st.expander("진단 정보"):
        st.markdown(f"요청 모델 `{run.get('requested_model')}` · 응답 모델 `{run.get('returned_model') or '-'}` · "
                    f"구조화 출력 `{run.get('structured_mode')}` · finish_reason `{run.get('finish_reason')}`")
        st.markdown("HTTP 시도: `" + (run.get("http_attempts_json") or "[]") + "`")
        if run.get("raw_output"):
            st.markdown("**원문 응답 (검토 전, 그대로 보존)**")
            st.code(run["raw_output"], language="json")


def usage_text(run_id: int | None) -> str:
    """OpenRouter가 돌려준 사용량(토큰·비용)이 기록에 있으면 짧게 붙인다. 없으면 빈 문자열."""
    if not run_id:
        return ""
    run = next((r for r in STORE.all_runs() if r["id"] == run_id), None)
    try:
        usage = json.loads((run or {}).get("usage_json") or "{}")
    except ValueError:
        return ""
    if not isinstance(usage, dict):
        return ""
    parts = []
    pt, ct = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if isinstance(pt, int) and isinstance(ct, int):
        parts.append(f"입력 {pt:,} · 출력 {ct:,}토큰")
    cost = usage.get("cost")
    if isinstance(cost, (int, float)) and cost > 0:
        parts.append(f"비용 약 ${cost:.4f}")
    return (" · " + " · ".join(parts)) if parts else ""


def ai_panel(item: dict, attempt: dict) -> None:
    cfg, mode = provider_config()
    ready = bool(cfg.model.strip()) and (cfg.kind != "openrouter" or bool(cfg.api_key.strip()))
    limit_msg = ""
    if PUBLIC and ready:
        limit_msg = ai_limit_message()
        if limit_msg:
            ready = False
    if PUBLIC:
        st.checkbox("이 문항·근거 요약·내 풀이가 외부 API(OpenRouter)로 전송됨을 확인했습니다. 환자 정보·개인정보는 입력하지 않았습니다.",
                    key="consent_external")
        consent = ss.consent_external
    elif cfg.kind == "openrouter":
        st.checkbox("이 문항·근거 요약·내 풀이가 외부 API(OpenRouter)로 전송되며 비용이 발생할 수 있음을 확인했습니다.",
                    key="consent_external")
        consent = ss.consent_external
    else:
        consent = True
        st.caption(f"연결 대상: 로컬 엔드포인트 {cfg.base_url}")

    req = ss.pop("ai_request", None)
    if req and req["attempt_id"] == attempt["id"]:
        if not (ready and consent):
            st.warning(limit_msg or "AI 설정(키·모델) 또는 전송 확인이 필요합니다.")
        elif PUBLIC and (taken_msg := ai_take()):
            st.warning(taken_msg)
        else:
            cfg_r, mode_r = provider_config(req.get("override"))
            support = (ss.model_support.get(support_key(cfg_r)) or {}).get("support")
            where = "OpenRouter(외부 AI 서비스)" if cfg_r.kind == "openrouter" else "로컬 AI 서버"
            with st.status(f"AI 피드백 요청 중 · {where}에 보냈고 응답을 기다리는 중입니다", expanded=True) as box:
                st.write(f"① 채점은 이미 끝났습니다(프로그램이 참고 정답과 비교). ② 지금은 {where}의 응답을 기다립니다.")
                speed = "무료 모델은 30초~2분 걸릴 수 있습니다." if (not PUBLIC or SERVER_MODEL_FREE) else "모델과 서비스 상황에 따라 수십 초 걸릴 수 있습니다."
                st.write(f"{speed} 최대 {cfg_r.timeout}초까지 기다리고, "
                         f"429·502·503 같은 일시 오류만 최대 {cfg_r.max_retries}회 다시 시도합니다. 이 화면을 닫지 마세요.")
                t0 = datetime.now()
                outcome = service.request_feedback(STORE, BANK, item, attempt, cfg_r, mode_r, req["expected"], support=support)
                secs = (datetime.now() - t0).total_seconds()
                if outcome.status == "success":
                    box.update(label=f"AI 피드백 도착 · {secs:.0f}초 걸림 · 형식 검사 통과{usage_text(outcome.run_id)}",
                               state="complete", expanded=False)
                elif outcome.status == "skipped_duplicate":
                    box.update(label="같은 요청이 이미 처리되었거나 진행 중이라 다시 보내지 않았습니다", state="complete", expanded=False)
                else:
                    box.update(label=f"AI 피드백 실패 · {secs:.0f}초 뒤 · 아래 안내를 보세요(채점 결과는 저장됨)",
                               state="error", expanded=False)
            if outcome.run_id:
                ss.fresh_runs.add(outcome.run_id)

    runs = STORE.runs_for_attempt(attempt["id"])
    last = runs[-1] if runs else None
    last_success = next((r for r in reversed(runs) if r["status"] == "success"), None)
    expected = last["id"] if last else None

    if last is None:
        if not ready:
            if limit_msg:
                st.info(limit_msg + " 채점·해설·기록은 그대로 쓸 수 있습니다.")
            elif PUBLIC:
                st.info("이 데모에서는 AI 맞춤 피드백이 꺼져 있습니다(서버에 키가 설정되지 않음). 채점·선택지별 해설·근거·기록은 그대로 쓸 수 있습니다.")
            else:
                st.info("AI 피드백을 받으려면 왼쪽 ‘⚙️ AI 연결 설정’에서 키와 모델을 입력하세요. API 없이도 채점·해설·기록은 그대로 쓸 수 있습니다.")
        st.button("AI 맞춤 피드백 요청", type="primary", disabled=not (ready and consent), key=f"ai_req_{attempt['id']}",
                  on_click=cb_request_ai, args=(attempt["id"], expected))
        return
    if last["status"] == "pending" and STORE.is_pending_alive(last):
        st.info("이 풀이에 대한 AI 요청이 처리 중입니다.")
        return
    if last["status"] == "success":
        render_feedback(last, attempt, item, fresh=last["id"] in ss.fresh_runs)
        with st.expander("설정을 바꿔 다시 요청하기"):
            st.caption("새 요청은 새 실행 기록으로 저장되며 이전 결과는 지워지지 않습니다. 비용이 발생할 수 있습니다.")
            st.button("새로 요청", key=f"ai_again_{attempt['id']}", disabled=not (ready and consent),
                      on_click=cb_request_ai, args=(attempt["id"], expected))
        return
    # 실패
    render_failure(last)
    b1, b2 = st.columns(2)
    b1.button("다시 요청", key=f"ai_retry_{attempt['id']}", disabled=not (ready and consent),
              on_click=cb_request_ai, args=(attempt["id"], expected))
    if last.get("error_kind") in ("structured_unsupported", "json_format", "validation", "bad_request_400", "not_found_404") \
            and not str(last.get("structured_mode", "")).startswith("off"):
        b2.button("구조화 출력 없이 다시 요청", key=f"ai_retry_off_{attempt['id']}", disabled=not (ready and consent),
                  on_click=cb_request_ai, args=(attempt["id"], expected, "off"))
    if last_success:
        st.markdown("---")
        st.markdown("**가장 최근 성공한 결과**")
        render_feedback(last_success, attempt, item, fresh=last_success["id"] in ss.fresh_runs)


# ---------------------------------------------------------------- 화면: 문제 풀이
def cb_nav(ids: list[str], step: int) -> None:
    """검색·필터 결과 안에서 이전/다음 문항으로 이동(끝에서는 처음으로 돌아감)."""
    if not ids:
        return
    if ss.current_qid in ids:
        i = (ids.index(ss.current_qid) + step) % len(ids)
    else:
        i = 0 if step > 0 else len(ids) - 1
    ss.current_qid = ids[i]
    ss.view = "문제 풀이"


def scope_label() -> str:
    return f"분야: {FIELD_NAME[ss.field]}" if ss.field else "전체 문항"


# ---------------------------------------------------------------- 화면: 처음 화면
def view_home() -> None:
    solved = _solved_ids()
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        with st.container(border=True):
            st.markdown('<div class="sfb-start"><h3><span class="no">1</span>분야별로 풀기</h3>'
                        f'<p>{len(FIELD_IDX)}개 분야 가운데 하나를 고르면 그 분야 문항만 차례로 풉니다.</p></div>',
                        unsafe_allow_html=True)
            st.button("📚 분야별로 풀기", key="home_start_field", type="primary", on_click=cb_go, args=(FIELD_VIEW,), **WIDE)
    with c2:
        with st.container(border=True):
            st.markdown('<div class="sfb-start"><h3><span class="no">2</span>전체 랜덤으로 풀기</h3>'
                        f'<p>전체 {len(ITEMS)}문항에서 아직 풀지 않은 문항을 무작위로 냅니다.</p></div>',
                        unsafe_allow_html=True)
            st.button("🎲 전체 랜덤으로 풀기", key="home_start_random", type="primary", on_click=cb_random_all, **WIDE)
    st.caption(f"이 브라우저에서 푼 문항 {len(solved)} / {len(ITEMS)} · 문항은 미리 저장된 것만 나오며, "
               "랜덤 버튼을 눌러도 AI가 새 문제를 만들지 않습니다.")
    st.divider()
    st.markdown('<div class="sfb-tools"><b>기타 도구</b> (문제를 시작하는 버튼이 아닙니다)</div>', unsafe_allow_html=True)
    t1, t2, t3 = st.columns(3)
    t1.button("🔎 검색으로 찾기", key="home_tool_search", on_click=cb_open_search, **WIDE)
    t2.button("📝 학습 기록·오답 보기", key="home_tool_history", on_click=cb_go, args=("학습 기록·오답 보기",), **WIDE)
    t3.button("ℹ️ 문제은행·출처 정보", key="home_tool_bank", on_click=cb_go, args=("문제은행 정보",), **WIDE)
    st.caption("풀이 기록은 " + ("이 브라우저 세션에만 저장되며 새로고침하면 사라집니다." if PUBLIC else "이 컴퓨터의 data 폴더에 저장됩니다.")
               + " AI 피드백의 의학적 정확성은 자동 검증되지 않습니다.")


def cb_open_search() -> None:
    ss.field = None
    ss.show_tools = True
    ss.view = SOLVE


# ---------------------------------------------------------------- 화면: 분야 선택(분야 색인)
def view_fields() -> None:
    st.button("← 처음 화면", key="fields_home", on_click=cb_go, args=(HOME,))
    st.markdown("#### 📚 분야별로 풀기")
    st.caption("분야 이름을 누르면 그 분야의 아직 풀지 않은 첫 문항으로 바로 갑니다. 괄호 안 숫자는 지금 풀 수 있는 문항 수입니다.")
    solved = _solved_ids()
    for n, f in enumerate(FIELD_IDX):
        if n % 3 == 0:                      # 한 줄에 3개씩(휴대폰에서는 한 줄씩 위에서 아래로, 순서 유지)
            cols = st.columns(3)
        done = sum(1 for it in field_items(ITEMS, f["key"]) if it["id"] in solved)
        with cols[n % 3]:
            st.button(f"{f['name']} ({f['count']}문항)", key=f"field_go_{f['key']}", on_click=cb_start_field,
                      args=(f["key"],), **WIDE, help=f["desc"] or None)
            st.markdown(f'<div class="sfb-muted" style="margin:-8px 0 10px 4px">{esc(f["desc"])}'
                        + (f" · 푼 문항 {done}" if done else "") + "</div>", unsafe_allow_html=True)
    st.caption(f"분야 {len(FIELD_IDX)}개 · 합계 {sum(f['count'] for f in FIELD_IDX)}문항 (문제은행 파일에서 실제로 불러온 문항 수)")


# ---------------------------------------------------------------- 화면: 문제 풀이
def filter_bar() -> None:
    """보조 도구: 지금 범위(분야/전체) 안에서 검색·난이도·최근 오답으로 좁힌다. 시작 버튼과 분리해 접어 둔다."""
    with st.expander("🔎 검색·필터 (보조 도구)", expanded=bool(ss.get("show_tools")) or FILTER_ON):
        c1, c2, c3 = st.columns([2.4, 1.3, 1.3], vertical_alignment="bottom")
        c1.text_input("검색 (제목·본문·키워드)", key="f_query", placeholder="예: 칼륨, 충수염, 비장")
        c2.multiselect("예상 난이도", DIFFICULTIES, key="f_diff", placeholder="전체")
        c3.toggle("최근 오답만", key="f_wrong_only")
        st.caption(f"{scope_label()} 안에서 찾습니다 · 결과 {len(FILTERED)}문항 / 이 범위 {len(POOL)}문항"
                   + (" · ‘이전/다음’은 검색 결과 안에서 움직입니다." if FILTER_ON else ""))


def nav_buttons() -> None:
    """이동 버튼 두 줄: [이전][다음] / [이 분야에서 랜덤][전체 랜덤]. 휴대폰에서도 한 줄에 두 개씩 놓이게 CSS로 고정."""
    with st.container(key="navrow1"):
        a, b = st.columns(2)
        a.button("◀ 이전", key="nav_prev", on_click=cb_nav, args=(FILTERED_IDS, -1), disabled=not FILTERED, **WIDE)
        b.button("다음 ▶", key="nav_next", on_click=cb_nav, args=(FILTERED_IDS, 1), disabled=not FILTERED, **WIDE)
    with st.container(key="navrow2"):
        if ss.field:
            c, d = st.columns(2)
            c.button("🎲 이 분야에서 랜덤", key="btn_random_field", on_click=cb_random_field, **WIDE,
                     help="지금 고른 분야 안에서만, 아직 풀지 않은 문항을 우선으로 고릅니다.")
        else:
            d = st.container()
        d.button("🎲 전체 랜덤", key="btn_random_all", on_click=cb_random_all, **WIDE,
                 help="분야 선택을 풀고 전체 문항에서, 아직 풀지 않은 문항을 우선으로 고릅니다.")


def view_solve() -> None:
    latest = STORE.latest_by_question()
    item = BY_ID.get(ss.current_qid) or (POOL[0] if POOL else ITEMS[0])
    qid = item["id"]
    pos = (FILTERED_IDS.index(qid) + 1) if qid in FILTERED_IDS else None
    h1, h2, h3 = st.columns([1, 2.2, 1.6], vertical_alignment="center")
    h1.button("← 처음 화면", key="btn_home", on_click=cb_go, args=(HOME,), **WIDE)
    h2.markdown(f'<div class="sfb-where"><b>{esc(scope_label())}</b>'
                + (f" · {pos} / {len(FILTERED)}번째" if pos else "") + (" (검색 결과 기준)" if FILTER_ON else "")
                + "</div>", unsafe_allow_html=True)
    if ss.field:
        h3.button("다른 분야 고르기", key="btn_fields", on_click=cb_go, args=(FIELD_VIEW,), **WIDE)
    nav_buttons()
    filter_bar()
    if not FILTERED:
        st.info("조건에 맞는 문항이 없습니다. 검색어를 줄이거나 필터를 해제해 보세요.")
    with st.expander(f"📋 이 범위 문항 목록 {len(FILTERED)}개 · 펼쳐서 고르기", expanded=False):
        for it in FILTERED:
            lt = latest.get(it["id"])
            mark = "" if not lt else (" · ✓ 최근 정답" if lt["is_correct"] else " · ✗ 최근 오답")
            a, b = st.columns([6, 1], vertical_alignment="center")
            a.markdown(f'<span class="sfb-listtitle">{esc(it["id"])} · {esc(it["title"])}</span>'
                       f'<span class="sfb-muted"> · {esc(FIELD_NAME.get(it.get("field"), it["topic"]))} · 난이도 {esc(it["difficulty_expected"])}{esc(mark)}</span>',
                       unsafe_allow_html=True)
            is_cur = it["id"] == ss.current_qid
            b.button("선택됨" if is_cur else "풀기", key=f"pick_{it['id']}", disabled=is_cur,
                     on_click=cb_select, args=(it["id"],), **WIDE)

    if qid not in FILTERED_IDS and FILTERED:
        st.caption("지금 문항은 검색·필터 결과 밖에 있습니다. 그대로 풀거나 ‘다음 ▶’으로 결과 안 문항으로 갈 수 있습니다.")
    st.markdown(f"#### {esc(item['title'])}")
    st.markdown(f'<span class="sfb-muted">{esc(qid)} · 문항 v{esc(item["version"])}</span> ' + item_badges(item),
                unsafe_allow_html=True)
    st.markdown(f'<div class="sfb-stem">{esc(item["stem"]).replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)
    attempt_id = ss.active_attempt.get(qid)
    attempt = STORE.get_attempt(attempt_id) if attempt_id else None
    if attempt is None:
        solve_form(item)
    else:
        result_view(item, attempt)


def solve_form(item: dict) -> None:
    qid = item["id"]
    tok = token_for(qid)
    ck, rk = f"choice_{qid}_{tok}", f"reason_{qid}_{tok}"
    if ck not in ss and rk not in ss:
        d = STORE.get_draft(qid)
        if d:
            ss[ck] = d["selected_choice"] if d["selected_choice"] in item["choices"] else None
            ss[rk] = d["reasoning"] or ""
            if d["selected_choice"] or (d["reasoning"] or "").strip():
                st.caption(f"작성 중이던 내용을 불러왔습니다 ({to_local(d['updated_at'])} 저장).")
    if ck not in ss:
        ss[ck] = None
    st.radio("답 선택", list("12345"), key=ck, format_func=lambda k: f"{k}. {item['choices'][k]}",
             on_change=cb_save_draft, args=(qid, tok))
    st.text_area("선택한 이유", key=rk, height=120, on_change=cb_save_draft, args=(qid, tok),
                 placeholder="왜 이 답을 골랐는지 자유롭게 적어주세요. 모르면 “모르겠습니다”라고 적어도 됩니다.")
    st.caption("제출 전에는 정답과 해설을 보여주지 않습니다. 입력 내용은 자동으로 임시 저장됩니다"
               + ("(이 브라우저 세션 전용, 새로고침하면 사라짐)." if PUBLIC else "(이 컴퓨터의 data 폴더)."))
    if ss.submit_error.get(qid):
        st.warning(ss.submit_error[qid])
    st.button("제출하고 채점하기", type="primary", key=f"submit_{qid}_{tok}", on_click=cb_submit, args=(qid, tok))
    lt = STORE.latest_by_question().get(qid)
    if lt:
        st.caption(f"이 문항의 최근 풀이: {to_local(lt['submitted_at'])} · {lt['selected_choice']}번 · "
                   f"{'정답' if lt['is_correct'] else '오답'} ({lt['attempt_no']}번째 풀이)")
        st.button("최근 풀이 결과 열기", key=f"open_latest_{qid}", on_click=cb_open_attempt, args=(qid, lt["id"]))


def result_view(item: dict, attempt: dict) -> None:
    qid = item["id"]
    if attempt["question_version"] != item["version"]:
        st.warning(f"이 풀이는 문항 v{attempt['question_version']} 기준입니다. 현재 문항은 v{item['version']}입니다.")
    correct = bool(attempt["is_correct"])
    label = answer_label(item)
    msg = (f"**{'정답' if correct else '오답'}** · 내 선택 {attempt['selected_choice']}번 · {label} {attempt['answer_key']}번 · "
           f"{to_local(attempt['submitted_at'])} 제출 (기록 #{attempt['id']})")
    (st.success if correct else st.error)(msg)
    if item["answer_key_status"] != "expert_reviewed":
        st.caption("참고 정답은 " + ("공개 자료를 근거로 AI가 작성한 초안으로 외과 전문의 검토 전입니다(스크립트 형식 점검만 함)."
                                    if item["origin"] == "new_generated"
                                    else "교재 내용을 근거로 AI가 새로 쓴 초안이며 전문가 검토 전입니다(2012년판 기준, 현행 권고와 다를 수 있음)."
                                    if is_textbook_draft(item) else "교재 해설 요약 기준이며 전문가 검토 전입니다."))
    st.markdown('<div class="sfb-quote"><b>내가 적은 이유</b><br>' + esc(attempt["reasoning"]).replace("\n", "<br>") + "</div>",
                unsafe_allow_html=True)

    src_label = ("AI 초안 · 미검토" if item["origin"] == "new_generated" else
                 "교재 근거 AI 초안 · 검토 전" if is_textbook_draft(item) else "교재 해설 요약 · 검토 전")
    tab_ai, tab_choice, tab_ev = st.tabs(["🤖 AI 맞춤 피드백", f"📄 선택지별 해설 ({src_label})", "📚 연결된 근거 자료"])
    with tab_choice:
        st.caption("문제은행에 문항과 함께 저장된 해설입니다. ‘AI 맞춤 피드백’과는 별개이며, 내 풀이 이유에 따라 달라지지 않습니다.")
        for k in "12345":
            is_key = k == item["answer_key"]
            picked = k == attempt["selected_choice"]
            text = item["correct_rationale"] if is_key else item["distractor_rationales"].get(k, "")
            evs = item["choice_evidence_map"].get(k, [])
            tag = (" <b>(참고 정답)</b>" if is_key else "") + (" <b>· 내 선택</b>" if picked else "")
            evtxt = ("".join(f'<span class="evchip">{esc(e)}</span>' for e in evs)
                     or '<span class="sfb-badge b-warn">근거 미연결</span>')
            st.markdown(f'<div class="sfb-choice {"key" if is_key else ""} {"picked" if picked and not is_key else ""}">'
                        f'<b>{k}. {esc(item["choices"][k])}</b>{tag}<div class="sfb-muted" style="color:#334155">{esc(text)}</div>'
                        f"<div>{evtxt}</div></div>", unsafe_allow_html=True)
    with tab_ev:
        for eid in item["evidence_ids"]:
            ev = BANK["evidence"][eid]
            src = BANK["sources"][ev["source_id"]]
            loc = ev["location"] if str(ev["location"]).startswith(src["short_citation"]) else f"{src['short_citation']} · {ev['location']}"
            ver = (ev.get("verification") or {}).get("status")
            vtxt = " · 위치 확인: 스크립트로 원문 섹션 일치 확인(의미 대조는 검토자 몫)" if ver == "section_matched_by_script" else ""
            st.markdown(f"- `{eid}` {esc(ev['text_ko'])}  \n  <span class='sfb-muted'>{esc(loc)} · "
                        f"{esc(src.get('url', ''))} · 이용 조건: {esc(src['license'])}{esc(vtxt)}</span>", unsafe_allow_html=True)
        st.caption("근거는 출처 원문을 읽고 한국어로 요약한 것이며 원문 그대로가 아닙니다. 쪽수가 없는 온라인 지침은 섹션 이름과 권고 번호로 위치를 적었습니다.")
    with tab_ai:
        ai_panel(item, attempt)
    st.divider()
    st.button("이 문항 다시 풀기 (이전 기록은 보존)", key=f"retry_q_{qid}", on_click=cb_retry_question, args=(qid,))


# ---------------------------------------------------------------- 화면: 학습 기록
def view_history() -> None:
    rows = STORE.attempts()
    st.markdown("#### 학습 기록 · 오답 복습")
    m1, m2, m3 = st.columns(3)
    m1.metric("전체 풀이 수", len(rows))
    m2.metric("풀어 본 문항 수", len({r["question_id"] for r in rows}))
    m3.metric("최근 풀이가 오답인 문항", len(wrong_ids))
    st.caption(("숫자는 이 브라우저 세션에 저장된 내 풀이 기록을 그대로 센 것입니다(새로고침하면 사라짐). " if PUBLIC else
                "숫자는 이 컴퓨터에 저장된 내 풀이 기록을 그대로 센 것입니다") + "(학습 효과나 정확도 지표가 아님).")

    st.markdown("##### 최근 오답 문항")
    latest = STORE.latest_by_question()
    wl = [latest[q] for q in latest if q in wrong_ids]
    if not wl:
        st.info("최근 풀이가 오답인 문항이 없습니다.")
    for r in wl:
        it = BY_ID.get(r["question_id"])
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.markdown(f"**{esc(r['question_id'])} · {esc(it['title'] if it else '(문제은행에 없음)')}**  \n"
                        f"<span class='sfb-muted'>{to_local(r['submitted_at'])} · 내 선택 {r['selected_choice']}번 · 참고 정답 "
                        f"{r['answer_key']}번 · {r['attempt_no']}번째 풀이</span>", unsafe_allow_html=True)
            if it:
                c2.button("결과 보기", key=f"h_open_{r['id']}", on_click=cb_open_attempt, args=(r["question_id"], r["id"]))
                c3.button("다시 풀기", key=f"h_retry_{r['id']}", on_click=cb_retry_question, args=(r["question_id"],))

    st.markdown("##### 전체 기록")
    if rows:
        df = pd.DataFrame([{
            "기록#": r["id"], "제출 시각": to_local(r["submitted_at"]), "문항": r["question_id"],
            "제목": BY_ID[r["question_id"]]["title"] if r["question_id"] in BY_ID else "",
            "문항 버전": r["question_version"], "몇 번째": r["attempt_no"], "최신": "최신" if r["is_latest"] else "",
            "선택": r["selected_choice"], "참고 정답": r["answer_key"], "정오": "정답" if r["is_correct"] else "오답",
            "이유": ("(모름) " if r["reasoning_status"] == "no_reasoning" else "") + r["reasoning"][:40],
            "AI": {"success": "성공", "failed": "실패", "pending": "처리 중", "interrupted": "중단"}.get(r["ai_status"], "-"),
        } for r in rows])
        st.dataframe(df, hide_index=True, **WIDE)
        opts = [r["id"] for r in rows if r["question_id"] in BY_ID]
        sel = st.selectbox("자세히 볼 기록", opts, key="h_detail", format_func=lambda i: f"#{i}")
        if sel:
            r = next(x for x in rows if x["id"] == sel)
            st.button("이 기록을 문제 풀이 화면에서 열기", key="h_open_sel", on_click=cb_open_attempt, args=(r["question_id"], sel))
    else:
        st.info("아직 풀이 기록이 없습니다.")

    st.markdown("##### 내보내기")
    c1, c2 = st.columns(2)
    c1.download_button("JSON 내보내기 (풀이+AI 실행 기록)", STORE.export_json(), file_name="study_records.json",
                       mime="application/json", key="dl_json", **WIDE)
    c2.download_button("CSV 내보내기 (풀이 기록)", STORE.export_attempts_csv(), file_name="study_attempts.csv",
                       mime="text/csv", key="dl_csv", **WIDE)
    st.caption("내보내기 파일에는 API 키가 들어가지 않습니다(애초에 저장하지 않음).")

    st.markdown("##### 기록 삭제")
    with st.container(border=True):
        if rows:
            st.selectbox("삭제할 기록", [r["id"] for r in rows], key="delete_attempt_id",
                         format_func=lambda i: f"#{i} · " + next(f"{x['question_id']} {to_local(x['submitted_at'])}" for x in rows if x["id"] == i))
            st.checkbox("이 기록과 연결된 AI 실행 기록도 함께 삭제됨을 확인합니다.", key="confirm_delete_one")
            st.button("선택한 기록 삭제", key="btn_delete_one", on_click=cb_delete_attempt)
        st.checkbox("모든 풀이 기록·AI 실행 기록·작성 중 초안을 삭제합니다(되돌릴 수 없음).", key="confirm_reset")
        st.button("전체 초기화", key="btn_reset", on_click=cb_reset_all)


# ---------------------------------------------------------------- 화면: AI 실행 기록
def view_runs() -> None:
    st.markdown("#### AI 실행 기록 · 진단")
    st.caption("저장 항목: 문항·프롬프트 버전, 요청/응답 모델, 시각, 입력(문항·근거 요약·풀이 조각), 원문 출력, 검사 결과, 오류, 사용량, 응답 시간. "
               "API 키와 모델의 비공개 추론 본문은 저장하지 않습니다.")
    runs = STORE.all_runs()
    if not runs:
        st.info("아직 AI 실행 기록이 없습니다.")
        return
    df = pd.DataFrame([{
        "실행#": r["id"], "시작": to_local(r["started_at"]), "기록#": r["attempt_id"], "문항": r["question_id"],
        "요청#": r["request_no"], "상태": r["status"], "요청 모델": r["requested_model"], "응답 모델": r["returned_model"],
        "모델 다름": "예" if r["model_mismatch"] else "", "구조화": (r["structured_mode"] or "").split(" ")[0],
        "응답(초)": round((r["latency_ms"] or 0) / 1000, 1) if r["latency_ms"] else None, "오류": r["error_kind"] or "",
        "검사": (json.loads(r["validation_json"]).get("status") if r["validation_json"] else ""),
    } for r in runs])
    st.dataframe(df, hide_index=True, **WIDE)
    sel = st.selectbox("자세히 볼 실행", [r["id"] for r in runs], key="run_detail", format_func=lambda i: f"실행 #{i}")
    r = next(x for x in runs if x["id"] == sel)
    st.markdown(f"프롬프트 `{r['prompt_version']}` · 앱 v{r['app_version']} · 문항 v{r['question_version']} · "
                f"구조화 출력 `{r['structured_mode']}` · finish_reason `{r['finish_reason']}`")
    st.markdown("연결 설정(키 제외)")
    st.json(json.loads(r["provider_json"] or "{}"), expanded=False)
    st.markdown("사용량 · HTTP 시도")
    st.code((r["usage_json"] or "{}") + "\n" + (r["http_attempts_json"] or "[]"), language="json")
    if r["error_message"]:
        st.error(r["error_message"])
    with st.expander("입력 (모델에 보낸 사례 JSON)"):
        st.json(json.loads(r["input_json"] or "{}"), expanded=False)
    with st.expander("원문 출력"):
        st.code(r["raw_output"] or "", language="json")
    with st.expander("검사 결과"):
        st.json(json.loads(r["validation_json"] or "{}"), expanded=False)


# ---------------------------------------------------------------- 화면: 문제은행 정보
def view_bank() -> None:
    st.markdown("#### 문제은행 정보")
    st.markdown(f"버전 `{BANK['bank_version']}` · {esc(BANK['dataset_status'])}")
    st.caption("기준 파일: data/question_bank.json (문항·해설·근거·출처를 미리 저장). 앱은 이 파일을 읽어 화면에 보여 줄 뿐, "
               "AI로 문제를 새로 만들지 않습니다. 아래 숫자는 이 파일에서 실제로 불러온 문항을 센 것입니다.")
    st.markdown("##### 분야별 문항 수")
    st.dataframe(pd.DataFrame([{"분야": f["name"], "다루는 내용": f["desc"], "문항 수": f["count"]} for f in FIELD_IDX]
                              + [{"분야": "합계", "다루는 내용": "", "문항 수": len(ITEMS)}]), hide_index=True, **WIDE)
    st.markdown("##### 문항 목록")
    df = pd.DataFrame([{"문항": it["id"], "분야": FIELD_NAME.get(it.get("field"), it["topic"]), "제목": it["title"],
                        "검토 상태": REVIEW_STATUSES[it["review"]["status"]],
                        "기계 점검": "스크립트 점검함" if it.get("qc") else "v3.0 점검",
                        "외과 전문의 검토": "아니오", "예상 난이도": it["difficulty_expected"],
                        "근거 수": len(it["evidence_ids"])} for it in ITEMS])
    st.dataframe(df, hide_index=True, **WIDE)
    st.caption("‘기계 점검’은 형식·중복·근거 위치를 프로그램으로 확인했다는 뜻이며, 의학적 정확성을 사람이 검토했다는 뜻이 아닙니다.")
    st.markdown("##### 출처와 이용 조건")
    sdf = pd.DataFrame([{"ID": k, "자료": v["title"], "이용 조건(확인한 범위)": v["license"], "확인일": v.get("checked_on") or "미확인",
                         "미확인 사항": " / ".join(v.get("unverified", []))} for k, v in BANK["sources"].items()])
    st.dataframe(sdf, hide_index=True, **WIDE)
    st.download_button("문제은행 Markdown 내려받기", export_md.render(BANK), file_name="QUESTION_BANK.md",
                       mime="text/markdown", key="dl_md")
    if not PUBLIC:
        st.button("QUESTION_BANK.md 다시 만들기", key="btn_md", on_click=cb_rebuild_md)


{HOME: view_home, FIELD_VIEW: view_fields, SOLVE: view_solve, "학습 기록·오답 보기": view_history,
 "AI 실행 기록": view_runs, "문제은행 정보": view_bank}.get(ss.view, view_home)()

# 처리되지 않은 AI 요청(다른 화면으로 이동 등)은 버린다 — 이후 화면 갱신에서 몰래 호출되지 않게.
ss.pop("ai_request", None)

if QUOTA_SLOT is not None:
    _mine, _total = ai_usage()
    QUOTA_SLOT.caption(f"{_who_label()} 오늘 남은 AI 요청: {max(0, LIMIT_PERSON - _mine)} / {LIMIT_PERSON}회 · "
                       f"서버 전체 오늘 남은 요청: {max(0, LIMIT_DAY - _total)} / {LIMIT_DAY}회")
