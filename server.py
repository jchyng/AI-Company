"""
AI Company - 통합 FastAPI 서버

모든 직원(Developer, PM, Marketer 등)을 하나의 API로 관리.
새 직원 유형은 workers/ 에 추가하고 core/manager.py에 등록하면 됨.
"""

import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from core.manager import WorkerManager
from core.message_bus import bus

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _validate_env():
    missing = []
    if not os.environ.get("OPENAI_API_KEY"):
        missing.append("OPENAI_API_KEY")
    if missing:
        print(f"❌ 필수 환경변수 미설정: {', '.join(missing)}", file=sys.stderr)
        print("   .env 파일을 확인하세요.", file=sys.stderr)
        sys.exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _validate_env()
    from db.database import init_db
    init_db()
    bus.set_event_loop(asyncio.get_event_loop())
    manager.restore_from_db()
    logger.info("DB 초기화 완료 / Worker %d명 복구", len(manager.workers))
    yield


# =============================================================
# 요청/응답 모델
# =============================================================

class HireRequest(BaseModel):
    role: str = "developer"
    name: str
    project: str = ""
    workspace: str = ""

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name은 필수입니다")
        if len(v) > 50:
            raise ValueError("name은 50자 이하여야 합니다")
        return v

    @field_validator("role")
    @classmethod
    def role_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("role은 필수입니다")
        return v.strip()


class ChatRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def message_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message는 필수입니다")
        if len(v) > 5000:
            raise ValueError("message는 5000자 이하여야 합니다")
        return v


