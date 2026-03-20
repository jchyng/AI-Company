# AI Company PRD

## 문제 정의

현재 AI Company는 Developer Agent 1명만 동작하는 단일 에이전트 시스템이다. CEO가 터미널/API로 직접 지시하고, AI 직원들의 작업 과정은 보이지 않는 블랙박스다. PM Agent를 추가하고, AI 직원들의 모든 소통이 Slack과 같은 채널 기반 UI에서 투명하게 노출되는 구조로 전환하여, CEO가 채널에서 지시하고, AI 직원들이 협업하는 과정을 실시간으로 관찰하고 필요 시 개입할 수 있는 멀티 에이전트 시스템으로 확장한다.

## 타겟 유저

AI Company의 CEO (1인 개발자 본인). 채널에서 PM에게 지시하고, AI 직원들이 일하는 과정을 실시간으로 지켜보며, 필요할 때만 개입하길 원한다.

## 핵심 기능

- 채널 기반 웹 UI — AI 직원과 CEO가 함께 소통하는 공간 (MVP)
- PM Agent — 관리 전용, 작업 분해/지시/검토 (MVP)
- 메시지 버스 — 직원 간 범용 통신, 채널 UI와 동기화 (MVP)
- PM ↔ Developer 작업 프로토콜 — 지시/보고/검토 (MVP)
- 에스컬레이션 체인 — Developer → PM → CEO 단계적 보고 (MVP)
- CEO 상태 관리 — 온라인/오프라인 토글 (MVP)
- 텔레그램 연동 — CEO 오프라인 시 에스컬레이션 알림, 응답 수신 (MVP)
- 직원 상태 모니터링 — 각 직원의 작업 상태 실시간 표시 (MVP)
- 작업 중단 — CEO가 직원의 작업을 즉시 중단시킬 수 있는 기능 (MVP)
- Issue 관리 — 백로그 기반 작업 큐 (v2)
- Writer Agent — PM 지시로 문서 작성 (v2)
- Researcher Agent — PM 지시로 시장 조사 (v3)

## 기술 스택

- 프론트엔드: React + Vite + Tailwind CSS
- 백엔드: FastAPI (기존 유지)
- 실시간 통신: WebSocket (FastAPI 네이티브)
- Agent 프레임워크: LangGraph (기존 유지)
- Controller LLM: GPT-5.4-mini (PM, Developer 동일)
- 실행 엔진: Claude Code CLI (Developer 전용)
- DB: SQLite
- 메시지 버스: 인메모리 큐 (MVP) → Redis (확장 시)
- 메신저 연동: Telegram Bot API
- 상태 관리: LangGraph TypedDict (기존 유지)

## Out of Scope (MVP에서 제외)

- PM이 직접 문서 작성/조사 수행 (PM은 관리 전용)
- Writer, Researcher, Marketer 등 추가 직원
- Issue 관리 (칸반 보드, 백로그)
- Redis 기반 분산 메시지 큐
- 멀티 프로젝트 동시 운영
- 이메일/비밀번호 인증 (1인 사용이므로 단순 인증 또는 없음)
- 모바일 반응형 (데스크톱 우선)

## 성공 지표

- CEO가 채널 UI에서 PM에게 지시하면, PM이 작업을 분해하여 Developer에게 전달하고 결과 검토까지 자동 진행된다
- PM이 Developer에게 작업 지시 → 개발 완료까지, 개발 실행 영역의 문제는 Developer가 자체 해결하고, 기획/방향 이슈만 PM에게 보고한다
- AI 직원들의 모든 소통이 채널 UI에 실시간으로 노출되어, CEO가 진행 상황을 관찰할 수 있다
- 직원 3명 이상(CEO, PM, Developer)이 메시지 버스를 통해 소통하며 협업한다
- 에스컬레이션 발생 시 CEO 온라인이면 텔레그램으로 즉시 알림, 오프라인이면 보류 후 온라인 전환 시 알림
