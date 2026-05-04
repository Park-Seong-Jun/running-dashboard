"""
기존 활동 전체의 스트림 데이터 백필
사용법: python -m scripts.backfill_streams
"""
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import init_db, SessionLocal
from db.models import Activity, ActivityStream
from strava.client import get_activity_streams
from scripts.process_activity import save_streams

RATE_LIMIT_PER_WINDOW = 100
RATE_LIMIT_WAIT_SEC = 900  # 15분


def run_backfill_streams():
    print("=" * 55)
    print(" Running Dashboard  스트림 데이터 백필")
    print("=" * 55)

    init_db()
    db = SessionLocal()

    activities = (
        db.query(Activity.id, Activity.name, Activity.start_date_local)
        .order_by(Activity.start_date_local)
        .all()
    )

    existing = {row[0] for row in db.query(ActivityStream.activity_id).distinct().all()}
    to_process = [a for a in activities if a.id not in existing]

    print(
        f"총 {len(activities)}개 활동 중 {len(to_process)}개 처리 예정 "
        f"({len(existing)}개 이미 저장)\n"
    )

    saved, failed, req_count = 0, 0, 0

    for i, act in enumerate(to_process):
        if req_count > 0 and req_count % RATE_LIMIT_PER_WINDOW == 0:
            print(f"\n Rate limit 도달 ({req_count}건). 15분 대기 중...")
            time.sleep(RATE_LIMIT_WAIT_SEC)

        try:
            streams = get_activity_streams(act.id)
            save_streams(db, act.id, streams)
            saved += 1
            req_count += 1
            if saved % 10 == 0 or saved == 1:
                name = (act.name or f"Activity {act.id}")[:35]
                print(f"  [{i + 1}/{len(to_process)}]  {name} (누계 {saved}개)")
        except Exception as e:
            print(f"  [{i + 1}/{len(to_process)}]  {act.id} 실패: {e}")
            failed += 1
            req_count += 1

    print(f"\n{'=' * 55}")
    print(f" 완료! 저장: {saved}개 | 실패: {failed}개")
    print(f"{'=' * 55}")
    db.close()


if __name__ == "__main__":
    run_backfill_streams()
