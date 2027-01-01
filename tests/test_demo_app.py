"""v3.4 검토용 데모 화면 흐름 테스트 (streamlit.testing AppTest + 가짜 서버, 외부 API 호출 없음).

확인하는 것
  - 처음 화면: 두 시작 경로(분야별로 풀기 / 전체 랜덤으로 풀기)와 '외과 교육용 · 전문가 검토용' 표시, 보조 도구 분리
  - 분야 색인: 실제 은행 분류와 문항 수, 누르면 그 분야 문항으로 이동
  - 이 분야에서 랜덤: 분야 밖으로 나가지 않음, 현재·이미 푼 문항을 피함, 다 풀면 안내
  - 전체 랜덤, 답 제출 → 채점, AI 피드백(가짜 서버) 성공·실패 상태 표시
  - 배포(공개) 모드 보안: 서버 키가 화면·세션에 나오지 않음, 방문자별 기록 분리, 유료 모델 차단
  - v3.4 유료 모델: ALLOW_PAID_MODEL 이 있을 때만 호출, 출력 상한·사용량 표시, 접속 코드 화면, 1인 하루 한도
실행:  python -m unittest tests.test_demo_app -v
"""
import json
import os
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

from core import config  # noqa: E402
from core.bank import load_bank  # noqa: E402
from tests.fake_llm_server import FakeLLM, chat_body  # noqa: E402

APP = str(ROOT / "app.py")
SECRET = "sk-test-FAKEKEY-not-a-real-key-0000"
BANK = load_bank()
ITEMS = BANK["items"]
BY = {i["id"]: i for i in ITEMS}
FIELD_COUNT = Counter(i["field"] for i in ITEMS)
REASON = "칼슘이 칼륨을 세포 안으로 넣어서 혈청 칼륨이 내려갔다고 생각했습니다."


def all_text(at) -> str:
    parts = []
    for coll in (at.markdown, at.success, at.error, at.warning, at.info, at.caption, at.toast):
        parts += [str(e.value) for e in coll]
    for coll in (at.text_input, at.text_area):
        parts += [str(e.value) for e in coll]
    parts += [str(e.label) for e in at.expander]
    try:
        parts += [str(e.label) for e in at.status]
    except Exception:
        pass
    return "\n".join(parts)


def fb_ok() -> dict:
    return {"supported_parts": [], "needs_correction": [{"segment_ids": ["S1"], "issue_type": "wrong_link",
                                                          "feedback": "칼슘은 막 안정화만 합니다.", "evidence_ids": ["E1"]}],
            "answer_comparison": {"feedback": "참고 정답과 비교했습니다.", "evidence_ids": ["E1"]},
            "tailored_explanation": "칼슘과 칼륨 저하 치료를 구분하세요.", "review_topics": ["고칼륨혈증 치료 순서"],
            "check_question": "칼슘 투여 뒤 칼륨을 낮추는 치료는?", "limitations": "근거 요약 기준"}


class DemoApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.pop("SFB_LOCAL_MODE", None)      # 배포(공개) 모드로 시험
        os.environ.pop("SFB_BANK_PATH", None)
        cls.srv = FakeLLM()
        cls._orig_base = config.OPENROUTER_BASE_URL

    @classmethod
    def tearDownClass(cls):
        cls.srv.close()
        config.OPENROUTER_BASE_URL = cls._orig_base

    def setUp(self):
        import streamlit as _st
        _st.cache_resource.clear()                   # 하루 횟수 계산을 시험마다 새로 시작
        self.srv.script.clear()
        self.srv.hits = 0
        self.srv.requests.clear()
        self.srv.default = None
        os.environ.pop("OPENROUTER_API_KEY", None)

    def app(self, secrets: dict | None = None) -> AppTest:
        at = AppTest.from_file(APP, default_timeout=60)
        for k, v in (secrets or {}).items():
            at.secrets[k] = v
        at.run()
        self.assertFalse(at.exception, at.exception)
        return at

    def click(self, at, key):
        at.button(key=key).click().run()
        self.assertFalse(at.exception, at.exception)

    def answer_current(self, at, choice=None, reasoning=REASON):
        qid = at.session_state["current_qid"]
        tok = at.session_state["tokens"][qid]
        at.radio(key=f"choice_{qid}_{tok}").set_value(choice or "1")
        at.text_area(key=f"reason_{qid}_{tok}").input(reasoning)
        self.click(at, f"submit_{qid}_{tok}")
        return qid, at.session_state["active_attempt"][qid]

    def open_item(self, at, qid):
        at.session_state["current_qid"] = qid
        at.session_state["view"] = "문제 풀이"
        at.run()
        self.assertFalse(at.exception, at.exception)

    # 1. 처음 화면
    def test_home_two_start_paths(self):
        at = self.app()
        self.assertEqual(at.session_state["view"], "처음 화면")
        start_f, start_r = at.button(key="home_start_field"), at.button(key="home_start_random")
        self.assertEqual(start_f.label, "📚 분야별로 풀기")
        self.assertEqual(start_r.label, "🎲 전체 랜덤으로 풀기")
        self.assertEqual((start_f.proto.type, start_r.proto.type), ("primary", "primary"))
        txt = all_text(at)
        self.assertIn("외과 교육용 · 전문가 검토용", txt)
        self.assertIn(f"미리 만들어 저장한 {len(ITEMS)}문항", txt)
        self.assertIn(f"전체 {len(ITEMS)}문항에서 아직 풀지 않은 문항을 무작위로", txt)
        # 보조 도구는 시작 버튼과 다른 종류(secondary)로, 구분선 아래 '기타 도구'에 있다
        for k in ("home_tool_search", "home_tool_history", "home_tool_bank"):
            self.assertEqual(at.button(key=k).proto.type, "secondary")
        self.assertIn("기타 도구", txt)
        # 시작 전에는 문제 본문·선택지가 그려지지 않는다
        self.assertFalse(any(r.key and r.key.startswith("choice_") for r in at.radio))

    # 2. 분야 색인과 바로 이동
    def test_field_index_counts_and_jump(self):
        at = self.app()
        self.click(at, "home_start_field")
        self.assertEqual(at.session_state["view"], "분야 선택")
        for f in BANK["field_order"]:
            b = at.button(key=f"field_go_{f['key']}")
            self.assertEqual(b.label, f"{f['name']} ({FIELD_COUNT[f['key']]}문항)")
        self.assertIn(f"합계 {len(ITEMS)}문항", all_text(at))
        key = max(FIELD_COUNT, key=FIELD_COUNT.get)
        self.click(at, f"field_go_{key}")
        self.assertEqual(at.session_state["view"], "문제 풀이")
        self.assertEqual(at.session_state["field"], key)
        self.assertEqual(BY[at.session_state["current_qid"]]["field"], key)
        self.assertIn(f"이 범위 문항 목록 {FIELD_COUNT[key]}개", all_text(at))
        picks = {b.key for b in at.button if b.key and b.key.startswith("pick_")}
        self.assertEqual(picks, {f"pick_{i['id']}" for i in ITEMS if i["field"] == key})

    # 3. 이 분야에서 랜덤: 분야 안에서만, 현재·이미 푼 문항을 피하고, 다 풀면 안내
    def test_field_random_avoids_solved_then_notifies(self):
        at = self.app()
        key = "GB"
        n = FIELD_COUNT[key]
        self.click(at, "home_start_field")
        self.click(at, f"field_go_{key}")
        solved = []
        for _ in range(n):
            qid, _aid = self.answer_current(at)
            self.assertNotIn(qid, solved)
            solved.append(qid)
            self.assertIn("참고 정답", all_text(at))           # 채점 결과가 보인다
            self.click(at, "btn_random_field")
            nxt = at.session_state["current_qid"]
            self.assertEqual(BY[nxt]["field"], key)
            self.assertNotEqual(nxt, qid)
            if len(solved) < n:
                self.assertNotIn(nxt, solved)
        self.assertEqual(sorted(solved), sorted(i["id"] for i in ITEMS if i["field"] == key))
        self.assertIn("모두 한 번씩 풀었습니다", all_text(at))

    # 4. 전체 랜덤: 분야 선택과 검색을 풀고 전체에서 고른다
    def test_all_random_clears_field_and_filters(self):
        at = self.app()
        self.click(at, "home_start_field")
        self.click(at, "field_go_TR")
        at.text_input(key="f_query").input("비장").run()
        first = at.session_state["current_qid"]
        self.click(at, "btn_random_all")
        self.assertIsNone(at.session_state["field"])
        self.assertEqual(at.text_input(key="f_query").value, "")
        self.assertNotEqual(at.session_state["current_qid"], first)
        self.assertIn("전체 문항", all_text(at))
        self.assertFalse(any(b.key == "btn_random_field" for b in at.button))   # 분야를 풀면 '이 분야에서 랜덤'은 숨김
        at2 = self.app()
        self.click(at2, "home_start_random")
        self.assertEqual(at2.session_state["view"], "문제 풀이")
        self.assertIn(at2.session_state["current_qid"], BY)

    # 5. 검색은 보조 도구(접힌 영역)에 있고, 지금 범위 안에서 찾는다
    def test_search_is_secondary_tool(self):
        at = self.app()
        self.click(at, "home_tool_search")
        self.assertEqual(at.session_state["view"], "문제 풀이")
        self.assertTrue(any("검색·필터 (보조 도구)" in e.label for e in at.expander))
        at.text_input(key="f_query").input("비장").run()
        hits = [i for i in ITEMS if "비장" in (i["title"] + i["stem"] + " ".join(i["keywords"]))]
        self.assertIn(f"결과 {len(hits)}문항", all_text(at))

    # 6. 배포 모드: 교재 유래 없음, 키 입력칸 없음, AI 꺼짐 안내, 채점은 동작
    def test_public_mode_without_key(self):
        at = self.app()
        self.assertTrue(all(i["origin"] == "new_generated" for i in ITEMS))
        keys = {w.key for w in at.text_input}
        self.assertNotIn("cfg_key", keys)
        self.open_item(at, "FL-002")
        _, aid = self.answer_current(at, "2")
        self.assertIn("오답", all_text(at))
        self.assertTrue(at.button(key=f"ai_req_{aid}").disabled)
        self.assertIn("AI 맞춤 피드백이 꺼져 있습니다", all_text(at))

    # 7. 서버 키는 화면·세션 어디에도 나오지 않는다
    def test_secret_never_rendered(self):
        os.environ["OPENROUTER_API_KEY"] = SECRET
        at = self.app({"OPENROUTER_API_KEY": SECRET})
        self.open_item(at, "FL-002")
        self.answer_current(at, "2")
        for view in ["처음 화면", "분야 선택", "학습 기록·오답 보기", "AI 실행 기록", "문제은행 정보", "문제 풀이"]:
            at.session_state["view"] = view
            at.run()
            self.assertFalse(at.exception, at.exception)
            self.assertNotIn(SECRET, all_text(at))
        dump = json.dumps({k: str(at.session_state[k]) for k in at.session_state}, ensure_ascii=False)
        self.assertNotIn(SECRET, dump)

    # 8. AI 피드백(가짜 서버): 성공하면 상태가 '도착'으로 바뀌고 피드백이 보인다
    def test_ai_feedback_success_status(self):
        config.OPENROUTER_BASE_URL = self.srv.base_url
        try:
            at = self.app({"OPENROUTER_API_KEY": SECRET})
            self.srv.default = {"status": 200, "body": chat_body(json.dumps(fb_ok(), ensure_ascii=False),
                                                                 model=config.DEFAULT_OPENROUTER_MODEL)}
            self.open_item(at, "FL-002")
            _, aid = self.answer_current(at, "2")
            at.checkbox(key="consent_external").check().run()
            self.click(at, f"ai_req_{aid}")
            txt = all_text(at)
            self.assertEqual(self.srv.hits, 1)
            self.assertEqual(self.srv.requests[0]["auth"], f"Bearer {SECRET}")
            self.assertIn("AI 피드백 도착", txt)
            self.assertIn("교정할 부분", txt)
            sent = json.loads(self.srv.requests[0]["payload"]["messages"][1]["content"])
            self.assertEqual(sent["question_id"], "FL-002")
            self.assertEqual(sent["grading_by_program"], "오답")          # 채점은 프로그램이 먼저 한다
            self.assertNotIn(SECRET, txt)
        finally:
            config.OPENROUTER_BASE_URL = self._orig_base

    # 9. AI 오류: 실패 상태와 이유가 보이고 채점 기록은 남는다
    def test_ai_failure_status(self):
        config.OPENROUTER_BASE_URL = self.srv.base_url
        try:
            at = self.app({"OPENROUTER_API_KEY": SECRET})
            self.srv.push({"status": 503, "body": {"error": {"message": "temporarily unavailable"}}},
                          {"status": 503, "body": {"error": {"message": "temporarily unavailable"}}},
                          {"status": 503, "body": {"error": {"message": "temporarily unavailable"}}})
            self.open_item(at, "FL-002")
            _, aid = self.answer_current(at, "2")
            at.checkbox(key="consent_external").check().run()
            self.click(at, f"ai_req_{aid}")
            txt = all_text(at)
            self.assertIn("AI 피드백 실패", txt)
            self.assertIn("AI 요청 실패", txt)
            self.assertIn("제공업체 서버 오류", txt)
            self.assertIn("오답", txt)                                      # 채점 결과는 그대로
            self.assertTrue(at.button(key=f"ai_retry_{aid}"))
        finally:
            config.OPENROUTER_BASE_URL = self._orig_base

    # 10. 방문자(세션)마다 기록이 분리된다
    def test_sessions_isolated(self):
        a = self.app()
        self.open_item(a, "FL-002")
        self.answer_current(a, "2")
        a.session_state["view"] = "학습 기록·오답 보기"
        a.run()
        self.assertEqual(a.metric[0].value, "1")
        b = self.app()
        b.session_state["view"] = "학습 기록·오답 보기"
        b.run()
        self.assertEqual(b.metric[0].value, "0")
        self.assertNotEqual(a.session_state["_demo_db"], b.session_state["_demo_db"])

    # 11. 무료 모델이 아니면 운영자 키로 호출하지 않는다
    def test_paid_model_blocked(self):
        at = self.app({"OPENROUTER_API_KEY": SECRET, "OPENROUTER_MODEL": "openai/gpt-5"})
        self.open_item(at, "FL-002")
        _, aid = self.answer_current(at, "2")
        self.assertIn("무료 모델(:free)이 아니어서", all_text(at) + "".join(str(w.value) for w in at.sidebar.warning))
        self.assertTrue(at.button(key=f"ai_req_{aid}").disabled)

    # 12. 운영자가 ALLOW_PAID_MODEL 을 켜면 유료 모델로 호출하고, 출력 상한과 사용량을 보여 준다
    def test_paid_model_allowed_with_flag(self):
        config.OPENROUTER_BASE_URL = self.srv.base_url
        paid = "anthropic/claude-sonnet-5.5"
        try:
            at = self.app({"OPENROUTER_API_KEY": SECRET, "OPENROUTER_MODEL": paid, "ALLOW_PAID_MODEL": True})
            self.srv.default = {"status": 200, "body": chat_body(
                json.dumps(fb_ok(), ensure_ascii=False), model=paid,
                usage={"prompt_tokens": 3500, "completion_tokens": 900, "total_tokens": 4400, "cost": 0.016})}
            self.assertIn("유료 모델", "".join(str(m.value) for m in at.sidebar.markdown))
            self.open_item(at, "FL-002")
            _, aid = self.answer_current(at, "2")
            at.checkbox(key="consent_external").check().run()
            self.click(at, f"ai_req_{aid}")
            self.assertEqual(self.srv.hits, 1)
            sent = self.srv.requests[0]["payload"]
            self.assertEqual(sent["model"], paid)
            self.assertEqual(sent["max_tokens"], config.PAID_MAX_OUTPUT_TOKENS)
            txt = all_text(at)
            self.assertIn("AI 피드백 도착", txt)
            self.assertIn("비용 약 $0.0160", txt)
            self.assertIn("입력 3,500 · 출력 900토큰", txt)
            side = "".join(str(c.value) for c in at.sidebar.caption)
            self.assertIn("오늘 남은 AI 요청: 29 / 30회", side)          # 이번 요청이 바로 반영된다
            self.assertIn("299 / 300회", side)
            self.assertNotIn(SECRET, txt)
        finally:
            config.OPENROUTER_BASE_URL = self._orig_base

    # 13. 접속 코드: 맞는 코드 전에는 문항이 보이지 않고, 코드 값은 화면·세션에 남지 않는다
    def test_access_code_gate(self):
        code = "surg-7Q4m-x2"
        at = self.app({"ACCESS_CODES": {"reviewer01": code}})
        txt = all_text(at)
        self.assertIn("접속 코드를 입력하세요", txt)
        self.assertNotIn("분야별로 풀기", txt)
        at.text_input(key="gate_code").input("wrong-code")
        at.button[0].click().run()
        self.assertIn("코드가 맞지 않습니다", all_text(at))
        self.assertNotIn("분야별로 풀기", all_text(at))
        at.text_input(key="gate_code").input(code)
        at.button[0].click().run()
        self.assertFalse(at.exception, at.exception)
        txt = all_text(at)
        self.assertIn("분야별로 풀기", txt)
        self.assertEqual(at.session_state["reviewer"], "reviewer01")
        dump = json.dumps({k: str(at.session_state[k]) for k in at.session_state}, ensure_ascii=False)
        self.assertNotIn(code, dump)
        self.assertNotIn(code, txt)

    # 13-2. 코드를 연속으로 틀리면 잠시 막는다
    def test_access_code_lockout(self):
        at = self.app({"ACCESS_CODES": {"reviewer01": "surg-7Q4m-x2"}})
        for _ in range(config.ACCESS_FAIL_LIMIT):
            at.text_input(key="gate_code").input("nope-0000")
            at.button[0].click().run()
        self.assertIn("코드를 여러 번 틀렸습니다", all_text(at))
        self.assertEqual(len(at.text_input), 0)               # 기다리는 동안 입력칸 없음

    # 14. 접속 코드별 하루 한도: 새로고침(새 세션)해도 같은 코드면 이어서 센다
    def test_per_person_limit_follows_code(self):
        config.OPENROUTER_BASE_URL = self.srv.base_url
        paid = "anthropic/claude-sonnet-5.5"
        sec = {"OPENROUTER_API_KEY": SECRET, "OPENROUTER_MODEL": paid, "ALLOW_PAID_MODEL": "true",
               "AI_LIMIT_PER_PERSON_PER_DAY": 1, "ACCESS_CODES": {"reviewer01": "code-aaaa11", "reviewer02": "code-bbbb22"}}
        try:
            self.srv.default = {"status": 200, "body": chat_body(json.dumps(fb_ok(), ensure_ascii=False), model=paid)}

            def login(code):
                at = self.app(sec)
                at.text_input(key="gate_code").input(code)
                at.button[0].click().run()
                self.assertFalse(at.exception, at.exception)
                return at

            a = login("code-aaaa11")
            self.open_item(a, "FL-002")
            _, aid = self.answer_current(a, "2")
            a.checkbox(key="consent_external").check().run()
            self.click(a, f"ai_req_{aid}")
            self.assertEqual(self.srv.hits, 1)

            b = login("code-aaaa11")                      # 같은 사람이 새로고침한 경우
            self.open_item(b, "FL-002")
            _, bid = self.answer_current(b, "2")
            self.assertTrue(b.button(key=f"ai_req_{bid}").disabled)
            self.assertIn("오늘 쓸 수 있는 AI 요청 1회를 모두 썼습니다", all_text(b))

            c = login("code-bbbb22")                      # 다른 검토자는 따로 센다
            self.open_item(c, "FL-002")
            _, cid = self.answer_current(c, "2")
            c.checkbox(key="consent_external").check().run()
            self.click(c, f"ai_req_{cid}")
            self.assertEqual(self.srv.hits, 2)
        finally:
            config.OPENROUTER_BASE_URL = self._orig_base

    # 15. OpenRouter 키 사용 한도(403 Key limit exceeded)는 예산 소진으로 안내한다
    def test_key_limit_message(self):
        config.OPENROUTER_BASE_URL = self.srv.base_url
        try:
            at = self.app({"OPENROUTER_API_KEY": SECRET, "OPENROUTER_MODEL": "anthropic/claude-sonnet-5.5",
                           "ALLOW_PAID_MODEL": True})
            self.srv.push({"status": 403, "body": {"error": {"message": "Key limit exceeded"}}})
            self.open_item(at, "FL-002")
            _, aid = self.answer_current(at, "2")
            at.checkbox(key="consent_external").check().run()
            self.click(at, f"ai_req_{aid}")
            txt = all_text(at)
            self.assertIn("AI 피드백 실패", txt)
            self.assertIn("사용 한도 도달(403)", txt)
            self.assertEqual(self.srv.hits, 1)                       # 재시도하지 않음
        finally:
            config.OPENROUTER_BASE_URL = self._orig_base


if __name__ == "__main__":
    unittest.main()
