---

description: "Task list for benchmark-path-execution"
---

# Tasks: Benchmark 및 경로 실행 (benchmark-path-execution)

**Input**: Design documents from `/specs/002-benchmark-path-execution/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 포함한다. 헌법 III(시험 없는 기능은 완료가 아님)과 spec SC-001이 요구한다. 기대값은 Benchmark 원본 기대 결과, 해석적 fixture,
사용자 승인 기록에서만 얻고 Core 출력을 기대값으로 저장하지 않는다(research R14).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- 경로는 저장소 루트 기준이다(plan §Project Structure). 시험 실행은 `$PY -m pytest`(quickstart §전제).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 새 패키지·폴더와 시험 경로 설정

- [x] T001 `pyproject.toml`의 pytest `pythonpath`에 `benchmark`를 더한다(기존 `core` 유지). 패키지 설치용 설정은 더하지 않는다(001 research R1)
- [x] T002 [P] 폴더를 만든다: `benchmark/motionlab_benchmark/__init__.py`(모듈 docstring에 "core만 import, core는 이 패키지를 import하지 않음"), `benchmark/e01_v6/scenes/`, `benchmark/e01_v6/paths/`, `configs/replay/`, `tests/fixtures/paths/`, `tests/fixtures/replay/`, `tests/fixtures/benchmark/`
- [x] T003 [P] `tests/unit/test_dependency_direction.py`: `core/motionlab_core/` 소스 어디에도 `motionlab_benchmark` import가 없음을 확인하는 시험(research R15, `docs/requirements.md FR-001`)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 모든 스토리가 쓰는 재생 데이터 형식, 오류 code, 경로·시간표, 정량 값 승인

**⚠️ CRITICAL**: No user story work can begin until this phase is complete. 예외: T004(사용자 승인)·T005는 물리 합격 시험(T031 (6), T047)만 막는다. 승인을 기다리는 동안에도 T006–T012가 끝나면 US1·US2를 시작할 수 있다

- [x] T004 **사용자 승인 대기(멈춤 지점)**: research R13의 제안 값(최종 도달 허용차 `0.03 rad`, 마무리 `2.0 s`, 기본 관절 속도 `0.5 rad/s`, 구간 최소 시간 `0.1 s`, 기록 간격 `10`, 정상 경로 최소 여유 `0.02 m`, 반복 수)을 사용자에게 보이고 승인·수정 값을 받는다. 승인 결과를 research R13 상태 열(`확정`, 날짜)에 적는다. 승인 전에는 T005와 물리 합격 시험을 시작하지 않는다(헌법 III)
- [x] T005 `configs/validation/tolerances.yaml`에 `replay:` 절(`final_reach_tolerance_rad`, `settle_s`, `max_joint_speed_rad_s`, `min_segment_s`, `min_clearance_m`)을 T004 승인 값과 출처 주석(research R13, 승인일)으로 더한다. 기존 값은 바꾸지 않는다
- [x] T006 [P] `core/motionlab_core/errors.py`의 `ErrorCode`에 `INVALID_PATH`, `INVALID_TIMING`, `INVALID_START_STATE`를 더한다(data-model §오류). 기존 code는 바꾸지 않는다
- [x] T007 `core/motionlab_core/contracts.py`에 재생 타입을 더하고 `__all__`·`FIELD_FRAMES_UNITS`에 등록한다: `ReplayMode`(`KINEMATIC`·`PHYSICS`), `ExecutionStatus`(`READY`·`RUNNING`·`PAUSED`·`COMPLETED`·`STOPPED`), `StopReason`(`USER_STOP`·`RESET`·`CLOSED`·`FORBIDDEN_CONTACT`·`NUMERICAL_ERROR`·`ERROR`), `PathPurpose`(`normal`·`expected_collision`·`test`), `ProvenanceKind`(`benchmark_direct`·`hand_authored`·`test_fixture`·`user_provided`), `EvidenceBasis`(`benchmark_expectation`·`user_approval`·`analytic`), `PathApproval`, `PathProvenance`(`basis = user_approval`이면 `approval` 필수(승인 대기 Benchmark 정상 후보 예외), `source_case`가 있으면 `trace_ref` 필수이고 `#` 뒤가 `source_case`와 같음), `PathApproval`에 `min_distance_m`, `JointPath`(`path_id` `[a-z0-9_-]{1,64}`, waypoints N×6 N ≥ 2, `times` 선택), `TimetableRule`(`rule = constant_joint_speed`, `max_joint_speed_rad_s > 0`, `min_segment_s > 0`), `Timetable`(`source` `path`·`rule`, `interpolation = "joint_linear"`), `KinematicSample`, `KinematicReplayResult`, `PhysicsSample`, `ForbiddenContact`, `PhysicsExecutionResult`(`acceptance` `PASS`·`FAIL`·`NOT_EVALUATED`, 사유 `NOT_COMPLETED`·`FORBIDDEN_CONTACT`·`FINAL_REACH_EXCEEDED`), `PhysicsSettings`. 모두 frozen, 배열은 읽기 전용 `float64`(001 data-model 공통 규칙). 1단계 타입은 바꾸지 않는다
- [x] T008 [P] `tests/unit/test_replay_contracts.py`: T007 타입의 불변성·배열 모양·enum 값·`basis = user_approval`인데 `approval`이 없으면 거절·`FIELD_FRAMES_UNITS` 등록(관절 [rad], 시간 [s], TCP World)을 확인한다
- [x] T009 [P] `tests/fixtures/paths/`에 해석적 경로 파일을 만든다(contracts/path-format.md 형식, `provenance.kind: test_fixture`, `basis: analytic`): 정상(Home → shoulder_pan +0.3 rad, 시간 없음), 시간 있음(정지 구간 포함 `times: [0.0, 0.5, 1.5]`), 오류 파일 각각 — waypoint 1개, 행 길이 5, NaN, 관절 한계 밖, `times[0] ≠ 0`, 음수 시간, 엄격히 증가하지 않음, `times` 길이 불일치, 알 수 없는 키, 중복 키, `scene_id` 불일치, `basis: user_approval`인데 `approval` 없음, `source_case`가 있는데 `trace_ref` 없음, `trace_ref`의 사례 ID가 `source_case`와 다름
- [x] T010 [P] `tests/unit/test_paths.py`: T009 파일로 `load_path`·`validate_path`의 오류 code가 data-model §JointPath·§오류와 같은지(`INVALID_PATH`, `DIMENSION_MISMATCH`, `NON_FINITE`, `OUT_OF_RANGE`, `INVALID_TIMING`, `MODEL_SCENE_MISMATCH`)와 오류 필드 경로(`waypoints[i][j]`, `times[i]`)를 확인한다. `build_timetable`은 해석식 `Δt_i = max(max_j|Δq_ij| / v, min_segment_s)`와 비교(완전 일치)하고, `times`가 있으면 그대로(`source = path`), 둘 다 없으면 `INVALID_CONFIG`인지 확인한다. `reference_at`은 구간 내부·경계·`t > duration`(마지막 waypoint)을 해석식과 비교한다(research R6)
- [x] T011 `core/motionlab_core/paths.py`: `load_path`, `validate_path`, `build_timetable`, `reference_at`을 contracts/replay-api.md §경로와 시간표대로 구현한다. YAML은 1단계 `yaml_io`(중복·알 수 없는 키 거절)를 쓰고, `scene`은 경로 파일 기준 상대 경로로 읽는다. T010 통과
- [x] T012 `core/motionlab_core/__init__.py`에 공개 이름(`load_path`, `build_timetable`, `reference_at`, 재생 타입)을 더하고 `specs/002-benchmark-path-execution/contracts/replay-api.md`와 이름이 같은지 확인한다

