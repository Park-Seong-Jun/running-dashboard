"""
기존 스트라바 데이터 전체 동기화 스크립트
사용법: python -m scripts.initial_sync
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from datetime import datetime
from db.database import init_db, SessionLocal
from db.models import Activity
from strava.client import get_all_activities_since
from scripts.process_activity import process_and_save_activity


def run_initial_sync(since_year: int = 2020):
    """스트라바 전체 기록 동기화
    
    Args:
        since_year: 이 연도부터 동기화 (기본 2020)
    """
    print("=" * 55)
    print("🏃 Running Dashboard — 초기 데이터 동기화")
    print("=" * 55)

    # DB 초기화
    init_db()
    db = SessionLocal()

    # since_year 1월 1일 Unix timestamp
    since_ts = int(datetime(since_year, 1, 1).timestamp())
    print(f"📅 {since_year}년 이후 데이터 동기화 시작\n")

    # 기존에 저장된 활동 ID 목록 (중복 방지)
    existing_ids = {a.id for a in db.query(Activity.id).all()}
    print(f"💾 이미 저장된 활동: {len(existing_ids)}개\n")

    # 전체 활동 목록 조회
    activities = get_all_activities_since(since_ts)

    # 달리기 활동만 필터링
    run_types = {"Run", "TrailRun", "VirtualRun", "Treadmill"}
    runs = [a for a in activities if a.get("sport_type") in run_types]
    print(f"\n🏃 달리기 활동: {len(runs)}개 (전체 {len(activities)}개 중)\n")

    # 저장
    saved, skipped, failed = 0, 0, 0
    for i, act in enumerate(runs):
        act_id = act["id"]
        if act_id in existing_ids:
            skipped += 1
            continue
        try:
            process_and_save_activity(db, act)
            saved += 1
            if saved % 10 == 0:
                print(f"  진행 중... {saved}개 저장")
        except Exception as e:
            print(f"  ❌ 활동 {act_id} 저장 실패: {e}")
            failed += 1

    print(f"\n{'=' * 55}")
    print(f"✅ 동기화 완료!")
    print(f"   저장: {saved}개 | 건너뜀: {skipped}개 | 실패: {failed}개")
    print(f"{'=' * 55}")
    print("\n다음 단계:")
    print("  python -m scripts.backfill_metrics   # 지표 계산")
    print("  streamlit run dashboard/app.py        # 대시보드 실행")

    db.close()


if __name__ == "__main__":
    year = int(sys.argv[1]) if len(sys.argv) > 1 else 2020
    run_initial_sync(since_year=year)
