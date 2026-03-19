# AI Company

AI 직원 관리 시스템. 각 직원(Developer, PM, Marketer)을 API로 관리하고, 대화를 통해 작업을 지시합니다.

## 구조

```
ai-company/
├── server.py              ← FastAPI 서버 (진입점)
├── core/
│   ├── conversation.py    ← 대화 관리
│   └── manager.py         ← Worker 생성/관리
├── workers/
│   ├── base.py            ← 공통 Worker 인터페이스
│   └── developer.py       ← Developer (Claude Code 기반)
├── requirements.txt
└── .env                   ← API 키 (직접 생성)
```

## 설치 및 실행

```bash
pip install -r requirements.txt
cp .env.example .env       # .env에 실제 API 키 입력
python server.py
```

브라우저에서 `http://localhost:8000/docs` 열면 Swagger UI에서 모든 API를 테스트할 수 있습니다.

## API 사용 예시

```bash
# Developer 채용
curl -X POST http://localhost:8000/workers \
  -H "Content-Type: application/json" \
  -d '{"role": "developer", "name": "김개발", "project": "TodoApp"}'

# 작업 지시
curl -X POST http://localhost:8000/workers/dev-1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "todo.py CLI 앱을 만들어줘"}'

# 상태 확인
curl http://localhost:8000/workers/dev-1

# 대시보드
curl http://localhost:8000/dashboard
```

## 새 직원 유형 추가

1. `workers/` 에 새 파일 생성 (예: `workers/pm.py`)
2. `BaseWorker`를 상속받아 `execute()` 메서드 구현
3. `core/manager.py`의 `WORKER_ROLES`에 등록

```python
WORKER_ROLES = {
    "developer": DeveloperWorker,
    "pm": PmWorker,           # 추가
}
```