**Checkpoint**: 재생 형식과 경로·시간표가 준비됨 — 스토리 구현 시작 가능

---

## Phase 3: User Story 1 - 승인된 Benchmark 사례를 Core 기준으로 변환하고 재검증한다 (Priority: P1) 🎯 MVP

**Goal**: DEV 20 + 기능 16 사례를 공개 필드만 읽어 변환하고, 재검증·비교·용도 분류한 추적 기록을 커밋한다(spec FR-001–FR-007)

**Independent Test**: 합성 원본 fixture로 판독·변환·비교 규칙을 시험하고, 커밋한 `benchmark/e01_v6/`의 36개 기록이 빠짐없고 원본이 바뀌지 않았음을 확인한다

### Tests for User Story 1

- [x] T013 [P] [US1] `tests/fixtures/benchmark/`에 합성 원본을 만든다: `E1-fixture-manifest-revised-core/1` 형식의 작은 manifest와 원본 JSON(성능 DEV 2개·SCREEN 1개, 기능 2개), 각 SHA-256. 변형 fixture — manifest SHA 불일치, manifest 없음, 개별 원본 SHA 불일치, 개별 원본 파일 없음, 공개 투영에 금지 키(`witness`) 포함, `base_proxy` 크기 다름, 지원하지 않는 장애물 `type`
- [x] T014 [P] [US1] `tests/unit/test_benchmark_source.py`: manifest 없음·manifest SHA 불일치는 변환 전체 오류이고 출력 파일을 쓰지 않음, 개별 원본 파일 없음은 그 사례만 `EXCLUDED`(`SOURCE_MISSING`)·개별 원본 SHA 불일치는 그 사례만 `EXCLUDED`(`SOURCE_HASH_MISMATCH`)이고 나머지 사례는 계속 처리되며 제외 사례도 행이 남음(contracts/benchmark-trace.md 판독 실패 표), 금지 키가 남으면 판독 실패, `split_id = DEV`와 기능 사례만 선택, 투영 결과에 research R1 공개 필드 외 키가 없음을 확인한다
- [x] T015 [P] [US1] `tests/unit/test_benchmark_convert.py`: 이름 정규화(`DEV-OBS-BOX-simple` → `dev-obs-box-simple`), 장애물 1:1 변환(`pos`·`quat`·`size`·`type` → `position`·`orientation`·`size`·`shape`, 값 그대로), 장면 없는 기능 사례 → 장애물 없는 장면, `base_proxy` 불일치 → `EXCLUDED`(`BASE_PROXY_MISMATCH`), 지원하지 않는 형상 → `EXCLUDED`(`UNSUPPORTED_SHAPE`), 같은 입력을 두 번 변환하면 같은 출력임을 확인한다(research R2)
- [x] T016 [P] [US1] `tests/integration/test_benchmark_revalidate.py`: 해석적으로 결과가 정해지는 합성 사례로 비교 규칙(research R3 표)을 확인한다 — 끝점 `VALID`인 성능 사례 → `MATCH`, 끝점이 margin 안인 성능 사례 → `MISMATCH`(`ENDPOINT_INVALID_UNDER_CORE_MARGIN`), 장애물을 관통하는 `EDGE-HIT` 사례 → `MATCH`(범주 비교), 범주가 다르면 `MISMATCH`, `bounds` 사례 → Core `OUT_OF_RANGE`면 `MATCH`, `NEAR-CONTACT` 문턱값 차이 → `MISMATCH`(`POLICY_THRESHOLD_DIFFERS`), 비교에 쓰는 Core 판정이 `INCOMPLETE`(작은 `max_samples` 정책 주입) → `INCOMPLETE`(`CORE_CHECK_INCOMPLETE`), 상태 우선순위(research R3 순서 표), 사례 종류별 `uses`(data-model 대응표), `MISMATCH`·`EXCLUDED`·`INCOMPLETE`의 `uses`는 빈 목록, `normal_replay_candidate`는 `MATCH`이고 직접 구간 `VALID`인 성능 사례에만 붙음
- [x] T017 [P] [US1] `tests/integration/test_benchmark_artifacts.py`: 커밋한 `benchmark/e01_v6/`를 검사한다 — `cases.yaml` 36개(DEV 20, 기능 16), 모든 `scenes/*.yaml`이 1단계 `load_scene`으로 읽힘, `revalidation.csv` 36행·`comparison` 값이 네 가지 중 하나·`MATCH`가 아니면 `reason_code`·`reason` 있음, 각 행에 원본 식별자·버전·SHA·Core 모델·정책·형식 식별자가 있음(spec SC-002). `revalidation.csv`의 판정을 기대값으로 쓰지 않고 형식·완전성만 본다(헌법 III)
- [x] T018 [P] [US1] `tests/integration/test_benchmark_source_real.py`: 원본 저장소가 있으면 실제 manifest SHA(`94b5543…`)를 확인하고 변환을 다시 실행해 커밋한 `cases.yaml`·`scenes/`와 같은지, 실행 전후 원본 파일 SHA-256이 같은지 확인한다(spec SC-003). 원본이 없으면 사유와 함께 skip

