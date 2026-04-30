import json
from dataclasses import dataclass, field
from config import ACWR_HIGH_RISK, ACWR_LOW_RISK, WEEKLY_VOLUME_SPIKE_PCT


@dataclass
class RiskAssessment:
    score: float = 0.0           # 0~100
    level: str = "LOW"           # LOW / MODERATE / HIGH / CRITICAL
    flags: list = field(default_factory=list)
    recommendations: list = field(default_factory=list)

    @property
    def color(self) -> str:
        return {"LOW": "#22c55e", "MODERATE": "#f59e0b",
                "HIGH": "#f97316", "CRITICAL": "#ef4444"}[self.level]

    @property
    def emoji(self) -> str:
        return {"LOW": "🟢", "MODERATE": "🟡", "HIGH": "🟠", "CRITICAL": "🔴"}[self.level]


def assess_injury_risk(
    acwr: float | None,
    tsb: float,
    weekly_volume_km: float,
    prev_weekly_volume_km: float,
    atl: float,
    ctl: float,
    consecutive_hard_days: int = 0,
    hrv_trend: float | None = None,    # HRV 7일 추세 (양수=상승, 음수=하락)
) -> RiskAssessment:
    """부상 위험 종합 평가
    
    Returns:
        RiskAssessment with score 0~100 and detailed flags
    """
    result = RiskAssessment()
    score = 0.0

    # ── 1. ACWR 검사 (최대 40점) ──────────────────────────────
    if acwr is not None:
        if acwr > 1.5:
            score += 40
            result.flags.append(f"⚠️ ACWR 위험 구간: {acwr:.2f} (임계값 >1.5)")
            result.recommendations.append("즉시 훈련량 30% 감소 및 2~3일 회복 휴식")
        elif acwr > ACWR_HIGH_RISK:
            score += 25
            result.flags.append(f"⚠️ ACWR 주의 구간: {acwr:.2f} (권장 ≤1.3)")
            result.recommendations.append("강도 높은 훈련 자제, 쉬운 러닝 위주로 전환")
        elif acwr < ACWR_LOW_RISK:
            score += 5
            result.flags.append(f"ℹ️ 훈련량 부족: ACWR {acwr:.2f} (권장 ≥0.8)")

    # ── 2. TSB 급락 검사 (최대 25점) ──────────────────────────
    if tsb < -30:
        score += 25
        result.flags.append(f"⚠️ 극심한 피로 누적: TSB {tsb:.1f} (경계 <-30)")
        result.recommendations.append("피로 해소 우선 — 72시간 이내 강도 훈련 금지")
    elif tsb < -20:
        score += 15
        result.flags.append(f"⚠️ 피로 과부하: TSB {tsb:.1f} (경계 <-20)")
        result.recommendations.append("이번 주 훈련량 감소 및 수면 8시간 확보")
    elif tsb < -10:
        score += 7
        result.flags.append(f"ℹ️ 피로 축적 중: TSB {tsb:.1f}")

    # ── 3. 주간 볼륨 급증 검사 (최대 20점) ───────────────────
    if prev_weekly_volume_km > 0:
        spike = (weekly_volume_km - prev_weekly_volume_km) / prev_weekly_volume_km
        if spike > 0.5:
            score += 20
            result.flags.append(f"⚠️ 주간 볼륨 급증: +{spike*100:.0f}% (경계 >30%)")
            result.recommendations.append("10% 룰 준수: 주간 볼륨 증가는 10% 이내로")
        elif spike > WEEKLY_VOLUME_SPIKE_PCT:
            score += 10
            result.flags.append(f"⚠️ 주간 볼륨 증가 과다: +{spike*100:.0f}%")

    # ── 4. 연속 고강도 일수 (최대 10점) ─────────────────────
    if consecutive_hard_days >= 4:
        score += 10
        result.flags.append(f"⚠️ 연속 고강도 {consecutive_hard_days}일 — 회복 부족")
        result.recommendations.append("최소 1~2일 완전 회복일 확보")
    elif consecutive_hard_days >= 3:
        score += 5

    # ── 5. HRV 하락 추세 (최대 5점) ─────────────────────────
    if hrv_trend is not None and hrv_trend < -3:
        score += 5
        result.flags.append(f"⚠️ HRV 하락 추세: {hrv_trend:.1f}ms/week")
        result.recommendations.append("자율신경계 회복 필요 — 수면/스트레스 관리")

    # ── 위험 레벨 결정 ────────────────────────────────────────
    result.score = min(100.0, round(score, 1))
    if result.score >= 70:
        result.level = "CRITICAL"
    elif result.score >= 45:
        result.level = "HIGH"
    elif result.score >= 20:
        result.level = "MODERATE"
    else:
        result.level = "LOW"

    if not result.recommendations:
        result.recommendations.append("현재 훈련 상태 양호 — 계획대로 진행")

    return result
