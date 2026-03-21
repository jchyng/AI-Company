"""Tester Worker — Playwright 브라우저 테스트 + QA 로그 누적"""

import json
import logging
import os
import subprocess
import threading
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv
from workers.base import BaseWorker

load_dotenv()
_client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
logger = logging.getLogger(__name__)

QA_LOG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs", "QA_LOG.md")
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "screenshots")

TESTER_PLAN_PROMPT = """너는 AI Company의 QA 테스터다.
브라우저(Playwright)로 웹앱을 직접 조작하며 문제를 찾는다.

앱 URL: http://localhost:5173
스크린샷 저장 경로: {screenshot_dir}

지금까지 테스트한 항목:
{tested_items}

위 항목과 중복되지 않는 테스트 시나리오 1~3개를 선택하고,
Claude Code가 실행할 수 있는 단일 Playwright 스크립트 명령을 작성하라.

응답 형식 (JSON):
{{
  "scenarios": ["시나리오1 설명", "시나리오2 설명"],
  "command": "Claude Code에 전달할 전체 테스트 지시 (Playwright 코드 포함, 스크린샷 저장 포함)"
}}

명령 작성 규칙:
- playwright를 pip install 후 사용
- 각 주요 동작마다 스크린샷 저장 ({screenshot_dir}/YYYYMMDD_HHMMSS_scenario.png)
- 발견한 문제점과 좋은 점을 stdout에 명확히 출력 (예: [문제] xxx / [양호] xxx)
- 테스트 완료 후 결과 요약 출력
"""

TESTER_PARSE_PROMPT = """QA 테스트 실행 결과를 분석하라.

테스트한 시나리오: {scenarios}
실행 결과:
{output}

응답 형식 (JSON):
{{
  "issues": ["발견된 문제점 1", "발견된 문제점 2"],
  "good": ["양호한 부분 1", "양호한 부분 2"],
  "summary": "전체 테스트 요약 (한 문장)"
}}
"""