### Implementation for User Story 1

- [x] T019 [US1] `benchmark/motionlab_benchmark/source.py`: `SourceDataset` 읽기(`benchmark/e01_v6/source.yaml`), manifest·원본 SHA-256 대조, research R1 공개 필드 투영과 금지 키 검사, DEV·기능 선택. 원본 파일은 읽기 모드로만 연다. T014 통과
- [x] T020 [US1] `benchmark/motionlab_benchmark/convert.py`: research R2 변환(이름 정규화, 장애물 1:1, 베이스 원통 대조, 로봇 충돌 형상 대조 — 1단계 `compose_scene`의 형상과 원본 `geometry`의 종류·크기·로컬 위치 비교), `cases.yaml`·`scenes/<name>.yaml` 출력, CLI `python -m motionlab_benchmark.convert --source <source.yaml>`. T015 통과
- [x] T021 [US1] `benchmark/motionlab_benchmark/revalidate.py`: 사례별 재검증(시작·목표 상태 판정 또는 입력 오류 code, 직접 구간 `check_interval`, 기능 사례 `q_rad`·`bracket`), research R3 비교·사유 코드, 용도 분류, `revalidation.csv`(contracts/benchmark-trace.md 열)·`revalidation-report.md`(불일치·제외·미완료 목록과 사유, 원본 SHA 전후 비교) 출력, 1단계 기록 폴더(`<RunId>/`)에 환경·시간·CPU·메모리 기록, CLI `python -m motionlab_benchmark.revalidate --cases <cases.yaml> --output-dir <dir>`. T016 통과
- [x] T022 [US1] `benchmark/e01_v6/source.yaml`을 contracts/benchmark-trace.md 예시대로 작성하고, 변환·재검증을 실제 원본으로 실행해 `cases.yaml`, `scenes/`, `revalidation.csv`, `revalidation-report.md`를 만든다. T017·T018 통과
- [x] T023 [US1] `revalidation-report.md`의 불일치·제외·미완료 목록을 사용자에게 보고한다(spec Clarifications). Core 판정 기준은 바꾸지 않는다(`docs/decisions.md DEC-004`)
- [x] T024 [US1] 재검증 `MATCH`인 `EDGE-HIT-*` 사례마다 기대 충돌 경로 `benchmark/e01_v6/paths/<case>-direct.yaml`을 만든다(`purpose: expected_collision`, `provenance.kind: benchmark_direct`, `basis: benchmark_expectation`, `source_case` 원본 ID, `trace_ref: benchmark/e01_v6/revalidation.csv#<case_id>`, `scene_id`는 변환 장면 ID). `MISMATCH`인 사례는 만들지 않는다(spec FR-005)

