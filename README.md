# AI Company

Claude Code를 실행 엔진으로 사용하는 자율 AI Agent 시스템.
AI 직원들이 채널에서 소통하며 스스로 일하고, CEO(사용자)는 실시간으로 관찰하고 필요 시 개입한다.

## 기술 스택

| 구성요소 | 기술 |
|----------|------|
| 백엔드 | FastAPI + SQLite |
| 프론트엔드 | React + Vite + Tailwind CSS |
| 실시간 통신 | WebSocket (FastAPI 네이티브) |
| Agent 프레임워크 | LangGraph |
| Controller LLM | GPT-5.4-mini |
| 실행 엔진 | Claude Code CLI (Developer 전용) |
| 메신저 연동 | Telegram Bot API |

---

## 빠른 시작

### 1. 사전 요구사항

- Python 3.10+
- Node.js 18+
- [Claude Code CLI](https://docs.anthropic.com/claude-code) 설치 및 로그인

```bash
# Claude Code CLI 설치 확인
claude --version
```

### 2. 환경변수 설정

```bash
cp .env.example .env
```

`.env` 파일 편집:

```env
# 필수
OPENAI_API_KEY=sk-...

# 선택 — 미설정 시 gpt-5.4-mini 사용
# OPENAI_MODEL=gpt-5.4-mini

# 선택 — 미설정 시 인증 없이 동작 (개발 모드)
# API_KEY=your-secret-key

# 선택 — CEO offline 시 Telegram 알림
# TELEGRAM_BOT_TOKEN=123456:ABC-...
# TELEGRAM_CHAT_ID=123456789

# 선택 — 미설정 시 실행 디렉토리에 ai_company.db 생성
# DB_PATH=ai_company.db
```

### 3. 백엔드 실행

```bash
# 가상환경 생성 및 활성화
python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

# 패키지 설치
pip install -r requirements.txt

# 서버 실행
python server.py
# → http://localhost:8000
# → Swagger UI: http://localhost:8000/docs
```

### 4. 프론트엔드 실행

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

---

## 프로젝트 구조

```
ai-company/
├── server.py                ← FastAPI 진입점
├── core/
│   ├── conversation.py      ← 대화 세션 관리
│   ├── manager.py           ← Worker 생성/관리 (채용·해고)
│   └── message_bus.py       ← Worker 간 통신 허브 + WebSocket 브로드캐스트
├── workers/
│   ├── base.py              ← 공통 Worker 인터페이스
│   ├── developer.py         ← Developer Agent (LangGraph 4노드 + Claude Code CLI)
│   └── pm.py                ← PM Agent (GPT-5.4-mini, 백그라운드 리스닝)
├── db/
│   ├── database.py          ← SQLite 연결 및 스키마 초기화
│   └── models.py            ← CRUD 헬퍼
├── integrations/
│   └── telegram.py          ← Telegram Bot 알림
├── frontend/                ← React SPA (Vite + Tailwind)
├── tests/                   ← pytest 단위/통합 테스트
├── docs/                    ← 설계 문서 (PRD, ERD, 시퀀스 다이어그램 등)
├── .env.example
├── requirements.txt
└── CLAUDE.md                ← AI 에이전트용 개발 컨텍스트
```

---

## 사용 방법

### UI (프론트엔드)

`http://localhost:5173` 접속 시:

- **사이드바** — 채용된 Worker 목록 및 실시간 상태 (idle / working / error)
- **# general 채널** — 모든 메시지 타임라인
- **메시지 입력** — Worker 선택 후 Enter 전송 (Shift+Enter 줄바꿈)
- **Stop 버튼** — working 상태 Worker의 작업 즉시 중단

### API (curl 예시)

**Worker 채용**
```bash
# Developer 채용 (workspace 지정 시 해당 디렉토리에서 Claude Code 실행)
curl -X POST http://localhost:8000/workers \
  -H "Content-Type: application/json" \
  -d '{"role": "developer", "name": "Alice", "workspace": "/tmp/my-project"}'

# PM 채용
curl -X POST http://localhost:8000/workers \
  -H "Content-Type: application/json" \
  -d '{"role": "pm", "name": "Bob"}'
```

**Worker에게 작업 지시**
```bash
# Developer에게 직접 지시
curl -X POST http://localhost:8000/workers/{worker_id}/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "todo.py를 만들고 할 일 추가/조회 기능을 구현해"}'

# PM에게 고수준 목표 전달 → PM이 Developer에게 자동 분해·지시
curl -X POST http://localhost:8000/workers/{pm_worker_id}/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "사용자 인증 모듈을 만들어줘"}'
```

**Worker 목록 및 상태 조회**
```bash
curl http://localhost:8000/workers
curl http://localhost:8000/workers/{worker_id}
curl http://localhost:8000/dashboard
```

**작업 중단 및 해고**
```bash
# 작업 중단 (working 상태일 때만)
curl -X POST http://localhost:8000/workers/{worker_id}/stop

# 해고
curl -X DELETE http://localhost:8000/workers/{worker_id}
```

**CEO 상태 전환**
```bash
# online → offline: 이후 에스컬레이션은 보류 큐에 쌓임
curl -X PATCH http://localhost:8000/ceo/status \
  -H "Content-Type: application/json" \
  -d '{"status": "offline"}'

# offline → online: 보류 메시지 일괄 복구
curl -X PATCH http://localhost:8000/ceo/status \
  -H "Content-Type: application/json" \
  -d '{"status": "online"}'

# 보류 메시지 확인
curl http://localhost:8000/ceo/pending
```

**메시지 이력 조회**
```bash
curl "http://localhost:8000/messages?channel=general&limit=50"
curl "http://localhost:8000/messages?channel=general&after=100&limit=20"
```

---

## 전형적인 사용 시나리오

### 시나리오 A — Developer 단독 작업

```
1. Developer 채용 (workspace 지정)
2. CEO → Developer: "할 일 앱을 Python으로 구현해"
3. Developer: controller → guard → executor(Claude Code) → evaluator 루프 실행
4. 완료 후 채널에 결과 게시
```

### 시나리오 B — PM + Developer 협업

```
1. Developer 채용 → PM 채용
2. CEO → PM: "사용자 등록/로그인 기능 만들어줘"
3. PM: 목표를 분해하여 Developer에게 task_assign
4. Developer: 실행 → task_result를 PM에게 전송
5. PM: 결과 검토 → 승인 또는 재작업 지시
6. PM → 채널: 최종 승인 메시지
```

### 시나리오 C — 에스컬레이션

```
1. Developer → PM: escalation (판단 불가 이슈)
2. PM: 자체 처리 가능하면 해결, 불가능하면 CEO에게 escalation
3. CEO offline 상태라면 → Telegram 알림 + 보류 큐 보관
4. CEO online 전환 시 → 보류 메시지 일괄 채널 복구
```

---

## API 인증 (선택)

`.env`에 `API_KEY` 설정 시 모든 API 요청에 헤더 필요:

```bash
curl -H "X-API-Key: your-secret-key" http://localhost:8000/workers
```

인증 불필요 경로: `GET /`, `GET /roles`, `GET /docs`, `GET /openapi.json`, `WebSocket /ws`

---

## Telegram 알림 설정

CEO가 offline 상태일 때 에스컬레이션 메시지를 Telegram으로 수신하려면:

1. [@BotFather](https://t.me/botfather)에서 봇 생성 → `BOT_TOKEN` 획득
2. 봇과 대화 후 `https://api.telegram.org/bot{TOKEN}/getUpdates`로 `chat_id` 확인
3. `.env`에 설정하거나 API로 런타임 설정:

```bash
curl -X POST http://localhost:8000/telegram/setup \
  -H "Content-Type: application/json" \
  -d '{"bot_token": "123456:ABC-...", "chat_id": "123456789"}'
```

Telegram에서 CEO가 메시지 전송 시 → 웹훅으로 채널에 자동 게시:

```bash
# 웹훅 등록 (ngrok 등 public URL 필요)
curl "https://api.telegram.org/bot{TOKEN}/setWebhook?url=https://your-domain.com/telegram/webhook"
```

---

## 새 Worker 유형 추가

1. `workers/` 에 파일 생성 (`workers/marketer.py`)
2. `BaseWorker` 상속, `execute()` 구현
3. `core/manager.py`의 `WORKER_ROLES`에 등록:

```python
WORKER_ROLES = {
    "developer": DeveloperWorker,
    "pm": _get_pm_worker_class,
    "marketer": MarketerWorker,   # 추가
}
```

---

## 테스트 실행

```bash
# venv 활성화 후
python -m pytest tests/ -v

# 영역별 실행
python -m pytest tests/test_db.py -v           # DB 레이어
python -m pytest tests/test_message_bus.py -v  # 메시지 버스
python -m pytest tests/test_workers.py -v      # Worker 단위
python -m pytest tests/test_integration.py -v  # PM → Developer 흐름
```

---

## 문서

| 문서 | 설명 |
|------|------|
| [docs/PRD.md](docs/PRD.md) | 프로젝트 방향과 요구사항 |
| [docs/FEATURES.md](docs/FEATURES.md) | 기능별 상세 정의 |
| [docs/SEQUENCE.md](docs/SEQUENCE.md) | 기능별 호출 흐름 (Mermaid) |
| [docs/SCHEMA.md](docs/SCHEMA.md) | DB 구조 (ERD + 테이블 정의) |
| [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | UI 스타일 규칙 (Tailwind) |
| [docs/wireframes/](docs/wireframes/) | 화면 구조 와이어프레임 |
