import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
from datetime import datetime, timedelta

from db.database import SessionLocal, init_db
from db.models import Activity, DailyMetrics, SessionComment, AIAnalysis
from analytics.metrics import pace_to_min_per_km
from feedback.body_map import FRONT_ZONES, BACK_ZONES, PAIN_TYPES
from feedback import ai_coach

st.set_page_config(page_title="세션 피드", page_icon="📝", layout="wide")
st.title("📝 세션 피드")
st.caption("세션 코멘트 · 통증 기록 · AI 코치 분석")

# 넓은 화면: 원본 크기 유지 / 좁아질수록 비례 축소
st.markdown("""
<style>
.stat-grid { display: flex; gap: 6px; flex-wrap: nowrap; margin-bottom: 8px; }
.stat-card {
    flex: 1; min-width: 0;
    background: rgba(255,255,255,0.07);
    border-radius: 8px;
    padding: clamp(4px, 0.6vw, 10px) clamp(4px, 0.8vw, 12px);
    text-align: center;
}
.stat-label {
    font-size: clamp(9px, 0.85vw, 13px);
    color: #aaa;
    margin-bottom: 3px;
}
.stat-value {
    font-size: clamp(12px, 1.5vw, 22px);
    font-weight: 600;
    word-break: break-word;
}
.ai-result {
    background: rgba(14, 165, 233, 0.1);
    border-left: 4px solid #0ea5e9;
    padding: 12px 16px;
    border-radius: 4px;
    line-height: 1.7;
    white-space: pre-wrap;
    word-break: break-word;
}
</style>
""", unsafe_allow_html=True)

init_db()


def _fmt_pace(pace: float) -> str:
    if not pace or pace <= 0:
        return "—"
    return f"{int(pace)}:{int((pace % 1) * 60):02d}/km"


def _load_feed(days: int):
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    activities = (
        db.query(Activity)
        .filter(Activity.start_date_local >= cutoff)
        .order_by(Activity.start_date_local.desc())
        .all()
    )
    daily_map: dict[str, DailyMetrics] = {}
    for dm in db.query(DailyMetrics).filter(DailyMetrics.date >= cutoff).all():
        daily_map[dm.date.date().isoformat()] = dm

    result = []
    for act in activities:
        date_key = (act.start_date_local or act.start_date).date().isoformat()
        daily = daily_map.get(date_key)
        comments = (
            db.query(SessionComment)
            .filter(SessionComment.activity_id == act.id)
            .order_by(SessionComment.created_at)
            .all()
        )
        # 분석 이력 전체 로드 (최신순)
        ai_list = (
            db.query(AIAnalysis)
            .filter(AIAnalysis.activity_id == act.id)
            .order_by(AIAnalysis.created_at.desc())
            .all()
        )
        result.append((act, daily, comments, ai_list))

    db.close()
    return result


days = st.selectbox("표시 기간", [7, 14, 30, 60, 90], index=2)
feed = _load_feed(days)

if not feed:
    st.warning("활동 데이터가 없습니다.")
    st.stop()


