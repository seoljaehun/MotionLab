---

description: "Task list for windows-integration"
---

# Tasks: Windows 연동 및 완료 검증 (windows-integration)

**Input**: Design documents from `/specs/003-windows-integration/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 포함한다. 헌법 III(시험 없는 기능은 완료가 아님)이 요구한다. 기대값은 research R12의 독립 기준에서만 얻는다. 합격 기준 값은
`configs/validation/tolerances.yaml`에서 읽고 시험 코드에 적지 않는다.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- 경로는 저장소 루트 기준이다(plan §Project Structure). Ubuntu 시험은 `$PY -m pytest`, Windows 시험은 Windows PowerShell에서 `tests/windows/run.py`로 실행한다
  (quickstart §1, §3). WSL 셸에서 Windows venv의 `python.exe`를 직접 실행하지 않는다(`AGENTS.md`).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 새 패키지 자리와 의존 방향 시험

- [X] T001 `core/motionlab_protocol/__init__.py`, `core/motionlab_core/service/__init__.py`, `visualization/motionlab_viewer/__init__.py`를 만들고(모듈 docstring에 의존 방향), `pyproject.toml`의 pytest `pythonpath`에 `visualization`을 더한다
- [X] T002 `tests/unit/test_dependency_direction.py`에 더한다: `motionlab_protocol`은 표준 라이브러리만 import, `motionlab_core`는 `motionlab_viewer`·`PySide6`를 import하지 않음, `motionlab_viewer`는 `motionlab_core`를 import하지 않음, `connection.py`·`presenter.py`·`settings.py`는 `PySide6`·`mujoco`를 import하지 않음(plan §Structure Decision). 기존 시험은 그대로 둔다

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 실제 Windows 확인, 정량 값 승인, 통신 계약 코드

**⚠️ CRITICAL**: 통신 계약 코드(T003, T004)를 먼저 만들고 그 계약으로 실환경을 확인한다(헌법 V). T005가 실패하면 이후 작업을 하지 않고 보고한다(spec Assumptions). T006의 승인을 기다리는 동안에는 T008, T009, T011만 할 수 있다

- [X] T003 `tests/unit/test_protocol.py`: 프레임 왕복(빈 blob, blob 있음), 한 바이트씩 나뉜 수신, 여러 프레임이 붙은 수신, `json_length` 0·4 MiB 초과와 `blob_length` 128 MiB 초과 → 닫아야 하는 오류, 잘못된 UTF-8·JSON·NaN·빠진 필드·타입 오류·모르는 `type` → `MALFORMED_MESSAGE`, `float64` 왕복 완전 일치, 메시지·명령·오류 이름이 contracts/protocol.md 표와 같은지 확인한다
- [X] T004 `core/motionlab_protocol/framing.py`, `messages.py`를 contracts/protocol.md대로 구현한다(버전 `1`, 메시지·명령 이름, data-model §오류의 통신 오류 code, 필드 검증, `float64`를 복원하는 JSON). T003 통과. 이 작업이 끝나기 전에는 서버와 앱의 통신 코드를 쓰지 않는다(spec FR-003)
- [X] T005 **실환경 확인(실패하면 멈춤)**: `tests/windows/environment_server.py`(Ubuntu, 1단계 합성 코드로 만든 장애물 없는 장면 MJB와 관절각을 T004의 프레임과 메시지로 `127.0.0.1`에서 보냄)와 `tests/windows/win_environment.py`(Windows, 보이는 `QOpenGLWindow` 창에서 R7 기본 설정으로 로봇·바닥·베이스 원통을 그림)를 만들어 실행한다. 확인 항목은 연결, 모델 읽기, 화면에 그려짐, 매 프레임 관절각을 바꾼 10초 동안의 평균 갱신 횟수, 창을 닫은 뒤 종료다. 평균 갱신이 초당 20회(spec FR-013) 미만이면 실패다. 결과와 환경(OS, Python, 패키지, GPU, OpenGL)을 `specs/003-windows-integration/validation/windows-environment.md`에 적는다. 창 방식이 안 되면 research R7 대안을 같은 방법으로 확인하고 R7에 결과를 적는다
- [X] T006 **사용자 승인 대기(멈춤 지점)**: research R10의 제안 값과 정상 경로 6개의 사용 범위 확대(이 기능의 화면 실행 비교)를 사용자에게 보이고 승인·수정 값을 받는다. 결과를 research R10에 `확정`과 날짜로 적는다. 승인 전에는 T007과 이 값을 쓰는 시험을 실행하지 않는다. 경로 범위 승인을 받으면 `benchmark/e01_v6/paths/`의 해당 파일 `approval.scope`를 어떻게 적을지도 승인 내용대로 한다
- [X] T007 `configs/validation/tolerances.yaml`에 `windows:` 절(`min_display_updates_hz`, `max_command_reflect_s`, `max_disconnect_display_s`, `tcp_position_m`, `tcp_rotation_rad`, `realtime_ratio_tolerance`)을 T006 승인 값, spec FR-013 값과 출처 주석으로 더한다. `core/motionlab_core/config.py`의 `Tolerances`와 `_TOLERANCE_GROUPS`, 관련 시험(`tests/unit/test_config.py`)도 맞춘다. 기존 값은 바꾸지 않는다
- [X] T008 화면 단위 계수와 변환을 `core/motionlab_protocol/units.py`로 옮기고 `core/motionlab_core/transforms.py`가 가져다 쓰게 한다. 공개 함수 이름과 결과는 그대로다. `tests/unit/test_transforms.py`가 수정 없이 통과해야 한다. 장애물 크기를 화면 값(상자 전체 길이, 원통 반지름·전체 높이, 구 반지름)과 서로 바꾸는 함수를 더하고 `tests/unit/test_protocol_units.py`에서 손으로 계산한 값과 왕복을 형상마다 확인한다
- [X] T009 [P] `tests/unit/test_service_config.py`: contracts/service.md §서비스 설정의 필수 키·타입·범위, `timeout_s ≥ 2 · heartbeat_s`, 알 수 없는 키·중복 키 → `INVALID_CONFIG`, 상대 경로 기준, `benchmark` 생략 가능을 확인한다
- [X] T010 `core/motionlab_core/service/config.py`(`ServiceConfig`, `load_service_config`)와 `configs/service/default.yaml`(T006 승인 값과 출처 주석)을 만든다. T009 통과
- [X] T011 `tests/_service_fixture.py`(임의 포트로 서버를 띄우고 정리하는 fixture, 정해진 바이트를 보내는 가짜 앱과 가짜 Core)와 `tests/windows/run.py`(`unittest`로 `win_*.py` 실행, `wsl.exe`로 Ubuntu Core를 원하는 초기 장면으로 시작하고 SIGTERM으로 끝냄, 허용차를 Ubuntu에서 JSON으로 받아 전달, 측정값을 `runs/windows/<RunId>/summary.csv`로 기록)를 만든다

**Checkpoint**: 실제 Windows에서 창과 연결이 되고 통신 계약이 코드로 확정됨

---

## Phase 3: User Story 1 - Windows 화면에서 Core의 로봇과 장면을 본다 (Priority: P1) 🎯 MVP

**Goal**: 연결하고 일치를 확인한 뒤 현재 장면과 상태를 보여 준다(spec FR-001–FR-013 중 표시와 연결)

**Independent Test**: 기본 장면으로 켠 Core에 앱을 연결해 표시 값을 Core 값과 비교하고, 카메라 조작이 상태를 바꾸지 않는지, 다른 모델·장면 식별자가 불일치로 표시되는지 확인한다

### Tests for User Story 1

- [X] T012 [P] [US1] `tests/unit/test_service_catalog.py`: 준비된 장면 2개와 Benchmark 36개가 나오고 Benchmark 값이 `cases.yaml`·`revalidation.csv` 원본과 같은지, 경로가 `scene_id`로 장면에 묶이는지, 읽을 수 없는 장면·경로와 겹치는 `path_id`는 `error`(code 포함)로 남고 나머지는 계속되는지, `benchmark` 설정이 없어도 동작하는지 확인한다(data-model §CatalogScene, §CatalogPath)
- [X] T013 [P] [US1] `tests/integration/test_service_session.py`: 스냅샷의 TCP가 `tests/reference/ref_kinematics.py`와 허용차 안인지, `check`가 같은 관절각의 1단계 판정과 같은지, 모든 값이 한 관절 상태에서 나왔는지, `seq`가 늘어나는지 확인한다(data-model §StateSnapshot)
- [X] T014 [P] [US1] `tests/integration/test_service_server.py`: 연결 순서(`welcome` → 필요할 때만 `model` → `ready` → `scene` → `snapshot`), 프로토콜 버전·MuJoCo 버전·모델 해시가 다르면 해당 code와 양쪽 값으로 거절, 잘못된 `hello`·`ready`는 `reject(MALFORMED_MESSAGE)` 뒤 닫힘, `127.0.0.1`에만 열림, 다른 `client_id`의 두 번째 연결은 첫 앱이 살아 있으면 `BUSY`이고 첫 연결은 그대로, 앱이 끊겨도 서버가 다음 연결을 받음을 확인한다
- [X] T015 [P] [US1] `tests/unit/test_viewer_connection.py`: 시간과 수신을 주입해 data-model §ViewerConnection 표의 전이(재시도 간격, 거절 뒤 자동 재시도 멈춤, 모델 읽기 실패, 일치 확인 전에는 `LIVE`가 아님, 새 `scene`을 받고 첫 상태를 기다리는 동안은 `MISMATCH`가 아님), 같은 연결의 오래된 `seq` 버림, 새 연결에서 `seq` 기준 초기화를 확인한다
- [X] T016 [P] [US1] `tests/unit/test_viewer_presenter.py`: 스냅샷이 단위·자릿수가 있는 화면 값으로 바뀌는지, `VALID`·`INVALID`·`INCOMPLETE` 문구가 서로 다른지, `LIVE`가 아니면 "현재 상태 아님"과 조작 막음이 나오는지 확인한다(contracts/viewer.md §표시 규칙)
- [X] T017 [P] [US1] `tests/windows/win_display.py`: 기본·`three-obstacles`·Benchmark 장면 하나를 각각 초기 장면(`initial_scene`)으로 켠 Core에서 표시한 모든 값이 같은 `seq`의 Core 원본 값과 표시 자릿수 안에서 같은지, 화면 모델의 TCP가 허용차 안인지, 화면 형상의 종류·위치·방향·크기가 장면 정의와 같은지, 카메라 조작과 초기화가 Core 상태를 바꾸지 않는지, 가짜 Core가 보낸 다른 모델·장면·통신 형식이 불일치로 표시되는지, Core보다 먼저 켠 앱이 나중에 연결되는지 확인한다(spec SC-001, SC-002, SC-008)

### Implementation for User Story 1

- [X] T018 [US1] `core/motionlab_core/service/catalog.py`를 만든다. T012 통과
- [X] T019 [P] [US1] `core/motionlab_core/service/base_model.py`: 1단계 합성 코드로 장애물 없는 장면을 만들어 MJB 바이트와 SHA-256을 낸다(research R4). 같은 입력이면 해시가 같은지 `tests/integration/test_service_session.py`에 더한다
- [X] T020 [US1] `core/motionlab_core/service/session.py`: `Simulation` 소유, 명령 잠금, `StateSnapshot`과 `scene` 메시지 내용(장애물 `orientation_rpy` 포함) 만들기. T013 통과
- [X] T021 [US1] `core/motionlab_core/service/server.py`: 연결 수락과 `client_id` 규칙, 연결 확인, 상태 전송(최신 값만), `ping`, 정상 종료. T014 통과
- [X] T022 [US1] `core/motionlab_core/service/__main__.py`: contracts/service.md §CLI의 시작 출력, 신호 처리, 종료 코드. `tests/integration/test_service_cli.py`로 정상 시작·SIGTERM 종료 0, 잘못된 설정·사용 중인 포트·읽을 수 없는 초기 장면 2를 확인한다
- [X] T023 [P] [US1] `visualization/motionlab_viewer/settings.py`와 `configs/visualization/default.toml`을 contracts/viewer.md §실행대로 만들고 `tests/unit/test_viewer_settings.py`로 알 수 없는 키와 잘못된 값을 확인한다
- [X] T024 [US1] `visualization/motionlab_viewer/connection.py`(T015 통과)와 `visualization/motionlab_viewer/presenter.py`의 표시 부분(T016 통과)
- [X] T025 [US1] `visualization/motionlab_viewer/transport.py`: `QTcpSocket`과 타이머를 T024 상태기계에 연결한다
- [X] T026 [US1] `visualization/motionlab_viewer/renderer.py`: 메모리의 MJB 읽기, 관절각 적용, 장면 정의의 장애물 그리기, TCP 표시 검사, 자원 해제
- [X] T027 [US1] `visualization/motionlab_viewer/view3d.py`: T005에서 확인한 창 방식, 카메라 조작과 초기화, 새 상태·카메라 변경 때만 그리기, contracts/viewer.md §화면 갱신 횟수 측정
- [X] T028 [US1] `visualization/motionlab_viewer/panels.py`, `main_window.py`, `visualization/run_viewer.py`: contracts/viewer.md §화면 영역의 연결·식별·상태 값·성능·3차원 영역
- [X] T029 [US1] 실제 Windows에서 `tests/windows/run.py`로 T017을 실행해 통과를 확인하고 화면을 사용자에게 보인다

**Checkpoint**: Windows에서 Core의 로봇과 장면이 보임(MVP)

---

## Phase 4: User Story 2 - 장면을 고르고 장애물과 관절각을 조작한다 (Priority: P2)

**Goal**: 명령을 보내고 적용된 결과만 화면에 반영한다(spec FR-001, FR-005, FR-014–FR-018)

**Independent Test**: 장면 전환, 충돌하는 장애물 이동, 관절 조작을 하고, 한계 밖 관절각과 잘못된 크기가 거절되며 이전 상태가 유지되는지 확인한다

### Tests for User Story 2

- [X] T030 [P] [US2] `tests/integration/test_service_commands.py`: `select_scene`(초기 상태, 같은 `key`로 편집 되돌리기, 없는 `key`, `error`가 있는 장면은 그 code로 거절), `edit_obstacle`(위치·방향·크기 각각 — 관절각 완전 일치, 속도·시간 0, 장면 ID 바뀜, 판정과 거리가 같은 정의를 새로 불러온 장면의 값과 같음, 충돌 자세여도 적용), `set_joints`(시간 그대로, 한계 밖 거절), 잘못된 크기·없는 이름·바닥과 베이스 원통 편집 거절, `edit_obstacle`·`set_joints`의 낡은 `scene_id` 거절(`MODEL_SCENE_MISMATCH`)을 확인한다. 모든 거절에서 code·`field`가 있고 앞뒤 상태가 같은지 확인한다(spec SC-005, SC-014)
- [X] T031 [P] [US2] `tests/integration/test_service_server.py`에 더한다: 명령마다 응답 하나와 받은 순서, 같은 `id` 재수신은 한 번만 적용하고 같은 응답, 보관 범위를 벗어난 `id`는 `STALE_COMMAND`, `response.seq` 이상의 상태가 명령 결과를 담음, 장면이 바뀌는 명령은 `scene` → `response` → 첫 `snapshot` 순서이고 새 `scene` 뒤에 이전 장면의 `snapshot`이 오지 않음, 응답을 받자마자 새 장면 ID로 보낸 편집을 연속 50회 해도 모두 적용됨
- [X] T032 [P] [US2] `tests/unit/test_viewer_presenter.py`에 더한다: 화면 단위 입력이 SI·rad 명령으로 바뀜(장애물 크기의 전체 길이 → 절반 길이 포함), 명령의 `scene_id`는 마지막으로 받은 `scene`의 값, 연속 조작에서 응답 전에는 최신 값 하나만 남고 마지막 값은 반드시 보냄, 장애물 두 개를 번갈아 편집해도 각각의 마지막 값을 보냄, 손대지 않은 관절·장애물 값은 Core 원본과 완전히 같은 값으로 보냄, 거절이면 Core 값으로 되돌리고 이유 표시, Benchmark의 비교 상태·사유·용도 표시
- [X] T033 [P] [US2] `tests/windows/win_editing.py`: 장면 전환, 장애물 위치·방향·크기 편집, 관절 조작, 거절, 빠른 연속 편집 뒤 화면과 Core의 최종 장면 일치, 명령 종류마다 20회의 반영 시간이 모두 0.5초 이내인지(spec FR-013, SC-015) 확인한다

### Implementation for User Story 2

- [X] T034 [US2] `core/motionlab_core/service/session.py`: `select_scene`, `edit_obstacle`(research R9 — 전환 뒤 편집 전 관절각을 속도 0으로 다시 적용, 중간 상태를 내보내지 않음), `set_joints`. T030 통과
- [X] T035 [US2] `core/motionlab_core/service/server.py`: 명령 순서 처리, 응답 보관과 중복 처리. T031 통과
- [X] T036 [US2] `visualization/motionlab_viewer/presenter.py`의 입력 부분(T032 통과)과 `panels.py`의 장면·장애물·관절 영역, [시작 자세 보기]·[목표 자세 보기]
- [X] T037 [US2] 실제 Windows에서 T017·T033을 실행해 통과를 확인한다

**Checkpoint**: 장면·장애물·관절을 화면에서 조작할 수 있음

---

## Phase 5: User Story 3 - 경로를 골라 두 모드로 실행하고 결과를 본다 (Priority: P3)

**Goal**: 1배속 실행, 제어, 추종 표시, 결과와 기록(spec FR-019–FR-024, FR-030)

**Independent Test**: 정상 경로와 기대 충돌 경로를 두 모드로 실행해 판정과 기록된 상태를 같은 설정의 GUI 없는 실행과 비교한다

### Tests for User Story 3

- [X] T038 [P] [US3] `tests/integration/test_replay_pacing.py`: 두 모드에서 `realtime_factor` 값과 무관하게 결과 객체가 완전히 같음, 실행 시간이 목표의 허용 범위 안, 기다리는 중의 일시정지·중단이 바로 처리됨, 일시정지한 시간을 따라잡지 않음, 0·음수·비유한 값은 `INVALID_INPUT`, `observation()`의 값이 같은 tick의 기록 표본과 같음, 생략하면 기존 2단계 시험이 그대로 통과함(research R6)
- [X] T039 [P] [US3] `tests/integration/test_service_runs.py`: 두 모드의 정상 경로와 해석적 충돌 fixture로 — 기록 파일과 열이 2단계 계약과 같고 `events.csv`가 있음, `config.yaml`로 `replay_run`을 실행한 판정과 기록된 상태가 같음(비교 대상은 research R6, spec SC-003, SC-012), 물리 실행을 초기화 없이 두 번 이어서 하거나 관절을 조작한 뒤 시작해도 같음, 기구학적 재생은 시뮬레이션 시간이 그대로, 시작이 거절되거나 기록을 열지 못하면 명령 전의 관절 상태·시간과 완전히 같음, 편집한 장면의 `reset`은 장애물을 유지하고 관절만 초기 상태, 앱이 느리거나 `timeout_s`보다 짧게 받기를 멈춰도 물리 step 수와 결과가 같고 대기 중인 상태가 쌓이지 않음, 시작·일시정지·재개·정지·초기화 뒤 상태가 2단계 동작표와 같음, 실행이 없을 때의 일시정지·재개·정지는 `INVALID_STATE`, 이미 일시정지한 실행의 `pause`와 끝난 실행의 `stop`에도 `response.seq` 이상의 새 `snapshot`이 옴, `error`가 있는 경로의 시작은 그 code로 거절, 첫 tick 전 상태는 `tick` 0·참조 값 없음이고 나머지 값이 한 관절 상태에서 나옴, 실행 중 편집은 `INVALID_STATE`이고 실행 유지, 편집한 장면의 원래 경로는 `MODEL_SCENE_MISMATCH`, 시작 상태 무효와 기록 폴더 생성 실패면 시작하지 않음, 기록 쓰기 실패면 `outcome = RECORD_FAILED`, 실행이 끝난 뒤 온 제어 명령은 2단계 규칙대로 응답
- [X] T040 [P] [US3] `tests/unit/test_viewer_presenter.py`에 더한다: data-model §ExecutionResult의 `outcome`마다 다른 문구이고 성공 표시는 `VALID`·`PASS`뿐, 참조·실제·오차 구분, 경로가 없거나 편집한 장면이면 시작 막음과 안내, 실행 중 편집 입력 막음
- [X] T041 [P] [US3] `tests/windows/win_execution.py`: 승인된 정상 경로 6개와 기대 충돌 경로 하나를 두 모드로 실행해 화면의 판정이 GUI 없는 실행과 같은지, 실행 중 갱신(contracts/viewer.md §화면 갱신 횟수 측정)이 평균 초당 20회 이상인지, 시작·일시정지·재개·정지·초기화 각각 20회의 반영 시간이 모두 0.5초 이내인지, 제어 명령마다 화면 상태가 Core와 같은지, 참조 TCP 표식 위치가 `ref_tcp`와 같은지 확인한다(spec SC-003, SC-004, SC-015)

### Implementation for User Story 3

- [X] T042 [US3] `core/motionlab_core/contracts.py`에 `ExecutionObservation`을 더하고, `core/motionlab_core/replay.py`·`simulation.py`에 `realtime_factor`와 `observation()`을 contracts/service.md §Core API 추가대로 구현한다. T038과 기존 2단계 시험 통과
- [X] T043 [US3] `core/motionlab_core/replay_run.py`에서 `ReplayRecording`을 나누고 `execute_replay`가 이것을 쓰게 한다. 기존 기록·CLI 시험이 수정 없이 통과해야 한다
- [X] T044 [US3] `core/motionlab_core/service/runs.py`(실행 설정 생성, 시작·종료 처리, `events.csv`, ExecutionResult)와 `session.py`의 `start`(물리 기반 실행은 보관 → 초기화 → 시작, 실패하면 복원. research R6)·`pause`·`resume`·`stop`·`reset`. T039 통과
- [X] T045 [US3] `core/motionlab_core/service/server.py`: 실행 중 `publish_hz` 전송, 종료 뒤 마지막 `snapshot`과 `result` 순서
- [X] T046 [US3] `visualization/motionlab_viewer/presenter.py`(T040 통과), `panels.py`의 실행·추종·결과 영역, `renderer.py`의 참조 TCP 표식
- [X] T047 [US3] 실제 Windows에서 T017·T033·T041을 실행해 통과를 확인한다(T006의 경로 범위 승인 필요)

**Checkpoint**: 두 모드를 화면에서 실행하고 결과를 볼 수 있음

---

## Phase 6: User Story 4 - 통신 오류와 종료를 안전하게 처리한다 (Priority: P4)

**Goal**: 단절 감지·일시정지·재연결·오류 응답·자원 정리(spec FR-005, FR-025–FR-029)

**Independent Test**: 멈춘 상태와 두 모드 실행 중에 연결을 끊고, 잘못된 메시지를 보내고, 앱과 Core를 순서를 바꿔 종료한다

### Tests for User Story 4

- [X] T048 [P] [US4] `tests/integration/test_service_disconnect.py`: 멈춘 상태와 두 모드 실행 중에 TCP 종료·`bye`·무응답(`timeout_s`)으로 끊어 — 실행이 `PAUSED(CONNECTION_LOST)`로 유지되고 저절로 재개되지 않음, 멈춘 상태는 그대로, 다시 연결하면 같은 상태를 받음, 재개한 결과와 기록된 상태가 끊김 없는 실행과 완전히 같음, `events.csv`에 시각과 사유가 있음, 같은 `client_id`의 새 연결이 이전 연결을 대신함, 응답 없는 연결이 남은 채 다른 `client_id`로 연결하면 `BUSY` 없이 `timeout_s` 뒤 받아들여짐, 받기를 멈춘 연결은 전송 시간 초과로 끊김, 일시정지한 채 종료하면 `STOPPED(CLOSED)`로 기록됨을 확인한다(spec SC-006, FR-026)
- [X] T049 [P] [US4] `tests/integration/test_service_faults.py`: 알 수 없는 명령, 잘못된 필드, 잘못된 JSON, 나뉜 프레임, 연결 확인 전 명령마다 code가 다르고 상태가 같으며 다음 정상 명령이 처리됨. 길이 오류는 연결만 닫히고, 실행 중이었으면 일시정지되며 `events.csv` 사유가 `PROTOCOL_ERROR`임(spec SC-005)
- [X] T050 [P] [US4] `tests/integration/test_service_resources.py`: 정상 종료·단절·명령 처리 중 예외·실행 중 종료 뒤 서비스 스레드, 소켓, `Simulation`, 열린 기록 파일이 남지 않고 같은 포트로 다시 시작됨(spec SC-010)
- [X] T051 [P] [US4] `tests/unit/test_viewer_connection.py`에 더한다: 무응답 시간 초과 → `LOST`, Core가 보낸 길이 오류·잘못된 JSON·빠진 필드·모르는 `type`은 화면 상태를 바꾸지 않고 `LIVE`·`MISMATCH`에서는 `LOST`와 자동 재연결, 연결 확인 중에는 `REJECTED`와 재시도 멈춤, 자동 재시도·즉시 시도·재시도 멈춤, 응답 없는 명령은 "결과 미확인"이고 다시 보내지 않음
- [X] T052 [P] [US4] `tests/windows/win_connection.py`: Core 종료·무응답 때 표시까지의 시간이 허용 시간 안인지, 끊긴 뒤 정상 표시가 없는지, 자동 재연결·즉시 시도·재시도 멈춤, Core 재시작 뒤 일치 확인 후 정상 표시, 두 번째 앱의 사용 중 표시, 깨진 모델을 받으면 정상 화면 대신 읽기 실패 표시, 가짜 Core가 잘못된 메시지를 보내면 통신 형식 오류 표시, 창을 닫은 뒤 프로세스 종료와 Core의 다음 연결 수락을 확인한다(spec SC-006, SC-007, SC-010)

### Implementation for User Story 4

- [X] T053 [US4] `core/motionlab_core/service/server.py`·`session.py`·`runs.py`: 수신·전송 시간 초과, 기존 연결의 생존 확인(data-model `CHECKING_ACTIVE`), 단절 때 일시정지와 기록, 잘못된 메시지 응답, 종료 순서. T048–T050 통과
- [X] T054 [US4] `visualization/motionlab_viewer/connection.py`(T051 통과), `transport.py`, `panels.py`, `main_window.py`: 끊김 표시, 재연결 조작, 실행 중 닫기 안내, 자원 정리
- [X] T055 [US4] 실제 Windows에서 T052를 포함한 `tests/windows/run.py` 전체를 실행해 통과를 확인한다

**Checkpoint**: 단절과 종료가 안전하게 처리됨

---

## Phase 7: User Story 5 - 프로젝트 완료를 실제 Windows에서 확인한다 (Priority: P5)

**Goal**: 자동 시험과 사용자 확인을 구분해 남기고 프로젝트 성공 기준에 연결한다(spec FR-031–FR-033)

**Independent Test**: 확인 항목마다 입력·기대·실제·확인자·날짜·환경이 있고, 성공 기준마다 증거가 연결돼 있는지 검토한다

- [X] T056 [P] [US5] `tests/windows/win_refresh.py`: `max_fps`만 다른 두 실행의 물리 step 수와 결과가 같고, 화면 갱신 횟수와 물리 step이 각각 기록됨(spec SC-009). 실행 중 창을 최소화했다가 되돌려도 step 수와 결과가 같고 연결이 유지되며 다시 보일 때 최신 상태를 그림(spec FR-013)
- [X] T057 [US5] `specs/003-windows-integration/validation/windows-checklist.md`를 quickstart §5의 11개 항목과 기록 칸(입력, 기대 결과, 실제 결과, 확인자, 날짜, Windows 환경)으로 만든다. 실제 결과는 모두 미실행으로 둔다
- [X] T058 [US5] **사용자 확인(멈춤 지점)**: 사용자가 quickstart §5를 실제 Windows에서 수행하고 결과를 알려 주면 그대로 `windows-checklist.md`에 적는다. 실패 항목은 원인을 고친 뒤 다시 확인받는다. 사용자가 확인하지 않은 항목을 성공으로 적지 않는다(spec SC-001, SC-013)
- [X] T059 [US5] `specs/003-windows-integration/validation/completion-report.md`: `docs/project-overview.md §프로젝트 성공 기준`의 기준마다 1–3단계 시험, 기록, 사용자 확인을 링크로 연결하고 충족 여부를 적는다. 증거가 없거나 미실행이면 미충족으로 둔다

**Checkpoint**: 완료 여부를 증거로 판단할 수 있음

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T060 [P] Ubuntu 전체 시험(`$PY -m pytest -rs`)을 실행해 1·2단계를 포함해 모두 통과하고 원본 자산이 바뀌지 않았는지 확인한다(spec SC-011). skip된 시험을 보고한다
- [X] T061 quickstart §1–§4, §7을 실제로 실행하고 명령·기대 결과가 다르면 고친다
- [X] T062 [P] `$PY -m pytest --motionlab-record-dir=baseline/windows-integration`으로 시험 실행의 성능 기준선을 기록한다(합격 기준 없음)
- [X] T063 plan §docflow 반영 안내의 항목을 확정된 값과 위치로 정리해 사용자에게 docflow Update를 안내한다. docflow 문서는 직접 고치지 않는다

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 의존 없음
- **Foundational (Phase 2)**: T003 → T004(통신 계약 코드) → T005(실환경). T005가 이후 모든 작업을 막는다. T006(승인) → T007·T010
- **US1 (Phase 3)**: Foundational 뒤
- **US2 (Phase 4)**: US1 뒤(세션, 서버, 앱 뼈대 사용)
- **US3 (Phase 5)**: T042·T043은 Foundational 뒤 바로 할 수 있다. 나머지는 US2 뒤(명령 처리 사용). T041·T047은 T006의 경로 범위 승인 뒤
- **US4 (Phase 6)**: US3 뒤(실행 중 단절과 기록이 필요)
- **US5 (Phase 7)**: US1–US4 뒤. T058은 T057과 T055 뒤
- **Polish (Phase 8)**: 모두 뒤. T063은 T059 뒤

### Within Each User Story

- 시험을 먼저 쓰고 실패를 확인한 뒤 구현한다
- 같은 파일을 고치는 작업은 순서대로 한다: `session.py` T020 → T034 → T044 → T053, `server.py` T021 → T035 → T045 → T053, `presenter.py` T024 → T036 → T046

### Parallel Opportunities

- Phase 2: T005 뒤에 T008과 T009(서로 다른 파일)
- US1: T012–T017 시험, T019와 T023. Core 쪽(T018–T022)과 앱 쪽(T023–T028)은 Foundational 뒤 병렬 가능
- US3: Core 실행기 변경(T038, T042, T043)은 US1·US2와 파일이 겹치지 않음
- US4: T048–T052 시험

---

## Parallel Example: User Story 1

```bash
Task: "목록 시험 in tests/unit/test_service_catalog.py"             # T012
Task: "세션 시험 in tests/integration/test_service_session.py"      # T013
Task: "연결 시험 in tests/integration/test_service_server.py"       # T014
Task: "연결 상태 시험 in tests/unit/test_viewer_connection.py"       # T015
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 → Phase 2(T003·T004 통신 계약 → T005 실환경 확인 → T006 승인)
2. Phase 3(US1): 연결, 표시, 카메라
3. **STOP and VALIDATE**: 실제 Windows에서 T017 통과, 사용자가 화면 확인

