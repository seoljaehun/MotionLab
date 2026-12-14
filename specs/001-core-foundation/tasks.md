---

description: "Task list for core-foundation implementation"
---

# Tasks: Core 기반 및 검증 (core-foundation)

**Input**: Design documents from `/specs/001-core-foundation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: 포함한다. 헌법 III(독립 기준값 검증, NON-NEGOTIABLE)과 spec SC-001·SC-003이 자동 시험을 요구한다. 각 이야기에서 시험 task를 구현보다 먼저 둔다. 허용차는 `configs/validation/tolerances.yaml`(research R14 확정 값)에서만 읽는다.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- 경로는 저장소 루트 기준. 패키지는 `core/motionlab_core/`, 시험은 `tests/`, 설정은 `configs/`(plan §Project Structure)
- 실행 Python: `/home/seolj/miniforge3/envs/motionlab/bin/python`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: 패키지 설치 없이 실행·시험할 수 있는 저장소 구조를 만든다(research R1)

- [X] T001 Create `pyproject.toml` with `[tool.pytest.ini_options]` (`pythonpath = ["core", "."]`, `testpaths = ["tests"]`) and add `__pycache__/`, `.pytest_cache/` to the existing root `.gitignore` (keep its `third_party/` entry) — no build/install section
- [X] T002 [P] Create package skeleton `core/motionlab_core/__init__.py` and test folders `tests/unit/`, `tests/integration/`, `tests/reference/`, `tests/fixtures/` with empty `__init__.py` where needed
- [X] T003 [P] Create `configs/collision/default.yaml` with `margin_m: 0.002`, `max_joint_step_rad: 0.005`, `max_samples: 10000`, `distance_report_max_m: 1.0` and a source comment citing `specs/001-core-foundation/research.md R14`
- [X] T004 [P] Create `configs/validation/tolerances.yaml` with the R14 values (FK `1e-9 m`/`1e-9 rad`, Jacobian `1e-6` with `h = 1e-6`, round-trip `1e-12`, inverse→forward `1e-8`, gravity torque `1e-9`, distance `1e-6 m`, determinism exact, actuator response: shoulder_pan `+0.2 rad` step, `1.0 s`, error `< 50%` of initial, contact consistency `1e-6 N·m` with normal force `> 0`) and source comment
- [X] T005 [P] Create `configs/scenes/default.yaml` (`name: default`, `base_proxy: pose_base_proxy`) per `contracts/scene-schema.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: 모든 이야기가 쓰는 오류·데이터 계약·입력 검증·공통 수학·시험 기반

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T006 [P] Implement `CoreError` and `ErrorCode` (`DIMENSION_MISMATCH`, `NON_FINITE`, `OUT_OF_RANGE`, `MODEL_SCENE_MISMATCH`, `INVALID_SCENE`, `INVALID_CONFIG`, `INVALID_INPUT`, `INVALID_STATE`, `RECORD_WRITE_FAILED`) with message and field path in `core/motionlab_core/errors.py`
- [X] T007 [P] Implement strict YAML loader rejecting duplicate keys, unknown keys (given an allowed-key set), and type mismatches in `core/motionlab_core/yaml_io.py`
- [X] T008 Implement frozen dataclasses and enums from `data-model.md` (`ModelId`, `SceneId`, `RunId`, `SceneDefinition`, `Obstacle`, `JointState`, `ActuatorTargets`, `ExternalForce`, `Pose`, `Jacobian`, `DynamicsTerms`, `InverseDynamicsResult`, `ForwardDynamicsResult`, `Contact`, `SimulationStatus`, `SimulationSnapshot`, `Verdict`, `PairDistance`, `StateCheckResult`, `IntervalCheckResult`) with read-only `float64` arrays, plus constants `MENAGERIE_COMMIT` and `BASE_PROXY` (radius `0.075526 m`, half-height `0.049551 m`, local center `(0, 0, 0.04955) m`, quaternion `(1, 0, 0, 0)`) each with a source comment citing `docs/architecture.md §구성요소 간 약속`, and the registry `FIELD_FRAMES_UNITS` mapping `(type name, field name) → (frame, unit)` for every numeric field of `JointState`, `ActuatorTargets`, `ExternalForce`, `Pose`, `Jacobian`, `DynamicsTerms`, `InverseDynamicsResult`, `ForwardDynamicsResult`, `Contact`, `PairDistance` per `data-model.md` §관절 상태와 입력, §계산 결과, §검증 결과 (spec FR-017), in `core/motionlab_core/contracts.py`
- [X] T009 [P] Write unit tests for `yaml_io` (duplicate key, unknown key, wrong type) and `validation` (each error code, boundary at joint limit) in `tests/unit/test_yaml_io.py` and `tests/unit/test_validation.py`
- [X] T010 Implement input validation helpers (length 6, finite, joint limits, quaternion norm `1 ± 1e-9`, model·scene ID match) returning distinct `ErrorCode`s in `core/motionlab_core/validation.py`
- [X] T011 [P] Write unit tests for transforms against SciPy `Rotation` and hand cases (90° rotations, `q` vs `-q` pose error 0, RPY at pitch ±π/2, mm↔m and deg↔rad round trips within `1e-12`) in `tests/unit/test_transforms.py`
- [X] T012 Implement unit conversion, quaternion ops, `rpy_to_quat`/`quat_to_rpy` (fixed-axis X→Y→Z), SE(3) helpers, `pose_error` (minimal relative rotation angle), and the only `(x, y, z, w)` SciPy boundary functions `to_scipy_quat`/`from_scipy_quat` in `core/motionlab_core/transforms.py`
- [X] T013 [P] Implement tolerance and collision-policy config loading (strict keys, positive values) in `core/motionlab_core/config.py`
- [X] T014 [P] Create `tests/conftest.py` with fixtures for repo paths, tolerance table from `configs/validation/tolerances.yaml`, and default scene
- [X] T015 [P] Create sha256 manifest of the 27 original files under `third_party/menagerie/` in `tests/fixtures/menagerie_sha256.json` and a session-scoped autouse fixture in `tests/conftest.py` that hashes the files at session start and fails at teardown if any hash changed, plus a standalone comparison test in `tests/integration/test_asset_integrity.py`

