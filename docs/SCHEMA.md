# AI Company DB Schema

## ERD

```mermaid
erDiagram
    WORKERS {
        text id PK
        text role
        text name
        text status
        text created_at
    }
    CHANNELS {
        text id PK
        text name
        text description
        text created_at
    }
    MESSAGES {
        integer id PK
        text channel_id FK
        text from_id FK
        text to_id
        text type
        text body
        text metadata
        text created_at
    }
    CEO_STATUS {
        integer id PK
        text status
        text updated_at
    }
    PENDING_QUEUE {
        integer id PK
        integer message_id FK
        text status
        text created_at
        text resolved_at
    }

    CHANNELS ||--o{ MESSAGES : "포함"
    WORKERS ||--o{ MESSAGES : "발신"
    MESSAGES ||--o{ PENDING_QUEUE : "보류"
```

## 테이블 상세

### workers

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| id | TEXT | PK | "dev-a3f2c1b8" (UUID 8자리) |
| role | TEXT | NOT NULL | "ceo", "pm", "developer" |
| name | TEXT | NOT NULL | 표시 이름 |
| project | TEXT | DEFAULT '' | 담당 프로젝트명 |
| workspace | TEXT | DEFAULT '' | 작업 디렉토리 경로 |
| status | TEXT | DEFAULT 'idle' | idle / working / done / error |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 생성일 |

### channels

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| id | TEXT | PK | "project-todoapp" 등 |
| name | TEXT | NOT NULL | 채널 표시 이름 |
| description | TEXT | NULLABLE | 채널 설명 |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 생성일 |

### messages

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| id | INTEGER | PK AUTOINCREMENT | 순서 보장 + 놓친 메시지 복구용 |
| channel_id | TEXT | FK → channels.id, NOT NULL | 소속 채널 |
| from_id | TEXT | FK → workers.id, NOT NULL | 발신자 |
| to_id | TEXT | NULLABLE | 수신자 (NULL이면 채널 전체) |
| type | TEXT | NOT NULL | chat, task_assign, task_result, escalation, system |
| body | TEXT | NOT NULL | 메시지 본문 |
| metadata | TEXT | NULLABLE | JSON (작업 상세, 에스컬레이션 맥락 등) |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 발신 시각 |

**인덱스**: `idx_msg_channel_id` ON messages(channel_id, id) — 채널별 메시지 조회 + `after` 쿼리

### ceo_status

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| id | INTEGER | PK DEFAULT 1 | 단일 레코드 |
| status | TEXT | DEFAULT 'offline' | online / offline |
| updated_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 상태 변경 시각 |

### pending_queue

| 컬럼 | 타입 | 제약조건 | 설명 |
|------|------|---------|------|
| id | INTEGER | PK AUTOINCREMENT | 순서 보장 |
| message_id | INTEGER | FK → messages.id, NOT NULL, UNIQUE | 보류 대상 메시지 |
| status | TEXT | DEFAULT 'pending' | pending / delivered / resolved |
| created_at | TEXT | DEFAULT CURRENT_TIMESTAMP | 적재 시각 |
| resolved_at | TEXT | NULLABLE | 처리 시각 |

**인덱스**: `idx_pq_status` ON pending_queue(status)

## 설계 원칙

- tasks, escalations 별도 테이블 없음 — messages 테이블의 type + metadata로 모든 업무 흐름 표현
- 채널 UI의 메시지 타임라인이 곧 프로젝트 히스토리
- Agent의 런타임 컨텍스트(LangGraph state, Claude Code 세션)는 휘발성이므로 DB에 저장하지 않음