class TesterWorker(BaseWorker):
    """Playwright로 UI를 직접 테스트하고 QA 로그를 누적하는 Worker"""

    def __init__(self, worker_id: str, name: str, project: str = "", workspace: str = ""):
        super().__init__(worker_id, name, role="tester", project=project, workspace=workspace)
        self._stop_event = threading.Event()
        self._process_holder: list = []
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    def stop(self):
        self._stop_event.set()
        if self._process_holder:
            try:
                self._process_holder[0].kill()
            except Exception:
                pass
        self._status = "idle"
        try:
            from db.models import update_worker_status
            update_worker_status(self.id, "idle")
        except Exception as e:
            logger.debug("stop DB update skipped: %s", e)

    # ------------------------------------------------------------------
    # QA 로그 읽기/쓰기
    # ------------------------------------------------------------------

    def _read_qa_log(self) -> str:
        try:
            with open(QA_LOG_PATH, encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def _extract_tested_items(self) -> str:
        """QA 로그에서 기존 테스트 항목만 추출"""
        log = self._read_qa_log()
        lines = [l.strip() for l in log.splitlines()
                 if l.strip().startswith("- ") or l.strip().startswith("###")]
        return "\n".join(lines) if lines else "없음 (첫 테스트)"

    def _append_qa_log(self, scenarios: list, issues: list, good: list, summary: str):
        """테스트 결과를 QA 로그에 추가"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [f"\n### {now} — {summary}\n"]
        for s in scenarios:
            lines.append(f"- **[테스트]** {s}")
        for issue in issues:
            lines.append(f"- **[문제]** {issue}")
        for g in good:
            lines.append(f"- **[양호]** {g}")

        content = self._read_qa_log()
        # 첫 테스트면 placeholder 교체
        if "_아직 테스트 없음_" in content:
            content = content.replace("_아직 테스트 없음_", "")
        content += "\n" + "\n".join(lines) + "\n"

        with open(QA_LOG_PATH, "w", encoding="utf-8") as f:
            f.write(content)

    # ------------------------------------------------------------------
    # LLM 호출
    # ------------------------------------------------------------------

    def _call_llm(self, system_prompt: str, user_content: str) -> dict:
        try:
            resp = _client.chat.completions.create(
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception as e:
            logger.error("Tester LLM 오류: %s", e)
            return {"error": str(e)}

    # ------------------------------------------------------------------
    # Claude Code 실행
    # ------------------------------------------------------------------

    def _run_claude(self, command: str) -> tuple[bool, str]:
        """Claude Code CLI로 테스트 명령 실행. (success, output) 반환"""
        from core.message_bus import bus
        try:
            proc = subprocess.Popen(
                ["claude", "-p", command, "--dangerously-skip-permissions"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8",
            )
            self._process_holder.clear()
            self._process_holder.append(proc)
            try:
                stdout, stderr = proc.communicate(timeout=180)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                return False, "TIMEOUT: 180초 초과"
            finally:
                self._process_holder.clear()

            if self._stop_event.is_set():
                return False, "테스트 중단됨"

            output = (stdout or "").strip()
            error = (stderr or "").strip()
            full = output + ("\n" + error if error else "")
            return proc.returncode == 0, full[:3000]
        except Exception as e:
            return False, f"실행 오류: {e}"

    # ------------------------------------------------------------------
    # 메인 실행
    # ------------------------------------------------------------------

    def execute(self, message: str = "") -> dict:
        from core.message_bus import bus
        self._stop_event.clear()
        self.status = "working"

        # 1. 기존 테스트 항목 로드
        tested_items = self._extract_tested_items()
        bus.publish(self.id, "chat",
                    f"[🔍 QA 시작] 이전 테스트 항목을 확인하고 새 시나리오를 계획합니다...")

        # 2. 테스트 계획 수립 (LLM)
        plan_prompt = TESTER_PLAN_PROMPT.format(
            screenshot_dir=SCREENSHOT_DIR.replace("\\", "/"),
            tested_items=tested_items,
        )
        plan = self._call_llm(plan_prompt, f"요청: {message or '전반적인 UI 테스트'}")

        if "error" in plan:
            bus.publish(self.id, "chat", f"[❌ 계획 실패] {plan['error']}")
            self.status = "idle"
            return {"error": plan["error"]}

        scenarios = plan.get("scenarios", [])
        command = plan.get("command", "")

        if not scenarios or not command:
            bus.publish(self.id, "chat", "[⚠️] 테스트 시나리오를 생성하지 못했습니다.")
            self.status = "idle"
            return {"error": "no scenarios"}

        scenario_list = "\n".join(f"  - {s}" for s in scenarios)
        bus.publish(self.id, "chat",
                    f"[📝 테스트 계획]\n{scenario_list}")

        # 3. 테스트 실행 (Claude Code + Playwright)
        bus.publish(self.id, "chat", "[🌐 브라우저 실행 중] Playwright로 UI를 조작합니다...")
        success, output = self._run_claude(command)

        if self._stop_event.is_set():
            self.status = "idle"
            return {"status": "stopped"}

        status_icon = "✅" if success else "⚠️"
        bus.publish(self.id, "chat",
                    f"[{status_icon} 실행 완료] 결과 분석 중...")

        # 4. 결과 파싱 (LLM)
        parse_prompt = TESTER_PARSE_PROMPT.format(
            scenarios=", ".join(scenarios),
            output=output[:2000],
        )
        parsed = self._call_llm(parse_prompt, "결과 분석")

        issues = parsed.get("issues", [])
        good = parsed.get("good", [])
        summary = parsed.get("summary", "테스트 완료")

        # 5. 채널에 보고
        report_lines = [f"[📊 QA 결과] {summary}"]
        if issues:
            report_lines.append("**발견된 문제:**")
            report_lines.extend(f"  ❌ {i}" for i in issues)
        if good:
            report_lines.append("**양호:**")
            report_lines.extend(f"  ✅ {g}" for g in good)
        bus.publish(self.id, "chat", "\n".join(report_lines))

        # 6. QA 로그 업데이트
        self._append_qa_log(scenarios, issues, good, summary)
        bus.publish(self.id, "chat",
                    f"[📁 로그 저장] docs/QA_LOG.md에 {len(scenarios)}개 시나리오 기록 완료")

        self.status = "idle"
        return {
            "scenarios": scenarios,
            "issues": issues,
            "good": good,
            "summary": summary,
        }