**Checkpoint**: Foundation ready — `pytest tests/unit tests/integration/test_asset_integrity.py` passes

---

## Phase 3: User Story 1 - 원본 로봇을 불러와 시뮬레이션을 진행하고 관절 상태를 다룬다 (Priority: P1) 🎯 MVP

**Goal**: 원본 UR5e + 기본 장면을 GUI 없이 불러와 step·run·pause·reset·snapshot·관절 상태 적용을 제공한다

**Independent Test**: 모델 구성·초기 상태 확인, N step 후 시간 `N × timestep`, 일시정지 후 불변, reset·복원 재현

### Tests for User Story 1

- [x] T016 [P] [US1] Write model tests: 6 joint names/order/ranges, 6 position actuators with joint mapping and `ctrlrange`, Home keyframe, TCP `attachment_site`, `ModelId` format `menagerie/universal_robots_ur5e@<커밋 40자>+sha256:<12자>` in `tests/integration/test_model.py`
- [x] T017 [P] [US1] Write lifecycle tests: initial state = scene initial joint state (Home if unspecified) with `time == 0` and `PAUSED`; `step(N)` advances `N × timestep`; `run()` then `pause()` leaves time and state unchanged on later reads; `reset()` restores `qpos` = initial, `qvel` = 0, actuator targets = initial, external forces = 0, time = 0; `step`/`reset`/`set_joint_state`/`restore` raise `INVALID_STATE` while `RUNNING`; snapshot→restore→same inputs reproduces exact state; `set_joint_state` keeps time unchanged; restoring a snapshot from another scene raises `MODEL_SCENE_MISMATCH` in `tests/integration/test_simulation_lifecycle.py`
- [x] T018 [P] [US1] Write test that physics at Home has no base–shoulder_link contact after composition (research R4) in `tests/integration/test_scene_composition_base.py`