**Checkpoint**: Benchmark 변환·재검증과 추적 기록이 완성됨(MVP)

---

## Phase 4: User Story 2 - 검증용 경로를 기구학적으로 재생하고 경로를 판정한다 (Priority: P2)

**Goal**: 경로를 표본마다 직접 적용·판정하고 끝까지 검사한 결과를 낸다(spec FR-013–FR-015)

**Independent Test**: 해석적 fixture 장면에서 충돌 없는 경로와 관통 경로를 재생해 판정·첫 실패·시뮬레이션 시간 불변을 확인한다. Benchmark 없이 동작한다(spec FR-031)

### Tests for User Story 2

- [x] T025 [P] [US2] `tests/fixtures/paths/`에 기구학 fixture 장면·경로를 더한다: 기본 장면에서 shoulder_pan만 도는 경로(장애물 없음, 해석적으로 유효), shoulder_pan을 돌 때 TCP가 지나는 원호 위에 상자를 둔 장면과 같은 경로(해석적으로 둘째 구간 안에서 무효), waypoint 3개짜리 경로(공유 끝점 확인용), 첫 waypoint가 상자와 겹치는 장면과 경로(해석적으로 첫 표본 무효)
- [x] T026 [P] [US2] `tests/integration/test_replay_kinematic.py`: (1) 표본 수가 구간마다 `n = max(1, ceil(max_j|Δq_j| / max_joint_step))`, 공유 끝점 1회로 전체 `Σ n_i + 1`인지(research R8), (2) 각 표본 `path_time_s = t_i + s·Δt_i`, (3) 적용 관절 상태가 보간식과 같고 TCP가 1단계 `Kinematics.tcp_pose`와 같은지, (4) 유효 경로 `verdict = VALID`·적용 정책·표본 정책 기록, (5) 관통 경로 `verdict = INVALID`·`first_invalid`의 구간이 상자가 있는 구간·무효 표본을 끝까지 모두 기록(첫 무효 뒤 표본도 검사됨), (6) 구간 표본 수가 `max_samples`를 넘으면 `INCOMPLETE`(`SAMPLE_LIMIT_EXCEEDED`)이고 유효로 보고되지 않음, (7) 재생 전후 시뮬레이션 시간 불변(spec FR-013), (8) 첫 waypoint가 무효인 경로는 `new_execution`이 거절하지 않고 첫 표본(`index = 0`)에서 `INVALID`를 보고(spec Edge Cases). 이 시험은 Benchmark 자산을 쓰지 않는다(spec FR-031, SC-013)
- [x] T027 [P] [US2] `tests/integration/test_replay_benchmark_collision.py`: `benchmark/e01_v6/paths/`의 `purpose: expected_collision` 경로를 기구학적 재생하면 모두 `INVALID`이고 첫 무효 표본의 형상쌍 범주가 원본 기대 범주 중 하나인지 확인한다(기대값은 원본 `collision.pairs[].category`, spec SC-005)

### Implementation for User Story 2

- [x] T028 [US2] `core/motionlab_core/replay.py`: `PathExecution` 뼈대(상태, tick 카운트, `advance(n)`, `result()`)와 기구학 tick — 시작 시 첫 waypoint를 속도 0으로 적용, 구간별 표본(1단계 `collision-policy/1` 표본 규칙, 공유 끝점 1회), 표본마다 `set_joint_state`·`tcp_pose`·`check_state`, 판정 합치기(표본 → 구간 → 경로), 첫 무효·무효 목록. `STOPPED`면 판정 `INCOMPLETE`
- [x] T029 [US2] `core/motionlab_core/simulation.py`: `new_execution(path, mode, *, timetable_rule, physics, on_tick)`과 `active_execution()`을 더한다. `PAUSED`이고 진행 중 실행이 없을 때만 허용(아니면 `INVALID_STATE`), 경로 검증·시간표 생성을 여기서 한다. 진행 중 실행이 있으면 상태 변경 API(`set_joint_state`, `restore`, `switch_scene`, `step`, `run`)를 `INVALID_STATE`로 막는다(실행기 내부 호출은 허용). T026·T027 통과

