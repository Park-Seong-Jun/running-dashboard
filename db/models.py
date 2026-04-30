from sqlalchemy import Column, Integer, Float, String, DateTime, Boolean, Text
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
