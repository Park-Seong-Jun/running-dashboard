import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

from db.database import SessionLocal
from db.models import Activity, ActivityStream, WeeklyMetrics
from analytics.metrics import pace_to_min_per_km, hr_zone
from analytics.performance import (
    estimate_vo2max_from_hr,
    aerobic_efficiency,
    calc_best_efforts,
)
from config import MAX_HR

st.set_page_config(page_title="퍼포먼스", page_icon="📈", layout="wide")
st.title("📈 퍼포먼스")

_LAYOUT = dict(
    template="plotly_dark",
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    margin=dict(t=10, b=10),
)
_XAXIS = dict(gridcolor="rgba(255,255,255,0.05)")
_YAXIS = dict(gridcolor="rgba(255,255,255,0.05)")


def _fmt_pace(min_per_km: float) -> str:
    if not min_per_km or min_per_km <= 0:
        return "—"
    mins = int(min_per_km)
    secs = int(round((min_per_km - mins) * 60))
    return f"{mins}:{secs:02d} /km"


# ══════════════════════════════════════════════════════════════════
# 섹션 1 — 활동 드릴다운
# ══════════════════════════════════════════════════════════════════

st.markdown("## 🔍 활동 드릴다운")


@st.cache_data(ttl=300)
def load_activity_list() -> pd.DataFrame:
    db = SessionLocal()
    rows = (
        db.query(Activity)
        .order_by(Activity.start_date_local.desc())
        .limit(200)
        .all()
    )
    db.close()
    return pd.DataFrame([
        {
            "id": r.id,
            "label": (
                f"{r.start_date_local.strftime('%Y-%m-%d') if r.start_date_local else '??'}"
                f"  {r.name or '이름 없음'}"
                f"  ({(r.distance_m or 0) / 1000:.1f} km)"
            ),
            "date": r.start_date_local,
            "distance_km": (r.distance_m or 0) / 1000,
        }
        for r in rows
    ])


@st.cache_data(ttl=300)
def load_stream_data(activity_id: int) -> pd.DataFrame:
    db = SessionLocal()
    rows = (
        db.query(ActivityStream)
        .filter(ActivityStream.activity_id == activity_id)
        .order_by(ActivityStream.time_index)
        .all()
    )
    db.close()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([
        {
            "time_s": r.time_index,
            "dist_km": (r.distance_m or 0) / 1000,
            "heartrate": r.heartrate,
            "pace": r.pace_min_per_km,
            "altitude_m": r.altitude_m,
            "cadence": r.cadence,
            "grade_pct": r.grade_pct,
        }
        for r in rows
    ])


act_list = load_activity_list()

if act_list.empty:
    st.warning("활동 데이터가 없습니다.")
