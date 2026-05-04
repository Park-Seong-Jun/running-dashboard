# 🏃 Running Analytics Dashboard — Claude Code Master Guide

## 프로젝트 개요

2026년
가민(Garmin) → 스트라바(Strava) → 자동 분석 → Streamlit 대시보드
훈련 상황 모니터링 + 부상 위험 조기 감지 시스템

---

## 기술 스택

- **Backend**: Python 3.11+, FastAPI (Webhook 수신 전용)
- **DB**: SQLite (개발) → PostgreSQL (프로덕션)
- **분석**: pandas, numpy, scipy
- **대시보드**: Streamlit + Plotly
- **인증**: Strava OAuth 2.0
- **AI 코치**: Anthropic Claude API (claude-opus-4-5)

---

## 디렉토리 구조

> ✅ 구현 완료 / ⬜ 신규 추가 필요

```
running-dashboard/
├── CLAUDE.md
├── .env                       ← API 키 (절대 커밋 금지) → ANTHROPIC_API_KEY 추가 필요
├── .env.example
├── requirements.txt
├── config.py                  ← 전역 설정
│
├── strava/
│   ├── auth.py               ✅ OAuth 2.0 인증 플로우
│   ├── client.py             ✅ API 호출 (활동 조회, 스트림 데이터)
│   ├── webhook.py            ✅ Webhook 수신 서버 (FastAPI)
│   └── sync.py               ✅ 기존 데이터 일괄 동기화
│
├── db/
│   ├── models.py             ✅ SQLAlchemy 모델 → ⬜ 신규 테이블 2개 추가
│   ├── database.py           ✅ DB 연결 관리
│   └── migrations/           ✅ Alembic 마이그레이션
│
├── analytics/
│   ├── metrics.py            ✅ ATL, CTL, TSB, TRIMP, ACWR 계산
│   ├── injury_risk.py        ✅ 부상 위험 스코어링 모델
│   ├── performance.py        ✅ VO2max 추정, 페이스 분석
│   └── zones.py              ✅ 심박/페이스 구간 계산
│
├── dashboard/
│   ├── app.py                ✅ Streamlit 메인 앱
│   ├── pages/
│   │   ├── 1_overview.py     ✅ 훈련 개요
│   │   ├── 2_load.py         ✅ 훈련 부하 (ATL/CTL/TSB)
│   │   ├── 3_injury_risk.py  ✅ 부상 위험 대시보드
│   │   ├── 4_performance.py  ✅ 퍼포먼스 트렌드
│   │   └── 5_session_feed.py ⬜ 세션 피드 + 코멘트 + AI 분석 (신규)
│   └── components/
│       ├── charts.py         ✅ Plotly 차트 컴포넌트
│       └── metrics_cards.py  ✅ KPI 카드 컴포넌트
│
├── feedback/                  ⬜ 신규 패키지 전체
│   ├── __init__.py
│   ├── ai_coach.py           ⬜ Claude API 호출 + 프롬프트 구성
│   └── body_map.py           ⬜ 통증 부위 상수 및 스키마 정의
│
└── scripts/
    ├── initial_sync.py       ✅ 기존 데이터 전체 동기화 (최초 1회)
    └── backfill_metrics.py   ✅ 분석 지표 재계산
```

---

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

```python
def calc_injury_score(acwr, tsb, weekly_vol_increase, hrv_trend):
    score = 0
    if acwr > 1.5:                  score += 35
    elif acwr > 1.3:                score += 20
    if tsb < -20:                   score += 25
    elif tsb < -10:                 score += 10
    if weekly_vol_increase > 0.3:   score += 25  # 주간 볼륨 30% 이상 급증
    elif weekly_vol_increase > 0.1: score += 10
    if hrv_trend < -10:             score += 15  # HRV 하락 추세
    return min(score, 100)
```

---

## Claude Code 작업 지시 원칙

1. 각 파일 수정 시 기존 함수 시그니처를 유지할 것
2. DB 스키마 변경 시 반드시 Alembic 마이그레이션 생성
3. Strava API rate limit: 100 req/15min, 1000 req/day 준수
   → 모든 API 호출 후 `time.sleep(0.5)` 기본 적용
   → 429 응답 시 `time.sleep(60)` 후 재시도
