"""경로와 버전 상수."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BANK_PATH = DATA_DIR / "question_bank.json"          # 문항 데이터의 유일한 기준 파일
DB_PATH = DATA_DIR / "study_records.sqlite3"         # 풀이 기록·AI 실행 기록 (로컬 전용)
EXPORT_DIR = ROOT / "exports"
BANK_MARKDOWN_PATH = ROOT / "QUESTION_BANK.md"       # question_bank.json에서 자동 생성
INTERNAL_BANK_PATH = DATA_DIR / "question_bank_internal.json"   # (v3.3 내부용. 이 검토용 데모 패키지에는 없음)

APP_VERSION = "3.4-review"   # 외과 교육용·전문가 검토용 데모(교재·족보 유래 문항 없음)
PROMPT_VERSION = "fb-3.0"

# OpenRouter (v2.3에서 이어받은 기본값)
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_OPENROUTER_MODEL = "liquid/lfm-3-1.7b:free"   # v2.3 test1/test2에서 사용한 모델
DEFAULT_LOCAL_BASE_URL = "http://127.0.0.1:8000/v1"   # OpenAI 호환 로컬 서버 예시 (vLLM 기본 포트)

MAX_OUTPUT_TOKENS = 8192            # v2.3과 동일
DEFAULT_TIMEOUT_SECONDS = 180       # v2.3은 300초. 설정에서 30~300초로 조정 가능
DEFAULT_MAX_RETRIES = 2             # 429·502·503에만 적용
MAX_RETRY_AFTER_WAIT = 20           # Retry-After가 이보다 길면 기다리지 않고 중단 후 안내

# ---------------------------------------------------------------- v3.1 공개 시연판(배포용)
# 이 사본은 기본이 '공개 시연 모드'다. 내 노트북에서 v3.0처럼 전체 설정을 쓰려면 환경변수 SFB_LOCAL_MODE=1.
# 공개 시연 모드에서 달라지는 점
#  - 방문자마다 기록 DB를 따로 만든다(세션별 임시 파일, 새로고침하면 사라짐).
#  - API 키는 서버 비밀값(Streamlit Secrets)에서만 읽고 화면 입력칸·세션 상태에 넣지 않는다.
#  - 모델은 서버 설정의 무료 모델(':free')로 고정, 로컬 엔드포인트 연결은 숨긴다.
#  - 교재 유래 문항(공개 불가 표시)은 불러오지 않는다.
def public_demo() -> bool:
    """공개 시연 모드 여부(실행할 때마다 환경변수를 다시 읽는다)."""
    return os.environ.get("SFB_LOCAL_MODE", "") != "1"


DEMO_AI_LIMIT_PER_SESSION = 3     # 무료 모델일 때 방문자(브라우저 세션) 1명당 AI 요청 수
DEMO_AI_LIMIT_PER_DAY = 30        # 무료 모델일 때 서버 전체 하루 합계(KST 기준). OpenRouter 무료 모델 계정 한도(하루 50회)보다 낮게

# ---------------------------------------------------------------- v3.4: 유료 모델(운영자가 명시적으로 켠 경우만)
# Secrets에 ALLOW_PAID_MODEL = true 가 있어야 ':free'가 아닌 모델을 부른다. 없으면 v3.1처럼 무료 모델만.
# 아래 기본값은 Secrets에서 바꿀 수 있다(AI_LIMIT_PER_PERSON_PER_DAY, AI_LIMIT_APP_PER_DAY, AI_MAX_OUTPUT_TOKENS).
# 실제 비용 상한은 OpenRouter 키에 거는 사용 한도(credit limit)다. 앱의 횟수 제한은 하루에 몰려 쓰는 것을 막는 보조 장치.
PAID_AI_LIMIT_PER_PERSON = 30     # 검토자 1명(접속 코드 1개)당 하루. 접속 코드를 안 쓰면 브라우저 세션당
PAID_AI_LIMIT_PER_DAY = 300       # 서버 전체 하루 합계(KST)
PAID_MAX_OUTPUT_TOKENS = 4000     # 응답 1건 출력 상한(비용 상한). 피드백 JSON은 보통 이보다 훨씬 짧다
ACCESS_FAIL_LIMIT = 5             # 접속 코드를 연속으로 틀릴 수 있는 횟수(세션당)
ACCESS_FAIL_WAIT_SECONDS = 60     # 그 뒤 기다려야 하는 시간