else:
    selected_label = st.selectbox(
        "활동 선택",
        options=act_list["label"].tolist(),
        index=0,
    )
    selected_id = int(act_list.loc[act_list["label"] == selected_label, "id"].iloc[0])
    stream_df = load_stream_data(selected_id)

    if stream_df.empty:
        st.info(
            "이 활동의 스트림 데이터가 없습니다. "
            "`python -m scripts.backfill_streams` 을 실행해 데이터를 채워주세요."
        )
    else:
        pace_df = stream_df[stream_df["pace"].notna() & (stream_df["pace"] < 20)]
        hr_df = stream_df[stream_df["heartrate"].notna()]

        # ── 메인 차트: 페이스 + 심박 (이중 Y축) ─────────────────────
        st.markdown("### 페이스 · 심박")

        fig_ph = make_subplots(specs=[[{"secondary_y": True}]])

        if not pace_df.empty:
            fig_ph.add_trace(
                go.Scatter(
                    x=pace_df["dist_km"],
                    y=pace_df["pace"],
                    name="페이스",
                    line=dict(color="#63b3ed", width=1.5),
                    mode="lines",
                    hovertemplate="거리: %{x:.2f} km<br>페이스: %{y:.2f} min/km<extra></extra>",
                ),
                secondary_y=False,
            )

        if not hr_df.empty:
            fig_ph.add_trace(
                go.Scatter(
                    x=hr_df["dist_km"],
                    y=hr_df["heartrate"],
                    name="심박",
                    line=dict(color="#fc8181", width=1.5),
                    mode="lines",
                    hovertemplate="거리: %{x:.2f} km<br>심박: %{y:.0f} bpm<extra></extra>",
                ),
                secondary_y=True,
            )

        fig_ph.update_yaxes(
            title_text="페이스 (min/km)",
            autorange="reversed",
            gridcolor="rgba(255,255,255,0.05)",
            secondary_y=False,
        )
        fig_ph.update_yaxes(
            title_text="심박 (bpm)",
            gridcolor="rgba(255,255,255,0.05)",
            secondary_y=True,
        )
        fig_ph.update_layout(
            **_LAYOUT,
            height=320,
            xaxis=dict(title="거리 (km)", gridcolor="rgba(255,255,255,0.05)"),
            hovermode="x unified",
            legend=dict(orientation="h", y=1.08),
        )
        st.plotly_chart(fig_ph, use_container_width=True)

        # ── 서브 차트 1: 고도 프로파일 ───────────────────────────────
        alt_df = stream_df[stream_df["altitude_m"].notna()]
        if not alt_df.empty:
            st.markdown("### 고도 프로파일")
            fig_alt = go.Figure(go.Scatter(
                x=alt_df["dist_km"],
                y=alt_df["altitude_m"],
                fill="tozeroy",
                fillcolor="rgba(251,191,36,0.15)",
                line=dict(color="#fbbf24", width=1.5),
                name="고도",
                hovertemplate="거리: %{x:.2f} km<br>고도: %{y:.0f} m<extra></extra>",
            ))
            fig_alt.update_layout(
                **_LAYOUT,
                height=200,
                xaxis=dict(title="거리 (km)", gridcolor="rgba(255,255,255,0.05)"),
                yaxis=dict(title="고도 (m)", gridcolor="rgba(255,255,255,0.05)"),
                showlegend=False,
            )
            st.plotly_chart(fig_alt, use_container_width=True)

        # ── 서브 차트 2: 케이던스 + 경사도 ──────────────────────────
        cad_df = stream_df[stream_df["cadence"].notna()]
        grade_df = stream_df[stream_df["grade_pct"].notna()]
        if not cad_df.empty or not grade_df.empty:
            st.markdown("### 케이던스 · 경사도")
            fig_cg = make_subplots(specs=[[{"secondary_y": True}]])

            if not cad_df.empty:
                fig_cg.add_trace(
                    go.Scatter(
                        x=cad_df["dist_km"],
                        y=cad_df["cadence"],
                        name="케이던스",
                        line=dict(color="#34d399", width=1.5),
                        mode="lines",
                        hovertemplate="거리: %{x:.2f} km<br>케이던스: %{y:.0f} spm<extra></extra>",
                    ),
                    secondary_y=False,
                )

            if not grade_df.empty:
                fig_cg.add_trace(
                    go.Scatter(
                        x=grade_df["dist_km"],
                        y=grade_df["grade_pct"],
                        name="경사도",
                        line=dict(color="#f87171", width=1, dash="dot"),
                        mode="lines",
                        hovertemplate="거리: %{x:.2f} km<br>경사도: %{y:.1f}%<extra></extra>",
                    ),
                    secondary_y=True,
                )

            fig_cg.update_yaxes(
                title_text="케이던스 (spm)",
                gridcolor="rgba(255,255,255,0.05)",
                secondary_y=False,
            )
            fig_cg.update_yaxes(
                title_text="경사도 (%)",
                gridcolor="rgba(255,255,255,0.05)",
                secondary_y=True,
            )
            fig_cg.update_layout(
                **_LAYOUT,
                height=240,
                xaxis=dict(title="거리 (km)", gridcolor="rgba(255,255,255,0.05)"),
                hovermode="x unified",
                legend=dict(orientation="h", y=1.08),
            )
            st.plotly_chart(fig_cg, use_container_width=True)

        # ── 구간 통계 테이블: km별 ───────────────────────────────────
        km_df = stream_df[stream_df["dist_km"].notna()].copy()
        if not km_df.empty:
            km_df["km_bucket"] = km_df["dist_km"].apply(lambda d: int(d) + 1)
            km_stats = (
                km_df.groupby("km_bucket")
                .agg(
                    avg_pace=("pace", "mean"),
                    avg_hr=("heartrate", "mean"),
                    avg_alt=("altitude_m", "mean"),
                    avg_cadence=("cadence", "mean"),
                    avg_grade=("grade_pct", "mean"),
                )
                .reset_index()
            )
            km_stats = km_stats[km_stats["km_bucket"] <= int(stream_df["dist_km"].max()) + 1]

            km_stats["구간"] = km_stats["km_bucket"].apply(lambda k: f"{k} km")
            km_stats["페이스"] = km_stats["avg_pace"].apply(_fmt_pace)
            km_stats["심박 (bpm)"] = km_stats["avg_hr"].apply(
                lambda v: f"{v:.0f}" if pd.notna(v) else "—"
            )
            km_stats["평균 고도 (m)"] = km_stats["avg_alt"].apply(
                lambda v: f"{v:.0f}" if pd.notna(v) else "—"
            )
            km_stats["케이던스 (spm)"] = km_stats["avg_cadence"].apply(
                lambda v: f"{v:.0f}" if pd.notna(v) else "—"
            )
            km_stats["경사도 (%)"] = km_stats["avg_grade"].apply(
                lambda v: f"{v:.1f}" if pd.notna(v) else "—"
            )

            st.markdown("### 구간별 통계")
            st.dataframe(
                km_stats[["구간", "페이스", "심박 (bpm)", "평균 고도 (m)", "케이던스 (spm)", "경사도 (%)"]],
                use_container_width=True,
                hide_index=True,
            )