4. 모든 날짜는 UTC 저장, 표시는 로컬 시간 (TIMEZONE=Asia/Seoul)
5. Strava API 호출은 반드시 `strava/client.py` 를 통해서만 할 것
6. ✅ 표시된 파일은 기존 구현이 완료된 상태임. 기능 추가가 아닌 이상 건드리지 말 것
7. AI 분석 호출 전 `ai_analyses` 테이블에 동일 `activity_id` 존재 여부 확인 (캐시 우선 반환)

---

## 신규 추가: 세션 피드백 & AI 코치

### 목적

세션 종료 후 코멘트와 통증 부위를 기록하면,
기존 분석 엔진(ATL/CTL/TSB/ACWR/부상스코어)을 컨텍스트로 포함해
Claude가 세션별 맞춤 조언을 제공한다.

---

### Step 1 — DB 모델 추가

`db/models.py` 에 아래 두 클래스를 추가한다. 기존 모델은 건드리지 말 것.

```python
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON

class SessionComment(Base):
    __tablename__ = "session_comments"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    activity_id    = Column(Integer, ForeignKey("activities.id"), nullable=False)
    body           = Column(String, nullable=False)
    # {"종아리(좌)": {"type": "둔한 욱신거림", "intensity": 4}}
    pain_map       = Column(JSON, default={})
    fatigue        = Column(Integer)       # 전반 피로 1~10
    legs_heaviness = Column(Integer)       # 다리 무게감 1~10
    sleep_quality  = Column(Integer)       # 수면 질 1~10
    created_at     = Column(DateTime, default=datetime.utcnow)


class AIAnalysis(Base):
    __tablename__ = "ai_analyses"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    activity_id = Column(Integer, ForeignKey("activities.id"), nullable=False)
    result      = Column(String, nullable=False)
    model       = Column(String, default="claude-opus-4-5")
    created_at  = Column(DateTime, default=datetime.utcnow)
```

마이그레이션:

```bash
alembic revision --autogenerate -m "add_feedback_tables"
alembic upgrade head
```

---

### Step 2 — feedback/body_map.py 신규 작성

```python
FRONT_ZONES = [
    "머리", "목", "어깨(좌)", "어깨(우)", "가슴", "복부",
    "고관절", "허벅지(좌)", "허벅지(우)",
    "무릎(좌)", "무릎(우)", "정강이(좌)", "정강이(우)",
    "발목(좌)", "발목(우)", "발(좌)", "발(우)",
]
BACK_ZONES = [
    "등 상부", "허리", "둔근(좌)", "둔근(우)",
    "IT밴드(좌)", "IT밴드(우)", "햄스트링(좌)", "햄스트링(우)",
    "종아리(좌)", "종아리(우)", "아킬레스(좌)", "아킬레스(우)",
    "발뒤꿈치(좌)", "발뒤꿈치(우)",
]
PAIN_TYPES = [
    "날카로운 통증", "둔한 욱신거림", "뻣뻣함/경직",
    "타는 느낌", "찌릿함(신경)", "붓기/압통",
]
```

---

### Step 3 — feedback/ai_coach.py 신규 작성

```python
import anthropic
from db.models import Activity, SessionComment, AIAnalysis

SYSTEM = "너는 전문 러닝 코치이자 스포츠 의학 전문가다. 마크다운 없이 평문으로 답한다."

def build_prompt(activity: Activity, comments: list[SessionComment]) -> str:
    pain_lines = []
    for c in comments:
        for zone, pd in (c.pain_map or {}).items():
            pain_lines.append(f"{zone}: {pd['type']} {pd['intensity']}/10")

    return f"""다음 러닝 세션을 분석해줘. 4~5문장으로 제한.

세션 정보:
  유형: {activity.type} | 거리: {activity.distance:.1f}km
  페이스: {activity.avg_pace}/km | 심박: {activity.avg_hr}bpm | 날짜: {activity.date}

훈련 부하 지표 (기존 분석 결과):
  ATL: {activity.atl:.1f} | CTL: {activity.ctl:.1f} | TSB: {activity.tsb:.1f}
  ACWR: {activity.acwr:.2f} | 부상위험점수: {activity.injury_score:.0f}/100

러너 피드백:
  코멘트: {" / ".join(c.body for c in comments) or "없음"}
  통증 부위: {", ".join(pain_lines) or "없음"}

분석 순서: ① 세션 품질 평가 ② 통증·부하 기반 부상 위험 ③ 다음 훈련 권고"""


def analyze(activity: Activity, comments: list[SessionComment], db) -> str:
    # 캐시 확인 — 동일 activity_id 결과 있으면 재호출 없이 반환
    existing = db.query(AIAnalysis).filter_by(activity_id=activity.id).first()
    if existing:
        return existing.result

    client = anthropic.Anthropic()
    msg = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=600,
        system=SYSTEM,
        messages=[{"role": "user", "content": build_prompt(activity, comments)}],
    )
    result = msg.content[0].text

    analysis = AIAnalysis(activity_id=activity.id, result=result)
    db.add(analysis)
    db.commit()
    return result
```

