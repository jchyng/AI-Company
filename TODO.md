# TODO

## 1순위 — 버그/보안 (지금 당장)

- [ ] `workers/developer.py:181` 모델명 `gpt-5.4-mini` → `gpt-4o-mini` 수정
- [ ] 환경변수 시작 시 검증 (`OPENAI_API_KEY` 없으면 즉시 종료)
- [ ] `HireRequest` / `ChatRequest` 입력 검증 (빈 문자열, 메시지 길이 제한)
- [ ] `subprocess` 호출 전 `action_input` 검증 (빈 값, 위험 패턴 차단)
- [ ] API 인증 미들웨어 추가 (API Key 방식, `.env`에서 `API_KEY` 로드)

## 2순위 — MVP 완성

- [ ] SQLite 연동 (`db/database.py`, `db/models.py`) — Worker/대화 영속성
- [ ] 서버 재시작 시 Worker 상태 복구
- [ ] `logging` 모듈로 구조화 로깅 교체 (print 제거)
- [ ] Worker ID UUID 기반으로 교체 (`dev-1` → `dev-<uuid>`)
- [ ] `requirements.txt` 버전 고정 (`>=` → `==`)

## 3순위 — 확장

- [ ] 메시지 버스 구현 (`core/message_bus.py`) — Worker 간 pub/sub
- [ ] WebSocket 실시간 브로드캐스트 (`server.py`)
- [ ] PM Agent 구현 (`workers/pm.py`)
- [ ] 에스컬레이션 체인 (Developer → PM → CEO)
- [ ] Telegram Bot 연동 (`integrations/telegram.py`)
- [ ] 프론트엔드 구현 (`frontend/`)
- [ ] 단위 테스트 추가
