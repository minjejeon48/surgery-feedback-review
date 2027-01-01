"""모델 호출 계층 (OpenRouter / OpenAI 호환 로컬 엔드포인트).

UI·채점·검사 코드와 분리되어 있어, 나중에 로컬 모델(DGX Spark 등)로 바꿀 때
ProviderConfig만 바꾸면 된다. 표준 라이브러리(urllib)만 사용한다.

정책
- API 키는 메모리에서만 사용하고 어디에도 저장하지 않는다. 오류 문구에서도 가린다.
- 자동 재시도는 429·502·503에만, 최대 max_retries회. Retry-After를 따르며
  MAX_RETRY_AFTER_WAIT초보다 길면 기다리지 않고 중단한다.
- 타임아웃·연결 실패·빈 응답·형식 오류는 재시도하지 않는다(중복 과금 방지).
- 다른 모델로 자동 전환하지 않는다. 응답 모델이 요청 모델과 다르면 호출자에게 알린다.
- 모델의 비공개 추론(reasoning) 본문은 반환·저장하지 않고 존재 여부만 기록한다.
"""
from __future__ import annotations

import email.utils
import json
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

from . import config

RETRYABLE_STATUS = {429, 502, 503}


@dataclass
class ProviderConfig:
    kind: str = "openrouter"                 # "openrouter" | "local_openai"
    base_url: str = config.OPENROUTER_BASE_URL
    api_key: str = ""                        # 메모리에만 존재
    model: str = config.DEFAULT_OPENROUTER_MODEL
    timeout: int = config.DEFAULT_TIMEOUT_SECONDS
    max_retries: int = config.DEFAULT_MAX_RETRIES
    max_tokens: int = config.MAX_OUTPUT_TOKENS
    temperature: float | None = 0.2
    require_zdr: bool = False

    def public_dict(self) -> dict:
        """기록용 설정 (키 제외)."""
        return {"kind": self.kind, "base_url": self.base_url, "model": self.model,
                "timeout": self.timeout, "max_retries": self.max_retries,
                "max_tokens": self.max_tokens, "temperature": self.temperature,
                "api_key_provided": bool(self.api_key.strip()), "require_zdr": self.require_zdr}


@dataclass
class ChatResult:
    content: str
    returned_model: str | None
    usage: dict
    finish_reason: str | None
    has_reasoning: bool
    latency_ms: int
    attempts: list[dict] = field(default_factory=list)
    request_id: str | None = None


# 오류 종류 → 학생/연구자가 볼 한국어 안내
ERROR_GUIDE = {
    "missing_config": "API 키 또는 모델 ID가 비어 있습니다. 왼쪽 ‘AI 연결 설정’을 확인하세요.",
    "auth_401": "인증 실패(401): API 키가 틀렸거나 만료·삭제되었을 수 있습니다. 키를 다시 복사해 붙여 넣으세요.",
    "payment_402": "결제 필요(402): 크레딧이 부족하거나 이 모델·설정에 결제가 필요합니다. 프로그램은 다른(유료) 모델로 자동 전환하지 않습니다.",
    "forbidden_403": "접근 거부(403): 계정 권한, 지역 제한 또는 입력 검열(moderation)로 거부되었을 수 있습니다.",
    "key_limit_403": "사용 한도 도달(403): 이 서버의 OpenRouter 키에 걸어 둔 사용 한도(예산)를 모두 썼습니다. 운영자가 한도를 올리거나 크레딧을 충전하기 전까지 AI 피드백은 멈춥니다. 채점·해설·기록은 그대로 쓸 수 있습니다.",
    "not_found_404": "찾을 수 없음(404): 모델 ID가 없거나, 요청한 매개변수(예: 구조화 출력)를 처리할 수 있는 제공업체가 없을 수 있습니다.",
    "bad_request_400": "잘못된 요청(400): 요청 형식 또는 매개변수를 서비스가 받아들이지 않았습니다.",
    "structured_unsupported": "구조화 출력 미지원 가능성: 이 모델/제공업체가 response_format(JSON 스키마)을 지원하지 않는 것으로 보입니다. ‘구조화 출력 없이 다시 요청’을 누르거나 설정에서 구조화 출력을 끄세요.",
    "rate_limit_429": "요청 한도 초과(429): 잠시 후 다시 시도하세요. 무료 모델은 분당·일일 한도가 낮습니다.",
    "server_5xx": "제공업체 서버 오류(5xx): 서비스 측 일시 장애일 수 있습니다.",
    "timeout": "응답 시간 초과: 설정한 대기 시간 안에 응답이 오지 않았습니다. 같은 요청이 서비스 쪽에서 처리·과금되었을 수 있어 자동 재시도하지 않았습니다.",
    "connection": "연결 실패: 인터넷 연결, 방화벽, 주소(base URL)를 확인하세요. 로컬 엔드포인트라면 서버가 실행 중인지 확인하세요.",
    "empty_response": "빈 응답: 서비스가 최종 답변 본문 없이 응답했습니다.",
    "invalid_http_json": "응답 해석 실패: 서비스 응답 자체가 JSON이 아닙니다.",
    "provider_error": "제공업체 오류: HTTP 200이지만 응답 본문에 오류가 담겨 있습니다.",
    "http_other": "기타 HTTP 오류",
}


