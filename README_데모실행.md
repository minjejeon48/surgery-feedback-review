# 외과 학습 피드백 v3.4 검토용 데모: 처음 쓰는 사람을 위한 실행 안내

이 폴더 하나만 있으면 내 컴퓨터에서 데모를 띄울 수 있습니다. 문항은 `data/question_bank.json`에 미리 저장되어 있습니다. 화면은 그 파일을 읽어서 보여 줍니다. 랜덤 버튼을 눌러도 AI가 새 문제를 만들지 않습니다.

> 외과 교육용·전문가 검토용 데모입니다. 문항 184개는 모두 AI가 작성한 초안이며, 외과 전문의 검토는 아직 받지 않았습니다. 프로그램으로 형식·중복·근거 위치만 점검했습니다. 실제 환자 정보는 입력하지 마세요.

---

## 1. 가장 쉬운 방법 (Windows)

1. 이 폴더(`surgery_feedback_v34_review`)를 바탕화면 같은 곳에 압축 해제합니다.
2. 폴더 안의 **`1_데모_실행.bat`** 을 더블클릭합니다.
   - 처음 한 번은 폴더 안에 파이썬 환경(`.venv`)을 만들고 필요한 프로그램(Streamlit, pandas)을 설치하므로 1~3분 걸립니다.
3. 잠시 뒤 브라우저가 **http://localhost:8501** 을 엽니다. 저절로 열리지 않으면 이 주소를 직접 입력하세요.
4. 끝낼 때는 검은 창에서 **Ctrl + C** 를 누르거나 검은 창을 닫습니다. 검은 창을 닫으면 브라우저 화면도 더 이상 동작하지 않습니다.

`2_점검.bat` 는 문제은행 형식 검사와 자동 테스트(외부 AI 호출 없음)를 돌립니다. 마지막 줄에 "모든 자동 테스트 통과"가 나오면 정상입니다.

## 2. 터미널에서 직접 실행하는 방법

| 항목 | 내용 |
|---|---|
| 입력할 폴더 | 이 README가 있는 폴더 (`app.py`가 들어 있는 곳) |
| 처음 한 번 | `python -m venv .venv` → `.venv\Scripts\activate` → `pip install -r requirements.txt` |
| 실행 명령 | `streamlit run app.py --server.port 8501 --server.address 127.0.0.1` |
| 실행되는 프로그램 | Streamlit 웹 서버(파이썬). `app.py`가 진입점입니다 |
| 접속 주소 | http://localhost:8501 (이 컴퓨터에서만 열림) |
| 끝내기 | 터미널에서 Ctrl + C |
| 오류 메시지 위치 | ① 터미널(검은 창)에 나오는 `Traceback` 아래 줄 ② 브라우저 화면의 빨간 상자 ③ AI 오류는 화면의 "AI 요청 실패" 상자와 왼쪽 메뉴 "AI 실행 기록" |

macOS라면 `source .venv/bin/activate`를 쓰고, 나머지는 같습니다.

## 3. 명령을 실행하면 무슨 일이 일어나나

1. `streamlit run app.py`가 이 컴퓨터에 작은 웹 서버를 켭니다. 이 서버가 8501번 포트에서 기다립니다.
2. 브라우저가 `http://localhost:8501`을 요청하면 서버가 `app.py`를 위에서 아래로 실행합니다. `data/question_bank.json`을 읽고 처음 화면(① 분야별로 풀기, ② 전체 랜덤으로 풀기)을 만들어 브라우저에 보냅니다.
3. 버튼을 누르거나 답을 제출하면 브라우저가 그 입력을 서버로 보냅니다(웹소켓 연결). 서버는 `app.py`를 다시 실행해서 바뀐 화면을 돌려줍니다.
   - **채점**은 서버 안에서 프로그램이 합니다(`core/storage.py`의 `Store.record_attempt`가 고른 답과 참고 정답을 비교).
   - **AI 피드백**은 사용자가 "AI 맞춤 피드백 요청"을 누를 때만 서버가 OpenRouter에 요청합니다. 응답을 검사한 뒤 화면에 보여 줍니다. 자세한 흐름은 `docs/흐름도.md`에 있습니다.
4. 풀이 기록은 배포 모드(기본값)에서 방문자 세션마다 서버의 임시 SQLite 파일에 따로 저장되고, 새로고침하면 사라집니다.

## 4. AI 피드백 켜기 (선택)

