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

## 2026-12-15 17:16 · Claude Code · 실행 C 착수 판별과 계약 보완
- 상태: 실행 B 산출물은 `bb5ed23`으로 커밋됨. 착수 판별에서 찾은 계약 빈틈 6건(checklist CHK031, 014, 004, 001, 009, 012)을 사용자 답 "6건 수정"에 따라 계약 문서와 tasks에 반영했다. 미커밋. 기존 시험 971개 통과(2026-12-15).
- 결정: 장면이 바뀌는 명령은 `scene` → `response` → 첫 `snapshot` 순서. 장애물 크기는 화면에서 전체 길이, 통신과 Core에서는 1단계의 절반 길이.
- 대기: (1) checklists/windows-integration.md 36개 검토(표시는 검토자 몫이라 바꾸지 않음). (2) research R10 정량 값과 정상 경로 6개 사용 범위 승인(T006).
- 다음: checklist 검토 뒤 실행 C. 추천 범위는 T001–T005.

## 2026-12-15 17:18 · Claude Code · checklist 검토
- 상태: 사용자가 맡긴 검토로 checklists/windows-integration.md 36개를 문서와 대조했다. 충족 33개, 미충족 3개. 설계 문서는 고치지 않았다. 앞의 계약 보완과 함께 미커밋.
- 대기: (1) 미충족 CHK001(오류 항목 선택의 거절 code), CHK008(상태가 그대로인 명령의 반영 시점), CHK028(앱이 받은 잘못된 메시지)과 추가 발견 2건(손대지 않은 입력 값, research R4 표현)의 수정. 추천: 모두 수정. (2) research R10 정량 값과 정상 경로 6개 사용 범위 승인(T006).
- 다음: 수정하고 세 항목을 다시 검토한 뒤 실행 C(추천 T001–T005).

## 2026-12-15 17:20 · Claude Code · checklist 미충족 보완
- 상태: 사용자 답 "5건 수정"에 따라 CHK001, CHK008, CHK028과 추가 발견 2건을 계약·data-model·research·tasks에 반영하고 세 항목을 다시 검토했다. checklist 36개 모두 충족. 미커밋.
- 결정: 앱이 잘못된 메시지를 받으면 정상 연결 뒤에는 자동 재연결하고, 연결 확인 중에는 재시도를 멈춘다(실패를 끝없이 되풀이하지 않게). 기다리는 입력 값은 조작 대상마다 하나씩 둔다(다른 장애물의 마지막 편집이 사라지지 않게).
- 대기: research R10 정량 값과 정상 경로 6개 사용 범위 승인(T006).
- 다음: 실행 C. 추천 범위는 T001–T005.

## 2026-12-15 17:27 · Codex · 실행 C Phase 1
- 상태: `bb5ed23` 기준 미커밋. Ubuntu 24.04.5 WSL2, motionlab Python 3.14.8, pytest 9.0.2, MuJoCo 3.17.0에서 세 패키지 import와 의존성 시험 7개, 전체 시험 975개 통과. 전체 시험은 `python -m pytest -q -rs`로 실행했다. pytest 124.38 s, CPU 사용자 114.20 s·커널 18.14 s, 최대 RSS 641584 KiB.
- 검증 기준: 저장소의 기존 시험 설정, 아키텍처 문서에 기록된 Menagerie `8161bba264d7fa7c99ca301e91e7fb44737676ad`, Benchmark `E1-fixture-v6.0`. 임시 소스의 허용·금지 import 9개도 예상대로 판정했다.
- 결정: Viewer의 `connection.py`, `presenter.py`, `settings.py`는 소스가 추가되면 검사한다.
- 다음: T003 통신 계약 시험. R10 값과 경로 사용 범위 승인은 T006에서 받는다.

## 2026-12-15 17:38 · Codex · 실행 C Phase 2 실환경 확인
- 상태: `d9584cd` 기준 미커밋. 실제 Windows 창에서 TCP 연결, 기본 모델 로딩, 10.014초 동안 476회(47.54 Hz) 갱신, 종료 코드 0을 확인했다.
- 결정: OpenGL 호환 함수를 요청해 Intel UHD 드라이버의 4.6 컨텍스트를 사용했다.
- 대기: T006의 R10 정량 제안과 정상 경로 6개의 Windows 화면 실행 비교 범위 확대 승인.
- 다음: 승인 전 독립 작업 T008·T009·T011을 준비한다.

