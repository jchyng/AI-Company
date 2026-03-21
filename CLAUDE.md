# CLAUDE.md

## 프로젝트 개요
AI Company — Claude Code를 실행 엔진으로 사용하는 자율 AI Agent 시스템.
AI 직원들이 채널에서 소통하며 스스로 일하고, CEO는 실시간으로 관찰하고 필요 시 개입한다.

## 문서 참조
개발 전 반드시 읽을 것:
- `docs/PRD.md` — 프로젝트 방향과 요구사항
- `docs/FEATURES.md` — 기능별 상세 정의
- `docs/SEQUENCE.md` — 기능별 호출 흐름 (Mermaid)
- `docs/SCHEMA.md` — DB 구조 (ERD + 테이블 정의)
- `docs/DESIGN_SYSTEM.md` — UI 스타일 규칙 (Tailwind)
- `docs/wireframes/` — 화면 구조

## 기술 스택
| 영역 | 기술 |
|------|------|
| 백엔드 | FastAPI + SQLite |
| 프론트엔드 | React + Vite + Tailwind CSS |
| 실시간 | WebSocket (FastAPI 네이티브) |
| Agent | LangGraph |
| Controller LLM | gpt-5.4-mini |
| 실행 엔진 | Claude Code CLI (Developer 전용) |
| 메신저 | Telegram Bot API |

## 아키텍처 핵심

**메시지 버스 = 유일한 통신 인터페이스**
- 모든 Worker 간 소통은 메시지 버스를 통해서만 이루어진다. 직접 호출 금지.
- 메시지 타입: `chat`, `task_assign`, `task_result`, `escalation`, `system`
- 동시에 WebSocket으로 프론트엔드에 브로드캐스트

**Agent 구조**
- Developer: LangGraph 4노드 (controller → guard → executor → evaluator) 루프
- PM: LangGraph, LLM API만 사용. 작업 분해/지시/검토 전용
- 에스컬레이션: Developer → PM → CEO

**CEO 알림**
- online: 채널 UI로 알림
- offline: 보류 큐 → online 전환 시 일괄 알림 + Telegram

## 작업 계획 관리
- 진행 중인 작업 계획은 `TODO.md` (루트)에 기록
- **완료한 항목은 즉시 삭제** — `[x]` 체크나 취소선 금지, 그냥 지울 것
- 항상 해야 할 일만 보이는 상태로 유지
- 세션이 끊겨도 `TODO.md`를 보면 다음에 할 일을 바로 파악 가능

## 커밋 컨벤션
Conventional Commits 형식, **작업 단위로 커밋** (기능 하나 = 커밋 하나):
```
feat:     새 기능
fix:      버그 수정
refactor: 동작 변경 없는 코드 개선
docs:     문서만 변경
chore:    빌드/설정/의존성
test:     테스트 추가/수정
```
> 여러 관심사를 하나의 커밋에 묶지 말 것. 리뷰와 롤백이 어려워진다.

## 핵심 규칙
- 새 Worker 추가: `workers/` 파일 생성 → `BaseWorker` 상속 → `core/manager.py`의 `WORKER_ROLES`에 등록
- DB 스키마 변경 시 `docs/SCHEMA.md` 반드시 함께 업데이트
- UI 컴포넌트는 `docs/DESIGN_SYSTEM.md` 따를 것
- Claude Code CLI 호출: timeout 120초, stdout 500자 압축 요약
