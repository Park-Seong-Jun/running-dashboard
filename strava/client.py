import requests
import json
from datetime import datetime
from config import (
    STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET,
    STRAVA_REFRESH_TOKEN, STRAVA_AUTH_URL, STRAVA_API_BASE
)

_access_token = None
_token_expires_at = 0


def get_access_token() -> str:
    """액세스 토큰 반환 (만료 시 자동 갱신)"""
    global _access_token, _token_expires_at

    if _access_token and datetime.utcnow().timestamp() < _token_expires_at - 60:
        return _access_token

    resp = requests.post(STRAVA_AUTH_URL, data={
        "client_id": STRAVA_CLIENT_ID,
        "client_secret": STRAVA_CLIENT_SECRET,
        "refresh_token": STRAVA_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    })
    resp.raise_for_status()
    data = resp.json()
    _access_token = data["access_token"]
    _token_expires_at = data["expires_at"]
    return _access_token


def _headers():
    return {"Authorization": f"Bearer {get_access_token()}"}


def get_athlete() -> dict:
    """내 프로필 조회"""
    r = requests.get(f"{STRAVA_API_BASE}/athlete", headers=_headers())
    r.raise_for_status()
    return r.json()


def get_activities(per_page: int = 100, page: int = 1, after: int = None) -> list[dict]:
    """활동 목록 조회
    
    Args:
        after: Unix timestamp — 이 시간 이후 활동만 조회
    """
    params = {"per_page": per_page, "page": page}
    if after:
        params["after"] = after
    r = requests.get(f"{STRAVA_API_BASE}/athlete/activities", headers=_headers(), params=params)
    r.raise_for_status()
    return r.json()


def get_activity_detail(activity_id: int) -> dict:
    """활동 상세 조회 (심박, 구간 포함)"""
    r = requests.get(f"{STRAVA_API_BASE}/activities/{activity_id}", headers=_headers())
    r.raise_for_status()
    return r.json()


def get_all_activities_since(since_timestamp: int = 0) -> list[dict]:
    """기존 데이터 전체 불러오기 — 페이지네이션 자동 처리
    
    Args:
        since_timestamp: 0이면 전체 기록 조회
    """
    all_activities = []
    page = 1
    print(f"📡 스트라바 데이터 동기화 시작...")

    while True:
        batch = get_activities(per_page=100, page=page, after=since_timestamp if since_timestamp else None)
        if not batch:
            break
        all_activities.extend(batch)
        print(f"  페이지 {page}: {len(batch)}개 활동 수신 (누계: {len(all_activities)}개)")
        page += 1

        # Rate limit 보호: 100 req/15min
        import time
        time.sleep(0.5)

    print(f"✅ 총 {len(all_activities)}개 활동 수신 완료")
    return all_activities


def register_webhook(callback_url: str, verify_token: str) -> dict:
    """Webhook 구독 등록"""
    r = requests.post(
        f"{STRAVA_API_BASE}/push_subscriptions",
        data={
            "client_id": STRAVA_CLIENT_ID,
            "client_secret": STRAVA_CLIENT_SECRET,
            "callback_url": callback_url,
            "verify_token": verify_token,
        }
    )
    r.raise_for_status()
    return r.json()


def list_webhooks() -> list[dict]:
    """등록된 Webhook 목록"""
    r = requests.get(
        f"{STRAVA_API_BASE}/push_subscriptions",
        params={"client_id": STRAVA_CLIENT_ID, "client_secret": STRAVA_CLIENT_SECRET}
    )
    r.raise_for_status()
    return r.json()


def get_activity_streams(activity_id: int) -> dict:
    """활동 스트림 데이터 조회 (초 단위 심박/속도/고도 등)

    Returns:
        {stream_type: {"data": list, ...}}  key_by_type=True 형식
    """
    keys = "heartrate,velocity_smooth,altitude,cadence,grade_smooth,time,distance"
    r = requests.get(
        f"{STRAVA_API_BASE}/activities/{activity_id}/streams",
        headers=_headers(),
        params={"keys": keys, "key_by_type": True},
    )
    r.raise_for_status()
    return r.json()