### Incremental Delivery

1. US2 조작 → US3 실행 → US4 단절과 종료. 각 단계 끝에 실제 Windows 시험을 실행한다
2. US5: 전체 확인 → **사용자 확인** → 완료 검증 문서

### 멈춤 지점

- T005: 실환경 확인 실패 시
- T006: 정량 값과 경로 사용 범위 승인
- T058: 실제 Windows 사용자 확인

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- 패키지가 더 필요해지면 설치하지 않고 환경·패키지·버전·이유를 사용자에게 알린다(`AGENTS.md`)
- 커밋은 멈춤 지점과 Phase 끝에서 제안하고 승인받아 한다
- research R1의 사전 측정은 시험 기대값이나 합격 증거로 쓰지 않는다

---

## Phase 9: Convergence

- [X] T064 `visualization/motionlab_viewer/main_window.py`·`panels.py`: 실행 모드와 실행 상태를 스크롤해도 항상 보이는 자리(연결·식별 영역과 같은 고정 영역)에 표시한다. 지금은 스크롤 영역 안의 실행 영역에만 있다. `tests/windows/`에서 오른쪽 영역을 끝까지 스크롤해도 두 값이 보이는지 확인한다 per FR-012 (partial)
- [X] T065 `tests/windows/win_connection.py`: 실행 중 단절 시험을 기구학적 재생에서도 실행해 표시 시간, 일시정지 유지, 재개 뒤 판정·기록 일치를 확인한다. 지금은 물리 기반 실행만 시험한다 per SC-006 (partial)
- [X] T066 `core/motionlab_core/service/session.py`: 장애물을 원래 값으로 되돌려 장면 정의가 목록의 원래 정의와 같아지면 `edited`를 `false`로 한다. 지금은 장면 ID가 같아도 `true`다. `tests/integration/test_service_commands.py`에 시험을 더한다 per data-model §SessionState (contradicts)
- [X] T067 `core/motionlab_core/service/`: 허용차 파일에 `windows` 절이 없으면 서비스를 시작하지 않고 `INVALID_CONFIG`(종료 코드 2)로 끝낸다. 지금은 시작된 뒤 `welcome`을 만들지 못해 모든 연결이 끊긴다. GUI 없는 실행은 지금처럼 이 절 없이 동작해야 한다. `tests/integration/test_service_cli.py`에 시험을 더한다 per contracts/service.md §서비스 설정, Constitution VII (partial)

