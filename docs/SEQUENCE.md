# AI Company 시퀀스 다이어그램

## 1. CEO → PM 작업 지시 (채널 UI 경유)

```mermaid
sequenceDiagram
    actor CEO
    participant UI as Web UI
    participant WS as WebSocket
    participant Bus as 메시지 버스
    participant PM as PM Agent

    CEO->>UI: 채널에서 메시지 입력
    UI->>WS: 메시지 전송
    WS->>Bus: publish (from: CEO, to: PM, type: chat)
    Bus->>UI: 브로드캐스트 (채널 타임라인에 표시)
    Bus->>PM: 메시지 전달
    PM->>PM: 목표 분석 + 작업 분해
    PM->>Bus: publish (from: PM, type: chat, "작업을 N개로 분해했습니다...")
    Bus->>UI: 브로드캐스트
```

| API | 메서드 | 엔드포인트 | 설명 |
|-----|--------|-----------|------|
| WebSocket 연결 | - | ws://host/ws | 실시간 양방향 메시지 |
| 메시지 발행 | POST | /messages | WebSocket 미연결 시 폴백 |

---

## 2. PM → Developer 작업 지시 + 결과 보고

```mermaid
sequenceDiagram
    participant PM as PM Agent
    participant Bus as 메시지 버스
    participant UI as Web UI
    participant Dev as Developer Agent
    participant CC as Claude Code CLI

    PM->>Bus: publish (to: Dev, type: task_assign, {description, expected_result, done_criteria})
    Bus->>UI: 브로드캐스트 ("Developer에게 작업 지시: ...")
    Bus->>Dev: 메시지 전달

    Dev->>Dev: goal 설정, LangGraph 워크플로우 시작
    
    loop Controller → Guard → Executor → Evaluator
        Dev->>CC: Claude Code CLI 실행
        CC-->>Dev: 실행 결과
        
        alt 기술적 문제 (에러, 빌드 실패)
            Dev->>Dev: 자체 해결 (재시도, 접근 변경)
        else 기획/방향 이슈
            Dev->>Bus: publish (to: PM, type: escalation, {issue, context})
            Bus->>UI: 브로드캐스트
            Bus->>PM: 메시지 전달
            PM-->>Bus: publish (to: Dev, type: chat, 판단/지시)
            Bus->>UI: 브로드캐스트
            Bus-->>Dev: 메시지 전달
        end
    end

    Dev->>Bus: publish (to: PM, type: task_result, {status, summary, completed, errors})
    Bus->>UI: 브로드캐스트 ("작업 완료 보고: ...")
    Bus->>PM: 메시지 전달

    PM->>PM: 결과 검토

    alt 승인
        PM->>Bus: publish (type: chat, "승인합니다. 다음 작업...")
        Bus->>UI: 브로드캐스트
    else 재작업
        PM->>Bus: publish (to: Dev, type: task_assign, 수정 지시)
        Bus->>UI: 브로드캐스트
        Bus->>Dev: 메시지 전달
    end
```

| API | 메서드 | 엔드포인트 | 설명 |
|-----|--------|-----------|------|
| 작업 지시 | - | 메시지 버스 내부 | type: task_assign |
| 결과 보고 | - | 메시지 버스 내부 | type: task_result |
| 에스컬레이션 | - | 메시지 버스 내부 | type: escalation |

---

## 3. 에스컬레이션 체인 (PM → CEO)

```mermaid
sequenceDiagram
    participant PM as PM Agent
    participant Bus as 메시지 버스
    participant UI as Web UI
    participant State as CEO 상태
    participant TG as Telegram Bot
    participant Queue as 보류 큐
    actor CEO

    PM->>Bus: publish (to: CEO, type: escalation, {issue, context})
    Bus->>UI: 브로드캐스트
    Bus->>State: CEO 상태 확인

    alt CEO Online
        State-->>Bus: online
        Bus->>UI: 채널에 에스컬레이션 표시
        Note over UI: CEO가 채널에서 직접 확인 가능
        CEO->>UI: 응답 입력
        UI->>Bus: publish (from: CEO, to: PM, type: chat)
        Bus->>UI: 브로드캐스트
        Bus->>PM: 응답 전달
    else CEO Offline
        State-->>Bus: offline
        Bus->>Queue: 보류 큐에 적재
        Bus->>TG: 텔레그램 알림 전송

        alt 텔레그램 응답
            CEO->>TG: 텔레그램에서 응답
            TG->>Bus: publish (from: CEO, to: PM, type: chat)
            Bus->>UI: 브로드캐스트 (채널에도 표시)
            Bus->>PM: 응답 전달
            Bus->>Queue: 보류 큐에서 제거
        else 무응답
            Note over Queue: CEO online 전환 시까지 보류
        end
    end
```

