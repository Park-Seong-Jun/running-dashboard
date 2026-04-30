import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from datetime import datetime, timedelta
from db.database import SessionLocal
from db.models import DailyMetrics

st.set_page_config(page_title="훈련 부하", page_icon="📊", layout="wide")
st.title("📊 훈련 부하 — PMC 차트")
st.caption("ATL(피로) · CTL(피트니스) · TSB(컨디션) · ACWR")

days = st.selectbox("분석 기간", [60, 90, 180, 365], index=1)

@st.cache_data(ttl=300)
def get_pmc(days):
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = db.query(DailyMetrics).filter(DailyMetrics.date >= cutoff)\
             .order_by(DailyMetrics.date).all()
    db.close()
    return pd.DataFrame([{
        "date": r.date, "atl": r.atl, "ctl": r.ctl,
        "tsb": r.tsb, "acwr": r.acwr, "trimp": r.trimp
    } for r in rows])

df = get_pmc(days)
if df.empty:
    st.warning("데이터가 없습니다.")
    st.stop()

# ── PMC 차트 ────────────────────────────────────────────────────
fig = go.Figure()

fig.add_trace(go.Scatter(
    x=df["date"], y=df["ctl"], name="CTL (피트니스)",
    line=dict(color="#3b82f6", width=2.5),
    fill="tozeroy", fillcolor="rgba(59,130,246,0.08)"
))
fig.add_trace(go.Scatter(
    x=df["date"], y=df["atl"], name="ATL (피로)",
    line=dict(color="#f97316", width=2),
    fill="tozeroy", fillcolor="rgba(249,115,22,0.08)"
))
fig.add_trace(go.Scatter(
    x=df["date"], y=df["tsb"], name="TSB (컨디션)",
    line=dict(color="#a855f7", width=2, dash="dot"),
    yaxis="y2"
))

# TSB 0선
fig.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.2)", yref="y2")

fig.update_layout(
    template="plotly_dark",
    height=420,
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    yaxis=dict(title="부하 (au)", gridcolor="rgba(255,255,255,0.05)"),
    yaxis2=dict(title="TSB", overlaying="y", side="right",
                gridcolor="rgba(255,255,255,0.02)", zeroline=False),
    xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    margin=dict(t=10, b=10),
)
st.plotly_chart(fig, use_container_width=True)

# ── ACWR 차트 ───────────────────────────────────────────────────
st.markdown("### ACWR (급·만성 부하 비율)")
st.caption("안전 구간: 0.8 ~ 1.3 | 1.3 초과 시 부상 위험 증가")

acwr_df = df.dropna(subset=["acwr"])
fig2 = go.Figure()

# 위험 구간 배경
fig2.add_hrect(y0=1.3, y1=2.0, fillcolor="rgba(239,68,68,0.12)", line_width=0,
               annotation_text="위험", annotation_position="top left")
fig2.add_hrect(y0=0.0, y1=0.8, fillcolor="rgba(234,179,8,0.10)", line_width=0,
               annotation_text="과소훈련", annotation_position="bottom left")
fig2.add_hrect(y0=0.8, y1=1.3, fillcolor="rgba(34,197,94,0.08)", line_width=0)

fig2.add_trace(go.Scatter(
    x=acwr_df["date"], y=acwr_df["acwr"], name="ACWR",
    line=dict(color="#22c55e", width=2.5),
    mode="lines+markers", marker=dict(size=4)
))
fig2.add_hline(y=1.3, line_dash="dash", line_color="#ef4444", line_width=1)
fig2.add_hline(y=0.8, line_dash="dash", line_color="#eab308", line_width=1)

fig2.update_layout(
    template="plotly_dark", height=280,
    yaxis=dict(title="ACWR", range=[0, max(acwr_df["acwr"].max() * 1.1, 1.6)],
               gridcolor="rgba(255,255,255,0.05)"),
    xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    margin=dict(t=10, b=10), showlegend=False,
)
st.plotly_chart(fig2, use_container_width=True)
