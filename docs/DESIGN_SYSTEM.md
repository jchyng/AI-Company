# AI Company 디자인 시스템

## 톤앤매너
Slack 스타일. 어두운 사이드바 + 밝은 콘텐츠 영역. 업무 도구답게 깔끔하고 정보 밀도가 높되, 답답하지 않은 간격.

## 색상 (Tailwind)

| 역할 | 값 | Tailwind |
|------|-----|----------|
| Sidebar BG | #1B1D21 | custom (sidebar-bg) |
| Sidebar Text | #BCBFC4 | custom (sidebar-text) |
| Sidebar Active | #FFFFFF | white |
| Sidebar Active BG | #1164A3 | custom (sidebar-active) |
| Content BG | #FFFFFF | white |
| Content Text | #1D1C1D | gray-900 |
| Text Secondary | #616061 | gray-500 |
| Border | #E8E8E8 | gray-200 |
| Primary (Action) | #007A5A | custom (primary) |
| Primary Hover | #148567 | custom (primary-hover) |
| Error | #E01E5A | custom (error) |
| Warning | #ECB22E | custom (warning) |
| Online (상태) | #2BAC76 | custom (online) |
| Working (상태) | #F2C744 | custom (working) |
| Offline (상태) | #616061 | gray-500 |

## 타이포그래피
- 폰트: Pretendard (한글), Inter (영문) — 시스템 폰트 폴백
- 채널명/제목: text-base font-bold (16px)
- 메시지 본문: text-sm (14px)
- 발신자 이름: text-sm font-bold (14px)
- 타임스탬프/캡션: text-xs text-gray-500 (12px)
- 줄 간격: leading-relaxed (1.625)

## 간격
- 사이드바 너비: w-64 (256px)
- 사이드바 내부 패딩: px-3 py-2
- 메시지 간 간격: py-2 (8px) — 같은 발신자 연속이면 py-1
- 메시지 내부 패딩: px-5 (20px)
- 섹션 구분: border-b border-gray-200

## 모서리
- 기본: rounded-md (6px)
- 버튼: rounded-md (6px)
- 인풋: rounded-md (6px)
- 아바타: rounded-full
- 상태 배지: rounded-full

## 레이아웃 구조

```
┌──────────┬──────────────────────────────┐
│ Sidebar  │  Channel Header              │
│ (256px)  ├──────────────────────────────┤
│          │                              │
│ 채널 목록 │  Message Timeline            │
│          │  (스크롤 영역)                 │
│          │                              │
│ 직원 상태 ├──────────────────────────────┤
│          │  Message Input               │
└──────────┴──────────────────────────────┘
```

## 컴포넌트 규칙

### 사이드바 채널 항목
- 기본: px-3 py-1 text-sidebar-text rounded-md cursor-pointer
- hover: bg-white/10
- 활성: bg-sidebar-active text-white font-bold
- 채널명 앞에 # 표시

### 사이드바 직원 항목
- 이름 왼쪽에 상태 dot (w-2 h-2 rounded-full)
- 🟢 online (#2BAC76), 🟡 working (#F2C744), ⚫ offline (#616061)
- working 시 이름 아래에 현재 작업 텍스트 (text-xs text-sidebar-text truncate)
- 이름 오른쪽에 중단 버튼: w-6 h-6 bg-error/80 rounded text-white text-xs, hover 시 bg-error
- 중단 버튼은 working 상태일 때만 표시

### 메시지
- 발신자 아바타 (w-9 h-9 rounded-full) + 이름 (font-bold) + 타임스탬프 (text-xs text-gray-500 ml-2)
- 본문: text-sm text-gray-900, 아바타 오른쪽에 정렬
- type별 시각 구분:
  - chat: 기본 스타일
  - task_assign: 왼쪽에 border-l-4 border-primary bg-green-50 p-3 rounded
  - task_result: 왼쪽에 border-l-4 border-blue-500 bg-blue-50 p-3 rounded
  - escalation: 왼쪽에 border-l-4 border-warning bg-yellow-50 p-3 rounded
  - system: text-xs text-gray-500 text-center (입장/퇴장/중단 등)

### 메시지 입력창
- border-t border-gray-200 px-5 py-3
- textarea: w-full border border-gray-200 rounded-md px-3 py-2 text-sm resize-none
- focus: ring-2 ring-primary outline-none
- 전송 버튼: bg-primary text-white rounded-md px-4 py-2 hover:bg-primary-hover

### CEO 상태 토글
- 사이드바 하단 고정
- 이름 + 상태 dot + 토글 스위치
- online: 토글 bg-online, offline: 토글 bg-gray-300

### 중단 확인 모달
- 배경 오버레이: bg-black/50
- 모달: bg-white rounded-lg p-6 shadow-xl max-w-sm
- "정말 중단하시겠습니까?" + 직원명/작업명/진행시간 표시
- 버튼: [취소] border border-gray-200 + [중단] bg-error text-white

## 반응형 브레이크포인트
- 데스크톱 퍼스트
- lg (1024px) 이상: 사이드바 + 콘텐츠 2컬럼
- md (768px) 이하: 사이드바 접힘 (햄버거 메뉴), 콘텐츠 전체 폭 — v2에서 대응

## 공통 UX 패턴

### 로딩
- 메시지 타임라인 로딩: 스켈레톤 UI (회색 박스 펄스)
- Agent 응답 대기: 타이핑 인디케이터 ("PM-1이 입력 중..." 점 3개 애니메이션)

### 에러
- WebSocket 끊김: 채널 상단에 노란 배너 "연결이 끊겼습니다. 재연결 중..."
- API 에러: 입력창 위에 에러 토스트 (bg-red-50 border-l-4 border-error)

### 빈 상태
- 채널에 메시지 없을 때: "아직 대화가 없습니다. 메시지를 보내보세요." + 입력창 포커스
- 직원이 없을 때: "등록된 직원이 없습니다."