st.markdown("---")


# ══════════════════════════════════════════════════════════════════
# 섹션 2 — 트렌드 분석
# ══════════════════════════════════════════════════════════════════

st.markdown("## 📊 트렌드 분석")
st.caption("VO2max 추정 · 페이스 분석 · 에어로빅 효율성 · 퍼스널 베스트")

days = st.selectbox("분석 기간", [30, 60, 90, 180, 365], index=2)


@st.cache_data(ttl=300)
def load_activities(days: int) -> pd.DataFrame:
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(Activity)
        .filter(Activity.start_date_local >= cutoff)
        .order_by(Activity.start_date_local)
        .all()
    )
    db.close()

    records = []
    for r in rows:
        dist_km = (r.distance_m or 0) / 1000
        dur_min = (r.moving_time_s or 0) / 60
        pace = pace_to_min_per_km(r.average_speed_ms or 0)
        vo2 = (
            estimate_vo2max_from_hr(pace, r.average_heartrate)
            if r.average_heartrate and pace > 0
            else 0.0
        )
        ae = (
            aerobic_efficiency(pace, r.average_heartrate)
            if r.average_heartrate and pace > 0
            else 0.0
        )
        zone = hr_zone(r.average_heartrate) if r.average_heartrate else 0

        records.append({
            "date": r.start_date_local,
            "name": r.name,
            "distance_km": round(dist_km, 2),
            "duration_min": round(dur_min, 1),
            "avg_pace_min_per_km": pace,
            "avg_hr": r.average_heartrate,
            "elevation_m": r.total_elevation_gain_m or 0,
            "cadence": r.average_cadence,
            "vo2max_est": vo2,
            "aerobic_ef": ae,
            "hr_zone": zone,
        })
    return pd.DataFrame(records)


