"""테스트용 가짜 OpenAI 호환 서버 (실제 AI가 아님).

미리 정해 둔 응답을 순서대로 돌려주고 호출 횟수를 센다. 프로그램의 오류 처리·검사·기록 경로를
확인하기 위한 것이며, 모델 품질을 평가하지 않는다. 테스트 코드 안에서만 사용한다.
"""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def chat_body(content: str, model: str = "fake/model", finish: str = "stop", usage: dict | None = None) -> dict:
    return {"id": "gen-test", "model": model, "choices": [{"index": 0, "finish_reason": finish,
                                                          "message": {"role": "assistant", "content": content}}],
            "usage": usage or {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}}


class FakeLLM:
    def __init__(self):
        self.script: list[dict] = []
        self.default: dict | None = None
        self.hits = 0
        self.requests: list[dict] = []
        self.models = [{"id": "fake/model", "supported_parameters": ["response_format", "structured_outputs"]}]
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, status, body, headers=None):
                data = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path.endswith("/models"):
                    self._send(200, {"data": fake.models})
                else:
                    self._send(404, {"error": {"message": "not found"}})

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(n) or b"{}")
                fake.hits += 1
                fake.requests.append({"payload": payload, "auth": self.headers.get("Authorization")})
                step = fake.script.pop(0) if fake.script else fake.default
                if step is None:
                    self._send(500, {"error": {"message": "no scripted response"}})
                    return
                if step.get("sleep"):
                    time.sleep(step["sleep"])
                if step.get("raw") is not None:
                    self._send(step.get("status", 200), step["raw"].encode(), step.get("headers"))
                    return
                self._send(step.get("status", 200), step.get("body", {}), step.get("headers"))

        class Quiet(ThreadingHTTPServer):
            def handle_error(self, request, client_address):  # 시간 초과 테스트에서 끊긴 연결 오류 출력 생략
                pass

        self.httpd = Quiet(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}/v1"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def push(self, *steps: dict) -> None:
        self.script.extend(steps)

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

