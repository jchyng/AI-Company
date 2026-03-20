"""
AI Company - 통합 FastAPI 서버

모든 직원(Developer, PM, Marketer 등)을 하나의 API로 관리.
새 직원 유형은 workers/ 에 추가하고 core/manager.py에 등록하면 됨.
"""

import logging
import os
import sys
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from core.manager import WorkerManager

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _validate_env():
    """필수 환경변수 시작 시 검증"""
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

# =============================================================
# FastAPI 앱
# =============================================================

app = FastAPI(
    title="AI Company API",
    description="AI 직원 관리 시스템 - Developer, PM, Marketer",
    version="1.0.0",
    lifespan=lifespan,
)

# API_KEY가 .env에 설정된 경우에만 인증 적용 (미설정 시 개발 모드로 동작)
_PUBLIC_PATHS = {"/", "/docs", "/openapi.json", "/redoc", "/roles"}

@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    expected_key = os.environ.get("API_KEY")
    if expected_key and request.url.path not in _PUBLIC_PATHS:
        api_key = request.headers.get("X-API-Key")
        if api_key != expected_key:
            return JSONResponse(status_code=401, content={"detail": "유효하지 않은 API 키"})
    return await call_next(request)


manager = WorkerManager()


# --- 시스템 ---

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


# --- 직원 관리 ---

@app.post("/workers", summary="직원 채용")
def hire_worker(req: HireRequest):
    try:
        worker = manager.hire(req.role, req.name, req.project, req.workspace)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {
        "message": f"{worker.name} 채용 완료 ({worker.role})",
        "worker": worker.get_status(),
    }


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
    name = worker.name
    manager.fire(worker_id)
    return {"message": f"{name} ({worker_id}) 해고됨"}


@app.get("/dashboard", summary="전체 현황 대시보드")
def dashboard():
    return manager.dashboard()


# --- 대화 ---

@app.post("/workers/{worker_id}/chat", summary="직원에게 작업 지시")
def chat_with_worker(worker_id: str, req: ChatRequest):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")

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
            "step_history": result.get("step_history", []),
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
    return {
        "message": f"새 대화 시작 ({conv.id})",
        "conversation_id": conv.id,
    }


# --- 모니터링 ---

@app.get("/workers/{worker_id}/history", summary="Step 이력 조회")
def get_history(worker_id: str):
    worker = manager.get(worker_id)
    if not worker:
        raise HTTPException(status_code=404, detail=f"{worker_id}를 찾을 수 없음")

    # Developer는 get_history가 있음, 다른 역할은 빈 리스트
    history = worker.get_history() if hasattr(worker, 'get_history') else []
    return {
        "worker_id": worker_id,
        "history": history,
    }


# =============================================================
# 실행
# =============================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