## 2026-12-15 17:42 · Codex · 실행 C Phase 2 승인 대기
- 상태: Ubuntu 전체 시험 998개 통과, 서비스 설정 시험 모듈 1개 skip. 서비스 설정 시험은 로더 미구현을 확인하는 실패를 먼저 재현했고, T010까지 수집 시 건너뛴다.
- 검증: 임의 포트의 Ubuntu 루프백, Windows에서 WSL 허용차 JSON 읽기와 CSV 기록, 대역 Core의 초기 장면 변경과 SIGTERM 종료를 확인했다. 실제 서비스 CLI는 T022에서 구현한다.
- 대기: R10 수치 및 경로 범위 승인을 요청했다. 승인 결과를 받은 뒤 T007·T010을 진행한다.

## 2026-12-15 17:43 · Codex · 실행 C Phase 2 승인
- 결정: 사용자가 R10 정량 기준과 T047 정상 경로 6개의 Windows 화면 실행 비교 사용 범위 확대를 모두 승인했다.
- 다음: T007 허용차 설정과 T010 서비스 설정 로더를 구현하고 시험한다.

## 2026-12-15 17:48 · Codex · 실행 C Phase 2 완료
- 상태: Phase 2의 T003–T011을 완료했다. Ubuntu 전체 1039개 통과, skip 없음. 실제 Windows에서 T005의 47.54 Hz 및 WSL로부터 승인된 허용차 6개 JSON 수신을 확인했다.
- 결정: 서비스 기본 포트는 47581이다. 기존 headless 허용차 파일은 Windows 절 없이 계속 읽을 수 있다.
- 검증: 정상 경로 6개는 승인 범위 문자열만 바뀌었고 기존 로더로 읽을 수 있다. 실제 화면 실행 비교는 후속 스토리에서 수행한다.
- 다음: Phase 3의 T012부터 시작한다. 변경은 미커밋 상태다.

## 2026-12-15 18:29 · Claude Code · 실행 C Phase 3 완료
- 상태: T012–T029 완료. `38f75c8` 다음 커밋에 Phase 3 변경을 담았다. Ubuntu 전체 1143개 통과(skip 없음). 실제 Windows 시험 5개 통과, 화면 TCP와 Core TCP 차이 0 m. 측정값과 화면 캡처는 `runs/windows/20261215T092545.494241Z/`(git 무시 대상).
- 결정: 계약에 값이 없던 앱 설정은 `connect_timeout_s` 2.0 s(Core의 `timeout_s`와 같은 값), `max_fps` 60으로 정했다. 같은 이름의 장면이 여럿이면 모두 오류로 표시하고 키에 `#번호`를 붙인다.
- 실패: 이 PC의 WSL2 벽시계는 약 30초마다 2.5초 뒤로 조정되고, conda Python의 `threading` 시간 제한 대기는 벽시계를 따라 그만큼 늦게 깨어난다. 정상 연결이 끊겨 서버 대기를 `poll`·`eventfd`로 바꿨다. T042의 1배속 대기도 `Event.wait(timeout)`을 쓰면 같은 문제가 생긴다. 1단계 `Simulation.run(realtime_factor)`도 같은 방식이라 영향을 받을 수 있으며 고치지 않았다.
- 다음: 사용자 화면 확인 뒤 Phase 4(T030부터). 명령은 아직 모두 `UNKNOWN_COMMAND`로 거절된다.

## 2026-12-15 19:07 · Claude Code · 실행 C Phase 4 완료
- 상태: T030–T037 완료. `eae1002` 다음 커밋에 Phase 4 변경을 담았다. Ubuntu 전체 1189개 통과(skip 없음). 실제 Windows 시험 9개를 6회 연속 통과(종료 코드 0). 마지막 측정값은 `runs/windows/20261215T100531.729790Z/`(git 무시 대상).
- 결정: 앱은 응답뿐 아니라 그 결과가 담긴 상태까지 받은 뒤 다음 명령을 보낸다(손대지 않은 값을 항상 Core의 최신 값으로 채우기 위해). 장면을 적용하면 이전 장면의 보내지 않은 편집은 버린다. 방향을 바꾸지 않은 편집은 Quaternion을 그대로 둔다. `start`·`pause`·`resume`·`stop`·`reset`은 Phase 5까지 `UNKNOWN_COMMAND`다.
- 실패: Windows 시험이 모두 통과해도 프로세스가 접근 위반으로 끝나던 문제(Phase 3부터 있었음)는 닫은 창이 삭제되지 않은 탓이라 `tests/windows/_app.py`를 고쳤다. 실제 앱의 종료 코드는 0이었다. `atexit`의 `app.shutdown()`은 효과가 없었다. 수정 전에 `win_display.py`가 한 번 실패했으나 출력을 남기지 못해 원인을 모르며, 그 뒤 재현되지 않았다.
- 다음: Phase 5(T038부터). 물리 실행이 관절 한계를 조금 넘기면 `Session.snapshot()`의 기구학 계산이 `OUT_OF_RANGE`로 실패할 수 있으니 T039·T044에서 확인한다.

