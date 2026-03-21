# TODO

우선순위: 🔴 지금 → 🟠 다음 → 🟡 그 다음 → 🔵 장기

---

## 🟡 성능 / 비동기

- LLM 호출 동기 블로킹 — `workers/developer.py:183` `asyncio.to_thread()` 전환
- SQLite 커넥션 풀링 — `db/database.py` 요청마다 `sqlite3.connect()` 재사용
- Telegram 동기 HTTP — `integrations/telegram.py:47` `urlopen()` → `aiohttp`

## 🟡 UI

- shadcn/ui 도입 — `HireModal`, `FireModal`, `StopModal`을 Dialog + Form으로
- 프론트엔드 컴포넌트 테스트 (Vitest)

## 🔵 장기

- 다중 채널
- Worker 병렬 협업
- Telegram 웹훅 완성
- Marketer 등 추가 Worker
