"""핵심 모듈 테스트 (외부 API 호출 없음 — 가짜 로컬 서버 사용).

실행:  python -m unittest discover -s tests -v
"""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import config, export_md, llm_client, service  # noqa: E402
from core.bank import filter_items, load_bank, pick_random, validate_bank  # noqa: E402
from core.feedback import analyze_raw, build_case, parse_json_text, ParseError  # noqa: E402
from core.segmenter import is_no_reasoning, segment_reasoning  # noqa: E402
from core.storage import Store  # noqa: E402
from tests.fake_llm_server import FakeLLM, chat_body  # noqa: E402

BANK = load_bank()
ITEMS = BANK["items"]
BY = {it["id"]: it for it in ITEMS}
# v3.4: 교재 유래 Q01이 빠졌으므로, 검사기·저장소 테스트에는 근거가 3개 이상이고 참고 정답이 1·2번이 아닌 문항을 쓴다
CORE = next(i["id"] for i in ITEMS if len(i["evidence_ids"]) >= 3 and i["answer_key"] not in ("1", "2"))
SECRET = "sk-test-FAKEKEY-not-a-real-key-1234"


def good_feedback(**over):
    d = {"supported_parts": [{"segment_ids": ["S1"], "feedback": "혈류량 비율은 맞습니다.", "evidence_ids": ["E1"]}],
         "needs_correction": [{"segment_ids": ["S2"], "issue_type": "wrong_link", "feedback": "산소 공급은 절반씩입니다.",
                               "evidence_ids": ["E2"]}],
         "answer_comparison": {"feedback": "3번이 참고 정답입니다.", "evidence_ids": ["E2", "E3"]},
         "tailored_explanation": "혈류량과 산소 공급 비율을 구분하세요.", "review_topics": ["간 혈류"],
         "check_question": "간동맥과 간문맥의 산소 공급 비율은?", "limitations": "교재 요약 기준"}
    d.update(over)
    return d


PORTAL = "간문맥으로 들어오는 혈액량이 많으니까 산소도 주로 간문맥이 공급한다고 생각했습니다"


class TestBankAndFilters(unittest.TestCase):
    def test_bank_valid_and_counts(self):
        self.assertEqual(validate_bank(BANK), [])
        new = [i for i in ITEMS if i["origin"] == "new_generated"]
        self.assertEqual(len(new), len(ITEMS))                      # v3.4 검토용 데모: 교재 유래 문항 없음
        self.assertEqual(len([i for i in ITEMS if i["origin"] == "legacy_textbook"]), 0)
        for it in new:
            self.assertNotEqual(it["answer_key_status"], "expert_reviewed")
            self.assertFalse(it["distribution"]["public_allowed"])
            self.assertIsNone(it["difficulty_empirical"])

    def test_filter_combinations_return_only_matching(self):
        rng = random.Random(0)
        topics = sorted({i["topic"] for i in ITEMS})
        for _ in range(300):
            q = rng.choice(["", "칼륨", "쇼크", "콜라겐", "수술 부위", "젖산 승압제", "없는단어xyz", "SSI"])
            ts = rng.sample(topics, rng.randint(0, 2))
            ds = rng.sample(["상", "중", "하"], rng.randint(0, 2))
            os_ = rng.sample(["new_generated", "legacy_textbook"], rng.randint(0, 1))
            res = filter_items(ITEMS, q, ts, ds, os_)
            terms = q.lower().split()
            for it in res:
                hay = " ".join([it["title"], it["stem"], " ".join(it["keywords"])]).lower()
                self.assertTrue(all(t in hay for t in terms))
                if ts:
                    self.assertIn(it["topic"], ts)
                if ds:
                    self.assertIn(it["difficulty_expected"], ds)
                if os_:
                    self.assertIn(it["origin"], os_)
            # 결과 밖 문항은 조건을 하나 이상 어겨야 한다
            for it in ITEMS:
                if it in res:
                    continue
                hay = " ".join([it["title"], it["stem"], " ".join(it["keywords"])]).lower()
                ok = all(t in hay for t in terms) and (not ts or it["topic"] in ts) and \
                    (not ds or it["difficulty_expected"] in ds) and (not os_ or it["origin"] in os_)
                self.assertFalse(ok, it["id"])

    def test_specific_combo(self):
        res = filter_items(ITEMS, "칼륨", ["수액·전해질"], ["중"])
        self.assertEqual([i["id"] for i in res], ["FL-002"])
        self.assertEqual(filter_items(ITEMS, "없는단어xyz"), [])

    def test_random_within_filter(self):
        pool = filter_items(ITEMS, "", ["상처 치유"])
        ids = {i["id"] for i in pool}
        for s in range(50):
            self.assertIn(pick_random(pool, rng=random.Random(s))["id"], ids)
        self.assertIsNone(pick_random([]))