class LLMError(Exception):
    def __init__(self, kind: str, detail: str = "", http_status: int | None = None,
                 retry_after: str | None = None, attempts: list[dict] | None = None,
                 meta: dict | None = None):
        self.kind = kind
        self.detail = detail
        self.http_status = http_status
        self.retry_after = retry_after
        self.attempts = attempts or []
        self.meta = meta or {}
        super().__init__(self.user_message())

    def user_message(self) -> str:
        msg = ERROR_GUIDE.get(self.kind, ERROR_GUIDE["http_other"])
        if self.detail:
            msg += f"\n서비스 메시지: {self.detail}"
        if self.retry_after:
            msg += f"\nRetry-After: {self.retry_after}"
        return msg


def redact(text: str, key: str = "") -> str:
    """오류 문구에서 키 형태 문자열을 가린다 (v2.3 방식 확장)."""
    if not text:
        return ""
    if key and key.strip():
        text = text.replace(key.strip(), "[KEY REDACTED]")
    text = re.sub(r"sk-[A-Za-z0-9_\-]{6,}", "[KEY REDACTED]", text)
    text = re.sub(r"(?i)bearer\s+[A-Za-z0-9_\-\.]{8,}", "Bearer [KEY REDACTED]", text)
    return text


def parse_retry_after(value: str | None, now: float | None = None) -> float | None:
    if not value:
        return None
    value = value.strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(value)
        return max(0.0, dt.timestamp() - (now if now is not None else time.time()))
    except (TypeError, ValueError):
        return None


def _classify_http(status: int, detail: str) -> str:
    low = detail.lower()
    structured_hint = any(w in low for w in ("response_format", "json_schema", "structured", "json mode"))
    if status == 400:
        return "structured_unsupported" if structured_hint else "bad_request_400"
    if status == 401:
        return "auth_401"
    if status == 402:
        return "payment_402"
    if status == 403:
        return "key_limit_403" if ("key limit" in low or "limit exceeded" in low or "credit limit" in low) else "forbidden_403"
    if status == 404:
        return "structured_unsupported" if (structured_hint or "parameters" in low) else "not_found_404"
    if status == 408:
        return "timeout"
    if status == 429:
        return "rate_limit_429"
    if 500 <= status < 600:
        return "server_5xx"
    return "http_other"


