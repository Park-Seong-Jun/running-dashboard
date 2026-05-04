# 🚀 Claude Code 빠른 시작 가이드

## 1단계: 환경 설정 (5분)

```bash
# 레포 생성 & 의존성 설치
cd running-dashboard
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 환경변수 설정
cp .env.example .env
# .env 파일 열어서 아래 값 입력:
# STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET
```

## 2단계: Strava API 키 발급 (10분)

1. https://www.strava.com/settings/api 접속
2. 앱 생성 (카테고리: 데이터 분석)
3. Client ID, Client Secret 복사 → .env에 붙여넣기
4. Refresh Token 발급:

```bash
# 브라우저에서 이 URL 열기 (YOUR_CLIENT_ID 교체)
# https://www.strava.com/oauth/authorize?client_id=YOUR_CLIENT_ID&response_type=code&redirect_uri=http://localhost&approval_prompt=force&scope=activity:read_all

# 리다이렉트된 URL에서 code= 값 복사 후:
python -c "
import requests
r = requests.post('https://www.strava.com/oauth/token', data={
    'client_id': 'YOUR_CLIENT_ID',
    'client_secret': 'YOUR_CLIENT_SECRET',
    'code': 'CODE_FROM_URL',
    'grant_type': 'authorization_code'
})
print('REFRESH TOKEN:', r.json()['refresh_token'])
"
```

## 3단계: 기존 데이터 동기화 (첫 실행 시 1회)

```bash
# 2026년부터 전체 데이터 동기화
python -m scripts.initial_sync 2026

# 지표 확인
python -c "
from db.database import SessionLocal
from db.models import DailyMetrics
db = SessionLocal()
latest = db.query(DailyMetrics).order_by(DailyMetrics.date.desc()).first()
print(f'최신 지표: CTL={latest.ctl:.1f}, ATL={latest.atl:.1f}, TSB={latest.tsb:.1f}')
print(f'부상 위험: {latest.injury_risk_score:.0f}/100')
"
```

## 4단계: 대시보드 실행

```bash
streamlit run dashboard/app.py
# 브라우저에서 http://localhost:8501 접속
```

## 5단계: Webhook 자동화 (훈련 후 자동 업데이트)

```bash
# 터미널 1: ngrok으로 외부 노출
ngrok http 8000

# 터미널 2: Webhook 서버 실행
uvicorn strava.webhook:app --reload --port 8000

# Webhook 등록 (ngrok URL 사용)
python -c "
from strava.client import register_webhook
result = register_webhook(
    callback_url='https://YOUR-NGROK-URL.ngrok.io/webhook',
    verify_token='my_verify_token'
)
print('Webhook 등록:', result)
"
```

---

## Claude Code 프롬프트 모음

### 기능 추가할 때

```
CLAUDE.md의 프로젝트 구조를 참고해서
[기능 설명]을 구현해줘.
analytics/metrics.py의 기존 함수 시그니처는 유지할 것.
```

### 차트 개선할 때

```
dashboard/pages/3_injury_risk.py의
부상 위험 게이지를 더 직관적으로 개선해줘.
현재 plotly_dark 테마와 기존 색상 체계 유지.
```

### 버그 수정할 때

```
scripts/process_activity.py에서 심박 없는 활동 처리 시
ZeroDivisionError가 발생해. 안전하게 수정해줘.
```
