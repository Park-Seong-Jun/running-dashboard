import numpy as np
import pandas as pd
from config import MAX_HR, REST_HR


def estimate_vo2max_from_hr(
    avg_pace_min_per_km: float,
    avg_hr: float,
    max_hr: int = MAX_HR,
    rest_hr: int = REST_HR,
) -> float:
    """심박수 기반 VO2max 추정 (ACSM 평지 달리기 공식 + 선형 %VO2max 근사)

    Returns:
        VO2max mL/kg/min. 데이터 부족 시 0.0.
    """
    if avg_pace_min_per_km <= 0 or avg_hr <= 0 or max_hr <= rest_hr:
        return 0.0
    speed_m_per_min = 1000 / avg_pace_min_per_km
    vo2_at_pace = 0.2 * speed_m_per_min + 3.5
    pct_vo2max = min(avg_hr / max_hr, 1.0)
    if pct_vo2max <= 0:
        return 0.0
    return round(vo2_at_pace / pct_vo2max, 1)


def estimate_vo2max_from_race(distance_km: float, time_min: float) -> float:
    """레이스 기록으로 VDOT(VO2max) 추정 (Jack Daniels 공식)

    Args:
        distance_km: 레이스 거리 (km)
        time_min: 완주 시간 (분)

    Returns:
        VDOT ≈ VO2max (mL/kg/min). 유효하지 않으면 0.0.
    """
    if distance_km <= 0 or time_min <= 0:
        return 0.0
    v = distance_km * 1000 / time_min  # m/min
    vo2 = -4.60 + 0.182258 * v + 0.000104 * v ** 2
    pct = (
        0.8
        + 0.1894393 * np.exp(-0.012778 * time_min)
        + 0.2989558 * np.exp(-0.1932605 * time_min)
    )
    if pct <= 0:
        return 0.0
    return round(vo2 / pct, 1)


def aerobic_efficiency(avg_pace_min_per_km: float, avg_hr: float) -> float:
    """에어로빅 효율성 계산 (Efficiency Factor)

    EF = 속도(m/min) / 평균 심박수.
    높을수록 같은 심박수에서 더 빠르게 달림을 의미.

    Returns:
        EF (m/min per bpm). 유효하지 않으면 0.0.
    """
    if avg_pace_min_per_km <= 0 or avg_hr <= 0:
        return 0.0
    speed_m_per_min = 1000 / avg_pace_min_per_km
    return round(speed_m_per_min / avg_hr, 3)


def calc_best_efforts(df: pd.DataFrame) -> dict:
    """거리별 최고 페이스 기록 추출

    Args:
        df: columns=[date, distance_km, avg_pace_min_per_km]

    Returns:
        {distance_label: {"pace": float, "date": datetime, "distance_km": float}}
    """
    buckets = {
        "5K":  (4.5, 5.5),
        "10K": (9.0, 11.0),
        "하프": (19.0, 22.0),
        "풀":  (40.0, 44.0),
    }
    results = {}
    for label, (lo, hi) in buckets.items():
        sub = df[
            (df["distance_km"] >= lo)
            & (df["distance_km"] <= hi)
            & (df["avg_pace_min_per_km"] > 0)
        ]
        if sub.empty:
            continue
        best = sub.loc[sub["avg_pace_min_per_km"].idxmin()]
        results[label] = {
            "pace": best["avg_pace_min_per_km"],
            "date": best["date"],
            "distance_km": best["distance_km"],
        }
    return results
