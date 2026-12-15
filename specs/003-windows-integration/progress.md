# Progress — 003-windows-integration

## 2026-12-15 16:24 · Claude Code · 실행 A specify 질문 대기
- 상태: 브랜치 `003-windows-integration`을 `main`(`8ad52cd`)에서 만들었다. spec 초안과 품질 체크리스트(14/16)가 미커밋이다. 활성 기능은 `.specify/feature.json`(git 무시 대상)으로 003으로 전환했다. 착수 조건(1·2단계 완료, 공유 계약 세 건 확정)은 `docs/roadmap.md`·`docs/architecture.md`로 확인했다.
- 결정: 경로 실행에 실시간 속도 조절이 없음을 코드에서 확인해(`core/motionlab_core/replay.py`) 관찰 가능한 진행 속도를 FR-021로 넣었다. 실행 중 편집 금지는 1·2단계 Core 규칙을 따랐다(FR-018).
- 대기: specify의 [NEEDS CLARIFICATION] 3건. Q1 실행 중 단절 시 Core 동작(추천: 일시정지), Q2 Core 시작·종료 방식(추천: 사용자가 Ubuntu에서 따로 실행), Q3 장애물 편집 범위(추천: 기존 장애물의 위치·방향·크기만).
- 다음: 답을 spec에 반영 → 체크리스트 재확인 → clarify.

## 2026-12-15 16:33 · Claude Code · 실행 A clarify 멈춤
- 상태: specify 질문 3건과 clarify 질문 5건의 답을 spec에 반영했다(specify 답은 FR-026·FR-007·FR-015, clarify 답은 `## Clarifications`). 품질 체크리스트 16/16. 미커밋(마지막 커밋 `8ad52cd`).
- 결정: 재생 속도는 1배속 하나로 두고 배속 선택은 넣지 않았다(spec Assumptions). 기본값으로 정한 것이라 사용자 확인 대상이다.
- 다음: 커밋 승인 → 실행 B. plan 전에 실제 Windows 환경 확인(모델 로딩·렌더링, 양방향 연결)을 어떻게 배치할지 정한다. plan에서 정할 것: 통신 방식과 메시지 계약의 정의 위치, 상태 갱신 주기, 단절 판단 시간과 재연결 간격, Windows 모델 로딩 방식, 1배속 진행을 Core에 더하는 방식, TCP 표시 허용차, 사용자 확인 절차.

## 2026-12-15 16:47 · Claude Code · 실행 B plan 끝
- 상태: plan, research(R1–R13), data-model, contracts 3개(protocol, service, viewer), quickstart를 작성했다. Constitution Check 7개 관문 설계 전후 모두 PASS. 미커밋(마지막 커밋 `8d9ac01`).
- 결정: research R1의 측정은 저장소 밖 임시 스크립트로 했고 합격 증거로 쓰지 않는다. 보이는 창은 아직 열어 보지 않았다.
- 다음: checklist → tasks → analyze.

## 2026-12-15 16:50 · Claude Code · 실행 B checklist·tasks 끝
- 상태: checklists/windows-integration.md(36개, 모두 미검토)와 tasks.md(T001–T063)를 작성했다. 미커밋.
- 결정: tasks 작성 전에 설계 빈틈 3건을 고쳤다(새 연결에서 `seq` 기준 초기화, 모델 읽기 실패 상태, 허용차를 tolerances.yaml 한 곳에 정의).
- 다음: analyze(읽기 전용).

## 2026-12-15 16:52 · Claude Code · 실행 B 끝(analyze, 멈춤)
- 상태: plan → checklist → tasks → analyze를 마쳤다. 요구 48개(FR 33, SC 15) 모두 작업이 있고 FR-006, FR-013, FR-024, SC-015는 일부만 덮는다. 구현·시험 실행 없음. 미커밋.
- 실패(analyze 지적 10건, 고치지 않음): C1 CRITICAL — T003이 통신 계약 코드(T007) 전에 별도 형식으로 양쪽을 연결하게 돼 헌법 V와 어긋남. H1 HIGH — 같은 Core에서 물리 실행을 초기화 없이 다시 시작하면 관절 상태는 같지만 기록의 시뮬레이션 시간이 달라 FR-024와 어긋남(실측 3.558 s). MEDIUM 5건: 비정상 종료 뒤 새 앱이 BUSY로 자동 재시도를 멈춤, 실행 제어 명령의 반영 시간 시험 없음, 최소화·느린 앱 시험 없음, T004·T010 순서 모순, T017이 US2의 장면 전환에 기댐. LOW 3건: T003 합격선 없음, T002 [P] 표시, 편집한 장면의 reset 뜻·화면 배율 조건 없음.
- 대기: (1) analyze 지적 처리 방식. 추천: 전부 수정(C1은 T006·T007을 T003 앞으로, H1은 start 때 입력을 먼저 검증한 뒤 초기화하고 시작). (2) 실행 C 전 checklists/windows-integration.md 36개 검토. (3) research R10 정량 값과 정상 경로 6개 사용 범위 승인(T004).
- 다음: 지적 반영 뒤 실행 C. 첫 작업은 T001.

## 2026-12-15 16:55 · Claude Code · analyze 지적 10건 반영
- 상태: 사용자 답 "추천대로 수정"에 따라 C1, H1, M1–M5, L1–L3을 plan·research·data-model·contracts·quickstart·tasks에 반영했다. 작업 63개 그대로. T003–T007은 순서가 바뀌었다(앞 기록의 T003→T005, T004→T006, T005→T007, T006→T003, T007→T004). 미커밋.
- 결정: M1은 추천안(앱이 재시도)이 spec FR-028과 어긋나 Core가 기존 연결의 생존을 확인한 뒤 거절하거나 받는 방식으로 했다. H1의 초기화는 물리 기반 실행에만 하고, 시작이 거절되면 snapshot으로 복원한다(복원과 기구학적 재생의 일치를 실측).
- 대기: (1) checklists/windows-integration.md 36개 검토. (2) research R10 정량 값과 정상 경로 6개 사용 범위 승인(T006). (3) 커밋 승인.
- 다음: 실행 C. 첫 작업은 T001.

## 2026-12-15 17:27 · Codex · 실행 C Phase 1
- 상태: `bb5ed23` 기준 미커밋. Ubuntu 24.04.5 WSL2, motionlab Python 3.14.8, pytest 9.0.2, MuJoCo 3.17.0에서 세 패키지 import와 의존성 시험 7개, 전체 시험 975개 통과. 전체 시험은 `python -m pytest -q -rs`로 실행했다. pytest 124.38 s, CPU 사용자 114.20 s·커널 18.14 s, 최대 RSS 641584 KiB.
- 검증 기준: 저장소의 기존 시험 설정, 아키텍처 문서에 기록된 Menagerie `8161bba264d7fa7c99ca301e91e7fb44737676ad`, Benchmark `E1-fixture-v6.0`. 임시 소스의 허용·금지 import 9개도 예상대로 판정했다.
- 결정: Viewer의 `connection.py`, `presenter.py`, `settings.py`는 소스가 추가되면 검사한다.
- 다음: T003 통신 계약 시험. R10 값과 경로 사용 범위 승인은 T006에서 받는다.
