# 🏃 Running Analytics Dashboard — Claude Code Master Guide

## 프로젝트 개요
가민(Garmin) → 스트라바(Strava) → 자동 분석 → Streamlit 대시보드
훈련 상황 모니터링 + 부상 위험 조기 감지 시스템

## 기술 스택
- **Backend**: Python 3.11+, FastAPI (Webhook 서버)
- **DB**: SQLite (개발) → PostgreSQL (프로덕션)
- **분석**: pandas, numpy, scipy
- **대시보드**: Streamlit + Plotly
- **인증**: Strava OAuth 2.0

## 디렉토리 구조
```
running-dashboard/
├── CLAUDE.md                  ← 이 파일 (Claude Code 가이드)
├── .env                       ← API 키 (절대 커밋 금지)
├── .env.example               ← 환경변수 예시
├── requirements.txt
├── config.py                  ← 전역 설정
│
├── strava/
│   ├── auth.py               ← OAuth 2.0 인증 플로우
│   ├── client.py             ← API 호출 (활동 조회, 스트림 데이터)
│   ├── webhook.py            ← Webhook 수신 서버 (FastAPI)
│   └── sync.py               ← 기존 데이터 일괄 동기화
│
├── db/
│   ├── models.py             ← SQLAlchemy 모델
│   ├── database.py           ← DB 연결 관리
│   └── migrations/           ← Alembic 마이그레이션
│
├── analytics/
│   ├── metrics.py            ← ATL, CTL, TSB, TRIMP, ACWR 계산
│   ├── injury_risk.py        ← 부상 위험 스코어링 모델
│   ├── performance.py        ← VO2max 추정, 페이스 분석
│   └── zones.py              ← 심박/페이스 구간 계산
│
├── dashboard/
│   ├── app.py                ← Streamlit 메인 앱
│   ├── pages/
│   │   ├── 1_overview.py     ← 훈련 개요
│   │   ├── 2_load.py         ← 훈련 부하 (ATL/CTL/TSB)
│   │   ├── 3_injury_risk.py  ← 부상 위험 대시보드
│   │   └── 4_performance.py  ← 퍼포먼스 트렌드
│   └── components/
│       ├── charts.py         ← Plotly 차트 컴포넌트
│       └── metrics_cards.py  ← KPI 카드 컴포넌트
│
└── scripts/
    ├── initial_sync.py       ← 기존 데이터 전체 동기화 (최초 1회)
    └── backfill_metrics.py   ← 분석 지표 재계산
```

## 핵심 분석 지표 정의

### TRIMP (Training Impulse)
```
TRIMP = duration_min × avg_hr × 0.64 × e^(1.92 × hrr)
hrr = (avg_hr - rest_hr) / (max_hr - rest_hr)
```

### ATL / CTL / TSB (PMC — Performance Management Chart)
```
ATL(t) = ATL(t-1) + (TRIMP(t) - ATL(t-1)) / 7    # 급성 부하 (피로)
CTL(t) = CTL(t-1) + (TRIMP(t) - CTL(t-1)) / 42   # 만성 부하 (피트니스)
TSB(t) = CTL(t-1) - ATL(t-1)                       # 컨디션 (Form)
```

### ACWR (Acute:Chronic Workload Ratio)
```
ACWR = 최근 7일 주간 부하 / 최근 28일 평균 주간 부하
위험 구간: ACWR > 1.3 (부상 위험 ↑), ACWR < 0.8 (과소훈련)
```

### 부상 위험 스코어 (0~100)
```
요소: ACWR 이상, TSB 급락, 주간 볼륨 급증(>30%), HRV 하락 추세
```

## Claude Code 작업 지시 원칙
1. 각 파일 수정 시 기존 함수 시그니처를 유지할 것
2. DB 스키마 변경 시 반드시 Alembic 마이그레이션 생성
3. Strava API rate limit: 100 req/15min, 1000 req/day 준수
4. 모든 날짜는 UTC 저장, 표시는 로컬 시간
5. 심박수 없는 활동은 페이스 기반 TRIMP 근사값 사용