| API | 메서드 | 엔드포인트 | 설명 |
|-----|--------|-----------|------|
| CEO 상태 변경 | PATCH | /ceo/status | body: { status: "online" \| "offline" } |
| CEO 상태 조회 | GET | /ceo/status | 현재 상태 반환 |
| 보류 큐 조회 | GET | /ceo/pending | 보류 중인 에스컬레이션 목록 |
| 텔레그램 웹훅 | POST | /telegram/webhook | 텔레그램 응답 수신 |

---

## 4. CEO 상태 전환 + 보류 큐 처리

```mermaid
sequenceDiagram
    actor CEO
    participant UI as Web UI
    participant API as FastAPI
    participant Queue as 보류 큐
    participant Bus as 메시지 버스
    participant TG as Telegram Bot

    CEO->>UI: 상태를 Online으로 전환
    UI->>API: PATCH /ceo/status {status: "online"}
    API->>Queue: 보류 큐 확인

    alt 보류 항목 있음
        Queue-->>API: 보류된 에스컬레이션 목록
        API->>Bus: 보류 항목 일괄 publish
        Bus->>UI: 채널에 보류 항목 표시 ("부재 중 에스컬레이션 N건")
    else 보류 항목 없음
        API-->>UI: 상태 변경 완료
    end
```

---

## 5. 메시지 버스 + WebSocket 동기화

```mermaid
sequenceDiagram
    participant Sender as 발신자 (Agent/CEO)
    participant Bus as 메시지 버스
    participant WS as WebSocket Manager
    participant UI as Web UI (다수 연결)

    Sender->>Bus: publish (message)
    Bus->>Bus: 수신자 큐에 적재
    Bus->>WS: 브로드캐스트 요청
    WS->>UI: 연결된 모든 클라이언트에 전송

    Note over UI: 메시지 타임라인에 실시간 추가

    alt WebSocket 연결 끊김
        UI->>WS: 재연결 시도
        WS-->>UI: 연결 복구
        UI->>API: GET /messages?after={last_id}
        API-->>UI: 놓친 메시지 목록
    end
```

| API | 메서드 | 엔드포인트 | 설명 |
|-----|--------|-----------|------|
| 메시지 이력 | GET | /messages | query: channel, after, limit |
| 메시지 발행 | POST | /messages | WebSocket 미연결 시 폴백 |

---

## 6. 텔레그램 연동

```mermaid
sequenceDiagram
    participant Bus as 메시지 버스
    participant TG as Telegram Bot
    participant API as FastAPI
    actor CEO

    Bus->>TG: 에스컬레이션 알림 전송
    
    alt 전송 성공
        TG-->>CEO: 텔레그램 메시지 수신
        CEO->>TG: 응답 입력
        TG->>API: POST /telegram/webhook {message}
        API->>Bus: publish (from: CEO, type: chat)
    else 전송 실패
        loop 재시도 (최대 3회)
            TG->>TG: 재시도
        end
        alt 3회 모두 실패
            TG->>Bus: 전송 실패 알림
            Note over Bus: 보류 큐에 유지
        end
    end
```

| API | 메서드 | 엔드포인트 | 설명 |
|-----|--------|-----------|------|
| 텔레그램 웹훅 | POST | /telegram/webhook | 텔레그램 봇 응답 수신 |
| 텔레그램 설정 | POST | /telegram/setup | 봇 토큰 + chat_id 설정 |

---

## 7. 직원 상태 모니터링 + 작업 중단

```mermaid
sequenceDiagram
    actor CEO
    participant UI as Web UI
    participant API as FastAPI
    participant Bus as 메시지 버스
    participant Dev as Developer Agent
    participant CC as Claude Code CLI

    Note over UI: 사이드바에서 Dev-1 상태: 🟡 working "todo.py 작성 중"

    CEO->>UI: Dev-1 중단 버튼 클릭
    UI->>UI: 확인 모달 표시 (직원명, 작업명, 진행시간)
    CEO->>UI: "중단" 확인
    UI->>API: POST /workers/{id}/stop
    API->>Dev: 작업 중단 신호
    Dev->>CC: Claude Code 프로세스 종료
    Dev->>Bus: publish (type: system, "Dev-1의 작업이 CEO에 의해 중단되었습니다")
    Bus->>UI: 브로드캐스트 (채널에 중단 메시지 표시)
    API-->>UI: 상태 업데이트 (working → idle)
    Note over UI: 사이드바에서 Dev-1 상태: 🟢 idle
```

| API | 메서드 | 엔드포인트 | 설명 |
|-----|--------|-----------|------|
| 직원 목록 | GET | /workers | 전체 직원 상태 조회 |
| 직원 상태 | GET | /workers/{id} | 개별 직원 상태 + 현재 작업 |
| 작업 중단 | POST | /workers/{id}/stop | 현재 작업 즉시 중단 |