@st.cache_data(ttl=300)
def load_weekly(days: int) -> pd.DataFrame:
    db = SessionLocal()
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(WeeklyMetrics)
        .filter(WeeklyMetrics.week_start >= cutoff)
        .order_by(WeeklyMetrics.week_start)
        .all()
    )
    db.close()
    return pd.DataFrame([
        {
            "week_start": r.week_start,
            "distance_km": r.total_distance_km,
            "duration_min": r.total_duration_min,
            "num_runs": r.num_runs,
            "avg_pace": r.avg_pace_min_per_km,
            "long_run_km": r.long_run_distance_km,
        }
        for r in rows
    ])


df = load_activities(days)
weekly = load_weekly(days)

if df.empty:
    st.warning("데이터가 없습니다. `python -m scripts.initial_sync` 를 먼저 실행하세요.")
    st.stop()


# ── KPI 카드 ─────────────────────────────────────────────────────

vo2_df = df[df["vo2max_est"] > 0]
ae_df = df[df["aerobic_ef"] > 0]

latest_vo2 = vo2_df["vo2max_est"].iloc[-1] if not vo2_df.empty else None
prev_vo2 = vo2_df["vo2max_est"].iloc[-8] if len(vo2_df) >= 8 else None

best_pace_row = df[df["avg_pace_min_per_km"] > 0]["avg_pace_min_per_km"].min() if not df.empty else None
latest_ae = ae_df["aerobic_ef"].iloc[-1] if not ae_df.empty else None
prev_ae = ae_df["aerobic_ef"].iloc[-8] if len(ae_df) >= 8 else None

col1, col2, col3, col4 = st.columns(4)

with col1:
    if latest_vo2:
        delta = f"{latest_vo2 - prev_vo2:+.1f}" if prev_vo2 else None
        st.metric("VO2max 추정", f"{latest_vo2:.1f} mL/kg/min", delta=delta)
    else:
        st.metric("VO2max 추정", "심박 데이터 부족")

with col2:
    st.metric(
        "기간 내 최고 페이스",
        _fmt_pace(best_pace_row) if best_pace_row else "—",
    )

with col3:
    if latest_ae:
        delta = f"{(latest_ae - prev_ae):+.3f}" if prev_ae else None
        st.metric("에어로빅 효율 (EF)", f"{latest_ae:.3f}", delta=delta,
                  help="m/min per bpm — 높을수록 같은 심박에서 더 빠름")
    else:
        st.metric("에어로빅 효율 (EF)", "심박 데이터 부족")

with col4:
    st.metric("총 달리기 횟수", f"{len(df)}회")

st.markdown("---")


# ── VO2max 추이 차트 ─────────────────────────────────────────────

if not vo2_df.empty:
    st.markdown("### VO2max 추정 추이")
    st.caption("심박수 + 페이스 기반 추정치 (ACSM 공식). 비교 트렌드 확인용.")

    vo2_smooth = vo2_df["vo2max_est"].rolling(7, min_periods=1).mean()

    fig_vo2 = go.Figure()
    fig_vo2.add_trace(go.Scatter(
        x=vo2_df["date"], y=vo2_df["vo2max_est"],
        name="VO2max 추정",
        mode="markers",
        marker=dict(size=5, color="rgba(99,179,237,0.5)"),
    ))
    fig_vo2.add_trace(go.Scatter(
        x=vo2_df["date"], y=vo2_smooth,
        name="7회 이동 평균",
        line=dict(color="#63b3ed", width=2.5),
    ))
    fig_vo2.update_layout(
        **_LAYOUT,
        height=320,
        yaxis=dict(title="VO2max (mL/kg/min)", gridcolor="rgba(255,255,255,0.05)"),
        hovermode="x unified",
        legend=dict(orientation="h", y=1.08),
    )
    st.plotly_chart(fig_vo2, use_container_width=True)


# ── 페이스 트렌드 ────────────────────────────────────────────────

st.markdown("### 페이스 트렌드")

pace_df = df[df["avg_pace_min_per_km"] > 0].copy()

