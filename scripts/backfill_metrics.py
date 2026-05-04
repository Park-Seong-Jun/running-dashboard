"""
DailyMetrics 재계산 + WeeklyMetrics 집계
사용법: python -m scripts.backfill_metrics
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
import pandas as pd
from db.database import init_db, SessionLocal
from db.models import Activity, WeeklyMetrics
from scripts.process_activity import _recompute_pmc_from
from analytics.metrics import calc_trimp, calc_trimp_pace_based, pace_to_min_per_km


def run_backfill_metrics():
    print("=" * 55)
    print(" Running Dashboard  지표 재계산")
    print("=" * 55)

    init_db()
    db = SessionLocal()

    activities = db.query(Activity).order_by(Activity.start_date_local).all()
    if not activities:
        print("활동 데이터가 없습니다.")
        db.close()
        return

    #  1. DailyMetrics + PMC 재계산 
    print(f"\n[1/2] DailyMetrics 재계산 중... ({len(activities)}개 활동)")
    earliest = activities[0]
    _recompute_pmc_from(db, earliest.start_date_local or earliest.start_date)
    print("      완료")

    #  2. WeeklyMetrics 집계 
    print("\n[2/2] WeeklyMetrics 집계 중...")

    rows = []
    for act in activities:
        d = act.start_date_local or act.start_date
        if d is None:
            continue
        week_start = (d - timedelta(days=d.weekday())).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        dist_km = (act.distance_m or 0) / 1000
        dur_min = (act.moving_time_s or 0) / 60
        pace = pace_to_min_per_km(act.average_speed_ms or 0)

        if act.has_heartrate and act.average_heartrate:
            trimp = calc_trimp(dur_min, act.average_heartrate)
        else:
            trimp = calc_trimp_pace_based(dur_min, pace)

        rows.append({
            "week_start": week_start,
            "distance_km": dist_km,
            "duration_min": dur_min,
            "trimp": trimp,
            "pace": pace if pace > 0 else None,
            "hr": act.average_heartrate,
        })

    df = pd.DataFrame(rows)

    weekly_agg = (
        df.groupby("week_start")
        .agg(
            total_distance_km=("distance_km", "sum"),
            total_duration_min=("duration_min", "sum"),
            total_trimp=("trimp", "sum"),
            num_runs=("distance_km", "count"),
            avg_pace_min_per_km=("pace", "mean"),
            avg_heartrate=("hr", "mean"),
            long_run_distance_km=("distance_km", "max"),
        )
        .reset_index()
    )

    db.query(WeeklyMetrics).delete()

    for _, row in weekly_agg.iterrows():
        wm = WeeklyMetrics(
            week_start=row["week_start"],
            total_distance_km=float(row["total_distance_km"]),
            total_duration_min=float(row["total_duration_min"]),
            total_trimp=float(row["total_trimp"]),
            num_runs=int(row["num_runs"]),
            avg_pace_min_per_km=(
                float(row["avg_pace_min_per_km"])
                if pd.notna(row["avg_pace_min_per_km"]) else None
            ),
            avg_heartrate=(
                float(row["avg_heartrate"])
                if pd.notna(row["avg_heartrate"]) else None
            ),
            long_run_distance_km=float(row["long_run_distance_km"]),
        )
        db.add(wm)

    db.commit()
    print(f"      WeeklyMetrics {len(weekly_agg)}주 저장 완료")

    print(f"\n{'=' * 55}")
    print(" 지표 재계산 완료")
    print(f"{'=' * 55}")
    db.close()


if __name__ == "__main__":
    run_backfill_metrics()