## 2026-12-15 20:26 · Claude Code · 실행 C Phase 5 완료
- 상태: T038–T047 완료. `809ccbc` 다음 커밋에 Phase 5 변경을 담았다. Ubuntu 전체 1277개 통과(skip 없음). 실제 Windows 시험 12개 통과(종료 코드 0). 마지막 측정값과 화면은 `runs/windows/20261215T112333.146536Z/`(git 무시 대상).
- 결정: `ReplayRecording.begin`은 실행에 실제로 쓴 경로·충돌 정책 파일 내용을 인자로 받는다(파일이 나중에 바뀌어도 기록이 실행과 맞게). 시뮬레이션이 만든 상태의 TCP와 판정은 관절 한계를 검사하지 않고 계산한다. 끝난 실행의 기록이 남아 있으면 다음 시작과 장면 변경은 기록이 끝나기를 기다린다. 참조 TCP 표식은 실행이 진행 중일 때만 그린다.
- 실패: 시험이 창을 연 채 오래 계산하면 갱신 횟수가 떨어지거나 `TIMEOUT`으로 끊긴다. 느린 검사는 창을 닫은 뒤 한다. `test_connects_to_a_core_started_later`가 한 번 실패했는데, 화면 캡처에 다른 앱 창이 시험 창을 덮은 것이 찍혀 있었다. 시험 중에는 다른 창을 앞으로 가져오지 않는다.
- 다음: 사용자 화면 확인 뒤 Phase 6(T048부터). 그때까지 실행 중에 앱이 끊겨도 Core는 일시정지하지 않는다. 끊기는 순간 보낸 명령은 화면에 "결과 미확인" 표시 없이 사라진다(T051·T054).

## 2026-12-15 21:15 · Claude Code · 실행 C Phase 6 완료
- 상태: T048–T055 완료. `d0d2827` 다음 커밋에 Phase 6 변경을 담았다. Ubuntu 전체 1353개 통과(skip 없음). 실제 Windows 시험 20개 통과(종료 코드 0). 단절 표시는 연결 종료 0.06 s, 무응답 2.07 s(기준 2.5 s). 마지막 측정값과 화면은 `runs/windows/20261215T121018.599987Z/`(git 무시 대상).
- 결정: 실행 중에 창을 닫으면 [닫기]/[취소]로 묻는다(사용자 결정). 서버 내부 오류로 끊긴 사유가 계약에 없어 `DISCONNECTED`에 `INTERNAL_ERROR`를 더했다. Core 종료는 단절로 기록하지 않는다. 끊긴 연결은 실행을 일시정지한 뒤에 앱 자리를 비운다(늦은 일시정지가 다음 앱의 실행에 걸리지 않게). 잠금은 항상 세션 → 서버 순서다.
- 결정: Windows 단절 시험은 실제 Core와 앱 사이의 중계(`tests/windows/_core.py`)로 끊김·무응답·깨진 메시지를 만든다. `run.py --pattern`으로 시험 파일을 골라 실행할 수 있다.
- 다음: 사용자 화면 확인 뒤 Phase 7(T056부터).

## 2026-12-15 21:50 · Claude Code · 실행 C Phase 7 사용자 확인 대기
- 상태: T056·T057 완료, `7c227f4` 기준 미커밋. 실제 Windows 시험 21개 통과(종료 코드 0), Ubuntu 전체 1353개 통과(skip 없음). 측정값은 `runs/windows/20261215T124033.978471Z/`(git 무시 대상).
- 결정: 화면 갱신 비교는 `max_fps` 10과 60으로 한다(Core가 초당 30회 보내므로 30 이상은 차이가 없음). 같은 경로에서 화면 갱신은 물리 기반 실행 36회와 112회, 물리 step은 모두 1855. 체크리스트 5·8·9번은 실행 중에 조작할 시간이 있도록 정상 경로 중 가장 긴 `DEV-OBS-CYL-simple`(5.9초)을 쓴다.
- 대기: T058 사용자 확인. `validation/windows-checklist.md`의 11개 항목과 화면 해상도·배율, 확인자 이름을 받는다.
- 다음: 결과를 그대로 적고 실패 항목을 고친 뒤 T059. 완료 보고서의 근거로 최종 Windows 시험의 `summary.csv`를 `validation/windows-summary.csv`로 복사한다.

