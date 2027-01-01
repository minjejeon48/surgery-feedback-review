"""서버가 준비되면 기본 브라우저로 앱 주소를 연다 (시작.bat에서 사용)."""
import sys
import time
import urllib.request
import webbrowser

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"

for _ in range(120):  # 최대 약 60초 대기
    try:
        with urllib.request.urlopen(URL + "/_stcore/health", timeout=1) as r:
            if r.status == 200:
                webbrowser.open(URL)
                break
    except Exception:
        pass
    time.sleep(0.5)