class CeoStatusRequest(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in ("online", "offline"):
            raise ValueError("status는 'online' 또는 'offline'이어야 합니다")
        return v


# =============================================================
# FastAPI 앱
# =============================================================

app = FastAPI(
    title="AI Company API",
    description="AI 직원 관리 시스템 - Developer, PM, Marketer",
    version="1.0.0",
    lifespan=lifespan,
)

_CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_PUBLIC_PATHS = {"/", "/docs", "/openapi.json", "/redoc", "/roles", "/ws"}

@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    expected_key = os.environ.get("API_KEY")
    if expected_key and request.url.path not in _PUBLIC_PATHS:
        api_key = request.headers.get("X-API-Key")
        if api_key != expected_key:
            return JSONResponse(status_code=401, content={"detail": "유효하지 않은 API 키"})
    return await call_next(request)


manager = WorkerManager()


# =============================================================
# 시스템
# =============================================================

@app.get("/", summary="API 정보")
def root():
    return {
        "name": "AI Company",
        "version": "1.0.0",
        "available_roles": manager.available_roles(),
        "docs": "/docs",
    }


@app.get("/roles", summary="사용 가능한 직원 역할 목록")
def list_roles():
    return {"roles": manager.available_roles()}


# =============================================================
# 실시간 — WebSocket + 메시지
# =============================================================

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    q = bus.connect_ws()
    logger.info("WebSocket 연결: %s", ws.client)
    try:
        while True:
            msg = await q.get()
            await ws.send_text(msg)
    except WebSocketDisconnect:
        pass
    finally:
        bus.disconnect_ws(q)
        logger.info("WebSocket 해제: %s", ws.client)


@app.get("/messages", summary="채널 메시지 이력")
def get_messages(channel: str = "general", after: int = 0, limit: int = 50):
    from db.models import load_messages
    return {"messages": load_messages(channel, after, limit)}


@app.post("/messages", summary="메시지 발행 (WebSocket 폴백)")
def post_message(from_id: str, body: str, msg_type: str = "chat",
                 to_id: str = None, channel: str = "general"):
    msg_id = bus.publish(from_id, msg_type, body, to_id=to_id, channel_id=channel)
    return {"message_id": msg_id}


# =============================================================
# CEO 상태 + 보류 큐
# =============================================================

@app.get("/ceo/status", summary="CEO 상태 조회")
def get_ceo_status():
    from db.models import get_ceo_status as _get
    return {"status": _get()}


@app.patch("/ceo/status", summary="CEO 상태 변경")
def update_ceo_status(req: CeoStatusRequest):
    from db.models import set_ceo_status, load_pending, resolve_pending, get_ceo_status as _get
    set_ceo_status(req.status)

    flushed = 0
    if req.status == "online":
        pending = load_pending()
        for item in pending:
            bus.publish("system", "system",
                        f"[보류 메시지 복구] {item['from_id']}: {item['body']}",
                        channel_id="general")
            resolve_pending(item["id"])
            flushed += 1

    return {"status": req.status, "flushed_pending": flushed}


@app.get("/ceo/pending", summary="보류 중인 에스컬레이션 목록")
def get_pending():
    from db.models import load_pending
    return {"pending": load_pending()}


# =============================================================
# 직원 관리
# =============================================================

@app.post("/workers", summary="직원 채용")
def hire_worker(req: HireRequest):
    try:
        worker = manager.hire(req.role, req.name, req.project, req.workspace)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    bus.publish("system", "system",
                f"{worker.name}({worker.role})이 채용되었습니다.", channel_id="general")
    return {"message": f"{worker.name} 채용 완료 ({worker.role})", "worker": worker.get_status()}


@app.get("/workers", summary="전체 직원 목록")
def list_workers(role: str = None):
    if role:
        return manager.list_by_role(role)
    return manager.list_all()


@app.get("/workers/{worker_id}", summary="직원 상태 조회")
def get_worker(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")
    return worker.get_status()


@app.delete("/workers/{worker_id}", summary="직원 해고")
def fire_worker(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")
    name, role = worker.name, worker.role
    manager.fire(worker_id)
    bus.publish("system", "system", f"{name}({role})이 해고되었습니다.", channel_id="general")
    return {"message": f"{name} ({worker_id}) 해고됨"}


@app.post("/workers/{worker_id}/stop", summary="작업 중단")
def stop_worker(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")
    if worker.status != "working":
        raise HTTPException(status_code=400, detail="작업 중인 상태가 아닙니다")
    worker.stop()
    bus.publish("system", "system",
                f"{worker.name}의 작업이 CEO에 의해 중단되었습니다.", channel_id="general")
    return {"message": f"{worker.name} 작업 중단됨", "status": worker.status}


@app.get("/dashboard", summary="전체 현황 대시보드")
def dashboard():
    return manager.dashboard()


# =============================================================
# 대화
# =============================================================

@app.post("/workers/{worker_id}/chat", summary="직원에게 작업 지시")
def chat_with_worker(worker_id: str, req: ChatRequest):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")

    bus.publish("ceo", "chat", req.message, to_id=worker_id, channel_id="general")
    result = worker.execute(req.message)

    return {
        "worker_id": worker_id,
        "worker_name": worker.name,
        "role": worker.role,
        "status": worker.status,
        "result": {
            "finish_reason": result.get("finish_reason", ""),
            "completed": result.get("completed", []),
            "errors": result.get("errors", []),
            "iteration": result.get("iteration", 0),
        },
    }


@app.get("/workers/{worker_id}/chat", summary="대화 이력 조회")
def get_chat_log(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")
    return {
        "worker_id": worker_id,
        "current_conversation": worker.current_conv.to_dict() if worker.current_conv else None,
        "all_conversations": worker.get_all_conversations(),
    }


@app.post("/workers/{worker_id}/chat/new", summary="새 대화 시작")
def new_conversation(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")
    conv = worker.new_conversation()
    return {"message": f"새 대화 시작 ({conv.id})", "conversation_id": conv.id}


@app.get("/workers/{worker_id}/history", summary="Step 이력 조회")
def get_history(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")
    history = worker.get_history() if hasattr(worker, "get_history") else []
    return {"worker_id": worker_id, "history": history}


# =============================================================
# Telegram
# =============================================================

class TelegramSetupRequest(BaseModel):
    bot_token: str
    chat_id: str


@app.post("/telegram/setup", summary="Telegram 봇 설정")
def telegram_setup(req: TelegramSetupRequest):
    from integrations.telegram import configure
    configure(req.bot_token, req.chat_id)
    return {"message": "Telegram 설정 완료"}


@app.post("/telegram/webhook", summary="Telegram 웹훅 수신")
async def telegram_webhook(request: Request):
    body = await request.json()
    from integrations.telegram import parse_webhook
    msg = parse_webhook(body)
    if not msg:
        return {"ok": True}

    # CEO 응답을 메시지 버스로 발행
    bus.publish("ceo", "chat", msg["text"], channel_id="general")

    # 보류 큐 해소
    from db.models import load_pending, resolve_pending
    for item in load_pending():
        resolve_pending(item["id"])

    return {"ok": True}


# =============================================================
# 실행
# =============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
