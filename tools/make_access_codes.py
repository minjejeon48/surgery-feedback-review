"""검토자 접속 코드 만들기 (선택 도구, 외부 연결 없음).

사용:  python tools/make_access_codes.py [개수] [저장할 파일]
기본: 12개, 이 폴더의 한 단계 위에 '접속코드_목록_웹에_올리지_말것.txt'로 저장(GitHub에 올리는 폴더 밖).
만든 파일의 [ACCESS_CODES] 부분을 Streamlit Cloud의 Secrets 맨 아래에 붙여 넣고,
선생님마다 자기 코드 하나만 따로 보내세요.
"""
from __future__ import annotations

import secrets
import sys
from pathlib import Path

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"     # 헷갈리는 글자(0 o 1 l i) 뺌


def make_code() -> str:
    part = lambda: "".join(secrets.choice(ALPHABET) for _ in range(4))  # noqa: E731
    return f"sfb-{part()}-{part()}"


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 12
    n = max(1, min(50, n))
    here = Path(__file__).resolve().parent.parent
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else here.parent / "접속코드_목록_웹에_올리지_말것.txt"
    k = 2
    base = out
    while out.exists():                       # 이미 있으면 덮어쓰지 않고 새 이름으로
        out = base.with_name(f"{base.stem}_{k}{base.suffix}")
        k += 1
    codes = {f"reviewer{i:02d}": make_code() for i in range(1, n + 1)}
    lines = ["# 검토자 접속 코드 목록 — 이 파일은 GitHub·메일·단톡방에 올리지 마세요.",
             "# 사람에게는 자기 코드 하나만 따로(개인 메시지로) 보내세요.",
             "",
             "## 1) Streamlit Cloud → 앱 Settings → Secrets 맨 아래에 붙여 넣을 부분",
             "[ACCESS_CODES]"]
    lines += [f'{label} = "{code}"' for label, code in codes.items()]
    lines += ["", "## 2) 누구에게 어떤 코드를 줬는지 적어 두는 표(이 파일에만)", "이름표 | 코드 | 받은 분"]
    lines += [f"{label} | {code} | " for label, code in codes.items()]
    lines += ["", "코드를 회수하려면 Secrets에서 그 줄을 지우고 저장하면 됩니다(앱이 다시 시작됨)."]
    out.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8-sig")
    print(f"접속 코드 {n}개를 만들었습니다: {out}")
    print("이 파일을 메모장으로 열어 [ACCESS_CODES] 부분을 Secrets에 붙여 넣으세요.")


if __name__ == "__main__":
    main()