### Implementation for User Story 1

- [x] T019 [US1] Implement original model loading via `MjSpec` from `third_party/menagerie/universal_robots_ur5e/scene.xml`, `ModelId` from `MENAGERIE_COMMIT` + sha256 of `ur5e.xml`, joint/actuator/Home/TCP info read from the model in `core/motionlab_core/model.py`
- [x] T020 [US1] Implement default scene composition: add `BASE_PROXY` cylinder to body `base`, add `base`–`shoulder_link` contact exclusion, resolve initial joint state (scene value or Home) in `core/motionlab_core/scene.py`
- [x] T021 [US1] Implement `Simulation` lifecycle (`PAUSED`/`RUNNING`, lock-protected background run thread with optional `realtime_factor`, `step`, `run`, `pause`, `reset`, `close`, context manager) and state API (`time`, `joint_state`, `set_joint_state`, `snapshot` via full integration state, `restore`) in `core/motionlab_core/simulation.py`
- [x] T022 [US1] Export public API (`Simulation`, `load_scene`, data types, `CoreError`) in `core/motionlab_core/__init__.py`

**Checkpoint**: US1 tests pass; quickstart §5 prints scene ID and `0.0`

---

## Phase 4: User Story 2 - 링크·TCP의 Pose와 Jacobian을 계산한다 (Priority: P2)

**Goal**: 진단 계산으로 링크·TCP Pose와 World 기준 6×6 Jacobian(선속도 3행 먼저)을 제공한다

**Independent Test**: Home·임의 상태의 Pose를 독립 FK와, Jacobian을 중앙 유한차분과 비교

### Tests for User Story 2

- [x] T023 [P] [US2] Implement independent reference FK that parses body `pos`/`quat` and joint axes directly from `ur5e.xml` with NumPy (no MuJoCo calls) in `tests/reference/ref_kinematics.py`
- [x] T024 [US2] Write kinematics tests: TCP and all link poses vs reference FK at Home, all-zero, and 5 fixed random states within FK tolerance; zero-configuration TCP vs hand-computed offsets; Jacobian vs central finite difference (`h = 1e-6`) within Jacobian tolerance; diagnostics leave `Simulation.time()` and `joint_state()` unchanged; wrong length / NaN / unknown body raise distinct errors in `tests/integration/test_kinematics.py`

### Implementation for User Story 2

- [x] T025 [US2] Implement `Kinematics` (`link_pose`, `tcp_pose`, `jacobian` for `"tcp"` or body) computed on a separate `MjData` (research R8, R9) and expose as `Simulation.kinematics` in `core/motionlab_core/kinematics.py`

**Checkpoint**: US1 + US2 tests pass

---

## Phase 5: User Story 3 - 정적 장애물이 있는 장면을 구성하고 재현한다 (Priority: P3)

**Goal**: Box·Cylinder·Sphere 장애물과 선택적 초기 관절 상태를 담은 YAML 장면을 검증·합성하고 같은 정의에서 같은 장면 ID를 만든다

**Independent Test**: 세 형상 장면의 형상 값 일치, 두 번 불러온 ID 동일, 잘못된 정의 거절, 원본 불변

### Tests for User Story 3

