# TODO

## 버그 수정
- [ ] 메시지 입력창 전송 후 초기화 안 됨 (MessageInput.jsx Enter 후 textarea 텍스트 잔존)
- [ ] 메시지에 raw worker ID 노출 (`ceo → dev-bade4183`) → 이름으로 표시
- [ ] system 상태 변경 메시지가 DB에 저장되어 페이지 로드 시 채널 노이즈 발생

## 기능 개선
- [ ] 작업 중 진행 상황 스트리밍 — LangGraph 각 step(controller 결정, executor 실행 결과)을 채널에 실시간 발행. 현재는 완료까지 채널이 비어있어 사용 불가 수준
- [ ] Tester Worker — CEO 역할 LLM이 자동으로 시나리오를 지시하고 결과 평가 (자동화 QA)
- [ ] Evaluator Worker — Developer 결과물을 독립 평가하는 Worker

## UI
- [ ] shadcn/ui 도입 — HireModal, FireModal, StopModal을 Dialog + Form 컴포넌트로 교체

## 미구현 기능
- [ ] Marketer 등 추가 Worker 역할
- [ ] 다중 채널 지원
- [ ] Worker 병렬 협업 구조
- [ ] Telegram 웹훅 연동 완성