---

### Step 4 — dashboard/pages/5_session_feed.py 신규 작성

#### 화면 레이아웃

```
[세션 카드 리스트 — 최신순]
  └── st.expander("2026-04-30  Long run  21.1km  5:22/km  부상위험: 42")
        ├── 상단: 세션 스탯 카드 (거리 / 페이스 / 심박 / ATL / TSB / 부상스코어)
        ├── 기존 코멘트 + 통증 뱃지 목록 (저장된 것)
        ├── 기존 AI 분석 결과 (있으면 바로 표시)
        │
        ├── ── 코멘트 추가 ──
        │     ├── st.text_area("이 세션에 대한 느낌, 특이사항...")
        │     ├── 통증 부위: st.components.v1.html() 로 SVG body map 렌더링
        │     │     ├── 앞면 / 뒷면 전환 버튼
        │     │     └── 부위 클릭 → 팝업 (PAIN_TYPES select + 강도 slider 1~10)
        │     ├── col1: 피로도 slider / col2: 다리무게감 slider / col3: 수면질 slider
        │     └── [저장] 버튼 → SessionComment INSERT
        │
        └── [AI 분석 요청] 버튼 → ai_coach.analyze() 호출 → 결과 st.info() 표시
```

#### SVG body map → Streamlit 연동 방식

- `st.components.v1.html(body_map_html, height=320)` 으로 삽입
- JS 클릭 이벤트: `window.parent.postMessage({zone, type, intensity}, "*")`
- Streamlit 수신: `streamlit-javascript` 패키지 또는 `st.session_state` polling
- 선택 데이터 누적: `st.session_state[f"pain_map_{activity.id}"]` 딕셔너리

#### 저장 로직

```python
# 코멘트 + 통증 저장
comment = SessionComment(
    activity_id=activity.id,
    body=body_text,
    pain_map=st.session_state.get(f"pain_map_{activity.id}", {}),
    fatigue=fatigue_val,
    legs_heaviness=legs_val,
    sleep_quality=sleep_val,
)
db.add(comment)
db.commit()
st.session_state[f"pain_map_{activity.id}"] = {}  # 저장 후 초기화

# AI 분석
with st.spinner("AI 코치 분석 중..."):
    comments = db.query(SessionComment).filter_by(activity_id=activity.id).all()
    result = ai_coach.analyze(activity, comments, db)
    st.info(result)
```

---

## 환경변수 추가 (.env 에 반영)

```
ANTHROPIC_API_KEY=sk-ant-...
REST_HR=50
MAX_HR=190
TIMEZONE=Asia/Seoul
```

---

## requirements.txt 추가

```
anthropic>=0.25
```

---

## 신규 기능 작업 순서

기존 구현(✅ 항목)은 건드리지 말 것. 아래 순서대로만 진행한다.

```
1. db/models.py       — SessionComment, AIAnalysis 클래스 추가
2. alembic            — revision 생성 및 upgrade head
3. feedback/__init__.py — 빈 파일 생성
4. feedback/body_map.py — FRONT_ZONES, BACK_ZONES, PAIN_TYPES 작성
5. feedback/ai_coach.py — build_prompt(), analyze() 작성
6. dashboard/pages/5_session_feed.py — 세션 피드 페이지 작성
7. .env               — ANTHROPIC_API_KEY, REST_HR, MAX_HR, TIMEZONE 추가
8. requirements.txt   — anthropic>=0.25 추가
9. streamlit run dashboard/app.py — 동작 확인
```