- [x] T026 [P] [US3] Create valid and invalid scene fixtures (missing `base_proxy`, duplicate `base_proxy` key, obstacle with shape `base_proxy` or name `pose_base_proxy`, size `<= 0`, wrong size count, non-unit quaternion, duplicate obstacle name, name not matching `[a-z0-9_-]{1,64}`, unknown shape, unknown top-level key, initial joint state out of limits / NaN / length ≠ 6) in `tests/fixtures/scenes/`
- [x] T027 [P] [US3] Write scene definition unit tests: each invalid fixture raises `INVALID_SCENE` with field path; canonical JSON and `SceneId` format `<scene name>@sha256:<12자>`; reordering obstacles changes the ID in `tests/unit/test_scene_definition.py`
- [x] T028 [P] [US3] Write scene composition tests: box/cylinder/sphere present with given name, position, orientation, size; same definition loaded twice gives identical geom set and `SceneId`; `switch_scene` only in `PAUSED` and resets to the new scene's initial state with `time == 0`; `switch_scene` while `RUNNING` raises `INVALID_STATE` and keeps current scene and state; a scene whose obstacle overlaps the robot at its initial joint state loads without error; obstacles overlapping each other or the base proxy load without error in `tests/integration/test_scene_composition.py`

### Implementation for User Story 3

- [x] T029 [US3] Implement `load_scene` with schema from `data-model.md` §장면 (`name` `[a-z0-9_-]{1,64}`; `base_proxy` only `pose_base_proxy`; obstacle `shape` ∈ `box`·`cylinder`·`sphere`; size counts box 3 / cylinder 2 / sphere 1, all `> 0`; unit quaternion; unique names; optional `initial_joint_positions` finite and within limits) and canonical `SceneId` in `core/motionlab_core/scene.py`
- [x] T030 [US3] Implement obstacle composition (static world geoms with collision enabled) and geom category map (`robot_link`, `base_proxy`, `floor`, `obstacle`) in `core/motionlab_core/scene.py`
- [x] T031 [US3] Implement `Simulation.switch_scene` (PAUSED only, rebuild model/data, reset) in `core/motionlab_core/simulation.py`
- [x] T032 [P] [US3] Create example scene `configs/scenes/three-obstacles.yaml` per `contracts/scene-schema.md`

**Checkpoint**: US1–US3 tests pass

---

## Phase 6: User Story 4 - 충돌·거리·구간 유효성을 판정한다 (Priority: P4)

**Goal**: `contracts/collision-policy.md`의 정책으로 단일 상태·관절 구간을 유효·무효·검사 미완료로 판정하고 형상 거리를 보고한다

**Independent Test**: 범주별 금지·허용·근접·무충돌 사례, 해석해 거리, 끝점 유효·내부 충돌 구간, 검사 미완료

### Tests for User Story 4

- [x] T033 [P] [US4] Implement analytic distance references (sphere–sphere, sphere–plane, box–plane, box–sphere, capsule–sphere) in `tests/reference/ref_geometry.py`
- [x] T034 [P] [US4] Create collision scene fixtures with obstacles placed for forbidden contact, near-within-margin, and clear cases, plus a thin obstacle crossed only mid-interval, in `tests/fixtures/scenes/collision_*.yaml`
- [x] T035 [P] [US4] Write pair-policy tests: allowed pairs exactly = adjacent body pairs (base–shoulder … wrist_2–wrist_3) and base proxy/base–floor; every other robot-link pair is in `self`/`base`/`floor`/`obstacle` in `tests/integration/test_collision_policy.py`
- [x] T036 [US4] Write state-check tests: for each of `self`, `base`, `floor`, `obstacle` a forbidden case is `INVALID` with the pair reported; allowed-only case `VALID` (Home: adjacent-link geoms overlap, base proxy–shoulder_link overlaps, base proxy touches floor — covers allowed contact for `self`, `base`, `floor`; none of these pairs is reported; `obstacle` has no allowed contact per spec SC-004); distance `< margin` without contact is `INVALID` and becomes `VALID` with `margin_m: 0`; distance exactly `= margin` is `INVALID`; Home is `VALID` and its min-distance pair is floor–shoulder_link (the shoulder_link capsule bottom is 3.0 mm above the floor at any pose, closer than base proxy–upper_arm_link 3.899 mm; no numeric expectation; distance accuracy is covered by the analytic comparison); the overlapping-obstacle scene from T028 is `INVALID` at its initial state; distances vs analytic within distance tolerance; non-finite distance (injected) gives `INCOMPLETE` in `tests/integration/test_collision_state.py`
- [x] T037 [US4] Write interval tests: valid endpoints with mid-interval obstacle is `INVALID` with first invalid sample index and `s`; zero-length interval equals state check; invalid endpoint makes interval `INVALID`; `n + 1 > max_samples` gives `INCOMPLETE` (`SAMPLE_LIMIT_EXCEEDED`); valid result records policy, `sample_count`, `checked_count`; sample count formula `n = max(1, ceil(max_j |Δq_j| / max_joint_step))` in `tests/integration/test_collision_interval.py`

