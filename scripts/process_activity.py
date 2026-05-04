import json
from datetime import datetime, timedelta
import pandas as pd
from sqlalchemy.orm import Session
from db.models import Activity, ActivityStream, DailyMetrics
from analytics.metrics import calc_trimp, calc_trimp_pace_based, pace_to_min_per_km, build_pmc_from_df
from analytics.injury_risk import assess_injury_risk


def save_streams(db: Session, activity_id: int, streams: dict) -> None:
    """스트림 데이터 저장 (기존 데이터 교체)"""
    db.query(ActivityStream).filter(ActivityStream.activity_id == activity_id).delete()

    time_data = streams.get("time", {}).get("data", [])
    hr_data = streams.get("heartrate", {}).get("data", [])
    vel_data = streams.get("velocity_smooth", {}).get("data", [])
    alt_data = streams.get("altitude", {}).get("data", [])
    cad_data = streams.get("cadence", {}).get("data", [])
    grade_data = streams.get("grade_smooth", {}).get("data", [])
    dist_data = streams.get("distance", {}).get("data", [])

    n = len(time_data)
    if n == 0:
        db.commit()
        return

    def _get(lst, i):
        return lst[i] if i < len(lst) else None

    rows = []
    for i in range(n):
        vel = _get(vel_data, i)
        pace = (1000 / (vel * 60)) if vel and vel > 0.5 else None
        rows.append(ActivityStream(
            activity_id=activity_id,
            time_index=_get(time_data, i),
            heartrate=_get(hr_data, i),
            pace_min_per_km=pace,
            altitude_m=_get(alt_data, i),
            cadence=_get(cad_data, i),
            grade_pct=_get(grade_data, i),
            distance_m=_get(dist_data, i),
        ))

    db.bulk_save_objects(rows)
    db.commit()


def process_and_save_activity(db: Session, data: dict, with_streams: bool = False):
    """활동 1개 저장 + 지표 갱신

    Args:
        with_streams: True면 Strava Streams API 호출 후 초 단위 데이터도 저장 (Webhook 전용)
    """
    act_id = data["id"]

    # 이미 있으면 업데이트
    existing = db.query(Activity).filter(Activity.id == act_id).first()
    if existing:
        activity = existing
    else:
        activity = Activity(id=act_id)
        db.add(activity)

    # 필드 매핑
    activity.name = data.get("name", "")
    activity.sport_type = data.get("sport_type", data.get("type", "Run"))
    activity.start_date = _parse_dt(data.get("start_date"))
    activity.start_date_local = _parse_dt(data.get("start_date_local"))
    activity.distance_m = data.get("distance", 0)
    activity.moving_time_s = data.get("moving_time", 0)
    activity.elapsed_time_s = data.get("elapsed_time", 0)
    activity.total_elevation_gain_m = data.get("total_elevation_gain", 0)
    activity.average_speed_ms = data.get("average_speed", 0)
    activity.max_speed_ms = data.get("max_speed", 0)
    activity.average_heartrate = data.get("average_heartrate")
    activity.max_heartrate = data.get("max_heartrate")
    activity.average_cadence = data.get("average_cadence")
    activity.suffer_score = data.get("suffer_score")
    activity.has_heartrate = bool(data.get("has_heartrate", False))
    activity.raw_json = json.dumps(data, ensure_ascii=False)

    db.commit()

    # 스트림 데이터 저장 (Webhook 수신 시에만)
    if with_streams:
        try:
            from strava.client import get_activity_streams
            streams = get_activity_streams(act_id)
            save_streams(db, act_id, streams)
        except Exception as e:
            print(f"  ⚠️  스트림 저장 실패 ({act_id}): {e}")

    # PMC 지표 재계산 (이 활동 날짜부터 이후 전체)
    _recompute_pmc_from(db, activity.start_date_local or activity.start_date)


def _recompute_pmc_from(db: Session, from_date: datetime):
    """from_date 이후 DailyMetrics 재계산"""
    # 전체 활동 데이터 로드 (PMC는 처음부터 누적 계산)
    activities = db.query(Activity).order_by(Activity.start_date_local).all()
    if not activities:
        return

    # 날짜별 TRIMP 집계
    rows = []
    for act in activities:
        d = (act.start_date_local or act.start_date).date()
        duration_min = (act.moving_time_s or 0) / 60

        if act.has_heartrate and act.average_heartrate:
            trimp = calc_trimp(duration_min, act.average_heartrate)
        else:
            pace = pace_to_min_per_km(act.average_speed_ms or 0)
            trimp = calc_trimp_pace_based(duration_min, pace)

        rows.append({"date": d, "trimp": trimp,
                     "distance_km": (act.distance_m or 0) / 1000,
                     "duration_min": duration_min})

    df = pd.DataFrame(rows)
    if df.empty:
        return

    # 날짜 범위 채우기 (훈련 없는 날 = 0)
    date_range = pd.date_range(df["date"].min(), datetime.utcnow().date(), freq="D")
    df_daily = df.groupby("date").sum().reindex(
        date_range.date, fill_value=0
    ).reset_index().rename(columns={"index": "date"})

    # PMC 계산
    pmc = build_pmc_from_df(df_daily)

    # DailyMetrics 업서트
    for _, row in pmc.iterrows():
        date_dt = datetime.combine(row["date"], datetime.min.time())
        dm = db.query(DailyMetrics).filter(DailyMetrics.date == date_dt).first()
        if not dm:
            dm = DailyMetrics(date=date_dt)
            db.add(dm)

        dm.trimp = float(row["trimp"])
        dm.distance_km = float(row["distance_km"])
        dm.duration_min = float(row["duration_min"])
        dm.atl = float(row["atl"])
        dm.ctl = float(row["ctl"])
        dm.tsb = float(row["tsb"])
        dm.acwr = float(row["acwr"]) if row["acwr"] else None

        # 부상 위험 평가
        risk = assess_injury_risk(
            acwr=dm.acwr,
            tsb=dm.tsb,
            weekly_volume_km=dm.distance_km * 7,
            prev_weekly_volume_km=dm.distance_km * 7 * 0.9,
            atl=dm.atl,
            ctl=dm.ctl,
        )
        dm.injury_risk_score = risk.score
        dm.injury_risk_flags = json.dumps(risk.flags, ensure_ascii=False)

    db.commit()


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        return None