**Checkpoint**: 기구학적 재생이 독립적으로 동작함

---

## Phase 5: User Story 3 - 같은 경로를 물리 기반으로 실행하고 참조와 실제를 비교한다 (Priority: P3)

**Goal**: 매 step 참조 갱신, 접촉·수치 감시, 합격 판정과 추종 기록(spec FR-016–FR-020)

**Independent Test**: 해석적 fixture로 완료·합격, 금지 접촉 중단, 시작 상태 무효, 수치 오류를 확인한다. Benchmark 없이 동작한다

### Tests for User Story 3

- [x] T030 [P] [US3] `tests/fixtures/paths/`에 물리 fixture를 더한다: 정지 경로(같은 waypoint 두 개, Home), 짧은 이동 경로(shoulder_pan +0.2 rad), 금지 접촉 장면(경로 중간 TCP 위치를 크게 덮는 상자 — 기구학적 판정과 무관하게 물리 접촉이 해석적으로 확실한 배치), 시작 waypoint가 장애물과 겹치는 장면
- [x] T031 [P] [US3] `tests/integration/test_replay_physics.py`: (1) k번째 step의 액추에이터 목표가 `reference_at(k·timestep)`과 같음(완전 일치), (2) 진행 step 수 = `ceil((duration + settle_s) / timestep)`, 시뮬레이션 시간 증가, (3) 기록 시점이 `record_every_steps`마다와 마지막 step, (4) `joint_error = positions − ref_positions`, TCP 오차가 1단계 `pose_error`와 같음, (5) `tracking_summary`를 기록된 매 step 값으로 다시 계산한 값과 같음, (6) 짧은 이동 경로 `acceptance`가 `final_error`·허용차·접촉 수로 정의식대로 정해짐(T005 승인 값 사용), (7) 금지 접촉 장면에서 `STOPPED(FORBIDDEN_CONTACT)`·접촉 1개 기록·`acceptance = FAIL`(`NOT_COMPLETED`, `FORBIDDEN_CONTACT`), (8) 시작 겹침 장면에서 `new_execution`이 `INVALID_START_STATE`, (9) 상태를 비유한 값으로 만드는 주입(`on_tick`에서 테스트용 훅)으로 `STOPPED(NUMERICAL_ERROR)`, (10) `purpose`가 `normal`이 아니면 `acceptance = NOT_EVALUATED`, (11) 원본 액추에이터 설정이 실행 전후 같음(spec FR-016), (12) 기록 시점의 참조·실제 TCP Pose가 `timeseries.csv` 열(contracts/replay-config-and-records.md)과 같음(spec FR-017). 이 시험은 Benchmark 자산을 쓰지 않는다(spec FR-031, SC-013)

### Implementation for User Story 3

- [x] T032 [US3] `core/motionlab_core/replay.py`에 물리 tick을 더한다: 시작 배치(첫 waypoint 속도 0, 목표 = 첫 waypoint, 첫 waypoint `check_state`가 `VALID`가 아니면 `INVALID_START_STATE`), 매 step `ref(k·dt)` 목표 → `step(1)` → 비유한 검사(`NUMERICAL_ERROR`) → `contacts()` 중 범주가 허용 접촉이 아닌 것이 있으면 기록 후 `STOPPED(FORBIDDEN_CONTACT)`, 기록 간격 샘플, `t_end + settle_s`에서 `COMPLETED`, 추종 요약·최종 오차·합격 판정(data-model §PhysicsExecutionResult). T031 통과

**Checkpoint**: 두 모드가 독립적으로 동작함

---

## Phase 6: User Story 4 - 경로 실행을 제어한다 (Priority: P4)

**Goal**: 시작·일시정지·재개·중단·reset·모드 전환 규칙(spec FR-021–FR-025)

**Independent Test**: 두 모드에서 제어 동작 뒤 상태·결과가 data-model 동작표와 같고, 일시정지·재개한 결과가 일시정지 없는 결과와 같다

### Tests for User Story 4

