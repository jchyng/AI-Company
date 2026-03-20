# AI Company

Claude Code를 실행 엔진으로 사용하는 자율 AI Agent 시스템. AI 직원들이 채널에서 소통하며 스스로 일하고, CEO는 실시간으로 관찰하고 필요 시 개입한다.

## 기술 스택

| 구성요소 | 기술 |
|----------|------|
| 프론트엔드 | React + Vite + Tailwind CSS |
| 백엔드 | FastAPI |
| 실시간 통신 | WebSocket (FastAPI 네이티브) |
| Agent 프레임워크 | LangGraph |
| Controller LLM | GPT-5.4-mini |
| 실행 엔진 | Claude Code CLI (Developer 전용) |
| DB | SQLite |
| 메신저 연동 | Telegram Bot API |

## 프로젝트 구조

```
ai-company/
├── server.py                ← FastAPI 진입점
├── core/
│   ├── conversation.py      ← 대화 관리
│   ├── manager.py           ← Worker 생성/관리
│   └── message_bus.py       ← 메시지 버스 + WebSocket 브로드캐스트
├── workers/
│   ├── base.py              ← 공통 Worker 인터페이스
│   ├── developer.py         ← Developer Agent (LangGraph + Claude Code)
│   └── pm.py                ← PM Agent (LangGraph + GPT-5.4-mini)
├── db/
│   ├── database.py          ← SQLite 연결/초기화
│   └── models.py            ← 테이블 정의
├── integrations/
│   └── telegram.py          ← Telegram Bot 연동
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── src/
│       ├── App.jsx
│       ├── components/
│       │   ├── Sidebar.jsx
│       │   ├── ChannelList.jsx
│       │   ├── WorkerStatus.jsx
│       │   ├── MessageTimeline.jsx
│       │   ├── MessageInput.jsx
│       │   └── StopModal.jsx
│       ├── hooks/
│       │   └── useWebSocket.js
│       └── stores/
│           └── messageStore.js
├── docs/
│   ├── PRD.md
│   ├── FEATURES.md
│   ├── SEQUENCE.md
│   ├── SCHEMA.md
│   ├── DESIGN_SYSTEM.md
│   └── wireframes/
│       ├── main.html
│       ├── stop-modal.html
│       └── empty-state.html
├── requirements.txt
├── .env
├── CLAUDE.md
└── README.md
```

## 시작하기

```bash
# 클론
git clone <repo-url>
cd ai-company

# 환경변수 설정
cp .env.example .env
# OPENAI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID 입력

# 백엔드 실행
pip install -r requirements.txt
python server.py

# 프론트엔드 실행 (별도 터미널)
cd frontend
npm install
npm run dev
```

- 백엔드: http://localhost:8000 (Swagger UI: /docs)
- 프론트엔드: http://localhost:5173

## 문서

| 문서 | 설명 |
|------|------|
| [docs/PRD.md](docs/PRD.md) | 프로젝트 방향과 요구사항 |
| [docs/FEATURES.md](docs/FEATURES.md) | 기능별 상세 정의 |
| [docs/SEQUENCE.md](docs/SEQUENCE.md) | 기능별 호출 흐름 (Mermaid) |
| [docs/SCHEMA.md](docs/SCHEMA.md) | DB 구조 (ERD + 테이블 정의) |
| [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) | UI 스타일 규칙 (Tailwind) |
| [docs/wireframes/](docs/wireframes/) | 화면 구조 와이어프레임 |
| [CLAUDE.md](CLAUDE.md) | AI 개발 에이전트용 컨텍스트 |
