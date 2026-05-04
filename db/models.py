from sqlalchemy import Column, Integer, Float, String, DateTime, Boolean, Text, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class Activity(Base):
    """스트라바 활동 원본 데이터"""
    __tablename__ = "activities"

    id = Column(Integer, primary_key=True)          # Strava activity ID
    name = Column(String(255))
    sport_type = Column(String(50))                 # Run, TrailRun, VirtualRun
    start_date = Column(DateTime)                   # UTC
    start_date_local = Column(DateTime)
    distance_m = Column(Float)                      # 미터
    moving_time_s = Column(Integer)                 # 초
    elapsed_time_s = Column(Integer)
    total_elevation_gain_m = Column(Float)
    average_speed_ms = Column(Float)                # m/s
    max_speed_ms = Column(Float)
    average_heartrate = Column(Float, nullable=True)
    max_heartrate = Column(Float, nullable=True)
    average_cadence = Column(Float, nullable=True)
    suffer_score = Column(Integer, nullable=True)   # Strava 자체 고통 지수
    perceived_exertion = Column(Float, nullable=True)
    has_heartrate = Column(Boolean, default=False)
    raw_json = Column(Text)                         # 원본 JSON 전체 보존
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DailyMetrics(Base):
    """일별 계산된 훈련 지표"""
    __tablename__ = "daily_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(DateTime, unique=True, index=True)
    trimp = Column(Float, default=0.0)              # 당일 TRIMP
    distance_km = Column(Float, default=0.0)        # 당일 거리
    duration_min = Column(Float, default=0.0)       # 당일 시간
    atl = Column(Float, default=0.0)                # Acute Training Load
    ctl = Column(Float, default=0.0)                # Chronic Training Load
    tsb = Column(Float, default=0.0)                # Training Stress Balance
    acwr = Column(Float, nullable=True)             # Acute:Chronic Workload Ratio
    injury_risk_score = Column(Float, default=0.0)  # 0~100
    injury_risk_flags = Column(Text)                # JSON array of triggered flags
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ActivityStream(Base):
    """활동별 초 단위 스트림 데이터"""
    __tablename__ = "activity_streams"

    id = Column(Integer, primary_key=True, autoincrement=True)
    activity_id = Column(Integer, index=True, nullable=False)
    time_index = Column(Integer)            # 활동 시작 후 경과 초
    heartrate = Column(Float, nullable=True)
    pace_min_per_km = Column(Float, nullable=True)
    altitude_m = Column(Float, nullable=True)
    cadence = Column(Float, nullable=True)
    grade_pct = Column(Float, nullable=True)
    distance_m = Column(Float, nullable=True)   # km 구간 계산용


class SessionComment(Base):
    """세션 종료 후 러너가 남기는 코멘트 + 통증 기록"""
    __tablename__ = "session_comments"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    activity_id    = Column(Integer, ForeignKey("activities.id"), nullable=False)
    body           = Column(String, nullable=False)
    pain_map       = Column(JSON, default={})   # {"종아리(좌)": {"type": "둔한 욱신거림", "intensity": 4}}
    fatigue        = Column(Integer)            # 전반 피로 1~10
    legs_heaviness = Column(Integer)            # 다리 무게감 1~10
    sleep_quality  = Column(Integer)            # 수면 질 1~10
    created_at     = Column(DateTime, default=datetime.utcnow)


class AIAnalysis(Base):
    """AI 코치 분석 결과 — 코멘트 조합별 누적 저장"""
    __tablename__ = "ai_analyses"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    activity_id = Column(Integer, ForeignKey("activities.id"), nullable=False)
    comment_ids = Column(JSON, nullable=True)   # 분석에 사용된 SessionComment ID 목록 (정렬)
    result      = Column(String, nullable=False)
    model       = Column(String, default="gemini-2.5-flash")
    created_at  = Column(DateTime, default=datetime.utcnow)


class WeeklyMetrics(Base):
    """주별 집계 지표"""
    __tablename__ = "weekly_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    week_start = Column(DateTime, unique=True, index=True)  # 월요일 기준
    total_distance_km = Column(Float, default=0.0)
    total_duration_min = Column(Float, default=0.0)
    total_trimp = Column(Float, default=0.0)
    num_runs = Column(Integer, default=0)
    avg_pace_min_per_km = Column(Float, nullable=True)
    avg_heartrate = Column(Float, nullable=True)
    long_run_distance_km = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