class TestSegmenter(unittest.TestCase):
    def test_premise_and_conclusion_split(self):
        segs = segment_reasoning(PORTAL)
        self.assertEqual([s.text for s in segs], ["간문맥으로 들어오는 혈액량이 많으니까", "산소도 주로 간문맥이 공급한다고 생각했습니다"])
        for s in segs:
            self.assertEqual(PORTAL[s.start:s.end], s.text)

    def test_unknown(self):
        for t in ["모르겠습니다", "잘 모르겠어요", "모르겠음", "찍었습니다", "몰라서 찍었어요"]:
            self.assertTrue(is_no_reasoning(t), t)
        for t in [PORTAL, "잘 모르겠지만 간동맥이 더 중요할 것 같아서 골랐습니다"]:
            self.assertFalse(is_no_reasoning(t), t)


class TestValidator(unittest.TestCase):
    def setUp(self):
        self.item = BY[CORE]
        self.case = build_case(self.item, BANK, "2", PORTAL)

    def test_pass(self):
        _, rep = analyze_raw(json.dumps(good_feedback(), ensure_ascii=False), self.case)
        self.assertEqual(rep["status"], "passed", rep)
        self.assertEqual(rep["accepted"]["used_evidence_ids"], ["E1", "E2", "E3"])

    def test_nonexistent_segment_id_rejected(self):
        fb = good_feedback(needs_correction=[{"segment_ids": ["S9"], "issue_type": "wrong_link", "feedback": "x", "evidence_ids": ["E2"]}])
        _, rep = analyze_raw(json.dumps(fb, ensure_ascii=False), self.case)
        self.assertEqual(rep["status"], "partial")
        self.assertIn("존재하지 않는 학생 풀이 ID: S9", rep["rejected"][0]["reasons"][0])
        self.assertEqual(rep["accepted"]["needs_correction"], [])

    def test_nonexistent_evidence_id_rejected(self):
        fb = good_feedback(supported_parts=[{"segment_ids": ["S1"], "feedback": "x", "evidence_ids": ["E7"]}],
                           answer_comparison={"feedback": "y", "evidence_ids": ["E99"]})
        _, rep = analyze_raw(json.dumps(fb, ensure_ascii=False), self.case)
        reasons = [r for x in rep["rejected"] for r in x["reasons"]]
        self.assertTrue(any("E7" in r for r in reasons) and any("E99" in r for r in reasons))
        self.assertIsNone(rep["accepted"]["answer_comparison"])

    def test_paraphrased_quote_not_displayed(self):
        fb = good_feedback()
        fb["needs_correction"][0]["student_quote"] = "산소도 주로 간문맥이 공급한다고 생각했다"  # 어미 변경
        _, rep = analyze_raw(json.dumps(fb, ensure_ascii=False), self.case)
        self.assertEqual(rep["status"], "passed")  # v2.3에서는 전체 실패하던 경우
        self.assertNotIn("student_quote", rep["accepted"]["needs_correction"][0])
        self.assertTrue(any("student_quote" in w for w in rep["warnings"]))

    def test_no_reasoning_analysis_rejected(self):
        case = build_case(self.item, BANK, "2", "모르겠습니다")
        self.assertEqual(case.reasoning_status, "no_reasoning")
        self.assertEqual(case.payload["student_segments"], [])
        _, rep = analyze_raw(json.dumps(good_feedback(), ensure_ascii=False), case)
        self.assertEqual(rep["status"], "partial")
        self.assertTrue(all("모름" in r["reasons"][0] for r in rep["rejected"]))
        ok = good_feedback(supported_parts=[], needs_correction=[])
        _, rep2 = analyze_raw(json.dumps(ok, ensure_ascii=False), case)
        self.assertEqual(rep2["status"], "passed")

    def test_json_format(self):
        raw = "```json\n" + json.dumps(good_feedback(), ensure_ascii=False) + "\n```"
        _, rep = analyze_raw(raw, self.case)
        self.assertEqual(rep["status"], "passed")
        _, rep = analyze_raw(json.dumps(good_feedback(), ensure_ascii=False) + "}", self.case)
        self.assertEqual(rep["status"], "passed")
        self.assertIn("format_recovery", rep)
        _, rep = analyze_raw("피드백입니다: 잘했어요", self.case)
        self.assertEqual(rep["status"], "failed")
        self.assertEqual(rep["error_kind"], "json_format")
        with self.assertRaises(ParseError):
            parse_json_text(json.dumps(good_feedback()) + "\n추가 설명")

    def test_new_item_case_uses_source_evidence_only(self):
        it = BY["FL-002"]
        case = build_case(it, BANK, "3", "칼슘이 칼륨을 낮추니까 3번")
        gids = set(case.evidence_map.values())
        self.assertTrue(gids <= set(it["evidence_ids"]))
        self.assertTrue(all(BANK["evidence"][g]["source_id"] != "SRC-LEGACY-TEXTBOOK" for g in gids))
        self.assertNotIn("correct_rationale", json.dumps(case.payload, ensure_ascii=False))


class TestClientWithFakeServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = FakeLLM()

    @classmethod
    def tearDownClass(cls):
        cls.srv.close()

    def setUp(self):
        self.srv.script.clear()
        self.srv.hits = 0
        self.sleeps = []

    def cfg(self, **kw):
        c = llm_client.ProviderConfig(kind="local_openai", base_url=self.srv.base_url, api_key=SECRET, model="fake/model",
                                      timeout=5, max_retries=2)
        for k, v in kw.items():
            setattr(c, k, v)
        return c

    def call(self, cfg=None):
        return llm_client.chat(cfg or self.cfg(), [{"role": "user", "content": "hi"}], sleep=self.sleeps.append)

    def test_error_kinds(self):
        cases = [(401, "auth_401"), (402, "payment_402"), (403, "forbidden_403"), (404, "not_found_404"), (500, "server_5xx")]
        for status, kind in cases:
            self.srv.push({"status": status, "body": {"error": {"message": f"boom {SECRET}"}}})
            with self.assertRaises(llm_client.LLMError) as cm:
                self.call()
            self.assertEqual(cm.exception.kind, kind)
            self.assertNotIn(SECRET, cm.exception.user_message())
        self.assertEqual(self.srv.hits, len(cases))  # 재시도 없음
        self.assertEqual(llm_client._classify_http(403, "Key limit exceeded"), "key_limit_403")

    def test_structured_unsupported(self):
        self.srv.push({"status": 400, "body": {"error": {"message": "response_format json_schema is not supported"}}})
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call()
        self.assertEqual(cm.exception.kind, "structured_unsupported")

    def test_429_retry_after_respected(self):
        self.srv.push({"status": 429, "headers": {"Retry-After": "1"}, "body": {"error": {"message": "rate"}}},
                      {"status": 200, "body": chat_body("{}")})
        r = self.call()
        self.assertEqual(r.content, "{}")
        self.assertEqual(self.sleeps, [1.0])
        self.assertEqual(self.srv.hits, 2)
        self.assertEqual([a["status"] for a in r.attempts], [429, 200])

    def test_429_limited_and_long_retry_after_not_waited(self):
        self.srv.push(*[{"status": 429, "body": {"error": {"message": "rate"}}}] * 5)
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call()
        self.assertEqual(cm.exception.kind, "rate_limit_429")
        self.assertEqual(self.srv.hits, 3)  # 최초 1 + 재시도 2
        self.srv.script.clear()
        self.srv.hits = 0
        self.sleeps.clear()
        self.srv.push({"status": 429, "headers": {"Retry-After": "120"}, "body": {"error": {"message": "rate"}}})
        with self.assertRaises(llm_client.LLMError):
            self.call()
        self.assertEqual(self.sleeps, [])
        self.assertEqual(self.srv.hits, 1)

    def test_timeout_not_retried(self):
        self.srv.push({"sleep": 2.5, "status": 200, "body": chat_body("{}")})
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call(self.cfg(timeout=1))
        self.assertEqual(cm.exception.kind, "timeout")
        self.assertEqual(self.srv.hits, 1)

    def test_connection_refused(self):
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call(self.cfg(base_url="http://127.0.0.1:9/v1"))
        self.assertEqual(cm.exception.kind, "connection")

    def test_empty_and_error_body(self):
        self.srv.push({"status": 200, "body": chat_body("", finish="length")})
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call()
        self.assertEqual(cm.exception.kind, "empty_response")
        self.assertIn("length", cm.exception.user_message())
        self.srv.push({"status": 200, "body": {"error": {"message": "provider down", "code": 502}}})
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call(self.cfg(max_retries=0))
        self.assertEqual(cm.exception.kind, "server_5xx")
        self.srv.push({"status": 200, "raw": "<html>not json</html>"})
        with self.assertRaises(llm_client.LLMError) as cm:
            self.call()
        self.assertEqual(cm.exception.kind, "invalid_http_json")

    def test_reasoning_not_returned(self):
        body = chat_body("{}")
        body["choices"][0]["message"]["reasoning"] = "SECRET-CHAIN"
        self.srv.push({"status": 200, "body": body})
        r = self.call()
        self.assertTrue(r.has_reasoning)
        self.assertNotIn("SECRET-CHAIN", json.dumps(r.__dict__, default=str))

    def test_models_support(self):
        models = llm_client.list_models(self.cfg())
        self.assertEqual(llm_client.structured_support(models, "fake/model"), "json_schema")
        self.assertEqual(llm_client.structured_support(models, "other"), "unknown")


