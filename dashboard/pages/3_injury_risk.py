import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import json
from datetime import datetime, timedelta
from db.database import SessionLocal
from db.models import DailyMetrics, Activity
from analytics.injury_risk import assess_injury_risk

st.set_page_config(page_title="부상 위험", page_icon="🚨", layout="wide")
st.title("🚨 부상 위험 모니터링")

@st.cache_data(ttl=300)
def load_risk_data(days=90):
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = db.query(DailyMetrics).filter(DailyMetrics.date >= cutoff)\
             .order_by(DailyMetrics.date).all()
    db.close()
    data = []
    for r in rows:
        flags = []
        try:
            flags = json.loads(r.injury_risk_flags) if r.injury_risk_flags else []
        except Exception:
            pass
        data.append({
            "date": r.date, "risk_score": r.injury_risk_score,
            "acwr": r.acwr, "tsb": r.tsb, "atl": r.atl, "ctl": r.ctl,
            "flags": flags
        })
    return pd.DataFrame(data)

days = st.selectbox("분석 기간", [30, 60, 90, 180], index=1)
df = load_risk_data(days)

if df.empty:
    st.warning("데이터가 없습니다.")
    st.stop()

latest = df.iloc[-1]
risk = latest["risk_score"]

# ── 현재 위험도 게이지 ──────────────────────────────────────────
col_gauge, col_flags = st.columns([1, 1.5])

with col_gauge:
    if risk >= 70:   color, label = "#ef4444", "CRITICAL"
    elif risk >= 45: color, label = "#f97316", "HIGH"
    elif risk >= 20: color, label = "#f59e0b", "MODERATE"
    else:            color, label = "#22c55e", "LOW"

    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number",
        value=risk,
        title={"text": "오늘 부상 위험 점수", "font": {"size": 15}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
            "bar": {"color": color},
            "steps": [
                {"range": [0, 20], "color": "rgba(34,197,94,0.15)"},
                {"range": [20, 45], "color": "rgba(234,179,8,0.15)"},
                {"range": [45, 70], "color": "rgba(249,115,22,0.15)"},
                {"range": [70, 100], "color": "rgba(239,68,68,0.15)"},
            ],
            "threshold": {"line": {"color": color, "width": 3}, "value": risk}
        },
        number={"suffix": "", "font": {"size": 48, "color": color}}
    ))
    fig_gauge.update_layout(
        height=280, template="plotly_dark",
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=40, b=10, l=20, r=20)
    )
    st.plotly_chart(fig_gauge, use_container_width=True)
    st.markdown(f"<h3 style='text-align:center; color:{color}'>{label}</h3>",
                unsafe_allow_html=True)

with col_flags:
    st.markdown("#### 감지된 위험 요인")
    flags = latest["flags"] if isinstance(latest["flags"], list) else []
    if flags:
        for flag in flags:
            st.markdown(f"- {flag}")
    else:
        st.success("현재 감지된 위험 요인 없음 ✅")

    st.markdown("---")
    st.markdown("**주요 지표**")
    c1, c2 = st.columns(2)
    c1.metric("ATL (피로)", f"{latest['atl']:.1f}")
    c1.metric("TSB (컨디션)", f"{latest['tsb']:+.1f}")
    c2.metric("CTL (피트니스)", f"{latest['ctl']:.1f}")
    if latest["acwr"]:
        acwr_val = latest["acwr"]
        delta_color = "normal" if 0.8 <= acwr_val <= 1.3 else "inverse"
        c2.metric("ACWR", f"{acwr_val:.2f}",
                  delta="위험 구간" if acwr_val > 1.3 else None,
                  delta_color="inverse")

# ── 위험도 추이 차트 ────────────────────────────────────────────
st.markdown("### 부상 위험 점수 추이")

fig2 = go.Figure()

# 위험 구간 배경
fig2.add_hrect(y0=70, y1=100, fillcolor="rgba(239,68,68,0.12)", line_width=0, annotation_text="CRITICAL")
fig2.add_hrect(y0=45, y1=70,  fillcolor="rgba(249,115,22,0.10)", line_width=0, annotation_text="HIGH")
fig2.add_hrect(y0=20, y1=45,  fillcolor="rgba(234,179,8,0.08)",  line_width=0, annotation_text="MODERATE")

# 위험 점수 선
fig2.add_trace(go.Scatter(
    x=df["date"], y=df["risk_score"],
    name="부상 위험 점수",
    line=dict(color="#f97316", width=2.5),
    fill="tozeroy", fillcolor="rgba(249,115,22,0.08)",
    mode="lines+markers",
    marker=dict(
        size=[10 if s >= 45 else 4 for s in df["risk_score"]],
        color=["#ef4444" if s >= 70 else "#f97316" if s >= 45 else "#f59e0b" if s >= 20 else "#22c55e"
               for s in df["risk_score"]],
    )
))

fig2.update_layout(
    template="plotly_dark", height=320,
    yaxis=dict(title="위험 점수", range=[0, 105], gridcolor="rgba(255,255,255,0.05)"),
    xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    margin=dict(t=10, b=10), showlegend=False,
    hovermode="x unified",
)
st.plotly_chart(fig2, use_container_width=True)

# ── 위험 달력 히트맵 ────────────────────────────────────────────
st.markdown("### 위험도 달력")
df["week"] = df["date"].apply(lambda d: d.isocalendar()[1])
df["dow"] = df["date"].apply(lambda d: d.weekday())
df["risk_label"] = df["risk_score"].apply(
    lambda s: "CRITICAL" if s >= 70 else "HIGH" if s >= 45 else "MODERATE" if s >= 20 else "LOW"
)

fig3 = px.density_heatmap(
    df, x="week", y="dow", z="risk_score",
    color_continuous_scale=["#22c55e", "#f59e0b", "#f97316", "#ef4444"],
    range_color=[0, 100],
    labels={"week": "주차", "dow": "요일", "risk_score": "위험 점수"},
)
fig3.update_layout(
    template="plotly_dark", height=200,
    yaxis=dict(tickvals=[0,1,2,3,4,5,6],
               ticktext=["월","화","수","목","금","토","일"]),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    margin=dict(t=10, b=30),
    coloraxis_colorbar=dict(title="위험 점수"),
)
st.plotly_chart(fig3, use_container_width=True)