def final_text(result: dict) -> tuple[str, str | None, bool]:
    """v2.3의 final_text를 재사용: 최종 본문만 읽고, 추론 데이터는 본문으로 대신 쓰지 않는다."""
    choices = result.get("choices")
    choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    message = choice.get("message") or {}
    if not isinstance(message, dict):
        message = {}
    has_reasoning = bool(message.get("reasoning") or message.get("reasoning_details") or message.get("reasoning_content"))
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content
                          if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str))
    finish = choice.get("finish_reason")
    if isinstance(content, str) and content.strip():
        return content, finish, has_reasoning
    hint = "원인은 아직 확정할 수 없습니다."
    if finish == "length":
        hint = "출력 길이 한도(max_tokens)에 걸려 최종 답변 전에 끝났을 수 있습니다."
    elif finish in ("content_filter", "error"):
        hint = "서비스 필터 또는 제공업체 오류로 종료됐을 수 있습니다."
    raise LLMError("empty_response",
                   detail=f"{hint} 종료 사유: {finish} / 추론 데이터 유무: {has_reasoning}",
                   meta={"finish_reason": finish, "has_reasoning": has_reasoning,
                         "usage": result.get("usage", {}), "returned_model": result.get("model"),
                         "request_id": result.get("id")})


def _headers(cfg: ProviderConfig) -> dict:
    h = {"Content-Type": "application/json"}
    if cfg.api_key.strip():
        h["Authorization"] = "Bearer " + cfg.api_key.strip()
    if cfg.kind == "openrouter":
        h["X-Title"] = "Surgery Feedback v3.4 review demo"
    return h


def build_payload(cfg: ProviderConfig, messages: list[dict], response_format: dict | None) -> dict:
    payload: dict[str, Any] = {"model": cfg.model.strip(), "max_tokens": cfg.max_tokens, "messages": messages}
    if cfg.temperature is not None:
        payload["temperature"] = cfg.temperature
    if response_format:
        payload["response_format"] = response_format
    if cfg.kind == "openrouter":
        routing: dict[str, Any] = {}
        if response_format:
            routing["require_parameters"] = True
        if cfg.require_zdr:
            routing.update(zdr=True, data_collection="deny")
        if routing:
            payload["provider"] = routing
    return payload


