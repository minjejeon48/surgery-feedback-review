"""문제은행 Markdown 다시 만들기.

사용법 (프로그램 폴더에서):
  python tools/export_markdown.py            → QUESTION_BANK.md (내부용 전체)
  python tools/export_markdown.py --public   → exports/QUESTION_BANK_public.md (공개 가능 문항만)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config, export_md  # noqa: E402
from core.bank import load_bank  # noqa: E402

if __name__ == "__main__":
    bank = load_bank()
    if "--public" in sys.argv:
        config.EXPORT_DIR.mkdir(exist_ok=True)
        p = export_md.write(bank, config.EXPORT_DIR / "QUESTION_BANK_public.md", public=True)
    else:
        p = export_md.write(bank)
    print("생성:", p)