if not pace_df.empty:
    pace_min = pace_df["avg_pace_min_per_km"].min()
    pace_max = pace_df["avg_pace_min_per_km"].max()

    fig_pace = go.Figure()
    fig_pace.add_trace(go.Scatter(
        x=pace_df["date"],
        y=pace_df["avg_pace_min_per_km"],
        mode="markers",
        name="개별 활동",
        marker=dict(
            size=pace_df["distance_km"].clip(upper=42).apply(lambda d: max(6, min(18, d / 2))),
            color=pace_df["avg_pace_min_per_km"],
            colorscale="RdYlBu_r",
            cmin=pace_min, cmax=pace_max,
            showscale=True,
            colorbar=dict(title="페이스<br>(min/km)", thickness=12),
        ),
        customdata=pace_df[["name", "distance_km", "avg_hr"]],
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>"
            "페이스: %{y:.2f} min/km<br>"
            "거리: %{customdata[1]:.1f} km<br>"
            "심박: %{customdata[2]:.0f} bpm<extra></extra>"
        ),
    ))

    if len(pace_df) >= 5:
        trend = pace_df["avg_pace_min_per_km"].rolling(min(14, len(pace_df)), min_periods=3).mean()
        fig_pace.add_trace(go.Scatter(
            x=pace_df["date"], y=trend,
            name="추세선 (14회 이동평균)",
            line=dict(color="#a78bfa", width=2, dash="dot"),
            mode="lines",
        ))

    fig_pace.update_layout(
        **_LAYOUT,
        height=360,
        yaxis=dict(
            title="페이스 (min/km)", autorange="reversed",
            gridcolor="rgba(255,255,255,0.05)",
        ),
        hovermode="closest",
        legend=dict(orientation="h", y=1.08),
    )
    st.plotly_chart(fig_pace, use_container_width=True)

st.markdown("---")


# ── 에어로빅 효율 + 심박 구간 ────────────────────────────────────

col_ae, col_zone = st.columns([1.6, 1])

with col_ae:
    st.markdown("### 에어로빅 효율성 (EF) 추이")
    st.caption("EF = 속도(m/min) ÷ 평균 심박. 꾸준히 상승하면 에어로빅 능력 향상.")

    if not ae_df.empty:
        ae_smooth = ae_df["aerobic_ef"].rolling(7, min_periods=1).mean()

        fig_ae = go.Figure()
        fig_ae.add_trace(go.Scatter(
            x=ae_df["date"], y=ae_df["aerobic_ef"],
            mode="markers", name="EF",
            marker=dict(size=5, color="rgba(167,243,208,0.5)"),
        ))
        fig_ae.add_trace(go.Scatter(
            x=ae_df["date"], y=ae_smooth,
            name="이동 평균", line=dict(color="#6ee7b7", width=2.5),
        ))
        fig_ae.update_layout(
            **_LAYOUT,
            height=280,
            yaxis=dict(title="EF (m/min/bpm)", gridcolor="rgba(255,255,255,0.05)"),
            legend=dict(orientation="h", y=1.08),
        )
        st.plotly_chart(fig_ae, use_container_width=True)
    else:
        st.info("심박 데이터가 있는 활동이 없습니다.")

with col_zone:
    st.markdown("### 심박 구간 분포")
    st.caption("전체 활동 기준")

    zone_df = df[df["hr_zone"] > 0]
    if not zone_df.empty:
        zone_counts = zone_df["hr_zone"].value_counts().sort_index()
        zone_labels = [f"Zone {z}" for z in zone_counts.index]
        zone_colors = ["#22d3ee", "#22c55e", "#f59e0b", "#f97316", "#ef4444"]
        colors_used = [zone_colors[z - 1] for z in zone_counts.index]

        fig_zone = go.Figure(go.Pie(
            labels=zone_labels,
            values=zone_counts.values,
            hole=0.45,
            marker=dict(colors=colors_used),
            textinfo="label+percent",
            textfont=dict(size=11),
        ))
        fig_zone.update_layout(
            **_LAYOUT,
            height=280,
            showlegend=False,
        )
        st.plotly_chart(fig_zone, use_container_width=True)
    else:
        st.info("심박 데이터가 있는 활동이 없습니다.")