## 2026-12-15 22:18 · Claude Code · 실행 C Phase 7 사용자 확인 일부 보류
- 상태: T058 진행 중, `d37f63d` 기준 미커밋. 사용자는 11개 모두 성공으로 알렸으나 실행 기록 6건이 모두 기구학적 재생이라 5·6번을 보류했다. 나머지 9개는 성공으로 적었다. 체크리스트 6번의 기대 결과 변경은 세션 밖에서 생긴 수정이며 보존했다.
- 결정: 확인자 이름을 받지 않아 기존 승인 기록의 표기인 "프로젝트 사용자"로 적었다.
- 대기: 5·6번의 물리 기반 실행과 5번의 일시정지·재개·초기화 재확인.
- 다음: 결과를 적고 T058을 체크한 뒤 T059. 보고서에 쓸 1–3단계 증거는 모두 있음을 확인했다.

## 2026-12-15 22:26 · Claude Code · 실행 C Phase 7 완료
- 상태: T056–T059 완료, `d37f63d` 기준 T058·T059 변경은 미커밋. 사용자가 5·6·8·9번을 물리 기반 실행으로 다시 확인해 모두 성공으로 알렸고 실행 기록과 맞는다. 앞의 대기 질문은 해소됐다.
- 결정: 프로젝트 성공 기준 5개를 모두 충족으로 판정했다. `runs/`는 git 무시 대상이라 최종 Windows 측정값을 `validation/windows-summary.csv`로 복사했다.
- 다음: Phase 8(T060–T063).

## 2026-12-15 22:46 · Claude Code · 실행 C Phase 8 완료
- 상태: T060–T063 완료, `d370bb5` 기준 미커밋. Ubuntu 전체 1353개 통과(skip 없음, 원본 자산 변경 없음), 실제 Windows 시험 21개 통과(종료 코드 0). quickstart §1–§4, §7의 명령과 기대 결과가 실제와 같았다. Windows 측정값은 `runs/windows/20261215T133907.302794Z/`(git 무시 대상).
- 결정: 기준선에 깨끗한 커밋이 남도록 T062를 먼저 했다(`git_dirty=false`, wall 236.8 s, CPU user 128.2 s / system 25.8 s, RSS peak 674 MiB).
- 결정: Windows 시험 뒤 저장소 루트에 생긴 `MUJOCO_LOG.TXT`는 깨진 모델 거절 시험의 경고라 지우고 quickstart §3에 적었다.
- 다음: 커밋 승인 → converge → docflow Update(plan §docflow 반영 안내) → PR.

## 2026-12-15 23:00 · Claude Code · converge 끝(멈춤)
- 상태: Phase 8을 `e57300f`로 커밋했다. converge 결과 지적 4건(MEDIUM 2, LOW 2)을 Phase 9(T064–T067)로 추가했다. 코드는 고치지 않았고 `tasks.md`와 이 기록은 미커밋이다.
- 결정: T066·T067은 저장소 밖 임시 스크립트로 재현했다. T064·T065는 코드와 시험을 읽어 확인했고, 화면에서 재현하지는 않았다.
- 다음: 커밋 승인 → 실행 C: phase 9 → converge 재확인 → docflow Update → PR.

## 2026-12-15 23:18 · Claude Code · 실행 C Phase 9 완료
- 상태: T064–T067 완료, `c69aa87` 기준 미커밋. Ubuntu 전체 1357개 통과(skip 없음), 실제 Windows 시험 22개 통과(종료 코드 0). 측정값과 화면은 `runs/windows/20261215T140746.499089Z/`(git 무시 대상).
- 결정: 실행 모드와 상태는 이미 고정돼 있는 식별 영역에 한 줄로 더하고 `contracts/viewer.md`의 식별 항목을 맞췄다. 단절 시험의 경로는 `dev-obs-cyl-simple-via-1`로 바꿨다(짧은 경로의 기구학적 재생은 Core가 무응답을 판단하는 2초 전에 끝날 수 있음).
- 다음: 커밋 승인 → converge 재확인 → docflow Update → PR. 사용자에게 식별 영역의 "실행" 줄을 한번 봐 달라고 안내했다.

## 2026-12-15 23:26 · Claude Code · converge 재확인 끝(멈춤)
- 상태: Phase 9를 커밋했다(`c56b82d`). T064–T067은 해소됐고, 새 지적 1건(LOW)을 Phase 10(T068)으로 추가했다. 코드는 고치지 않았고 `tasks.md`와 이 기록은 미커밋이다.
- 결정: T068은 잘못된 경로 파일로 재현했다. 저장소의 장면 38개와 경로 15개에는 오류가 없어 지금 화면에는 나타나지 않는다. 모든 장면의 장애물을 편집했다가 되돌리면 "편집됨"이 풀리는 것도 확인했다.
- 다음: 커밋 승인 → 실행 C: T068 → docflow Update → PR.