- [x] T033 [P] [US4] `tests/integration/test_replay_control.py`: 두 모드 각각 — (1) data-model §ExecutionStatus 동작표의 모든 칸(허용 전이와 `INVALID_STATE`), (2) `advance`로 중간 정지 후 재개한 결과와 한 번에 끝낸 결과가 완전히 같음(결과 객체 전체 비교, spec SC-010), (3) 백그라운드 `start()` 중 `on_tick`에서 `pause()` → `resume()` → `wait()` 결과도 같음, (4) `stop()` 결과 `STOPPED(USER_STOP)`, 기구학 판정 `INCOMPLETE`, 물리 `acceptance = FAIL`, 중단 시점까지의 샘플 유지, (5) 실행 중 `Simulation.reset()` → `STOPPED(RESET)`, 장면 초기 관절 상태·시간 0, (6) 진행 중 실행이 있을 때 다른 모드 `new_execution`은 `INVALID_STATE`, 끝난 뒤에는 허용, (7) 실행 중 `set_joint_state`·`step`·`switch_scene`은 `INVALID_STATE`, 조회는 허용
- [x] T034 [P] [US4] `tests/integration/test_replay_resources.py`: 연속 실행 중 `Simulation.close()` → 실행 `STOPPED(CLOSED)`, 실행 스레드 종료, 1단계 자원 해제 확인 항목 그대로 통과. 예외가 난 tick(주입) 뒤에도 스레드가 남지 않음(spec FR-030, SC-011)

### Implementation for User Story 4

- [x] T035 [US4] `core/motionlab_core/replay.py`에 `start()`(백그라운드 스레드, tick 사이 제어 확인), `pause()`, `resume()`, `stop()`, `wait()`, `progress()`를 동작표대로 구현하고, 예외 tick은 `STOPPED(ERROR)`와 오류 code로 끝낸다
- [x] T036 [US4] `core/motionlab_core/simulation.py`의 `reset()`·`close()`가 진행 중 실행을 각각 `STOPPED(RESET)`·`STOPPED(CLOSED)`로 끝내고 스레드를 정리한 뒤 1단계 동작을 하도록 고친다. 1단계 시험이 모두 그대로 통과해야 한다. T033·T034 통과

**Checkpoint**: 실행 제어 완료

---

## Phase 7: User Story 5 - 경로 실행을 기록하고 결과를 다음 기능에 넘긴다 (Priority: P5)

**Goal**: 실행 설정, 1단계 방식 기록, CLI, 결정성(spec FR-026–FR-029)

**Independent Test**: 두 모드를 같은 설정으로 두 번 실행해 기록 항목이 빠짐없고 결과가 같으며, 잘못된 설정은 실행 전에 거절된다

### Tests for User Story 5

- [X] T037 [P] [US5] `tests/fixtures/replay/`에 실행 설정을 만든다: 정상 기구학·물리 설정, 오류 설정 — 알 수 없는 키, 중복 키, `mode` 값 오류, 시간 없는 경로인데 `timetable` 없음, `settle_s < 0`, `final_reach_tolerance_rad ≤ 0`, `record_every_steps = 0`, 쓸 수 없는 `output_dir`
- [X] T038 [P] [US5] `tests/unit/test_replay_config.py`: T037 오류 설정이 모두 `INVALID_CONFIG`(쓸 수 없는 폴더는 `RECORD_WRITE_FAILED`)이고 기록 폴더 전에 거절되는지, 생략 값이 `tolerances.yaml` `replay` 절에서 오는지 확인한다(contracts/replay-config-and-records.md)
- [X] T039 [P] [US5] `tests/integration/test_replay_records.py`: 두 모드 실행의 기록 폴더 파일(`run.log`, `config.yaml`, `path.yaml`, `timetable.csv`, `summary.csv`, 기구학 `samples.csv`, 물리 `timeseries.csv`·`contacts.csv`)과 `summary.csv` 열이 계약 표와 같은지, `wall_time_s`와 `sim_time_end_s`가 따로 있는지, 기구학 `steps_completed = 0`, Benchmark 경로는 `benchmark_trace_ref`가 채워지는지, `resources_released = true`인지, 같은 설정 두 번 실행의 결과(RunId·시각·성능 열 제외)가 완전히 같은지 확인한다(spec SC-008, SC-012)
- [X] T040 [P] [US5] `tests/integration/test_replay_cli.py`: `python -m motionlab_core.replay_run --config` 종료 코드 0(완료, 판정과 무관 — 무효 경로도 0), 1(실행 실패·중단), 2(설정·장면·경로 오류), KeyboardInterrupt 주입 시 기록 뒤 `interrupted`, Benchmark 자산 없이 `tests/fixtures/replay/` 설정으로 두 모드를 CLI로 실행해 완료됨(spec SC-013)

### Implementation for User Story 5

- [X] T041 [US5] `core/motionlab_core/recording.py`: 1단계 `RunRecorder`에 경로 실행용 추가 파일·열을 쓰는 방법을 더한다. 1단계 `execute_run` 기록 열과 순서(요약은 마지막)는 바꾸지 않는다. 1단계 기록 시험이 그대로 통과해야 한다
- [X] T042 [US5] `core/motionlab_core/replay_run.py`: `load_replay_config`(contracts/replay-config-and-records.md 표, 상대 경로는 설정 파일 기준), `execute_replay`(1단계 `execute_run`과 같은 오류·정리 순서), `ReplayRunResult`, CLI(`__main__`). T038–T040 통과
- [X] T043 [P] [US5] `configs/replay/kinematic-example.yaml`, `configs/replay/physics-example.yaml`을 만든다(경로는 `tests/fixtures/paths/`가 아닌 `configs/paths/example-pan.yaml` 새 예시 경로 사용, 출처 주석)

