"""피드백 요청 한 건의 전체 흐름: 예약 → 모델 호출 → 해석·검사 → 기록.

UI는 이 함수만 호출한다. 같은 흐름을 테스트에서도 그대로 쓴다.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from . import config, llm_client
from .feedback import analyze_raw, build_case, build_messages, response_format_for
from .storage import Store

STRUCTURED_MODES = {
    "auto": "자동(모델 지원 여부 확인 후 선택)",
    "json_schema": "JSON 스키마(엄격)",
    "json_object": "JSON 객체 모드",
    "off": "끔(프롬프트 지시만, v2.3 방식)",
}


@dataclass
class RunOutcome:
    run_id: int | None
    status: str            # "success" | "failed" | "skipped_duplicate"
    message: str = ""


def resolve_structured_mode(mode: str, support: str | None) -> tuple[str, str]:
    """'auto'를 실제 모드로 바꾼다. (사용 모드, 설명)"""
    if mode != "auto":
        return mode, "사용자가 지정"
    if support == "json_schema":
        return "json_schema", "모델 목록에서 structured_outputs 지원 확인"
    if support == "json_object":
        return "json_object", "모델 목록에서 response_format 지원 확인"
    if support == "none":
        return "off", "모델 목록에 구조화 출력 지원 표시 없음"
    return "off", "지원 여부를 확인하지 못해 끔(설정의 ‘모델 지원 기능 확인’ 참고)"


def request_feedback(store: Store, bank: dict, item: dict, attempt: dict, cfg: llm_client.ProviderConfig,
                     structured_mode: str, expected_last_run_id: int | None, *, support: str | None = None,
                     chat_fn=llm_client.chat) -> RunOutcome:
    case = build_case(item, bank, attempt["selected_choice"], attempt["reasoning"])
    mode, mode_note = resolve_structured_mode(structured_mode, support)
    messages = build_messages(case)
    meta = {
        "provider": cfg.public_dict(),
        "requested_model": cfg.model.strip(),
        "prompt_version": config.PROMPT_VERSION,
        "question_version": item["version"],
        "app_version": config.APP_VERSION,
        "structured_mode": f"{mode} ({mode_note})",
        "input": {"case": case.payload, "evidence_id_map": case.evidence_map,
                  "segments": [{"id": s.id, "start": s.start, "end": s.end} for s in case.segments]},
    }
    run_id = store.reserve_run(attempt["id"], expected_last_run_id, meta)
    if run_id is None:
        return RunOutcome(None, "skipped_duplicate",
                          "같은 요청이 이미 처리되었거나 진행 중이어서 다시 보내지 않았습니다.")
    try:
        result = chat_fn(cfg, messages, response_format_for(mode, case))
    except llm_client.LLMError as exc:
        store.finish_run(run_id, status="failed", error_kind=exc.kind,
                         error_message=llm_client.redact(exc.user_message(), cfg.api_key),
                         http_attempts_json=json.dumps(exc.attempts, ensure_ascii=False),
                         returned_model=exc.meta.get("returned_model"),
                         usage_json=json.dumps(exc.meta.get("usage") or {}, ensure_ascii=False),
                         finish_reason=exc.meta.get("finish_reason"),
                         has_reasoning=int(bool(exc.meta.get("has_reasoning"))))
        return RunOutcome(run_id, "failed", exc.user_message())
    except Exception as exc:  # 예상 못한 오류도 기록은 남긴다
        store.finish_run(run_id, status="failed", error_kind="unexpected",
                         error_message=llm_client.redact(f"{type(exc).__name__}: {exc}", cfg.api_key)[:600])
        return RunOutcome(run_id, "failed", f"예상하지 못한 오류: {type(exc).__name__}")

    parsed, report = analyze_raw(result.content, case)
    returned = result.returned_model or ""
    mismatch = int(bool(returned) and returned != cfg.model.strip())
    if mismatch:
        report.setdefault("warnings", []).insert(
            0, f"요청한 모델({cfg.model.strip()})과 실제 응답 모델({returned})이 다릅니다. 서비스 측 대체·별칭일 수 있습니다.")
    if result.finish_reason == "length":
        report.setdefault("warnings", []).insert(0, "응답이 출력 길이 한도로 잘렸을 수 있습니다(finish_reason=length).")
    ok = report["status"] in ("passed", "partial")
    store.finish_run(
        run_id,
        status="success" if ok else "failed",
        error_kind=None if ok else report.get("error_kind", "validation"),
        error_message=None if ok else "; ".join(report.get("errors", []))[:600],
        returned_model=returned, model_mismatch=mismatch, latency_ms=result.latency_ms,
        http_attempts_json=json.dumps(result.attempts, ensure_ascii=False),
        raw_output=result.content,
        parsed_json=json.dumps(parsed, ensure_ascii=False) if parsed is not None else None,
        validation_json=json.dumps(report, ensure_ascii=False),
        usage_json=json.dumps(result.usage, ensure_ascii=False), finish_reason=result.finish_reason,
        has_reasoning=int(result.has_reasoning))
    if ok:
        return RunOutcome(run_id, "success")
    kind = report.get("error_kind", "validation")
    msg = ("응답을 JSON으로 읽지 못했습니다(형식 오류). " if kind == "json_format" else "응답 검사에 실패했습니다. ")
    return RunOutcome(run_id, "failed", msg + "; ".join(report.get("errors", [])))
