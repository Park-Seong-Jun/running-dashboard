"""Strava OAuth 2.0 인증 플로우 및 토큰 관리

사용법:
    python -m strava.auth            # 신규 인증 (브라우저 → 코드 붙여넣기)
    python -m strava.auth --revoke   # 현재 토큰 폐기 후 재인증
"""

import argparse
import os
import re
import sys
import webbrowser
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import (
    STRAVA_AUTH_URL,
    STRAVA_CLIENT_ID,
    STRAVA_CLIENT_SECRET,
    STRAVA_REFRESH_TOKEN,
)

_AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
_DEAUTHORIZE_URL = "https://www.strava.com/oauth/deauthorize"
_ENV_FILE = Path(__file__).parent.parent / ".env"


# ── 핵심 함수 ────────────────────────────────────────────────────

def get_authorization_url(redirect_uri: str = "http://localhost") -> str:
    """OAuth 인증 URL 생성"""
    params = (
        f"client_id={STRAVA_CLIENT_ID}"
        f"&redirect_uri={redirect_uri}"
        f"&response_type=code"
        f"&approval_prompt=auto"
        f"&scope=activity:read_all"
    )
    return f"{_AUTHORIZE_URL}?{params}"


def exchange_code(code: str) -> dict:
    """인증 코드 → access_token + refresh_token 교환

    Returns:
        {"access_token": str, "refresh_token": str, "expires_at": int, "athlete": dict}
    """
    resp = requests.post(
        STRAVA_AUTH_URL,
        data={
            "client_id": STRAVA_CLIENT_ID,
            "client_secret": STRAVA_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
        },
    )
    resp.raise_for_status()
    return resp.json()


def revoke_token(access_token: str) -> None:
    """액세스 토큰 폐기 (deauthorize)"""
    resp = requests.post(
        _DEAUTHORIZE_URL,
        data={"access_token": access_token},
    )
    resp.raise_for_status()


def save_refresh_token(refresh_token: str) -> None:
    """.env 파일의 STRAVA_REFRESH_TOKEN 값을 갱신"""
    if not _ENV_FILE.exists():
        _ENV_FILE.write_text(f"STRAVA_REFRESH_TOKEN={refresh_token}\n", encoding="utf-8")
        return

    content = _ENV_FILE.read_text(encoding="utf-8")
    pattern = r"^STRAVA_REFRESH_TOKEN=.*$"
    replacement = f"STRAVA_REFRESH_TOKEN={refresh_token}"

    if re.search(pattern, content, re.MULTILINE):
        new_content = re.sub(pattern, replacement, content, flags=re.MULTILINE)
    else:
        new_content = content.rstrip("\n") + f"\n{replacement}\n"

    _ENV_FILE.write_text(new_content, encoding="utf-8")


# ── CLI 플로우 ───────────────────────────────────────────────────

def _get_fresh_access_token() -> str:
    """현재 refresh_token으로 임시 access_token 발급"""
    resp = requests.post(
        STRAVA_AUTH_URL,
        data={
            "client_id": STRAVA_CLIENT_ID,
            "client_secret": STRAVA_CLIENT_SECRET,
            "refresh_token": STRAVA_REFRESH_TOKEN,
            "grant_type": "refresh_token",
        },
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def run_reauth(do_revoke: bool = False) -> None:
    """대화형 재인증 플로우"""
    print("=" * 55)
    print("  Strava OAuth 재인증")
    print("=" * 55)

    # 1. 기존 토큰 폐기
    if do_revoke and STRAVA_REFRESH_TOKEN:
        print("\n[1/4] 기존 토큰 폐기 중...")
        try:
            access_token = _get_fresh_access_token()
            revoke_token(access_token)
            print("      ✅ 기존 토큰 폐기 완료")
        except Exception as e:
            print(f"      ⚠️  폐기 실패 (무시하고 계속): {e}")
    else:
        print("\n[1/4] 토큰 폐기 건너뜀")

    # 2. 인증 URL 열기
    auth_url = get_authorization_url()
    print(f"\n[2/4] 브라우저에서 스트라바 인증을 진행하세요.")
    print(f"\n  {auth_url}\n")
    try:
        webbrowser.open(auth_url)
        print("      (브라우저를 자동으로 열었습니다)")
    except Exception:
        print("      (브라우저를 직접 열어 위 URL에 접속하세요)")

    # 3. 코드 입력
    print("\n[3/4] 인증 후 리디렉션된 URL 또는 code= 값을 붙여넣으세요.")
    raw = input("  >>> ").strip()

    # URL 전체 또는 code 값만 입력 모두 처리
    match = re.search(r"[?&]code=([^&]+)", raw)
    code = match.group(1) if match else raw

    if not code:
        print("❌ 코드를 찾을 수 없습니다.")
        sys.exit(1)

    # 4. 토큰 교환 및 저장
    print("\n[4/4] 토큰 교환 중...")
    try:
        token_data = exchange_code(code)
    except requests.HTTPError as e:
        print(f"❌ 토큰 교환 실패: {e.response.text}")
        sys.exit(1)

    new_refresh = token_data["refresh_token"]
    athlete = token_data.get("athlete", {})
    save_refresh_token(new_refresh)

    print(f"\n✅ 인증 완료!")
    print(f"   선수명    : {athlete.get('firstname', '')} {athlete.get('lastname', '')}")
    print(f"   Athlete ID: {athlete.get('id', '—')}")
    print(f"   .env 업데이트: STRAVA_REFRESH_TOKEN={new_refresh[:8]}...")
    print("=" * 55)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Strava 토큰 재인증")
    parser.add_argument(
        "--revoke",
        action="store_true",
        help="기존 토큰을 먼저 폐기한 후 재인증",
    )
    args = parser.parse_args()
    run_reauth(do_revoke=args.revoke)