---

## Phase 10: Convergence

- [X] T068 `visualization/motionlab_viewer/presenter.py`: 읽지 못해 장면을 알 수 없는 경로(목록의 `error`가 있고 `scene_id`가 없음)가 있으면 실행 영역의 안내에 경로 이름, code, 이유를 보인다. 지금은 Core가 보낸 오류가 화면에서 빠져, 경로 파일이 잘못된 경우에도 "현재 장면에 맞는 경로가 없음"만 나온다. `tests/unit/test_viewer_presenter.py`에 시험을 더한다 per FR-019, contracts/service.md §서비스 설정 (partial)

---

## Phase 11: Convergence

- [X] T069 `visualization/motionlab_viewer/presenter.py`·`main_window.py`: 연결이 정상(`LIVE`)이 아니면 식별 영역의 "실행" 줄에서 마지막 값이 현재 값이 아님을 구분해 보인다. 상태를 한 번도 받지 못했으면 "실행 없음" 대신 값 없음으로 둔다. 지금은 실행 중에 끊기면 Core가 일시정지한 뒤에도 "실행 중"이 그대로 보인다. `tests/unit/test_viewer_presenter.py`와 `tests/windows/win_connection.py`의 실행 중 단절 시험에 확인을 더한다 per FR-025, FR-012 (partial)
