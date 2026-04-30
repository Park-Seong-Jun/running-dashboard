import numpy as np
import pandas as pd
from config import MAX_HR, REST_HR, ATL_DECAY, CTL_DECAY, ACWR_HIGH_RISK, ACWR_LOW_RISK


def calc_trimp(duration_min: float, avg_hr: float, max_hr: int = MAX_HR, rest_hr: int = REST_HR) -> float:
    """Banister TRIMP 계산 (심박 기반)
    
    Returns:
        TRIMP 값 (단위: au, arbitrary units)
    """
    if avg_hr <= 0 or duration_min <= 0:
        return 0.0
    hrr = (avg_hr - rest_hr) / (max_hr - rest_hr)
    hrr = max(0.0, min(1.0, hrr))  # 0~1 클램프
    return duration_min * hrr * 0.64 * np.exp(1.92 * hrr)


def calc_trimp_pace_based(duration_min: float, avg_pace_min_per_km: float) -> float:
    """심박 없을 때 페이스 기반 TRIMP 근사
    
    페이스 → 상대적 운동 강도 매핑 (경험적 값)
    """
    if duration_min <= 0 or avg_pace_min_per_km <= 0:
        return 0.0
    
    # 페이스 구간별 RPE 추정 (min/km → 상대강도 0~1)
    if avg_pace_min_per_km > 7.0:      intensity = 0.5   # 매우 쉬운 조깅
    elif avg_pace_min_per_km > 6.0:    intensity = 0.6   # 쉬운 페이스
    elif avg_pace_min_per_km > 5.5:    intensity = 0.7   # 편한 페이스
    elif avg_pace_min_per_km > 5.0:    intensity = 0.78  # 마라톤 페이스
    elif avg_pace_min_per_km > 4.5:    intensity = 0.85  # 템포 페이스
    elif avg_pace_min_per_km > 4.0:    intensity = 0.92  # 인터벌 페이스
    else:                               intensity = 0.97  # 최대 강도
    
    return duration_min * intensity * 0.64 * np.exp(1.92 * intensity)


def build_pmc_from_df(df: pd.DataFrame) -> pd.DataFrame:
    """Performance Management Chart 계산
    
    Args:
        df: columns=[date, trimp] — 날짜별 TRIMP (결측일 = 0)
    
    Returns:
        df with columns=[date, trimp, atl, ctl, tsb, acwr]
    """
    df = df.copy().sort_values("date").reset_index(drop=True)
    
    atl_vals, ctl_vals, tsb_vals = [], [], []
    atl, ctl = 0.0, 0.0

    for _, row in df.iterrows():
        trimp = row["trimp"]
        # 지수 가중 이동 평균
        atl = atl + (trimp - atl) / ATL_DECAY
        ctl = ctl + (trimp - ctl) / CTL_DECAY
        tsb = ctl - atl
        atl_vals.append(round(atl, 2))
        ctl_vals.append(round(ctl, 2))
        tsb_vals.append(round(tsb, 2))

    df["atl"] = atl_vals
    df["ctl"] = ctl_vals
    df["tsb"] = tsb_vals
    df["acwr"] = _calc_acwr_series(df["trimp"].values)
    return df


def _calc_acwr_series(trimp_arr: np.ndarray) -> list:
    """ACWR 시계열 계산 (7일 / 28일 롤링)"""
    acwr_vals = []
    for i in range(len(trimp_arr)):
        acute = trimp_arr[max(0, i-6):i+1].sum()       # 최근 7일 합계
        chronic_window = trimp_arr[max(0, i-27):i+1]
        chronic_weeks = len(chronic_window) / 7
        chronic = chronic_window.sum() / max(chronic_weeks, 1)  # 주당 평균
        
        if chronic > 0:
            acwr_vals.append(round(acute / chronic, 3))
        else:
            acwr_vals.append(None)
    return acwr_vals


def pace_to_min_per_km(speed_ms: float) -> float:
    """m/s → min/km 변환"""
    if speed_ms <= 0:
        return 0.0
    return round(1000 / speed_ms / 60, 2)


def hr_zone(avg_hr: float, max_hr: int = MAX_HR) -> int:
    """심박 구간 반환 (1~5)"""
    pct = avg_hr / max_hr
    if pct < 0.60:  return 1
    if pct < 0.70:  return 2
    if pct < 0.80:  return 3
    if pct < 0.90:  return 4
    return 5
