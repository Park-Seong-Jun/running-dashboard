from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import JSONResponse
import json
from config import STRAVA_WEBHOOK_VERIFY_TOKEN
from strava.client import get_activity_detail
from db.database import SessionLocal, init_db
from scripts.process_activity import process_and_save_activity

app = FastAPI(title="Running Dashboard Webhook Server")


@app.on_event("startup")
def startup():
    init_db()
    print("✅ DB 초기화 완료")


# ── Webhook 검증 (GET) ──────────────────────────────────────────
@app.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
):
    """Strava가 Webhook 등록 시 호출하는 검증 엔드포인트"""
    if hub_mode == "subscribe" and hub_verify_token == STRAVA_WEBHOOK_VERIFY_TOKEN:
        return {"hub.challenge": hub_challenge}
    raise HTTPException(status_code=403, detail="Verification failed")


# ── Webhook 이벤트 수신 (POST) ──────────────────────────────────
@app.post("/webhook")
async def receive_webhook(request: Request):
    """훈련 완료 시 Strava가 자동으로 POST 전송"""
    payload = await request.json()
    print(f"📬 Webhook 수신: {json.dumps(payload, indent=2)}")

    object_type = payload.get("object_type")
    aspect_type = payload.get("aspect_type")
    activity_id = payload.get("object_id")

    # 새 활동 생성 이벤트만 처리
    if object_type == "activity" and aspect_type == "create":
        print(f"🏃 새 활동 감지: ID={activity_id}")
        try:
            activity_data = get_activity_detail(activity_id)
            db = SessionLocal()
            process_and_save_activity(db, activity_data, with_streams=True)
            db.close()
            print(f"✅ 활동 {activity_id} 처리 완료")
        except Exception as e:
            print(f"❌ 활동 처리 실패: {e}")

    return JSONResponse({"status": "ok"})


@app.get("/health")
def health():
    return {"status": "healthy"}