class TestServiceAndStorage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = FakeLLM()

    @classmethod
    def tearDownClass(cls):
        cls.srv.close()

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = Path(self.tmp) / "t.sqlite3"
        self.store = Store(self.db)
        self.srv.script.clear()
        self.srv.hits = 0
        self.cfg = llm_client.ProviderConfig(kind="local_openai", base_url=self.srv.base_url, api_key=SECRET,
                                             model="fake/model", timeout=5, max_retries=0)

    def attempt(self, qid=CORE, choice="2", reasoning=PORTAL, tok="t1"):
        it = BY[qid]
        aid = self.store.record_attempt(client_submission_id=tok, item=it, bank_version="b", selected_choice=choice,
                                        reasoning=reasoning, reasoning_status="no_reasoning" if is_no_reasoning(reasoning) else "provided")
        return it, self.store.get_attempt(aid)

    def test_failure_preserves_attempt_and_input(self):
        it, a = self.attempt()
        self.srv.push({"status": 500, "body": {"error": {"message": "x"}}})
        out = service.request_feedback(self.store, BANK, it, a, self.cfg, "off", None)
        self.assertEqual(out.status, "failed")
        a2 = self.store.get_attempt(a["id"])
        self.assertEqual(a2["reasoning"], PORTAL)
        self.assertEqual(a2["is_correct"], 0)
        run = self.store.last_run(a["id"])
        self.assertEqual(run["error_kind"], "server_5xx")
        self.assertIn(PORTAL[:5], run["input_json"])

    def test_duplicate_submission_and_request(self):
        it, a = self.attempt(tok="same")
        _, a_again = self.attempt(tok="same")
        self.assertEqual(a["id"], a_again["id"])
        self.assertEqual(len(self.store.attempts()), 1)
        self.srv.push({"status": 200, "body": chat_body(json.dumps(good_feedback(), ensure_ascii=False))})
        o1 = service.request_feedback(self.store, BANK, it, a, self.cfg, "json_schema", None)
        o2 = service.request_feedback(self.store, BANK, it, a, self.cfg, "json_schema", None)  # 같은 화면에서 온 두 번째 클릭
        self.assertEqual((o1.status, o2.status), ("success", "skipped_duplicate"))
        self.assertEqual(self.srv.hits, 1)
        sent = self.srv.requests[-1]["payload"]
        self.assertEqual(sent["response_format"]["type"], "json_schema")
        enum = sent["response_format"]["json_schema"]["schema"]["properties"]["supported_parts"]["items"]["properties"]["segment_ids"]["items"]["enum"]
        self.assertEqual(enum, ["S1", "S2"])

    def test_restart_persists_and_no_key_on_disk(self):
        it, a = self.attempt()
        self.srv.push({"status": 401, "body": {"error": {"message": f"invalid key {SECRET}"}}})
        service.request_feedback(self.store, BANK, it, a, self.cfg, "off", None)
        store2 = Store(self.db)  # 프로그램 재시작에 해당
        self.assertIn(CORE, store2.wrong_question_ids())
        raw = self.db.read_bytes()
        self.assertNotIn(SECRET.encode(), raw)
        self.assertNotIn(SECRET, store2.export_json())
        self.assertNotIn(SECRET, store2.export_attempts_csv())

    def test_three_reasoning_cases(self):
        # 1) 맞는 답 + 틀린 이유
        it = BY["FL-002"]
        _, a = self.attempt("FL-002", "3", "칼슘이 칼륨을 세포 안으로 이동시켜서 수치가 낮아지니까 3번입니다", tok="c1")
        self.assertEqual(a["is_correct"], 1)
        fb = {"supported_parts": [], "needs_correction": [{"segment_ids": ["S1"], "issue_type": "wrong_fact",
              "feedback": "칼슘은 칼륨을 낮추지 않습니다.", "evidence_ids": ["E2"]}],
              "answer_comparison": {"feedback": "정답은 맞습니다.", "evidence_ids": ["E2"]}, "tailored_explanation": "막 안정화",
              "review_topics": ["칼슘"], "check_question": "칼슘의 작용은?", "limitations": ""}
        self.srv.push({"status": 200, "body": chat_body(json.dumps(fb, ensure_ascii=False))})
        o = service.request_feedback(self.store, BANK, it, a, self.cfg, "off", None)
        rep = json.loads(self.store.get_run(o.run_id)["validation_json"])
        self.assertEqual(rep["status"], "passed")
        self.assertTrue(rep["accepted"]["needs_correction"])
        # 2) 틀린 답 + 부분적으로 맞는 이유
        _, a = self.attempt(CORE, "2", PORTAL, tok="c2")
        self.srv.push({"status": 200, "body": chat_body(json.dumps(good_feedback(), ensure_ascii=False))})
        o = service.request_feedback(self.store, BANK, BY[CORE], a, self.cfg, "off", None)
        rep = json.loads(self.store.get_run(o.run_id)["validation_json"])
        self.assertTrue(rep["accepted"]["supported_parts"] and rep["accepted"]["needs_correction"])
        # 3) 모르겠음 — 사례에 학생 조각이 없고, 분석을 만들어 내면 거부
        _, a = self.attempt(CORE, "1", "모르겠습니다", tok="c3")
        self.srv.push({"status": 200, "body": chat_body(json.dumps(good_feedback(), ensure_ascii=False))})
        o = service.request_feedback(self.store, BANK, BY[CORE], a, self.cfg, "off", None)
        run = self.store.get_run(o.run_id)
        self.assertEqual(json.loads(run["input_json"])["case"]["student_segments"], [])
        rep = json.loads(run["validation_json"])
        self.assertEqual(rep["accepted"]["supported_parts"], [])
        self.assertEqual(rep["accepted"]["needs_correction"], [])
        self.assertEqual(len(rep["rejected"]), 2)

    def test_model_mismatch_recorded(self):
        it, a = self.attempt()
        self.srv.push({"status": 200, "body": chat_body(json.dumps(good_feedback(), ensure_ascii=False), model="other/model")})
        o = service.request_feedback(self.store, BANK, it, a, self.cfg, "off", None)
        run = self.store.get_run(o.run_id)
        self.assertEqual((run["requested_model"], run["returned_model"], run["model_mismatch"]), ("fake/model", "other/model", 1))

    def test_delete_and_reset(self):
        it, a = self.attempt(tok="d1")
        self.attempt(tok="d2")
        self.store.delete_attempt(a["id"])
        self.assertEqual(len(self.store.attempts()), 1)
        self.store.reset_all()
        self.assertEqual(self.store.attempts(), [])


class TestMarkdown(unittest.TestCase):
    def test_markdown_generated_from_json(self):
        md = export_md.render(BANK)
        for it in ITEMS:
            self.assertIn(f"### {it['id']}", md)
            self.assertIn(f"{it['answer_key']}번**", md)
        shipped = config.BANK_MARKDOWN_PATH.read_text(encoding="utf-8")
        self.assertEqual(shipped, md, "QUESTION_BANK.md가 question_bank.json과 다릅니다. tools/export_markdown.py로 다시 만드세요.")
        pub = export_md.render(BANK, public=True)
        self.assertNotIn("### Q01", pub)
        self.assertNotIn("### FL-001", pub)


if __name__ == "__main__":
    unittest.main()
