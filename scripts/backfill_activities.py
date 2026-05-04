"""
기존 활동 전체를 Strava 상세 API로 재동기화
- perceived_exertion, suffer_score 등 누락 필드 업데이트
- Rate limit: 100 req/15min
사용법: python -m scripts.backfill_activities
"""
import sys
import os
import json
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import init_db, SessionLocal
from db.models import Activity
from strava.client import get_activity_detail
from analytics.metrics import calc_trimp, calc_trimp_pace_based, pace_to_min_per_km
from scripts.process_activity import _recompute_pmc_from

RATE_LIMIT_PER_WINDOW = 100
RATE_LIMIT_WAIT_SEC = 900  # 15분


def run_backfill_activities():
    print("=" * 55)
    print(" Running Dashboard  활동 상세 데이터 재동기화")
    print("=" * 55)

    init_db()
    db = SessionLocal()

    activities = (
        db.query(Activity)
        .order_by(Activity.start_date_local)
        .all()
    )
    total = len(activities)
    print(f"대상 활동: {total}개\n")

    updated, failed, req_count = 0, 0, 0

    for i, act in enumerate(activities):
        if req_count > 0 and req_count % RATE_LIMIT_PER_WINDOW == 0:
            print(f"\n Rate limit 도달 ({req_count}건). 15분 대기 중...")
            time.sleep(RATE_LIMIT_WAIT_SEC)

        try:
            data = get_activity_detail(act.id)

            # 상세 API에서만 오는 필드 업데이트
            act.suffer_score = data.get("suffer_score") or act.suffer_score
            act.perceived_exertion = data.get("perceived_exertion") or act.perceived_exertion

            # 기본 필드도 갱신 (최신 스트라바 데이터 반영)
            act.name = data.get("name", act.name)
            act.average_heartrate = data.get("average_heartrate") or act.average_heartrate
            act.max_heartrate = data.get("max_heartrate") or act.max_heartrate
            act.average_cadence = data.get("average_cadence") or act.average_cadence
            act.has_heartrate = bool(data.get("has_heartrate", act.has_heartrate))
            act.raw_json = json.dumps(data, ensure_ascii=False)

            updated += 1
            req_count += 1

            if updated % 10 == 0 or updated == 1:
                name = (act.name or f"Activity {act.id}")[:35]
                print(f"  [{i + 1}/{total}]  {name} (누계 {updated}개)")

        except Exception as e:
            print(f"  [{i + 1}/{total}]  {act.id} 실패: {e}")
            failed += 1
            req_count += 1

    db.commit()
    print(f"\n업데이트 완료: {updated}개 | 실패: {failed}개")

    # 전체 PMC 재계산 (1회)
    print("\n PMC 지표 재계산 중...")
    earliest = db.query(Activity).order_by(Activity.start_date_local).first()
    if earliest:
        _recompute_pmc_from(db, earliest.start_date_local or earliest.start_date)
        print("PMC 재계산 완료")

    print(f"\n{'=' * 55}")
    print(" 활동 재동기화 완료")
    print(f"{'=' * 55}")
    db.close()


if __name__ == "__main__":
    run_backfill_activities()