def chat(cfg: ProviderConfig, messages: list[dict], response_format: dict | None = None,
         *, opener: Callable = urllib.request.urlopen, sleep: Callable = time.sleep) -> ChatResult:
    if cfg.kind == "openrouter" and not cfg.api_key.strip():
        raise LLMError("missing_config")
    if not cfg.model.strip():
        raise LLMError("missing_config")
    url = cfg.base_url.rstrip("/") + "/chat/completions"
    body = json.dumps(build_payload(cfg, messages, response_format)).encode("utf-8")
    attempts: list[dict] = []
    started = time.monotonic()
    for n in range(1, cfg.max_retries + 2):
        t0 = time.monotonic()
        rec: dict[str, Any] = {"n": n}
        try:
            req = urllib.request.Request(url, data=body, headers=_headers(cfg), method="POST")
            with opener(req, timeout=cfg.timeout) as resp:
                raw = resp.read()
            rec.update(status=200, ms=int((time.monotonic() - t0) * 1000))
            attempts.append(rec)
            try:
                result = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                raise LLMError("invalid_http_json", attempts=attempts)
            if not isinstance(result, dict):
                raise LLMError("invalid_http_json", attempts=attempts)
            if result.get("error") and not result.get("choices"):
                err = result.get("error")
                detail = redact(str(err.get("message", "") if isinstance(err, dict) else err), cfg.api_key)[:600]
                code = err.get("code") if isinstance(err, dict) else None
                kind = _classify_http(int(code), detail) if isinstance(code, int) else "provider_error"
                raise LLMError(kind, detail=detail, http_status=code if isinstance(code, int) else None, attempts=attempts)
            content, finish, has_reasoning = final_text(result)
            return ChatResult(content=content, returned_model=result.get("model"), usage=result.get("usage") or {},
                              finish_reason=finish, has_reasoning=has_reasoning,
                              latency_ms=int((time.monotonic() - started) * 1000), attempts=attempts,
                              request_id=result.get("id"))
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                payload = json.loads(exc.read(16384).decode("utf-8", "replace"))
                err = payload.get("error", {}) if isinstance(payload, dict) else {}
                detail = str(err.get("message", "")) if isinstance(err, dict) else str(err)
                meta = err.get("metadata") if isinstance(err, dict) else None
                if isinstance(meta, dict) and meta.get("raw"):
                    detail += " / " + str(meta.get("raw"))[:300]
            except (ValueError, AttributeError, OSError):
                pass
            detail = redact(detail, cfg.api_key)[:600]
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            kind = _classify_http(exc.code, detail)
            rec.update(status=exc.code, kind=kind, retry_after=retry_after, ms=int((time.monotonic() - t0) * 1000))
            attempts.append(rec)
            if exc.code in RETRYABLE_STATUS and n <= cfg.max_retries:
                wait = parse_retry_after(retry_after)
                if wait is None:
                    wait = 2.0 * n
                if wait > config.MAX_RETRY_AFTER_WAIT:
                    rec["stopped"] = f"Retry-After {wait:.0f}초가 상한({config.MAX_RETRY_AFTER_WAIT}초)보다 길어 재시도하지 않음"
                    raise LLMError(kind, detail=detail, http_status=exc.code, retry_after=retry_after, attempts=attempts)
                rec["waited_s"] = round(wait, 1)
                sleep(wait)
                continue
            raise LLMError(kind, detail=detail, http_status=exc.code, retry_after=retry_after, attempts=attempts) from None
        except LLMError as exc:
            exc.attempts = attempts
            raise
        except (socket.timeout, TimeoutError) as exc:
            rec.update(status=None, kind="timeout", ms=int((time.monotonic() - t0) * 1000))
            attempts.append(rec)
            raise LLMError("timeout", detail=f"{cfg.timeout}초 초과", attempts=attempts) from None
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", exc)
            kind = "timeout" if isinstance(reason, (socket.timeout, TimeoutError)) else "connection"
            rec.update(status=None, kind=kind, ms=int((time.monotonic() - t0) * 1000))
            attempts.append(rec)
            raise LLMError(kind, detail=redact(str(reason), cfg.api_key)[:300], attempts=attempts) from None
        except (ConnectionError, OSError) as exc:
            rec.update(status=None, kind="connection", ms=int((time.monotonic() - t0) * 1000))
            attempts.append(rec)
            raise LLMError("connection", detail=redact(str(exc), cfg.api_key)[:300], attempts=attempts) from None
    raise LLMError("http_other", detail="재시도 횟수 소진", attempts=attempts)


def list_models(cfg: ProviderConfig, *, opener: Callable = urllib.request.urlopen, timeout: int = 10) -> list[dict]:
    """GET {base}/models. OpenRouter는 키 없이도 공개 목록을 준다. 로컬 서버 연결 확인에도 사용."""
    url = cfg.base_url.rstrip("/") + "/models"
    req = urllib.request.Request(url, headers=_headers(cfg), method="GET")
    try:
        with opener(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raise LLMError(_classify_http(exc.code, ""), http_status=exc.code) from None
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as exc:
        raise LLMError("connection", detail=redact(str(getattr(exc, "reason", exc)), cfg.api_key)[:300]) from None
    except ValueError:
        raise LLMError("invalid_http_json") from None
    items = data.get("data") if isinstance(data, dict) else None
    return items if isinstance(items, list) else []


def structured_support(models: list[dict], model_id: str) -> str:
    """모델 목록의 supported_parameters로 구조화 출력 지원 여부를 판정.

    반환: "json_schema" | "json_object" | "none" | "unknown"(목록에 모델이 없거나 정보 없음)
    """
    for m in models:
        if isinstance(m, dict) and m.get("id") == model_id:
            params = m.get("supported_parameters")
            if not isinstance(params, list):
                return "unknown"
            if "structured_outputs" in params:
                return "json_schema"
            if "response_format" in params:
                return "json_object"
            return "none"
    return "unknown"
