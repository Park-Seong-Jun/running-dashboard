import os
from google import genai
from google.genai import types
from db.models import Activity, DailyMetrics, SessionComment, AIAnalysis
from analytics.metrics import pace_to_min_per_km

SYSTEM = "너는 전문 러닝 코치이자 스포츠 의학 전문가다. 마크다운 없이 평문으로 답한다."
MODEL = "gemini-2.5-flash"


def build_prompt(
    activity: Activity,
    daily: DailyMetrics | None,
    comments: list[SessionComment],
) -> str:
    pace = pace_to_min_per_km(activity.average_speed_ms or 0)
    pace_str = f"{int(pace)}:{int((pace % 1) * 60):02d}" if pace > 0 else "—"
    dist_km = (activity.distance_m or 0) / 1000
    date_str = (
        activity.start_date_local.strftime("%Y-%m-%d")
        if activity.start_date_local else "—"
    )

    pain_lines = []
    for c in comments:
        for zone, pd in (c.pain_map or {}).items():
            pain_lines.append(f"  - {zone}: {pd['type']} {pd['intensity']}/10")

    atl   = f"{daily.atl:.1f}"            if daily else "—"
    ctl   = f"{daily.ctl:.1f}"            if daily else "—"
    tsb   = f"{daily.tsb:.1f}"            if daily else "—"
    acwr  = f"{daily.acwr:.2f}"           if daily and daily.acwr else "—"
    risk  = f"{daily.injury_risk_score:.0f}/100" if daily else "—"

    body_text  = " / ".join(c.body for c in comments if c.body) or "없음"
    pain_text  = "\n".join(pain_lines) or "  없음"

    return f"""다음 러닝 세션을 분석해줘. 4~5문장으로 제한.

세션 정보:
  유형: {activity.sport_type} | 거리: {dist_km:.1f}km
  페이스: {pace_str}/km | 심박: {activity.average_heartrate or "—"}bpm | 날짜: {date_str}

훈련 부하 지표 (기존 분석 결과):
  ATL: {atl} | CTL: {ctl} | TSB: {tsb}
  ACWR: {acwr} | 부상위험점수: {risk}

러너 피드백:
  코멘트: {body_text}
  통증 부위:
{pain_text}

분석 순서: 세션 품질 평가, 통증/부하 기반 부상 위험, 다음 훈련 권고"""


def analyze(
    activity: Activity,
    daily: DailyMetrics | None,
    comments: list[SessionComment],
    db,
) -> str:
    comment_ids = sorted(c.id for c in comments)

    # 동일 코멘트 조합으로 분석한 기록이 있으면 캐시 반환
    for existing in db.query(AIAnalysis).filter(AIAnalysis.activity_id == activity.id).all():
        if sorted(existing.comment_ids or []) == comment_ids:
            return existing.result

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "GEMINI_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요."

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=build_prompt(activity, daily, comments),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM,
            max_output_tokens=600,
        ),
    )
    result = response.text

    db.add(AIAnalysis(activity_id=activity.id, comment_ids=comment_ids, result=result, model=MODEL))
    db.commit()
    return result