**Checkpoint**: 모든 스토리가 독립적으로 동작함

---

## Phase 8: 검증용 경로 확보와 두 모드 실제 시험 (US2, US3 공통 — spec SC-004, SC-006)

**Purpose**: 장애물 배치가 서로 다른 장면 3개 이상에서 승인된 정상 재생 경로를 확보하고 두 모드로 시험한다(spec FR-012, Clarifications)

- [X] T044 [US2] 재검증 `MATCH`이고 `normal_replay_candidate`인 FREE 사례의 직접 구간 경로를 `benchmark/e01_v6/paths/<case>-direct.yaml`로 만든다(`purpose: normal`, `kind: benchmark_direct`, `basis: user_approval`, `trace_ref`, `approval`은 비워 둠). 기구학적 재생으로 재검증하고 경로 전체 최소 거리를 기록한다
- [X] T045 [US2] 재검증 `MATCH`인 장애물 장면 2개 이상(후보 `DEV-OBS-BOX-simple`, `DEV-OBS-CYL-simple`, `DEV-OBS-MULTI-simple`)에서 원본 `q_start`·`q_goal` 사이에 경유 waypoint를 넣은 수작업 경로를 작성한다(`kind: hand_authored`, `basis: user_approval`, `trace_ref`, `approval` 비움). 경유점은 사람이 정하는 값이며 자동 탐색을 쓰지 않는다(research R5). 각 경로를 기구학적 재생으로 재검증하고 기록 폴더를 남긴다. R13의 두 고정 쌍을 제외한 기준 거리가 `min_clearance_m` 미만이면 경유점을 고치거나 후보에서 뺀다
- [X] T046 [US2] **사용자 승인 대기(멈춤 지점)**: 정상 재생 후보 경로마다 Core 판정과 따로 확인할 수 있는 승인 자료(research R5)를 보이고 승인을 받는다: 경로 ID, 장면의 장애물 목록(위치·크기), waypoint와 각 waypoint의 TCP 위치, 재검증 판정, 기준 거리와 그 형상 쌍, 제외 쌍을 포함한 경로 전체 최소 거리와 그 형상 쌍, `min_clearance_m` 충족 여부, 기록 폴더. 승인된 경로 파일에만 `approval`(승인자, 날짜, 범위, `revalidation_ref`, `min_distance_m`)을 적는다. 승인 전에는 T047을 실행하지 않는다(spec Clarifications)
- [X] T047 [US3] `tests/integration/test_replay_benchmark_paths.py`: `approval`이 있는 `purpose: normal` 경로만 모아 — (1) 장면들의 장애물 배치가 서로 다른 것이 3개 이상(비교 기준은 research R5 장애물 배치 비교, spec SC-004), (2) 경로마다 기구학적 재생 `VALID`이고 R13의 기준 거리가 `approval.min_distance_m`과 같음(일관성·회귀 확인. 재생 정확성의 증거는 T026·T027, research R5·R14), (3) 같은 경로 물리 기반 실행 `acceptance = PASS`, 불합격이면 실제 결과와 사유가 기록되는지(spec SC-006), (4) `approval` 없는 경로는 합격 시험에 쓰이지 않음을 확인한다. 조건 (1)을 채우지 못하면 실패로 보고한다(skip 아님)

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: 전체 검증, 기준선, 인계

- [X] T048 [P] 1단계 자산 보존 시험(`tests/integration/test_asset_integrity.py`)이 이 기능 시험 뒤에도 통과하는지 전체 실행으로 확인하고, 필요하면 Benchmark 원본 보존 확인을 T018과 연결한다(spec SC-003)
- [X] T049 [P] `specs/002-benchmark-path-execution/quickstart.md` §1–§6을 실제로 실행하고, 명령·기대 결과가 다르면 quickstart를 고친다
- [X] T050 전체 시험(`$PY -m pytest`)을 실행해 1단계 포함 모두 통과를 확인한다(spec SC-001). 원본 저장소가 없을 때 skip되는 시험 목록을 보고한다
- [X] T051 `$PY -m pytest --motionlab-record-dir=baseline/benchmark-path-execution`으로 성능 기준선을 기록한다(합격 기준 없음)
- [X] T052 plan §docflow 반영 안내의 항목을 확정된 정의 위치와 함께 정리해 사용자에게 docflow Update를 안내한다(docflow 문서는 직접 고치지 않음, 헌법 I)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 의존 없음
- **Foundational (Phase 2)**: Setup 뒤. T004(사용자 승인)가 T005를 막고, T005가 물리 시험(T031, T047)을 막는다. T007이 모든 스토리를 막는다
- **US1 (Phase 3)**: Foundational 뒤. 원본 저장소가 있어야 T022를 할 수 있다
- **US2 (Phase 4)**: Foundational 뒤. T027은 US1의 T024(기대 충돌 경로)가 필요하다. 나머지는 US1 없이 시험할 수 있다
- **US3 (Phase 5)**: US2의 T028·T029(PathExecution 뼈대, new_execution) 뒤
- **US4 (Phase 6)**: US2·US3 tick 뒤
- **US5 (Phase 7)**: US2·US3 뒤(기록할 결과가 필요). US4와 병렬 가능
- **Phase 8**: US1(재검증 결과), US2, US3, US5(기록 폴더) 뒤. T046 사용자 승인이 T047을 막는다
- **Polish (Phase 9)**: 모두 뒤