### Implementation for User Story 4

- [x] T038 [US4] Implement pair classification from geom categories and kinematic tree adjacency in `core/motionlab_core/collision.py`
- [x] T039 [US4] Implement `CollisionChecker.check_state` and `distance` on a separate `MjData` with `mj_kinematics` + `mj_geomDistance`, rule `d ≤ margin` → `INVALID`, non-finite → `INCOMPLETE`, always reporting min distance and policy in `core/motionlab_core/collision.py`
- [x] T040 [US4] Implement `CollisionChecker.check_interval` (joint-linear interpolation, endpoints included, ordered early stop, sample limit) and expose `Simulation.collision` in `core/motionlab_core/collision.py`

**Checkpoint**: US1–US4 tests pass

---

## Phase 7: User Story 5 - 구동 입력과 외력에 대한 물리 응답을 확인한다 (Priority: P5)

**Goal**: 원본 위치 액추에이터 목표, 외력 적용·해제, 질량 행렬·bias·순·역동역학, 물리 접촉력을 제공한다

**Independent Test**: 목표 쪽 이동, 범위 밖 거절, 외력 전후 응답 차이, 역→순 왕복, 중력 토크 독립 비교, 접촉력 보고

### Tests for User Story 5

- [x] T041 [P] [US5] Write actuation and force tests: from Home, shoulder_pan target `+0.2 rad` gives joint error after `1.0 s` (500 steps) `< 50%` of the initial error (research R14); `actuator_targets()` (reference) and `joint_state()` (actual) are distinct; target outside `ctrlrange` raises `OUT_OF_RANGE` and is not clipped; external wrench on a link changes the response vs no-force run; `clear_external_forces` and `reset` remove it in `tests/integration/test_actuation_forces.py`
- [x] T042 [P] [US5] Extend reference with independent COM Jacobians and gravity torque `Σ J_com,iᵀ m_i g` from MJCF masses/COMs in `tests/reference/ref_kinematics.py`
- [x] T043 [US5] Write dynamics tests: mass matrix symmetric and positive definite; inverse→forward recovers `qdd` within tolerance at 5 fixed states; bias force at zero velocity vs reference gravity torque within tolerance; invalid inputs raise distinct errors in `tests/integration/test_dynamics.py`
- [x] T044 [US5] Write contact tests using a scene with an obstacle in reach: after driving a link into it, `contacts()` reports the pair, World normal (geom1 → geom2), and force exerted by geom1 on geom2 with normal component `force_world · normal > 0` (data-model §계산 결과 `Contact`); the joint-space sum `Σ Jᵀf` of reported World forces matches the physics constraint force within `1e-6 N·m` per joint (research R14, no equilibrium required); contacts are reported separately from geometric verdicts in `tests/integration/test_contacts.py`

### Implementation for User Story 5

- [x] T045 [US5] Implement `set_actuator_targets`/`actuator_targets` (validate against `ctrlrange`), `apply_external_force`/`clear_external_forces` (World wrench at body COM) in `core/motionlab_core/simulation.py`
- [x] T046 [US5] Implement `Dynamics` (`terms`, `inverse`, `forward`) on a separate `MjData` and expose `Simulation.dynamics` in `core/motionlab_core/dynamics.py`
- [x] T047 [US5] Implement `Simulation.contacts()` returning `Contact` (geoms, category, position, normal, World force, distance) in `core/motionlab_core/simulation.py`