키가 없어도 채점, 선택지별 해설, 근거 보기, 오답 기록은 모두 됩니다. AI 피드백까지 보이려면:

1. `.streamlit/secrets.toml.example`을 복사해서 이름을 `.streamlit/secrets.toml`로 바꿉니다.
2. 그 파일의 `OPENROUTER_API_KEY = "..."` 따옴표 안에 OpenRouter 키를 넣고 저장합니다. 모델을 적지 않으면 무료 모델 `liquid/lfm-3-1.7b:free`를 씁니다. 유료 모델(예: `anthropic/claude-sonnet-5.5`)은 `ALLOW_PAID_MODEL = true` 줄이 있을 때만 부릅니다. 이 줄이 없으면 `:free`가 아닌 모델에서는 AI가 꺼집니다(실수로 유료 호출하는 것 방지).
3. 실행 중이면 검은 창을 닫고 다시 실행합니다.

키는 **서버 쪽 파일(secrets.toml)에서만** 읽습니다. 화면 입력칸이나 브라우저, 기록 파일, 내보내기 파일에는 넣지 않습니다. `secrets.toml`은 `.gitignore`에 들어 있어 GitHub에 올라가지 않습니다. 키를 채팅·메일·카톡으로 보내지 마세요.

AI 한도(배포 모드, 한국 시간 하루 기준):
- 무료 모델: 방문자(세션)당 3회, 서버 전체 30회. OpenRouter 무료 모델 자체의 하루 한도도 따로 있습니다.
- 유료 모델: 1인(접속 코드 1개, 코드가 없으면 브라우저 세션)당 30회, 서버 전체 300회, 응답 1건 출력 최대 4000토큰. Secrets의 `AI_LIMIT_PER_PERSON_PER_DAY`, `AI_LIMIT_APP_PER_DAY`, `AI_MAX_OUTPUT_TOKENS`로 바꿉니다.
- 횟수는 서버 메모리에서 세므로 앱이 다시 시작되면 0부터 셉니다. 돈의 최종 상한은 OpenRouter 키에 거는 사용 한도입니다.

접속 코드(선택): Secrets에 `[ACCESS_CODES]` 표를 넣으면 처음에 코드 입력 화면이 나오고, 코드마다 하루 횟수를 따로 셉니다. 코드는 `3_접속코드_만들기.bat`로 만들 수 있습니다.

AI 상태 표시: 요청 중에는 "AI 피드백 요청 중 · 응답을 기다리는 중" 상자가 보이고, 끝나면 "도착 · N초 걸림" 또는 "실패 · 아래 안내를 보세요"로 바뀝니다. 실패해도 채점 결과와 입력은 그대로 남습니다.

## 5. GitHub에 올리는 것과 다른 사람이 접속하는 것은 다릅니다

> **진짜 사이트로 올리는 순서(유료 AI·접속 코드 포함)는 `사이트_배포_안내.md`에 따로 정리했습니다.** 아래는 요약입니다.

- **GitHub 업로드** = 코드와 문항 파일을 저장소에 보관하는 일입니다. 이것만으로는 아무도 앱을 쓸 수 없습니다.
- **다른 사람의 접속** = 어딘가의 서버가 `streamlit run app.py`를 계속 켜 두고, 그 주소를 사람들에게 알려 주는 일입니다.
  - 지금 이 코드에 들어 있는 배포 설정은 **Streamlit Community Cloud** 기준입니다(`.streamlit/config.toml`, `requirements.txt`, Secrets 사용).
  - 내 노트북에서 실행한 `localhost` 주소는 **내 컴퓨터에서만** 열립니다. 교수님이나 다른 선생님은 그 주소로 들어올 수 없습니다.

### Streamlit Community Cloud에 올려 제한 공유하기 (공개 설정은 직접 바꾸세요)

