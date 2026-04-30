import os
from dotenv import load_dotenv

load_dotenv()

# Strava
STRAVA_CLIENT_ID = os.getenv("STRAVA_CLIENT_ID")
STRAVA_CLIENT_SECRET = os.getenv("STRAVA_CLIENT_SECRET")
STRAVA_REFRESH_TOKEN = os.getenv("STRAVA_REFRESH_TOKEN")
STRAVA_WEBHOOK_VERIFY_TOKEN = os.getenv("STRAVA_WEBHOOK_VERIFY_TOKEN", "my_verify_token")
STRAVA_API_BASE = "https://www.strava.com/api/v3"
STRAVA_AUTH_URL = "https://www.strava.com/oauth/token"

# 신체 정보
MAX_HR = int(os.getenv("ATHLETE_MAX_HR", 185))
REST_HR = int(os.getenv("ATHLETE_REST_HR", 48))
WEIGHT_KG = float(os.getenv("ATHLETE_WEIGHT_KG", 70))

# PMC 상수
ATL_DECAY = 7    # 급성 부하 시정수 (일)
CTL_DECAY = 42   # 만성 부하 시정수 (일)

# 부상 위험 임계값
ACWR_HIGH_RISK = 1.3
ACWR_LOW_RISK = 0.8
WEEKLY_VOLUME_SPIKE_PCT = 0.30  # 주간 볼륨 30% 이상 증가 시 경고

# DB
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./running.db")