**Checkpoint**: US1–US5 tests pass

---

## Phase 8: User Story 6 - 실행을 설정하고 기록하며 자원을 정리한다 (Priority: P6)

**Goal**: YAML 실행 설정, 실행 요약(항상)·시계열(선택) 기록, 자원 측정, 실패·중단 시 자원 정리, CLI

**Independent Test**: 같은 설정 두 번 실행 결과 일치, 시계열 켬·끔, 설정 오류 거절, 실패·중단 기록과 자원 정리

### Tests for User Story 6

- [x] T048 [P] [US6] Create run config fixtures (valid, unknown key, duplicate key, missing `output_dir`, `steps: 0`, target out of range) in `tests/fixtures/runs/`
- [x] T049 [P] [US6] Write run-config unit tests (each fixture accepted or `INVALID_CONFIG`) in `tests/unit/test_run_config.py`
- [x] T050 [US6] Write recording tests: `summary.csv` has every column in `contracts/run-config-and-records.md`; `timeseries.csv` exists only when `timeseries: true` with `step`, `sim_time_s`, `ref_q1..6`, `q1..6`, `qd1..6`; two runs with the same config give identical `final_q1..6` and `sim_time_end_s`; unwritable output dir gives `RECORD_WRITE_FAILED`; an injected exception and a `KeyboardInterrupt` produce `status` `failed`/`interrupted`, `resources_released = true`, and no live run thread in `tests/integration/test_recording.py`
- [x] T051 [US6] Write CLI tests: exit code 0 with records, 2 for config error without creating a run folder, 1 for runtime failure in `tests/integration/test_cli.py`

### Implementation for User Story 6

- [x] T052 [US6] Implement `RunConfig` loading (keys and defaults from `contracts/run-config-and-records.md`; `output_dir` required, no implicit default) in `core/motionlab_core/config.py`
- [x] T053 [US6] Implement `RunRecorder` (RunId folder, `run.log`, `config.yaml` copy, `summary.csv` on every exit path, optional `timeseries.csv`, environment/package versions, git commit/dirty, wall time via `perf_counter`, CPU user/system and RSS peak/end via psutil) in `core/motionlab_core/recording.py`
- [x] T054 [US6] Implement CLI `python -m motionlab_core.run --config <path>` with exit codes 0/1/2 in `core/motionlab_core/run.py`
- [x] T055 [P] [US6] Create `configs/runs/example.yaml` (default scene, collision policy path, explicit `output_dir`, `steps`, `timeseries: false`)
- [x] T056 [US6] Add pytest option `--motionlab-record-dir` writing a session summary (pass/fail counts + resource columns) in `tests/conftest.py`

**Checkpoint**: All user stories pass

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: 성공 기준 전체 확인과 기준선 기록

