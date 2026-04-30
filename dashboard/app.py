import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from db.database import SessionLocal
from db.models import Activity, DailyMetrics

st.set_page_config(
    page_title="Running Dashboard",
    page_icon="🏃",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ─────────────────────────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: #1e1e2e;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        border: 1px solid #2a2a3e;
    }
    .risk-badge {
        display: inline-block;
        padding: 4px 14px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .stMetric label { font-size: 0.78rem !important; color: #888 !important; }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300)
def load_daily_metrics(days: int = 180) -> pd.DataFrame:
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = db.query(DailyMetrics).filter(DailyMetrics.date >= cutoff)\
             .order_by(DailyMetrics.date).all()
    db.close()
    return pd.DataFrame([{
        "date": r.date, "trimp": r.trimp, "distance_km": r.distance_km,
        "duration_min": r.duration_min, "atl": r.atl, "ctl": r.ctl,
        "tsb": r.tsb, "acwr": r.acwr,
        "injury_risk_score": r.injury_risk_score,
    } for r in rows])


@st.cache_data(ttl=300)
def load_activities(days: int = 90) -> pd.DataFrame:
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = db.query(Activity).filter(Activity.start_date_local >= cutoff)\
             .order_by(Activity.start_date_local.desc()).all()
    db.close()
    return pd.DataFrame([{
        "date": r.start_date_local,
        "name": r.name,
        "distance_km": round((r.distance_m or 0) / 1000, 2),
        "duration_min": round((r.moving_time_s or 0) / 60, 1),
        "avg_pace": _pace(r.average_speed_ms),
        "avg_hr": r.average_heartrate,
        "elevation_m": r.total_elevation_gain_m,
    } for r in rows])


def _pace(speed_ms):
    if not speed_ms or speed_ms <= 0:
        return None
    sec_per_km = 1000 / speed_ms
    return f"{int(sec_per_km // 60)}:{int(sec_per_km % 60):02d}"


# ── 사이드바 ────────────────────────────────────────────────────
with st.sidebar:
    st.title("🏃 Running Dashboard")
    st.markdown("---")

    days = st.selectbox("분석 기간", [30, 60, 90, 180, 365], index=2)
    st.markdown("---")

    dm = load_daily_metrics(days)
    if not dm.empty:
        latest = dm.iloc[-1]
        risk_score = latest["injury_risk_score"]

        if risk_score >= 70:
            risk_color, risk_label = "#ef4444", "CRITICAL 🔴"
        elif risk_score >= 45:
            risk_color, risk_label = "#f97316", "HIGH 🟠"
        elif risk_score >= 20:
            risk_color, risk_label = "#f59e0b", "MODERATE 🟡"
        else:
            risk_color, risk_label = "#22c55e", "LOW 🟢"

        st.markdown(f"""
        **오늘 부상 위험도**  
        <span style='color:{risk_color}; font-size:1.3rem; font-weight:700'>{risk_label}</span>  
        <span style='color:#888; font-size:0.8rem'>점수: {risk_score:.0f}/100</span>
        """, unsafe_allow_html=True)
        st.markdown("---")

        st.markdown("**현재 컨디션 지표**")
        st.metric("CTL (피트니스)", f"{latest['ctl']:.1f}")
        st.metric("ATL (피로)", f"{latest['atl']:.1f}")
        st.metric("TSB (컨디션)", f"{latest['tsb']:+.1f}")
        if latest["acwr"]:
            st.metric("ACWR", f"{latest['acwr']:.2f}")

    st.markdown("---")
    if st.button("🔄 데이터 새로고침"):
        st.cache_data.clear()
        st.rerun()


# ── 메인 페이지 ──────────────────────────────────────────────
st.title("훈련 분석 대시보드")
st.caption(f"최근 {days}일 데이터 기준 · 마지막 업데이트: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

# 페이지는 dashboard/pages/ 폴더의 멀티페이지로 분리됨
# 여기서는 Overview 요약만 표시

if dm.empty:
    st.warning("⚠️ 데이터가 없습니다. `python -m scripts.initial_sync` 를 먼저 실행하세요.")
    st.code("python -m scripts.initial_sync 2022")
else:
    acts = load_activities(days)

    # 요약 KPI
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("총 달리기 횟수", f"{len(acts)}회")
    col2.metric("총 거리", f"{acts['distance_km'].sum():.0f} km")
    col3.metric("총 시간", f"{acts['duration_min'].sum() / 60:.1f} h")
    col4.metric("주간 평균 거리", f"{acts['distance_km'].sum() / (days / 7):.1f} km")
    col5.metric("최장 거리", f"{acts['distance_km'].max():.1f} km")