for act, daily, comments, ai_list in feed:
    date_str = (act.start_date_local or act.start_date).strftime("%Y-%m-%d")
    dist_km = (act.distance_m or 0) / 1000
    pace = pace_to_min_per_km(act.average_speed_ms or 0)
    risk = f"{daily.injury_risk_score:.0f}" if daily else "—"
    expander_label = (
        f"{date_str}  {act.name or act.sport_type}  "
        f"{dist_km:.1f}km  {_fmt_pace(pace)}  부상위험: {risk}"
    )

    with st.expander(expander_label):

        # ── 세션 스탯 카드 ───────────────────────────────────────────
        stats = [
            ("거리", f"{dist_km:.1f} km"),
            ("페이스", _fmt_pace(pace)),
            ("심박", f"{act.average_heartrate:.0f} bpm" if act.average_heartrate else "—"),
            ("ATL", f"{daily.atl:.1f}" if daily else "—"),
            ("TSB", f"{daily.tsb:.1f}" if daily else "—"),
            ("부상위험", f"{risk}/100"),
        ]
        cards_html = "".join(
            f'<div class="stat-card">'
            f'<div class="stat-label">{label}</div>'
            f'<div class="stat-value">{value}</div>'
            f'</div>'
            for label, value in stats
        )
        st.markdown(f'<div class="stat-grid">{cards_html}</div>', unsafe_allow_html=True)

        st.markdown("---")

        # ── 저장된 코멘트 + 수정/삭제 버튼 ─────────────────────────
        if comments:
            st.markdown("**저장된 코멘트**")
            for c in comments:
                edit_key = f"editing_{c.id}"

                if st.session_state.get(edit_key):
                    with st.form(key=f"edit_form_{c.id}"):
                        new_body = st.text_area("코멘트 수정", value=c.body, height=80)
                        ok_col, cancel_col, _ = st.columns([1, 1, 8])
                        save_ok = ok_col.form_submit_button("저장")
                        cancel = cancel_col.form_submit_button("취소")
                    if save_ok:
                        db = SessionLocal()
                        row = db.query(SessionComment).filter(SessionComment.id == c.id).first()
                        if row:
                            row.body = new_body.strip()
                            db.commit()
                        db.close()
                        st.session_state.pop(edit_key)
                        st.rerun()
                    if cancel:
                        st.session_state.pop(edit_key)
                        st.rerun()
                else:
                    st.markdown(f"> {c.body}")
                    if c.pain_map:
                        badges = "  ".join(
                            f"`{zone}` {pd['type']} {pd['intensity']}/10"
                            for zone, pd in c.pain_map.items()
                        )
                        st.caption(f"통증: {badges}")
                    meta = []
                    if c.fatigue:        meta.append(f"피로 {c.fatigue}/10")
                    if c.legs_heaviness: meta.append(f"다리무게감 {c.legs_heaviness}/10")
                    if c.sleep_quality:  meta.append(f"수면 {c.sleep_quality}/10")
                    if meta:
                        st.caption(" · ".join(meta))

                    ec1, ec2, _ = st.columns([1, 1, 10])
                    if ec1.button("✏️ 수정", key=f"btn_edit_{c.id}"):
                        st.session_state[edit_key] = True
                        st.rerun()
                    if ec2.button("🗑️ 삭제", key=f"btn_del_{c.id}"):
                        db = SessionLocal()
                        row = db.query(SessionComment).filter(SessionComment.id == c.id).first()
                        if row:
                            db.delete(row)
                            db.commit()
                        db.close()
                        st.rerun()

            # ── AI 분석 이력 ─────────────────────────────────────────
            st.markdown("---")
            st.markdown("**AI 코치 분석**")

            comment_map = {c.id: c for c in comments}

            if ai_list:
                for idx, ai in enumerate(ai_list, 1):
                    # 이 분석에 사용된 코멘트 표시
                    used_ids = sorted(ai.comment_ids or [])
                    used_previews = []
                    for cid in used_ids:
                        c = comment_map.get(cid)
                        if c:
                            preview = c.body[:30] + ("..." if len(c.body) > 30 else "")
                            used_previews.append(f"#{cid} {preview}")
                    used_str = " / ".join(used_previews) if used_previews else "코멘트 정보 없음"

                    st.markdown(
                        f"**분석 #{idx}** · {ai.created_at.strftime('%Y-%m-%d %H:%M')} · "
                        f"모델: {ai.model}"
                    )
                    st.caption(f"대상 코멘트: {used_str}")

                    result_text = ai.result
                    exp_key = f"ai_exp_{act.id}_{ai.id}"
                    # 기본값: 펼침 (전체 표시)
                    is_exp = st.session_state.get(exp_key, True)

                    if len(result_text) > 100:
                        display = result_text if is_exp else result_text[:100] + "..."
                        st.markdown(
                            f'<div class="ai-result">{display}</div>',
                            unsafe_allow_html=True,
                        )
                        if st.button("접기" if is_exp else "펼치기", key=f"toggle_{act.id}_{ai.id}"):
                            st.session_state[exp_key] = not is_exp
                            st.rerun()
                    else:
                        st.markdown(
                            f'<div class="ai-result">{result_text}</div>',
                            unsafe_allow_html=True,
                        )

                    if idx < len(ai_list):
                        st.markdown("")

            # ── 분석 대상 선택 + 요청 버튼 ──────────────────────────
            st.markdown("**분석할 코멘트 선택**")
            selected_ids = []
            for c in comments:
                preview = c.body[:60] + ("..." if len(c.body) > 60 else "")
                label = f"#{c.id}  {c.created_at.strftime('%m/%d %H:%M')}  {preview}"
                if st.checkbox(label, value=True, key=f"sel_{act.id}_{c.id}"):
                    selected_ids.append(c.id)

            if st.button("AI 분석 요청", key=f"ai_{act.id}"):
                if not selected_ids:
                    st.warning("분석할 코멘트를 1개 이상 선택하세요.")
                else:
                    with st.spinner("AI 코치 분석 중..."):
                        db = SessionLocal()
                        try:
                            sel_comments = [c for c in comments if c.id in selected_ids]
                            ai_coach.analyze(act, daily, sel_comments, db)
                        except Exception as e:
                            db.rollback()
                            err = str(e)
                            if "503" in err or "UNAVAILABLE" in err:
                                st.error("AI 모델 서버가 일시적으로 혼잡합니다. 잠시 후 다시 시도해주세요.")
                            else:
                                st.error(f"AI 분석 중 오류가 발생했습니다: {err}")
                        else:
                            st.rerun()
                        finally:
                            db.close()

        st.markdown("---")

        # ── 코멘트 추가 폼 ───────────────────────────────────────────
        st.markdown("**코멘트 추가**")

        with st.form(key=f"form_{act.id}"):
            body_text = st.text_area(
                "이 세션에 대한 느낌, 특이사항...",
                key=f"body_{act.id}",
                height=100,
            )

            st.markdown("**통증 부위**")
            tab_front, tab_back = st.tabs(["앞면", "뒷면"])
            with tab_front:
                sel_front = st.multiselect("앞면 부위", FRONT_ZONES, key=f"front_{act.id}")
            with tab_back:
                sel_back = st.multiselect("뒷면 부위", BACK_ZONES, key=f"back_{act.id}")

            all_zones = sel_front + sel_back
            pain_map_input = {}
            if all_zones:
                st.markdown("**통증 유형 및 강도**")
                for zone in all_zones:
                    zc1, zc2 = st.columns([2, 1])
                    with zc1:
                        ptype = st.selectbox(zone, PAIN_TYPES, key=f"ptype_{act.id}_{zone}")
                    with zc2:
                        intensity = st.slider("강도", 1, 10, 5, key=f"int_{act.id}_{zone}")
                    pain_map_input[zone] = {"type": ptype, "intensity": intensity}

            st.markdown("**컨디션**")
            sc1, sc2, sc3 = st.columns(3)
            with sc1:
                fatigue = st.slider("피로도", 1, 10, 5, key=f"fatigue_{act.id}")
            with sc2:
                legs = st.slider("다리 무게감", 1, 10, 5, key=f"legs_{act.id}")
            with sc3:
                sleep = st.slider("수면 질", 1, 10, 5, key=f"sleep_{act.id}")

            submitted = st.form_submit_button("저장")

        if submitted:
            if not body_text.strip():
                st.warning("코멘트를 입력해주세요.")
            else:
                db = SessionLocal()
                db.add(SessionComment(
                    activity_id=act.id,
                    body=body_text.strip(),
                    pain_map=pain_map_input,
                    fatigue=fatigue,
                    legs_heaviness=legs,
                    sleep_quality=sleep,
                ))
                db.commit()
                db.close()
                st.success("저장 완료!")
                st.rerun()