st.markdown("---")


# ── 퍼스널 베스트 ────────────────────────────────────────────────

st.markdown("### 퍼스널 베스트")

best = calc_best_efforts(df)

if best:
    pb_cols = st.columns(len(best))
    for col, (label, info) in zip(pb_cols, best.items()):
        pace_str = _fmt_pace(info["pace"])
        date_str = info["date"].strftime("%Y-%m-%d") if hasattr(info["date"], "strftime") else str(info["date"])
        col.metric(
            label=f"{label} 최고 페이스",
            value=pace_str,
            help=f"{info['distance_km']:.1f} km · {date_str}",
        )
else:
    st.info("기간 내 5K / 10K / 하프 / 풀 기록이 없습니다.")

st.markdown("---")


# ── 주간 거리 바차트 ─────────────────────────────────────────────

st.markdown("### 주간 훈련 볼륨")

if not weekly.empty:
    fig_weekly = go.Figure()
    fig_weekly.add_trace(go.Bar(
        x=weekly["week_start"], y=weekly["distance_km"],
        name="주간 거리 (km)",
        marker_color="#818cf8",
        hovertemplate="주간 거리: %{y:.1f} km<extra></extra>",
    ))

    if not weekly["long_run_km"].isna().all():
        fig_weekly.add_trace(go.Scatter(
            x=weekly["week_start"], y=weekly["long_run_km"],
            name="롱런 거리",
            mode="markers+lines",
            line=dict(color="#f472b6", width=1.5, dash="dot"),
            marker=dict(size=7, symbol="diamond"),
        ))

    fig_weekly.update_layout(
        **_LAYOUT,
        height=300,
        yaxis=dict(title="거리 (km)", gridcolor="rgba(255,255,255,0.05)"),
        hovermode="x unified",
        legend=dict(orientation="h", y=1.08),
        barmode="overlay",
    )
    st.plotly_chart(fig_weekly, use_container_width=True)

else:
    if not df.empty:
        df_tmp = df.copy()
        df_tmp["week"] = df_tmp["date"].dt.to_period("W").apply(lambda p: p.start_time)
        wk_agg = df_tmp.groupby("week")["distance_km"].sum().reset_index()
        fig_fallback = px.bar(
            wk_agg, x="week", y="distance_km",
            labels={"week": "주차 시작일", "distance_km": "거리 (km)"},
            template="plotly_dark",
            color_discrete_sequence=["#818cf8"],
        )
        fig_fallback.update_layout(
            height=300,
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            margin=dict(t=10, b=10),
        )
        st.plotly_chart(fig_fallback, use_container_width=True)


# ── 최근 활동 상세 테이블 ────────────────────────────────────────

with st.expander("최근 활동 상세 보기"):
    display = df.copy().sort_values("date", ascending=False).head(30)
    display["페이스"] = display["avg_pace_min_per_km"].apply(_fmt_pace)
    display["VO2max 추정"] = display["vo2max_est"].apply(
        lambda v: f"{v:.1f}" if v > 0 else "—"
    )
    display["EF"] = display["aerobic_ef"].apply(
        lambda v: f"{v:.3f}" if v > 0 else "—"
    )
    display["HR Zone"] = display["hr_zone"].apply(
        lambda z: f"Zone {z}" if z > 0 else "—"
    )
    display["날짜"] = display["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        display[["날짜", "name", "distance_km", "페이스", "avg_hr", "HR Zone",
                 "VO2max 추정", "EF", "elevation_m"]].rename(columns={
            "name": "이름", "distance_km": "거리(km)",
            "avg_hr": "평균 심박", "elevation_m": "고도(m)",
        }),
        use_container_width=True,
        hide_index=True,
    )