1. GitHub에 **새 Private 저장소**를 만들고, 이 폴더 안의 파일을 올립니다. `.venv`, `.streamlit/secrets.toml`, `data/*.sqlite3`는 올리지 않습니다(`.gitignore`가 막아 줍니다).
2. share.streamlit.io → Create app → 그 저장소, 브랜치 `main`, 파일 `app.py`를 고릅니다.
3. 배포 전 Advanced settings → **Secrets**에 `.streamlit/secrets.toml.example`의 내용을 붙여 넣고 값을 바꿉니다(키, 모델, `ALLOW_PAID_MODEL`, 한도, 접속 코드).
4. 배포 후 앱 오른쪽 위 **Share** 또는 Manage app → Settings → **Sharing**에서 "Who can view this app"을 **Only specific people can view this app**으로 두고, 교수님과 검토하실 선생님들의 이메일을 초대합니다. 초대받은 분은 이메일 링크로 로그인해야 앱이 열립니다.
5. 알아 둘 점: Community Cloud는 **비공개 앱을 계정당 하나만** 둘 수 있습니다. 이미 `surgery-feedback-v33-review`를 비공개로 쓰고 있다면, 새 앱을 만드는 대신 그 앱이 보는 저장소를 이 패키지로 바꾸거나 기존 앱을 정리해야 합니다. 공개·비공개 전환은 앱 개발자(본인)만 할 수 있습니다.

이 데모를 만든 쪽에서는 어떤 앱의 공개 설정도 바꾸지 않았습니다. 현재 공개 상태인 v33-review에 교재 기반 143문항이 올라가 있다면, 먼저 그 앱의 Sharing 설정을 확인하세요.

## 6. 폴더 구성

```
app.py                       진입점(화면 전체)
core/bank.py                 문제은행 읽기·검사·분야 색인(fields)·랜덤(pick_random)
core/storage.py              풀이·AI 실행 기록(SQLite), 채점(record_attempt)
core/service.py              AI 피드백 한 건의 흐름(request_feedback)
core/feedback.py             AI에 보낼 입력 만들기(build_case, build_messages)·응답 검사(validate_feedback)
core/llm_client.py           OpenRouter HTTP 호출(chat), 오류 분류·키 가리기
core/config.py               경로·모델·한도 설정
data/question_bank.json      문제은행(184문항, 분야 15개)
docs/흐름도.md               두 가지 흐름도(문항 저장·표시 / 답 제출·채점·피드백)
docs/교수님_1분_설명.md       교수님께 드릴 1분 설명
DATA_SOURCES.md              출처·이용 조건·근거 위치 확인 방법
QUESTION_BANK.md             문제은행을 사람이 읽기 좋게 펼친 파일(자동 생성)
tests/                       자동 테스트(가짜 AI 서버 사용, 외부 호출 없음)
1_데모_실행.bat / 2_점검.bat   Windows 더블클릭 실행·점검
3_접속코드_만들기.bat         검토자 접속 코드 만들기(선택, 결과 파일은 폴더 바깥에 저장)
사이트_배포_안내.md            진짜 사이트로 올리는 순서(OpenRouter 한도 키 → GitHub → Streamlit)
```

## 7. 문제가 생기면

| 증상 | 확인할 것 |
|---|---|
| 검은 창이 바로 닫힘 / "파이썬을 찾지 못했습니다" | python.org에서 Python 3.10 이상 설치. 설치 화면에서 "Add python.exe to PATH" 체크 |
| `pip install` 실패 | 인터넷 연결, 학교 와이파이 차단 여부 |
| 브라우저에 "This site can't be reached" | 검은 창이 켜져 있는지, 주소가 `http://localhost:8501`인지 |
| "문제은행 파일을 읽지 못했습니다" | `data/question_bank.json`이 있는지, 내용을 직접 고치지 않았는지(고쳤다면 `2_점검.bat`) |
| AI 피드백 버튼이 회색 | Secrets(또는 `secrets.toml`)에 키가 있는지, 유료 모델이면 `ALLOW_PAID_MODEL = true`가 있는지, 전송 확인 상자에 체크했는지, 오늘 한도를 다 썼는지 |
| "AI 요청 실패 · 429" | 요청 한도. 잠시 뒤 다시 |
| "사용 한도 도달(403)" | OpenRouter 키에 건 사용 한도(예산)를 다 씀. openrouter.ai → Keys에서 한도 확인 |
| "결제 필요(402)" | OpenRouter 크레딧 부족 |
| 접속 코드 화면에서 계속 "코드가 맞지 않습니다" | Secrets의 `[ACCESS_CODES]`가 맨 아래에 있는지, 코드 앞뒤에 따옴표가 있는지 |
| "AI 요청 실패 · 401" | 키가 틀렸거나 만료 |
| 포트 8501이 이미 사용 중 | `.bat`의 `PORT=8501`을 `8502`로 바꾸거나 다른 Streamlit 창을 닫기 |