- [X] T057 [P] Add an error-code coverage test asserting one test case exists and raises the expected distinct code for each input-violation kind in spec SC-008 in `tests/integration/test_error_coverage.py`
- [X] T058 [P] Add resource-cleanup test that `Simulation.close()` and context exit stop the run thread (thread not alive) and release model/data references, and that `RunRecorder` exit leaves no open handle to files in the run folder (psutil `open_files()`), for normal, failure, and interrupt paths (spec SC-009) in `tests/integration/test_resource_cleanup.py`
- [X] T059 Run full suite `pytest` and record results; run quickstart §1–§6 and note any deviation in `specs/001-core-foundation/progress.md`
- [X] T060 Record performance baseline with `pytest --motionlab-record-dir baseline/core-foundation` (spec SC-011)
- [X] T061 Re-check plan Constitution Check gates against the implemented code and update `specs/001-core-foundation/plan.md` if any gate changed
- [X] T062 [P] Add frame/unit registry test: every numeric field of the public data types listed in T008 has exactly one `FIELD_FRAMES_UNITS` entry, no entry points to a missing field, and the entries for `Pose`, `Jacobian`, `ExternalForce`, `Contact`, `DynamicsTerms` equal the frames and units in `data-model.md` §관절 상태와 입력 and §계산 결과 (values copied with source note) (spec FR-017) in `tests/unit/test_field_units.py`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: 의존성 없음
- **Foundational (Phase 2)**: Setup 완료 후. 모든 이야기를 막는다
- **US1 (Phase 3)**: Foundational 후. 다른 모든 이야기의 기반(Simulation, 장면 합성)
- **US2 (Phase 4)**: US1 후
- **US3 (Phase 5)**: US1 후. US2와 독립
- **US4 (Phase 6)**: US1 후. 장애물 범주 시험은 US3의 장애물 합성이 필요
- **US5 (Phase 7)**: US1 후. 접촉력 시험(T044)은 US3이 필요
- **US6 (Phase 8)**: US1 후. 다른 이야기와 독립
- **Polish (Phase 9)**: 모든 이야기 후

### Within Each User Story

- 시험 task를 먼저 작성하고, 구현 전에 실패하는지 확인한다
- 같은 파일을 고치는 task는 순서대로(`scene.py`: T020 → T029 → T030, `simulation.py`: T021 → T031 → T045 → T047, `conftest.py`: T014 → T056)

### Parallel Opportunities

- Phase 1: T002–T005
- Phase 2: T006·T007·T009·T011·T013·T014·T015 (시험 T009 → 구현 T010, 시험 T011 → 구현 T012 순서. T010은 T008 이후)
- US1 이후 US2·US3·US6은 서로 다른 파일이라 병행 가능

## Parallel Example: User Story 4

```text
Task: "T033 Implement analytic distance references in tests/reference/ref_geometry.py"
Task: "T034 Create collision scene fixtures in tests/fixtures/scenes/collision_*.yaml"
Task: "T035 Write pair-policy tests in tests/integration/test_collision_policy.py"
```

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 → Phase 2 → Phase 3
2. **STOP and VALIDATE**: US1 시험 통과, quickstart §5 확인
3. 커밋 제안

### Incremental Delivery

1. US1(MVP) → US2(기구학) → US3(장면) → US4(충돌 정책, 2단계 계약) → US5(동역학) → US6(기록) → Polish
2. 각 이야기 끝에서 그때까지의 모든 시험을 다시 실행한다
3. 작업 묶음(Phase)마다 체크포인트를 `progress.md`에 남긴다

## Phase 10: Convergence

- [X] T063 Update `specs/001-core-foundation/contracts/core-api.md §실행과 기록` to the implemented and tested run API: `load_run_config` lives in `motionlab_core.config`; `execute_run(config, *, on_step=None) -> RunResult(run_id, run_dir, status, error_code)` in `motionlab_core.recording` is the run entry point; `RunRecorder(config)` exposes `open`·`log`·`timeseries_row`·`close`·`write_summary` (no `simulation` argument, no context manager, no `sample()`), with `summary.csv` written by `execute_run` after the other files close — or, if the documented signature is preferred, change the code and tests to match it instead per FR-026, FR-029, plan: C12 RunRecorder (contradicts)

## Phase 11: Convergence

- [X] T064 Update the lifecycle state description in `specs/001-core-foundation/plan.md §설계 요약` (수명주기: `PAUSED`·`RUNNING`) and `specs/001-core-foundation/research.md R7` (상태는 `PAUSED`와 `RUNNING` 두 가지) to include the implemented `CLOSED` state (after `close()`: run thread stopped, MuJoCo model/data released, every call but `status`/`close()` is `INVALID_STATE`), pointing to `data-model.md §SimulationStatus` as the definition per plan: 수명주기 decision, SC-009 (contradicts)
