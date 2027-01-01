"""설치 점검: 문제은행 형식 검사 + 자동 테스트 실행 (외부 API는 호출하지 않음).

사용법:  점검.bat  또는  python tools/selfcheck.py
"""
import os
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    print("=" * 60)
    print("외과 학습 피드백 설치 점검 (외부 API 호출 없음)")
    print("=" * 60)
    import streamlit
    from core import config
    from core.bank import load_bank
    print(f"- Python {sys.version.split()[0]} / Streamlit {streamlit.__version__}")
    paths = [config.BANK_PATH]
    if os.environ.get("SFB_BANK_PATH"):
        paths.append(Path(os.environ["SFB_BANK_PATH"]))
    for path in paths:
        bank = load_bank(path)          # 형식·참조 무결성 검사(의학적 정확성은 검사하지 않음)
        c = Counter(i.get("field", "?") for i in bank["items"])
        names = {f["key"]: f["name"] for f in bank.get("field_order", [])}
        print(f"- 문제은행 {path.name}: {len(bank['items'])}문항, 분야 {len(c)}개 형식 검사 통과")
        print("  " + " · ".join(f"{names.get(k, k)} {v}" for k, v in c.items()))
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print("-" * 60)
    if result.wasSuccessful():
        print(f"모든 자동 테스트 통과 ({result.testsRun}개). 실제 AI 모델 호출은 포함되지 않았습니다.")
        return 0
    print("일부 테스트 실패. 위 메시지를 확인하세요.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