### Within Each User Story

- 시험을 먼저 쓰고 실패를 확인한 뒤 구현한다
- 같은 파일(`replay.py`, `simulation.py`)을 고치는 작업은 순서대로 한다: T028 → T029 → T032 → T035 → T036

### Parallel Opportunities

- Phase 1: T002, T003
- Phase 2: T006, T008, T009, T010(T007·T011과 파일이 다름)
- US1 시험 T013–T018은 서로 다른 파일
- US1(benchmark 패키지)과 US2(core replay)는 파일이 겹치지 않아 Foundational 뒤 병렬 진행 가능(T027만 T024를 기다림)
- 각 스토리의 fixture·시험 작업([P])

---

## Parallel Example: User Story 1

```bash
Task: "합성 원본 fixture in tests/fixtures/benchmark/"                  # T013
Task: "판독 규칙 시험 in tests/unit/test_benchmark_source.py"            # T014
Task: "변환 규칙 시험 in tests/unit/test_benchmark_convert.py"           # T015
Task: "비교 규칙 시험 in tests/integration/test_benchmark_revalidate.py" # T016
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 → Phase 2(T004 승인 포함)
2. Phase 3(US1): Benchmark 변환·재검증과 추적 기록
3. **STOP and VALIDATE**: 추적 기록 36개, 원본 보존, 불일치 보고

### Incremental Delivery

1. US2 기구학적 재생 → US3 물리 기반 실행 → US4 제어 → US5 기록
2. Phase 8: 경로 확보 → **사용자 승인** → 두 모드 실제 시험(2단계 완료 증거)
3. Phase 9: 전체 시험, 기준선, docflow Update 안내

### 멈춤 지점

- T004: 정량 값 승인
- T023: 재검증 불일치 보고(답이 필요하면 멈춤)
- T046: 정상 재생 경로 승인

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- 커밋은 멈춤 지점에서 제안하고 승인받아 한다(헌법 §개발 워크플로)
- 사전 탐색 결과(research R4)는 시험 기대값으로 쓰지 않는다

## Phase 10: Convergence

- [X] T053 **CRITICAL** `benchmark/motionlab_benchmark/source.py`에서 성능 분할을 `DEV`로 제한한다. 다른 분할을 요청하면 사례 파일을 열기 전에 `SourceError`로 거절하고 변환 CLI가 출력 파일 없이 종료 코드 2를 반환하는지 합성 `SCREEN` 설정으로 검증한다. `DEV` 및 기능 사례 선택은 유지한다 (FR-007, 헌법 II, `docs/requirements.md CON-004`, contradicts).
- [X] T054 `benchmark/motionlab_benchmark/convert.py`와 재검증 경로에서 사례 종류별 필수 장면·관절 상태·기대 결과 누락을 확인한다. 누락 사례는 원본 식별자와 필드별 사유를 포함해 `cases.yaml`과 `revalidation.csv`에 `EXCLUDED`로 남기고, 나머지 사례의 변환·재검증을 계속한다. 장면 생략이 허용된 기능 사례와 관절 한계 위반을 확인하는 기능 사례를 유지한다. `q_start`가 빠진 성능 사례와 정상 사례가 섞인 합성 데이터셋으로 회귀를 검증한다 (US1 인수 시나리오 5, FR-004, SC-002, partial).

## Phase 11: Convergence

- [X] T055 변환한 장면을 Core 장면 형식으로 검증한 뒤 저장한다. 장면 형식 위반이나 숫자로 변환할 수 없는 관절값이 있는 사례는 원본 식별자와 필드별 사유를 포함해 `EXCLUDED`로 기록하고 나머지 변환·재검증을 계속한다. 이미 생성된 장면의 사례별 `INVALID_SCENE`도 재검증에서 같은 방식으로 처리한다. 관절 한계 위반을 확인하는 기능 사례와 전체 실행 오류 처리 규칙을 유지한다. 크기 값이 두 개인 상자, 숫자가 아닌 `q_start` 원소, 정상 사례를 함께 넣은 합성 입력과 기존 잘못된 장면 파일로 검증한다 (US1 인수 시나리오 5, FR-004, SC-002, partial).
